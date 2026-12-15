"""Run with PySide6 on Linux. No real desktop programs or network required."""

import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

from PySide6.QtCore import QCoreApplication, QProcess

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from integration import companion_format, focus


class DesktopIntegration(unittest.TestCase):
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
        app = QCoreApplication.instance() or QCoreApplication([])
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
    echo '0x24 0 43 workspace second'
else
    echo "$@" > "$RESULT"
fi
"""
                )
                tool.chmod(0o700)
                os.environ.pop("DISPLAY", None)
                focus(43)
                self.assertFalse(app.findChildren(QProcess))
                os.environ["DISPLAY"] = ":99"
                start = time.monotonic()
                focus(43)
                self.assertLess(time.monotonic() - start, .25)
                while time.monotonic() - start < 4 and not output.exists():
                    app.processEvents()
                    time.sleep(.01)
                self.assertEqual(output.read_text().strip(), "-ia 0x24")
        finally:
            os.environ.clear()
            os.environ.update(original)


if __name__ == "__main__":
    unittest.main()
