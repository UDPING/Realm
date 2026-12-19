# Realm desktop candidate

**Release status — held for validation.** The local candidates retain the 1.6.1 version number. They differ from the published 1.6.1 binaries. Do not use their checksums in a public update manifest.

## Changes under review

- Expanded rows pair each limit with its renewal time. The gold and lavender indicators match the Mono gauge. Banked resets appear only when the balance is positive.
- **Copy link** lets you finish Add Account in another browser on the same computer. The helper validates the destination and streams the link over private IPC. A failed default browser no longer cancels sign-in.
- Missing or expired sign-ins stay listed. Add the same secondary account to repair a missing or expired login. Repeated explicit revocations can hide an inactive secondary account. The active and workspace accounts are protected. Removal retains local profiles for recovery.
- Selection and removal check the latest registry state in the write queue. New secondary profiles check their saved account identifier before use. Mac model discovery retries after transient errors and checks the selected account again after asynchronous reads.
- Switches reuse fresh usage for up to 30 seconds, while still validating the target session and catalog. All platforms now load the same usage and reset RPC implementation.
- Mac reset retries reuse the original request key across helper restarts. Automated tests use simulated credits exclusively.

## Verification matrix

| Environment | Verified | Outstanding |
| --- | --- | --- |
| Mac, Apple silicon | 14 Swift tests, 14 Node tests, 11 isolated service tests with bundled Node 22.22.0, universal slices, signature and mounted DMG checks, truncated download rejection and isolated 1.6.0 upgrade with a temporary test key | Intel hardware, clean-machine upgrade, live managed desktop switching |
| Mac, installed Codex | Three foreground checks retained the original process. Three authorized read-only identity, usage and catalog probes succeeded. Six isolated account selections survived reopening the test registry. Each model catalog request used the expected account and returned a nonempty response. Temporary copies excluded refresh tokens. Credential files and registry compared equal before and after. Sign-in link creation and cancellation left no temporary profile. | Completed browser authorization, real inference with a newly selected account |
| Windows 11 Arm, Parallels, x64 translation | Installation, same-version replacement, launch, preferences, uninstall, 15 service and updater tests, two activation tests, GUI and startup. The packaged CLI generated a sign-in link and cancelled cleanly in an isolated profile. Three restores of the same real Codex process took 46–47 ms at 25 ms polling resolution. | Windows 10, native x64 hardware, signed-in switching and updates to a higher version |
| Fedora Arm, Parallels, Hyprland | Source build with guest Qt, four integration tests, 11 service tests, GUI suite, manual launch, layout, empty state, settings and exit. Installed desktop companion and verified its RPM against the vendor key in an isolated database. Three live window transfers returned focus to the expected Codex PID. The private AppImage passed launch, Mono persistence, restart, focus, clean exit, isolated icon registration, real sign-in link generation and cancellation. | Desktop shell icon rendering, browser authorization with a working desktop portal, final Debian and AppImage packages on both architectures, fresh install and upgrade |
| Ubuntu 24.04 ARM64, Parallels, Xvfb | Four integration tests, 12 service and download checks, isolated sign-in link cancellation, GUI and startup tests, 20 captured states. The rebuilt Debian package and both AppImage launch modes passed welcome, accounts, settings, search, restart and clean exit. Same-version Debian replacement and removal preserved a synthetic account file and the Mono setting. | Physical desktop shell, completed browser sign-in and higher-version update |
| Debian 12 x64 user space, QEMU inside Ubuntu ARM64 Parallels, Xvfb | Three ELF checks, four integration tests, 11 service tests, download test, GUI, startup, real CLI sign-in link and cancellation. The rebuilt Debian package passed installation, replacement, restart, removal and synthetic registry preservation. The extracted AppImage passed launcher, icon, settings, search and restart checks. Both passed three signal checks each. | Native x64 hardware, direct AppImage runtime and FUSE, real desktop authorization and higher-version upgrade |

The current Hyprland dispatcher uses Lua. Its replacement was exercised against a live Wayland window after the older command failed. The Windows test binary predates this Linux-only dispatcher change. Rebuild all targets together before publication.

## Package compatibility

The private Fedora ARM64 AppImage requires glibc 2.44. The packaging check identified four incompatible libraries for Ubuntu 24.04 ARM64. The math extension and SQLite require 2.44, and GLib and Pixman require 2.43. Keep this build off the public update channel. The same check accepted the published 1.6.1 amd64 and arm64 Debian package contents at their respective 2.36 and 2.39 minimum versions.

The Ubuntu ARM64 candidate passed the 2.39 limit for all 178 binaries with versioned glibc requirements in each format. Both extracted application trees had identical contents, including link targets. The packaging gate now rejects mixed ELF architectures. On X11 the portable launcher now declares the observed window class `Realm`. Wayland keeps the desktop ID `realm-native`. All six launch and restart checks matched the live X11 class to the desktop entry.

Both x64 packages passed the 2.36 check across 173 binaries with glibc requirements. Their extracted application trees matched, including link targets. The two Linux environments produced matching aspect ratios across all 20 GUI captures. Windows matched 19 of 20, with a one-logical-pixel difference in the removal prompt height. These checks measure geometry only.

The Ubuntu AppImage previously crashed on both terminal interrupt attempts and left its instance lock behind. Signal delivery now wakes the Qt event loop through a nonblocking pipe. On the rebuilt AppImage and installed Debian package, all six SIGINT and SIGTERM checks returned status zero and removed the lock. These checks ran with no connected desktop. To reproduce, run `xvfb-run -a python3 desktop-native/tests/linux-shutdown.py /path/to/Realm` on a dedicated display.

On a clean disposable Debian or Ubuntu guest, run `xvfb-run -a bash desktop-native/tests/linux-replacement.sh --disposable-vm previous.deb candidate.deb` as a regular user with sudo and the package dependencies installed. This installs both trusted packages in sequence, starts each with a temporary home, checks the installed service and removes the package. The test refuses an existing installation. Use `linux-package.sh` separately for each package format. Run the standalone AppImage test after removing the Debian package to exercise portable launcher registration.

To exercise the Mac updater, run `node tests/mac-upgrade.mjs <older-app> <candidate-dmg> <candidate-app>` with trusted local artifacts. The test checks the application signatures, copies the old app into a temporary directory, and creates a temporary verification key for that copy. It verifies that a truncated package leaves the old version intact and that a successful upgrade restores the packaged public key.

## Measurements

Three paired runs compared commit `7914348` with the candidate on the same Mac using bundled Node 22.22.0. Each run alternated between two fixture accounts 12 times after initial refresh. The median of the three run medians fell from 64.2 ms to 38.7 ms (about 40%). Additional limit reads fell from 12 to zero per run. A separate test advanced the clock by 31 seconds and verified a fresh read. These timings include the fixture polling delay and exclude real network latency.

A single Windows launch sample changed from 1,679 ms and 107 MiB to 1,642 ms and 108 MiB. The warm candidate sample was 913 ms and 108 MiB. These samples do not establish a startup or memory improvement.

## Security and distribution

The [storage guide](PRIVACY.md) explains credential files, local recovery and clipboard history. Existing credentials were not migrated. The account helper still requires readable files. Platform vault integration and encrypted migration remain unverified. The Mac candidate is ad hoc signed and the Windows installer has no Authenticode signature.

Before release, rerun the platform matrix on the final versioned packages, validate the updater and uninstaller, inspect each payload for private data and verify the signed update manifest and checksums. Do not use personal profiles for destructive tests.
