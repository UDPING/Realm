#!/bin/bash
# Run via xvfb-run -a on a disposable Debian or Ubuntu guest with sudo.
set -euo pipefail
if [[ $# != 3 || $1 != --disposable-vm || $EUID == 0 ]]; then
    echo "Usage as regular user: $0 --disposable-vm previous.deb candidate.deb" >&2
    exit 2
fi
previous=$(realpath "$2")
candidate=$(realpath "$3")
for file in "$previous" "$candidate"; do
    test "$(dpkg-deb -f "$file" Package)" = realm-desktop
    test "$(dpkg-deb -f "$file" Architecture)" = "$(dpkg --print-architecture)"
done
if [[ -e /opt/realm-desktop ]] || dpkg-query -W realm-desktop &>/dev/null; then
    echo 'Realm already present. Use a clean test VM.' >&2
    exit 1
fi
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
expected=$(dpkg-deb --fsys-tarfile "$candidate" | tar -xO ./opt/realm-desktop/service.mjs | sha256sum)
sudo dpkg -i "$previous"
export HOME=$work XDG_DATA_HOME=$work/data XDG_CONFIG_HOME=$work/config REALM_DATA_HOME=$work/realm CODEX_HOME=$work/empty XDG_RUNTIME_DIR=$work/runtime
mkdir -m700 "$CODEX_HOME" "$XDG_RUNTIME_DIR" "$REALM_DATA_HOME"
launch(){
    /opt/realm-desktop/Realm >"$work/app-output" 2>&1 &
    pid=$!
    id=$(timeout 30 xdotool search --sync --onlyvisible --name '^Realm$'|head -1)
    xdotool windowfocus --sync "$id"
    sleep 1
    kill -0 "$pid"
}
close_realm(){
    xdotool key ctrl+q
    wait "$pid"
    test ! -e "$REALM_DATA_HOME/instance.lock"
}
launch
xdotool key Return
sleep 1
close_realm
grep '^layout=Mono' "$REALM_DATA_HOME/preferences.ini"
printf '%s' '{"accounts":[{"name":"Workspace","id":"first","plan":""}],"modelAccount":"first"}' > "$REALM_DATA_HOME/accounts.json"
sha256sum "$REALM_DATA_HOME/accounts.json" > "$work/before"
sudo dpkg -i "$candidate"
test "$(sha256sum < /opt/realm-desktop/service.mjs)" = "$expected"
launch
test "$(grep -c 'Realm started' "$REALM_DATA_HOME/launcher.log")" = 2
close_realm
sha256sum -c "$work/before"
grep '^layout=Mono' "$REALM_DATA_HOME/preferences.ini"
sudo dpkg --remove realm-desktop
test ! -e /opt/realm-desktop/Realm
sha256sum -c "$work/before"
test -f "$REALM_DATA_HOME/preferences.ini"
echo "PASS replacement, restart, uninstall and account data preservation"
