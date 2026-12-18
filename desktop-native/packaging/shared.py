"""Link the Mac account operations without AppKit, macOS paths or command line input."""

from pathlib import Path
import shutil, sys


def shared(mac, out):
    for name in ("inspect.mjs", "live-accounts.mjs", "model-gateway.mjs"):
        shutil.copy2(mac / name, out)


if __name__ == "__main__":
    shared(
        Path(__file__).resolve().parents[2] / "shared",
        Path(sys.argv[1]),
    )
