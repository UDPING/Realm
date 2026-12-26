"""Realm for Windows and Linux. Qt owns presentation, IPC uses private process pipes."""

import json
import sys
import time
import traceback
from PySide6.QtCore import (
    QTimer,
    QSettings,
    QLockFile,
    QProcess,
    Qt,
    QUrl,
    QFileSystemWatcher,
)
from PySide6.QtGui import QShortcut, QIcon, QFontDatabase, QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QLineEdit,
    QMainWindow,
    QScrollArea,
    QMessageBox,
    QGraphicsOpacityEffect,
)
from screens import Screens
from updater import Updates, restart_linux
from dialogs import Dialogs
from integration import (
    Integration,
    ROOT,
    NODE,
    BIN,
    environment,
    focus,
    motion_enabled,
    desktop_dark,
)
from widgets import Canvas, Palette, ASSETS, font, animate


class Realm(QMainWindow, Screens, Dialogs, Integration, Updates):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Realm")
        self.setWindowIcon(QIcon(str(ASSETS / "realm.png")))
        self.prefs = QSettings(str(ROOT / "preferences.ini"), QSettings.IniFormat)
        self.draft = self.prefs.value("layout", "Mono")
        self.page = (
            "accounts"
            if self.draft in ("Mono", "Classic") and self.prefs.contains("layout")
            else "welcome"
        )
        if self.page == "welcome":
            self.draft = "Mono"
        self.previous_layout = self.draft
        self.folded = self.prefs.value("folded", False, type=bool)
        self.paused = self.searching = self.countdown = self.closing = False
        self.expanded = set()
        self.login_url = None
        self.link_copied = self.copied_login = False
        self.query = self.local_error = ""
        self.field = None
        self.offset = self.index = self.scroll = 0
        self.capacity = 1
        self.stripY = -100
        self.task = self.list_area = self.scroll_to = None
        self.values = {}
        self.timers = []
        self.state = dict(
            accounts=[],
            selected="first",
            connection="closed",
            busy="starting",
            error="",
        )
        self.motion = motion_enabled()
        self.area = QScrollArea(self)
        self.area.setFrameShape(QScrollArea.NoFrame)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setCentralWidget(self.area)
        self.setMinimumWidth(440)
        self.setMaximumWidth(760)
        try:
            width = int(self.prefs.value("width", 480))
        except (ValueError, TypeError, OverflowError):
            width = 480
        self.resize(max(440, min(760, width)), 340)
        self.apply_theme()
        self.preview_timer = self.ticker(3600, self.next_sample)
        self.poll_timer = self.ticker(3000, self.poll)
        self.clock_timer = self.ticker(1000, self.update_clocks)
        self.keys = []
        for key, fn in [
            ("Ctrl+,", self.settings),
            ("Ctrl+F", self.search),
            ("Ctrl+N", self.add),
            ("Ctrl+L", self.fold),
            ("Escape", self.back),
            ("Ctrl+W", self.close),
            ("Ctrl+Q", self.close),
            ("Return", self.accept_layout),
        ]:
            binding = QShortcut(key, self)
            binding.activated.connect(fn)
            self.keys.append(binding)
        self.process = QProcess(self)
        self.process.setProcessEnvironment(environment())
        self.process.readyReadStandardOutput.connect(self.receive)
        self.process.setStandardErrorFile(QProcess.nullDevice())
        self.process.errorOccurred.connect(
            lambda error: self.stopped() if error == QProcess.FailedToStart else None
        )
        self.process.finished.connect(self.stopped)
        self.init_updates()
        self.start()
        self.draw()
        self.watcher = QFileSystemWatcher([str(ROOT / "activate")], self)
        self.watcher.fileChanged.connect(self.reveal)
        QApplication.styleHints().colorSchemeChanged.connect(self.system_changed)

    @property
    def mono(self):
        return self.draft == "Mono"

    @property
    def busy(self):
        return self.state["busy"]

    @property
    def rows(self):
        return self.state["accounts"]

    @property
    def selected(self):
        return self.state["selected"]

    def reveal(self):
        # A second launch should preserve a maximized or snapped layout.
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    def start(self):
        if self.process.state() != QProcess.NotRunning:
            return
        self.state.update(busy="starting", error="")
        self.local_error = ""
        self.process.start(str(NODE), [str(BIN / "service.mjs"), str(ROOT)])

    def stopped(self, *_):
        if self.closing:
            return
        self.clear_login_link()
        self.state.update(busy="offline", connection="closed")
        for row in self.rows:
            row.update(stale=True, loading=False)
        if not self.local_error:
            self.local_error = "Account service stopped. Try restarting it."
        self.draw()

    def message(self, text):
        if self.closing:
            return
        self.local_error = text
        self.draw()

    def send(self, action, **fields):
        if self.process.state() == QProcess.Running:
            if action != "poll":
                self.local_error = ""
            if action == "open" and self.state["connection"] == "closed":
                self.state["busy"] = "open"
                self.draw()
            self.process.write(
                (json.dumps(dict(action=action, **fields)) + "\n").encode()
            )

    def copy_login_link(self):
        if not self.login_url or self.busy != "add":
            return
        clipboard = QApplication.clipboard()
        clipboard.setText(self.login_url)
        self.link_copied = self.copied_login = clipboard.text() == self.login_url
        if not self.link_copied:
            self.message("Couldn’t copy the link. Try again.")
            return
        self.draw()
        QTimer.singleShot(2000, self.reset_copy_feedback)

    def clear_login_link(self):
        if self.copied_login and self.login_url:
            clipboard = QApplication.clipboard()
            if clipboard.text() == self.login_url:
                clipboard.clear()
        self.login_url = None
        self.link_copied = self.copied_login = False

    def reset_copy_feedback(self):
        if self.link_copied and not self.closing:
            self.link_copied = False
            self.draw()

    def receive(self):
        redraw = False
        duration = 0
        while self.process.canReadLine():
            msg = json.loads(bytes(self.process.readLine()))
            if "fatal" in msg:
                self.message(msg["fatal"])
                continue
            if "browser" in msg:
                if self.busy == "add":
                    self.login_url = msg["browser"]
                    if not QDesktopServices.openUrl(QUrl(self.login_url)):
                        self.local_error = "Copy the link and open it in a browser on this device."
                    redraw = True
                continue
            if "focus" in msg:
                try:
                    focus(
                        msg["focus"],
                        lambda: self.message("Use the task switcher to return to Codex.")
                        if not self.closing else None,
                    )
                except Exception:
                    self.message("Use the task switcher to return to Codex.")
                continue
            if self.state == msg:
                continue
            changed = self.selected != msg["selected"]
            poll = (self.busy and not msg["busy"]) or self.state["connection"] != msg[
                "connection"
            ]
            ids = {a["id"] for a in msg["accounts"]}
            self.expanded.intersection_update(ids)
            for key in self.values.keys() - ids - {"main"}:
                del self.values[key]
            if changed or len(self.rows) != len(msg["accounts"]):
                duration = 240
            elif self.busy != msg["busy"]:
                duration = 200
            if msg["busy"] != "add":
                self.clear_login_link()
            self.state = msg
            if changed:
                self.expanded.clear()
                self.searching = False
                self.query = ""
                self.countdown = False
                index = next(
                    (i for i, a in enumerate(self.rows) if a["id"] == self.selected), 0
                )
                if not self.offset <= index < self.offset + self.capacity:
                    self.offset = index
            if poll:
                QTimer.singleShot(1, self.poll)
            if (
                not self.isVisible()
                and self.state["connection"] == "closed"
                and not self.closing
                and self.testAttribute(Qt.WA_WState_ExplicitShowHide)
            ):
                QTimer.singleShot(1, self.close_if_hidden)
            redraw = redraw or self.page != "welcome" or bool(msg.get("error"))
        if redraw:
            self.draw(duration)

    def close_if_hidden(self):
        if not self.isVisible() and self.state["connection"] == "closed" and not self.busy:
            if self.state.get("error"):
                self.reveal()
            else:
                self.close()

    def ticker(self, ms, fn):
        timer = QTimer(self)
        timer.timeout.connect(fn)
        timer.start(ms)
        return timer

    def sync_timers(self):
        visible = self.isVisible() and not self.isMinimized()
        preview = self.page != "accounts" and self.motion and not self.paused
        for timer, enabled in (
            (self.preview_timer, preview),
            (self.poll_timer, self.page != "welcome"),
            (self.clock_timer, bool(self.timers)),
        ):
            if visible and enabled:
                if not timer.isActive():
                    timer.start()
            else:
                timer.stop()

    def hideEvent(self, event):
        super().hideEvent(event)
        for timer in (self.preview_timer, self.poll_timer, self.clock_timer):
            timer.stop()


    def showEvent(self, event):
        super().showEvent(event)
        self.sync_timers()
        self.update_clocks()
        QTimer.singleShot(0, self.poll)

    def poll(self):
        if (
            self.page != "welcome"
            and self.update_state not in ("installing", "installed")
            and self.isVisible()
            and not self.isMinimized()
            and not self.busy
        ):
            self.send("poll", interval=int(self.prefval("interval")))

    def update_clocks(self):
        for label, epoch in self.timers:
            secs = max(0, int(epoch - time.time()))
            label.setText(
                f"{secs // 3600}:{secs // 60 % 60:02}:{secs % 60:02}"
                if secs
                else "Due now"
            )

    def prefval(self, key):
        options = {
            "theme": ["system", "light", "dark"],
            "density": ["automatic", "comfortable", "compact"],
            "interval": ["60", "30", "300"],
        }[key]
        value = self.prefs.value(key, options[0])
        return value if value in options else options[0]

    def pref(self, key, value):
        self.prefs.setValue(key, value)
        if key == "theme":
            self.apply_theme()
        self.draw(200)
        if key == "interval":
            self.poll()

    def apply_theme(self):
        choice = self.prefval("theme")
        dark = choice == "dark" or (choice == "system" and desktop_dark())
        self.t = t = Palette(dark)
        self.setStyleSheet(f"""QMainWindow,QDialog,QMessageBox,QScrollArea,QScrollArea>QWidget>QWidget{{background:{t.bg};color:{t.ink}}}
          QLabel,QCheckBox{{color:{t.ink}}}
          QLineEdit{{border-radius:10px;padding:0 10px;color:{t.ink};background:{t.card};border:1px solid {t.line}}}
          QLineEdit:focus{{border-color:{t.sub}}}
          QScrollBar:vertical{{background:transparent;width:12px}}
          QScrollBar::handle:vertical{{background:{t.sub};border-radius:4px;margin:2px;min-height:16px}}
          QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{{height:0}}""")

    def system_changed(self, *_):
        if self.prefval("theme") == "system":
            self.apply_theme()
            self.draw()

    def sample(self, index, manual=False):
        if manual:
            self.paused = True
        self.index = index
        self.draw(420)

    def next_sample(self):
        if (
            self.page != "accounts"
            and not self.paused
            and self.motion
            and self.isActiveWindow()
        ):
            self.sample((self.index + 1) % 3)

    def pause(self):
        self.paused = not self.paused
        self.draw()

    def layout_changed(self, layout):
        self.draft = layout
        if self.page == "settings":
            self.prefs.setValue("layout", layout)
        self.expanded.clear()
        self.draw(420)

    def accept_layout(self):
        if self.page == "welcome":
            self.prefs.setValue("layout", self.draft)
            self.page = "accounts"
            self.draw(180)
            self.poll()

    def settings(self):
        if self.page == "accounts":
            self.page = "settings"
            self.draw(180)

    def back(self):
        if self.page == "settings":
            self.page = "accounts"
        elif self.busy == "add":
            return self.send("cancel")
        elif self.searching:
            self.searching, self.query = False, ""
        elif self.show_update:
            return self.later()
        else:
            return
        self.draw(180)

    def search(self):
        if self.page != "accounts":
            return
        self.searching = True
        self.draw(180)
        self.field.setFocus()
        self.field.selectAll()

    def filter(self, text):
        self.query = text
        self.scroll = 0
        if self.list_area:
            self.list_area.verticalScrollBar().setValue(0)
        self.draw()

    def fold(self):
        if self.page != "accounts" or self.searching or len(self.rows) < 2:
            return
        self.folded = not self.folded
        self.prefs.setValue("folded", self.folded)
        self.draw(180)

    def toggle_count(self):
        self.countdown = not self.countdown
        self.draw()

    def shift(self, d):
        self.offset += self.capacity * d
        self.draw(200)

    def wheelEvent(self, event):
        if (
            abs(event.position().y() - self.stripY - 24) < 28
            and self.mono
            and len(self.rows) > self.capacity
        ):
            amount = event.angleDelta().x() or event.angleDelta().y()
            if amount:
                self.shift(-1 if amount > 0 else 1)
        else:
            super().wheelEvent(event)

    def expand(self, a):
        key = a["id"]
        if key in self.expanded:
            self.expanded.remove(key)
        else:
            if self.mono:
                self.expanded.clear()
            self.expanded.add(key)
            self.scroll_to = key
        self.draw(180)

    def activate(self, a):
        if self.busy or a["id"] == self.selected:
            return
        if a.get("signedIn") is False:
            return self.message("Sign in to this account again.")
        if self.state["connection"] != "connected":
            return self.message(
                "Open Codex with the switcher using the top left button."
            )
        self.send("select", id=a["id"])

    def add(self):
        if self.page == "accounts" and not self.busy:
            self.send("add")

    def dismiss(self):
        self.local_error = ""
        if self.busy == "offline":
            self.start()
        else:
            self.send("dismiss")
        self.draw()

    def draw(self, duration=0):
        self.update_control = self.update_title = None
        if self.list_area is not None:
            self.scroll = self.list_area.verticalScrollBar().value()
        self.list_area = None
        self.stripY = -100
        self.timers = []
        old = self.area.widget()
        # Keep the window's focus chain while a dialog or another app has focus.
        active = self.focusWidget()
        editing = isinstance(active, QLineEdit) and old and old.isAncestorOf(active)
        if not self.searching or self.page != "accounts":
            self.field = None
        focused = (
            active.accessibleName()
            if active and old and old.isAncestorOf(active)
            else ""
        )
        c = Canvas(self.t)
        h = (
            self.accounts(c)
            if self.page == "accounts"
            else self.picker(c, self.page == "settings")
        )
        error = self.local_error or self.state.get("error")
        if error:
            label = c.label(18, h, self.width() - 86, 50, "", 12, 400, color=self.t.sub)
            label.setWordWrap(True)
            label.setText(error)
            label.setToolTip(error)
            c.button(
                self.width() - 56,
                h + 8,
                36,
                32,
                self.dismiss,
                symbol="reset" if self.busy == "offline" else "cross",
                tip="Restart" if self.busy == "offline" else "Dismiss",
            )
            h += 58
        self.update_clocks()
        target = min(h, self.screen().availableGeometry().height() - 74)
        c.setFixedSize(self.width(), h)
        if old:
            self.area.takeWidget()
            old.hide()
            old.deleteLater()
        self.area.setWidget(c)
        c.setAutoFillBackground(False)
        c.show()
        self.sync_timers()
        if (
            self.isVisible()
            and self.y() + target + 48 > self.screen().availableGeometry().bottom()
        ):
            self.move(
                self.x(),
                max(
                    self.screen().availableGeometry().top(),
                    self.screen().availableGeometry().bottom() - target - 48,
                ),
            )
        self.setFixedHeight(target)
        if editing and self.searching and self.page == "accounts":
            self.field.setFocus()
        elif focused:
            for child in c.findChildren(QWidget):
                if child.accessibleName() == focused:
                    child.setFocus(Qt.OtherFocusReason)
                    break
        if duration and self.motion and self.isVisible():
            effect = QGraphicsOpacityEffect(c)
            c.setGraphicsEffect(effect)
            effect.setOpacity(0.68)
            c.fade = animate(
                c,
                duration,
                lambda t: effect.setOpacity(0.68 + 0.32 * t),
                ease_in=duration == 180,
            )
            c.fade.finished.connect(lambda: c.setGraphicsEffect(None))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "t") and event.oldSize().width() != self.width():
            QTimer.singleShot(0, self.draw)

    def closeEvent(self, event):
        # A launch may still be resolving the companion. Never detach its
        # gateway while the child is starting.
        if (self.state["connection"] == "connected" or self.busy == "open") and not self.closing:
            self.hide()
            event.ignore()
            return
        if not self.update_on_exit():
            event.ignore()
            return
        self.closing = True
        self.clear_login_link()
        if self.watcher.files():
            self.watcher.removePaths(self.watcher.files())
        if self.task is not None:
            self.task.kill()
            self.task.waitForFinished(1500)
        self.prefs.setValue("width", self.width())
        self.prefs.sync()
        if self.process.state() != QProcess.NotRunning:
            self.send("quit")
            self.process.closeWriteChannel()
            if not self.process.waitForFinished(4000):
                self.process.kill()
        event.accept()


def linux_event_loop(app, ui):
    # A KeyboardInterrupt crossing a Qt callback can abort the frozen app.
    # Wake the event loop without polling and run the normal close handler there.
    import os
    import signal
    from PySide6.QtCore import QSocketNotifier

    read_fd, write_fd = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)
    notifier = QSocketNotifier(read_fd, QSocketNotifier.Type.Read)
    watched = (signal.SIGINT, signal.SIGTERM)

    def handle_signal(*_):
        pending = os.read(read_fd, 4096)
        if any(sig in pending for sig in watched) and not ui.closing:
            ui.close()

    notifier.activated.connect(handle_signal)
    previous = signal.set_wakeup_fd(write_fd)
    handlers = {}
    try:
        for sig in watched:
            handlers[sig] = signal.signal(sig, lambda *_: None)
        return app.exec()
    finally:
        notifier.setEnabled(False)
        signal.set_wakeup_fd(previous)
        for sig, handler in handlers.items():
            signal.signal(sig, handler)
        os.close(read_fd)
        os.close(write_fd)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Realm")
    app.setDesktopFileName("realm-native")
    app.setStyle("Fusion")
    for face in ASSETS.glob("Interface*.ttf"):
        QFontDatabase.addApplicationFont(str(face))
    app.setFont(font())
    ROOT.mkdir(exist_ok=True, parents=True, mode=0o700)
    lock = QLockFile(str(ROOT / "instance.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(150):
        (ROOT / "activate").touch()
        return 0
    (ROOT / "activate").touch()
    ui = Realm()
    ui.show()
    try:
        result = linux_event_loop(app, ui) if sys.platform == "linux" else app.exec()
    finally:
        lock.unlock()
    if ui.restart_after_exit and not restart_linux(ui.update_target):
        QMessageBox.warning(None, "Realm", "Realm was updated. Open it again to continue.")
    return result


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        traceback.print_exc()
        if QApplication.instance():
            QMessageBox.critical(None, "Realm", str(exc))
        sys.exit(1)
