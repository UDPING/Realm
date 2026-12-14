import SwiftUI

struct NameEditor: View {
    let email: String?
    let defaultName: String
    let original: String
    @Binding var draft: String
    let cancel: () -> Void
    let save: (String) -> Void
    @FocusState private var focused: Bool
    @Environment(\.colorScheme) private var scheme

    private var value: String { draft.trimmingCharacters(in: .whitespacesAndNewlines) }

    var body: some View {
        VStack(alignment: .leading, spacing: 15) {
            VStack(alignment: .leading, spacing: 4) {
                Text("Account name").font(.system(size: 16, weight: .semibold)).tracking(-0.3)
                if let email {
                    Text(email).font(.system(size: 12)).foregroundStyle(.secondary)
                        .lineLimit(1).truncationMode(.middle).help(email)
                }
            }

            HStack(spacing: 8) {
                Image(systemName: "pencil").foregroundStyle(.secondary)
                TextField(defaultName, text: $draft)
                    .textFieldStyle(.plain).focused($focused)
                    .accessibilityLabel("Name in Realm")
                    .onSubmit(commit)
            }
            .font(.system(size: 13))
            .padding(.horizontal, 11).frame(height: 37)
            .background(LitePalette.card(scheme), in: RoundedRectangle(cornerRadius: 10))
            .overlay(RoundedRectangle(cornerRadius: 10).strokeBorder(.primary.opacity(focused ? 0.48 : 0.14)))

            HStack(spacing: 7) {
                Button {
                    draft = ""
                    focused = true
                } label: {
                    HStack(spacing: 5) {
                        Image(systemName: "arrow.uturn.backward")
                        Text("Default")
                    }
                }
                .buttonStyle(NameActionStyle(.quiet))
                .disabled(draft.isEmpty)
                .help("Restore “" + defaultName + "” when saved")
                .accessibilityLabel("Restore default name")
                Spacer(minLength: 4)
                Button("Cancel", action: cancel)
                    .buttonStyle(NameActionStyle(.secondary))
                    .keyboardShortcut(.cancelAction)
                Button("Save", action: commit)
                    .buttonStyle(NameActionStyle(.primary))
                    .keyboardShortcut(.defaultAction)
                    .disabled(value == original)
            }
        }
        .padding(18).frame(width: 322)
        .background(LitePalette.window(scheme))
        .onAppear { focused = true }
    }

    private func commit() {
        guard value != original else { return }
        save(value)
    }
}

private struct NameActionStyle: ButtonStyle {
    enum Kind { case quiet, secondary, primary }
    let kind: Kind
    init(_ kind: Kind) { self.kind = kind }

    @State private var hovered = false
    @Environment(\.colorScheme) private var scheme
    @Environment(\.isEnabled) private var enabled
    @Environment(\.accessibilityReduceMotion) private var reduced

    func makeBody(configuration: Configuration) -> some View {
        let prominent = kind == .primary
        let quiet = kind == .quiet
        let highlight = enabled && hovered
        let background = prominent ? LitePalette.accent(scheme).opacity(highlight ? 0.86 : 1)
            : Color.primary.opacity(highlight ? 0.12 : quiet ? 0 : 0.07)
        return configuration.label
            .font(.system(size: 12, weight: prominent ? .semibold : .medium))
            .foregroundStyle(prominent ? LitePalette.window(scheme) : quiet && !highlight ? Color.secondary : Color.primary)
            .frame(width: quiet ? 80 : 72, height: 31)
            .background(background, in: RoundedRectangle(cornerRadius: 9))
            .contentShape(Rectangle())
            .opacity(!enabled ? 0.45 : configuration.isPressed ? 0.68 : 1)
            .onHover { hovered = $0 }
            .animation(reduced ? nil : .easeOut(duration: 0.12), value: highlight)
    }
}
