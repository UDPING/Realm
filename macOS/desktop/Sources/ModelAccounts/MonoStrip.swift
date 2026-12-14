import SwiftUI

struct MonoStrip: View {
    let accounts: [AccountRegistry.Account]
    let controller: CodexController
    @Binding var expanded: Set<String>
    let select: (AccountRegistry.Account) -> Void
    @State private var position: String?
    @Environment(\.accessibilityReduceMotion) private var reduced
    @Environment(\.colorScheme) private var scheme

    private var motion: Animation? { reduced ? nil : .easeOut(duration: 0.2) }

    var body: some View {
        GeometryReader { geo in
            let frequencies = accounts.reduce(into: [String: Int]()) { result, item in
                result[String(item.name.prefix { $0 != "@" }), default: 0] += 1
            }
            let overflow = CGFloat(accounts.count) * 124 > geo.size.width
            let width = geo.size.width - (overflow ? 52 : 0)
            let capacity = max(1, Int(width / 115))
            let cell = min(158, (width + 4) / CGFloat(min(capacity, max(1, accounts.count))) - 4)
            let index = accounts.firstIndex { $0.id == position } ?? 0
            HStack(spacing: 0) {
                if overflow { arrow(-1, index, capacity) }
                ScrollView(.horizontal, showsIndicators: false) {
                    LazyHStack(spacing: 4) {
                        ForEach(accounts) { account in
                            tile(account, width: cell, frequencies: frequencies).id(account.id)
                        }
                    }.scrollTargetLayout().frame(minWidth: width)
                }
                .scrollPosition(id: $position, anchor: .leading)
                .scrollTargetBehavior(.viewAligned)
                .scrollBounceBehavior(.basedOnSize)
                .onAppear {
                    if overflow, let selected = accounts.firstIndex(where: { $0.id == controller.selectedID }), selected >= capacity {
                        position = accounts[min(selected, accounts.count - capacity)].id
                    }
                }
                .onChange(of: controller.selectedID) { _, id in
                    if overflow, let selected = accounts.firstIndex(where: { $0.id == id }),
                       selected < index || selected >= index + capacity {
                        withAnimation(motion) { position = accounts[min(selected, accounts.count - capacity)].id }
                    }
                }
                if overflow { arrow(1, index, capacity) }
            }
        }.frame(height: 48)
    }

    private func arrow(_ delta: Int, _ index: Int, _ capacity: Int) -> some View {
        let target = min(max(0, accounts.count - capacity), max(0, index + capacity * delta))
        return Button {
            withAnimation(motion) { position = accounts[target].id }
        } label: {
            Image(systemName: delta < 0 ? "chevron.left" : "chevron.right")
                .font(.system(size: 12, weight: .medium)).frame(width: 26, height: 48)
        }.buttonStyle(LiteAccountStyle())
            .disabled(delta < 0 ? index == 0 : index + capacity >= accounts.count)
            .accessibilityLabel(delta < 0 ? "Previous accounts" : "More accounts")
    }

    private func tile(_ account: AccountRegistry.Account, width: CGFloat, frequencies: [String: Int]) -> some View {
        let id = account.id
        let current = controller.selectedID == id
        let open = expanded.contains(id)
        let signedOut = controller.signedOut.contains(id)
        let enabled = controller.connection == .connected && !controller.isBusy && !signedOut &&
            controller.registryError == nil && controller.accountAction == nil && !current
        let name = String(account.name.prefix { $0 != "@" })
        let duplicate = (frequencies[name] ?? 0) > 1
        return HStack(spacing: 0) {
            Button { select(account) } label: {
                HStack(spacing: 6) {
                    UsageGauge(name: account.name, windows: controller.usage[id]?.limits ?? [],
                               stale: controller.failedUsageIDs.contains(id), mono: true, size: 25)
                        .overlay(alignment: .bottomTrailing) {
                            if controller.accountAction == id {
                                ProgressView().controlSize(.mini)
                            } else if signedOut || controller.failedUsageIDs.contains(id) {
                                Image(systemName: "exclamationmark.circle.fill").foregroundStyle(LitePalette.low(scheme))
                                    .background(LitePalette.window(scheme), in: Circle()).offset(x: 3, y: 1)
                            }
                        }
                    Text(duplicate ? account.name : name)
                        .font(.system(size: 12, weight: .medium))
                        .lineLimit(1).truncationMode(duplicate ? .middle : .tail).minimumScaleFactor(0.9)
                    if current {
                        Image(systemName: "checkmark").font(.system(size: 10, weight: .bold))
                    }
                }
                .padding(.leading, current ? 6 : 8).padding(.trailing, current ? 6 : 0)
                .frame(maxWidth: .infinity, minHeight: 44).contentShape(Rectangle())
            }.buttonStyle(LiteAccountStyle()).disabled(!enabled)
                .accessibilityLabel(account.name).accessibilityAddTraits(current ? .isSelected : [])
                .help(enabled ? "Switch to " + account.name : account.name)
            if !current {
                Button { expanded = open ? [] : [id] } label: {
                    Image(systemName: open ? "chevron.up" : "chevron.down")
                        .font(.system(size: 9, weight: .semibold)).frame(width: 23, height: 36)
                }.buttonStyle(LiteAccountStyle()).foregroundStyle(.secondary)
                    .accessibilityLabel("Details for " + account.name).help("Account details")
            }
        }.frame(width: width, height: 44)
            .background(.primary.opacity(current ? 0.105 : open ? 0.06 : 0), in: RoundedRectangle(cornerRadius: 13))
    }
}
