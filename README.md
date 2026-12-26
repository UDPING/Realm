<p align="center">
  <img src="docs/realm.png" alt="Realm — a desktop account switcher for Codex, showing the Mono layout" width="100%">
</p>

<p align="center">
  <strong><a href="https://github.com/UDPING/Realm/releases/latest">Download Realm</a></strong>
  &nbsp; · &nbsp; <a href="#first-launch">First launch</a>
  &nbsp; · &nbsp; <a href="#privacy">Privacy</a>
  &nbsp; · &nbsp; <a href="docs/BUILD.md">Build from source</a>
</p>

Realm lets you see which Codex account has room for another request. Compare five-hour and weekly limits, check reset times, and switch accounts without leaving your conversation. Each account keeps its own allowance.

## Download

| Platform | Installer | Requirements |
| --- | --- | --- |
| macOS | [Universal DMG](https://github.com/UDPING/Realm/releases/download/v1.6.3/Realm-1.6.3-macOS-universal.dmg) | macOS 14 or later, Apple silicon or Intel |
| Windows | [Windows Setup](https://github.com/UDPING/Realm/releases/download/v1.6.3/Realm-1.6.3-Windows-x64.exe) | Windows 10 or 11, x64 |
| Ubuntu & Debian | [Debian package](https://github.com/UDPING/Realm/releases/download/v1.6.3/Realm-1.6.3-Linux-amd64.deb) | amd64, glibc 2.36 or later |
| Linux portable | [AppImage](https://github.com/UDPING/Realm/releases/download/v1.6.3/Realm-1.6.3-Linux-amd64.AppImage) | x86-64, glibc 2.36 or later, AppImage support |
| Linux ARM64 | [Debian package](https://github.com/UDPING/Realm/releases/download/v1.6.3/Realm-1.6.3-Linux-arm64.deb) · [AppImage](https://github.com/UDPING/Realm/releases/download/v1.6.3/Realm-1.6.3-Linux-arm64.AppImage) | aarch64, glibc 2.39 or later |

Realm includes its runtimes. Online features require a compatible ChatGPT desktop app with Codex and a signed-in account. These builds are independent community software. The Mac app is ad hoc signed and the Windows installer is unsigned. Your OS may restrict installation. [Read the release checks](docs/VALIDATION.md) before using real accounts.

## First launch

1. **Install Realm.** On Mac, drag Realm into Applications. On Windows, run Setup and open **Realm (Codex)** from Start. On Linux, use your package installer or allow the AppImage to run in file properties.
2. **Pick a layout.** Try the sample accounts, then choose Mono or Classic. You can switch layouts in Settings.
3. **Connect Codex.** On Mac, install ChatGPT in Applications and sign in once. Finish any open work and quit the standard desktop app yourself. Open Codex through the icon in Realm. Windows and Linux can also guide you through installing the companion.
4. **Add an account** with **+**. Finish sign-in in your browser or choose **Copy link** to use a different browser on this computer. Keep the link private. Wait for the current response to finish, then choose an account to use for the next request.

## Two layouts

<table>
<tr>
<td width="50%" valign="top">
<strong>Mono</strong>
<p>Gold shows the five-hour balance. Lavender shows the week. Accounts with just a weekly limit get a single lavender ring. Select the dial to switch between reset times and countdowns.</p>
<img src="website/assets/Mono0.png" alt="Mono with the active account above a horizontal strip of three example accounts">
</td>
<td width="50%" valign="top">
<strong>Classic</strong>
<p>Compare every account in one list. Expand a row to see each balance next to its reset time. If you have a banked reset, review it here before using it.</p>
<img src="website/assets/Classic0.png" alt="Classic with five-hour and weekly balances in two columns">
</td>
</tr>
</table>

Use **⌘ F** on macOS or **Ctrl F** on Windows and Linux to search by displayed name, email or plan. Choosing an account changes the next request. It does not move credits, transfer a plan, or clear earlier limit messages.

## Privacy

**Realm stores your saved accounts, local profile files, settings, and logs on your device.** Realm has no hosted account database or analytics service. The screenshots in this repository use fictional sample profiles.

- Browser sign-in, usage checks, model requests, and reset actions communicate with OpenAI. The active model account is used for model requests. The workspace account still owns the conversation.
- A local service routes managed model requests on your computer. Update checks contact GitHub for a signed release list and installer downloads. They do not include your saved accounts or chats.
- Additional sign-ins use local files containing sensitive credentials. Protect your OS account. Removing a row keeps its profile on disk for recovery. Uninstalling Realm also retains local data. See [storage and removal](docs/PRIVACY.md).

## Updates

Realm checks for stable releases and downloads updates automatically. Use Settings to check manually or turn off automatic downloads. Realm verifies the Ed25519 signature on the release manifest and the SHA-256 digest of your package.

Starting in 1.6.2, choose **Restart to Update** when you’re ready, or **Later** to keep working. The download icon reopens the prompt. Finish your managed Codex session before restarting Realm. Debian may ask for administrator approval.

If an earlier Windows build doesn’t offer the update, close Realm and run [Windows Setup](https://github.com/UDPING/Realm/releases/download/v1.6.3/Realm-1.6.3-Windows-x64.exe). It keeps your profiles and settings.

---

[Build instructions](docs/BUILD.md) · [Platform notes](desktop-native/README.md) · [Report an issue](https://github.com/UDPING/Realm/issues) · [Third-party notices](docs/NOTICES.md)

Realm source is available under the [MIT License](LICENSE). Third-party software and marks retain their own terms.

Realm is an independent project. It is not affiliated with or endorsed by OpenAI.
