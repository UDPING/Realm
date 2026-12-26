"""Run with PySide6 on Linux. No real desktop programs or network required."""

import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication, QEvent, QProcess

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from integration import companion_format, focus
from updater import restart_linux


class DesktopIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def test_restart_appimage(self):
        with tempfile.TemporaryDirectory() as tmp:
            program = Path(tmp) / "Realm Test.AppImage"
            marker = Path(tmp) / "restarted"
            program.write_text(
                '#!/bin/sh\n'
                '[ -z "$APPIMAGE$APPDIR$_PYI_SAMPLE" ] || exit 1\n'
                'printf %s "$PYINSTALLER_RESET_ENVIRONMENT" > restarted\n'
            )
            program.chmod(0o700)
            with patch.dict(os.environ, {
                "APPIMAGE": str(program), "APPDIR": tmp, "_PYI_SAMPLE": "stale",
            }, clear=True):
                self.assertTrue(restart_linux("armimage"))
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and not (marker.exists() and marker.stat().st_size):
                time.sleep(.01)
            self.assertEqual(marker.read_text(), "1")

    def await_focus(self, expect_failure=False):
        start = time.monotonic()
        failed = []
        focus(43, lambda: failed.append(True))
        self.assertLess(time.monotonic() - start, .25)
        while self.app.findChildren(QProcess) and time.monotonic() - start < 4:
            self.app.processEvents()
            self.app.sendPostedEvents(None, QEvent.DeferredDelete)
            time.sleep(.01)
        self.assertFalse(self.app.findChildren(QProcess))
        self.assertEqual(failed, [True] if expect_failure else [])

    def test_unavailable_window_feedback(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
            os.environ, {"PATH": tmp, "DISPLAY": ":99"}, clear=True
        ):
            self.await_focus(expect_failure=True)
            executable = Path(tmp) / "wmctrl"
            executable.write_text("#!/bin/sh\necho '0x12 0 42 other'\n")
            executable.chmod(0o700)
            self.await_focus(expect_failure=True)

    def test_wayland_focus(self):
        for tool, variable, command in [
            ("hyprctl", "HYPRLAND_INSTANCE_SIGNATURE", 'dispatch hl.dsp.focus({ window = "pid:43" })'),
            ("swaymsg", "SWAYSOCK", "[pid=43] focus"),
        ]:
            with self.subTest(tool), tempfile.TemporaryDirectory() as tmp, patch.dict(
                os.environ, {"PATH": tmp, variable: "test", "WAYLAND_DISPLAY": "wayland-0"},
                clear=True,
            ):
                executable = Path(tmp) / tool
                reply = '[{"success":true}]' if tool == "swaymsg" else "ok"
                executable.write_text(
                    '#!/bin/sh\necho "$@" > "$PATH/result"\n'
                    f"echo '{reply}'\n"
                )
                executable.chmod(0o700)
                for invalid in (-1, 0, True, "43", 2**32):
                    focus(invalid)
                    self.assertFalse(self.app.findChildren(QProcess))
                self.await_focus()
                self.assertEqual((Path(tmp) / "result").read_text().strip(), command)
                if tool == "swaymsg":
                    for reply in ("invalid", "[]", '[{"success":true},{"success":false}]'):
                        executable.write_text(f"#!/bin/sh\necho '{reply}'\n")
                        self.await_focus(expect_failure=True)

    def test_installer_arch(self):
        for machine, deb, rpm in [
            ("aarch64", "arm64", "aarch64"),
            ("x86_64", "amd64", "x86_64"),
        ]:
            self.assertEqual(
                companion_format(machine, True, False),
                f"deb/latest/chatgpt_{deb}.deb",
            )
            self.assertEqual(
                companion_format(machine, False, True),
                f"rpm/latest/chatgpt.{rpm}.rpm",
            )
            self.assertIsNone(companion_format(machine, False, False))
        self.assertIsNone(companion_format("riscv64", True, False))

    def test_focus(self):
        original = dict(os.environ)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                tool = Path(tmp) / "wmctrl"
                output = Path(tmp) / "window"
                os.environ.update(PATH=tmp, RESULT=str(output))
                tool.write_text(
                    """#!/bin/sh
if [ "$1" = "-lp" ]; then
    /bin/sleep .4
    echo '0x12 0 42 workspace first'
    echo 'garbage 0 43 invalid'
    echo '0x24 0 43 workspace second'
else
    echo "$@" > "$RESULT"
fi
"""
                )
                tool.chmod(0o700)
                sway = Path(tmp) / "swaymsg"
                sway.write_text('#!/bin/sh\necho \'[{"success":false}]\'\n')
                sway.chmod(0o700)
                os.environ.pop("DISPLAY", None)
                focus(43)
                self.assertFalse(self.app.findChildren(QProcess))
                os.environ["DISPLAY"] = ":99"
                self.await_focus()
                self.assertEqual(output.read_text().strip(), "-ia 0x24")
                output.unlink()
                os.environ.update(WAYLAND_DISPLAY="wayland-0", SWAYSOCK="/tmp/test")
                self.await_focus()
                self.assertEqual(output.read_text().strip(), "-ia 0x24")
                output.unlink()
                os.environ.pop("SWAYSOCK")
                # Hyprland reports some failures on stdout with a successful exit.
                os.environ.update(WAYLAND_DISPLAY="wayland-0", HYPRLAND_INSTANCE_SIGNATURE="test")
                native = Path(tmp) / "hyprctl"
                native.write_text("#!/bin/sh\necho 'window not found'\n")
                native.chmod(0o700)
                self.await_focus()
                self.assertEqual(output.read_text().strip(), "-ia 0x24")
        finally:
            os.environ.clear()
            os.environ.update(original)


if __name__ == "__main__":
    unittest.main()
