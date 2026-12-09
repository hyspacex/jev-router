import AppKit
import JevBarCore
import SwiftUI

@main
struct JevBarApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) private var delegate

    var body: some Scene {
        MenuBarExtra {
            MenuBarView(store: delegate.store, openCommandBar: { delegate.panel.show() })
        } label: {
            QuotaBadgeView(store: delegate.store)
        }
        .menuBarExtraStyle(.window)
    }
}

@MainActor
final class AppDelegate: NSObject, NSApplicationDelegate {
    let store: AppStore
    let panel: CommandPanelController
    private var hotKey: GlobalHotKey?

    override init() {
        let preferences = UserDefaultsStore()
        let opener = WorkspaceOpener()
        let runner = SystemProcessRunner()
        let t3 = T3CodeService()
        let client = RouterClient(
            baseURL: AppStore.savedRouterURL(preferences)
                ?? ProcessInfo.processInfo.environment["JEV_ROUTER_URL"].flatMap(URL.init(string:))
                ?? RouterClient.defaultBaseURL
        )
        store = AppStore(deps: AppDependencies(
            client: client,
            launchers: [
                .t3Code: T3CodeLauncher(runner: runner, opener: opener, service: t3),
                .omnigent: OmnigentLauncher(runner: runner, opener: opener),
            ],
            opener: opener,
            preferences: preferences,
            config: JevBarConfig.load(),
            runner: runner,
            loadT3Projects: t3.inventory
        ))
        panel = CommandPanelController(store: store)
        super.init()
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        // Menu bar utility: no Dock icon, no app switcher entry.
        NSApp.setActivationPolicy(.accessory)
        hotKey = GlobalHotKey { [weak self] in self?.panel.toggle() }
        store.startPolling()
        Task { await store.loadProjects() }
    }

    func applicationWillTerminate(_ notification: Notification) {
        hotKey?.unregister()
        store.stopPolling()
    }
}
