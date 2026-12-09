import Foundation

/// How much a T3 Code thread may do without asking. The raw values are T3's
/// `runtimeMode` wire values; `label` is what T3's own UI shows.
public enum T3RuntimeMode: String, CaseIterable, Codable, Sendable, Hashable, Identifiable {
    case supervised = "approval-required"
    case autoAcceptEdits = "auto-accept-edits"
    case auto = "auto"
    case fullAccess = "full-access"

    /// JevBar starts threads with full access unless config or the settings picker says otherwise.
    public static let `default` = T3RuntimeMode.fullAccess

    public var id: String { rawValue }

    public var label: String {
        switch self {
        case .supervised: return "Supervised"
        case .autoAcceptEdits: return "Auto-accept edits"
        case .auto: return "Auto"
        case .fullAccess: return "Full access"
        }
    }

    public var summary: String {
        switch self {
        case .supervised: return "Asks before it edits files or runs commands."
        case .autoAcceptEdits: return "Edits files on its own. Asks before it runs commands."
        case .auto: return "Does routine work on its own. Asks before risky steps."
        case .fullAccess: return "Edits files and runs commands without asking."
        }
    }
}
