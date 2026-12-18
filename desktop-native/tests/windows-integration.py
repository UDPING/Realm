"""Run on an interactive Windows desktop with PySide6 installed or staged."""

import os
from pathlib import Path
import sys
import time
import unittest

from PySide6.QtWidgets import QApplication, QWidget

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from integration import focus


@unittest.skipUnless(sys.platform == "win32", "Needs Windows desktop")
class WindowsActivation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_activation(self):
        window = QWidget()
        self.addCleanup(window.close)
        window.setWindowTitle("Realm activation test")
        window.showMaximized()
        self.app.processEvents()
        focus(os.getpid())
        self.app.processEvents()
        self.assertTrue(window.isMaximized())
        for _ in range(3):
            window.showMinimized()
            self.app.processEvents()
            self.assertTrue(window.isMinimized())
            focus(os.getpid())
            deadline = time.monotonic() + 2
            while window.isMinimized() and time.monotonic() < deadline:
                self.app.processEvents()
                time.sleep(0.01)
            self.assertFalse(window.isMinimized())
            self.assertTrue(window.isMaximized())

    def test_missing_process_window(self):
        with self.assertRaises(OSError):
            focus(0xFFFFFFFF)


if __name__ == "__main__":
    unittest.main()
