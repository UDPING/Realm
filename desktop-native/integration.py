"""Platform boundaries: install the desktop companion, find it and activate it."""

import ctypes
import os
import platform
from pathlib import Path
import shutil
import sys
from PySide6.QtCore import QCoreApplication, QProcess, QProcessEnvironment, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog, QMessageBox

WIN = sys.platform == "win32"
BIN = Path(__file__).resolve().parent
NODE = BIN / ("node.exe" if WIN else "node")
BASE = Path(
    os.environ.get("LOCALAPPDATA" if WIN else "XDG_DATA_HOME")
    or Path.home() / ".local/share"
)
ROOT = Path(os.environ.get("REALM_DATA_HOME") or BASE / "RealmNative/data").resolve()


def environment():
    env = QProcessEnvironment.systemEnvironment()
    if getattr(sys, "frozen", False):
        env.remove("LD_LIBRARY_PATH")
        if env.contains("LD_LIBRARY_PATH_ORIG"):
            env.insert("LD_LIBRARY_PATH", env.value("LD_LIBRARY_PATH_ORIG"))
    for k in ["NODE_OPTIONS", "NODE_PATH", "ELECTRON_RUN_AS_NODE"]:
        env.remove(k)
    return env


def _windows_desktop_pid():
    """Look for a running Electron desktop without starting PowerShell."""
    user, kernel = ctypes.windll.user32, ctypes.windll.kernel32
    kernel.OpenProcess.restype = ctypes.c_void_p
    class_name = ctypes.create_unicode_buffer(128)
    path = ctypes.create_unicode_buffer(32768)
    found = None

    @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_ssize_t)
    def visit(handle, data):
        nonlocal found
        window = ctypes.c_void_p(handle)
        if not user.IsWindowVisible(window):
            return True
        if not user.GetClassNameW(window, class_name, len(class_name)):
            return True
        if class_name.value != "Chrome_WidgetWin_1":
            return True
        pid = ctypes.c_ulong()
        if not user.GetWindowThreadProcessId(window, ctypes.byref(pid)):
            return True
        # PROCESS_QUERY_LIMITED_INFORMATION, no read/write access to memory.
        proc = ctypes.c_void_p(kernel.OpenProcess(0x1000, False, pid))
        if not proc:
            return True
        try:
            length = ctypes.c_ulong(len(path))
            if kernel.QueryFullProcessImageNameW(proc, 0, path, ctypes.byref(length)):
                if Path(path.value).name.lower() in ("chatgpt.exe", "codex.exe"):
                    found = pid.value
                    return False
        finally:
            kernel.CloseHandle(proc)
        return True

    user.EnumWindows(visit, 0)
    return found


def focus(pid, on_failure=None):
    if WIN:
        user = ctypes.windll.user32
        target = None

        @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_ssize_t)
        def visit(handle, data):
            nonlocal target
            window = ctypes.c_void_p(handle)
            current = ctypes.c_ulong()
            user.GetWindowThreadProcessId(window, ctypes.byref(current))
            # Skip Electron tooltips, hidden helpers and disabled dialog owners.
            if (
                current.value == pid
                and user.IsWindowVisible(window)
                and user.IsWindowEnabled(window)
                and not user.GetWindowLongW(window, -20) & 0x80  # WS_EX_TOOLWINDOW
            ):
                target = window
                return False
            return True

        user.EnumWindows(visit, 0)
        if target is None:
            raise OSError("No visible Codex window")
        # SW_RESTORE on a maximized window silently discards its layout.
        if user.IsIconic(target):
            if not user.ShowWindowAsync(target, 9):
                raise OSError("Windows declined window restoration")
            # Restoring a minimized window is asynchronous. Check the owner
            # again before raising it in case the original window closed.
            def restored(attempt=0):
                owner = ctypes.c_ulong()
                user.GetWindowThreadProcessId(target, ctypes.byref(owner))
                if owner.value == pid:
                    if user.IsIconic(target) and attempt < 8:
                        QTimer.singleShot(40, lambda: restored(attempt + 1))
                        return
                    if not user.IsIconic(target) and user.SetForegroundWindow(target):
                        return
                if on_failure:
                    on_failure()
            if on_failure:
                QTimer.singleShot(40, restored)
            return
        if not user.SetForegroundWindow(target):
            raise OSError("Windows declined foreground activation")
    elif type(pid) is int and 0 < pid < 2**31:
        _focus_linux(pid, on_failure)
    elif on_failure:
        on_failure()


def _focus_linux(pid, on_failure):
    # Native Wayland windows aren't listed by wmctrl. Ask the compositor first,
    # then try X11/XWayland for an exact PID match. Never match window titles.
    pending = []
    if os.environ.get("WAYLAND_DISPLAY"):
        if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
            # New Hyprland uses Lua dispatchers. Only the validated integer PID
            # enters the expression. Older versions use the focuswindow command.
            pending.append(("hyprctl", ["dispatch", f'hl.dsp.focus({{ window = "pid:{pid}" }})']))
            pending.append(("hyprctl", ["dispatch", "focuswindow", f"pid:{pid}"]))
        if os.environ.get("SWAYSOCK"):
            pending.append(("swaymsg", [f"[pid={pid}]", "focus"]))
    if os.environ.get("DISPLAY"):
        pending.append(("wmctrl", ["-lp"]))

    def attempt():
        while pending:
            tool, args = pending.pop(0)
            path = shutil.which(tool)
            if path:
                break
        else:
            if on_failure:
                on_failure()
            return

        query = QProcess(QCoreApplication.instance())
        query.setProcessEnvironment(environment())
        timer = QTimer(query)
        timer.setSingleShot(True)
        timer.timeout.connect(query.kill)

        def finish(code, status):
            timer.stop()
            output = bytes(query.readAllStandardOutput())
            query.deleteLater()
            if code or status != QProcess.NormalExit:
                return attempt()
            if tool == "hyprctl" and output.strip() not in (b"ok", b"", b"true"):
                return attempt()
            if tool == "swaymsg":
                import json
                try:
                    replies = json.loads(output)
                    if not replies or not all(item.get("success") is True for item in replies):
                        return attempt()
                except (ValueError, TypeError, AttributeError):
                    return attempt()
            if tool == "wmctrl" and args == ["-lp"]:
                for row in output.splitlines():
                    fields = row.split(None, 3)
                    if len(fields) > 2 and fields[2] == str(pid).encode():
                        try:
                            window = int(fields[0], 16)
                        except ValueError:
                            continue
                        if 0 < window <= 0xFFFFFFFF:
                            pending.append(("wmctrl", ["-ia", hex(window)]))
                            return attempt()
                return attempt()

        query.finished.connect(finish)
        query.errorOccurred.connect(
            lambda err: finish(-1, None) if err == QProcess.FailedToStart else None
        )
        timer.start(1500)
        query.start(path, args)

    attempt()


def companion_format(machine, debian, fedora):
    machine = machine.lower()
    arm = machine in ("aarch64", "arm64")
    if not arm and machine not in ("amd64", "x86_64"):
        return None
    if debian:
        return "deb/latest/chatgpt_arm64.deb" if arm else "deb/latest/chatgpt_amd64.deb"
    if fedora:
        return "rpm/latest/chatgpt.aarch64.rpm" if arm else "rpm/latest/chatgpt.x86_64.rpm"
    return None


class Integration:
    def logs(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(ROOT / "launcher.log")))

    def locate(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Choose ChatGPT application",
            "",
            "Applications (*.exe)" if WIN else "Applications (*)",
        )
        if not path:
            return
        if (not os.access(path, os.X_OK) or not Path(path).is_file()
                or (WIN and Path(path).suffix.lower() != ".exe")):
            QMessageBox.warning(
                self, "Realm", "Choose an executable desktop application."
            )
            return
        self.prefs.setValue("desktop", path)
        return path

    def command(self, exe, args, done, timeout=15000):
        if self.task:
            return
        proc = self.task = QProcess(self)
        proc.setProcessEnvironment(environment())

        def finish(code, *unused):
            if self.task != proc:
                return
            self.task = None
            text = bytes(proc.readAllStandardOutput()).decode("utf8", "replace").strip()
            proc.deleteLater()
            if not self.closing:
                done(code, text)

        proc.finished.connect(finish)
        proc.errorOccurred.connect(
            lambda err: finish(-1) if err == QProcess.FailedToStart else None
        )
        timer = QTimer(proc)
        timer.setSingleShot(True)
        timer.timeout.connect(proc.kill)
        timer.start(timeout)
        proc.start(str(exe), args)

    def launch(self, standard=False):
        if self.busy or self.task:
            return
        self.local_error = ""

        def start(path):
            if self.closing or self.busy:
                return
            self.send("standard" if standard else "open", path=path)

        if self.state["connection"] != "closed":
            start("")
            return
        chosen = self.prefs.value("desktop", "")
        if WIN:
            script = """[Console]::OutputEncoding=[Text.UTF8Encoding]::new()
foreach($n in 'OpenAI.Codex','OpenAI.ChatGPT-Desktop','OpenAI.ChatGPT'){
  $app=Get-AppxPackage -Name $n | Select-Object -First 1
  if($app){$entry=(Get-AppxPackageManifest $app).Package.Applications.Application |
      Where-Object { [IO.Path]::GetFileName($_.Executable) -in 'ChatGPT.exe','Codex.exe' } |
      Select-Object -First 1
    if ($entry.Executable) {Join-Path $app.InstallLocation $entry.Executable;exit}}
}"""

            def received(code, text):
                if text.startswith("pid=") and text[4:].isdigit():
                    try:
                        focus(int(text[4:]), lambda: self.message("Use the task switcher to return to Codex."))
                    except OSError:
                        self.message("Use the task switcher to return to Codex.")
                    else:
                        if not standard:
                            self.message(
                                "Standard Codex is open. Close it before launching the switcher."
                            )
                    return
                choose(
                    [
                        chosen,
                        text,
                        str(BASE / "Programs/ChatGPT/ChatGPT.exe"),
                        str(BASE / "Programs/Codex/Codex.exe"),
                    ]
                )
        else:
            selected = Path(chosen).resolve() if chosen and Path(chosen).is_file() else None
            for exe in Path("/proc").glob("[0-9]*/exe"):
                try:
                    if exe.stat(follow_symlinks=False).st_uid != os.getuid():
                        continue
                    target = exe.resolve(strict=True)
                    if (
                        (target.name.lower() in ("chatgpt", "codex-desktop") or target == selected)
                        and b"--type=" not in (exe.parent / "cmdline").read_bytes()
                    ):
                        pid = int(exe.parent.name)
                        if standard:
                            focus(pid, lambda: self.message("Use the task switcher to return to Codex."))
                        else:
                            focus(pid)
                            self.message(
                                "Standard Codex is open. Close it before launching the switcher."
                            )
                        return
                except (OSError, ValueError):
                    pass

        def choose(paths):
            for path in paths:
                if (path and Path(path).is_absolute() and Path(path).is_file()
                        and os.access(path, os.X_OK)
                        and (not WIN or Path(path).suffix.lower() == ".exe")):
                    start(path)
                    return
            prompt = QMessageBox(self)
            prompt.setWindowTitle("ChatGPT desktop")
            prompt.setText("Install ChatGPT to open Codex with Realm.")
            prompt.setInformativeText(
                "Use the official installer or choose an existing application. Your accounts stay on this computer."
            )
            setup = prompt.addButton("Install", QMessageBox.AcceptRole)
            locate = prompt.addButton("Choose…", QMessageBox.ActionRole)
            prompt.addButton(QMessageBox.Cancel)
            prompt.exec()
            if prompt.clickedButton() == setup:
                self.install_desktop()
            if prompt.clickedButton() == locate:
                path = self.locate()
                if path:
                    start(path)

        if WIN:
            running = _windows_desktop_pid()
            if running:
                received(0, f"pid={running}")
                return
            # A saved application can be launched without starting PowerShell.
            if (chosen and Path(chosen).is_absolute() and Path(chosen).is_file()
                    and Path(chosen).suffix.lower() == ".exe" and os.access(chosen, os.X_OK)):
                return start(chosen)
            self.command(
                Path(os.environ["SystemRoot"])
                / "System32/WindowsPowerShell/v1.0/powershell.exe",
                ["-NoProfile", "-NonInteractive", "-Command", script],
                received,
            )
        else:
            choose(
                [
                    chosen,
                    shutil.which("chatgpt"),
                    "/opt/ChatGPT/chatgpt",
                    "/opt/chatgpt/chatgpt",
                    "/usr/bin/codex-desktop",
                ]
            )

    def install_desktop(self):
        def finish(code, _):
            if code:
                self.message(
                    "Setup did not finish. Opening the official download page."
                )
                QDesktopServices.openUrl(
                    QUrl(
                        "https://developers.openai.com/codex/"
                        + ("windows/windows-app" if WIN else "linux/linux-app")
                    )
                )
            else:
                self.message("Setup finished. Open Codex to sign in.")

        self.message("Installing ChatGPT… Follow the system prompts.")
        if WIN:
            # Use the per-user Store execution alias. Never search the working directory.
            winget = BASE / "Microsoft/WindowsApps/winget.exe"
            if winget.is_file():
                self.command(
                    winget,
                    [
                        "install",
                        "--id",
                        "9PLM9XGG6VKS",
                        "--source",
                        "msstore",
                        "--interactive",
                    ],
                    finish,
                    900000,
                )
            else:
                QDesktopServices.openUrl(
                    QUrl("ms-windows-store://pdp/?productid=9PLM9XGG6VKS")
                )
                self.message("Finish installing ChatGPT in Microsoft Store.")
            return
        fmt = companion_format(
            platform.machine(),
            Path("/etc/debian_version").exists(),
            Path("/etc/fedora-release").exists(),
        )
        if not fmt:
            return finish(1, "")
        dest = ROOT / Path(fmt).name

        def downloaded(code, _):
            if code:
                return finish(code, "")
            if shutil.which("pkcon"):
                self.command(
                    "pkcon", ["-y", "install-local", str(dest)], finish, 900000
                )
            elif QDesktopServices.openUrl(QUrl.fromLocalFile(str(dest))):
                self.message("Finish installing ChatGPT in the package manager.")
            else:
                finish(1, "")

        self.command(
            NODE, [str(BIN / "download.mjs"), str(dest), fmt], downloaded, 900000
        )


def motion_enabled():
    if os.environ.get("QT_REDUCE_MOTION") == "1":
        return False
    if WIN:
        enabled = ctypes.c_int()
        if ctypes.windll.user32.SystemParametersInfoW(
            0x1042, 0, ctypes.byref(enabled), 0
        ):
            return bool(enabled.value)
    else:
        from PySide6.QtCore import QSettings

        config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
        if QSettings(str(config / "kdeglobals"), QSettings.IniFormat).value(
            "KDE/AnimationDurationFactor"
        ) in ("0", "0.0"):
            return False
        if QSettings(str(config / "gtk-3.0/settings.ini"), QSettings.IniFormat).value(
            "Settings/gtk-enable-animations"
        ) in ("false", "0"):
            return False
    return True


def desktop_dark():
    # Qt's Fusion style can report Unknown on X11 without a desktop portal.
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt, QSettings

    scheme = QApplication.styleHints().colorScheme()
    if scheme != Qt.ColorScheme.Unknown:
        return scheme == Qt.ColorScheme.Dark
    if WIN:
        key = QSettings(
            r"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            QSettings.NativeFormat,
        )
        return key.value("AppsUseLightTheme", 1, type=int) == 0
    config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    theme = QSettings(str(config / "kdeglobals"), QSettings.IniFormat).value(
        "General/ColorScheme", ""
    )
    gtk = QSettings(str(config / "gtk-3.0/settings.ini"), QSettings.IniFormat)
    return "dark" in (
        os.environ.get("GTK_THEME", "")
        + theme
        + gtk.value("Settings/gtk-theme-name", "")
    ).lower() or gtk.value("Settings/gtk-application-prefer-dark-theme", "0") in (
        "true",
        "1",
    )
