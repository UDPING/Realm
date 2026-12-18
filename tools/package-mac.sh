#!/bin/bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
src="$root/dist/mac/current/Realm.app"
out="${REALM_MAC_OUTPUT:-$root/dist/Realm}"
art="$root/macOS/Packaging/RealmPersonal"
python=${REALM_PYTHON:-python3}
[[ $(plutil -extract CFBundleIdentifier raw "$src/Contents/Info.plist") == local.realm.codex-model-accounts ]]
version=$(plutil -extract CFBundleShortVersionString raw "$src/Contents/Info.plist")
work=$(mktemp -d /private/tmp/realm-local.XXXXXX)
mount="$work/volume"
mkdir -p "$mount" "$out"
cleanup() {
  hdiutil detach "$mount" -quiet 2>/dev/null || true
  if [[ ! -e "$mount/Realm.app" ]]; then rm -rf "$work"; fi
}
trap cleanup EXIT
# Only ship the clean, locally built release.
codesign --verify --deep "$src"
swift "$art/RenderInstaller.swift" "$out" "$src" "$art/Summit.png"
hdiutil create -quiet -size 480m -fs APFS -volname "Install Realm" -o "$work/base.dmg"
hdiutil attach "$work/base.dmg" -quiet -nobrowse -noautoopen -mountpoint "$mount"
ditto --rsrc "$src" "$mount/Realm.app"
ln -s "/Applications" "$mount/Applications"
mkdir "$mount/.background"
cp "$out/Installer.tiff" "$mount/.background/Installer.tiff"
"$python" "$art/ConfigureFinder.py" "$mount"
hdiutil detach "$mount" -quiet
hdiutil convert "$work/base.dmg" -quiet -format UDZO -imagekey zlib-level=9 -o "$work/Realm.dmg"
hdiutil verify "$work/Realm.dmg" >/dev/null
hdiutil attach "$work/Realm.dmg" -readonly -nobrowse -noautoopen -quiet -mountpoint "$mount"
codesign --verify --deep "$mount/Realm.app"
cmp "$src/Contents/MacOS/ModelAccounts" "$mount/Realm.app/Contents/MacOS/ModelAccounts"
[[ "$(readlink "$mount/Applications")" == "/Applications" ]]
"$python" - "$mount" <<'PY'
from ds_store import DSStore
from pathlib import Path
import sys
vol=Path(sys.argv[1])
with DSStore.open(str(vol/'.DS_Store'),'r') as store:
    assert tuple(store['Realm.app']['Iloc'])==(178,289)
    assert tuple(store['Applications']['Iloc'])==(542,289)
    assert store['.']['icvp']['iconSize']==104
    assert store['.']['icvp']['backgroundType']==2
    assert store['.']['icvp']['backgroundImageAlias']
    assert (vol/'.background/Installer.tiff').is_file()
PY
ditto --rsrc "$mount/Realm.app" "$work/test/Realm.app"
codesign --verify --deep "$work/test/Realm.app"
hdiutil detach "$mount" -quiet
mv "$work/Realm.dmg" "$out/Realm-$version-macOS-universal.dmg"
