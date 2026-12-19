"""Keep signed release downloads independent of account and companion operations."""

import json
import os
from pathlib import Path
import platform
import sys
import time
from PySide6.QtCore import QProcess, QTimer
from integration import BIN, NODE, ROOT, WIN, environment
from widgets import download_icon

VERSION = "1.6.2"


def restart_linux(target):
    """Called after the old window and its instance lock have been released."""
    program = Path("/opt/realm-desktop/Realm")
    if target in ("appimage", "armimage"):
        program = Path(os.environ.get("APPIMAGE", ""))
        if program.suffix.lower() != ".appimage":
            return False
    if not program.is_absolute() or not program.is_file():
        return False
    env = environment()
    # Never start the new version against an obsolete mount or Python runtime.
    for key in env.keys():
        if key.startswith("_PYI_") or key in (
            "_MEIPASS2", "APPIMAGE", "APPDIR", "ARGV0", "OWD",
            "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "QML2_IMPORT_PATH",
        ):
            env.remove(key)
    env.insert("PYINSTALLER_RESET_ENVIRONMENT", "1")
    proc = QProcess()
    proc.setProgram(str(program))
    proc.setWorkingDirectory(str(program.parent))
    proc.setProcessEnvironment(env)
    # The instance overload returns bool on PySide 6.8, (ok, pid) on some bindings.
    result = proc.startDetached()
    return result[0] if isinstance(result, tuple) else result


class Updates:
    def init_updates(self):
        self.update_job = None
        self.update_state = "idle"
        self.update_label = VERSION
        self.show_update = self.restart_after_exit = False
        self.update_control = None
        self.update_percent = None
        portable = bool(os.environ.get("APPIMAGE"))
        if WIN:
            self.update_target = "windows"
        elif platform.machine().lower() in ("arm64", "aarch64"):
            self.update_target = "armimage" if portable else "armdeb"
        else:
            self.update_target = "appimage" if portable else "deb"
        self.pending_version = ""
        self.update_enabled = self.prefs.value("updates", True, type=bool)
        self.packaged = getattr(sys, "frozen", False) or (
            WIN and os.path.basename(sys.executable).lower() == "realm.exe"
        )
        if self.packaged:
            if (ROOT / "updates" / (self.update_target + ".json")).is_file():
                QTimer.singleShot(500, self.restore_update)
            QTimer.singleShot(8500, self.auto_update)
            self.ticker(60000, self.auto_update)

    def restore_update(self):
        if self.update_state == "idle":
            self.run_update("pending")

    def update_display(self, state, label):
        previous = self.update_state
        self.update_state = state
        self.update_label = label
        if self.closing:
            return
        if previous == state == "downloading":
            # Avoid interrupting the editor, focus or spinner on every progress event.
            if self.update_control is not None:
                if self.page == "settings":
                    self.update_control.setText(label)
                else:
                    self.update_control.setIcon(download_icon(self.t, self.update_percent))
                self.update_control.setToolTip(label)
                self.update_control.setAccessibleName(label)
            if self.update_title is not None:
                self.update_title.setText(label)
            return
        if self.page == "settings" or (
            self.page == "accounts"
            and ({previous, state} & {"ready", "downloading", "installing", "failed"})
        ):
            self.draw(180)

    def toggle_updates(self):
        self.update_enabled = not self.update_enabled
        self.prefs.setValue("updates", self.update_enabled)
        self.draw()
        if self.update_enabled and self.packaged:
            self.auto_update()

    def auto_update(self):
        if (
            self.closing or not self.update_enabled or self.update_job
            or self.update_state == "installed"
        ):
            return
        elapsed = time.time() - self.prefs.value("lastUpdateCheck", 0, type=float)
        interval = 3600 if self.update_state == "failed" else 21600
        if elapsed < 0 or elapsed >= interval:
            self.run_update("check")

    def safe_update(self):
        return (
            not self.busy and not self.task and not self.closing
            and self.state["connection"] == "closed"
            and not any(row.get("loading") for row in self.rows)
        )

    def update_clicked(self):
        if self.update_job or self.closing:
            return
        if self.update_state == "ready":
            self.show_update = True
            if self.page == "settings":
                self.back()
            else:
                self.draw(180)
        else:
            self.run_update("check", manual=True)

    def toggle_update_details(self):
        if self.show_update:
            self.later()
        else:
            self.show_update = True
            self.draw(180)

    def later(self):
        if self.update_state != "installing":
            self.show_update = False
            if self.update_state == "ready":
                self.prefs.setValue("deferredUpdate", self.pending_version)
            self.draw(180)

    def restart_to_update(self):
        if self.update_state == "ready" and self.safe_update():
            self.run_update("restart" if WIN else "apply")

    def update_process(self, action):
        p = QProcess(self)
        env = environment()
        if action != "restart":
            env.remove("CODEX_HOME")
        p.setProcessEnvironment(env)
        p.setProgram(str(NODE))
        args = [str(BIN / "update.mjs"), self.update_target, str(ROOT), action]
        if action in ("apply", "restart"):
            args.append(self.pending_version)
        p.setArguments(args)
        p.setStandardErrorFile(QProcess.nullDevice())
        return p

    def run_update(self, action, manual=False):
        installing = action in ("restart", "apply")
        if self.closing or self.update_job or (installing and not self.safe_update()):
            return
        previous_ready = self.update_state == "ready"
        previous_prompt = self.show_update
        if action == "check":
            self.show_update = False
            self.prefs.setValue("lastUpdateCheck", time.time())
        p = self.update_job = self.update_process(action)
        if installing:
            self.setEnabled(False)
            self.update_display("installing", "Updating…")
        elif action == "check":
            self.update_display("checking", "Checking…")
        result = {}

        def read():
            while p.canReadLine():
                try:
                    data = json.loads(bytes(p.readLine()))
                except (ValueError, TypeError):
                    continue
                if not isinstance(data, dict):
                    continue
                if data.get("state") == "downloading" and action == "check":
                    percent = data.get("percent")
                    if isinstance(percent, int) and 0 <= percent <= 100:
                        self.update_percent = percent
                        self.update_display("downloading", f"Downloading {percent}%")
                else:
                    result.update(data)

        def done(code, *_):
            if p is not self.update_job:
                return
            read()
            self.update_job = None
            p.deleteLater()
            if self.closing:
                return
            if installing:
                self.setEnabled(True)
            state = result.get("state") if code == 0 else "failed"
            version = result.get("version")
            if installing and state == "installed" and version == self.pending_version:
                self.prefs.remove("deferredUpdate")
                self.update_state = "installed"
                self.restart_after_exit = not WIN
                self.close()
            elif action == "pending" and state == "none":
                self.update_display("idle", VERSION)
            elif action == "check" and state == "current":
                self.show_update = False
                self.update_display("current", "Up to date")
            elif not installing and state == "ready" and version:
                self.pending_version = version
                self.show_update = manual or self.prefs.value("deferredUpdate", "") != version
                self.update_display("ready", "Update ready")
            elif action == "check" and previous_ready:
                self.show_update = previous_prompt
                self.update_display("ready", "Update ready")
            else:
                self.show_update = manual or installing
                self.update_display("failed", "Retry update")

        p.readyReadStandardOutput.connect(read)
        p.finished.connect(done)
        p.errorOccurred.connect(
            lambda e: done(-1) if e == QProcess.FailedToStart else None
        )
        p.start()

    def update_on_exit(self):
        if self.update_state == "installing":
            return False
        if self.update_job:
            proc, self.update_job = self.update_job, None
            proc.kill()
            proc.waitForFinished(1000)
            proc.deleteLater()
        return True
