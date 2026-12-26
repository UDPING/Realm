# Testing a Realm release

Build with the [packaging instructions](BUILD.md). Use disposable OS profiles and temporary homes for installer, session failure, reset, and update tests. Never include profile files, sign-in links, raw logs or VM screenshots in release assets.

## Shared checks

Run from the repository root with Node 22 and, for Swift, Xcode on macOS.

```sh
node --test tests/*.test.mjs updates/update.test.mjs desktop-native/tests/download.test.mjs
REALM_STAGE="$PWD/shared" node --test desktop-native/tests/service.test.mjs
swift test --package-path macOS/desktop
```

The service command above uses temporary credentials and executable scripts on macOS and Linux. On Windows, run the installer suite with the compiled fixture bridge instead. The slow-account regression holds one usage request for 2.5 seconds and verifies that a warm switch to another profile finishes while that request is still pending.

Follow the [desktop build and test instructions](../desktop-native/README.md#developer-build) to exercise the staged service, real CLI sign-in through cancellation, startup and UI suites. Check the version and verification key in each extracted package. Compare the installed resources with the staging tree. Verify both the ELF architecture and the highest required glibc version on Linux.

## Installation and recovery

- **Mac** — Run `node tests/mac-upgrade.mjs <older-app> <candidate-dmg> <candidate-app>` using trusted local packages. This checks the code signatures and upgrades a temporary copy with a temporary test key. Append the path to the signed `realm-update.json` to exercise the older release’s original verification key. A truncated package must fail without replacing the old app. A successful upgrade must install the expected executable, public key and account helpers.
- **Windows** — Use a clean, interactive test profile and the [installer suite](../desktop-native/tests/windows-installer.ps1). Check the Start shortcut, automatic update discovery, duplicate launch, setup lock, preferences after upgrade and retained data after uninstall. Repeat with the previous installer and its SHA-256 digest.
- **Linux** — On a disposable Debian or Ubuntu VM with dependencies installed, run the commands below as a regular user with sudo. The replacement test refuses an existing installation, installs both packages in sequence and removes the test installation. Use absolute paths for the AppImage and run it with the Debian package removed so the portable launcher registers its own icon.

```sh
xvfb-run -a bash desktop-native/tests/linux-replacement.sh --disposable-vm previous.deb candidate.deb
xvfb-run -a bash desktop-native/tests/linux-package.sh /tmp/realm-captures /absolute/path/to/Realm.AppImage
xvfb-run -a python3 desktop-native/tests/linux-shutdown.py /absolute/path/to/Realm.AppImage
```

Check the live X11 window class against the desktop entry. On Wayland verify the application ID, desktop entry, icon lookup and the actual shell separately. Some panels provide their own glyphs. Confirm that a clean exit releases the instance lock.

## Before publishing

1. Review Mono, Classic, Settings, the layout chooser, account details, and the update prompt at the same logical widths. Exercise light and dark modes, single and dual limits, missing usage, search, long lists, cancellation and retry.
2. With isolated data, verify interrupted sign-in, expired and revoked accounts, concurrent selection and removal, and reset recovery with simulated credits. Use separate interactive test accounts to validate a completed sign-in and a live model request when available.
3. In a test copy, stage a signed higher version. Choose **Later**, reopen offline, review from the download icon, then **Restart to Update**. Verify the old process exits, one new window opens and the selection and settings survive. Confirm the action is blocked while the managed companion is in use.
4. Inspect each outgoing commit and unpacked installer for private data. Sign the six package digests and verify with the previous release’s public key. Check every draft asset name, byte count and SHA-256 digest against the local files before making the release public.
