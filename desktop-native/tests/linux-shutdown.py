"""Run on a dedicated Xvfb display with the packaged executable as argument."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time


def check(command, env, sig):
    lock = Path(env["REALM_DATA_HOME"]) / "instance.lock"
    with subprocess.Popen(command, env=env, start_new_session=True) as proc:
        try:
            subprocess.run(
                ["xdotool", "search", "--sync", "--onlyvisible", "--name", "^Realm$"],
                timeout=30, check=True, stdout=subprocess.DEVNULL,
            )
            time.sleep(2)
            if proc.poll() is not None or not lock.is_file():
                raise RuntimeError("Realm did not acquire its instance lock")
            # A terminal delivers Ctrl+C to the entire foreground process group.
            os.killpg(proc.pid, sig)
            status = proc.wait(timeout=12)
            if status or lock.exists():
                raise RuntimeError(f"{sig.name} exit {status}, lock present {lock.exists()}")
            print(f"{sig.name} clean exit and unlock")
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Expected a Realm executable and optional launch arguments")
    with tempfile.TemporaryDirectory() as temp:
        env = dict(os.environ, HOME=temp)
        for key in ("CODEX_HOME", "REALM_DATA_HOME", "XDG_CONFIG_HOME",
                    "XDG_DATA_HOME", "XDG_RUNTIME_DIR"):
            directory = Path(temp) / key
            directory.mkdir(mode=0o700)
            env[key] = str(directory)
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGINT):
            check(sys.argv[1:], env, sig)
