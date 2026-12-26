import SwiftUI

struct AccountsView: View {
    let controller: CodexController
    @Binding var showingSettings: Bool
    @AppStorage("accountLayout") private var layout = ""
    private var chosen: Bool { AccountLayout(rawValue: layout) != nil }
    private var mono: Bool { layout == AccountLayout.mono.rawValue }
    @AppStorage("listCollapsed") private var listCollapsed = false
    @State private var expanded: Set<String> = []
    @State private var removal: AccountRegistry.Account?
    @State private var search = ""
    @State private var searchRevealed = false
    @FocusState private var searchFocused: Bool
    @AppStorage("accountDensity") private var density = "automatic"
    @AppStorage("refreshSeconds") private var refreshSeconds = 60
    @State private var visible = false
    @Environment(\.colorScheme) private var colorScheme
    @Environment(\.accessibilityReduceMotion) private var reducedMotion

    private var compact: Bool { density == "compact" || (density == "automatic" && controller.accounts.count > 5) }
    private var rowHeight: CGFloat { compact ? 48 : 58 }
    private var folded: Bool { listCollapsed && !showsSearch && controller.accounts.count > 1 }
    private var visibleAccounts: [AccountRegistry.Account] {
        if folded { return controller.accounts.filter { $0.id == controller.selectedID } }
        let query = search.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !query.isEmpty else { return controller.accounts }
        return controller.accounts.filter {
            $0.name.localizedCaseInsensitiveContains(query) || $0.plan.localizedCaseInsensitiveContains(query)
                || $0.title(alias: UserDefaults.standard.string(forKey: $0.aliasKey) ?? "",
                            profile: controller.usage[$0.id]).localizedCaseInsensitiveContains(query)
        }
    }
    private var showsSearch: Bool { searchRevealed || !search.isEmpty }
    var body: some View {
        let rows = visibleAccounts
        Group {
            if showingSettings {
                LiteSettings(controller: controller) { showingSettings = false }
                    .transition(.opacity)
            } else if !chosen {
                Welcome()
            } else {
                accountsContent(rows: rows)
            }
        }
        .frame(minWidth: 440, idealWidth: 480, maxWidth: 760)
        .background(LitePalette.window(colorScheme))
        .animation(reducedMotion ? nil : .easeInOut(duration: 0.18), value: showingSettings)
        .disabled(controller.updates.phase == .installing)
        .background(WindowVisibility(visible: $visible))
        .onAppear {
            if ![30, 60, 300].contains(refreshSeconds) { refreshSeconds = 60 }
        }
        .onChange(of: layout) { expanded.removeAll() }
        .task(id: visible && chosen) {
            guard visible, chosen else { return }
            while !Task.isCancelled {
                controller.refresh()
                try? await Task.sleep(for: .seconds(3))
            }
        }
        .task(id: "\(visible && chosen)-\(refreshSeconds)-\(controller.connection == .connected)") {
            guard visible, chosen, !controller.manualSession else { return }
            while !Task.isCancelled {
                await controller.updateUsage(automatic: true, interval: max(30, refreshSeconds))
                try? await Task.sleep(for: .seconds(3))
            }
        }
    }

    private func accountsContent(rows: [AccountRegistry.Account]) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            header.padding(.bottom, mono ? 12 : 14)
            if controller.updates.expanded && controller.updates.showsIcon {
                UpdateNotice(updates: controller.updates, blocker: controller.updateBlocker) {
                    Task { await controller.updates.restart(controller) }
                }.padding(.bottom, 12).transition(.opacity)
            }
            if rows.isEmpty {
                VStack(spacing: 7) {
                    Image(systemName: search.isEmpty ? "person.crop.circle.badge.plus" : "magnifyingglass")
                        .font(.title2).foregroundStyle(.secondary)
                    Text(search.isEmpty ? "Add your first account" : "No matching accounts")
                    if !search.isEmpty { Button("Clear search") { search = "" }.buttonStyle(.link) }
                }.frame(maxWidth: .infinity).frame(height: 124)
            } else {
                if let current = rows.first(where: { $0.id == controller.selectedID }) {
                    accountRow(current).id(current.id)
                }
                let others = rows.filter { $0.id != controller.selectedID }
                if !others.isEmpty {
                    if mono && !showsSearch {
                        Divider().padding(.vertical, 12)
                        MonoStrip(accounts: rows, controller: controller, expanded: $expanded, select: activate)
                        if let detail = others.first(where: { expanded.contains($0.id) }) {
                            accountRow(detail).id(detail.id).padding(.top, 6)
                        }
                    } else {
                        classicList(others)
                    }
                }
            }
            if controller.accountAction == "add" {
                HStack(spacing: 8) {
                    ProgressView().controlSize(.mini)
                    Text(controller.cancellingLogin ? "Cancelling sign-in…" : "Finish sign-in in your browser")
                        .font(.system(size: 12))
                    Spacer()
                    if controller.loginURL != nil {
                        Button(action: controller.copyLoginLink) {
                            Label(controller.linkCopied ? "Copied" : "Copy link",
                                  systemImage: controller.linkCopied ? "checkmark" : "link")
                                .font(.system(size: 12, weight: .medium))
                        }
                        .buttonStyle(LiteButtonStyle(prominent: true))
                        .help("Open this link in any browser on this Mac")
                    }
                    Button(action: controller.cancelLogin) {
                        Label("Cancel", systemImage: "xmark").labelStyle(.iconOnly)
                    }
                        .buttonStyle(LiteButtonStyle(prominent: true))
                        .help("Cancel browser sign-in (Esc)")
                        .keyboardShortcut(.cancelAction)
                        .disabled(controller.cancellingLogin)
                }
                .padding(.horizontal, 12).padding(.vertical, 8)
                .background(LitePalette.accent(colorScheme).opacity(0.08), in: RoundedRectangle(cornerRadius: 9))
                .padding(.top, 12).transition(.opacity)
            }
            if let message = controller.registryError ?? controller.error {
                HStack {
                    Label(message, systemImage: "exclamationmark.circle")
                        .textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
                    Spacer()
                    if controller.registryError == nil {
                        Button(action: controller.dismissMessage) {
                            Image(systemName: "xmark.circle.fill")
                        }.buttonStyle(.plain).accessibilityLabel("Dismiss")
                    }
                }
                .font(.caption).foregroundStyle(.secondary).padding(.top, 12)
            }
        }
        .padding(.horizontal, 18).padding(.top, 8).padding(.bottom, 14)
        .frame(minWidth: 440, idealWidth: 480, maxWidth: 760)
        .background(LitePalette.window(colorScheme))
        .animation(reducedMotion ? nil : .easeInOut(duration: 0.18), value: controller.updates.expanded)
        .animation(reducedMotion ? nil : .easeInOut(duration: 0.18), value: folded)
        .animation(reducedMotion ? nil : .smooth(duration: 0.24), value: controller.selectedID)
        .animation(reducedMotion ? nil : .smooth(duration: 0.24), value: controller.accounts.map(\.id))
        .animation(reducedMotion ? nil : .easeInOut(duration: 0.2), value: compact)
        .animation(reducedMotion ? nil : .easeInOut(duration: 0.2), value: controller.accountAction)
        .animation(reducedMotion ? nil : .easeInOut(duration: 0.18), value: showsSearch)
        .alert("Remove account?", isPresented: Binding(
            get: { removal != nil }, set: { if !$0 { removal = nil } }
        ), presenting: removal) { account in
            Button("Cancel", role: .cancel) {}
            Button("Remove", role: .destructive) {
                Task { await controller.removeAccount(account.id) }
            }
        } message: { account in
            Text("\(account.name) will disappear from Realm. Its saved profile will stay on this Mac for recovery.")
        }
    }

    private func classicList(_ rows: [AccountRegistry.Account]) -> some View {
        let extra = rows.reduce(CGFloat.zero) { total, account in
            total + (expanded.contains(account.id) ? AccountRow.detailHeight(controller.usage[account.id]) : 0)
        }
        let height = min(325, CGFloat(rows.count) * rowHeight + extra)
        let singleLimits = rows.map { LimitArc.single(in: controller.usage[$0.id]?.limits ?? []) }
        return VStack(spacing: 4) {
            HStack(spacing: 10) {
                Text(showsSearch ? "Accounts" : "Other accounts")
                Spacer()
                if !singleLimits.allSatisfy({ $0 == .weekly }) {
                    Text("5h").frame(width: 44, alignment: .trailing)
                }
                if !singleLimits.allSatisfy({ $0 == .hourly }) {
                    Text("Week").frame(width: 44, alignment: .trailing)
                } else {
                    Color.clear.frame(width: 44, height: 1).accessibilityHidden(true)
                }
            }.padding(.leading, 10).padding(.trailing, 39).font(.system(size: 11, weight: .medium)).foregroundStyle(.secondary)
            ScrollViewReader { reader in
                ScrollView {
                    LazyVStack(spacing: 0) {
                        ForEach(rows) { account in accountRow(account).id(account.id) }
                    }
                }.frame(height: height).scrollBounceBehavior(.basedOnSize)
                    .onChange(of: expanded) { old, new in
                        guard let id = new.subtracting(old).first else { return }
                        Task { @MainActor in
                            await Task.yield()
                            withAnimation(reducedMotion ? nil : .easeOut(duration: 0.18)) { reader.scrollTo(id) }
                        }
                    }
            }
        }.padding(.top, 16)
    }

    private func activate(_ account: AccountRegistry.Account) {
        Task {
            await controller.changeAccount(account.id)
            guard controller.selectedID == account.id else { return }
            expanded.removeAll()
            search = ""
            searchRevealed = false
        }
    }

    private var header: some View {
        HStack(spacing: 6) {
            codexButton
            if showsSearch {
                searchField
            } else {
                Button { listCollapsed.toggle() } label: {
                    HStack(spacing: 7) {
                        Text("Accounts").font(.system(size: 17, weight: .semibold)).tracking(-0.5)
                        if controller.accounts.count > 1 {
                            Image(systemName: "chevron.right")
                                .font(.system(size: 11, weight: .bold)).foregroundStyle(.secondary)
                                .rotationEffect(.degrees(folded ? 0 : 90))
                        }
                    }.padding(.horizontal, 4).frame(height: 32)
                }
                .buttonStyle(LiteAccountStyle())
                .disabled(controller.accounts.count < 2)
                .help(folded ? "Show all accounts" : "Show only the active account")
                .accessibilityLabel(folded ? "Expand account list" : "Collapse account list")
                .accessibilityValue("\(controller.accounts.count) accounts")
                .keyboardShortcut("l", modifiers: .command)
                Spacer()
                if controller.updates.showsIcon { UpdateIcon(updates: controller.updates) }
                Button(action: revealSearch) {
                    Label("Find accounts", systemImage: "magnifyingglass").labelStyle(.iconOnly)
                }
                .buttonStyle(LiteButtonStyle())
                .keyboardShortcut("f", modifiers: .command)
                .help("Find accounts (⌘F)")
            }
            Button { showingSettings = true } label: {
                Label("Settings", systemImage: "gearshape").labelStyle(.iconOnly)
            }
            .buttonStyle(LiteButtonStyle())
            .help("Settings (⌘,)")
            Button { Task { await controller.addAccount() } } label: {
                Label("Add account", systemImage: "plus").labelStyle(.iconOnly)
                    .font(.system(size: 15, weight: .medium)).frame(width: 12)
            }
            .buttonStyle(LiteButtonStyle(prominent: true))
            .help("Add account (⌘N)")
            .keyboardShortcut("n", modifiers: .command)
            .disabled(controller.registryError != nil || controller.accountAction != nil || controller.isBusy)
        }
    }

    private var searchField: some View {
        HStack(spacing: 8) {
            Image(systemName: "magnifyingglass").foregroundStyle(.tertiary)
            TextField("Search name, email or plan", text: $search).textFieldStyle(.plain)
                .focused($searchFocused)
                .onExitCommand {
                    search = ""
                    searchFocused = false
                    searchRevealed = false
                }
                .accessibilityLabel("Search accounts by email or plan")
            Button { search = ""; searchRevealed = false; searchFocused = false } label: {
                Image(systemName: "xmark.circle.fill").foregroundStyle(.secondary)
            }
            .buttonStyle(.plain).accessibilityLabel("Close search")
        }
        .font(.system(size: 12)).padding(.horizontal, 11).frame(height: 33)
        .background(.primary.opacity(0.035), in: RoundedRectangle(cornerRadius: 10))
        .overlay(RoundedRectangle(cornerRadius: 10).strokeBorder(searchFocused ? LitePalette.accent(colorScheme) : LitePalette.separator(colorScheme)))
    }

    private func accountRow(_ account: AccountRegistry.Account) -> some View {
        let available = controller.registryError == nil && controller.accountAction == nil && !controller.isBusy
        return AccountRow(
            account: account,
            selected: account.id == controller.selectedID,
            mono: mono,
            changing: account.id == controller.accountAction,
            canSwitch: available && !controller.signedOut.contains(account.id) && controller.connection == .connected,
            canManage: available,
            height: rowHeight,
            updatedAt: controller.updatedAt[account.id],
            snapshot: controller.usage[account.id],
            expanded: Binding(get: { expanded.contains(account.id) }, set: { open in
                if open && mono { expanded = [account.id] } else if open { expanded.insert(account.id) } else { expanded.remove(account.id) }
            }),
            signedOut: controller.signedOut.contains(account.id),
            message: controller.resetMessages[account.id],
            redeem: { snapshot in Task { await controller.redeem(account, snapshot: snapshot) } },
            refreshing: controller.refreshingIDs.contains(account.id),
            stale: controller.failedUsageIDs.contains(account.id),
            select: { activate(account) },
            remove: { removal = account }
        )
    }

    private func revealSearch() {
        searchRevealed = true
        Task { @MainActor in
            await Task.yield()
            searchFocused = true
        }
    }

    private var codexButton: some View {
        let title = controller.connection == .closed ? "Launch Codex with switcher" : "Open Codex"
        return Button {
            if controller.connection == .closed { Task { await controller.launch(withSwitcher: true) } }
            else { controller.showCodex() }
        } label: {
            Group {
                if controller.isBusy {
                    ProgressView().controlSize(.small)
                } else if let icon = LitePalette.codexIcon {
                    Image(nsImage: icon).renderingMode(.template).resizable().interpolation(.high).scaledToFit()
                } else {
                    Image(systemName: "terminal")
                }
            }
            .frame(width: 22, height: 22)
        }
        .buttonStyle(LiteButtonStyle())
        .disabled(controller.isBusy || controller.accountAction != nil)
        .help("\(title) · \(controller.connection.title)")
        .accessibilityLabel(title)
        .accessibilityValue(controller.connection.title)
    }
}
