# Building Realm

The SwiftUI app in `macOS/desktop` defines the product experience. Windows and Linux share the Qt Widgets implementation in `desktop-native`. The three builds share account code in `shared` and the release protocol in `updates`.

## macOS

Use macOS with Xcode 26 or newer with Icon Composer support, a Swift 6 toolchain, the macOS SDK, Python 3, and the system packaging tools. Run these commands at the repository root. The build downloads both pinned Node distributions, checks their digests, compiles both Mac architectures, and packages the Swift app with its runtime.

```sh
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
python3 -m venv /tmp/realm-packaging
. /tmp/realm-packaging/bin/activate
python -m pip install ds-store==1.3.3 mac-alias==2.2.3
swift test --package-path macOS/desktop
tools/build-mac.sh
tools/package-mac.sh
```

Look in `dist/Realm` for the DMG. By default the script signs locally with an ad hoc identity. It does not notarize the build. No installed Realm app or user profile is used as a build input.

## Windows and Linux

Follow the [Debian builder instructions](../desktop-native/README.md#developer-build). Copy the Windows EXE and both Linux architectures’ DEB and AppImage files into `dist/Realm` beside the universal DMG. Keep staging, test fixtures and local sign-ins out of release assets.

## Update protocol

Run `node --test tests/*.test.mjs updates/update.test.mjs desktop-native/tests/download.test.mjs` with Node 22 or later. The release manifest binds the product, stable version, target, file size and digest to the public key in `updates/public.pem`. The clients reject an invalid signature, unknown target, stale version, redirected download outside the approved hosts or a mismatched package. Checks run at launch when due, then at six-hour intervals. Settings includes a manual check and a switch for automatic downloads. Installation starts when the user chooses **Restart to Update**. See the [test guide](TESTING.md) for isolated upgrade checks.

A maintainer with the corresponding private key can run the following from the repository root. Keep that key outside the repository. Forks must set their own release location, product identifier and verification key before shipping.

```sh
node updates/sign.mjs dist/Realm "$REALM_RELEASE_KEY"
(cd dist/Realm && shasum -a 256 Realm-1.6.2-* realm-update.json > SHA256SUMS)
```

Publish only the six named installers, `realm-update.json` and `SHA256SUMS` under the matching stable version tag. Make the release public after all assets are uploaded. The signature authenticates updates for existing installations. It is separate from Apple notarization and Windows Authenticode.
