import SwiftUI

@main
struct ModelAccountsApp: App {
    @State private var showingSettings = false
    @State private var controller = CodexController()
    @AppStorage("appearance") private var appearance = "system"
    private var scheme: ColorScheme? { appearance == "system" ? nil : appearance == "dark" ? .dark : .light }

    var body: some Scene {
        WindowGroup("Realm") {
            AccountsView(controller: controller, showingSettings: $showingSettings).preferredColorScheme(scheme)
                .task { await controller.updates.schedule(controller) }
        }
        .windowStyle(.hiddenTitleBar)
        .defaultSize(width: 480, height: 340)
        .windowResizability(.contentSize)
        .commands {
            CommandGroup(replacing: .newItem) {}
            CommandGroup(replacing: .appSettings) {
                Button("Settings…") { showingSettings = true }
                    .keyboardShortcut(",", modifiers: .command)
            }
        }
    }
}
