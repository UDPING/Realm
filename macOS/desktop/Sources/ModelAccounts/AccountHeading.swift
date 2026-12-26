import SwiftUI

extension AccountRegistry.Account {
    var aliasKey: String { "localAccountName." + id + "." + name }
    var email: String? { name.contains("@") ? name : nil }

    func liveName(_ profile: CodexController.Usage?) -> String? {
        guard let email, profile?.email == email,
              let name = profile?.displayName?.trimmingCharacters(in: .whitespacesAndNewlines),
              !name.isEmpty, name != email else { return nil }
        return name
    }

    func title(alias: String, profile: CodexController.Usage? = nil) -> String {
        if let name = liveName(profile) { return name }
        let custom = alias.trimmingCharacters(in: .whitespacesAndNewlines)
        if !custom.isEmpty { return custom }
        if let email, profile?.email == email,
           let name = profile?.signInName?.trimmingCharacters(in: .whitespacesAndNewlines),
           !name.isEmpty, name != email { return name }
        return email == nil && !name.isEmpty ? name : "Account"
    }
}

struct AccountHeading: View {
    let account: AccountRegistry.Account
    let mono: Bool
    let profile: CodexController.Usage?
    @Binding var alias: String
    @State private var draft = ""
    @State private var editing = false

    var body: some View {
        if account.liveName(profile) == nil {
            editor
        } else {
            heading
        }
    }

    private var heading: some View {
        Text(account.title(alias: alias, profile: profile))
            .font(.system(size: mono ? 18 : 15, weight: .semibold))
            .tracking(-0.35).lineLimit(1).minimumScaleFactor(0.85).truncationMode(.middle)
    }

    private var editor: some View {
        Button {
            draft = alias
            editing = true
        } label: {
            heading
        }
        .buttonStyle(.plain)
        .help("Edit account name in Realm")
        .accessibilityHint("Edit local account name")
        .popover(isPresented: $editing) {
            NameEditor(email: account.email, defaultName: account.title(alias: "", profile: profile),
                       original: alias, draft: $draft, cancel: { editing = false }) { value in
                alias = value
                editing = false
            }
        }
    }
}

struct AccountNameStore<Content: View>: View {
    @AppStorage private var alias: String
    let content: (Binding<String>) -> Content

    init(account: AccountRegistry.Account, @ViewBuilder content: @escaping (Binding<String>) -> Content) {
        _alias = AppStorage(wrappedValue: "", account.aliasKey)
        self.content = content
    }

    var body: some View { content($alias) }
}
