import Foundation
import Testing
@testable import ModelAccounts

@MainActor
struct ControllerTests {
    private let fixture = #"{"modelAccount":"three","accounts":[{"id":"first","name":"Workspace","plan":""},{"id":"two","name":"Studio","plan":"pro"},{"id":"three","name":"Personal","plan":"plus"}]}"#

    private func isolated(_ test: (CodexController, URL) async throws -> Void) async throws {
        let root = FileManager.default.temporaryDirectory.appending(path: UUID().uuidString)
        try FileManager.default.createDirectory(at: root.appending(path: "runtime"), withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        let controller = CodexController(storage: root, manualSession: true)
        controller.refresh()
        #expect(controller.registryError == nil)
        let registry = root.appending(path: "accounts.json")
        try fixture.write(to: registry, atomically: true, encoding: .utf8)
        controller.refresh()
        #expect(controller.selectedID == "three")
        try await test(controller, root)
    }

    @Test func signInLinkValidation() {
        for address in ["http://auth.openai.com", "https://auth.openai.com.example.test",
                        "https://user@auth.openai.com", "https://chatgpt.com:8443", "file:///tmp/test"] {
            #expect(CodexController.signInURL(#"{"browser":"\#(address)"}"#) == nil)
        }
        #expect(CodexController.signInURL(#"{"browser":"https://auth.openai.com/example"}"#) != nil)
    }

    @Test func browserFailureStillAllowsCopyAndCancel() async throws {
        try await isolated { _, root in
            let controller = CodexController(storage: root, manualSession: true, openLogin: { _ in false })
            controller.refresh()
            let mock = """
            console.log(JSON.stringify({browser:"https://auth.openai.com/example"}));
            process.stdin.resume();
            setTimeout(() => process.exit(1), 4000).unref();
            """
            try mock.write(to: root.appending(path: "runtime/account-control.mjs"), atomically: true, encoding: .utf8)
            let signIn = Task { await controller.addAccount() }
            for _ in 0..<100 {
                if controller.loginURL != nil { break }
                try await Task.sleep(for: .milliseconds(20))
            }
            #expect(controller.loginURL?.host() == "auth.openai.com")
            #expect(controller.error?.contains("Copy") == true)
            controller.cancelLogin()
            await signIn.value
            #expect(controller.loginURL == nil)
            #expect(controller.accountAction == nil)
            #expect(!controller.cancellingLogin)
        }
    }

    @Test func registryRecovery() async throws {
        try await isolated { controller, root in
            let registry = root.appending(path: "accounts.json")
            for bad in ["{", fixture.replacingOccurrences(of: "two", with: "three"),
                        fixture.replacingOccurrences(of: "three", with: "missing", options: [], range: fixture.range(of: "three"))] {
                try bad.write(to: registry, atomically: true, encoding: .utf8)
                controller.refresh()
                #expect(controller.registryError != nil)
                #expect(controller.selectedID == "three")
            }
            try FileManager.default.removeItem(at: registry)
            controller.refresh()
            #expect(controller.registryError != nil)
            try fixture.write(to: registry, atomically: true, encoding: .utf8)
            controller.refresh()
            #expect(controller.registryError == nil)
        }
    }

    @Test func manualLaunchAndRemovalGuards() async throws {
        try await isolated { controller, _ in
            await controller.updateUsage(automatic: true)
            #expect(controller.failedUsageIDs.isEmpty)
            await controller.removeAccount("first")
            await controller.removeAccount("three")
            #expect(controller.error == nil)
            #expect(controller.accounts.count == 3)
        }
    }

    @Test func automaticRefreshHonorsIntervalAndBackoff() async throws {
        try await isolated { _, root in
            let controller = CodexController(storage: root, manualSession: false)
            controller.refresh()
            let mock = """
            import { appendFileSync } from 'node:fs';
            appendFileSync(new URL('../calls', import.meta.url), process.argv[3] + ',');
            if (process.argv[2] !== 'limits' || process.argv[3] === 'two') process.exit(1);
            console.log(JSON.stringify({limits:[{remaining:25,label:'Weekly',reset:''}]}));
            """
            try mock.write(to: root.appending(path: "runtime/account-control.mjs"), atomically: true, encoding: .utf8)
            await controller.updateUsage(automatic: true, interval: 30)
            await controller.updateUsage(automatic: true, interval: 30)
            let calls = try String(contentsOf: root.appending(path: "calls"), encoding: .utf8)
            #expect(calls.split(separator: ",").sorted() == ["three", "two"])
            #expect(controller.failedUsageIDs == ["two"])
            #expect(controller.usage["three"]?.limits.first?.remaining == 25)
            #expect(controller.selectedID == "three")
        }
    }

    @Test func invalidLimits() {
        for input in [#"{"limits":[]}"#, #"{"limits":[{"remaining":101,"label":"Weekly","reset":""}]}"#,
                      #"{"signedIn":false,"limits":[{"remaining":99,"label":"Weekly","reset":""}]}"#] {
            #expect(throws: (any Error).self) { try CodexController.Usage.parse(Data(input.utf8)) }
        }
    }

    @Test func refreshAndPrune() async throws {
        try await isolated { controller, root in
            let helper = root.appending(path: "runtime/account-control.mjs")
            let mock = """
            console.error('x'.repeat(200000));
            console.log(JSON.stringify({limits:[{remaining:0,label:'Weekly',reset:''}],padding:'y'.repeat(200000)}));
            """
            try mock.write(to: helper, atomically: true, encoding: .utf8)
            await controller.updateUsage(for: "two")
            #expect(controller.usage["two"]?.limits.first?.remaining == 0)
            #expect(controller.updatedAt["two"] != nil)
            try "console.log('{}')".write(to: helper, atomically: true, encoding: .utf8)
            await controller.updateUsage(for: "two")
            #expect(controller.failedUsageIDs.contains("two"))
            #expect(controller.usage["two"] != nil)
            try #"{"accounts":[{"id":"first","name":"Workspace","plan":""}]}"#.write(
                to: root.appending(path: "accounts.json"), atomically: true, encoding: .utf8)
            controller.refresh()
            #expect(controller.selectedID == "first")
            #expect(controller.usage.isEmpty && controller.updatedAt.isEmpty && controller.failedUsageIDs.isEmpty)
        }
    }
}

struct LimitArcTests {
    @Test(arguments: [0, 25, 50, 100])
    func drainsFromRight(_ remaining: Int) {
        let top = LimitArc.hourly.range(remaining: remaining)
        let bottom = LimitArc.weekly.range(remaining: remaining)
        #expect(top.lowerBound == 0.52)
        #expect(bottom.upperBound == 0.48)
        #expect(abs(top.upperBound + bottom.lowerBound - 1) < 0.00001)
        #expect(abs(top.upperBound - top.lowerBound - CGFloat(remaining) * 0.0046) < 0.00001)
    }
}

struct LayoutTests {
    @Test func firstRunRequiresExplicitChoice() {
        #expect(AccountLayout(rawValue: "") == nil)
        #expect(AccountLayout(rawValue: "unknown") == nil)
        #expect(AccountLayout(rawValue: "Mono") == .mono)
        #expect(AccountLayout(rawValue: "Classic") == .classic)
    }

    @Test func timestampsAreOptional() throws {
        let data = Data(#"{"limits":[{"remaining":74,"label":"5-hour","reset":"Sun 18:02","resetsAt":1900000000},{"remaining":38,"label":"Weekly","reset":"Thu 14:25"}]}"#.utf8)
        let usage = try CodexController.Usage.parse(data)
        #expect(usage.limits.first?.resetsAt == 1900000000)
        #expect(usage.limits.last?.resetsAt == nil)
        #expect(usage.limits.last?.reset == "Thu 14:25")
    }
}

struct AccountHeadingTests {
    @Test func matchingCodexProfileWins() throws {
        let data = Data(#"{"limits":[],"banked":0,"email":"studio@example.com","displayName":"Avery"}"#.utf8)
        let profile = try CodexController.Usage.parse(data)
        let owner = AccountRegistry.Account(id: "one", name: "studio@example.com", plan: "plus")
        let other = AccountRegistry.Account(id: "two", name: "other@example.com", plan: "plus")
        #expect(owner.title(alias: "Local", profile: profile) == "Avery")
        #expect(other.title(alias: "", profile: profile) == "Account")
    }

    @Test func signInNameRespectsIdentityAndLocalPreference() throws {
        let data = Data(#"{"limits":[],"banked":0,"email":"studio@example.com","signInName":" Studio "}"#.utf8)
        let profile = try CodexController.Usage.parse(data)
        let owner = AccountRegistry.Account(id: "one", name: "studio@example.com", plan: "plus")
        let other = AccountRegistry.Account(id: "two", name: "other@example.com", plan: "plus")
        #expect(owner.title(alias: "", profile: profile) == "Studio")
        #expect(owner.title(alias: "Avery", profile: profile) == "Avery")
        #expect(other.title(alias: "", profile: profile) == "Account")
    }

    @Test func localNameAndFallback() {
        let item = AccountRegistry.Account(id: "sample", name: "studio@example.com", plan: "plus")
        #expect(item.title(alias: " ") == "Account")
        #expect(item.title(alias: "  Main  ") == "Main")
        #expect(item.email == "studio@example.com")
        let workspace = AccountRegistry.Account(id: "first", name: "Workspace", plan: "")
        #expect(workspace.email == nil)
        #expect(workspace.title(alias: "") == "Workspace")
    }
}

@Suite struct RefreshDeadlineTests {
    @Test func expireOncePerBoundary() {
        let usage = CodexController.Usage(limits: [.init(remaining: 5, label: "Weekly", reset: "", resetsAt: 110)],
            signedIn: true, email: nil, banked: 1, creditID: nil, expiresAt: 130, canRedeem: false)
        func valid(_ start: Double, _ now: Double) -> Bool {
            usage.fresh(since: Date(timeIntervalSince1970: start), at: Date(timeIntervalSince1970: now), interval: 300)
        }
        #expect(valid(100,109))
        #expect(!valid(100,110))
        #expect(valid(110,111))
        #expect(!valid(111,130))
        #expect(!valid(120,100))
        #expect(!valid(130,430))
    }
}
