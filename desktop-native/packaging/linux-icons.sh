#!/bin/bash
set -eu
for size in 16 24 32 48 64 96 128 256 512; do
  dir="$2/usr/share/icons/hicolor/${size}x${size}/apps"
  mkdir -p "$dir"
  if [[ $(uname) == Darwin ]]; then
    sips -Z "$size" "$1" --out "$dir/realm-native.png" >/dev/null
  else
    convert "$1" -resize "${size}x${size}" -strip "PNG32:$dir/realm-native.png"
  fi
done
