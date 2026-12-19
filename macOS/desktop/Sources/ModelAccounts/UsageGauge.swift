import SwiftUI

struct UsageGauge: View {
    let name: String
    let windows: [CodexController.Usage.Window]
    let stale: Bool
    let mono: Bool
    var size: CGFloat = 36

    @Environment(\.colorScheme) private var scheme
    @Environment(\.accessibilityReduceMotion) private var reducedMotion

    private var hourly: CodexController.Usage.Window? { windows.first { $0.label == "5-hour" } }
    private var weekly: CodexController.Usage.Window? { windows.first { $0.label == "Weekly" } }

    var body: some View {
        ZStack {
            Circle().fill(tint.opacity(0.08)).padding(size * 0.11)
            if let single = LimitArc.single(in: windows) {
                arc(single, window: windows.first, opacity: 1, full: true)
                    .rotationEffect(.degrees(-90))
            } else {
                arc(.hourly, window: hourly, opacity: 1)
                arc(.weekly, window: weekly, opacity: mono ? 1 : 0.66)
            }
            if size > 52 {
                ForEach(0..<60, id: \.self) { tick in
                    Capsule().fill(tint.opacity(tick % 5 == 0 ? 0.4 : 0.17))
                        .frame(width: 1, height: tick % 5 == 0 ? 4 : 2)
                        .offset(y: -size * 0.39).rotationEffect(.degrees(Double(tick * 6)))
                }
            }
            Text(name.prefix(1).uppercased())
                .font(.system(size: size * 0.36, weight: .semibold, design: .rounded))
                .foregroundStyle(tint)
        }.frame(width: size, height: size).contentShape(Circle())
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(name)
        .accessibilityValue(windows.isEmpty ? "Limits unavailable" : windows.map {
            "\($0.label), \($0.remaining)% remaining"
        }.joined(separator: ", "))
        .animation(reducedMotion ? nil : .easeOut(duration: 0.3), value: hourly?.remaining)
        .animation(reducedMotion ? nil : .easeOut(duration: 0.3), value: weekly?.remaining)
    }

    private var tint: Color { LitePalette.accent(scheme) }

    private func arcColor(_ half: LimitArc, remaining: Int) -> Color {
        guard mono else { return remaining <= 10 ? LitePalette.low(scheme) : tint }
        return half.tint(in: scheme)
    }

    private func arc(_ half: LimitArc, window: CodexController.Usage.Window?, opacity: Double, full: Bool = false) -> some View {
        let stroke = StrokeStyle(lineWidth: size * 0.062, lineCap: .round)
        let track = half.range(remaining: 100, full: full)
        return ZStack {
            Circle().trim(from: track.lowerBound, to: track.upperBound)
                .stroke(.primary.opacity(0.1), style: stroke)
            if let amount = window?.remaining, amount > 0 {
                let fill = half.range(remaining: amount, full: full)
                let color = full ? half.tint(in: scheme) : arcColor(half, remaining: amount)
                Circle().trim(from: fill.lowerBound, to: fill.upperBound)
                    .stroke(color.opacity(stale ? opacity * 0.5 : opacity), style: stroke)
            }
        }
    }

}

// SwiftUI circles begin at the right edge and trace clockwise. Keep both left endpoints fixed.
enum LimitArc: String {
    case hourly = "5-hour"
    case weekly = "Weekly"

    // The same plan can have different windows. An empty response is unknown.
    static func single(in windows: [CodexController.Usage.Window]) -> LimitArc? {
        guard windows.count == 1 else { return nil }
        return LimitArc(rawValue: windows[0].label)
    }

    func tint(in scheme: ColorScheme) -> Color {
        switch self {
        case .hourly:
            return scheme == .dark ? Color(red: 245/255, green: 226/255, blue: 168/255)
                                   : Color(red: 128/255, green: 87/255, blue: 18/255)
        case .weekly:
            return scheme == .dark ? Color(red: 184/255, green: 176/255, blue: 1)
                                   : Color(red: 94/255, green: 77/255, blue: 155/255)
        }
    }

    func range(remaining: Int, full: Bool = false) -> ClosedRange<CGFloat> {
        let fraction = CGFloat(min(100, max(0, remaining))) / 100
        if full { return 0...fraction }
        let length = 0.46 * fraction
        switch self {
        case .hourly: return 0.52...(0.52 + length)
        case .weekly: return (0.48 - length)...0.48
        }
    }
}
