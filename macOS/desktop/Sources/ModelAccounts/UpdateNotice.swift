import SwiftUI

struct UpdateIcon: View {
    let updates: ReleaseUpdates
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        Button(action: updates.toggleDetails) {
            Group {
                switch updates.phase {
                case let .downloading(percent):
                    ZStack {
                        Circle().stroke(.primary.opacity(0.16), lineWidth: 1.6)
                        Circle().trim(from: 0, to: CGFloat(percent) / 100)
                            .stroke(style: StrokeStyle(lineWidth: 1.6, lineCap: .round))
                            .rotationEffect(.degrees(-90))
                        Image(systemName: "arrow.down").font(.system(size: 9, weight: .semibold))
                    }.frame(width: 16, height: 16)
                case .failed:
                    Image(systemName: "exclamationmark.circle")
                case .installing:
                    ProgressView().controlSize(.mini)
                default:
                    Image(systemName: "arrow.down.circle.fill").font(.system(size: 17))
                        .foregroundStyle(LimitArc.weekly.tint(in: scheme))
                }
            }.frame(width: 17, height: 17)
        }
        .buttonStyle(LiteButtonStyle())
        .help(updates.label)
        .accessibilityLabel(updates.phase == .failed ? "Update failed" : updates.label)
        .accessibilityValue(updates.expanded ? "Expanded" : "Collapsed")
    }
}

struct UpdateNotice: View {
    let updates: ReleaseUpdates
    let blocker: String?
    let restart: () -> Void
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        HStack(spacing: 9) {
            Image(systemName: symbol)
                .font(.system(size: 18, weight: .medium))
                .foregroundStyle(updates.phase == .failed ? LitePalette.low(scheme) : LimitArc.weekly.tint(in: scheme))
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 3) {
                Text(updates.phase == .failed ? "Update failed" : updates.label)
                    .font(.system(size: 13, weight: .semibold))
                if let detail {
                    Text(detail).font(.system(size: 11)).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }.accessibilityElement(children: .combine)
            Spacer(minLength: 0)
            if updates.phase != .installing {
                Button(updates.working ? "Hide" : "Later", action: updates.dismiss)
                    .buttonStyle(ResetStyle())
            }
            if updates.phase == .failed {
                Button("Retry") { Task { await updates.check() } }.buttonStyle(ResetStyle(primary: true))
            } else if !updates.working {
                Button(updates.phase == .installed ? "Restart Realm" : "Restart to Update", action: restart)
                    .buttonStyle(ResetStyle(primary: true))
                    .disabled(blocker != nil)
            }
        }
        .padding(.horizontal, 12).padding(.vertical, 10)
        .frame(minHeight: 56)
        .background(LitePalette.card(scheme), in: RoundedRectangle(cornerRadius: 13))
        .overlay(RoundedRectangle(cornerRadius: 13).strokeBorder(LitePalette.separator(scheme)))
    }

    private var symbol: String {
        switch updates.phase {
        case .failed: "exclamationmark.circle"
        case .installing, .installed: "arrow.clockwise"
        default: "arrow.down.circle"
        }
    }

    private var detail: String? {
        switch updates.phase {
        case let .ready(version): blocker ?? "Realm " + version
        case .failed: "Check your connection and retry."
        case .installed: blocker ?? "Update installed"
        case .installing: "Realm will reopen automatically."
        default: nil
        }
    }
}
