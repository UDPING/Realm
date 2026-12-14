import SwiftUI

struct AccountRow: View {
    let account: AccountRegistry.Account
    let selected: Bool
    let mono: Bool
    let changing: Bool
    let canSwitch: Bool
    let canManage: Bool
    let height: CGFloat
    let updatedAt: Date?
    let snapshot: CodexController.Usage?
    @Binding var expanded: Bool
    let signedOut: Bool
    let message: String?
    let redeem: (CodexController.Usage) -> Void
    private var windows: [CodexController.Usage.Window] { snapshot?.limits ?? [] }
    let refreshing: Bool
    let stale: Bool
    let select: () -> Void
    let remove: () -> Void

    @Environment(\.colorScheme) private var scheme
    @Environment(\.accessibilityReduceMotion) private var reducedMotion
    @State private var confirmation: CodexController.Usage?
    private var removable: Bool { account.id != "first" && !selected }

    var body: some View {
        VStack(spacing: 0) {
            if selected {
                AccountNameStore(account: account) { alias in
                AccountFocus(account: account, alias: alias, snapshot: snapshot, mono: mono, compact: height < 60,
                             stale: stale, signedOut: signedOut, loading: changing || (refreshing && windows.isEmpty),
                             updatedAt: updatedAt) {
                    if let snapshot, let count = snapshot.banked, count > 0 {
                        resetControl(snapshot, count)
                    }
                }
                }
                if let message {
                    Text(message).font(.caption).foregroundStyle(.secondary).padding(.bottom, 10)
                } else if stale {
                    Label("Retrying automatically", systemImage: "exclamationmark.circle")
                        .font(.caption).foregroundStyle(.secondary).padding(.bottom, 10)
                }
            } else {
                summary
                if expanded { detailPanel.transition(.opacity) }
            }
        }
        .background {
            if expanded || (selected && !mono) {
                RoundedRectangle(cornerRadius: 15).fill(LitePalette.card(scheme))
                    .overlay(RoundedRectangle(cornerRadius: 15).strokeBorder(LitePalette.separator(scheme)))
            }
        }
        .animation(reducedMotion ? nil : .easeInOut(duration: 0.18), value: expanded)
        .contextMenu {
            if !selected { Button(expanded ? "Collapse" : "Expand") { expanded.toggle() } }
            if removable {
                Button("Remove Account…", role: .destructive, action: remove).disabled(!canManage || refreshing)
            }
        }
        .onChange(of: snapshot?.banked) { _, _ in confirmation = nil }
        .onChange(of: snapshot?.creditID) { _, _ in confirmation = nil }
        .onChange(of: expanded) { _, open in
            if !open { confirmation = nil }
        }
    }

    static func detailHeight(_ snapshot: CodexController.Usage?) -> CGFloat {
        (snapshot?.banked ?? 0) > 0 ? 126 : 78
    }

    private func ready(_ credit: CodexController.Usage) -> Bool {
        canManage && !changing && !refreshing && !stale && !signedOut &&
        snapshot?.canRedeem == true && snapshot?.email == account.name &&
        snapshot?.creditID == credit.creditID && snapshot?.banked == credit.banked &&
        (credit.banked ?? 0) > 0 && (credit.expiresAt ?? .infinity) > Date().timeIntervalSince1970
    }

    private var summary: some View {
        HStack(spacing: 10) {
            Button(action: select) {
                HStack(spacing: 10) {
                    UsageGauge(name: account.name, windows: windows, stale: stale, mono: mono, size: height < 60 ? 30 : 35)
                        .overlay(alignment: .bottomTrailing) {
                            if changing || (refreshing && windows.isEmpty) {
                                ProgressView().controlSize(.mini).padding(2)
                                    .background(LitePalette.card(scheme), in: Circle())
                                    .accessibilityLabel(changing ? "Updating account" : "Loading limits")
                            } else if stale {
                                Image(systemName: "exclamationmark.circle.fill")
                                    .symbolRenderingMode(.palette).foregroundStyle(.white, Color.orange)
                                    .help("Limits unavailable. Retrying automatically.").accessibilityLabel("Refresh failed")
                            }
                        }
                    VStack(alignment: .leading, spacing: 4) {
                        Text(account.name).font(.system(size: 13, weight: .medium))
                            .lineLimit(1).truncationMode(.middle)
                        HStack(spacing: 6) {
                            Text(account.plan.isEmpty ? "Account" : account.plan.capitalized)
                                .foregroundStyle(.secondary).lineLimit(1)
                            if signedOut {
                                Text("Signed out").foregroundStyle(LitePalette.low(scheme))
                            } else if let count = snapshot?.banked, count > 0, !expanded {
                                Label("\(count)", systemImage: "arrow.counterclockwise.circle")
                                    .foregroundStyle(LitePalette.accent(scheme)).fixedSize()
                                    .help(count == 1 ? "1 banked reset" : "\(count) banked resets")
                            }
                        }.font(.system(size: 11))
                    }.frame(maxWidth: .infinity, alignment: .leading)
                    reading("5-hour")
                    reading("Weekly")
                }.frame(height: height).contentShape(Rectangle())
            }
            .buttonStyle(LiteAccountStyle())
            .help(canSwitch ? "Use \(account.name) for the next request" : "Switching unavailable · \(account.name)")
            .disabled(!canSwitch)
            Button { expanded.toggle() } label: {
                Image(systemName: "chevron.right").font(.system(size: 11, weight: .semibold))
                    .rotationEffect(.degrees(expanded ? 90 : 0))
                    .foregroundStyle(.secondary).frame(width: 24, height: 32)
            }
            .buttonStyle(LiteAccountStyle())
            .accessibilityLabel(expanded ? "Collapse account" : "Expand account")
            .help(expanded ? "Collapse" : "Show resets and account options")
        }
        .padding(.leading, 10).padding(.trailing, 5).frame(height: height)
    }

    private var detailPanel: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 12) {
                ForEach(Array(windows.enumerated()), id: \.offset) { index, window in
                    VStack(alignment: .leading, spacing: 3) {
                        Label(window.label, systemImage: window.label == "Weekly" ? "calendar" : "clock")
                            .font(.system(size: 11)).foregroundStyle(.secondary)
                        Text(window.reset.isEmpty ? "Time unavailable" : window.reset)
                            .fontWeight(.medium).monospacedDigit().lineLimit(1).minimumScaleFactor(0.85)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .accessibilityElement(children: .combine)
                    .help("\(window.label) limit renews automatically")
                    if index + 1 < windows.count {
                        Rectangle().fill(LitePalette.separator(scheme)).frame(width: 1, height: 26)
                    }
                }
                if windows.isEmpty {
                    Text(signedOut ? "Sign-in expired" : refreshing ? "Loading limits…" : "Limits unavailable")
                        .foregroundStyle(.secondary)
                }
            }.frame(height: 40)
            if let snapshot, let count = snapshot.banked, count > 0 {
                HStack(spacing: 8) {
                    Image(systemName: "arrow.counterclockwise.circle")
                        .font(.system(size: 17)).foregroundStyle(LitePalette.accent(scheme))
                    VStack(alignment: .leading, spacing: 2) {
                        Text(count == 1 ? "1 banked reset" : "\(count) banked resets")
                            .fontWeight(.medium)
                        if let expires = snapshot.expiresAt {
                            Text("Expires \(Date(timeIntervalSince1970: expires).formatted(date: .abbreviated, time: .omitted))")
                                .font(.caption).foregroundStyle(.secondary)
                        }
                    }
                    Spacer(minLength: 4)
                    resetControl(snapshot, count)
                }.frame(height: 48)
            }
            HStack(spacing: 4) {
                Group {
                    if let message { Text(message) }
                    else if stale { Text("Refresh failed · Retrying automatically") }
                    else if let updatedAt { Text("Updated \(updatedAt, style: .time)") }
                    else if signedOut && removable { Text("Checking sign-out before removal") }
                }.foregroundStyle(.secondary).font(.caption)
                Spacer()
                if removable {
                    Button(role: .destructive, action: remove) {
                        Image(systemName: "trash").frame(width: 26, height: 26)
                    }.buttonStyle(LiteAccountStyle()).foregroundStyle(.secondary)
                    .disabled(!canManage || refreshing).help("Remove account…").accessibilityLabel("Remove account")
                }
            }.frame(height: 30)
        }
        .font(.system(size: 12))
        .padding(.leading, 60).padding(.trailing, 16).padding(.bottom, 8)
    }

    @ViewBuilder private func resetControl(_ snapshot: CodexController.Usage, _ count: Int) -> some View {
        if snapshot.canRedeem == true, snapshot.email == account.name {
            Button { confirmation = snapshot } label: {
                let balance = count == 1 ? "1 reset" : "\(count) resets"
                Label(selected ? (mono ? balance : String(count)) : "Use reset…", systemImage: "arrow.counterclockwise.circle")
                    .accessibilityLabel(selected ? balance : "Use reset")
            }
            .buttonStyle(ResetStyle())
            .disabled(!ready(snapshot))
            .help("Review one reset for \(account.name)")
            .popover(isPresented: Binding(
                get: { confirmation != nil },
                set: { if !$0 { confirmation = nil } }
            )) {
                if let credit = confirmation {
                    ResetReview(name: account.name, credit: credit, ready: ready(credit),
                        cancel: { confirmation = nil },
                        confirm: {
                            guard ready(credit) else { return }
                            confirmation = nil
                            redeem(credit)
                        })
                }
            }
        } else if selected {
            Label("\(count)", systemImage: "arrow.counterclockwise.circle").help("Banked resets")
        }
    }

    private func reading(_ label: String) -> some View {
        let amount = windows.first { $0.label == label }?.remaining
        return Text(amount.map { "\($0)%" } ?? "—")
            .font(.system(size: 12, weight: .medium)).monospacedDigit().frame(width: 44, alignment: .trailing)
            .foregroundStyle(stale || amount == nil ? Color.secondary : (amount ?? 100) <= 10 ? LitePalette.low(scheme) : .primary)
            .accessibilityLabel("\(label) remaining, " + (amount.map { "\($0)%" } ?? "unavailable"))
    }
}
