import Foundation
import Testing
import SwiftUI
@testable import ModelAccounts

@MainActor
struct UpdateTests {
    @Test func restoreAndDeferWithoutApplying() async throws {
        let name = UUID().uuidString
        let defaults = try #require(UserDefaults(suiteName: name))
        defer { defaults.removePersistentDomain(forName: name) }
        let runner: ReleaseUpdates.Runner = { command, progress in
            #expect(command == .check || command == .pending)
            if command == .check { await progress(47) }
            return .init(state: "ready", version: "1.7.0")
        }
        let updates = ReleaseUpdates(defaults: defaults, run: runner)
        await updates.check(manual: false)
        #expect(updates.phase == .ready("1.7.0"))
        #expect(updates.expanded)
        for blocker in [nil, "Available when your Codex session ends."] {
            let card = UpdateNotice(updates: updates, blocker: blocker, restart: {})
            let image = try #require(ImageRenderer(content: card.frame(width: 404)).cgImage)
            #expect(image.width == 404)
            #expect(image.height <= 85)
        }
        updates.dismiss()
        let reopened = ReleaseUpdates(defaults: defaults, run: runner)
        await reopened.restore()
        #expect(reopened.showsIcon && !reopened.expanded)
        await reopened.check()
        #expect(reopened.expanded)
        reopened.dismiss()
        let newer = ReleaseUpdates(defaults: defaults) { _, _ in .init(state: "ready", version: "1.7.1") }
        await newer.restore()
        #expect(newer.expanded)
    }

    @Test func backgroundFailureStaysQuietAndManualRetryExplainsFailure() async throws {
        let name = UUID().uuidString
        let defaults = try #require(UserDefaults(suiteName: name))
        defer { defaults.removePersistentDomain(forName: name) }
        let updates = ReleaseUpdates(defaults: defaults) { _, progress in
            await progress(100)
            return nil
        }
        await updates.check(manual: false)
        #expect(updates.phase == .failed && !updates.expanded)
        await updates.check()
        #expect(updates.phase == .failed && updates.expanded)
    }
}
