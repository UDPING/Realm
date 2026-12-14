# Realm 1.6.0 release checks

The public builds include an updater signed with a project-specific Ed25519 key. They do not have a Microsoft Authenticode signature or Apple Developer ID notarization. The macOS bundle is ad hoc signed. A system policy can prevent installation.

| Area | Tested |
| --- | --- |
| macOS | 11 Swift tests, Apple silicon and Intel executable slices, disk image validation, bundle signature verification and a local update of an isolated test copy using the signed DMG |
| Windows | Windows 11 Pro under x64 translation in a VM. Per-user setup, same-version replacement using the update flag, Start menu target, visible window, preferences, relaunch, uninstall and shortcut cleanup |
| Debian 12 and Ubuntu 24.04 | amd64 containers with Xvfb. Package installation with dependencies, first launch, keyboard navigation, relaunch, replacement, removal, and AppImage extraction and launch under emulation |
| Shared desktop UI | Mono, Classic, layout previews, themes, search and text selection, expanded and folded lists, many accounts, reset confirmation, canceled removal, aliases, sign-in cancellation, error state and persisted preferences |
| Account service | Seven integration tests each on Windows and Linux with isolated sign-ins and simulated upstream services. Includes streaming, account switching, parallel refresh, cleanup, reset validation, retry handling and registry recovery |
| Updater | Four tests on each system covering version ordering, signature and target rejection, download redirects, incomplete or corrupt packages and safe file replacement |

## Remaining checks

- Live browser sign-in, production model routing and real credit redemption require separate test accounts. Tests used disposable profiles and did not spend any real credits.
- Windows 10, Intel Mac hardware, a full Linux desktop reboot, Wayland focus handling, direct AppImage FUSE mounting and interactive PackageKit authorization still need validation. The command-line tools used for testing are not runtime requirements.
- Companion installation and startup depend on the current OpenAI desktop app. Installing the Linux companion package was tested separately. Chromium sandbox restrictions in a container prevented verifying the full managed desktop launch.
- The Windows and Linux apps use Inter, custom vector icons, native window controls and Qt transitions. The Mac app uses SwiftUI. Screenshots were compared at equal logical widths. Platform rendering and animations differ.
- The public update feed starts at 1.6.0. Verifying delivery of the next version to existing installations requires a later signed release.
