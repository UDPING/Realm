#!/bin/bash
# Post-install GUI smoke test. Run as a regular user on a dedicated Xvfb server.
# Requires desktop-file-validate, xdotool, xprop, timeout, and ImageMagick import (test machine only).
set -eu
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export HOME="$work" XDG_CONFIG_HOME="$work/config" XDG_DATA_HOME="$work/data"
export CODEX_HOME="$work/empty-codex" REALM_DATA_HOME="$work/empty-realm"
export XDG_RUNTIME_DIR="$work/runtime" LANG=C.UTF-8
mkdir -m700 "$XDG_RUNTIME_DIR" "$CODEX_HOME"
out=$1
shift
mkdir -p "$out"
launch(){
    "$@" &
    pid=$!
    id=$(timeout 30 xdotool search --sync --onlyvisible --name '^Realm$' | head -1)
    test -n "$id"
    xdotool windowfocus --sync "$id"
    sleep 1
    entry=/usr/share/applications/realm-native.desktop
    if [[ ! -f $entry && ( $1 == *.AppImage || ( ${1##*/} == AppRun && -n ${APPIMAGE:-} ) ) ]]; then
        entry="$XDG_DATA_HOME/applications/realm-native.desktop"
        grep -Fxq "Exec=\"${APPIMAGE:-$1}\"" "$entry"
        for size in 48 128 256 512; do
            test -s "$XDG_DATA_HOME/icons/hicolor/${size}x${size}/apps/realm-native.png"
        done
    fi
    desktop-file-validate "$entry"
    grep -qx 'Icon=realm-native' "$entry"
    class=$(sed -n 's/^StartupWMClass=//p' "$entry")
    test -n "$class"
    xprop -id "$id" WM_CLASS | grep -F ", \"$class\""
    test -f "$REALM_DATA_HOME/launcher.log"
    grep -q 'Realm started' "$REALM_DATA_HOME/launcher.log"
}
snap(){
    sleep .6
    import -window "$id" "$out/$1.png"
    identify -format "%f %wx%h\n" "$out/$1.png"
}
close(){
    xdotool key ctrl+q
    wait "$pid"
    test ! -e "$REALM_DATA_HOME/instance.lock"
}
launch "$@"
snap Welcome
xdotool key Return
snap Accounts
xdotool key ctrl+comma
snap Settings
xdotool key Escape
sleep .3
xdotool key ctrl+f
sleep .3
xdotool type absent
snap Search
xdotool key Escape
sleep .3
close
grep -q '^layout=Mono' "$REALM_DATA_HOME/preferences.ini"
launch "$@"
snap Restart
close
test "$(grep -c 'Realm started' "$REALM_DATA_HOME/launcher.log")" = 2
echo 'PASS'
