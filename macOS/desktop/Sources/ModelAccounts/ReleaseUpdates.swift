import Foundation
import Observation

/// Starts only in the packaged app. The verifier has no dependency on account state.
@MainActor @Observable
final class ReleaseUpdates {
    private struct Message: Decodable, Sendable {
        let state: String
        let version: String?
    }
    var enabled = UserDefaults.standard.object(forKey: "autoUpdates") as? Bool ?? true {
        didSet { UserDefaults.standard.set(enabled, forKey: "autoUpdates") }
    }
    private(set) var working = false
    private(set) var ready = false
    private(set) var installed = false
    private(set) var label = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.6.1"
    private var failed = false
    private var lastCheck: Date {
        get { UserDefaults.standard.object(forKey: "updateCheckDate") as? Date ?? .distantPast }
        set { UserDefaults.standard.set(newValue, forKey: "updateCheckDate") }
    }

    func schedule(_ controller: CodexController) async {
        guard Bundle.main.bundleIdentifier == "local.realm.codex-model-accounts", !controller.manualSession else { return }
        try? await Task.sleep(for: .seconds(9))
        while !Task.isCancelled {
            let seconds = Date().timeIntervalSince(lastCheck)
            if enabled && !installed && !working && (ready || seconds < 0 || seconds >= (failed ? 3600 : 21600)) {
                await check(controller)
            }
            try? await Task.sleep(for: .seconds(60))
        }
    }

    func check(_ controller: CodexController) async {
        guard !working && !installed else { return }
        working = true
        defer { working = false }
        if !ready {
            lastCheck = Date()
            label = "Checking…"
            let result = await Self.invoke("check")
            if result?.state == "current" {
                failed = false
                label = "Up to date"
                return
            }
            guard result?.state == "ready" else {
                failed = true
                label = "Retry"
                return
            }
            ready = true
            label = "Install " + (result?.version ?? "update")
            if !enabled { return }
        }
        guard !controller.isBusy && controller.accountAction == nil && controller.connection != .connected else {
            label = "Waiting for idle"
            return
        }
        label = "Installing…"
        let result = await Self.invoke("apply")
        installed = result?.state == "installed"
        ready = false
        failed = !installed
        label = installed ? "On next launch" : "Retry"
    }

    private nonisolated static func invoke(_ command: String) async -> Message? {
        await Task.detached(priority: .utility) {
            guard let script = Bundle.main.url(forResource: "update", withExtension: "mjs"),
                  let executable = Bundle.main.executableURL else { return nil as Message? }
            let process = Process()
            process.executableURL = executable.deletingLastPathComponent().appending(path: "node")
            let cache = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0].appending(path: "local.realm.codex-model-accounts")
            process.arguments = [script.path, "mac", cache.path, command]
            process.environment = ["PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": FileManager.default.homeDirectoryForCurrentUser.path]
            let output = Pipe()
            process.standardOutput = output
            process.standardError = FileHandle.nullDevice
            do {
                try process.run()
                let data = output.fileHandleForReading.readDataToEndOfFile()
                process.waitUntilExit()
                guard process.terminationStatus == 0, let line = data.split(separator: 10).last else { return nil }
                return try JSONDecoder().decode(Message.self, from: Data(line))
            } catch { return nil }
        }.value
    }
}
