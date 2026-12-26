# Realm 1.6.3 release checks

These checks used temporary profiles. The [test guide](TESTING.md) covers reproduction. The previous release was 1.6.2.

| Environment | Verified |
| --- | --- |
| macOS on Apple silicon | 19 Swift tests and 34 Node tests. Universal app validation, DMG checksum, rejection of a truncated package and isolated 1.6.2 → 1.6.3 upgrade using the signed manifest. |
| Windows 11 Arm in Parallels, x64 translation | Fresh install and upgrade, Start shortcut, setup lock, second launch, auto-update discovery, 21 service and updater checks, two activation tests, GUI and startup, 134 installed files, uninstall and retained preferences. A signed test update exercised deferral, offline restore and restart. |
| Ubuntu 24.04 ARM64 in Parallels | Debian package, FUSE AppImage and extracted launch. A signed test update exercised deferral, offline restore, replacement, restart and retained settings. |
| Debian 12 AMD64 user space under QEMU in the Ubuntu VM | Debian package and extracted AppImage. Direct AMD64 FUSE mounting and native x64 hardware were outside this run. |

Both Linux builds passed 15 service and download checks, five integration tests, three binary compatibility tests, startup, GUI, signal handling, 1.6.2 Debian upgrade, removal and synthetic account preservation. The Debian and AppImage application trees matched on each architecture. The glibc checks covered 173 AMD64 binaries through 2.36 and 178 ARM64 binaries through 2.39.

## Windows and session handling

With the signed-out Windows companion, Realm restored a minimized managed window three times in 47–78 ms. With an independently opened companion, three activations took 16–78 ms. Realm retained the standard session and displayed guidance instead of starting another instance. On Ubuntu ARM64, three managed activations took 176–181 ms under Xvfb and Fluxbox. These are individual test observations including polling time.

The real CLI produced a sign-in link and cancelled cleanly on Windows and both Linux architectures. Automated tests used fixtures for account selection, isolation, missing or expired credentials, interrupted sign-in, network failure and banked resets. No personal sessions were transferred to the guests.

## Interaction and performance

The Qt suites captured 28 states per target. Both Linux builds matched each other in size. Windows matched 27 at equivalent scale. Its native removal confirmation was one logical pixel shorter. Offscreen SwiftUI and Qt views both measured 440 × 338 for a weekly-only Mono account with one reset, 440 × 371 for weekly Classic, and 440 × 364 for the Mono update prompt. This checks layout geometry. Fonts and native dialogs can render differently.

Three paired runs on one Mac used bundled Node 22.22.0 and the Windows/Linux service with a simulated 2.5-second limit request on a different account. The previous service finished the switch in 2,537, 4,557 and 2,579 ms. The candidate finished in 38 ms in each run, while the other read was still pending. Both versions issued zero additional limit reads in a separate sequence of twelve warm switches. These measurements exclude real network latency.

One Windows run measured 2,552 ms to a responsive fresh window with 109 MiB GUI working set and 709 ms with 92 MiB on relaunch. This sample does not establish a general startup, memory or battery improvement.

## Limits and distribution

- Completed browser authorization, new model requests using live guest accounts, real credit redemption and interactive PackageKit approval were outside this run.
- Windows 10, native Windows x64, Intel Mac hardware and a live Wayland desktop were not tested for this release. The Sway and Hyprland response tests use simulated command results. The previously reported custom Fedora panel icon remains unverified.
- Both updater versions verified the Ed25519 signature and the sizes and SHA-256 digests of all six packages. The Mac app uses an ad hoc signature without Apple notarization. Windows Setup lacks an Authenticode signature. Local policy may restrict installation.
- Existing profiles retain their storage format. The helper requires readable credentials. See [local storage and recovery](PRIVACY.md).
