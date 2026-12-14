import SwiftUI

enum AccountLayout: String, CaseIterable {
    case mono = "Mono", classic = "Classic"
}

private struct Sample: Identifiable {
    let id: String
    let plan: String
    let hours: Int
    let week: Int
    var limits: [CodexController.Usage.Window] {
        [.init(remaining: hours, label: "5-hour", reset: "", resetsAt: nil),
         .init(remaining: week, label: "Weekly", reset: "", resetsAt: nil)]
    }
    static let accounts = [
        Sample(id: "studio", plan: "Plus", hours: 74, week: 38),
        Sample(id: "marin", plan: "Pro", hours: 92, week: 81),
        Sample(id: "design", plan: "Free", hours: 26, week: 63)
    ]
}

struct LayoutPicker: View {
    @Binding var selection: String
    var compact = false
    @Environment(\.colorScheme) private var scheme
    @Environment(\.accessibilityReduceMotion) private var reduced
    @Environment(\.scenePhase) private var phase
    @State private var paused = false
    @State private var index = 0
    @Namespace private var toggle

    private var mono: Bool { selection != AccountLayout.classic.rawValue }
    private var active: Sample { Sample.accounts[index] }
    private var motion: Animation? { reduced ? nil : .smooth(duration: 0.42) }
    private var playing: Bool { !paused && !reduced && phase == .active }

    var body: some View {
        VStack(spacing: 14) {
            HStack(spacing: 3) {
                ForEach(AccountLayout.allCases, id: \.self) { layout in
                    let selected = layout == (mono ? .mono : .classic)
                    Button {
                        withAnimation(motion) { selection = layout.rawValue }
                    } label: {
                        HStack(spacing: 6) {
                            Image(systemName: layout == .mono ? "circle.dashed.inset.filled" : "list.bullet")
                            Text(layout.rawValue)
                        }.font(.system(size: 12, weight: .semibold))
                            .frame(maxWidth: .infinity, minHeight: 30)
                            .foregroundStyle(selected ? LitePalette.window(scheme) : Color.primary)
                            .background {
                                if selected {
                                    Capsule().fill(LitePalette.accent(scheme)).matchedGeometryEffect(id: "layout", in: toggle)
                                }
                            }.contentShape(Capsule())
                    }.buttonStyle(.plain).accessibilityAddTraits(selected ? .isSelected : [])
                }
            }.padding(3).background(.primary.opacity(0.06), in: Capsule()).frame(maxWidth: 284)

            VStack(spacing: compact ? 9 : 15) {
                HStack {
                    Text("Sample accounts").font(.system(size: 11, weight: .medium)).foregroundStyle(.secondary)
                    Spacer()
                    if !reduced {
                        Button { paused.toggle() } label: {
                            Image(systemName: paused ? "play.fill" : "pause.fill")
                                .font(.system(size: 10)).frame(width: 26, height: 22)
                        }.buttonStyle(LiteAccountStyle()).foregroundStyle(.secondary)
                            .accessibilityLabel(paused ? "Play preview" : "Pause preview")
                    }
                }.frame(height: 22)
                if mono {
                    VStack(spacing: compact ? 9 : 14) {
                        identity
                        HStack {
                            metric("5-hour", active.hours)
                            ring(active, compact ? 62 : 82)
                            metric("Weekly", active.week)
                        }
                    }.frame(height: compact ? 104 : 137)
                } else {
                    VStack(alignment: .leading, spacing: 9) {
                        identity
                        HStack {
                            ring(active, compact ? 36 : 50)
                            metric("5-hour", active.hours)
                            metric("Weekly", active.week)
                        }
                    }.padding(.horizontal, 15).frame(maxWidth: .infinity, alignment: .leading)
                        .frame(height: compact ? 96 : 116)
                        .background(.primary.opacity(0.055), in: RoundedRectangle(cornerRadius: 12))
                }
                if mono { Divider() }
                let stack = mono ? AnyLayout(HStackLayout(spacing: 4)) : AnyLayout(VStackLayout(spacing: 3))
                stack {
                    ForEach(Sample.accounts.indices, id: \.self) { i in
                        if mono || i != index { sampleButton(i) }
                    }
                }
            }
            .padding(.horizontal, 16).padding(.vertical, 12)
            .frame(maxWidth: 440).frame(height: compact ? 228 : 285)
            .background(LitePalette.card(scheme), in: RoundedRectangle(cornerRadius: 18))
            .overlay(RoundedRectangle(cornerRadius: 18).strokeBorder(LitePalette.separator(scheme)))
            .animation(motion, value: selection)
        }
        .task(id: playing) {
            guard playing else { return }
            while !Task.isCancelled {
                do { try await Task.sleep(for: .seconds(3.6)) } catch { return }
                withAnimation(motion) { index = (index + 1) % Sample.accounts.count }
            }
        }
    }

    private var identity: some View {
        VStack(alignment: mono ? .center : .leading, spacing: 3) {
            Text(active.id).font(.system(size: compact ? 13 : 15, weight: .semibold))
            Text(active.id + "@example.com  ·  " + active.plan).font(.system(size: 11)).foregroundStyle(.secondary)
        }.contentTransition(.opacity)
    }

    private func ring(_ account: Sample, _ size: CGFloat) -> some View {
        UsageGauge(name: account.id, windows: account.limits, stale: false, mono: mono, size: size)
    }

    private func metric(_ title: String, _ amount: Int) -> some View {
        VStack(spacing: 3) {
            Text(title).font(.system(size: 11)).foregroundStyle(.secondary)
            Text("\(amount)%").font(.system(size: compact ? 20 : 25, weight: .medium, design: .rounded))
                .monospacedDigit().contentTransition(reduced ? .identity : .numericText())
        }.frame(maxWidth: .infinity)
    }

    private func sampleButton(_ i: Int) -> some View {
        let item = Sample.accounts[i]
        return Button {
            paused = true
            withAnimation(motion) { index = i }
        } label: {
            HStack(spacing: 6) {
                ring(item, compact ? 19 : 23)
                Text(item.id)
                if !mono {
                    Spacer()
                    Text("\(item.hours)%").frame(width: 44)
                    Text("\(item.week)%").frame(width: 44)
                    Image(systemName: "chevron.right").font(.caption2).foregroundStyle(.secondary)
                }
            }.font(.system(size: 11, weight: .medium)).padding(.horizontal, 8)
                .frame(maxWidth: .infinity, minHeight: compact ? 29 : 38)
                .background(.primary.opacity(index == i ? 0.10 : 0), in: RoundedRectangle(cornerRadius: 10))
        }.buttonStyle(LiteAccountStyle()).accessibilityLabel("Preview " + item.id)
            .accessibilityAddTraits(index == i ? .isSelected : [])
    }
}

struct Welcome: View {
    @AppStorage("accountLayout") private var layout = ""
    @State private var draft = AccountLayout.mono.rawValue
    var body: some View {
        VStack(spacing: 18) {
            VStack(spacing: 6) {
                Text("Choose your layout").font(.system(size: 23, weight: .semibold)).tracking(-0.65)
                Text("Try the sample accounts. Switch layouts anytime in Settings.")
                    .font(.system(size: 12)).foregroundStyle(.secondary).multilineTextAlignment(.center)
            }
            LayoutPicker(selection: $draft)
            Button { layout = draft } label: {
                HStack(spacing: 8) {
                    Text("Use " + draft)
                    Image(systemName: "arrow.right")
                }.frame(minWidth: 128)
            }.buttonStyle(LiteButtonStyle(prominent: true)).keyboardShortcut(.defaultAction)
        }.padding(22)
    }
}
