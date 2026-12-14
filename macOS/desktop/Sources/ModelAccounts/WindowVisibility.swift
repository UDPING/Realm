import SwiftUI

/// A visible window can be beside Codex without having keyboard focus.
struct WindowVisibility: NSViewRepresentable {
    @Binding var visible: Bool

    func makeNSView(context: Context) -> Observer {
        let view = Observer()
        view.visibility = $visible
        return view
    }

    func updateNSView(_ view: Observer, context: Context) {}

    final class Observer: NSView {
        var visibility: Binding<Bool>?

        override func viewDidMoveToWindow() {
            super.viewDidMoveToWindow()
            NotificationCenter.default.removeObserver(self, name: NSWindow.didChangeOcclusionStateNotification, object: nil)
            guard let window else { return }
            NotificationCenter.default.addObserver(self, selector: #selector(changed),
                name: NSWindow.didChangeOcclusionStateNotification, object: window)
            changed()
        }

        @objc private func changed() {
            Task { @MainActor [weak self] in
                guard let self, let window else { return }
                visibility?.wrappedValue = window.occlusionState.contains(.visible)
            }
        }
    }
}
