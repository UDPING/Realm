"""Fetch pinned build inputs and verify before staging."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import shutil
import sys
from urllib.request import urlopen
from tempfile import NamedTemporaryFile

here = Path(__file__).parent
cache = Path(sys.argv[1])
cache.mkdir(parents=True, exist_ok=True)
pins = {
    line.split()[1]: line.split()[0]
    for line in (here / "SHA256SUMS").read_text().splitlines()
}


def address(name):
    if name.startswith("node-"):
        return "https://nodejs.org/dist/v22.22.0/" + name
    if name.startswith("openai-"):
        return "https://registry.npmjs.org/@openai/codex/-/" + name.removeprefix(
            "openai-"
        )
    if name.startswith("codex-"):
        return (
            "https://raw.githubusercontent.com/openai/codex/rust-v0.171.0/"
            + name.removeprefix("codex-")
        )
    if name == "python.zip":
        return (
            "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip"
        )
    if name.endswith(".whl"):
        with urlopen(
            "https://pypi.org/pypi/" + name.split("-")[0] + "/6.8.3/json", timeout=60
        ) as r:
            return next(f["url"] for f in json.load(r)["urls"] if f["filename"] == name)
    if name == "runtime-aarch64":
        return "https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-aarch64"
    if name == "runtime":
        return "https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-x86_64"
    if name == "Inter-OFL.txt":
        return (here.parent / "assets" / name).resolve().as_uri()
    return (here / "legal" / name).resolve().as_uri()


def verified(name, file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == pins[name]


def fetch(name):
    dest = cache / name
    if dest.exists() and verified(name, dest):
        return
    with NamedTemporaryFile(dir=cache, delete=False) as f:
        temp = Path(f.name)
    try:
        with urlopen(address(name), timeout=120) as source, temp.open("wb") as out:
            shutil.copyfileobj(source, out)
        if not verified(name, temp):
            raise RuntimeError(
                "Digest mismatch for "
                + name
                + ". Review the upstream version before changing pins."
            )
        temp.replace(dest)
        print("Verified", name, flush=True)
    finally:
        temp.unlink(missing_ok=True)


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch, pins))
