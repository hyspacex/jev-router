import AppKit
import Carbon.HIToolbox
import JevBarCore
import Observation
import SwiftUI

/// Borderless, non-activating panel: it takes keystrokes without pulling the
/// user's editor out of focus, like Spotlight. The window itself is transparent;
/// SwiftUI draws the rounded vibrancy card, so the top edge stays put while the
/// preview drawer grows downward.
final class CommandPanel: NSPanel {
    var keyHandler: ((NSEvent) -> Bool)?
    var onResignKey: (() -> Void)?

    init(size: NSSize) {
        super.init(
            contentRect: NSRect(origin: .zero, size: size),
            styleMask: [.borderless, .nonactivatingPanel, .fullSizeContentView],
            backing: .buffered,
            defer: true
        )
        isFloatingPanel = true
        level = .floating
        collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .transient, .ignoresCycle]
        backgroundColor = .clear
        isOpaque = false
        hasShadow = false
        hidesOnDeactivate = false
        becomesKeyOnlyIfNeeded = false
        isMovableByWindowBackground = false
        isReleasedWhenClosed = false
        animationBehavior = .utilityWindow
    }

    override var canBecomeKey: Bool { true }
    override var canBecomeMain: Bool { false }

    override func sendEvent(_ event: NSEvent) {
        if event.type == .keyDown, let keyHandler, keyHandler(event) { return }
        super.sendEvent(event)
    }

    override func resignKey() {
        super.resignKey()
        onResignKey?()
    }

    override func cancelOperation(_ sender: Any?) {
        onResignKey?()
    }
}

/// View-only state that the key handler and SwiftUI share.
@MainActor
@Observable
final class PanelUIState {
    var isOverrideOpen = false
    var highlighted = 0
    /// Bumped on every show so the prompt field grabs focus.
    var focusToken = 0
}

@MainActor
final class CommandPanelController {
    static let size = NSSize(width: 760, height: 720)

    let store: AppStore
    let ui = PanelUIState()
    private let panel: CommandPanel

    init(store: AppStore) {
        self.store = store
        panel = CommandPanel(size: Self.size)
        let root = CommandBarView(store: store, ui: ui, onClose: { [weak self] in self?.hide() })
        let hosting = NSHostingView(rootView: root)
        hosting.frame = NSRect(origin: .zero, size: Self.size)
        hosting.autoresizingMask = [.width, .height]
        panel.contentView = hosting
        panel.keyHandler = { [weak self] event in self?.handle(event) ?? false }
        panel.onResignKey = { [weak self] in self?.hide() }
        store.onLaunched = { [weak self] in self?.hide() }
    }

    var isVisible: Bool { panel.isVisible }

    func toggle() { isVisible ? hide() : show() }

    func show() {
        let hint = FrontmostContext.windowHint()
        position()
        panel.makeKeyAndOrderFront(nil)
        ui.focusToken += 1
        // Show first, scan after: the panel must appear in well under 50ms.
        DispatchQueue.main.async { [store] in store.loadProjects(windowTitle: hint) }
    }

    func hide() {
        guard panel.isVisible else { return }
        ui.isOverrideOpen = false
        panel.orderOut(nil)
    }

    /// Centered horizontally on the screen under the mouse, top edge at ~22% from the top.
    private func position() {
        let mouse = NSEvent.mouseLocation
        let screen = NSScreen.screens.first { NSMouseInRect(mouse, $0.frame, false) } ?? NSScreen.main
        guard let visible = screen?.visibleFrame else { return }
        let x = visible.midX - Self.size.width / 2
        let top = visible.maxY - visible.height * 0.22
        panel.setFrame(NSRect(x: x, y: top - Self.size.height, width: Self.size.width, height: Self.size.height), display: false)
    }

    // MARK: Keyboard

    private func handle(_ event: NSEvent) -> Bool {
        let flags = event.modifierFlags.intersection(.deviceIndependentFlagsMask)
        let command = flags.contains(.command)
        let fieldEditor = panel.firstResponder as? NSTextView
        // Never steal keys from an input method that is composing text.
        if fieldEditor?.hasMarkedText() == true { return false }

        if command, let chars = event.charactersIgnoringModifiers?.lowercased() {
            switch chars {
            case "1": store.setStakes(.quick); return true
            case "2": store.setStakes(.normal); return true
            case "3": store.setStakes(.careful); return true
            case "e": toggleOverride(); return true
            case "n": store.cycleNewWorkspace(); return true
            case "r": Task { await store.refreshPreview() }; return true
            default: return false
            }
        }

        switch Int(event.keyCode) {
        case kVK_Escape:
            if ui.isOverrideOpen { ui.isOverrideOpen = false } else { hide() }
            return true
        case kVK_Tab where flags.isDisjoint(with: [.shift, .control, .option]):
            if !ui.isOverrideOpen { store.togglePreview() }
            return true
        case kVK_UpArrow where ui.isOverrideOpen:
            moveHighlight(-1); return true
        case kVK_DownArrow where ui.isOverrideOpen:
            moveHighlight(1); return true
        case kVK_Return, kVK_ANSI_KeypadEnter:
            if ui.isOverrideOpen {
                pickHighlighted()
            } else if flags.contains(.shift) || flags.contains(.option) {
                fieldEditor?.insertNewlineIgnoringFieldEditor(nil)
            } else {
                Task { await store.commit() }
            }
            return true
        default:
            return false
        }
    }

    private func toggleOverride() {
        ui.isOverrideOpen.toggle()
        ui.highlighted = 0
        if ui.isOverrideOpen, store.preview.response == nil {
            Task { await store.refreshPreview() }
        }
    }

    /// Row 0 is "Use JevBar's pick"; choices follow.
    private func moveHighlight(_ delta: Int) {
        let count = store.overrideChoices.count + 1
        ui.highlighted = (ui.highlighted + delta + count) % count
    }

    private func pickHighlighted() {
        let choices = store.overrideChoices
        store.chooseOverride(ui.highlighted == 0 ? nil : choices[safe: ui.highlighted - 1])
        ui.isOverrideOpen = false
    }
}

extension Array {
    subscript(safe index: Int) -> Element? { indices.contains(index) ? self[index] : nil }
}
