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
