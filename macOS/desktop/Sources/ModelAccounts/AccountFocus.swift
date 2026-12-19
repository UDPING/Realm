import SwiftUI

struct AccountFocus<Reset: View>: View {
    let account: AccountRegistry.Account
    @Binding var alias: String
    let snapshot: CodexController.Usage?
    let mono: Bool
    let compact: Bool
    let stale: Bool
    let signedOut: Bool
    let loading: Bool
    let updatedAt: Date?
    @ViewBuilder let reset: () -> Reset
    @State private var countdown = false
    @Environment(\.colorScheme) private var scheme

    private var windows: [CodexController.Usage.Window] { snapshot?.limits ?? [] }

    var body: some View {
        VStack(spacing: compact ? 14 : (mono ? 20 : 15)) {
            HStack(spacing: 10) {
                VStack(alignment: mono ? .center : .leading, spacing: 5) {
                    AccountHeading(account: account, mono: mono, profile: snapshot, alias: $alias)
                    HStack(spacing: 5) {
                        if let email = account.email {
                            Text(email).font(.system(size: mono ? 12 : 11))
                                .lineLimit(1).truncationMode(.middle).help(email)
                            Text("·").accessibilityHidden(true)
                        }
                        if loading {
                            ProgressView().controlSize(.mini)
                        } else if !signedOut {
                            Image(systemName: "checkmark.circle.fill").accessibilityLabel("Active account")
                        }
                        if signedOut {
                            Text("Signed out").foregroundStyle(LitePalette.low(scheme))
                        } else {
                            Text(account.plan.isEmpty ? "Account" : account.plan.capitalized).fixedSize()
                        }
                    }.font(.system(size: 11, weight: .medium)).foregroundStyle(.secondary)
                }.help(updatedAt.map { "Updated " + $0.formatted() } ?? account.name)
                if !mono {
                    Spacer(minLength: 0)
                    reset().fixedSize()
                }
            }
            let single = LimitArc.single(in: windows)
            HStack(spacing: single == nil ? 10 : (mono ? 24 : 18)) {
                if mono && single == nil { metric("5-hour") }
                Button { countdown.toggle() } label: {
                    let title = account.title(alias: alias, profile: snapshot)
                    UsageGauge(name: title == "Account" ? account.name : title, windows: windows, stale: stale, mono: mono,
                               size: mono ? (compact ? 84 : 100) : (compact ? 50 : 63))
                }.buttonStyle(.plain)
                    .disabled(!windows.contains { $0.resetsAt != nil })
                    .help(countdown ? "Show renewal times" : "Show countdowns")
                if let single {
                    metric(single.rawValue).frame(width: mono ? 114 : 104)
                } else {
                    if !mono {
                        metric("5-hour")
                        Divider().frame(height: 37)
                    }
                    metric("Weekly")
                }
            }.frame(maxWidth: .infinity)
            if mono { reset() }
        }
        .padding(.horizontal, mono ? 0 : 16)
        .padding(.vertical, mono ? 9 : 16)
    }

    private func metric(_ label: String) -> some View {
        let window = windows.first { $0.label == label }
        let size: CGFloat = mono ? 34 : 26
        return VStack(spacing: 5) {
            Text(label).font(.system(size: 12, weight: .medium)).foregroundStyle(.secondary)
            HStack(alignment: .firstTextBaseline, spacing: 1) {
                Text(window.map { String($0.remaining) } ?? "—")
                    .font(.system(size: size, weight: .medium, design: .rounded)).tracking(-1)
                if window != nil { Text("%").font(.system(size: size * 0.62, weight: .medium, design: .rounded)) }
            }.monospacedDigit().foregroundStyle(stale ? Color.secondary : (window?.remaining ?? 100) <= 10 ? LitePalette.low(scheme) : Color.primary)
            Group {
                if countdown, let epoch = window?.resetsAt {
                    let end = Date(timeIntervalSince1970: epoch), now = Date.now
                    if end > now { Text(timerInterval: now...end, countsDown: true).monospacedDigit() }
                    else { Text("Due now") }
                } else {
                    Text(window.flatMap { $0.reset.isEmpty ? nil : $0.reset } ?? (loading ? "Loading…" : "Unavailable"))
                }
            }.font(.system(size: 11)).foregroundStyle(.secondary).multilineTextAlignment(.center)
        }.frame(maxWidth: .infinity).lineLimit(1).minimumScaleFactor(0.78)
            .accessibilityElement(children: .combine).help("Remaining · \(label)")
    }
}
