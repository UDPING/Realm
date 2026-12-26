import AppKit
import Foundation
import Observation

struct AccountRegistry: Decodable {
    struct Account: Decodable, Identifiable, Equatable {
        let id: String
        let name: String
        let plan: String
    }

    let accounts: [Account]
    let modelAccount: String?
}

@MainActor
@Observable
final class CodexController {
    enum Connection: Equatable {
        case closed, standard, connected, starting, switchingOff

        var title: String {
            switch self {
            case .closed: "Codex closed"
            case .standard: "Standard Codex"
            case .connected: "Connected"
            case .starting: "Starting Codex"
            case .switchingOff: "Opening standard Codex"
            }
        }
    }

    let updates = ReleaseUpdates()
    private var nodePaths: [String] {
        let bundled = Bundle.main.executableURL?.deletingLastPathComponent().appending(path: "node").path
        return [bundled, "/opt/homebrew/bin/node", "/usr/local/bin/node"].compactMap { $0 }
    }
    private let bundle = URL(fileURLWithPath: "/Applications/ChatGPT.app")
    private let storage: URL
    let manualSession: Bool
    private let openLogin: (URL) -> Bool
    private(set) var registryError: String?

    init(storage: URL = FileManager.default.homeDirectoryForCurrentUser
        .appending(path: "Library/Application Support/Codex Model Accounts"),
         manualSession: Bool = CommandLine.arguments.contains("--manual-session"),
         openLogin: @escaping (URL) -> Bool = { NSWorkspace.shared.open($0) }) {
        self.openLogin = openLogin
        self.storage = storage
        self.manualSession = manualSession
    }
    private var applications: [NSRunningApplication] {
        NSRunningApplication.runningApplications(withBundleIdentifier: "com.openai.codex")
            .filter { $0.bundleURL?.standardizedFileURL == bundle && !$0.isTerminated }
    }

    private var workerIsAlive: Bool {
        guard let contents = try? String(contentsOf: storage.appending(path: "launcher.lock"), encoding: .utf8),
              let pid = Int32(contents.trimmingCharacters(in: .whitespacesAndNewlines)), pid > 1 else { return false }
        return kill(pid, 0) == 0
    }

    private var switcherReady: Bool {
        guard workerIsAlive,
              let contents = try? String(contentsOf: storage.appending(path: "launcher.ready"), encoding: .utf8),
              let pid = Int32(contents.trimmingCharacters(in: .whitespacesAndNewlines)) else { return false }
        return applications.contains { $0.processIdentifier == pid }
    }

    struct Usage: Decodable {
        struct Window: Decodable {
            let remaining: Int
            let label: String
            let reset: String
            let resetsAt: TimeInterval?
        }
        let limits: [Window]
        let signedIn: Bool?
        var revoked: Bool? = nil
        let email: String?
        let banked: Int?
        let creditID: String?
        let expiresAt: TimeInterval?
        let canRedeem: Bool?
        var displayName: String? = nil
        var signInName: String? = nil

        func fresh(since updated: Date, at now: Date, interval: Int) -> Bool {
            guard (0..<Double(interval)).contains(now.timeIntervalSince(updated)) else { return false }
            func crossed(_ timestamp: TimeInterval?) -> Bool {
                guard let timestamp else { return false }
                return timestamp > updated.timeIntervalSince1970 && timestamp <= now.timeIntervalSince1970
            }
            return !crossed(expiresAt) && !limits.contains { crossed($0.resetsAt) }
        }

        static func parse(_ data: Data) throws -> Usage {
            let snapshot = try JSONDecoder().decode(Self.self, from: data)
            return try snapshot.validated()
        }

        func validated() throws -> Usage {
            guard signedIn != false, !limits.isEmpty || banked != nil,
                  limits.allSatisfy({ (0...100).contains($0.remaining) }) else {
                throw LaunchIssue("No current limits available.")
            }
            return self
        }
    }

    private(set) var usage: [String: Usage] = [:]
    private(set) var accountAction: String?
    private(set) var refreshingIDs: Set<String> = []
    private(set) var failedUsageIDs: Set<String> = []

    private(set) var signedOut: Set<String> = []
    private(set) var resetMessages: [String: String] = [:]
    @ObservationIgnored private var logoutAt: [String: Date] = [:]
    private(set) var updatedAt: [String: Date] = [:]
    @ObservationIgnored private var retryAfter: [String: Date] = [:]

    @ObservationIgnored private var fetchingBatch = false

    func updateUsage(automatic: Bool = false, interval: Int = 60) async {
        guard !automatic || !manualSession, !fetchingBatch, !isBusy, registryError == nil,
              accountAction == nil, !accounts.isEmpty else { return }
        let now = Date()
        var queue = accounts.compactMap { account -> String? in
            let id = account.id
            guard !refreshingIDs.contains(id) else { return nil }
            if automatic {
                if id == "first" && connection != .connected { return nil }
                if let retry = retryAfter[id] {
                    // Retry independently of a longer user-selected polling interval.
                    if (0...180).contains(retry.timeIntervalSince(now)) { return nil }
                } else if let updated = updatedAt[id],
                          usage[id]?.fresh(since: updated, at: now, interval: interval) == true { return nil }
            }
            return id
        }
        guard !queue.isEmpty else { return }
        if let index = queue.firstIndex(of: selectedID), index != 0 {
            queue.insert(queue.remove(at: index), at: 0)
        }

        fetchingBatch = true
        defer { fetchingBatch = false }
        // Limit simultaneous CLI readers. Each completion immediately frees a slot.
        await withTaskGroup(of: Void.self) { group in
            var running = 0
            for id in queue {
                if running == 3 {
                    await group.next()
                    running -= 1
                }
                guard !Task.isCancelled, accountAction == nil, !isBusy else { break }
                group.addTask { await self.updateUsage(for: id) }
                running += 1
            }
        }
    }

    func updateUsage(for id: String) async {
        guard !Task.isCancelled, registryError == nil, accountAction == nil, !isBusy,
              accounts.contains(where: { $0.id == id }), refreshingIDs.insert(id).inserted else { return }
        defer { refreshingIDs.remove(id) }
        do {
            let data = try await request("limits", id: id)
            try Task.checkCancellation()
            let raw = try JSONDecoder().decode(Usage.self, from: data)
            guard accounts.contains(where: { $0.id == id }) else { return }
            if raw.signedIn == false {
                let prior = raw.revoked == true ? logoutAt[id] : nil
                signedOut.insert(id)
                logoutAt[id] = raw.revoked == true ? (prior ?? Date()) : nil
                usage[id] = nil
                updatedAt[id] = nil
                failedUsageIDs.remove(id)
                retryAfter[id] = Date().addingTimeInterval(30)
                if let prior, Date().timeIntervalSince(prior) >= 30,
                   id != selectedID, id != "first", !manualSession {
                    refreshingIDs.remove(id)
                    await removeAccount(id)
                }
                return
            }
            signedOut.remove(id)
            logoutAt[id] = nil
            let snapshot = try raw.validated()
            updatedAt[id] = Date()
            retryAfter[id] = nil
            usage[id] = snapshot
            failedUsageIDs.remove(id)
        } catch is CancellationError {
            return
        } catch {
            logoutAt[id] = nil
            if accounts.contains(where: { $0.id == id }) {
                retryAfter[id] = Date().addingTimeInterval(failedUsageIDs.contains(id) ? 180 : 60)
                failedUsageIDs.insert(id)
            }
        }
    }

    func redeem(_ account: AccountRegistry.Account, snapshot: Usage) async {
        refresh()
        let id = account.id
        guard accountAction == nil, !isBusy, registryError == nil, accounts.contains(account),
              !refreshingIDs.contains(id), !failedUsageIDs.contains(id), !signedOut.contains(id),
              snapshot.canRedeem == true, snapshot.email == account.name,
              (snapshot.banked ?? 0) > 0, usage[id]?.canRedeem == true, usage[id]?.email == account.name,
              (snapshot.expiresAt ?? .infinity) > Date().timeIntervalSince1970,
              usage[id]?.creditID == snapshot.creditID, usage[id]?.banked == snapshot.banked else { return }
        accountAction = id
        resetMessages[id] = nil
        do {
            let data = try await request("redeem", id: id, extra: [account.name, snapshot.creditID ?? "", String(snapshot.banked ?? 0)])
            struct Response: Decodable { let outcome: String }
            let response = try JSONDecoder().decode(Response.self, from: data)
            switch response.outcome {
            case "reset": resetMessages[id] = "Limits reset"
            case "nothingToReset": resetMessages[id] = "Nothing to reset"
            case "noCredit": resetMessages[id] = "No reset available"
            case "alreadyRedeemed": resetMessages[id] = "Reset already used"
            default: throw LaunchIssue("Unknown reset result.")
            }
        } catch {
            resetMessages[id] = "Reset unconfirmed. Check your balance."
        }
        // Block another redemption until the server has supplied a fresh balance.
        failedUsageIDs.insert(id)
        updatedAt[id] = nil
        accountAction = nil
        await updateUsage(for: id)
        let outcome = resetMessages[id]
        Task { [weak self] in
            try? await Task.sleep(for: .seconds(12))
            if self?.resetMessages[id] == outcome { self?.resetMessages[id] = nil }
        }
    }

    func changeAccount(_ id: String) async {
        guard connection == .connected, !signedOut.contains(id), selectedID != id else { return }
        await accountRequest("select", id: id)
        guard error == nil, selectedID == id else { return }
        if let updated = updatedAt[id], !failedUsageIDs.contains(id),
           usage[id]?.fresh(since: updated, at: Date(), interval: 30) == true { return }
        await updateUsage(for: id)
    }

    @ObservationIgnored private var loginInput: FileHandle?
    private(set) var cancellingLogin = false
    private(set) var loginURL: URL?
    private(set) var linkCopied = false
    @ObservationIgnored private var copyFeedback: Task<Void, Never>?
    @ObservationIgnored private var copiedChange: Int?

    static func signInURL(_ line: String) -> URL? {
        guard line.utf8.count <= 100_000,
              let event = try? JSONDecoder().decode([String: String].self, from: Data(line.utf8)),
              let address = event["browser"], let url = URL(string: address),
              url.scheme == "https", url.user == nil, url.password == nil, url.port == nil,
              ["auth.openai.com", "auth0.openai.com", "chatgpt.com"].contains(url.host()) else { return nil }
        return url
    }

    func copyLoginLink() {
        guard let loginURL, !cancellingLogin else { return }
        let board = NSPasteboard.general
        board.prepareForNewContents(with: .currentHostOnly)
        guard board.setString(loginURL.absoluteString, forType: .string) else {
            error = "Couldn’t copy the sign-in link. Try again."
            return
        }
        copiedChange = board.changeCount
        linkCopied = true
        copyFeedback?.cancel()
        copyFeedback = Task {
            try? await Task.sleep(for: .seconds(2))
            if !Task.isCancelled { linkCopied = false }
        }
    }

    private func clearLoginLink() {
        copyFeedback?.cancel()
        linkCopied = false
        loginURL = nil
        if let copiedChange, NSPasteboard.general.changeCount == copiedChange {
            NSPasteboard.general.clearContents()
        }
        copiedChange = nil
    }

    func cancelLogin() {
        guard accountAction == "add" else { return }
        cancellingLogin = true
        clearLoginLink()
        try? loginInput?.close()
        loginInput = nil
    }

    func addAccount() async {
        guard registryError == nil, accountAction == nil, !isBusy else { return }

        let existing = Set(accounts.map(\.id))
        await accountRequest("add")
        for account in accounts where !existing.contains(account.id) {
            await updateUsage(for: account.id)
        }
    }
    func removeAccount(_ id: String) async {
        refresh()
        guard id != "first", id != selectedID, accounts.contains(where: { $0.id == id }) else { return }
        await accountRequest("remove", id: id)
    }

    func dismissMessage() {
        error = nil
    }

    private func accountRequest(_ action: String, id: String? = nil) async {
        guard registryError == nil, accountAction == nil, !isBusy else { return }
        accountAction = id ?? action
        error = nil
        defer { accountAction = nil; refresh() }
        defer { cancellingLogin = false }
        do {
            if action == "add" || action == "remove" || action == "select" {
                while (id.map { refreshingIDs.contains($0) } ?? !refreshingIDs.isEmpty) && !cancellingLogin {
                    try await Task.sleep(for: .milliseconds(100))
                }
                if cancellingLogin { return }
            }
            _ = try await request(action, id: id)
        } catch {
            if !cancellingLogin { self.error = error.localizedDescription }
        }
    }

    private func request(_ action: String, id: String? = nil, extra: [String] = []) async throws -> Data {
        guard let node = nodePaths.first(where: {
            FileManager.default.isExecutableFile(atPath: $0)
        }) else { throw LaunchIssue("Node.js is required.") }
        let process = Process()
        let output = Pipe()
        let errors = Pipe()
        process.executableURL = URL(fileURLWithPath: node)
        let bundled = Bundle.main.url(forResource: "limits", withExtension: "mjs")
        let helper = (action == "limits" || action == "redeem") ? bundled : nil
        if action == "redeem" && helper == nil { throw LaunchIssue("Reset service unavailable.") }
        let script = helper ?? Bundle.main.url(forResource: "account-control", withExtension: "mjs") ?? storage.appending(path: "runtime/account-control.mjs")
        var safeEnvironment = ProcessInfo.processInfo.environment
        for key in ["NODE_OPTIONS","NODE_PATH","ELECTRON_RUN_AS_NODE"] { safeEnvironment.removeValue(forKey: key) }
        process.environment = safeEnvironment
        process.arguments = [script.path, action] + (id.map { [$0] } ?? [])
        let redemptionInput = action == "redeem" ? Pipe() : nil
        if let redemptionInput { process.standardInput = redemptionInput }
        if action == "add" {
            let input = Pipe()
            process.standardInput = input
            process.arguments?.append("--watch-input")
            loginInput = input.fileHandleForWriting
        }
        defer {
            if action == "add" {
                try? loginInput?.close()
                loginInput = nil
                clearLoginLink()
            }
        }
        process.standardOutput = output
        process.standardError = errors
        try Task.checkCancellation()
        let (exits, completion) = AsyncStream<Int32>.makeStream()
        process.terminationHandler = { child in
            completion.yield(child.terminationStatus)
            completion.finish()
        }
        try await Self.runChild(process)
        defer { if process.isRunning { process.terminate() } }
        let stdout = action == "add" ? Task {
            do {
                for try await line in output.fileHandleForReading.bytes.lines {
                    guard !Task.isCancelled, !cancellingLogin, loginURL == nil, let url = Self.signInURL(line) else { continue }
                    loginURL = url
                    if !openLogin(url) {
                        error = "Copy the link and open it in a browser on this Mac."
                    }
                }
            } catch { /* The exit status reports helper failures. */ }
            return Data()
        } : Self.drain(output.fileHandleForReading)
        defer { stdout.cancel() }
        let stderr = Self.drain(errors.fileHandleForReading)
        if let input = redemptionInput?.fileHandleForWriting {
            defer { try? input.close() }
            try input.write(contentsOf: JSONEncoder().encode(extra))
        }
        let timeout = action == "add" ? 650 : action == "redeem" ? 55 : 40
        let status = try await withThrowingTaskGroup(of: Int32.self) { group in
            group.addTask {
                for await status in exits { return status }
                throw CancellationError()
            }
            group.addTask {
                try await Task.sleep(for: .seconds(timeout))
                throw LaunchIssue("The account request timed out. Try again.")
            }
            defer { group.cancelAll() }
            guard let status = try await group.next() else { throw CancellationError() }
            return status
        }
        guard status == 0 else {
            let text = String(decoding: await stderr.value.prefix(512), as: UTF8.self)
            let message = text.trimmingCharacters(in: .whitespacesAndNewlines)
            throw LaunchIssue(message.isEmpty ? "The account request failed. Try again." : message)
        }
        return await stdout.value
    }

    private nonisolated static func runChild(_ child: Process) async throws {
        try Task.checkCancellation()
        try child.run()
    }

    private nonisolated static func drain(_ handle: FileHandle) -> Task<Data, Never> {
        Task.detached {
            await withCheckedContinuation { continuation in
                DispatchQueue.global(qos: .utility).async {
                    continuation.resume(returning: handle.readDataToEndOfFile())
                }
            }
        }
    }

    private(set) var connection: Connection = .closed
    private(set) var accounts: [AccountRegistry.Account] = []
    private(set) var selectedID = "first"
    private(set) var error: String?
    var isBusy: Bool { connection == .starting || connection == .switchingOff || updates.phase == .installing }

    var updateBlocker: String? {
        if connection == .connected { return "Available when your Codex session ends." }
        if isBusy || accountAction != nil || !refreshingIDs.isEmpty { return "Finishing account activity…" }
        return nil
    }

    @ObservationIgnored private var registryData: Data?

    func refresh() {
        do {
            let data = try Data(contentsOf: storage.appending(path: "accounts.json"))
            if data != registryData {
                let registry = try JSONDecoder().decode(AccountRegistry.self, from: data)
                let ids = Set(registry.accounts.map(\.id))
                let activeID = registry.modelAccount ?? "first"
                guard ids.count == registry.accounts.count, !ids.contains(""),
                      ids.isEmpty || ids.contains(activeID) else {
                    throw LaunchIssue("Invalid account list.")
                }
                registryData = data
                if accounts != registry.accounts {
                    accounts = registry.accounts
                    usage = usage.filter { ids.contains($0.key) }
                    updatedAt = updatedAt.filter { ids.contains($0.key) }
                    retryAfter = retryAfter.filter { ids.contains($0.key) }
                    failedUsageIDs.formIntersection(ids)
                    signedOut.formIntersection(ids)
                    logoutAt = logoutAt.filter { ids.contains($0.key) }
                    resetMessages = resetMessages.filter { ids.contains($0.key) }
                }
                if selectedID != activeID {
                    selectedID = activeID
                }
            }
            if registryError != nil { registryError = nil }
        } catch {
            // A new installation creates the registry on its first saved account.
            let missing = (error as? CocoaError)?.code == .fileReadNoSuchFile
            let message = missing && registryData == nil ? nil : "Can’t read saved accounts. Changes are paused until the list is available."
            if registryError != message { registryError = message }
        }
        if !isBusy {
            let current: Connection = switcherReady ? .connected : applications.isEmpty ? .closed : .standard
            if connection != current {
                connection = current
            }
        }
    }

    func showCodex() {
        guard let app = applications.first else {
            refresh()
            error = "Codex is unavailable. Try opening it again."
            return
        }
        if connection == .standard {
            error = "Standard Codex is running. When you’re ready, quit it and reopen it from Realm to switch accounts."
        }
        if app.isHidden { app.unhide() }
        // Reopen restores minimized windows even when Codex is already frontmost.
        let config = NSWorkspace.OpenConfiguration()
        config.createsNewApplicationInstance = false
        config.activates = true
        NSWorkspace.shared.openApplication(at: bundle, configuration: config) { [weak self] _, failure in
            guard failure != nil else { return }
            Task { @MainActor [weak self] in
                guard let self, self.applications.first?.activate() != true else { return }
                self.refresh()
                self.error = "Couldn’t bring Codex forward. Try the Dock."
            }
        }
    }

    func launch(withSwitcher: Bool) async {
        guard !isBusy, accountAction == nil else { return }
        // A running instance owns its session. Never terminate it to change modes.
        guard applications.isEmpty, !workerIsAlive else {
            refresh()
            if !applications.isEmpty { showCodex() }
            else { error = "The switcher is starting. Try again in a moment." }
            return
        }
        error = nil
        connection = withSwitcher ? .starting : .switchingOff
        defer {
            connection = .closed
            refresh()
        }

        do {
            if withSwitcher {
                try await startSwitcher()
                showCodex()
            } else {
                _ = try await NSWorkspace.shared.openApplication(at: bundle, configuration: .init())
            }
        } catch {
            self.error = error.localizedDescription
        }
    }

    private func startSwitcher() async throws {
        let node = nodePaths.first {
            FileManager.default.isExecutableFile(atPath: $0)
        }
        guard let node else { throw LaunchIssue("Node.js 22 or later is required.") }
        let script = Bundle.main.url(forResource: "start-model-accounts", withExtension: "mjs") ?? storage.appending(path: "runtime/start-model-accounts.mjs")
        guard FileManager.default.isReadableFile(atPath: script.path) else {
            throw LaunchIssue("The Model Accounts runtime needs to be installed.")
        }

        let process = Process()
        let output = Pipe()
        process.executableURL = URL(fileURLWithPath: node)
        process.arguments = [script.path]
        var environment = ProcessInfo.processInfo.environment
        for key in ["NODE_OPTIONS","NODE_PATH","ELECTRON_RUN_AS_NODE"] { environment.removeValue(forKey: key) }
        environment["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
        process.environment = environment
        process.standardOutput = output
        process.standardError = output
        try process.run()
        let startupOutput = Self.drain(output.fileHandleForReading)
        let deadline = ContinuousClock.now + .seconds(55)
        while !switcherReady {
            if !process.isRunning && process.terminationStatus != 0 {
                let message = String(decoding: await startupOutput.value.prefix(512), as: UTF8.self)
                throw LaunchIssue(message.trimmingCharacters(in: .whitespacesAndNewlines))
            }
            guard ContinuousClock.now < deadline else {
                throw LaunchIssue("Codex did not confirm the switcher started. Check the launcher log.")
            }
            try await Task.sleep(for: .milliseconds(250))
        }
    }

    func revealLog() {
        NSWorkspace.shared.activateFileViewerSelecting([storage.appending(path: "launcher.log")])
    }
}

struct LaunchIssue: LocalizedError {
    let errorDescription: String?
    init(_ message: String) { errorDescription = message }
}
