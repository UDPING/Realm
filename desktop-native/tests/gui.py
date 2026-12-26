"""Exercise identical native widgets on both platforms. Only disposable data."""

import json, os, tempfile, sys, time, traceback
from pathlib import Path
from copy import deepcopy
from unittest.mock import patch

root = Path(tempfile.mkdtemp())
os.environ["REALM_DATA_HOME"] = str(root)
os.environ["CODEX_HOME"] = str(root / "empty")
os.environ["QT_REDUCE_MOTION"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from realm import *
from screens import SAMPLES
from widgets import Button, Gauge
from PySide6.QtWidgets import QPushButton, QLabel

out = Path(sys.argv[1])
out.mkdir(exist_ok=True)
errors = []


def crash(*args):
    traceback.print_exception(*args)
    errors.append(args)


sys.excepthook = crash
app = QApplication([])
app.setStyle("Fusion")
app.setFont(font())
for face in ASSETS.glob("Interface*.ttf"):
    QFontDatabase.addApplicationFont(str(face))


class Test(Realm):
    def start(self):
        pass

    def send(self, action, **kw):
        self.sent = (action, kw)


def pump():
    for _ in range(4):
        app.processEvents()


def buttons():
    return [b for b in ui.findChildren(QPushButton) if b.isVisible()]


def click(name):
    for b in buttons():
        if b.accessibleName() == name or b.text() == name:
            assert b.isEnabled(), name
            b.click()
            pump()
            return
    raise AssertionError((name, [b.accessibleName() for b in buttons()]))


def capture(name):
    pump()
    # Exclude incidental pointer hover in side-by-side comparisons.
    for b in buttons():
        if isinstance(b, Button):
            b.transition.stop()
            b.progress(0)
    ui.grab().save(str(out / (name + ".png")))
    print(name, ui.size(), flush=True)


def visible_labels():
    return [label for label in ui.findChildren(QLabel) if label.isVisible()]


def reading(name):
    return next(label for label in visible_labels() if label.accessibleName() == name)


def check_single_limits(rows):
    # Only the reported windows determine the shape, even on the same Pro account.
    row = rows[2]
    ui.state.update(selected=row["id"])
    for layout, gap, width in (("Mono", 24, 114), ("Classic", 18, 104)):
        ui.draft = layout
        ui.draw()
        capture("Weekly" + layout)
        ring = next(b for b in buttons() if isinstance(b, Gauge) and b.width() > 50)
        assert ring.amounts == {1: 32} and "5-hour" not in ring.accessibleName()
        number = reading("Weekly remaining, 32%")
        assert number.width() == width and number.x() - ring.x() - ring.width() + 3 == gap
        assert ring.x() + 3 + number.x() + width == ui.width()
        assert not any(l.text() == "5-hour" for l in visible_labels())
        ring.click()
        pump()
        assert len(ui.timers) == 1 and ui.timers[0][1] == row["limits"][0]["resetsAt"]
        ui.toggle_count()

    ui.state.update(selected="first")
    ui.expanded.clear()
    ui.draw()
    capture("WeeklyMixed")
    assert reading("Weekly remaining, 32%").x() == reading("Weekly remaining, 85%").x()
    assert not any(l.text() == "—" for l in visible_labels())
    ui.state.update(accounts=[rows[0], row])
    ui.draw()
    pump()
    assert "5h" not in [l.text() for l in visible_labels()]
    assert "Week" in [l.text() for l in visible_labels()]
    ui.state.update(accounts=[dict(row, plan="Plus", limits=[dict(label="5-hour", remaining=0)])],
                    selected=row["id"])
    ui.draw()
    pump()
    assert reading("5-hour remaining, 0%")
    assert not any(l.text() == "Weekly" for l in visible_labels())
    assert next(b for b in buttons() if isinstance(b, Gauge)).amounts == {0: 0}
    ui.state.update(accounts=rows, selected="first")
    ui.draft = "Mono"
    ui.expanded.add(row["id"])


def check_updates():
    # Exercise the actual asynchronous Qt process reader with disposable output.
    # This helper never downloads, installs, or launches a real application.
    replies = []
    actions = []

    def helper(action):
        actions.append(action)
        data = "\n".join(json.dumps(msg) for msg in replies)
        p = QProcess(ui)
        p.setProgram(sys.executable)
        p.setArguments(["-IB", "-c", f"print({data!r})"])
        return p

    def finish():
        deadline = time.monotonic() + 15
        while ui.update_job and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        assert ui.update_job is None
        pump()

    with patch.object(ui, "update_process", side_effect=helper):
        assert ui.update_control is None
        ui.update_percent = 20
        ui.update_display("downloading", "Downloading 20%")
        control = ui.update_control
        ui.update_percent = 45
        ui.update_display("downloading", "Downloading 45%")
        assert ui.update_control is control and control.toolTip() == "Downloading 45%"
        capture("Downloading")
        click("Downloading 45%")
        assert ui.show_update and ui.update_title.text() == "Downloading 45%"
        click("Hide")
        assert not ui.show_update
        ui.update_display("idle", "Idle")
        ready = dict(state="ready", version="2.1.0")
        replies.extend([dict(state="downloading", percent=85), ready])
        ui.auto_update()
        ui.auto_update()
        finish()
        assert actions == ["check"] and ui.show_update
        assert not next(b for b in buttons() if b.text() == "Restart to Update").isEnabled()
        ui.restart_to_update()
        assert actions == ["check"]
        capture("UpdateConnected")
        click("Later")
        assert not ui.show_update and ui.update_on_exit()
        ui.auto_update()
        assert actions == ["check"]
        ui.state["connection"] = "closed"
        ui.update_display("idle", "Idle")
        replies[:] = [ready]
        ui.restore_update()
        finish()
        assert actions[-1] == "pending" and not ui.show_update
        capture("UpdateDeferred")
        click("Review update")
        capture("UpdateReady")
        replies[:] = [dict(state="failed")]
        click("Restart to Update")
        finish()
        assert actions[-1] in ("restart", "apply") and ui.isEnabled()
        assert ui.update_state == "failed" and ui.show_update
        capture("UpdateFailed")
        replies[:] = [dict(state="current")]
        click("Retry")
        finish()
        assert ui.update_control is None
        assert actions[-1] == "check"
        ui.state["connection"] = "connected"
        ui.prefs.remove("deferredUpdate")


def run():
    global ui
    (root / "activate").touch()
    ui = Test()
    ui.pref("theme", "dark")
    ui.show()
    capture("Welcome")
    click("Preview marin")
    assert ui.index == 1
    click("Classic")
    capture("Preview")
    click("Mono")
    click("Use Mono  →")
    rows = deepcopy(SAMPLES)
    for a, name, plan, v in zip(
        rows,
        ("Alex Chen", "Jules Park", "Morgan Lee"),
        ("Plus", "Free", "Pro"),
        ((76, 58), (42, 85), (93, 32)),
    ):
        a.update(
            displayName=name,
            plan=plan,
            name=name.split()[0].lower() + "@example.com",
            signedIn=True,
            updated=1700000000000,
        )
        a["email"] = a["name"]
        for m, amount, label in zip(a["limits"], v, ["Sun 18:02", "Thu 14:25"]):
            m.update(remaining=amount, reset=label, resetsAt=time.time() + 120)
    rows[0]["id"] = "first"
    rows[2].update(banked=1, creditID="test", canRedeem=True)
    ui.state.update(accounts=rows, connection="connected", busy="")
    ui.resize(440, ui.height())
    ui.draw()
    capture("Mono")
    check_updates()
    assert ui.poll_timer.isActive() and not ui.preview_timer.isActive()
    ui.hide()
    assert not any(t.isActive() for t in (ui.poll_timer, ui.preview_timer, ui.clock_timer))
    ui.show()
    assert ui.poll_timer.isActive()
    ui.raise_()
    ui.activateWindow()
    app.processEvents()
    click("jules@example.com")
    assert ui.sent == ("select", dict(id="marin"))
    click("Details for morgan@example.com")
    capture("Expanded")
    assert ui.t.bg == "#111111"
    assert reading("5-hour remaining, 93%").x() < reading("Weekly remaining, 32%").x()

    row = rows[2]
    original = deepcopy(row)
    row.update(limits=row["limits"][1:])
    check_single_limits(rows)
    row.update(stale=True)
    ui.draw()
    capture("Partial")
    assert not any("unavailable" in l.accessibleName() for l in visible_labels())
    assert reading("Weekly remaining, 32%").text() == "32%"
    assert next(l for l in visible_labels() if l.text() == "Resets Thu 14:25").width() > 300
    assert not next(b for b in buttons() if b.text() == "Use reset…").isEnabled()
    row.update(email="different@example.com", stale=False)
    ui.draw()
    pump()
    assert not any(b.text() == "Use reset…" for b in buttons())
    row.update(limits=[], signedIn=False, banked=0)
    ui.draw()
    capture("Expired")
    for target in (row["name"], "Switch to " + row["name"]):
        assert not next(b for b in buttons() if b.accessibleName() == target).isEnabled()
    assert not any(b.text() == "Use reset…" for b in buttons())
    row.clear()
    row.update(original)
    ui.draw()
    pump()

    def close_dialog():
        d = QApplication.activeModalWidget()
        d.grab().save(str(out / "Confirm.png"))
        d.reject()

    QTimer.singleShot(10, close_dialog)
    click("Review one reset for morgan@example.com")
    assert ui.sent[0] != "redeem"

    def approve():
        d = QApplication.activeModalWidget()
        next(b for b in d.findChildren(Button) if b.text() == "Use 1 reset").click()

    QTimer.singleShot(20, approve)
    click("Review one reset for morgan@example.com")
    assert ui.sent == (
        "redeem",
        dict(id="design", email="morgan@example.com", banked=1, creditID="test"),
    )
    ui.expand(rows[2])
    ui.toggle_count()
    capture("Countdown")
    ui.toggle_count()
    click("Settings (Ctrl+,)")
    ui.sample(0, manual=False)
    capture("Settings")
    click("Classic")
    click("Appearance light")
    ui.motion = True
    ui.paused = False
    ui.draw()
    capture("Light")
    ui.motion = False
    click("Appearance dark")
    click("Back (Esc)")
    capture("Classic")
    click("Expand")
    capture("Detail")
    assert all("Review one reset" not in b.accessibleName() for b in buttons())

    def reject_removal():
        dialog = QApplication.activeModalWidget()
        dialog.grab().save(str(out / "Remove.png"))
        dialog.reject()

    before = ui.sent
    QTimer.singleShot(30, reject_removal)
    click("Remove account")
    assert ui.sent == before
    click("Collapse")
    click("Find accounts (Ctrl+F)")
    ui.filter(rows[0]["displayName"].upper())
    assert not any(label.text() == "No matching accounts" for label in ui.area.widget().findChildren(QLabel))
    ui.filter("a missing account")
    capture("Search")
    click("Clear search")
    ui.back()
    ui.fold()
    capture("Fold")
    ui.fold()
    ui.state["accounts"] += [
        dict(rows[1], id=str(i), name="extra" + str(i) + "@example.com")
        for i in range(9)
    ]
    ui.draw()
    capture("Many")
    ui.settings()
    ui.layout_changed("Mono")
    ui.back()
    click("More accounts")
    assert ui.offset > 0
    click("Previous accounts")
    assert ui.offset == 0
    del rows[0]["displayName"]
    ui.draw()

    def save():
        d = QApplication.activeModalWidget()
        d.findChild(QLineEdit).setText("Local")
        d.grab().save(str(out / "Edit.png"))
        next(b for b in d.findChildren(Button) if b.text() == "Save").click()

    QTimer.singleShot(10, save)
    click("Edit account name in Realm")
    assert ui.prefs.value(ui.alias_key(rows[0])) == "Local"
    ui.search()
    ui.filter("local")
    assert not any(label.text() == "No matching accounts" for label in ui.area.widget().findChildren(QLabel))
    ui.back()
    ui.state.update(busy="add")
    ui.draw()
    capture("SignIn")
    assert not any(b.text() == "Copy link" for b in buttons())
    # Leave the desktop clipboard and browser untouched, even on real VMs.
    with patch.object(QApplication, "clipboard") as clipboard:
        with patch.object(ui, "process") as process, patch.object(
            QDesktopServices, "openUrl", return_value=False
        ) as browser:
            process.canReadLine.side_effect = [True, False]
            process.readLine.return_value = b'{"browser":"https://auth.openai.com/example"}'
            ui.receive()
            browser.assert_called_once()
            assert ui.login_url == "https://auth.openai.com/example"
            assert "Copy the link" in ui.local_error
            assert ui.busy == "add"
            ui.local_error = ""
        ui.draw()
        capture("CopyLink")
        clipboard.return_value.text.return_value = ui.login_url
        click("Copy link")
        clipboard.return_value.setText.assert_called_once_with(ui.login_url)
        assert any(b.text() == "Copied" for b in buttons())
        ui.reset_copy_feedback()
        pump()
        assert any(b.text() == "Copy link" for b in buttons())
        ui.back()
        assert ui.sent == ("cancel", {})
        ui.state.update(busy="cancelling")
        ui.draw()
        pump()
        assert not any(b.text() in ("Copy link", "Copied") for b in buttons())
        ui.copy_login_link()
        assert clipboard.return_value.setText.call_count == 1
        clipboard.return_value.text.return_value = "something else"
        ui.clear_login_link()
        clipboard.return_value.clear.assert_not_called()
        assert ui.login_url is None
    ui.state.update(busy="", error="Could not update accounts.")
    ui.draw()
    capture("Error")
    click("Dismiss")
    assert ui.sent == ("dismiss", {})
    ui.state.update(connection="closed")
    ui.close()
    ui = Test()
    assert ui.page == "accounts" and ui.mono and ui.prefval("theme") == "dark"
    ui.close()
    if errors:
        raise RuntimeError("Qt errors")
    print("PASS")


run()
