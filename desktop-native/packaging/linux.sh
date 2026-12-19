#!/bin/bash
# Run on a Debian 12 x86-64 or Ubuntu 24.04 arm64 builder after stage.py. No sudo or network needed.
set -euo pipefail
umask 022
if [[ $# != 3 ]]; then
  echo "Usage: linux.sh <staged Linux directory> <dependency cache> <output directory>" >&2
  exit 2
fi
arch=$(dpkg --print-architecture)
case "$arch" in
  amd64) runtime=runtime; glibc=2.36; nodearch=x64 ;;
  arm64) runtime=runtime-aarch64; glibc=2.39; nodearch=arm64 ;;
  *) echo 'Requires an amd64 or arm64 builder.' >&2; exit 1 ;;
esac
src=$(realpath "$1")
cache=$(realpath "$2")
mkdir -p "$3"
dest=$(realpath "$3")
scripts=$(dirname "$(realpath "$0")")
version=1.6.2
stem=Realm-$version-Linux-$arch
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
for file in realm.py node codex service.mjs live-accounts.mjs model-gateway.mjs inspect.mjs assets/realm.png; do
  [[ -s "$src/$file" ]] || { echo "Missing $src/$file" >&2; exit 1; }
done
(cd "$cache"; grep "  ${runtime}$" "$scripts/SHA256SUMS" | sha256sum -c -)
[[ $("$src/node" -p process.arch) == "$nodearch" ]] || { echo "Wrong Node architecture." >&2; exit 1; }
"$src/node" --version
"$src/codex" --version
cd "$work"
export LC_ALL=C.UTF-8 PYTHONHASHSEED=0
python3 -m PyInstaller --log-level WARN --noconfirm --contents-directory . \
  --name Realm --onedir --noupx "$src/realm.py"
app=$work/dist/Realm
# Use the desktop fontconfig parser with its matching system configuration.
rm -f "$app/libfontconfig.so.1"
install -m755 "$src/node" "$src/codex" "$app/"
install -m644 "$src/public.pem" "$src"/{update,download,service,live-accounts,model-gateway,inspect}.mjs "$src"/*-LICENSE "$src"/codex-NOTICE "$src"/*.txt "$app/"
cp -r "$src/assets" "$app/"
# A build on a newer distribution can silently raise the package minimum.
python3 "$scripts/check_glibc.py" "$app" "$glibc" --arch "$arch"
# Include distribution copyright for the actual native dependencies collected here.
mkdir "$app/notices"
python3 - "$app" <<'PY'
import importlib.metadata as metadata
from pathlib import Path
import shutil, sys
app = Path(sys.argv[1])
notices = app / 'notices'
names = {f.name for f in app.glob('lib*.so*') if not f.is_symlink()}
for listing in Path('/var/lib/dpkg/info').glob('*.list'):
    if not any(x.split('/')[-1] in names for x in listing.read_text().splitlines()):
        continue
    pkg = listing.stem.partition(':')[0]
    source = Path('/usr/share/doc') / pkg / 'copyright'
    if source.is_file():
        shutil.copyfile(source, notices / (pkg+'.txt'))
for source in metadata.files('pyinstaller'):
    if source.name == 'COPYING.txt':
        shutil.copyfile(source.locate(), notices / 'pyinstaller.txt')
PY
# Both formats share a single frozen runtime. Only desktop launch paths differ.
cat > realm-native.desktop <<'DESKTOP'
[Desktop Entry]
Version=1.0
Type=Application
Name=Realm
GenericName=Codex account manager
Comment=Switch Codex accounts and view usage limits
Icon=realm-native
Exec=Realm
StartupWMClass=Realm
Terminal=false
Categories=Utility;
Keywords=Codex;ChatGPT;Accounts;
DESKTOP
desktop-file-validate realm-native.desktop
deb=$work/deb
mkdir -p "$deb/DEBIAN" "$deb/opt" "$deb/usr/share/applications" "$deb/usr/share/doc/realm-desktop"
cp -al "$app" "$deb/opt/realm-desktop"
bash "$scripts/linux-icons.sh" "$app/assets/realm.png" "$deb"
sed 's|^Exec=Realm$|Exec=/opt/realm-desktop/Realm|' realm-native.desktop > "$deb/usr/share/applications/realm-native.desktop"
desktop-file-validate "$deb/usr/share/applications/realm-native.desktop"
cat > "$deb/usr/share/doc/realm-desktop/copyright" <<'COPYRIGHT'
Realm desktop
The bundled third-party license texts are in /opt/realm-desktop/notices,
the *-LICENSE, *-NOTICE and *.txt files in /opt/realm-desktop, and
/opt/realm-desktop/assets/Inter-OFL.txt. The shared libraries can be replaced.
COPYRIGHT
cat > "$deb/DEBIAN/control" <<CONTROL
Package: realm-desktop
Version: $version
Architecture: $arch
Section: utils
Priority: optional
Maintainer: Realm
Installed-Size: $(du -sk "$deb" | cut -f1)
Depends: libc6 (>= $glibc), libgcc-s1, libstdc++6, libgl1, libegl1, libdrm2, libwayland-client0, libwayland-cursor0, libwayland-egl1, libxcb1, libxkbcommon0, xkb-data, libfontconfig1, ca-certificates, xdg-utils, hicolor-icon-theme, wmctrl, packagekit-tools
Description: Realm account manager for Codex
 Native Qt desktop application with a bundled account service, two
 layouts, per-account usage indicators and reset controls.
CONTROL
(cd "$deb"; find opt usr -type f -print0 | LC_ALL=C sort -z | xargs -0 md5sum > DEBIAN/md5sums)
dpkg-deb --build --root-owner-group --threads-max=4 -Zzstd -z7 "$deb" "$work/$stem.deb"
dir=$work/Realm.AppDir
mkdir -p "$dir/usr"
cp -al "$app" "$dir/usr/bin"
cp realm-native.desktop "$dir/"
mkdir -p "$dir/usr/share"
cp -r "$deb/usr/share/icons" "$dir/usr/share/"
cp "$dir/usr/share/icons/hicolor/256x256/apps/realm-native.png" "$dir/realm-native.png"
ln -s realm-native.png "$dir/.DirIcon"
install -m755 "$scripts/AppRun" "$dir/AppRun"
# Type 2 runtime includes its own libfuse. Extract-and-run also works where
# the host denies FUSE, for example in an unprivileged container.
mksquashfs "$dir" "$work/image.sqfs" -all-root -processors 4 -noappend -no-progress \
    -comp zstd -Xcompression-level 7 -b 1M
cat "$cache/$runtime" "$work/image.sqfs" > "$work/$stem.AppImage"
chmod +x "$work/$stem.AppImage"
# binfmt handlers for arm64 builders may reject the AppImage magic bytes,
# so validate the embedded SquashFS and header independently of FUSE.
python3 - "$work/$stem.AppImage" "$cache/$runtime" <<'PY'
import sys
with open(sys.argv[1], 'rb') as image, open(sys.argv[2], 'rb') as source:
    runtime = source.read()
    if runtime[8:11] != b'AI\x02' or image.read(len(runtime)) != runtime or image.read(4) != b'hsqs':
        raise ValueError('Malformed AppImage')
PY
unsquashfs -s "$work/image.sqfs" >/dev/null
for file in "$work/$stem."{deb,AppImage}; do
  mv "$file" "$dest/"
done
(cd "$dest"; sha256sum "$stem.deb" "$stem.AppImage")
