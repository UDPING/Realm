"""Keep release downloads separate from account operations and the companion."""

import json
import os
import platform
import sys
import time
from PySide6.QtCore import QProcess, QTimer
from integration import BIN, NODE, ROOT, WIN, environment

VERSION = "1.6.1"


class Updates:
    def init_updates(self):
        self.update_job = None
        self.update_state = "idle"
        self.update_label = VERSION
        portable = bool(os.environ.get("APPIMAGE"))
        if WIN:
            self.update_target = "windows"
        elif platform.machine().lower() in ("arm64", "aarch64"):
            self.update_target = "armimage" if portable else "armdeb"
        else:
            self.update_target = "appimage" if portable else "deb"
        self.pending_version = ""
        self.manual_update = False
        self.update_enabled = self.prefs.value("updates", True, type=bool)
        self.packaged = getattr(sys, "frozen", False) or (
            WIN and os.path.basename(sys.executable).lower() == "realm.exe"
        )
        if self.packaged:
            QTimer.singleShot(8500, self.auto_update)
            self.ticker(60000, self.auto_update)

    def update_display(self, state, label):
        self.update_state = state
        self.update_label = label
        if self.page == "settings" and not self.closing:
            self.draw()

    def toggle_updates(self):
        self.update_enabled = not self.update_enabled
        self.prefs.setValue("updates", self.update_enabled)
        self.draw()
        if self.update_enabled and self.packaged:
            self.auto_update()

    def auto_update(self):
        if (
            self.closing
            or not self.update_enabled
            or self.update_job
            or self.update_state == "installed"
        ):
            return
        if self.update_state == "ready":
            if (
                not WIN
                and self.safe_update()
                and (self.update_target not in ("deb", "armdeb") or self.isActiveWindow())
            ):
                self.run_update("apply")
            return
        elapsed = time.time() - self.prefs.value("lastUpdateCheck", 0, type=float)
        interval = 3600 if self.update_state == "failed" else 21600
        if (
            elapsed < 0
            or elapsed >= interval
            or (
                WIN
                and (ROOT / "updates/windows.json").exists()
                and self.update_state == "idle"
            )
        ):
            self.run_update("check")

    def safe_update(self):
        return (
            not self.busy
            and not self.task
            and self.state["connection"] == "closed"
            and not self.closing
        )

    def update_clicked(self):
        if self.update_state == "ready":
            if not self.safe_update():
                return self.update_display("ready", "Waiting for idle")
            if WIN:
                self.manual_update = True
                self.close()
            else:
                self.run_update("apply")
        elif self.update_state == "installed":
            self.close()
        elif not self.update_job:
            self.run_update("check")

    def update_process(self, action):
        p = QProcess(self)
        env = environment()
        env.remove("CODEX_HOME")
        p.setProcessEnvironment(env)
        p.setProgram(str(NODE))
        p.setArguments([str(BIN / "update.mjs"), self.update_target, str(ROOT), action])
        p.setStandardErrorFile(QProcess.nullDevice())
        return p

    def run_update(self, action):
        if self.closing or self.update_job:
            return
        if action == "check":
            self.prefs.setValue("lastUpdateCheck", time.time())
        p = self.update_job = self.update_process(action)
        self.update_display(
            "working", "Checking…" if action == "check" else "Installing…"
        )
        result = {}

        def read():
            while p.canReadLine():
                try:
                    data = json.loads(bytes(p.readLine()))
                except (ValueError, TypeError):
                    continue
                if data.get("state") == "downloading":
                    self.update_display("working", str(data["percent"]) + "%")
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
            state = result.get("state")
            self.pending_version = result.get("version", "")
            if code or state not in ("ready", "current", "installed"):
                self.update_display("failed", "Retry")
            elif state == "current":
                self.update_display(state, "Up to date")
            elif state == "installed":
                self.update_display(state, "On next launch")
            else:
                self.update_display(
                    state,
                    "Install on quit" if WIN else "Install " + self.pending_version,
                )
                if self.update_enabled and not WIN:
                    QTimer.singleShot(0, self.auto_update)

        p.readyReadStandardOutput.connect(read)
        p.finished.connect(done)
        p.errorOccurred.connect(
            lambda e: done(-1) if e == QProcess.FailedToStart else None
        )
        p.start()

    def update_on_exit(self):
        if self.update_job:
            if self.update_label == "Installing…":
                return False
            self.update_job.kill()
            self.update_job.waitForFinished(1000)
        if (
            WIN
            and self.update_state == "ready"
            and self.safe_update()
            and (self.update_enabled or self.manual_update)
        ):
            proc = self.update_process("apply")
            proc.start()
            if not proc.waitForFinished(10000) or proc.exitCode() != 0:
                proc.kill()
                self.update_display("failed", "Retry")
                return False
        return True
