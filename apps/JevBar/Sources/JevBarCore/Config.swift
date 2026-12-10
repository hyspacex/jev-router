import Foundation

/// Static configuration: which targets each host can run and where projects live.
/// Defaults mirror the `native_orchestration.targets` example in the design doc.
/// `~/.config/jevbar/config.json` overrides any field.
public struct JevBarConfig: Codable, Sendable, Hashable {
    public var projectRoots: [String]
    public var scratchPath: String
    public var newProjectRoot: String
    public var catalogs: [String: HostCatalog]
    /// router.yaml `target_key` → host runner id, so `alternatives` can be launched.
    public var targetKeys: [String: String]
    public var statusPollSeconds: Double
    /// Default T3 Code runtime mode. A choice saved in the settings picker wins over it.
    public var t3RuntimeMode: T3RuntimeMode?

    enum CodingKeys: String, CodingKey {
        case projectRoots = "project_roots"
        case scratchPath = "scratch_path"
        case newProjectRoot = "new_project_root"
        case catalogs
        case targetKeys = "target_keys"
        case statusPollSeconds = "status_poll_seconds"
        case t3RuntimeMode = "t3_runtime_mode"
    }

    public init(
        projectRoots: [String],
        scratchPath: String,
        newProjectRoot: String,
        catalogs: [String: HostCatalog],
        targetKeys: [String: String],
        statusPollSeconds: Double = 30,
        t3RuntimeMode: T3RuntimeMode? = nil
    ) {
        self.projectRoots = projectRoots
        self.scratchPath = scratchPath
        self.newProjectRoot = newProjectRoot
        self.catalogs = catalogs
        self.targetKeys = targetKeys
        self.statusPollSeconds = statusPollSeconds
        self.t3RuntimeMode = t3RuntimeMode
    }

    public init(from decoder: Decoder) throws {
        let d = JevBarConfig.default
        let c = try decoder.container(keyedBy: CodingKeys.self)
        projectRoots = c.lossy([String].self, .projectRoots) ?? d.projectRoots
        scratchPath = c.lossy(String.self, .scratchPath) ?? d.scratchPath
        newProjectRoot = c.lossy(String.self, .newProjectRoot) ?? d.newProjectRoot
        catalogs = d.catalogs.merging(c.lossy([String: HostCatalog].self, .catalogs) ?? [:]) { _, new in new }
        targetKeys = d.targetKeys.merging(c.lossy([String: String].self, .targetKeys) ?? [:]) { _, new in new }
        statusPollSeconds = c.lossy(Double.self, .statusPollSeconds) ?? d.statusPollSeconds
        // An unknown mode name is ignored, like any other bad field.
        t3RuntimeMode = c.lossy(T3RuntimeMode.self, .t3RuntimeMode) ?? d.t3RuntimeMode
    }

    public func catalog(for host: HostID) -> HostCatalog {
        catalogs[host.rawValue] ?? HostCatalog(targets: [])
    }

    public static let `default` = JevBarConfig(
        projectRoots: ["~/Developer", "~/Projects", "~/Code"],
        scratchPath: "~/Developer/Scratch",
        newProjectRoot: "~/Developer",
        catalogs: [
            HostID.t3Code.rawValue: HostCatalog(targets: [
                HostCatalogTarget(providerInstanceID: "codex", driverKind: "codex", model: "gpt-6.2-sol",
                                  options: ["reasoningEffort": ["low", "medium", "high", "xhigh"]]),
                HostCatalogTarget(providerInstanceID: "antigravity", driverKind: "antigravity", model: "gemini-4-neon",
                                  options: ["thought_level": ["low", "medium", "high"]]),
                HostCatalogTarget(providerInstanceID: "claudeAgent", driverKind: "claudeAgent", model: "claude-opus-5-5",
                                  options: ["effort": ["low", "medium", "high", "xhigh"]]),
                HostCatalogTarget(providerInstanceID: "antigravity", driverKind: "antigravity", model: "gemini-4-hydrogen",
                                  options: ["thought_level": ["low", "medium", "high", "xhigh"]]),
                HostCatalogTarget(providerInstanceID: "antigravity", driverKind: "antigravity", model: "gemini-4-carbon",
                                  options: ["thought_level": ["low", "medium", "high"]]),
                HostCatalogTarget(providerInstanceID: "claudeAgent", driverKind: "claudeAgent", model: "claude-fable-5-2",
                                  options: ["effort": ["low", "medium", "high", "xhigh"]]),
            ]),
            HostID.omnigent.rawValue: HostCatalog(targets: [
                HostCatalogTarget(harnessID: "codex", model: "gpt-6.2-sol",
                                  options: ["effort": ["low", "medium", "high", "xhigh"]]),
                HostCatalogTarget(harnessID: "antigravity", model: "gemini-4-neon",
                                  options: ["effort": ["low", "medium", "high"]]),
                HostCatalogTarget(harnessID: "claude-code", model: "claude-opus-5-5",
                                  options: ["effort": ["low", "medium", "high", "xhigh"]]),
                HostCatalogTarget(harnessID: "antigravity", model: "gemini-4-hydrogen",
                                  options: ["effort": ["low", "medium", "high", "xhigh"]]),
                HostCatalogTarget(harnessID: "antigravity", model: "gemini-4-carbon",
                                  options: ["effort": ["low", "medium", "high"]]),
                HostCatalogTarget(harnessID: "claude-code", model: "claude-fable-5-2",
                                  options: ["effort": ["low", "medium", "high", "xhigh"]]),
            ]),
        ],
        targetKeys: [
            "codex_sol": "codex",
            "antigravity_neon": "antigravity",
            "claude_opus": "claudeAgent",
            "antigravity_hydrogen": "antigravity",
            "antigravity_carbon": "antigravity",
            "claude_fable": "claudeAgent",
        ]
    )

    public static var fileURL: URL {
        FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".config/jevbar/config.json")
    }

    public static func load(from url: URL = fileURL) -> JevBarConfig {
        guard let data = try? Data(contentsOf: url) else { return .default }
        return (try? JSONDecoder().decode(JevBarConfig.self, from: data)) ?? .default
    }

    public static func expand(_ path: String) -> String { (path as NSString).expandingTildeInPath }
}

/// Small persisted preferences (router URL, recent projects, sticky host per project).
/// `UserDefaults` in the app; a dictionary in tests.
public protocol KeyValueStore: AnyObject {
    func string(_ key: String) -> String?
    func set(_ value: String?, _ key: String)
}

public final class UserDefaultsStore: KeyValueStore {
    let defaults: UserDefaults
    public init(_ defaults: UserDefaults = .standard) { self.defaults = defaults }
    public func string(_ key: String) -> String? { defaults.string(forKey: key) }
    public func set(_ value: String?, _ key: String) { defaults.set(value, forKey: key) }
}

public final class MemoryStore: KeyValueStore {
    public var values: [String: String]
    public init(_ values: [String: String] = [:]) { self.values = values }
    public func string(_ key: String) -> String? { values[key] }
    public func set(_ value: String?, _ key: String) { values[key] = value }
}
