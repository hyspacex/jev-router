import Foundation
import Testing
@testable import JevBarCore

/// A store wired to fakes. The router fake answers every native endpoint.
@MainActor
private final class Harness {
    let transport: FakeTransport
    let t3: FakeLauncher
    let omnigent: FakeLauncher
    let opener = RecordingOpener()
    let prefs: MemoryStore
    let store: AppStore
    let project = ProjectRef(name: "jev-router", path: "/Users/hy/Developer/jev-router", isGitRepo: true)
    var launchedCallbacks = 0

    init(
        router: @escaping @Sendable (HTTPRequest) throws -> HTTPResponse = Harness.defaultRouter,
        t3Result: (@Sendable (NativeLaunchCommand) throws -> LaunchResult)? = nil,
        config: JevBarConfig = .default,
        preferences: [String: String] = [:]
    ) {
        prefs = MemoryStore(preferences)
        transport = FakeTransport(handler: router)
        var t3 = FakeLauncher(host: .t3Code)
        if let t3Result { t3.result = t3Result }
        self.t3 = t3
        omnigent = FakeLauncher(host: .omnigent)
        let counter = Locked(0)
        let deps = AppDependencies(
            client: RouterClient(transport: transport, tokens: TokenResolver(store: FakeSecrets(), environment: [:])),
            launchers: [.t3Code: t3, .omnigent: omnigent],
            opener: opener,
            preferences: prefs,
            config: config,
            sleep: { _ in },
            newKey: { counter.mutate { $0 += 1 }; return "launch-\(counter.get())" }
        )
        store = AppStore(deps: deps)
        store.selectWorkspace(.project(project))
        store.onLaunched = { [weak self] in self?.launchedCallbacks += 1 }
    }

    nonisolated static let defaultRouter: @Sendable (HTTPRequest) throws -> HTTPResponse = { request in
        switch request.url.path {
        case "/router/native/launch":
            return HTTPResponse(status: 200, body: Data(launchResponseJSON.utf8))
        case "/router/native/status":
            return json([
                "quota_snapshot": [["id": "codex", "pct_used": 40, "pace": "on_pace"]],
                "recent_decisions": [["decision_id": "old", "host": "t3_code", "host_thread_id": "t0", "feedback": "good",
                                      "workspace_path": "/Users/hy/Developer/jev-router"]],
                "pending_proposals": [["proposal_id": "prop_7", "headline": "h"]],
            ])
        case "/router/native/escalate":
            return json(["escalation_decision_id": "ndec_esc", "handoff_prompt_template": "Pick up from t0",
                         "target_binding": ["provider_instance_id": "claudeAgent", "model": "claude-opus-5-5", "options": ["effort": "high"]]])
        default:
            return json([:])
        }
    }

    func bodies(_ path: String) -> [[String: Any]] { transport.bodies(path: "/router/native/\(path)") }

    func typeAndPause(_ text: String) async {
        store.prompt = text
        await store.waitForPreview()
    }
}

@Suite("AppStore flows")
@MainActor
struct AppStoreTests {
    @Test func pausingTypingRequestsAPreviewAndOpensTheGlassBox() async throws {
        let h = Harness()
        await h.typeAndPause("Fix the flaky OAuth refresh race")
        let previews = h.bodies("launch")
        #expect(previews.count == 1)
        #expect(previews[0]["mode"] as? String == "preview")
        #expect(!previews[0].keys.contains("stakes"))
        #expect(previews[0]["host"] as? String == "t3_code")
        #expect((previews[0]["idempotency_key"] as? String)?.hasPrefix("preview-") == true)
        #expect((previews[0]["workspace"] as? [String: Any])?["strategy"] as? String == "root")
        #expect(((previews[0]["host_catalog"] as? [String: Any])?["targets"] as? [Any])?.count == 6)
        #expect(h.store.isPreviewOpen)
        #expect(h.store.preview.response?.decisionID == "ndec_019b2e")
        #expect(h.store.effectiveBinding?.options?["reasoningEffort"] == "high")
        #expect(h.store.quota.count == 3)
    }

    @Test func blankPromptNeverCallsTheRouter() async {
        let h = Harness()
        await h.typeAndPause("   ")
        #expect(h.bodies("launch").isEmpty)
        #expect(h.store.preview == .idle)
    }

    @Test func enterCommitsLaunchesReceiptsAndCloses() async throws {
        let h = Harness()
        await h.typeAndPause("Fix the flaky OAuth refresh race")
        await h.store.commit()

        let commits = h.bodies("launch").filter { $0["mode"] as? String == "commit" }
        #expect(commits.count == 1)
        let key = try #require(commits[0]["idempotency_key"] as? String)
        #expect(key.hasPrefix("launch-"))
        #expect((commits[0]["workspace"] as? [String: Any])?["strategy"] as? String == "root")
        #expect((commits[0]["workspace"] as? [String: Any])?["base_ref"] == nil)

        let launched = h.t3.commands.get()
        #expect(launched.count == 1)
        #expect(launched[0].binding?.providerInstanceID == "codex")
        #expect(launched[0].binding?.options?["reasoningEffort"] == "high")
        #expect(launched[0].workspace.strategy == .root)
        #expect(launched[0].workspace.baseRef == nil)
        #expect(launched[0].idempotencyKey == key)

        let receipts = h.bodies("receipt")
        #expect(receipts.count == 1)
        #expect(receipts[0]["decision_id"] as? String == "ndec_019b2e")
        #expect(receipts[0]["status"] as? String == "launched")
        #expect(receipts[0]["host"] as? String == "t3_code")
        #expect(receipts[0]["host_thread_id"] as? String == "thread-1")
        #expect((receipts[0]["override"] as? [String: Any])?["overridden"] as? Bool == false)
        #expect(receipts[0]["launch_latency_ms"] is Int)
        #expect(receipts[0]["focus_handle"] as? String == "https://t3.example/thread-1")

        #expect(h.launchedCallbacks == 1)
        #expect(h.store.prompt.isEmpty)
        #expect(!h.store.isPreviewOpen)
        #expect(h.prefs.string("recentProjects") == "/Users/hy/Developer/jev-router")
    }

    @Test func launchWithoutPausingStillRoutes() async {
        let h = Harness()
        h.store.prompt = "commit and open a draft PR"
        await h.store.commit()
        #expect(h.bodies("launch").contains { $0["mode"] as? String == "commit" })
        #expect(h.t3.commands.get().first?.binding?.model == "gpt-6.2-sol")
    }

    @Test func overrideFromAlternativesIsReported() async throws {
        let h = Harness()
        await h.typeAndPause("Design the escalation flow")
        let choices = h.store.overrideChoices
        let stronger = try #require(choices.first { $0.isSuggested && $0.targetKey == "claude_opus" })
        #expect(stronger.binding == HostBinding(providerInstanceID: "claudeAgent", driverKind: "claudeAgent",
                                                model: "claude-opus-5-5", options: ["effort": "high"]))
        // Raw catalog targets follow, one per effort level, without duplicating the suggestion.
        let raw = choices.filter { !$0.isSuggested }.count
        #expect(raw == 20)  // 4 + 3 + 4 + 4 + 3 + 4 effort levels, minus the 2 suggestions

        h.store.chooseOverride(stronger)
        await h.store.commit()
        #expect(h.t3.commands.get()[0].binding?.providerInstanceID == "claudeAgent")
        let receipt = try #require(h.bodies("receipt").first)
        let override = try #require(receipt["override"] as? [String: Any])
        #expect(override["overridden"] as? Bool == true)
        #expect((override["reason"] as? String)?.contains("Stronger (Careful)") == true)
        #expect((receipt["observed_binding"] as? [String: Any])?["provider_instance_id"] as? String == "claudeAgent")
    }

    @Test func pickingTheRoutersOwnChoiceIsNotAnOverride() async {
        let h = Harness()
        await h.typeAndPause("x")
        let same = h.store.overrideChoices.first { $0.binding == h.store.effectiveBinding }
        h.store.chooseOverride(same)
        #expect(h.store.override == nil)
    }

    @Test func routerDownFailsOpenToHostDefault() async {
        struct Down: Error {}
        let h = Harness(router: { _ in throw Down() })
        h.store.prompt = "anything"
        await h.store.commit()
        let launched = h.t3.commands.get()
        #expect(launched.count == 1)
        #expect(launched[0].binding == nil)
        #expect(h.bodies("receipt").isEmpty)
        #expect(h.store.notice?.contains("default model") == true)
        #expect(h.launchedCallbacks == 1)
        if case .offline = h.store.health {} else { Issue.record("expected offline health, got \(h.store.health)") }
    }

    @Test func manualFallbackLaunchesWithHostDefault() async {
        let h = Harness(router: { request in
            request.url.path == "/router/native/launch"
                ? json(["decision_id": "ndec_m", "selected": [:], "fallback": "manual", "alternatives": [], "quota_snapshot": []])
                : json([:])
        })
        h.store.prompt = "anything"
        await h.store.commit()
        #expect(h.t3.commands.get()[0].binding == nil)
        #expect(h.store.notice?.contains("No qualified target") == true)
        #expect(h.bodies("receipt").first?["decision_id"] as? String == "ndec_m")
    }

    @Test func hostFailureKeepsDraftAndRetriesWithTheSameKey() async {
        let fail = Locked(true)
        let h = Harness(t3Result: { cmd in
            if fail.get() { throw LaunchError.failed("t3 thread start failed: server not running") }
            return LaunchResult(hostThreadID: "t5", observedBinding: cmd.binding, projectPath: cmd.workspace.path)
        })
        h.store.prompt = "Fix it"
        await h.store.commit()
        #expect(h.store.prompt == "Fix it")
        #expect(h.launchedCallbacks == 0)
        #expect(h.store.notice?.contains("server not running") == true)
        #expect(h.bodies("receipt").map { $0["status"] as? String } == ["failed"])

        fail.mutate { $0 = false }
        await h.store.commit()
        let keys = h.bodies("launch").filter { $0["mode"] as? String == "commit" }.map { $0["idempotency_key"] as? String }
        #expect(keys.count == 2)
        #expect(keys[0] == keys[1])
        #expect(h.t3.commands.get().map(\.idempotencyKey) == [keys[0]!, keys[0]!])
        #expect(h.bodies("receipt").map { $0["status"] as? String } == ["failed", "launched"])
        #expect(h.launchedCallbacks == 1)
    }

    @Test func editingThePromptStartsANewDecision() async {
        let h = Harness()
        h.store.prompt = "one"
        let first = h.store.launchRequest(mode: .commit)?.idempotencyKey
        h.store.prompt = "two"
        #expect(h.store.launchRequest(mode: .commit)?.idempotencyKey != first)
    }

    @Test func hostChoiceIsStickyPerProject() async {
        let h = Harness()
        h.store.setHost(.omnigent)
        h.store.prompt = "go"
        await h.store.commit()
        #expect(h.omnigent.commands.get().count == 1)
        #expect(h.t3.commands.get().isEmpty)
        #expect(h.bodies("launch").last?["host"] as? String == "omnigent")
        #expect(h.prefs.string("host:/Users/hy/Developer/jev-router") == "omnigent")
        h.store.selectWorkspace(.scratch)
        h.store.selectWorkspace(.project(h.project))
        #expect(h.store.host == .omnigent)
    }

    @Test func scratchAndNewProjectWorkspaces() async {
        let h = Harness()
        h.store.selectWorkspace(.scratch)
        h.store.prompt = "play with regex"
        await h.store.commit()
        let scratch = h.t3.commands.get()[0]
        #expect(scratch.workspace.kind == .scratch)
        #expect(scratch.workspace.strategy == .root)
        #expect(scratch.workspace.path?.hasSuffix("/Developer/Scratch") == true)

        h.store.selectWorkspace(.newProject(name: ""))
        h.store.prompt = "a todo app"
        #expect(!h.store.canLaunch)  // needs a name
        h.store.setNewProjectName("Todo App")
        #expect(h.store.canLaunch)
        await h.store.commit()
        let created = h.t3.commands.get()[1]
        #expect(created.workspace.kind == .newProject)
        #expect(created.workspace.path?.hasSuffix("/Developer/todo-app") == true)
        #expect(created.projectTitle == "Todo App")
    }

    @Test func statusFeedbackAndProposal() async throws {
        let h = Harness()
        await h.store.refreshStatus()
        #expect(h.store.health == .online)
        #expect(h.store.status.recentDecisions.count == 1)
        #expect(h.store.feedbackSent["old"] == .good)
        #expect(h.store.quota.map(\.pctUsed) == [40])
        #expect(Format.hotQuota(h.store.quota) == nil)

        await h.store.sendFeedback("old", .tooWeak)
        #expect(h.store.feedbackSent["old"] == .tooWeak)
        let fb = try #require(h.bodies("feedback").first)
        #expect(fb["decision_id"] as? String == "old")
        #expect(fb["verdict"] as? String == "too_weak")

        await h.store.openProposal(h.store.status.pendingProposals[0])
        #expect(h.opener.opened.get().map(\.absoluteString) == ["http://127.0.0.1:8318/dashboard#rules?proposal=prop_7"])

        await h.store.focus(h.store.status.recentDecisions[0])
        #expect(h.t3.focused.get() == ["t0"])
    }

    @Test func failedFeedbackRollsBack() async {
        let h = Harness(router: { request in
            request.url.path == "/router/native/feedback" ? json(["detail": "unknown decision"], status: 404) : try Harness.defaultRouter(request)
        })
        await h.store.sendFeedback("nope", .good)
        #expect(h.store.feedbackSent["nope"] == nil)
        #expect(h.store.notice?.contains("unknown decision") == true)
    }

    @Test func unauthorizedShowsTokenNeeded() async {
        let h = Harness(router: { _ in json(["detail": "x"], status: 401) })
        await h.store.refreshStatus()
        #expect(h.store.health == .unauthorized)
    }

    @Test func escalationLaunchesTheStrongerTargetAndReceiptsIt() async throws {
        let h = Harness()
        await h.store.refreshStatus()
        await h.store.escalate(h.store.status.recentDecisions[0], note: "stuck on flaky test")
        let esc = try #require(h.bodies("escalate").first)
        #expect(esc["decision_id"] as? String == "old")
        #expect(esc["host_thread_id"] as? String == "t0")
        #expect(esc["note"] as? String == "stuck on flaky test")
        let launched = try #require(h.t3.commands.get().first)
        #expect(launched.prompt == "Pick up from t0")
        #expect(launched.binding?.providerInstanceID == "claudeAgent")
        #expect(launched.workspace.path == "/Users/hy/Developer/jev-router")
        let receipt = try #require(h.bodies("receipt").first)
        #expect(receipt["decision_id"] as? String == "ndec_esc")
        #expect(h.store.feedbackSent["old"] == .tooWeak)
    }

    @Test func projectMenuShowsOnlyTheSelectedMachinesRealProjects() async throws {
        let h = Harness()
        let air = T3Machine(environmentId: "air", label: "MacBook Air", status: "reachable", access: "full-access")
        let mini = T3Machine(environmentId: "mini", label: "Mac mini", status: "reachable", access: "full-access")
        let root = FileManager.default.temporaryDirectory.appendingPathComponent("jevbar-projects-\(UUID())")
        defer { try? FileManager.default.removeItem(at: root) }
        for name in ["registered", "disk-only"] {
            try FileManager.default.createDirectory(at: root.appendingPathComponent("\(name)/.git"), withIntermediateDirectories: true)
        }
        let registered = ProjectRef(name: "Registered", path: root.appendingPathComponent("registered").path,
                                    isGitRepo: true, projectID: "local-registered")
        let remote = ProjectRef(name: "Air project", path: "/air/repo", isGitRepo: true, projectID: "air-repo", environmentID: "air")
        let secondRemote = ProjectRef(name: "Another Air project", path: "/air/another", isGitRepo: true,
                                      projectID: "air-another", environmentID: "air")
        let localPlaceholder = ProjectRef(name: "No project", path: "/local/other", isGitRepo: false, projectID: "local-placeholder")
        let airPlaceholder = ProjectRef(name: "Untitled", path: "/air/.t3/scratch/", isGitRepo: false,
                                        projectID: "air-placeholder", environmentID: "air")
        let miniPlaceholder = ProjectRef(name: "No project", path: "/mini/.t3/scratch", isGitRepo: false,
                                         projectID: "mini-placeholder", environmentID: "mini")
        var deps = h.store.deps
        deps.config.projectRoots = [root.path]
        deps.refreshT3Inventory = { publish in
            await publish(.linkedMachines([air, mini]))
            await publish(.projects(machine: .local, rows: [localPlaceholder, registered]))
            await publish(.projects(machine: air, rows: [airPlaceholder, remote, secondRemote]))
            await publish(.projects(machine: mini, rows: [miniPlaceholder]))
        }
        let store = AppStore(deps: deps)
        await store.loadProjects(windowTitle: registered.path)
        #expect(store.workspace == .project(registered))
        #expect(store.registeredProjects == [registered])
        #expect(store.projects.map(\.name) == ["Registered", "disk-only"])
        #expect(store.otherFolders.map(\.name) == ["disk-only"])
        #expect(store.allowsLocalWorkspaces)

        store.selectT3Machine("air")
        #expect(store.workspace == .project(remote))
        #expect(store.projects == [remote, secondRemote])
        #expect(store.otherFolders.isEmpty)
        #expect(!store.allowsLocalWorkspaces)
        store.cycleNewWorkspace()
        #expect(store.workspace == .project(remote))
        #expect(store.t3EnvironmentID == "air")

        store.selectT3Machine("mini")
        #expect(store.workspace == .chooseProject)
        #expect(store.projects.isEmpty)
        store.prompt = "Run a task"
        #expect(!store.canLaunch)
        #expect(store.launchRequest(mode: .commit) == nil)

        store.selectT3Machine(nil)
        #expect(store.workspace == .project(registered))

        store.selectT3Machine("air")
        let reopened = AppStore(deps: deps)
        await reopened.loadProjects(windowTitle: registered.path)
        #expect(reopened.t3EnvironmentID == "air")
        #expect(reopened.workspace == .project(remote))
    }

    @Test func cachedProjectsStayVisibleWhileRefreshPublishesLocalProjectsAndTheAirFails() async throws {
        let h = Harness()
        let suite = "JevBar-inventory-\(UUID())"
        let defaults = try #require(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let air = T3Machine(environmentId: "air", label: "MacBook Air", status: "reachable", access: "full-access")
        let remote = ProjectRef(name: "Air project", path: "/air/repo", isGitRepo: true,
                                projectID: "air-repo", environmentID: "air", repositoryCanonicalKey: "github.com/example/repo")
        let oldLocal = ProjectRef(name: "Old", path: "/local/old", isGitRepo: true, projectID: "old")
        let newLocal = ProjectRef(name: "New", path: "/local/new", isGitRepo: true, projectID: "new")
        var deps = h.store.deps
        deps.preferences = UserDefaultsStore(defaults)
        deps.config.projectRoots = []
        deps.refreshT3Inventory = { publish in
            await publish(.linkedMachines([air]))
            await publish(.projects(machine: air, rows: [remote]))
            await publish(.projects(machine: .local, rows: [oldLocal]))
        }
        let first = AppStore(deps: deps)
        await first.loadProjects()
        first.selectT3Machine("air")
        #expect(first.t3EnvironmentID == "air")

        let (localUpdates, localPublished) = AsyncStream<Void>.makeStream()
        let (remoteGate, finishRemote) = AsyncStream<Void>.makeStream()
        defer { finishRemote.finish() }
        let refreshes = Locked(0)
        deps.preferences = UserDefaultsStore(try #require(UserDefaults(suiteName: suite)))
        deps.refreshT3Inventory = { publish in
            refreshes.mutate { $0 += 1 }
            var checking = air
            checking.status = "checking"
            await publish(.linkedMachines([checking]))
            await publish(.projects(machine: .local, rows: [newLocal]))
            localPublished.finish()
            for await _ in remoteGate {}
            var unavailable = air
            unavailable.status = "unavailable"
            await publish(.projects(machine: unavailable, rows: nil))
        }
        let reopened = AppStore(deps: deps)
        reopened.prompt = "Run on the Air"
        #expect(reopened.t3EnvironmentID == "air")
        #expect(reopened.t3Machine?.label == air.label)
        #expect(reopened.t3Machine?.access == air.access)
        #expect(reopened.workspace == .project(remote))
        #expect(reopened.registeredProjects == [remote])
        #expect(!reopened.canLaunch)
        let refresh = Task { await reopened.loadProjects() }
        for await _ in localUpdates {}
        #expect(reopened.t3Machine?.isChecking == true)
        #expect(reopened.registeredProjects == [remote])
        #expect(!reopened.canLaunch)
        reopened.selectT3Machine(nil)
        #expect(reopened.registeredProjects == [newLocal])
        reopened.selectT3Machine("air")

        let release = Task { finishRemote.finish() }
        await reopened.loadProjects()
        await release.value
        await refresh.value
        #expect(refreshes.get() == 1)
        #expect(reopened.t3Machine?.status == "unavailable")
        #expect(reopened.t3EnvironmentID == "air")
        #expect(reopened.workspace == .project(remote))
        #expect(reopened.registeredProjects == [remote])
        #expect(!reopened.canLaunch)
        let restored = AppStore(deps: deps)
        #expect(restored.t3EnvironmentID == "air")
        #expect(restored.registeredProjects == [remote])
        restored.selectT3Machine(nil)
        #expect(restored.registeredProjects == [newLocal])
    }

    @Test func aFailedLinkListingKeepsKnownMachinesAndProjects() async throws {
        let h = Harness()
        let air = T3Machine(environmentId: "air", label: "MacBook Air", status: "reachable", access: "read-only")
        let project = ProjectRef(name: "Air project", path: "/air/repo", isGitRepo: true,
                                 projectID: "air-repo", environmentID: "air")
        var deps = h.store.deps
        deps.config.projectRoots = []
        deps.preferences.set("air", AppStore.Keys.lastT3Environment)
        let cache = T3Inventory(machines: [.local, air], projects: [project])
        deps.preferences.set(String(decoding: try JSONEncoder().encode(cache), as: UTF8.self), AppStore.Keys.t3Inventory)
        deps.refreshT3Inventory = { publish in
            await publish(.linkedMachines(nil))
            await publish(.projects(machine: .local, rows: []))
        }
        let store = AppStore(deps: deps)
        await store.loadProjects()
        #expect(store.t3Machines.map(\.id) == [nil, "air"])
        #expect(store.t3Machine?.status == "unavailable")
        #expect(store.t3Machine?.access == "read-only")
        #expect(store.workspace == .project(project))
    }

    @Test func machineSwitchMatchesRepositoryBeforeTitleAndPathAndEscalatesOnTheSameMachine() async throws {
        let h = Harness()
        let air = T3Machine(environmentId: "air", label: "MacBook Air", status: "reachable", access: "full-access")
        var remote = h.project
        remote.name = "Router on the Air"
        remote.path = "/air/checked-out-router"
        remote.repositoryCanonicalKey = "github.com/example/jev-router"
        remote.projectID = "mcp:remote"
        remote.environmentID = "air"
        let project = remote
        var deps = h.store.deps
        deps.config.projectRoots = []
        let local = ProjectRef(name: h.project.name, path: h.project.path, isGitRepo: true, projectID: "local",
                               repositoryCanonicalKey: project.repositoryCanonicalKey)
        let sameName = ProjectRef(name: local.name, path: "/air/another", isGitRepo: true,
                                  projectID: "same-name", environmentID: "air")
        let samePath = ProjectRef(name: "Another repo", path: local.path, isGitRepo: true,
                                  projectID: "same-path", environmentID: "air")
        deps.refreshT3Inventory = { publish in
            await publish(.linkedMachines([air]))
            await publish(.projects(machine: .local, rows: [local]))
            await publish(.projects(machine: air, rows: [samePath, sameName, project]))
        }
        let store = AppStore(deps: deps)
        await store.loadProjects()
        #expect(store.workspace == .project(local))
        store.selectT3Machine("air")
        #expect(store.workspace == .project(project))
        store.selectT3Machine(nil)
        #expect(store.workspace == .project(local))
        store.selectWorkspace(.project(project))
        #expect(store.t3EnvironmentID == "air")
        #expect(AppStore(deps: deps).t3EnvironmentID == "air")
        store.prompt = "Run on the Air"
        await store.commit()

        let command = try #require(h.t3.commands.get().first)
        #expect(command.workspace.projectID == "mcp:remote")
        #expect(command.workspace.environmentID == "air")
        #expect(command.workspace.strategy == .root)
        #expect(command.workspace.baseRef == nil)
        let request = try #require(h.bodies("launch").first { $0["mode"] as? String == "commit" })
        #expect((request["workspace"] as? [String: String])?["environment_id"] == "air")

        store.selectT3Machine(nil)
        let decision = RecentDecision(decisionID: "ndec_019b2e", host: "t3_code", hostThreadID: "thread-1",
                                      focusURL: "https://air.example/thread-1")
        await store.focus(decision)
        #expect(h.t3.focusedPaths.get().last == .some(nil))
        await store.escalate(decision)
        let escalation = try #require(h.t3.commands.get().last)
        #expect(escalation.workspace.environmentID == "air")
        #expect(escalation.workspace.projectID == "mcp:remote")
        #expect(escalation.workspace.strategy == .root)
        #expect(h.t3.focusedPaths.get().last == .some(nil))
    }

    @Test func escalationUsesRememberedWorkspaceWhenStatusOmitsPath() async throws {
        let h = Harness()
        h.store.prompt = "Initial task"
        await h.store.commit()
        let withoutPath = RecentDecision(
            decisionID: "ndec_1",
            createdAt: Date(),
            title: "Initial task",
            host: "t3_code",
            hostThreadID: "t_1",
            harness: "codex",
            model: "gpt-6.2-sol",
            effort: "medium",
            workspacePath: nil
        )
        await h.store.escalate(withoutPath, note: "need stronger")
        let escalated = try #require(h.t3.commands.get().last)
        #expect(escalated.workspace.path == "/Users/hy/Developer/jev-router")
    }

    @Test func failedEscalationPostsFailedReceipt() async throws {
        struct Boom: Error {}
        let h = Harness(t3Result: { _ in throw Boom() })
        await h.store.refreshStatus()
        await h.store.escalate(h.store.status.recentDecisions[0])
        let receipt = try #require(h.bodies("receipt").first)
        #expect(receipt["decision_id"] as? String == "ndec_esc")
        #expect(receipt["status"] as? String == "failed")
        #expect(h.store.notice?.contains("Escalation failed") == true)
    }

    @Test func t3ThreadsStartInFullAccessByDefault() async throws {
        let h = Harness()
        #expect(h.store.t3RuntimeMode == .fullAccess)
        h.store.prompt = "Fix the flaky OAuth refresh race"
        await h.store.commit()
        #expect(try #require(h.t3.commands.get().first).runtimeMode == .fullAccess)
    }

    @Test func savedRuntimeModeWinsOverConfig() async throws {
        var config = JevBarConfig.default
        config.t3RuntimeMode = .autoAcceptEdits
        #expect(Harness(config: config).store.t3RuntimeMode == .autoAcceptEdits)

        let h = Harness(config: config, preferences: ["t3RuntimeMode": "approval-required"])
        #expect(h.store.t3RuntimeMode == .supervised)
        h.store.setT3RuntimeMode(.auto)
        #expect(h.prefs.string("t3RuntimeMode") == "auto")
        h.store.prompt = "go"
        await h.store.commit()
        #expect(try #require(h.t3.commands.get().first).runtimeMode == .auto)

        // An unknown saved value falls back to config.
        #expect(Harness(config: config, preferences: ["t3RuntimeMode": "yolo"]).store.t3RuntimeMode == .autoAcceptEdits)
    }

    @Test func omnigentLaunchesCarryNoT3Mode() async {
        let h = Harness()
        h.store.setHost(.omnigent)
        h.store.prompt = "go"
        await h.store.commit()
        #expect(h.omnigent.commands.get().first?.runtimeMode == nil)
    }

    @Test func escalationCarriesTheRuntimeModeAndShowsTheLaunchNotice() async throws {
        let h = Harness(t3Result: { cmd in
            LaunchResult(hostThreadID: "t2", observedBinding: cmd.binding, projectPath: cmd.workspace.path,
                         notice: "Started in T3's default mode: T3 server not reachable over MCP.")
        }, preferences: ["t3RuntimeMode": "auto"])
        await h.store.refreshStatus()
        await h.store.escalate(h.store.status.recentDecisions[0])
        let launched = try #require(h.t3.commands.get().first)
        #expect(launched.runtimeMode == .auto)
        #expect(h.store.notice == "Started in T3's default mode: T3 server not reachable over MCP.")
    }

    @Test func aLaunchNoticeSurvivesTheDraftReset() async {
        let h = Harness(t3Result: { cmd in
            LaunchResult(hostThreadID: "t2", observedBinding: cmd.binding, projectPath: cmd.workspace.path,
                         notice: "T3 refused Full access, so the thread started in Auto mode.")
        })
        h.store.prompt = "go"
        await h.store.commit()
        #expect(h.launchedCallbacks == 1)
        #expect(h.store.notice == "T3 refused Full access, so the thread started in Auto mode.")
    }

    @Test func routerURLValidation() {
        let h = Harness()
        #expect(!h.store.updateRouterURL("not a url"))
        #expect(h.store.updateRouterURL("https://jev.example.com"))
        #expect(h.store.routerBaseURL.absoluteString == "https://jev.example.com")
        #expect(AppStore.savedRouterURL(h.prefs)?.absoluteString == "https://jev.example.com")
    }
}
