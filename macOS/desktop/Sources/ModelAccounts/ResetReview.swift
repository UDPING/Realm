import SwiftUI

struct ResetReview: View {
    let name: String
    let credit: CodexController.Usage
    let ready: Bool
    let cancel: () -> Void
    let confirm: () -> Void
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            VStack(alignment: .leading, spacing: 5) {
                Text("Use one reset?").font(.system(size: 16, weight: .semibold))
                Text(name).font(.system(size: 12)).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            HStack(spacing: 8) {
                Text("Banked resets")
                Spacer()
                let count = credit.banked ?? 0
                Text("\(count)").foregroundStyle(.secondary)
                Image(systemName: "arrow.right").font(.caption).foregroundStyle(.secondary)
                Text("\(max(0, count - 1))").fontWeight(.semibold)
                    .foregroundStyle(LitePalette.accent(scheme))
            }
            .font(.system(size: 12)).monospacedDigit()
            .padding(10).background(.primary.opacity(0.05), in: RoundedRectangle(cornerRadius: 9))
            if let expiry = credit.expiresAt {
                Text("Expires \(Date(timeIntervalSince1970: expiry).formatted(date: .abbreviated, time: .shortened))")
                    .font(.caption).foregroundStyle(.secondary)
            }
            Text(ready ? "This resets the account’s Codex limits now. You can’t undo it." :
                    "The account is updating or its balance changed. Check the latest balance before continuing.")
                .font(.system(size: 12)).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            HStack {
                Spacer()
                Button("Cancel", action: cancel).keyboardShortcut(.cancelAction)
                    .buttonStyle(LiteButtonStyle())
                Button("Use 1 reset", action: confirm).buttonStyle(ResetStyle(primary: true))
                    .disabled(!ready)
            }
        }.padding(18).frame(width: 304)
    }
}
