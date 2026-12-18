"""Exercise identical native widgets on both platforms. Only disposable data."""

import os, tempfile, sys, time, traceback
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
from widgets import Button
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

    # Incomplete server responses must not move weekly readings to the 5-hour column.
    row = rows[2]
    original = deepcopy(row)
    row.update(limits=row["limits"][1:], stale=True)
    ui.draw()
    capture("Partial")
    labels = {l.accessibleName(): l for l in ui.findChildren(QLabel) if l.isVisible()}
    hourly = labels["5-hour remaining, unavailable"]
    weekly = labels["Weekly remaining, 32%"]
    assert hourly.x() < weekly.x()
    assert hourly.text() == "—" and weekly.text() == "32%"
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
