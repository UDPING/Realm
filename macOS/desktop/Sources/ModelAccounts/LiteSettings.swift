import SwiftUI

struct LiteSettings: View {
    let controller: CodexController
    let back: () -> Void
    @AppStorage("accountLayout") private var layout = ""
    @AppStorage("appearance") private var appearance = "system"
    @AppStorage("accountDensity") private var density = "automatic"
    @AppStorage("refreshSeconds") private var refreshSeconds = 60
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(spacing: 6) {
                Button(action: back) {
                    Image(systemName: "chevron.left")
                }.buttonStyle(LiteButtonStyle()).keyboardShortcut(.cancelAction)
                    .help("Back (Esc)").accessibilityLabel("Back")
                Text("Settings").font(.system(size: 18, weight: .semibold)).tracking(-0.4)
                Spacer()
                Button {
                    if controller.updates.showsIcon && controller.updates.phase != .failed {
                        controller.updates.toggleDetails()
                    } else {
                        Task { await controller.updates.check() }
                    }
                } label: {
                    HStack(spacing: 5) {
                        if controller.updates.working {
                            ProgressView().controlSize(.mini)
                        } else {
                            Image(systemName: controller.updates.showsIcon ? "arrow.down.circle.fill" : "arrow.down.circle")
                        }
                        Text(controller.updates.label).lineLimit(1)
                    }.font(.system(size: 11, weight: .medium)).foregroundStyle(.secondary)
                }.buttonStyle(LiteButtonStyle()).disabled(controller.updates.working)
                    .help(controller.updates.showsIcon ? "Update details" : "Check for updates")
                Toggle("Automatic updates", isOn: Binding(get: { controller.updates.enabled }, set: { controller.updates.enabled = $0 }))
                    .toggleStyle(.switch).controlSize(.mini).labelsHidden().help("Automatically check for and download updates")
                    .disabled(controller.updates.working)
            }
            if controller.updates.expanded && controller.updates.showsIcon {
                UpdateNotice(updates: controller.updates, blocker: controller.updateBlocker) {
                    Task { await controller.updates.restart(controller) }
                }
            }
            LayoutPicker(selection: $layout, compact: true)
                .frame(maxWidth: .infinity)
            VStack(spacing: 0) {
                setting("Appearance", icon: "circle.lefthalf.filled") {
                    choices([("system", "System", "display"), ("light", "Light", "sun.max"), ("dark", "Dark", "moon")], $appearance)
                }
                Divider()
                setting("Density", icon: "line.3.horizontal") {
                    choices([("automatic", "Automatic", "wand.and.stars"), ("comfortable", "Comfortable", "rectangle.expand.vertical"), ("compact", "Compact", "rectangle.compress.vertical")], $density)
                }
                Divider()
                setting("Auto-refresh", icon: "timer") {
                    HStack(spacing: 2) {
                        ForEach([30, 60, 300], id: \.self) { seconds in
                            let selected = refreshSeconds == seconds
                            Button { refreshSeconds = seconds } label: {
                                Text(seconds == 30 ? "30s" : "\(seconds / 60)m")
                                    .font(.system(size: 11, weight: .medium))
                                    .frame(width: 38, height: 26)
                                    .foregroundStyle(selected ? LitePalette.window(scheme) : Color.secondary)
                                    .background(selected ? LitePalette.accent(scheme) : .clear, in: RoundedRectangle(cornerRadius: 6))
                                    .contentShape(Rectangle())
                            }.buttonStyle(.plain)
                                .accessibilityLabel("Every \(seconds) seconds")
                                .accessibilityAddTraits(selected ? .isSelected : [])
                        }
                    }.padding(3).background(.primary.opacity(0.055), in: RoundedRectangle(cornerRadius: 8))
                        .help("Refresh limits while the window is visible")
                }
            }
            .padding(.horizontal, 13)
            .background(LitePalette.card(scheme), in: RoundedRectangle(cornerRadius: 15))
            .overlay(RoundedRectangle(cornerRadius: 15).strokeBorder(LitePalette.separator(scheme)))
            HStack {
                Text("Codex").help(controller.connection.title).font(.caption.weight(.medium)).foregroundStyle(.secondary)
                Spacer()
                Button(action: controller.revealLog) {
                    Label("Launcher Log", systemImage: "doc.text.magnifyingglass").labelStyle(.iconOnly)
                }.help("Launcher Log").buttonStyle(LiteButtonStyle())
                Button {
                    Task { await controller.launch(withSwitcher: false) }
                } label: {
                    Label("Open Standard Codex…", systemImage: "arrow.up.forward.app").labelStyle(.iconOnly)
                }
                .help(controller.connection == .closed ? "Open Standard Codex" : "Codex is already running").buttonStyle(LiteButtonStyle())
                .disabled(controller.connection != .closed || controller.accountAction != nil)
            }
        }
        .frame(maxWidth: 440).padding(.horizontal, 18).padding(.top, 8).padding(.bottom, 12)
        .frame(maxWidth: .infinity).background(LitePalette.window(scheme))
    }

    private func setting<Content: View>(_ title: String, icon: String, @ViewBuilder content: () -> Content) -> some View {
        HStack(spacing: 10) {
            Image(systemName: icon).foregroundStyle(.secondary).frame(width: 18)
            Text(title).font(.system(size: 13, weight: .medium))
            Spacer()
            content()
        }
        .frame(height: 46)
    }

    private func choices(_ options: [(String,String,String)], _ selection: Binding<String>) -> some View {
        HStack(spacing: 2) {
            ForEach(options, id: \.0) { value, title, icon in
                let selected = selection.wrappedValue == value
                Button { selection.wrappedValue = value } label: {
                    Image(systemName: icon)
                        .frame(width: 38, height: 26)
                        .foregroundStyle(selected ? LitePalette.window(scheme) : Color.secondary)
                        .background(selected ? LitePalette.accent(scheme) : .clear, in: RoundedRectangle(cornerRadius: 6))
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain).help(title).accessibilityLabel(title)
                .accessibilityAddTraits(selected ? .isSelected : [])
            }
        }
        .padding(3)
        .background(.primary.opacity(0.055), in: RoundedRectangle(cornerRadius: 8))
    }
}
