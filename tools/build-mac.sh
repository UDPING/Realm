#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
root="$PWD"
cache="${REALM_MAC_CACHE:-$root/dist/mac-cache}"
mkdir -p "$cache"
for arch in arm64 x64; do
  archive="node-v22.22.0-darwin-$arch.tar.gz"
  if [[ ! -f "$cache/$archive" ]];then
    curl --fail --location --retry 3 "https://nodejs.org/dist/v22.22.0/$archive" -o "$cache/$archive.part"
    mv "$cache/$archive.part" "$cache/$archive"
  fi
  (cd "$cache" && grep "  $archive$" "$root/macOS/SHA256SUMS" | shasum -a 256 -c -)
  tar -xzf "$cache/$archive" -C "$cache" "${archive%.tar.gz}/bin/node" "${archive%.tar.gz}/LICENSE"
done
mkdir -p "$root/dist/mac"
stage=$(mktemp -d "$root/dist/mac/build-XXXXXX")
app="$stage/Realm.app/Contents"
mkdir -p "$app/MacOS" "$app/Resources"
cp macOS/Info.plist "$app/"
export DEVELOPER_DIR="${DEVELOPER_DIR:-/Applications/Xcode.app/Contents/Developer}"
xcrun actool \
  macOS/Assets/Realm.icon --compile "$app/Resources" --platform macosx \
  --minimum-deployment-target 14.0 --app-icon Realm --output-partial-info-plist "$stage/icons.plist"
test -s "$app/Resources/Assets.car" && test -s "$app/Resources/Realm.icns"
cp macOS/Assets/*.png shared/*.{mjs,js,css} updates/{update.mjs,public.pem} "$app/Resources/"
cp "$cache/node-v22.22.0-darwin-arm64/LICENSE" "$app/Resources/Node-LICENSE"
lipo -create "$cache"/node-v22.22.0-darwin-{arm64,x64}/bin/node -output "$app/MacOS/node"
cd macOS/desktop
for arch in arm64 x86_64;do
  flags=(--triple "$arch-apple-macosx14.0" -c release)
  swift build "${flags[@]}" -Xswiftc -file-prefix-map -Xswiftc "$root=Realm" -Xswiftc -debug-prefix-map -Xswiftc "$HOME=."
  cp "$(swift build "${flags[@]}" --show-bin-path)/ModelAccounts" "$stage/$arch"
  strip -S -x "$stage/$arch"
done
lipo -create "$stage"/{arm64,x86_64} -output "$app/MacOS/ModelAccounts"
for binary in "$app/MacOS/"*;do
  for arch in arm64 x86_64; do
    lipo "$binary" -verify_arch "$arch"
  done
  codesign --force --sign "${REALM_IDENTITY:--}" "$binary"
done
codesign --force --sign "${REALM_IDENTITY:--}" "$stage/Realm.app"
codesign --verify --deep --strict "$stage/Realm.app"
"$app/MacOS/node" --version
"$app/MacOS/node" --check "$app/Resources/update.mjs"
ln -sfn "$stage" "$root/dist/mac/current"
echo "Validated $stage/Realm.app"
