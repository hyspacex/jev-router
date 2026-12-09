import Foundation

// DTOs for the jev-router native control plane (`/router/native/*`).
// Wire names follow docs/NATIVE_ORCHESTRATION_DESIGN.md §4 exactly. Every field is
// spelled out in CodingKeys instead of using a snake_case key strategy, because a key
// strategy would also rewrite dictionary keys such as `reasoningEffort` in `options`.

// MARK: - Enums

public enum LaunchMode: String, Codable, Sendable {
    case preview
    case commit
}

public enum HostID: String, Codable, Sendable, CaseIterable, Identifiable {
    case t3Code = "t3_code"
    case omnigent

    public var id: String { rawValue }

    public var label: String {
        switch self {
        case .t3Code: return "T3 Code"
        case .omnigent: return "Omnigent"
        }
    }
}

public enum Stakes: String, Codable, Sendable, CaseIterable, Identifiable {
    case quick
    case normal
    case careful

    public var id: String { rawValue }

    public var label: String {
        switch self {
        case .quick: return "Quick"
        case .normal: return "Normal"
        case .careful: return "Careful"
        }
    }

    /// `⌘1`, `⌘2`, `⌘3`.
    public var shortcutDigit: Int {
        switch self {
        case .quick: return 1
        case .normal: return 2
        case .careful: return 3
        }
    }
}

public enum Verdict: String, Codable, Sendable {
    case good
    case tooWeak = "too_weak"
    case tooStrong = "too_strong"
}

public enum WorkspaceKind: String, Codable, Sendable {
    case project
    case scratch
    case newProject = "new_project"
}

public enum WorkspaceStrategy: String, Codable, Sendable {
    case worktree
    case root
}

public enum ReceiptStatus: String, Codable, Sendable {
    case launched
    case failed
    case cancelled
}

// MARK: - Shared shapes

public struct Workspace: Codable, Sendable, Hashable {
    public var kind: WorkspaceKind
    public var projectID: String?
    public var environmentID: String?
    public var path: String?
    public var strategy: WorkspaceStrategy?
    public var baseRef: String?

    public init(
        kind: WorkspaceKind,
        projectID: String? = nil,
        environmentID: String? = nil,
        path: String? = nil,
        strategy: WorkspaceStrategy? = nil,
        baseRef: String? = nil
    ) {
        self.kind = kind
        self.projectID = projectID
        self.environmentID = environmentID
        self.path = path
        self.strategy = strategy
        self.baseRef = baseRef
    }

    enum CodingKeys: String, CodingKey {
        case kind
        case projectID = "project_id"
        case environmentID = "environment_id"
        case path
        case strategy
        case baseRef = "base_ref"
    }
}

/// One `(provider/harness, model)` the host can run, with its valid option values.
/// T3 Code targets use `provider_instance_id` + `driver_kind`; Omnigent targets use `harness_id`.
public struct HostCatalogTarget: Codable, Sendable, Hashable, Identifiable {
    public var providerInstanceID: String?
    public var driverKind: String?
    public var harnessID: String?
    public var agentID: String?
    public var model: String
    public var options: [String: [String]]

    public init(
        providerInstanceID: String? = nil,
        driverKind: String? = nil,
        harnessID: String? = nil,
        agentID: String? = nil,
        model: String,
        options: [String: [String]] = [:]
    ) {
        self.providerInstanceID = providerInstanceID
        self.driverKind = driverKind
        self.harnessID = harnessID
        self.agentID = agentID
        self.model = model
        self.options = options
    }

    enum CodingKeys: String, CodingKey {
        case providerInstanceID = "provider_instance_id"
        case driverKind = "driver_kind"
        case harnessID = "harness_id"
        case agentID = "agent_id"
        case model
        case options
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        providerInstanceID = c.lossy(String.self, .providerInstanceID)
        driverKind = c.lossy(String.self, .driverKind)
        harnessID = c.lossy(String.self, .harnessID)
        agentID = c.lossy(String.self, .agentID)
        model = try c.decode(String.self, forKey: .model)
        options = c.lossy([String: [String]].self, .options) ?? [:]
    }

    /// The provider instance (T3) or harness (Omnigent) this target runs on.
    public var runnerID: String { providerInstanceID ?? harnessID ?? driverKind ?? "unknown" }

    public var id: String { "\(runnerID)/\(model)" }

    /// The single effort-like option, e.g. `reasoningEffort`, `effort`, `thought_level`.
    public var effortOptionKey: String? { options.keys.sorted().first }

    public var effortLevels: [String] {
        guard let key = effortOptionKey else { return [] }
        return options[key] ?? []
    }
}

public struct HostCatalog: Codable, Sendable, Hashable {
    public var targets: [HostCatalogTarget]

    public init(targets: [HostCatalogTarget]) {
        self.targets = targets
    }

    /// Finds the catalog entry a binding or a harness name points at.
    public func target(runner: String?, model: String?) -> HostCatalogTarget? {
        targets.first { t in
            let runnerMatches = runner == nil
                || t.providerInstanceID == runner || t.harnessID == runner || t.driverKind == runner
            let modelMatches = model == nil || t.model == model
            return runnerMatches && modelMatches
        }
    }
}

/// A concrete target as the host should launch it.
public struct HostBinding: Codable, Sendable, Hashable {
    public var providerInstanceID: String?
    public var driverKind: String?
    public var harnessID: String?
    public var agentID: String?
    public var model: String?
    public var options: [String: String]?

    public init(
        providerInstanceID: String? = nil,
        driverKind: String? = nil,
        harnessID: String? = nil,
        agentID: String? = nil,
        model: String? = nil,
        options: [String: String]? = nil
    ) {
        self.providerInstanceID = providerInstanceID
        self.driverKind = driverKind
        self.harnessID = harnessID
        self.agentID = agentID
        self.model = model
        self.options = options
    }

    enum CodingKeys: String, CodingKey {
        case providerInstanceID = "provider_instance_id"
        case driverKind = "driver_kind"
        case harnessID = "harness_id"
        case agentID = "agent_id"
        case model
        case options
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        providerInstanceID = c.lossy(String.self, .providerInstanceID)
        driverKind = c.lossy(String.self, .driverKind)
        harnessID = c.lossy(String.self, .harnessID)
        agentID = c.lossy(String.self, .agentID)
        model = c.lossy(String.self, .model)
        // Router options may be bools or numbers; keep them as strings for the CLI.
        options = c.lossy([String: JSONValue].self, .options)?.compactMapValues { value -> String? in
            switch value {
            case .string(let s): return s
            case .bool(let b): return b ? "true" : "false"
            case .number: return value.display
            default: return nil
            }
        }
    }

    public var runnerID: String? { providerInstanceID ?? harnessID ?? driverKind }

    /// The effort value carried in `options`, whatever the option is called.
    public var effort: String? {
        guard let options, let key = options.keys.sorted().first else { return nil }
        return options[key]
    }

    /// Builds a binding for `target` at `effort`, shaped for `host`.
    public static func make(for target: HostCatalogTarget, effort: String?, host: HostID) -> HostBinding {
        var options: [String: String]?
        if let effort, let key = target.effortOptionKey { options = [key: effort] }
        switch host {
        case .t3Code:
            return HostBinding(
                providerInstanceID: target.providerInstanceID ?? target.harnessID,
                driverKind: target.driverKind,
                model: target.model,
                options: options
            )
        case .omnigent:
            return HostBinding(
                harnessID: target.harnessID ?? target.providerInstanceID,
                agentID: target.agentID,
                model: target.model,
                options: options
            )
        }
    }
}

// MARK: - POST /router/native/launch

public struct LaunchRequest: Codable, Sendable, Hashable {
    public var schemaVersion: String
    public var mode: LaunchMode
    public var idempotencyKey: String
    public var host: HostID
    public var stakes: Stakes
    public var prompt: String
    public var workspace: Workspace
    public var hostCatalog: HostCatalog

    public init(
        schemaVersion: String = "1",
        mode: LaunchMode,
        idempotencyKey: String,
        host: HostID,
        stakes: Stakes,
        prompt: String,
        workspace: Workspace,
        hostCatalog: HostCatalog
    ) {
        self.schemaVersion = schemaVersion
        self.mode = mode
        self.idempotencyKey = idempotencyKey
        self.host = host
        self.stakes = stakes
        self.prompt = prompt
        self.workspace = workspace
        self.hostCatalog = hostCatalog
    }

    enum CodingKeys: String, CodingKey {
        case schemaVersion = "schema_version"
        case mode
        case idempotencyKey = "idempotency_key"
        case host
        case stakes
        case prompt
        case workspace
        case hostCatalog = "host_catalog"
    }
}

public struct SelectedTarget: Codable, Sendable, Hashable {
    public var targetKey: String?
    public var harness: String?
    public var model: String?
    public var effort: String?
    public var hostBinding: HostBinding?

    public init(
        targetKey: String? = nil,
        harness: String? = nil,
        model: String? = nil,
        effort: String? = nil,
        hostBinding: HostBinding? = nil
    ) {
        self.targetKey = targetKey
        self.harness = harness
        self.model = model
        self.effort = effort
        self.hostBinding = hostBinding
    }

    enum CodingKeys: String, CodingKey {
        case targetKey = "target_key"
        case harness
        case model
        case effort
        case hostBinding = "host_binding"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        targetKey = c.lossy(String.self, .targetKey)
        harness = c.lossy(String.self, .harness)
        model = c.lossy(String.self, .model)
        effort = c.lossy(String.self, .effort)
        hostBinding = c.lossy(HostBinding.self, .hostBinding)
    }
}

public struct Explanation: Codable, Sendable, Hashable {
    public var rule: String?
    public var lane: String?
    public var summary: String?
    public var scores: [String: JSONValue]?
    public var quotaSteered: Bool?
    public var intendedTarget: String?

    public init(
        rule: String? = nil,
        lane: String? = nil,
        summary: String? = nil,
        scores: [String: JSONValue]? = nil,
        quotaSteered: Bool? = nil,
        intendedTarget: String? = nil
    ) {
        self.rule = rule
        self.lane = lane
        self.summary = summary
        self.scores = scores
        self.quotaSteered = quotaSteered
        self.intendedTarget = intendedTarget
    }

    enum CodingKeys: String, CodingKey {
        case rule
        case lane
        case summary
        case scores
        case quotaSteered = "quota_steered"
        case intendedTarget = "intended_target"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        rule = c.lossy(String.self, .rule)
        lane = c.lossy(String.self, .lane)
        summary = c.lossy(String.self, .summary)
        scores = c.lossy([String: JSONValue].self, .scores)
        quotaSteered = c.lossy(Bool.self, .quotaSteered)
        intendedTarget = c.lossy(String.self, .intendedTarget)
    }
}

public struct AdaptiveEffort: Codable, Sendable, Hashable {
    public var enabled: Bool?
    public var effortLadder: [String]?
    public var cacheSafePolicy: String?

    public init(enabled: Bool? = nil, effortLadder: [String]? = nil, cacheSafePolicy: String? = nil) {
        self.enabled = enabled
        self.effortLadder = effortLadder
        self.cacheSafePolicy = cacheSafePolicy
    }

    enum CodingKeys: String, CodingKey {
        case enabled
        case effortLadder = "effort_ladder"
        case cacheSafePolicy = "cache_safe_policy"
    }
}

public struct Alternative: Codable, Sendable, Hashable, Identifiable {
    public var targetKey: String
    public var effort: String?
    public var label: String?
    /// Not in the v1 contract; used when the router includes it.
    public var hostBinding: HostBinding?

    public init(targetKey: String, effort: String? = nil, label: String? = nil, hostBinding: HostBinding? = nil) {
        self.targetKey = targetKey
        self.effort = effort
        self.label = label
        self.hostBinding = hostBinding
    }

    public var id: String { "\(targetKey)@\(effort ?? "-")" }

    enum CodingKeys: String, CodingKey {
        case targetKey = "target_key"
        case effort
        case label
        case hostBinding = "host_binding"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        targetKey = try c.decode(String.self, forKey: .targetKey)
        effort = c.lossy(String.self, .effort)
        label = c.lossy(String.self, .label)
        hostBinding = c.lossy(HostBinding.self, .hostBinding)
    }
}

/// How fast a subscription window is being spent relative to its reset.
public enum PaceLevel: Sendable, Hashable {
    case underPace, onPace, hot, unknown

    public init(_ raw: String?) {
        switch raw?.lowercased() {
        case "under_pace", "under", "cool": self = .underPace
        case "on_pace", "on", "ok": self = .onPace
        case "hot", "over_pace", "over", "critical": self = .hot
        default: self = .unknown
        }
    }

    public var label: String {
        switch self {
        case .underPace: return "under pace"
        case .onPace: return "on pace"
        case .hot: return "hot"
        case .unknown: return "no data"
        }
    }
}

public struct QuotaEntry: Codable, Sendable, Hashable, Identifiable {
    public var id: String
    public var label: String?
    public var pctUsed: Double?
    public var pace: String?
    public var resetsInSec: Int?
    public var picked: Bool?
    public var enabled: Bool?
    public var status: String?

    public init(
        id: String,
        label: String? = nil,
        pctUsed: Double? = nil,
        pace: String? = nil,
        resetsInSec: Int? = nil,
        picked: Bool? = nil,
        enabled: Bool? = nil,
        status: String? = nil
    ) {
        self.id = id
        self.label = label
        self.pctUsed = pctUsed
        self.pace = pace
        self.resetsInSec = resetsInSec
        self.picked = picked
        self.enabled = enabled
        self.status = status
    }

    enum CodingKeys: String, CodingKey {
        case id
        case label
        case pctUsed = "pct_used"
        case pace
        case resetsInSec = "resets_in_sec"
        case picked
        case enabled
        case status
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(String.self, forKey: .id)
        label = c.lossy(String.self, .label)
        pctUsed = c.lossy(Double.self, .pctUsed)
        pace = c.lossy(String.self, .pace)
        resetsInSec = c.lossy(Double.self, .resetsInSec).map { Int($0) }
        picked = c.lossy(Bool.self, .picked)
        enabled = c.lossy(Bool.self, .enabled)
        status = c.lossy(String.self, .status)
    }

    public var paceLevel: PaceLevel { PaceLevel(pace) }
    public var displayLabel: String { label ?? id }
}

public struct LaunchResponse: Codable, Sendable, Hashable {
    public var decisionID: String
    public var cacheHit: Bool?
    public var latencyMs: Int?
    public var selected: SelectedTarget
    public var explanation: Explanation?
    public var adaptiveEffort: AdaptiveEffort?
    public var alternatives: [Alternative]
    public var quotaSnapshot: [QuotaEntry]
    /// `manual` when no qualified target fits (launch with the host picker), `qualified` on a Jev fallback.
    public var fallback: String?

    public init(
        decisionID: String,
        cacheHit: Bool? = nil,
        latencyMs: Int? = nil,
        selected: SelectedTarget,
        explanation: Explanation? = nil,
        adaptiveEffort: AdaptiveEffort? = nil,
        alternatives: [Alternative] = [],
        quotaSnapshot: [QuotaEntry] = [],
        fallback: String? = nil
    ) {
        self.fallback = fallback
        self.decisionID = decisionID
        self.cacheHit = cacheHit
        self.latencyMs = latencyMs
        self.selected = selected
        self.explanation = explanation
        self.adaptiveEffort = adaptiveEffort
        self.alternatives = alternatives
        self.quotaSnapshot = quotaSnapshot
    }

    enum CodingKeys: String, CodingKey {
        case decisionID = "decision_id"
        case cacheHit = "cache_hit"
        case latencyMs = "latency_ms"
        case selected
        case explanation
        case adaptiveEffort = "adaptive_effort"
        case alternatives
        case quotaSnapshot = "quota_snapshot"
        case fallback
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        fallback = c.lossy(String.self, .fallback)
        decisionID = try c.decode(String.self, forKey: .decisionID)
        cacheHit = c.lossy(Bool.self, .cacheHit)
        latencyMs = c.lossy(Double.self, .latencyMs).map { Int($0) }
        selected = try c.decode(SelectedTarget.self, forKey: .selected)
        explanation = c.lossy(Explanation.self, .explanation)
        adaptiveEffort = c.lossy(AdaptiveEffort.self, .adaptiveEffort)
        alternatives = c.lossyArray(Alternative.self, .alternatives)
        quotaSnapshot = c.lossyArray(QuotaEntry.self, .quotaSnapshot)
    }
}

// MARK: - POST /router/native/receipt

public struct OverrideInfo: Codable, Sendable, Hashable {
    public var overridden: Bool
    public var reason: String?

    public init(overridden: Bool, reason: String? = nil) {
        self.overridden = overridden
        self.reason = reason
    }

    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(overridden, forKey: .overridden)
        try c.encode(reason, forKey: .reason)  // explicit null, as in §4.2
    }

    enum CodingKeys: String, CodingKey { case overridden, reason }
}

public struct ReceiptRequest: Codable, Sendable, Hashable {
    public var decisionID: String
    public var status: ReceiptStatus
    public var host: HostID
    public var hostThreadID: String?
    public var observedBinding: HostBinding?
    public var override: OverrideInfo
    public var launchLatencyMs: Int?
    /// Not in §4.2; the router accepts it and returns it as `focus_url` in status.
    public var focusHandle: String?

    public init(
        decisionID: String,
        status: ReceiptStatus,
        host: HostID,
        hostThreadID: String?,
        observedBinding: HostBinding?,
        override: OverrideInfo,
        launchLatencyMs: Int?,
        focusHandle: String? = nil
    ) {
        self.focusHandle = focusHandle
        self.decisionID = decisionID
        self.status = status
        self.host = host
        self.hostThreadID = hostThreadID
        self.observedBinding = observedBinding
        self.override = override
        self.launchLatencyMs = launchLatencyMs
    }

    enum CodingKeys: String, CodingKey {
        case decisionID = "decision_id"
        case status
        case host
        case hostThreadID = "host_thread_id"
        case observedBinding = "observed_binding"
        case override
        case launchLatencyMs = "launch_latency_ms"
        case focusHandle = "focus_handle"
    }

    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(decisionID, forKey: .decisionID)
        try c.encode(status, forKey: .status)
        try c.encode(host, forKey: .host)
        try c.encode(hostThreadID, forKey: .hostThreadID)
        try c.encode(observedBinding, forKey: .observedBinding)
        try c.encode(override, forKey: .override)
        try c.encode(launchLatencyMs, forKey: .launchLatencyMs)
        try c.encodeIfPresent(focusHandle, forKey: .focusHandle)
    }
}

// MARK: - POST /router/native/escalate

public struct EscalateRequest: Codable, Sendable, Hashable {
    public var decisionID: String
    public var host: HostID
    public var hostThreadID: String
    public var hostCatalog: HostCatalog
    public var note: String?

    public init(decisionID: String, host: HostID, hostThreadID: String, hostCatalog: HostCatalog, note: String? = nil) {
        self.decisionID = decisionID
        self.host = host
        self.hostThreadID = hostThreadID
        self.hostCatalog = hostCatalog
        self.note = note
    }

    enum CodingKeys: String, CodingKey {
        case decisionID = "decision_id"
        case host
        case hostThreadID = "host_thread_id"
        case hostCatalog = "host_catalog"
        case note
    }
}

public struct EscalateResponse: Codable, Sendable, Hashable {
    public var escalationDecisionID: String
    public var targetBinding: HostBinding?
    public var handoffPromptTemplate: String?

    public init(escalationDecisionID: String, targetBinding: HostBinding? = nil, handoffPromptTemplate: String? = nil) {
        self.escalationDecisionID = escalationDecisionID
        self.targetBinding = targetBinding
        self.handoffPromptTemplate = handoffPromptTemplate
    }

    enum CodingKeys: String, CodingKey {
        case escalationDecisionID = "escalation_decision_id"
        case targetBinding = "target_binding"
        case handoffPromptTemplate = "handoff_prompt_template"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        escalationDecisionID = try c.decode(String.self, forKey: .escalationDecisionID)
        targetBinding = c.lossy(HostBinding.self, .targetBinding)
        handoffPromptTemplate = c.lossy(String.self, .handoffPromptTemplate)
    }
}

// MARK: - POST /router/native/feedback

public struct FeedbackRequest: Codable, Sendable, Hashable {
    public var decisionID: String
    public var verdict: Verdict
    public var note: String?

    public init(decisionID: String, verdict: Verdict, note: String? = nil) {
        self.decisionID = decisionID
        self.verdict = verdict
        self.note = note
    }

    enum CodingKeys: String, CodingKey {
        case decisionID = "decision_id"
        case verdict
        case note
    }
}

// MARK: - GET /router/native/status

/// One recently routed native thread. §4.5 lists the content but not field names, so
/// every field except `decision_id` is optional and accepts common spellings.
public struct RecentDecision: Codable, Sendable, Hashable, Identifiable {
    public var decisionID: String
    public var createdAt: Date?
    public var title: String?
    public var promptPreview: String?
    public var host: String?
    public var hostThreadID: String?
    public var stakes: String?
    public var targetKey: String?
    public var harness: String?
    public var model: String?
    public var effort: String?
    public var launchStatus: String?
    public var feedback: String?
    public var overridden: Bool?
    public var focusURL: String?
    public var workspacePath: String?
    public var workspaceTarget: Workspace?

    public var id: String { decisionID }

    public init(
        decisionID: String,
        createdAt: Date? = nil,
        title: String? = nil,
        promptPreview: String? = nil,
        host: String? = nil,
        hostThreadID: String? = nil,
        stakes: String? = nil,
        targetKey: String? = nil,
        harness: String? = nil,
        model: String? = nil,
        effort: String? = nil,
        launchStatus: String? = nil,
        feedback: String? = nil,
        overridden: Bool? = nil,
        focusURL: String? = nil,
        workspacePath: String? = nil,
        workspaceTarget: Workspace? = nil
    ) {
        self.decisionID = decisionID
        self.createdAt = createdAt
        self.title = title
        self.promptPreview = promptPreview
        self.host = host
        self.hostThreadID = hostThreadID
        self.stakes = stakes
        self.targetKey = targetKey
        self.harness = harness
        self.model = model
        self.effort = effort
        self.launchStatus = launchStatus
        self.feedback = feedback
        self.overridden = overridden
        self.focusURL = focusURL
        self.workspacePath = workspacePath
        self.workspaceTarget = workspaceTarget
    }

    enum CodingKeys: String, CodingKey {
        case decisionID = "decision_id"
        case createdAt = "created_at"
        case title
        case promptPreview = "prompt_preview"
        case host
        case hostThreadID = "host_thread_id"
        case stakes
        case targetKey = "target_key"
        case harness
        case model
        case effort
        case launchStatus = "launch_status"
        case feedback
        case verdict
        case overridden
        case focusURL = "focus_url"
        case deepLink = "deep_link"
        case workspacePath = "workspace_path"
        case workspaceTarget = "workspace_target"
        case workspaceHint = "workspace_hint"
        case requestedTarget = "requested_target"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        decisionID = try c.decode(String.self, forKey: .decisionID)
        if let seconds = c.lossy(Double.self, .createdAt) {
            createdAt = Date(timeIntervalSince1970: seconds)
        } else if let iso = c.lossy(String.self, .createdAt) {
            createdAt = ISO8601DateFormatter.flexible(iso)
        }
        title = c.lossy(String.self, .title)
        promptPreview = c.lossy(String.self, .promptPreview)
        host = c.lossy(String.self, .host)
        hostThreadID = c.lossy(String.self, .hostThreadID)
        stakes = c.lossy(String.self, .stakes)
        // `requested_target` may arrive as the stored JSON object (target_key, harness, model, effort).
        let requested = c.lossy([String: JSONValue].self, .requestedTarget)
        func fromRequested(_ key: String) -> String? {
            if case .string(let s)? = requested?[key] { return s }
            return nil
        }
        targetKey = c.lossy(String.self, .targetKey) ?? fromRequested("target_key")
        harness = c.lossy(String.self, .harness) ?? fromRequested("harness")
        model = c.lossy(String.self, .model) ?? fromRequested("model")
        effort = c.lossy(String.self, .effort) ?? fromRequested("effort")
        launchStatus = c.lossy(String.self, .launchStatus)
        feedback = c.lossy(String.self, .feedback) ?? c.lossy(String.self, .verdict)
        overridden = c.lossy(Bool.self, .overridden) ?? c.lossy(Int.self, .overridden).map { $0 != 0 }
        focusURL = c.lossy(String.self, .focusURL) ?? c.lossy(String.self, .deepLink)
        workspacePath = c.lossy(String.self, .workspacePath) ?? c.lossy(String.self, .workspaceHint)
        workspaceTarget = c.lossy(Workspace.self, .workspaceTarget)
    }

    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(decisionID, forKey: .decisionID)
        try c.encodeIfPresent(createdAt?.timeIntervalSince1970, forKey: .createdAt)
        try c.encodeIfPresent(title, forKey: .title)
        try c.encodeIfPresent(promptPreview, forKey: .promptPreview)
        try c.encodeIfPresent(host, forKey: .host)
        try c.encodeIfPresent(hostThreadID, forKey: .hostThreadID)
        try c.encodeIfPresent(stakes, forKey: .stakes)
        try c.encodeIfPresent(targetKey, forKey: .targetKey)
        try c.encodeIfPresent(harness, forKey: .harness)
        try c.encodeIfPresent(model, forKey: .model)
        try c.encodeIfPresent(effort, forKey: .effort)
        try c.encodeIfPresent(launchStatus, forKey: .launchStatus)
        try c.encodeIfPresent(feedback, forKey: .feedback)
        try c.encodeIfPresent(overridden, forKey: .overridden)
        try c.encodeIfPresent(focusURL, forKey: .focusURL)
        try c.encodeIfPresent(workspacePath, forKey: .workspacePath)
        try c.encodeIfPresent(workspaceTarget, forKey: .workspaceTarget)
    }

    public var displayTitle: String {
        let text = title ?? promptPreview ?? decisionID
        return text.split(separator: "\n").first.map(String.init) ?? text
    }

    public var hostID: HostID? { host.flatMap(HostID.init(rawValue:)) }
}

/// A pending weekly passive-eval nudge (`eval_proposals` row).
public struct Proposal: Codable, Sendable, Hashable, Identifiable {
    public var proposalID: String
    public var headline: String
    public var evidence: JSONValue?
    public var previewURL: String?

    public var id: String { proposalID }

    public init(proposalID: String, headline: String, evidence: JSONValue? = nil, previewURL: String? = nil) {
        self.proposalID = proposalID
        self.headline = headline
        self.evidence = evidence
        self.previewURL = previewURL
    }

    enum CodingKeys: String, CodingKey {
        case proposalID = "proposal_id"
        case id
        case headline
        case evidence
        case evidenceCounts = "evidence_counts"
        case previewURL = "preview_url"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        guard let pid = c.lossy(String.self, .proposalID) ?? c.lossy(String.self, .id) else {
            throw DecodingError.keyNotFound(
                CodingKeys.proposalID,
                .init(codingPath: c.codingPath, debugDescription: "proposal_id or id required")
            )
        }
        proposalID = pid
        headline = c.lossy(String.self, .headline) ?? "Rule change ready to preview"
        evidence = c.lossy(JSONValue.self, .evidenceCounts) ?? c.lossy(JSONValue.self, .evidence)
        previewURL = c.lossy(String.self, .previewURL)
    }

    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(proposalID, forKey: .proposalID)
        try c.encode(headline, forKey: .headline)
        try c.encodeIfPresent(evidence, forKey: .evidence)
        try c.encodeIfPresent(previewURL, forKey: .previewURL)
    }

    /// The Rules Workbench link. Uses `preview_url` when the router sends one
    /// (absolute or relative), else `/dashboard#rules?proposal=<id>`.
    public func workbenchURL(base: URL) -> URL {
        if let previewURL, let url = URL(string: previewURL, relativeTo: base) {
            return url.absoluteURL
        }
        let encoded = proposalID.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? proposalID
        return URL(string: "/dashboard#rules?proposal=\(encoded)", relativeTo: base)!.absoluteURL
    }

    /// `12 overrides · 4 escalations` from an evidence-count object.
    public var evidenceSummary: String? {
        guard case .object(let counts)? = evidence else { return nil }
        let parts = counts.keys.sorted().compactMap { key -> String? in
            guard let n = counts[key]?.intValue, n > 0 else { return nil }
            return "\(n) \(key.replacingOccurrences(of: "_", with: " "))"
        }
        return parts.isEmpty ? nil : parts.joined(separator: " · ")
    }
}

public struct StatusResponse: Codable, Sendable, Hashable {
    public var quotaSnapshot: [QuotaEntry]
    public var recentDecisions: [RecentDecision]
    public var pendingProposals: [Proposal]

    public init(quotaSnapshot: [QuotaEntry] = [], recentDecisions: [RecentDecision] = [], pendingProposals: [Proposal] = []) {
        self.quotaSnapshot = quotaSnapshot
        self.recentDecisions = recentDecisions
        self.pendingProposals = pendingProposals
    }

    enum CodingKeys: String, CodingKey {
        case quotaSnapshot = "quota_snapshot"
        case recentDecisions = "recent_decisions"
        case pendingProposals = "pending_proposals"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        quotaSnapshot = c.lossyArray(QuotaEntry.self, .quotaSnapshot)
        recentDecisions = c.lossyArray(RecentDecision.self, .recentDecisions)
        pendingProposals = c.lossyArray(Proposal.self, .pendingProposals)
    }
}

extension ISO8601DateFormatter {
    static func flexible(_ text: String) -> Date? {
        let withFraction = ISO8601DateFormatter()
        withFraction.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let d = withFraction.date(from: text) { return d }
        return ISO8601DateFormatter().date(from: text)
    }
}
