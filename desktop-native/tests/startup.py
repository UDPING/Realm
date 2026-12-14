"""Run from the staged directory; real private pipes and CLI with no existing credentials."""

import sys, os, tempfile, time, traceback, json
from pathlib import Path
from uuid import uuid4

root = Path(tempfile.mkdtemp(prefix="realm-qa-"))
os.environ["REALM_DATA_HOME"] = str(root)
os.environ["CODEX_HOME"] = str(root / "empty")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from realm import *
from widgets import Button

(root / "activate").touch()
(root / "empty").mkdir()
errors = []


def hook(*error):
    traceback.print_exception(*error)
    errors.append(error)


sys.excepthook = hook
app = QApplication([])
app.setStyle("Fusion")
for face in ASSETS.glob("Interface*.ttf"):
    QFontDatabase.addApplicationFont(str(face))
app.setFont(font())


def wait(f=lambda: False, seconds=0.52, check=False):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        app.processEvents()
        if f():
            return
        time.sleep(0.012)
    assert not check, "Timed out"


def button(name):
    return next(
        b for b in ui.findChildren(Button) if b.isVisible() and b.text() == name
    )


def run():
    global ui
    ui = Realm()
    ui.show()
    ui.raise_()
    ui.activateWindow()
    wait(lambda: not ui.busy, 15, True)
    print("Connected service, motion", ui.motion, flush=True)
    ui.motion = True
    button("Classic").click()
    wait()
    button("Mono").click()
    wait()
    ui.sample(1)
    wait()
    ui.accept_layout()
    wait()
    assert ui.page == "accounts"
    ui.settings()
    wait()
    ui.pref("theme", "dark")
    ui.pref("density", "compact")
    ui.pref("interval", "30")
    ui.layout_changed("Classic")
    wait()
    ui.back()
    wait()
    ui.search()
    wait()
    ui.field.insert("Account")
    wait()
    assert ui.query == "Account" and ui.focusWidget() == ui.field
    if ui.isActiveWindow():
        assert ui.field.hasFocus()
    ui.field.setSelection(1, 3)
    ui.draw()
    assert ui.field.selectedText() == "cco"
    ui.field.insert("cces")
    assert ui.query == "Accesunt"
    ui.field.undo()
    assert ui.query == "Account"
    ui.back()
    ui.close()
    wait()
    uid = str(uuid4())
    # A single non-workspace profile with no credentials exercises the actual helper.
    (root / "accounts.json").write_text(
        json.dumps(
            {
                "active": "first",
                "accounts": [
                    {"id": "first", "name": "ChatGPT account", "plan": ""},
                    {"id": uid, "name": "user@example.invalid", "plan": "plus"},
                ],
            }
        )
    )
    ui = Realm()
    ui.show()
    assert ui.page == "accounts" and not ui.mono
    assert (
        ui.prefval("theme") == "dark"
        and ui.prefval("interval") == "30"
        and ui.prefval("density") == "compact"
    )
    wait(lambda: len(ui.rows) == 2 and ui.rows[-1].get("signedIn") is False, 25, True)
    ui.close()
    assert not errors
    assert not list((root / "empty").iterdir())
    print("PASS", flush=True)


try:
    run()
finally:
    if "ui" in globals():
        ui.close()
    if not errors:
        import shutil

        shutil.rmtree(root, ignore_errors=True)
