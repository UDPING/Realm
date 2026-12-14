"""Platform boundaries: install the desktop companion, find it and activate it."""

import ctypes
import os
from pathlib import Path
import shutil
import sys
from PySide6.QtCore import QProcess, QProcessEnvironment, QUrl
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


def focus(pid):
    if WIN:
        user = ctypes.windll.user32

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def visit(handle, data):
            window = ctypes.c_void_p(handle)
            current = ctypes.c_ulong()
            user.GetWindowThreadProcessId(window, ctypes.byref(current))
            if current.value == pid and user.IsWindowVisible(window):
                user.ShowWindow(window, 9)
                user.SetForegroundWindow(window)
                return False
            return True

        user.EnumWindows(visit, 0)
    elif shutil.which("wmctrl"):
        import subprocess

        for row in (
            subprocess.check_output(["wmctrl", "-lp"], timeout=2)
            .decode(errors="replace")
            .splitlines()
        ):
            fields = row.split()
            if len(fields) > 2 and fields[2] == str(pid):
                QProcess.startDetached("wmctrl", ["-ia", fields[0]])
                break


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
        if not os.access(path, os.X_OK) or not Path(path).is_file():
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
        from PySide6.QtCore import QTimer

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
            self.send("standard" if standard else "open", path=path)

        if self.state["connection"] != "closed":
            start("")
            return
        chosen = self.prefs.value("desktop", "")
        if WIN:
            script = """[Console]::OutputEncoding=[Text.UTF8Encoding]::new()
$p=Get-Process -Name ChatGPT,Codex -ErrorAction SilentlyContinue | Where-Object {$_.MainWindowHandle -ne 0} | Select-Object -First 1
if($p){Write-Output ('pid='+$p.Id);exit}
foreach($n in 'OpenAI.Codex','OpenAI.ChatGPT-Desktop','OpenAI.ChatGPT'){
  $app=Get-AppxPackage -Name $n | Select-Object -First 1
  if($app){$entry=(Get-AppxPackageManifest $app).Package.Applications.Application|Select-Object -First 1
    if ($entry.Executable) {Join-Path $app.InstallLocation $entry.Executable;exit}}
}"""

            def received(code, text):
                if text.startswith("pid=") and text[4:].isdigit():
                    focus(int(text[4:]))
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
            for exe in Path("/proc").glob("[0-9]*/exe"):
                try:
                    if exe.stat(follow_symlinks=False).st_uid != os.getuid():
                        continue
                    target = exe.resolve(strict=True)
                    if (
                        target.name.lower() in ("chatgpt", "codex-desktop")
                        and b"--type=" not in (exe.parent / "cmdline").read_bytes()
                    ):
                        focus(int(exe.parent.name))
                        self.message(
                            "Standard Codex is open. Close it before launching the switcher."
                        )
                        return
                except (OSError, ValueError):
                    pass

        def choose(paths):
            for path in paths:
                if path and Path(path).is_file() and os.access(path, os.X_OK):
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
            if shutil.which("winget"):
                self.command(
                    "winget.exe",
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
        if Path("/etc/debian_version").exists():
            fmt = "deb/latest/chatgpt_amd64.deb"
        elif Path("/etc/fedora-release").exists():
            fmt = "rpm/latest/chatgpt.x86_64.rpm"
        else:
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
