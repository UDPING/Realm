import SwiftUI

enum LitePalette {
    @MainActor static let codexIcon = Bundle.main.url(forResource: "codex-light", withExtension: "png")
        .flatMap { NSImage(contentsOf: $0) } ?? NSImage(named: "codex-dark")

    static func window(_ scheme: ColorScheme) -> Color {
        scheme == .dark
            ? Color(.displayP3, red: 17/255, green: 17/255, blue: 17/255)
            : Color(white: 250/255)
    }
    static func card(_ scheme: ColorScheme) -> Color { scheme == .dark ? Color(red: 48/255, green: 48/255, blue: 51/255) : .white }
    static func accent(_ scheme: ColorScheme) -> Color {
        scheme == .dark ? Color(white: 244/255) : Color(red: 34/255, green: 34/255, blue: 38/255)
    }
    static func low(_ scheme: ColorScheme) -> Color {
        scheme == .dark ? Color(red: 1, green: 0.63, blue: 0.51) : Color(red: 0.73, green: 0.23, blue: 0.13)
    }
    static func separator(_ scheme: ColorScheme) -> Color { .primary.opacity(scheme == .dark ? 0.085 : 0.075) }
}

struct LiteButtonStyle: ButtonStyle {
    var prominent = false
    @Environment(\.colorScheme) private var scheme
    @State private var hovered = false
    @Environment(\.isEnabled) private var enabled
    @Environment(\.accessibilityReduceMotion) private var reducedMotion

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.system(size: 14, weight: .medium))
            .padding(.horizontal, prominent ? 11 : 9).frame(minWidth: 32, minHeight: 32)
            .foregroundStyle(prominent ? LitePalette.window(scheme) : Color.primary)
            .background(prominent ? LitePalette.accent(scheme).opacity(configuration.isPressed ? 0.65 : hovered ? 0.86 : 1) : Color.primary.opacity(configuration.isPressed ? 0.12 : hovered ? 0.09 : 0), in: RoundedRectangle(cornerRadius: 14))
            .overlay(RoundedRectangle(cornerRadius: 10).strokeBorder(.primary.opacity(prominent ? 0.07 : 0)))
            .contentShape(RoundedRectangle(cornerRadius: 10))
            .opacity(enabled ? 1 : 0.4)
            .onHover { hovered = $0 }
            .scaleEffect(reducedMotion || !configuration.isPressed ? 1 : 0.98)
            .animation(reducedMotion ? nil : .easeOut(duration: 0.14), value: hovered)
            .animation(reducedMotion ? nil : .easeOut(duration: 0.1), value: configuration.isPressed)
    }
}

struct LiteAccountStyle: ButtonStyle {
    @Environment(\.isEnabled) private var enabled
    @State private var hovered = false
    @Environment(\.accessibilityReduceMotion) private var reducedMotion

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .background(.primary.opacity(!enabled ? 0 : configuration.isPressed ? 0.09 : hovered ? 0.055 : 0), in: RoundedRectangle(cornerRadius: 10))
            .contentShape(RoundedRectangle(cornerRadius: 10))
            .onHover { hovered = $0 }
            .animation(reducedMotion ? nil : .easeOut(duration: 0.14), value: hovered)
    }
}

struct ResetStyle: ButtonStyle {
    var primary = false
    @Environment(\.colorScheme) private var scheme
    @Environment(\.isEnabled) private var enabled
    @State private var hovered = false

    func makeBody(configuration: Configuration) -> some View {
        let color = LitePalette.accent(scheme)
        return configuration.label
            .font(.system(size: 12, weight: .semibold))
            .padding(.horizontal, 12).frame(height: 28)
            .foregroundStyle(primary ? (scheme == .dark ? Color(white: 0.1) : .white) : color)
            .background(primary ? color : color.opacity(hovered ? 0.21 : 0.12), in: RoundedRectangle(cornerRadius: 8))
            .contentShape(RoundedRectangle(cornerRadius: 8))
            .opacity(!enabled ? 0.45 : configuration.isPressed ? 0.65 : hovered ? 0.88 : 1)
            .onHover { hovered = $0 }
    }
}
