# Local data and network access

Realm keeps its own account list, secondary profiles, display preferences, logs and cached updates on your computer. Realm has no cloud sync or remote analytics service. Files may also be included in your own OS backups. Some saved profile files contain credentials. They are not encrypted separately by Realm.

| System | Realm storage |
| --- | --- |
| macOS | `~/Library/Application Support/Codex Model Accounts`, settings in the `local.realm.codex-model-accounts` preferences domain, updates in `~/Library/Caches/local.realm.codex-model-accounts` |
| Windows | `%LOCALAPPDATA%\RealmNative\data` |
| Linux | `$XDG_DATA_HOME/RealmNative/data` or `~/.local/share/RealmNative/data` |

The workspace sign-in remains under the desktop companion's control. Realm uses it to read the workspace account and route requests when selected. The desktop app and OpenAI services have their own storage and data handling. Signing in and checking usage require OpenAI. A managed session sends model traffic through a local loopback endpoint to OpenAI. The macOS launcher connects to the desktop app it starts through private process pipes to provide the account menu. Updates use HTTPS to GitHub and its release asset hosts. Optional companion setup contacts the Microsoft Store or downloads the official OpenAI package.

## Remove saved data

Remove an inactive secondary account from its expanded row. This hides the entry and retains the profile for recovery. To clear all Realm profiles, finish your work and close the managed desktop app and Realm. Remove only the Realm storage listed above using your file manager. This permanently discards saved sign-ins and local settings in those folders. The workspace directory belongs to Codex and should stay in place. To revoke a remote session, use the account provider's session controls.

## Reporting problems

Use fictional profiles when demonstrating a bug. Never attach account files, browser sign-in URLs, raw logs, tokens, or screenshots showing your private account details to a public report.
