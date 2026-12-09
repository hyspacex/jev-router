import Foundation
import Observation

/// Where the next thread runs.
public enum WorkspaceChoice: Sendable, Hashable {
    case project(ProjectRef)
    case chooseProject
    case scratch
    case newProject(name: String)

    public var label: String {
        switch self {
        case .project(let p): return p.name
        case .chooseProject: return "Choose project"
        case .scratch: return "Scratch"
        case .newProject(let name): return name.isEmpty ? "New project…" : name
        }
    }
}

/// A manual pick from `⌘E`.
public struct OverrideChoice: Sendable, Hashable, Identifiable {
    public var title: String
    public var subtitle: String?
    public var binding: HostBinding
    public var targetKey: String?
    public var isSuggested: Bool

    public var id: String {
        "\(binding.runnerID ?? "?")/\(binding.model ?? "?")@\(binding.effort ?? "-")"
    }
}

public enum PreviewState: Sendable, Equatable {
    case idle
    case loading
    case ready(LaunchResponse)
    case unavailable(String)

    public var response: LaunchResponse? {
        if case .ready(let r) = self { return r }
        return nil
    }
}

public enum RouterHealth: Sendable, Equatable {
    case unknown
    case online
    case unauthorized
    case offline(String)
}

public typealias T3InventoryRefresh = @Sendable (@escaping @Sendable (T3InventoryUpdate) async -> Void) async -> Void

/// Everything the store talks to, injected so tests run without network or processes.
public struct AppDependencies {
    public var client: RouterClient
    public var launchers: [HostID: any HostLauncher]
    public var opener: any URLOpener
    public var preferences: any KeyValueStore
    public var config: JevBarConfig
    public var refreshT3Inventory: T3InventoryRefresh
    /// Debounce sleep; tests pass one that returns at once.
    public var sleep: @Sendable (Duration) async throws -> Void
    public var newKey: @Sendable () -> String

    public init(
        client: RouterClient,
        launchers: [HostID: any HostLauncher],
        opener: any URLOpener,
        preferences: any KeyValueStore,
        config: JevBarConfig = .default,
        refreshT3Inventory: @escaping T3InventoryRefresh = { _ in },
        sleep: @escaping @Sendable (Duration) async throws -> Void = { try await Task.sleep(for: $0) },
        newKey: @escaping @Sendable () -> String = { "launch-\(UUID().uuidString.lowercased())" }
    ) {
        self.client = client
        self.launchers = launchers
        self.opener = opener
        self.preferences = preferences
        self.config = config
        self.refreshT3Inventory = refreshT3Inventory
        self.sleep = sleep
        self.newKey = newKey
    }
}

@MainActor
@Observable
public final class AppStore {
    public static let previewDebounce: Duration = .milliseconds(400)

    // MARK: Command bar state

    public var prompt: String = "" {
        didSet { if prompt != oldValue { draftChanged(debounce: true) } }
    }
    public private(set) var host: HostID = .t3Code
    public private(set) var workspace: WorkspaceChoice = .scratch
    public private(set) var t3EnvironmentID: String?
    /// The runtime mode every T3 Code thread starts in, escalations included.
    public private(set) var t3RuntimeMode: T3RuntimeMode = .default
    private var diskProjects: [ProjectRef] = []
    private var t3Inventory = T3Inventory()
    public private(set) var preview: PreviewState = .idle
    public var isPreviewOpen: Bool = false
    public private(set) var override: OverrideChoice?
    public private(set) var isLaunching = false
    /// Non-blocking message under the prompt (fail-open notices, launch errors).
    public private(set) var notice: String?
    /// Called after a successful launch so the app can hide the panel.
    public var onLaunched: (() -> Void)?

    // MARK: Menu bar state

    public private(set) var status = StatusResponse()
    public private(set) var health: RouterHealth = .unknown
    public private(set) var feedbackSent: [String: Verdict] = [:]
    public private(set) var lastStatusAt: Date?

    // MARK: Internals

    public private(set) var deps: AppDependencies
    private var draftKey: String
    private var previewTask: Task<Void, Never>?
    private var previewGeneration = 0
    private var pollTask: Task<Void, Never>?
    private var projectRefresh: (started: ContinuousClock.Instant, task: Task<Void, Never>)?
    private var projectScanPending = false
    private var selectedWorkspace = false

    public init(deps: AppDependencies) {
        self.deps = deps
        self.draftKey = deps.newKey()
        if let raw = deps.preferences.string(Keys.lastHost), let h = HostID(rawValue: raw) { host = h }
        t3EnvironmentID = deps.preferences.string(Keys.lastT3Environment)
        // A choice saved in settings wins over config.json.
        t3RuntimeMode = deps.preferences.string(Keys.t3RuntimeMode).flatMap(T3RuntimeMode.init(rawValue:))
            ?? deps.config.t3RuntimeMode ?? .default
        if let cached = deps.preferences.string(Keys.t3Inventory),
           let inventory = try? JSONDecoder().decode(T3Inventory.self, from: Data(cached.utf8)) {
            t3Inventory = inventory
            t3Inventory.setLinkedStatus("unavailable")
        }
        if host == .t3Code, t3EnvironmentID != nil {
            workspace = registeredProjects.first.map(WorkspaceChoice.project) ?? .chooseProject
        }
    }

    // MARK: Derived

    public var catalog: HostCatalog { deps.config.catalog(for: host) }

    public var allowsLocalWorkspaces: Bool { host != .t3Code || t3EnvironmentID == nil }

    public var registeredProjects: [ProjectRef] {
        guard host == .t3Code else { return [] }
        return t3Inventory.projects.filter { $0.environmentID == t3EnvironmentID }
    }

    public var otherFolders: [ProjectRef] {
        guard allowsLocalWorkspaces else { return [] }
        let registeredPaths = Set(registeredProjects.map(\.path))
        return diskProjects.filter { !registeredPaths.contains($0.path) }
    }

    public var projects: [ProjectRef] { registeredProjects + otherFolders }

    public var t3Machines: [T3Machine] { t3Inventory.machines }

    public var t3Machine: T3Machine? { t3Machines.first { $0.id == t3EnvironmentID } }

    public var projectPath: String? {
        switch workspace {
        case .project(let p): return p.path
        case .chooseProject: return nil
        case .scratch: return JevBarConfig.expand(deps.config.scratchPath)
        case .newProject(let name):
            let slug = ContextDetector.slug(name)
            guard !slug.isEmpty else { return nil }
            return (JevBarConfig.expand(deps.config.newProjectRoot) as NSString).appendingPathComponent(slug)
        }
    }

    public var canLaunch: Bool {
        guard !isLaunching, projectPath != nil, !prompt.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            return false
        }
        if host == .t3Code, t3EnvironmentID != nil {
            guard case .project(let project) = workspace, project.environmentID == t3EnvironmentID,
                  project.projectID != nil else { return false }
            return t3Machine?.canLaunch == true
        }
        return true
    }

    /// Quota bars: the freshest snapshot we have (preview beats status).
    public var quota: [QuotaEntry] {
        let fromPreview = preview.response?.quotaSnapshot ?? []
        return fromPreview.isEmpty ? status.quotaSnapshot : fromPreview
    }

    /// The binding the next launch will use, after any override.
    public var effectiveBinding: HostBinding? {
        if let override { return override.binding }
        guard let response = preview.response else { return nil }
        return binding(for: response.selected)
    }

    public var routerBaseURL: URL { deps.client.baseURL }

    // MARK: Setup

    public func loadProjects(windowTitle: String? = nil) async {
        let started = ContinuousClock.now
        if let projectRefresh, projectRefresh.started.duration(to: started) < .seconds(30) {
            await projectRefresh.task.value
            return
        }
        projectRefresh?.task.cancel()
        projectScanPending = true
        t3Inventory.setLinkedStatus("checking")
        let refreshInventory = deps.refreshT3Inventory
        let detector = ContextDetector(projectRoots: deps.config.projectRoots)
        let recent = recentProjects
        let task = Task { [weak self] in
            async let inventory: Void = refreshInventory { [weak store = self] update in
                await store?.applyInventoryUpdate(update, started: started)
            }
            let ranked = await Task.detached {
                ContextDetector.rank(detector.scan(), recent: recent, windowTitle: windowTitle)
                    .filter { !$0.isT3Placeholder }
            }.value
            self?.applyDiskProjects(ranked, started: started)
            await inventory
            self?.finishProjectRefresh(started: started)
        }
        projectRefresh = (started, task)
        await task.value
    }

    private func applyDiskProjects(_ ranked: [ProjectRef], started: ContinuousClock.Instant) {
        guard projectRefresh?.started == started else { return }
        diskProjects = ranked
        projectScanPending = false
        if allowsLocalWorkspaces { reconcileProjectSelection() }
    }

    private func applyInventoryUpdate(_ update: T3InventoryUpdate, started: ContinuousClock.Instant) {
        guard projectRefresh?.started == started else { return }
        t3Inventory.apply(update)
        if let data = try? JSONEncoder().encode(t3Inventory) {
            deps.preferences.set(String(decoding: data, as: UTF8.self), Keys.t3Inventory)
        }
        if case .projects(let machine, _) = update, host == .t3Code, machine.id == t3EnvironmentID {
            reconcileProjectSelection()
        }
    }

    private func finishProjectRefresh(started: ContinuousClock.Instant) {
        guard projectRefresh?.started == started else { return }
        projectRefresh = nil
        let machines = t3Machines.map { "\($0.label)=\($0.status)" }.joined(separator: ", ")
        t3Log.debug("T3 inventory: \(machines, privacy: .public); \(self.t3Inventory.projects.count) projects")
    }

    private func reconcileProjectSelection() {
        guard !isLaunching, !allowsLocalWorkspaces || !projectScanPending else { return }
        switch workspace {
        case .project(let current):
            if let updated = projects.first(where: { $0.id == current.id }) {
                updateWorkspace(.project(updated))
            } else if current.environmentID != nil, t3Machine?.isReachable == true {
                updateWorkspace(.chooseProject)
            }
        case .chooseProject, .scratch:
            if workspace == .scratch, selectedWorkspace { return }
            // Prefer the project the window title or recent use points at, on whichever machine is selected.
            let hint = diskProjects.first
            let candidates = projects
            let project = candidates.first { $0.path == hint?.path }
                ?? candidates.first { $0.name == hint?.name }
                ?? candidates.first
            if let project { selectWorkspace(.project(project)) }
        case .newProject:
            break
        }
    }

    public func selectWorkspace(_ choice: WorkspaceChoice) {
        guard !isLaunching else { return }
        selectedWorkspace = true
        if case .project(let project) = choice {
            if project.projectID != nil {
                host = .t3Code
            } else if let raw = deps.preferences.string(Keys.host(project.path)), let saved = HostID(rawValue: raw) {
                host = saved
            }
            if host == .t3Code { rememberT3Environment(project.environmentID) }
        } else if host == .t3Code, choice != .chooseProject {
            rememberT3Environment(nil)
        }
        updateWorkspace(choice)
    }

    public func selectT3Machine(_ environmentID: String?) {
        guard !isLaunching, host == .t3Code, t3EnvironmentID != environmentID,
              t3Machines.contains(where: { $0.id == environmentID }) else { return }
        rememberT3Environment(environmentID)
        updateWorkspace(projectOnT3Machine())
    }

    private func projectOnT3Machine() -> WorkspaceChoice {
        let candidates = projects
        if case .project(let current) = workspace {
            if let key = current.repositoryCanonicalKey, !key.isEmpty,
               let match = candidates.first(where: { $0.repositoryCanonicalKey == key }) {
                return .project(match)
            }
            if let match = candidates.first(where: { $0.name == current.name })
                ?? candidates.first(where: { $0.path == current.path }) {
                return .project(match)
            }
        }
        return candidates.first.map(WorkspaceChoice.project) ?? .chooseProject
    }

    private func rememberT3Environment(_ environmentID: String?) {
        t3EnvironmentID = environmentID
        deps.preferences.set(environmentID, Keys.lastT3Environment)
    }

    private func updateWorkspace(_ choice: WorkspaceChoice) {
        guard choice != workspace else { return }
        workspace = choice
        override = nil
        draftChanged(debounce: false)
    }

    /// `⌘N`: Project → New project → Scratch → back to the last project.
    public func cycleNewWorkspace() {
        guard allowsLocalWorkspaces else { return }
        switch workspace {
        case .project, .chooseProject: selectWorkspace(.newProject(name: ""))
        case .newProject: selectWorkspace(.scratch)
        case .scratch: selectWorkspace(projects.first.map(WorkspaceChoice.project) ?? .newProject(name: ""))
        }
    }

    public func setNewProjectName(_ name: String) {
        if !isLaunching, case .newProject = workspace { workspace = .newProject(name: name); resetDraftKey() }
    }

    public func setHost(_ newValue: HostID) {
        guard !isLaunching, newValue != host else { return }
        host = newValue
        override = nil
        deps.preferences.set(newValue.rawValue, Keys.lastHost)
        if case .project(let p) = workspace, p.environmentID == nil {
            deps.preferences.set(newValue.rawValue, Keys.host(p.path))
        }
        if host == .t3Code, t3EnvironmentID != nil {
            workspace = projectOnT3Machine()
        } else if case .project(let p) = workspace, p.environmentID != nil {
            workspace = (diskProjects.first { $0.path == p.path } ?? diskProjects.first).map(WorkspaceChoice.project) ?? .scratch
        } else if workspace == .chooseProject {
            workspace = diskProjects.first.map(WorkspaceChoice.project) ?? .scratch
        }
        draftChanged(debounce: false)
    }

    /// `Tab`: open the glass box now, or close it.
    public func togglePreview() {
        isPreviewOpen.toggle()
        if isPreviewOpen, preview == .idle || preview.response == nil {
            previewTask?.cancel()
            previewTask = Task { await self.refreshPreview() }
        }
    }

    public func resetDraft() {
        prompt = ""
        override = nil
        preview = .idle
        isPreviewOpen = false
        notice = nil
        previewTask?.cancel()
        resetDraftKey()
    }

    // MARK: Preview

    private func draftChanged(debounce: Bool) {
        resetDraftKey()
        previewTask?.cancel()
        guard projectPath != nil, !prompt.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            preview = .idle
            return
        }
        // Without a pause or an open drawer there is nothing to show yet.
        if !debounce && !isPreviewOpen && preview == .idle { return }
        let sleep = deps.sleep
        previewTask = Task {
            if debounce {
                do { try await sleep(Self.previewDebounce) } catch { return }
            }
            guard !Task.isCancelled else { return }
            await self.refreshPreview()
        }
    }

    /// Waits for the in-flight debounced preview (tests and `⌘R`).
    public func waitForPreview() async { await previewTask?.value }

    /// Asks the router what it would pick, without recording a decision.
    public func refreshPreview() async {
        guard let request = launchRequest(mode: .preview) else { return }
        previewGeneration += 1
        let generation = previewGeneration
        if preview.response == nil { preview = .loading }
        do {
            let response = try await deps.client.launch(request)
            guard generation == previewGeneration else { return }
            preview = .ready(response)
            isPreviewOpen = true
            health = .online
            mergeQuota(response.quotaSnapshot)
        } catch {
            guard generation == previewGeneration else { return }
            preview = .unavailable(Self.describe(error))
            noteHealth(error)
        }
    }

    // MARK: Override (⌘E)

    public var overrideChoices: [OverrideChoice] {
        var choices: [OverrideChoice] = []
        if let response = preview.response {
            for alt in response.alternatives {
                guard let b = binding(forTargetKey: alt.targetKey, effort: alt.effort, explicit: alt.hostBinding) else { continue }
                choices.append(OverrideChoice(
                    title: alt.label ?? alt.targetKey,
                    subtitle: Self.describe(b),
                    binding: b,
                    targetKey: alt.targetKey,
                    isSuggested: true
                ))
            }
        }
        for target in catalog.targets {
            let levels = target.effortLevels.isEmpty ? [nil] : target.effortLevels.map(Optional.some)
            for level in levels {
                let b = HostBinding.make(for: target, effort: level, host: host)
                if choices.contains(where: { $0.binding == b }) { continue }
                choices.append(OverrideChoice(title: Self.describe(b), subtitle: nil, binding: b, targetKey: nil, isSuggested: false))
            }
        }
        return choices
    }

    public func chooseOverride(_ choice: OverrideChoice?) {
        guard !isLaunching else { return }
        if let choice, let routed = preview.response.flatMap({ binding(for: $0.selected) }), routed == choice.binding {
            override = nil  // Picking the router's own choice is not an override.
        } else {
            override = choice
        }
    }

    // MARK: Launch (↵)

    /// Commit the decision, start the native thread, focus it, close the panel,
    /// then post the receipt. Router trouble never blocks the launch (§2 invariant 5).
    public func commit() async {
        guard canLaunch, let request = launchRequest(mode: .commit), let path = request.workspace.path else { return }
        isLaunching = true
        notice = nil
        defer { isLaunching = false }
        let started = ContinuousClock.now
        let launcher = deps.launchers[host]
        let launchPrompt = prompt

        var decision: LaunchResponse?
        do {
            decision = try await deps.client.launch(request)
            health = .online
        } catch {
            noteHealth(error)
            notice = "Router unavailable (\(Self.describe(error)))."
        }

        if decision?.fallback == "manual", override == nil {
            notice = "No qualified target for this task."
        }
        let routed = decision.flatMap { binding(for: $0.selected) }
        let chosen = override?.binding ?? routed
        let targetWorkspace = request.workspace
        let command = NativeLaunchCommand(
            host: request.host,
            prompt: launchPrompt,
            workspace: targetWorkspace,
            binding: chosen,
            idempotencyKey: request.idempotencyKey,
            projectTitle: projectTitle,
            runtimeMode: runtimeMode(for: request.host)
        )

        guard let launcher else {
            notice = "No launcher for \(host.label)."
            return
        }
        let result: LaunchResult
        do {
            result = try await launcher.launch(command)
        } catch {
            notice = Self.describe(error)
            if let decision {
                try? await deps.client.receipt(receipt(decision, status: .failed, result: nil, started: started))
            }
            return
        }

        if targetWorkspace.environmentID == nil { rememberProject(path) }
        if let decision {
            rememberDecisionWorkspace(decision.decisionID, workspace: targetWorkspace, path: result.projectPath ?? path)
        }
        let focusPath = targetWorkspace.environmentID == nil ? result.projectPath : nil
        Task { await launcher.focus(threadID: result.hostThreadID, focusURL: result.focusURL, projectPath: focusPath) }
        if chosen == nil, let reason = notice {
            let model = result.observedBinding?.model ?? "\(host.label)'s default model"
            notice = "\(reason) Launched with \(model)."
        }
        if let hostNotice = result.notice {
            notice = notice.map { "\($0) \(hostNotice)" } ?? hostNotice
        }
        // Build the receipt before resetDraft() clears the override.
        let launchedReceipt = decision.map { receipt($0, status: .launched, result: result, started: started) }
        let fallbackNotice = notice
        resetDraft()
        notice = fallbackNotice
        onLaunched?()

        if let launchedReceipt {
            try? await deps.client.receipt(launchedReceipt)
        }
        await refreshStatus()
    }

    // MARK: Menu bar

    public func startPolling() {
        pollTask?.cancel()
        let interval = Duration.seconds(max(5, deps.config.statusPollSeconds))
        pollTask = Task { [weak self] in
            while !Task.isCancelled {
                await self?.refreshStatus()
                try? await Task.sleep(for: interval)
            }
        }
    }

    public func stopPolling() { pollTask?.cancel() }

    public func refreshStatus() async {
        do {
            status = try await deps.client.status()
            health = .online
            lastStatusAt = Date()
            for d in status.recentDecisions {
                // A tap made in this session is newer than what the router last reported.
                if feedbackSent[d.decisionID] == nil, let raw = d.feedback, let v = Verdict(rawValue: raw) {
                    feedbackSent[d.decisionID] = v
                }
            }
        } catch {
            noteHealth(error)
        }
    }

    /// One-click `👍` / `↑ Too weak`. Optimistic; rolls back on failure.
    public func sendFeedback(_ decisionID: String, _ verdict: Verdict, note: String? = nil) async {
        let previous = feedbackSent[decisionID]
        feedbackSent[decisionID] = verdict
        do {
            try await deps.client.feedback(FeedbackRequest(decisionID: decisionID, verdict: verdict, note: note))
        } catch {
            feedbackSent[decisionID] = previous
            notice = "Feedback not sent: \(Self.describe(error))"
            noteHealth(error)
        }
    }

    public func focus(_ decision: RecentDecision) async {
        guard let host = decision.hostID, let launcher = deps.launchers[host] else {
            if let link = decision.focusURL, let url = URL(string: link) { _ = await deps.opener.open(url) }
            return
        }
        let workspace = workspace(for: decision)
        await launcher.focus(
            threadID: decision.hostThreadID,
            focusURL: decision.focusURL,
            projectPath: workspace.environmentID == nil ? workspace.path : nil
        )
    }

    /// `↑ Escalate`: ask the router for the next stronger qualified target, start it
    /// in the same project with the handoff prompt, and report the new thread.
    public func escalate(_ decision: RecentDecision, note: String? = nil) async {
        guard let host = decision.hostID, let threadID = decision.hostThreadID, let launcher = deps.launchers[host] else {
            notice = "This thread can't be escalated from JevBar."
            return
        }
        let workspace = workspace(for: decision)
        if host == .t3Code {
            let project = workspace.environmentID == nil ? workspace.path : workspace.projectID
            guard let project, !project.isEmpty else {
                notice = "Escalation failed: No project is known for this thread."
                return
            }
        }
        let started = ContinuousClock.now
        let esc: EscalateResponse
        do {
            esc = try await deps.client.escalate(EscalateRequest(
                decisionID: decision.decisionID, host: host, hostThreadID: threadID,
                hostCatalog: deps.config.catalog(for: host), note: note
            ))
        } catch {
            notice = "Escalation failed: \(Self.describe(error))"
            noteHealth(error)
            return
        }

        let prompt = esc.handoffPromptTemplate
            ?? "Continue the work from thread \(threadID). Re-read the workspace state before changing anything."
        let command = NativeLaunchCommand(
            host: host,
            prompt: prompt,
            workspace: workspace,
            binding: esc.targetBinding,
            idempotencyKey: esc.escalationDecisionID,
            runtimeMode: runtimeMode(for: host)
        )
        do {
            let result = try await launcher.launch(command)
            feedbackSent[decision.decisionID] = .tooWeak  // The router records this implicitly.
            if let hostNotice = result.notice { notice = hostNotice }
            rememberDecisionWorkspace(esc.escalationDecisionID, workspace: workspace, path: result.projectPath ?? workspace.path)
            let focusPath = workspace.environmentID == nil ? result.projectPath : nil
            await launcher.focus(threadID: result.hostThreadID, focusURL: result.focusURL, projectPath: focusPath)
            let ms = Self.milliseconds(since: started)
            try? await deps.client.receipt(ReceiptRequest(
                decisionID: esc.escalationDecisionID, status: .launched, host: host,
                hostThreadID: result.hostThreadID, observedBinding: result.observedBinding,
                override: OverrideInfo(overridden: false), launchLatencyMs: ms, focusHandle: result.focusURL
            ))
            await refreshStatus()
        } catch {
            notice = "Escalation failed: \(Self.describe(error))"
            let ms = Self.milliseconds(since: started)
            try? await deps.client.receipt(ReceiptRequest(
                decisionID: esc.escalationDecisionID, status: .failed, host: host,
                hostThreadID: nil, observedBinding: nil,
                override: OverrideInfo(overridden: false), launchLatencyMs: ms, focusHandle: nil
            ))
            await refreshStatus()
        }
    }

    public func openProposal(_ proposal: Proposal) async {
        _ = await deps.opener.open(proposal.workbenchURL(base: deps.client.baseURL))
    }

    public func openDashboard() async {
        _ = await deps.opener.open(deps.client.dashboardURL())
    }

    // MARK: Settings

    public func updateRouterURL(_ text: String) -> Bool {
        guard let url = URL(string: text.trimmingCharacters(in: .whitespacesAndNewlines)),
              let scheme = url.scheme, ["http", "https"].contains(scheme), url.host != nil
        else { return false }
        deps.client.baseURL = url
        deps.preferences.set(url.absoluteString, Keys.routerURL)
        health = .unknown
        return true
    }

    public func saveToken(_ token: String) throws {
        try deps.client.tokens.save(token)
        health = .unknown
    }

    public var tokenSource: TokenSource { deps.client.tokens.resolve().source }

    /// Saves the T3 runtime mode for later launches. It wins over `t3_runtime_mode` in config.json.
    public func setT3RuntimeMode(_ mode: T3RuntimeMode) {
        t3RuntimeMode = mode
        deps.preferences.set(mode.rawValue, Keys.t3RuntimeMode)
    }

    private func runtimeMode(for host: HostID) -> T3RuntimeMode? {
        host == .t3Code ? t3RuntimeMode : nil
    }

    // MARK: Helpers

    func launchRequest(mode: LaunchMode) -> LaunchRequest? {
        let text = prompt.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty, let path = projectPath else { return nil }
        return LaunchRequest(
            mode: mode,
            idempotencyKey: mode == .commit ? draftKey : "preview-\(draftKey)",
            host: host,
            prompt: text,
            workspace: workspaceDTO(path: path),
            hostCatalog: catalog
        )
    }

    private func workspaceDTO(path: String) -> Workspace {
        switch workspace {
        case .project(let p):
            return Workspace(kind: .project, projectID: host == .t3Code ? p.projectID : nil,
                             environmentID: host == .t3Code ? p.environmentID : nil,
                             path: path, strategy: .root)
        case .scratch:
            return Workspace(kind: .scratch, path: path, strategy: .root)
        case .newProject:
            return Workspace(kind: .newProject, path: path, strategy: .root)
        case .chooseProject:
            return Workspace(kind: .project, strategy: .root)
        }
    }

    private var projectTitle: String? {
        switch workspace {
        case .project, .chooseProject: return nil
        case .scratch: return "Scratch"
        case .newProject(let name): return name
        }
    }

    /// The router's `host_binding`, or one rebuilt from `harness`/`model`/`effort`.
    public func binding(for selected: SelectedTarget) -> HostBinding? {
        if let b = selected.hostBinding, b.model != nil { return b }
        if let key = selected.targetKey, let b = binding(forTargetKey: key, effort: selected.effort, explicit: nil) { return b }
        // An empty selection is the router's "use the host picker" answer, not a wildcard.
        guard selected.harness != nil || selected.model != nil,
              let target = catalog.target(runner: selected.harness, model: selected.model)
        else { return nil }
        return HostBinding.make(for: target, effort: selected.effort, host: host)
    }

    func binding(forTargetKey key: String, effort: String?, explicit: HostBinding?) -> HostBinding? {
        if let explicit, explicit.model != nil { return explicit }
        let runner = deps.config.targetKeys[key]
        let prefix = key.split(separator: "_").first.map { $0.lowercased() } ?? key.lowercased()
        let target = runner.flatMap { r in catalog.targets.first { $0.runnerID == r || $0.harnessID == r || $0.driverKind == r } }
            ?? catalog.targets.first { $0.runnerID.lowercased().hasPrefix(prefix) }
        return target.map { HostBinding.make(for: $0, effort: effort, host: host) }
    }

    private func receipt(_ decision: LaunchResponse, status: ReceiptStatus, result: LaunchResult?, started: ContinuousClock.Instant) -> ReceiptRequest {
        let reason = override.map { "Picked \($0.title) with ⌘E" }
        return ReceiptRequest(
            decisionID: decision.decisionID,
            status: status,
            host: host,
            hostThreadID: result?.hostThreadID,
            observedBinding: result?.observedBinding ?? override?.binding ?? binding(for: decision.selected),
            override: OverrideInfo(overridden: override != nil, reason: reason),
            launchLatencyMs: Self.milliseconds(since: started),
            focusHandle: result?.focusURL
        )
    }

    private func resetDraftKey() { draftKey = deps.newKey() }

    private func mergeQuota(_ entries: [QuotaEntry]) {
        guard !entries.isEmpty else { return }
        status.quotaSnapshot = entries
    }

    private var recentProjects: [String] {
        (deps.preferences.string(Keys.recentProjects) ?? "").split(separator: "\n").map(String.init)
    }

    private func rememberProject(_ path: String) {
        var recent = recentProjects.filter { $0 != path }
        recent.insert(path, at: 0)
        deps.preferences.set(recent.prefix(12).joined(separator: "\n"), Keys.recentProjects)
        deps.preferences.set(host.rawValue, Keys.host(path))
    }

    private func rememberDecisionWorkspace(_ decisionID: String, workspace: Workspace, path: String?) {
        if workspace.environmentID != nil, let data = try? JSONEncoder().encode(workspace) {
            deps.preferences.set(String(decoding: data, as: UTF8.self), Keys.decisionTarget(decisionID))
            return
        }
        guard let path, !path.isEmpty else { return }
        deps.preferences.set(path, Keys.decisionWorkspace(decisionID))
    }

    private func workspace(for decision: RecentDecision) -> Workspace {
        let saved = deps.preferences.string(Keys.decisionTarget(decision.decisionID)).flatMap {
            try? JSONDecoder().decode(Workspace.self, from: Data($0.utf8))
        }
        if var remote = saved ?? decision.workspaceTarget, remote.environmentID != nil {
            remote.kind = .project
            remote.strategy = .root
            remote.baseRef = nil
            return remote
        }
        let path = decision.workspacePath.flatMap { $0.isEmpty ? nil : $0 }
            ?? deps.preferences.string(Keys.decisionWorkspace(decision.decisionID))
        return Workspace(kind: .project, path: path, strategy: .root)
    }

    private func noteHealth(_ error: Error) {
        switch error as? RouterError {
        case .unauthorized?: health = .unauthorized
        case .transport(let m)?: health = .offline(m)
        default: break
        }
    }

    static func milliseconds(since start: ContinuousClock.Instant) -> Int {
        let d = ContinuousClock.now - start
        return Int(d.components.seconds * 1000 + d.components.attoseconds / 1_000_000_000_000_000)
    }

    public static func describe(_ binding: HostBinding) -> String {
        let runner = HarnessName.display(binding.runnerID)
        return [runner, binding.model, binding.effort].compactMap { $0 }.joined(separator: " · ")
    }

    static func describe(_ error: Error) -> String {
        (error as? LocalizedError)?.errorDescription ?? error.localizedDescription
    }

    enum Keys {
        static let lastHost = "lastHost"
        static let lastT3Environment = "lastT3Environment"
        static let t3Inventory = "t3Inventory"
        static let recentProjects = "recentProjects"
        static let routerURL = "routerURL"
        static let t3RuntimeMode = "t3RuntimeMode"
        static func host(_ path: String) -> String { "host:\(path)" }
        static func decisionWorkspace(_ decisionID: String) -> String { "workspace:\(decisionID)" }
        static func decisionTarget(_ decisionID: String) -> String { "workspaceTarget:\(decisionID)" }
    }

    public static func savedRouterURL(_ prefs: any KeyValueStore) -> URL? {
        prefs.string(Keys.routerURL).flatMap(URL.init(string:))
    }
}

public enum TargetName {
    /// router.yaml target keys for people: `claude_opus` → `Claude Opus`.
    public static func display(_ key: String?) -> String? {
        guard let key, !key.isEmpty else { return nil }
        return key.split(separator: "_").map { $0.prefix(1).uppercased() + $0.dropFirst() }.joined(separator: " ")
    }
}

public enum HarnessName {
    /// `codex` → `Codex`, `claudeAgent`/`claude-code` → `Claude`.
    public static func display(_ id: String?) -> String? {
        guard let id else { return nil }
        let lower = id.lowercased()
        if lower.hasPrefix("codex") { return "Codex" }
        if lower.hasPrefix("antigravity") { return "Antigravity" }
        if lower.hasPrefix("claude") { return "Claude" }
        return id
    }
}
