"""Stage pinned native dependencies and Mac account modules, never user data."""

from pathlib import Path
from zipfile import ZipFile
import shutil, tarfile, sys, hashlib

source = Path(__file__).resolve().parents[1]
mac = source.parent / "shared"
cache, out = map(lambda p: Path(p).resolve(), sys.argv[1:3])
platform = sys.argv[3]
win = platform == "win32"
arch = "arm64" if platform == "linux-arm64" else "x64"
if arch == "arm64":
    platform = "linux"
ext = ".exe" if win else ""
if platform not in {"linux", "win32"}:
    raise ValueError("Platform must be linux, linux-arm64 or win32")
if out.exists() and any(out.iterdir()):
    raise ValueError("Use an empty staging directory")
out.mkdir(exist_ok=True, parents=True)


def verify(file):
    h = hashlib.file_digest(file.open("rb"), "sha256").hexdigest()
    if (
        h + "  " + file.name
        not in (source / "packaging/SHA256SUMS").read_text().splitlines()
    ):
        raise ValueError(file)
    return file


def extract(archive, item, target):
    with archive.extractfile(item) as fd, target.open("wb") as dst:
        shutil.copyfileobj(fd, dst)
    target.chmod(0o755)


shutil.copytree(source / "assets", out / "assets", dirs_exist_ok=True)
for src in [source / "service.mjs", source / "download.mjs", *source.glob("*.py")]:
    shutil.copy2(src, out)
for name in ("update.mjs", "public.pem"):
    shutil.copy2(source.parent / "updates" / name, out)
from shared import shared

shared(mac, out, windows=win)
for f in [
    "codex-LICENSE",
    "codex-NOTICE",
    "LGPL-3.0.txt",
    "GPL-3.0.txt",
    "Qt-notices.txt",
]:
    shutil.copy2(verify(cache / f), out)
with tarfile.open(verify(cache / f"openai-codex-0.171.0-{platform}-{arch}.tgz")) as tf:
    for item in tf:
        path = Path(item.name)
        if path.parent.name == "bin" and (
            path.name == "codex" + ext
            or (win and path.suffix == ".dll" and "voice" not in path.parts)
        ):
            extract(tf, item, out / path.name)
if win:
    with ZipFile(verify(cache / "node-v22.22.0-win-x64.zip")) as z:
        for name in ["node.exe", "LICENSE"]:
            (out / ("node.exe" if name == "node.exe" else "node-LICENSE")).write_bytes(
                z.read("node-v22.22.0-win-x64/" + name)
            )
    with ZipFile(verify(cache / "python.zip")) as z:
        z.extractall(out)
    (out / "python312._pth").write_text("python312.zip\n.\n")
    for file in cache.glob("*.whl"):
        with ZipFile(verify(file)) as z:
            for name in z.namelist():
                p = Path(name)
                if (
                    p.parts[0] == "shiboken6"
                    or ".dist-info/" in name
                    or name.startswith(
                        (
                            "PySide6/plugins/platforms/qwindows",
                            "PySide6/plugins/styles/",
                            "PySide6/plugins/imageformats/",
                            "PySide6/support/",
                        )
                    )
                    or (
                        str(p.parent) == "PySide6"
                        and (
                            p.suffix == ".py"
                            or p.stem
                            in [
                                "Qt6Core",
                                "Qt6Gui",
                                "Qt6Widgets",
                                "QtCore",
                                "QtGui",
                                "QtWidgets",
                                "pyside6.abi3",
                                "Qt6Svg",
                                "QtSvg",
                            ]
                            or p.name.startswith(("msvcp", "vcruntime", "concrt"))
                        )
                    )
                ):
                    z.extract(name, out)
else:
    with tarfile.open(verify(cache / f"node-v22.22.0-linux-{arch}.tar.xz")) as tf:
        for name in ["bin/node", "LICENSE"]:
            extract(
                tf,
                tf.getmember(f"node-v22.22.0-linux-{arch}/" + name),
                out / ("node" if name == "bin/node" else "node-LICENSE"),
            )
