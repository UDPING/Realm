#!/bin/sh
# Cross-build on Debian. Argument 1 is the staged directory, argument 2 the output directory.
set -eu
source=$(CDPATH='' cd "$(dirname "$0")" && pwd)
app=$(realpath "$1")
mkdir -p "$2"
out=$(realpath "$2")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp "$source/launcher.c" "$source/launcher.rc" "$source/realm.ico" "$source/summit.bmp" "$source/windows.nsi" "$work/"
cp "$source/windows-entry.py" "$app/windows-entry.py"
cd "$work"
x86_64-w64-mingw32-windres launcher.rc -O coff launcher.o
x86_64-w64-mingw32-gcc -Os -s -municode -mwindows -Wl,--dynamicbase,--nxcompat,--high-entropy-va launcher.c launcher.o -o "$app/Realm.exe"
python3 - "$app" <<'PY'
from pathlib import Path
import re, sys

root = Path(sys.argv[1])
for f in ('realm.py','widgets.py','dialogs.py','screens.py','integration.py','python312.dll',
          'Realm.exe','PySide6/plugins/platforms/qwindows.dll','PySide6/QtSvg.pyd',
          'PySide6/Qt6Svg.dll','assets/realm.png','assets/codex.png','service.mjs',
          'updater.py','update.mjs','public.pem','download.mjs','live-accounts.mjs','model-gateway.mjs','inspect.mjs','node.exe','codex.exe'):
    if not (root/f).is_file():
        sys.exit(f'Missing {f} in {root}')
size = 0
with open('remove-files.nsh','w',encoding='utf8') as out:
    for p in sorted(root.rglob('*'),reverse=True):
        rel = p.relative_to(root).as_posix().replace('/','\\')
        if not re.fullmatch(r'[-_a-zA-Z0-9\\. +]+',rel) or p.is_symlink():
            sys.exit(f'Unexpected package file: {rel}')
        if p.is_file():
            size += p.stat().st_size
        op = 'RMDir' if p.is_dir() else 'Delete'
        out.write(f'{op} "$target\\{rel}"\n')
Path('size.nsh').write_text(f'!define KB {size//1024+1}\n')
PY
makensis -WX -V2 "-DPAYLOAD=$app" windows.nsi
mv Realm-1.6.2-Windows-x64.exe "$out/"
