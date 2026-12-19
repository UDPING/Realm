# Realm 1.6.2 for Windows and Linux

Download the [desktop release](https://github.com/UDPING/Realm/releases/latest). The installer digests are published in `SHA256SUMS`. Operating systems may restrict unsigned builds.

## Install

- **Windows** — Open `Realm-1.6.2-Windows-x64.exe` and follow the installer. Launch **Realm (Codex)** from Start. The optional desktop shortcut is on the last page. Windows 10 and 11 x64 are the installation targets. Windows 11 on Arm uses Windows x64 translation. 32-bit Windows and Windows 10 on Arm are excluded. An unsigned build may be blocked by local policy.
- **Ubuntu and Debian** — Open `Realm-1.6.2-Linux-amd64.deb` with the system package installer. Approve the dependency installation and open Realm from Applications. For ARM64 choose `Realm-1.6.2-Linux-arm64.deb`. Use glibc 2.36+ on amd64 or 2.39+ on arm64. Prefer this package for desktop integration. Package installation needs an administrator and may need internet access.
- **Other Linux desktops** — Save `Realm-1.6.2-Linux-amd64.AppImage` in a permanent location. In Properties → Permissions allow execution, then open it. This portable edition relies on a compatible Linux desktop, glibc 2.36+, graphics and display libraries and permission to mount AppImages. A restricted desktop may require the Debian package. On ARM64 use `Realm-1.6.2-Linux-arm64.AppImage` with glibc 2.39+.

Qt, Python, Node.js and the account helper ship with Realm. No developer tools are required. The ChatGPT desktop app, a browser, a ChatGPT sign-in and internet access are necessary for online use. Desktop availability is separate from the ability to install Realm. Check the official [Windows](https://developers.openai.com/codex/windows/windows-app) and [Linux](https://developers.openai.com/codex/linux/linux-app) system requirements. The Linux companion is in preview. In particular, the Debian 12 test covers Realm itself.

### First use

1. Choose Mono or Classic and try a sample account. Select **Use Mono** or **Use Classic**. Sample data stays in the chooser.
2. Click the Codex icon in the upper left. If ChatGPT is missing, choose **Install**. On Windows this requests the Microsoft Store package through WinGet or opens Store. On a Debian or Fedora desktop Realm downloads the official package and asks PackageKit or the system installer to install it. Approve the system prompts. If discovery fails, select the installed application with **Choose…** or the folder button in Settings.
3. Sign in to ChatGPT. The first account belongs to the workspace. Launching a standard instance separately does not connect the switcher. If one is already running, finish your work and close it yourself before opening Codex through Realm. Realm does not terminate that instance.
4. Use **+** to add a second sign-in. Choose **Copy link** to use another browser on this device. Keep the link private. Select a name in Mono or a row in Classic to switch the model account for the next request. Account balances remain separate. Wait for a running response to finish before switching. No managed model traffic is sent until you use the desktop companion.
5. The gold arc shows the five-hour balance and lavender shows the weekly balance in Mono. When the service reports only a weekly limit, the dial uses one lavender ring and both layouts show a single balance. Click the dial to toggle renewal times and countdowns. Expand an account to review banked resets, expiration and removal. A reset consumes a credit only after confirmation. If the outcome is uncertain, verify the balance before doing anything else.

| Action | Keyboard |
| --- | --- |
| Confirm first layout | Enter |
| Search email or plan | Ctrl+F |
| Add account | Ctrl+N |
| Collapse or expand list | Ctrl+L |
| Settings | Ctrl+, |
| Back, dismiss search, or cancel sign-in | Esc |
| Close window | Ctrl+W or Ctrl+Q |

Settings has a live layout preview, appearance, density and refresh intervals. Realm polls while the window is visible. Three accounts can refresh concurrently. Network failures preserve prior values and delay retries. An inactive secondary account can be hidden after two explicit revocation reports at least 30 seconds apart. Missing or expired sessions stay listed. Use **+** to sign back in to the same account. The active and workspace entries are protected. Secondary sign-ins are stored under the current OS profile, using the Mac helper’s file credential store. Protect this directory and exclude it from public backups.

### Updates, removal and recovery

Realm downloads and verifies updates automatically by default. Use the version button in Settings for a manual check. Choose **Restart to Update** to install, or **Later** to keep working. Select the download icon to review the update again. A verified download can be reopened offline. Windows runs Setup and reopens Realm. Linux uses PackageKit for installed packages or replaces a writable AppImage. PackageKit may request permission and network access.

Finish your work and close the managed desktop before restarting Realm. Closing Realm first hides its window while routing continues. Open Realm again to bring it back. To install manually, close Realm, then run the new Windows installer, open the Debian package or replace the old AppImage.

Use Installed apps → Realm (Codex) on Windows, the desktop package manager for the Debian package, or delete the AppImage. Removal retains preferences and saved sign-ins. Removing a row also retains its local profile. After closing Realm and the managed desktop, deleting Realm's data directory permanently removes these local profiles. Leave your workspace directory alone.

| Platform | Realm data directory |
| --- | --- |
| Windows | `%LOCALAPPDATA%\RealmNative\data` |
| Linux | `$XDG_DATA_HOME/RealmNative/data` or `~/.local/share/RealmNative/data` |

Use the document icon in Settings for launcher events. If the account service fails, check the installation and permissions and use Retry. If the registry cannot be read, preserve the directory before restoring a known good accounts.json. Avoid sharing account files, logs with identifying information or authentication material.

## Developer build

The desktop implementation lives in this directory. It uses Qt Widgets with shared rendering code, a private QProcess pipe to a Node service and platform-specific launch and packaging adapters. There is no embedded browser. The source of truth is `macOS/desktop/Sources/ModelAccounts`. The build step in `packaging/shared.py` copies the same account, gateway, usage and reset modules from `shared/` unchanged to both platforms. No installed user data is a build input. The legacy portable implementation is not used.

Build from this directory on a Debian 12 x64 build host. These commands are for maintainers only. Use an empty work directory and allow several GB for staging.

```sh
sudo apt-get update
sudo apt-get install python3-venv libpython3.11 binutils desktop-file-utils squashfs-tools zstd nsis gcc-mingw-w64-x86-64-posix ca-certificates libgl1 libegl1 libdbus-1-3 libfontconfig1 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libxcb-xinerama0 libxcb-xinput0 libxcb-image0 libxkbcommon-x11-0 libx11-xcb1 libgtk-3-0 xauth xvfb xdotool x11-utils imagemagick
work=$(mktemp -d)
python3 -m venv "$work/venv"
. "$work/venv/bin/activate"
python -m pip install PySide6-Essentials==6.8.3 pyinstaller==6.16.0 pyinstaller-hooks-contrib==2026.11
python packaging/fetch.py "$work/cache"
python packaging/stage.py "$work/cache" "$work/linux" linux
python packaging/stage.py "$work/cache" "$work/win32" win32
bash packaging/linux.sh "$work/linux" "$work/cache" "$work/release"
sh packaging/windows-build.sh "$work/win32" "$work/release"
(cd "$work/release" && sha256sum Realm-* > SHA256SUMS)
```

For Linux ARM64, run the build on an Ubuntu 24.04 ARM64 host. Substitute `libpython3.12` and `libgtk-3-0t64` for the corresponding Debian packages. Omit NSIS and MinGW and skip both Windows commands. Use `linux-arm64` as the last argument to `stage.py`. The packaging script selects the corresponding AppImage runtime and Debian architecture automatically. The ARM64 Qt wheel requires glibc 2.39 or newer.

Before creating either Linux package, the build checks the required glibc symbol versions in the staged ELF binaries. A higher requirement fails the build and lists the affected files. Rebuild on the target distribution to retain compatibility. You can repeat this check on an extracted package with `python3 packaging/check_glibc.py /path/to/extracted/package 2.39 --arch arm64` for ARM64 or use `2.36 --arch amd64` for x64. Supplying the architecture also checks every ELF machine type.

The fetch script verifies the checked-in hashes. The AppImage continuous runtime may change upstream. Keep a verified copy of `$work/cache/runtime` for repeat builds. If the upstream continuous build changes, review the new runtime before updating its pinned digest. The Windows distribution uses the embedded 64-bit Python 3.12.10 runtime. Icons, the Summit installer bitmap and static weights derived from Inter ship in the source tree. The build does not need Apple's fonts or SF Symbols.

### Validation

Run the following after staging. The UI tests use temporary directories. The service tests substitute isolated CLI, desktop and upstream peers, including reset and cancellation scenarios. Use a disposable desktop for installer testing.

```sh
python tests/check-glibc.py
python tests/linux-integration.py
"$work/linux/node" --test tests/download.test.mjs
cp tests/gui.py tests/startup.py "$work/linux/"
xvfb-run -a python "$work/linux/gui.py" "$work/screens"
xvfb-run -a python "$work/linux/startup.py"
REALM_STAGE="$work/linux" "$work/linux/node" --test tests/service.test.mjs
# After installing the Debian package in a disposable guest, as a regular user
xvfb-run -a bash tests/linux-package.sh "$work/package-check" /opt/realm-desktop/Realm
```

For a separate sign-in smoke test, run `"$work/linux/node" tests/sign-in-smoke.mjs "$work/linux"` or use the equivalent staged Windows paths with `node.exe`. The test starts the real bundled CLI in a temporary profile. It checks the sign-in URL, cancels before opening a browser and verifies cleanup. It never submits credentials or prints the sign-in link.

On Windows copy the GUI and startup tests next to the staged payload and run with its python.exe. For service tests build the native fixture using Go with `GOOS=windows GOARCH=amd64 go build -o tests/fixture-windows.exe tests/fixture-windows.go`. Set REALM_STAGE to the Windows staging directory and run its node.exe with `--test tests/service.test.mjs`. Run tests/windows-installer.ps1 only in an isolated interactive test account, providing -Installer and -Sha256. The script installs, replaces and uninstalls the test app. Add `-PriorInstaller` and `-PriorSha256` for an upgrade, or `-CheckSignIn` to exercise the bundled sign-in flow through cancellation.

For visual review, collect GUI test captures under `QA/Windows` and `QA/Linux`. With Pillow installed, run `python tests/compare.py /path/to/QA`. This checks capture aspect ratios and renders Mono, Classic and Settings alongside the reference at the same logical width. It does not evaluate animation quality or prove pixel identity.

### Platform differences and release checks

The native title bar, menus, accessibility, window switching, system prompts, font rendering and desktop permissions follow the host OS. Realm uses Inter and custom vector equivalents for Apple-specific glyphs. Qt animation curves and the scrolling implementation approximate SwiftUI. The Settings folder control handles nonstandard companion locations. Wayland compositors may restrict focusing another application. ChatGPT versions can change their private desktop integration and sign-in storage. A running process alone cannot prove model requests use the selected account.

See the [release checks](../docs/VALIDATION.md) for tested environments and remaining limitations.
