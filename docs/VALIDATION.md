# Realm 1.6.1 release checks

The release manifest is signed with Ed25519. The Mac app is ad hoc signed without notarization and the Windows installer has no Authenticode signature. Local policy may restrict installation.

## Desktop checks

| Environment | Scope |
| --- | --- |
| macOS | 11 Swift tests, universal executable slices, disk image verification, isolated 1.6.0 to 1.6.1 signed upgrade, Finder icon contrast in dark mode |
| Windows 11 under Parallels | Per-user setup, 1.6.0 upgrade, repair after VM interruption, normal and conflicting Qt environments, duplicate activation, update lock, preferences, shortcuts and uninstall. Final package passed 8 service tests, 5 updater tests, widget and startup suites. |
| Fedora ARM64 under Parallels | Native AppImage launched through FUSE on Hyprland with the Wayland app ID realm-native. Tested layout selection, Settings, restart, normal quit and desktop file creation. |
| Debian 12 amd64 and Ubuntu 24.04 arm64 | Earlier container checks included 8 service tests, 5 updater tests, 3 profile tests, startup and GUI scenarios, Debian installation and removal, x64 package upgrade and portable extraction. These checks preceded final icon packaging. |

The widget suites cover layout previews, Mono, Classic, themes, search, folding and expanding lists, large account lists, reset review, removal cancellation, aliases, sign-in cancellation and error handling. Screenshots were compared at matching logical widths against the Mac reference. Platform controls, type, icons and animation rendering differ.

## Performance samples

Three repeated five-account fixture polls reduced UI messages from 10 to 5 and serialized traffic from 23,257 to 11,647 bytes. Median poll time was effectively unchanged at 324 versus 323 ms. Preview, countdown and poll timers now stop when the window is hidden.

Five warm Debian x64 launches per build under translation gave median visible-window times of 544 and 543 ms, service readiness of 761 and 746 ms, and GUI RSS of 101.53 and 101.63 MiB. The Windows VM recorded 565 and 474 ms median warm launch times over three runs per build before the final Qt bootstrap change. VM timing varies with host load. These measurements do not establish a general launch speed or battery improvement.

## Remaining checks

- Live browser sign-in, model routing and credit redemption require dedicated accounts. Tests used disposable profiles and simulated upstreams.
- Windows 10, Intel Mac hardware, final x64 Linux packages in a full desktop VM, interactive PackageKit authorization and a full companion installation remain unverified.
- One terminal interrupt on Fedora produced a segmentation fault. Normal quit succeeded on repeat runs. The Hyprland panel showed a generic symbol during testing, even with the Wayland desktop ID registered. Shell-specific icon caches and forced termination need further investigation.
- The CLI still uses file credentials. See [local storage](PRIVACY.md) for protection and removal details.
