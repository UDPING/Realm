import AppKit
import Observation

/// A verified download can wait across launches. Applying it always needs a user action.
@MainActor @Observable
final class ReleaseUpdates {
    struct Message: Decodable, Sendable {
        let state: String
        var version: String?
        var percent: Int?
    }

    enum Phase: Equatable {
        case idle, checking, downloading(Int), current, ready(String), installing, failed, installed
    }

    enum Command: Equatable, Sendable {
        case check, pending, apply(String)

        var arguments: [String] {
            switch self {
            case .check: ["check"]
            case .pending: ["pending"]
            case let .apply(version): ["apply", version]
            }
        }
    }

    typealias Progress = @MainActor @Sendable (Int) -> Void
    typealias Runner = @Sendable (Command, @escaping Progress) async -> Message?
    private let run: Runner
    private let defaults: UserDefaults
    private(set) var phase: Phase = .idle
    private(set) var expanded = false
    var enabled: Bool {
        didSet { defaults.set(enabled, forKey: "autoUpdates") }
    }
    init(defaults: UserDefaults = .standard, run: @escaping Runner = { await ReleaseUpdates.invoke($0, progress: $1) }) {
        self.defaults = defaults
        self.run = run
        self.enabled = defaults.object(forKey: "autoUpdates") as? Bool ?? true
    }

    var working: Bool {
        switch phase {
        case .checking, .downloading, .installing: true
        default: false
        }
    }

    var showsIcon: Bool {
        switch phase {
        case .idle, .checking, .current: false
        default: true
        }
    }

    var label: String {
        switch phase {
        case .idle: Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.6.2"
        case .checking: "Checking…"
        case let .downloading(percent): "Downloading \(percent)%"
        case .current: "Up to date"
        case .ready: "Update ready"
        case .installing: "Updating…"
        case .failed: "Retry"
        case .installed: "Restart Realm"
        }
    }

    func schedule(_ controller: CodexController) async {
        guard Bundle.main.bundleIdentifier == "local.realm.codex-model-accounts", !controller.manualSession else { return }
        try? await Task.sleep(for: .seconds(9))
        guard !Task.isCancelled else { return }
        if phase == .idle, FileManager.default.fileExists(atPath: Self.cache.appending(path: "updates/mac.json").path) {
            await restore()
        }
        while !Task.isCancelled {
            let last = defaults.object(forKey: "updateCheckDate") as? Date ?? .distantPast
            let seconds = Date().timeIntervalSince(last)
            if enabled && !working && phase != .installed && (seconds < 0 || seconds >= (phase == .failed ? 3600 : 21600)) {
                await check(manual: false)
            }
            try? await Task.sleep(for: .seconds(60))
        }
    }

    func restore() async {
        guard phase == .idle else { return }
        let message = await run(.pending) { _ in }
        guard phase == .idle, message?.state == "ready", let version = message?.version else { return }
        show(version, manual: false)
    }

    private func show(_ version: String, manual: Bool) {
        phase = .ready(version)
        expanded = manual || defaults.string(forKey: "deferredUpdate") != version
    }

    func toggleDetails() {
        if expanded { dismiss() } else { expanded = true }
    }

    func dismiss() {
        if case let .ready(version) = phase { defaults.set(version, forKey: "deferredUpdate") }
        expanded = false
    }

    func check(manual: Bool = true) async {
        guard !working, phase != .installed else { return }
        let previous = phase
        if manual, case .ready = previous { expanded = true; return }
        defaults.set(Date(), forKey: "updateCheckDate")
        phase = .checking
        let message = await run(.check) { [weak self] percent in
            guard (0...100).contains(percent) else { return }
            self?.phase = .downloading(percent)
        }
        if message?.state == "current" {
            phase = .current
            expanded = false
        } else if message?.state == "ready", let version = message?.version {
            show(version, manual: manual)
        } else if case .ready = previous {
            // A failed background check must not hide a verified offline update.
            phase = previous
        } else {
            phase = .failed
            expanded = manual
        }
    }

    func restart(_ controller: CodexController) async {
        guard !working else { return }
        controller.refresh()
        guard controller.updateBlocker == nil else { return }
        if phase == .installed { return await relaunch() }
        guard case let .ready(version) = phase else { return }
        phase = .installing
        let message = await run(.apply(version)) { _ in }
        guard message?.state == "installed", message?.version == version else {
            phase = .failed
            expanded = true
            return
        }
        defaults.removeObject(forKey: "deferredUpdate")
        phase = .installed
        await relaunch()
    }

    private func relaunch() async {
        guard Bundle.main.bundleIdentifier == "local.realm.codex-model-accounts" else { return }
        phase = .installing
        let config = NSWorkspace.OpenConfiguration()
        config.createsNewApplicationInstance = true
        do {
            let app = try await NSWorkspace.shared.openApplication(at: Bundle.main.bundleURL, configuration: config)
            guard app.processIdentifier != ProcessInfo.processInfo.processIdentifier else {
                phase = .installed
                return
            }
            NSApp.terminate(nil)
        } catch {
            // Installation succeeded. Leave this window open with a retry action.
            phase = .installed
            expanded = true
        }
    }

    private nonisolated static var cache: URL {
        FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            .appending(path: "local.realm.codex-model-accounts")
    }

    private nonisolated static func invoke(_ command: Command, progress: @escaping Progress) async -> Message? {
        await Task.detached(priority: .utility) { () -> Message? in
            guard let script = Bundle.main.url(forResource: "update", withExtension: "mjs"),
                  let executable = Bundle.main.executableURL else { return nil }
            let process = Process()
            process.executableURL = executable.deletingLastPathComponent().appending(path: "node")
            process.arguments = [script.path, "mac", cache.path] + command.arguments
            process.environment = ["PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": FileManager.default.homeDirectoryForCurrentUser.path]
            let output = Pipe()
            process.standardOutput = output
            process.standardError = FileHandle.nullDevice
            do {
                try process.run()
                var result: Message?
                for try await line in output.fileHandleForReading.bytes.lines {
                    let message = try JSONDecoder().decode(Message.self, from: Data(line.utf8))
                    if message.state == "downloading", let percent = message.percent {
                        await progress(percent)
                    } else {
                        result = message
                    }
                }
                process.waitUntilExit()
                return process.terminationStatus == 0 ? result : nil
            } catch { return nil }
        }.value
    }
}
