// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "ModelAccounts",
    platforms: [.macOS(.v14)],
    targets: [
        .executableTarget(name: "ModelAccounts"),
        .testTarget(name: "ModelAccountsTests", dependencies: ["ModelAccounts"])
    ]
)
