import AppKit
import ApplicationServices
import Carbon.HIToolbox
import JevBarCore

struct WorkspaceOpener: URLOpener {
    func open(_ url: URL) async -> Bool {
        await MainActor.run { NSWorkspace.shared.open(url) }
    }
}

/// A hint about what the user is looking at: the frontmost window's title and
/// document path. Only read when Accessibility access was already granted;
/// JevBar never prompts for it.
enum FrontmostContext {
    @MainActor
    static func windowHint() -> String? {
        guard AXIsProcessTrusted(), let app = NSWorkspace.shared.frontmostApplication,
              app.bundleIdentifier != Bundle.main.bundleIdentifier
        else { return nil }
        let element = AXUIElementCreateApplication(app.processIdentifier)
        var windowRef: CFTypeRef?
        guard AXUIElementCopyAttributeValue(element, kAXFocusedWindowAttribute as CFString, &windowRef) == .success,
              let windowRef, CFGetTypeID(windowRef) == AXUIElementGetTypeID()
        else { return nil }
        let window = windowRef as! AXUIElement
        var parts: [String] = []
        var title: CFTypeRef?
        if AXUIElementCopyAttributeValue(window, kAXTitleAttribute as CFString, &title) == .success, let t = title as? String {
            parts.append(t)
        }
        var document: CFTypeRef?
        if AXUIElementCopyAttributeValue(window, kAXDocumentAttribute as CFString, &document) == .success,
           let d = document as? String, let url = URL(string: d), url.isFileURL {
            parts.append(url.path)
        }
        return parts.isEmpty ? nil : parts.joined(separator: " ")
    }
}

/// System-wide `⌥Space` through Carbon's RegisterEventHotKey (no Accessibility needed).
@MainActor
final class GlobalHotKey {
    private static var active: GlobalHotKey?
    private var hotKeyRef: EventHotKeyRef?
    private var handlerRef: EventHandlerRef?
    private let action: () -> Void

    init(keyCode: Int = kVK_Space, modifiers: Int = optionKey, action: @escaping () -> Void) {
        self.action = action
        var spec = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
        InstallEventHandler(GetApplicationEventTarget(), { _, _, _ in
            // Carbon delivers hot-key events on the main thread.
            MainActor.assumeIsolated { GlobalHotKey.active?.action() }
            return noErr
        }, 1, &spec, nil, &handlerRef)
        let id = EventHotKeyID(signature: OSType(0x4A45_5642), id: 1)  // 'JEVB'
        RegisterEventHotKey(UInt32(keyCode), UInt32(modifiers), id, GetApplicationEventTarget(), 0, &hotKeyRef)
        GlobalHotKey.active = self
    }

    func unregister() {
        if let hotKeyRef { UnregisterEventHotKey(hotKeyRef) }
        if let handlerRef { RemoveEventHandler(handlerRef) }
        hotKeyRef = nil
        handlerRef = nil
    }
}
