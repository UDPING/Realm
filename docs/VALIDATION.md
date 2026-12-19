# Realm 1.6.2 release checks

The [test guide](TESTING.md) covers reproduction. This matrix distinguishes installed builds from isolated tests and records what remains unverified.

| Environment | Verified |
| --- | --- |
| macOS on Apple silicon | 18 Swift tests and 17 Node tests. Universal executable slices, code signatures, DMG verification, rejection of a truncated download, and an isolated 1.6.1 → 1.6.2 upgrade with the signed release manifest. A separate launch harness checked the busy guard and reopening a new process. |
| Windows 11 Arm in Parallels, x64 translation | Fresh install, 1.6.1 upgrade, Start shortcut, second launch, setup lock, automatic update discovery, 18 service and updater tests, two activation tests, GUI, startup, uninstall and retained settings. A signed test update in an isolated copy exercised deferral, offline restore, restart and reopening. |
| Fedora ARM64 in Parallels, Hyprland | Final AppImage through FUSE, native Wayland window, foreground activation, desktop entry, four icon sizes, GTK icon lookup and clean SIGINT and SIGTERM exits. |
| Ubuntu 24.04 ARM64 in Parallels, Xvfb | Debian package, FUSE AppImage and extracted launch. A signed test update exercised deferral, offline restore, replacement, restart and settings preservation. |
| Debian 12 AMD64 user space under QEMU inside the Ubuntu VM, Xvfb | Debian package and extracted AppImage launcher. Native x64 hardware and direct AMD64 AppImage mounting were outside this run. |

Both Linux architectures passed 12 service and download checks, five integration tests, three binary compatibility tests, startup and GUI checks, a 1.6.1 Debian upgrade, removal and synthetic data preservation. The Debian and AppImage application trees matched on each architecture. The glibc check covered 173 AMD64 binaries at a ceiling of 2.36 and 178 ARM64 binaries at 2.39.

The offscreen SwiftUI and Qt Mono views with the update prompt both measured 440 × 364 logical points. The weekly Classic views measured 440 × 371. The Qt suites captured 28 states per platform. Linux dimensions matched across architectures. Windows matched 27 of 28 at equal scale. Its native removal confirmation was one logical pixel shorter. The tests include weekly-only limits, mixed accounts, update progress and errors, both layouts, search, folding, reset review and sign-in recovery. Font rasterization, native dialogs and animation rendering vary by OS.

## Account checks

Earlier candidate checks exercised foreground activation of an existing Codex process on macOS and Fedora. The final Windows build restored the signed-out companion three times in 47–62 ms. Authorized read-only checks on the Mac verified usage and model catalogs. Isolated selections survived reopening without changing the original account files. On the guests the real CLI produced a sign-in link and cancelled cleanly. Service tests used temporary profiles and simulated upstream responses for switching, failures and resets.

## Performance samples

Three paired runs compared the 1.6.1 service at `7914348` with the updated service on the same Mac using bundled Node 22.22.0. Each run alternated between two fixture accounts 12 times after refresh. The median of the three run medians fell from **64.2 ms to 38.7 ms**. Additional limit reads fell from **12 to zero** per run. Advancing the clock by 31 seconds triggered a fresh read. The timing includes fixture polling and excludes internet latency.

One final Windows VM run measured 1,514 ms and 109 MiB GUI working set on fresh launch, then 445 ms and 93 MiB on relaunch. These single observations do not establish a general startup, memory or battery improvement.

## Limits and distribution

- Completed browser authorization, live signed-in switching with new model requests in the guests, real credit redemption and interactive PackageKit approval remain unverified. The tests did not export personal sign-ins to the guests.
- Windows 10, native Windows x64 and Intel Mac hardware were outside the test matrix. Fedora’s custom Quickshell panel displayed a generic glyph even though GTK resolved the Realm icon.
- Updates use an Ed25519-signed manifest. The Mac application is ad hoc signed without Apple notarization. Windows Setup has no Authenticode signature. Local policy may restrict installation.
- The helper still needs readable credential files. Existing profiles retain their storage format. See [local storage and recovery](PRIVACY.md).
