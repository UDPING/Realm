import SwiftUI
import Testing
@testable import ModelAccounts

@MainActor
struct AccountRowTests {
    // A mismatch between the rendered row and the list's height budget clips
    // the last account's actions, particularly at the minimum window width.
    @Test(arguments: [true, false])
    func expandedRowFitsList(mono: Bool) throws {
        let account = AccountRegistry.Account(id: "two", name: "studio@example.com", plan: "Plus")
        for count in [0, 2] {
            let usage = CodexController.Usage(
                limits: [.init(remaining: 100, label: "Weekly", reset: "Thu 2:51 PM", resetsAt: nil)],
                signedIn: true, email: account.name, banked: count, creditID: nil,
                expiresAt: nil, canRedeem: count > 0
            )
            for height: CGFloat in [48, 58] {
                let row = AccountRow(
                    account: account, selected: false, mono: mono, changing: false,
                    canSwitch: true, canManage: true, height: height, updatedAt: nil,
                    snapshot: usage, expanded: .constant(true), signedOut: false, message: nil,
                    redeem: { _ in }, refreshing: false, stale: false, select: {}, remove: {}
                )
                let image = try #require(ImageRenderer(content: row.frame(width: 404)).cgImage)
                #expect(image.width == 404)
                #expect(image.height == Int(height + AccountRow.detailHeight(usage)))
            }
        }
    }
}

@MainActor
struct LimitPresentationTests {
    let weekly = CodexController.Usage.Window(remaining: 61, label: "Weekly", reset: "Wed 16:30", resetsAt: nil)
    let hourly = CodexController.Usage.Window(remaining: 0, label: "5-hour", reset: "Sun 12:00", resetsAt: nil)

    @Test func usesReportedWindowsEvenAtZero() {
        #expect(LimitArc.single(in: [weekly]) == .weekly)
        #expect(LimitArc.single(in: [hourly]) == .hourly)
        #expect(LimitArc.single(in: [weekly, hourly]) == nil)
        #expect(LimitArc.single(in: []) == nil)
        #expect(LimitArc.single(in: [.init(remaining: 60, label: "Usage", reset: "", resetsAt: nil)]) == nil)
        #expect(LimitArc.weekly.range(remaining: 61, full: true) == 0...0.61)
        #expect(LimitArc.hourly.range(remaining: 0, full: true) == 0...0)
        #expect(LimitArc.weekly.range(remaining: 100, full: true) == 0...1)
    }

    @Test(arguments: [true, false])
    func focusedAccountKeepsHeight(mono: Bool) throws {
        let account = AccountRegistry.Account(id: "demo", name: "studio@example.com", plan: "Pro")
        for compact in [true, false] {
            let heights = try [[weekly], [hourly], [hourly, weekly], []].map { limits in
                let usage = CodexController.Usage(limits: limits, signedIn: true, email: account.name,
                    banked: 0, creditID: nil, expiresAt: nil, canRedeem: false)
                let view = AccountFocus(account: account, alias: .constant("Studio"), snapshot: usage,
                    mono: mono, compact: compact, stale: false, signedOut: false, loading: limits.isEmpty,
                    updatedAt: nil) { EmptyView() }
                let image = try #require(ImageRenderer(content: view.frame(width: 404)).cgImage)
                #expect(image.width == 404)
                return image.height
            }
            #expect(Set(heights).count == 1)
        }
    }
}
