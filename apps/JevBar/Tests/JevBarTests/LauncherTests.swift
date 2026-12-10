import Foundation
import Testing
@testable import JevBarCore

private let codexHigh = HostBinding(providerInstanceID: "codex", driverKind: "codex", model: "gpt-6.2-sol",
                                    options: ["reasoningEffort": "high"])

private func command(
    _ kind: WorkspaceKind = .project,
    path: String = "/Users/hy/Developer/jev-router",
    strategy: WorkspaceStrategy? = .worktree,
    baseRef: String? = "origin/main",
    binding: HostBinding? = codexHigh,
    prompt: String = "Fix the flaky OAuth refresh race",
    branch: String? = nil,
    host: HostID = .t3Code
) -> NativeLaunchCommand {
    NativeLaunchCommand(host: host, prompt: prompt,
                        workspace: Workspace(kind: kind, path: path, strategy: strategy, baseRef: baseRef),
                        binding: binding, idempotencyKey: "launch-1", projectTitle: kind == .project ? nil : "Scratch", branch: branch)
}

/// A T3 server JevBar can't reach over MCP, so local launches use `t3 thread start`.
/// The home folder has no server-runtime.json, so nothing touches the network.
func offlineT3Service() -> T3CodeService {
    T3CodeService(executable: "/bin/t3", runner: FakeRunner(),
                  transport: FakeTransport { _ in throw URLError(.cannotConnectToHost) },
                  home: FileManager.default.temporaryDirectory.appending(path: "no-t3-\(UUID().uuidString)"))
}

@Suite("T3 Code launcher")
struct T3CodeLauncherTests {
    @Test func threadStartArgumentsMatchTheCLI() {
        let (args, stdin) = T3CodeLauncher.threadStartArguments(command(branch: "jev/oauth-race"))
        #expect(args == [
            "thread", "start",
            "--provider", "codex", "--model", "gpt-6.2-sol",
            "--option", "reasoningEffort=high",
            "--worktree", "origin/main", "--branch", "jev/oauth-race",
            "--generate-title", "--json",
            "--", "/Users/hy/Developer/jev-router", "-",
        ])
        #expect(stdin == "Fix the flaky OAuth refresh race")
    }

    @Test func everyOptionBecomesARepeatedFlagInStableOrder() {
        let binding = HostBinding(providerInstanceID: "claudeAgent", model: "claude-opus-5-5",
                                  options: ["effort": "high", "contextWindow": "1m", "fastMode": "true"])
        let (args, _) = T3CodeLauncher.threadStartArguments(command(strategy: .root, binding: binding))
        #expect(args == [
            "thread", "start", "--provider", "claudeAgent", "--model", "claude-opus-5-5",
            "--option", "contextWindow=1m", "--option", "effort=high", "--option", "fastMode=true",
            "--generate-title", "--json", "--", "/Users/hy/Developer/jev-router", "-",
        ])
    }

    @Test func failOpenLaunchOmitsModelFlags() {
        let (args, _) = T3CodeLauncher.threadStartArguments(command(baseRef: nil, binding: nil))
        #expect(!args.contains("--provider"))
        #expect(!args.contains("--option"))
        #expect(args.contains("--worktree"))
        #expect(args[args.firstIndex(of: "--worktree")! + 1] == "HEAD")
    }

    @Test func scratchNeverUsesAWorktree() {
        let (args, _) = T3CodeLauncher.threadStartArguments(command(.scratch, path: "/tmp/Scratch", strategy: .worktree))
        #expect(!args.contains("--worktree"))
    }

    @Test func promptAlwaysGoesThroughStdin() async throws {
        let (args, stdin) = T3CodeLauncher.threadStartArguments(command(prompt: "--help me refactor"))
        #expect(args.suffix(3) == ["--", "/Users/hy/Developer/jev-router", "-"])
        #expect(stdin == "--help me refactor")
        let runner = FakeRunner { _ in ProcessResult(exitCode: 0, stdout: #"{"threadId":"t"}"#) }
        _ = try await T3CodeLauncher(executable: "/bin/t3", runner: runner, service: offlineT3Service()).launch(command(prompt: "multi\nline"))
        #expect(runner.calls.get()[0].stdin == "multi\nline")
    }

    @Test func launchParsesThreadIDAndLink() async throws {
        let runner = FakeRunner { _ in
            ProcessResult(exitCode: 0, stdout: #"{"threadId":"68d0f5c9","projectId":"p1","link":"https://app.t3.codes/threads/x/68d0f5c9","providerInstanceId":"codex","model":"gpt-6.2-sol"}"#)
        }
        let launcher = T3CodeLauncher(executable: "/bin/t3", runner: runner, service: offlineT3Service())
        let result = try await launcher.launch(command())
        #expect(result.hostThreadID == "68d0f5c9")
        #expect(result.focusURL == "https://app.t3.codes/threads/x/68d0f5c9")
        #expect(result.observedBinding == codexHigh)
        #expect(result.projectPath == "/Users/hy/Developer/jev-router")
        let calls = runner.calls.get()
        #expect(calls.count == 1)
        #expect(calls[0].executable == "/bin/t3")
        #expect(calls[0].cwd == "/Users/hy/Developer/jev-router")
    }

    @Test func observedKeepsRequestedOptionsWhenHostOmitsThem() {
        let merged = T3CodeLauncher.observed(HostBinding(providerInstanceID: "codex", model: "gpt-6.2-sol"), requested: codexHigh)
        #expect(merged?.options == ["reasoningEffort": "high"])
        let drifted = T3CodeLauncher.observed(HostBinding(providerInstanceID: "antigravity", model: "gemini-4-neon"), requested: codexHigh)
        #expect(drifted?.options == nil)
        #expect(drifted?.providerInstanceID == "antigravity")
        #expect(T3CodeLauncher.observed(nil, requested: codexHigh) == codexHigh)
    }

    @Test func observedFallsBackToRequestedBinding() {
        #expect(T3CodeLauncher.parseThreadStart(#"{"thread":{"thread_id":"t9"}}"#).threadID == "t9")
        #expect(T3CodeLauncher.parseThreadStart(#"{"threadId":"t9"}"#).observed == nil)
        #expect(T3CodeLauncher.parseThreadStart("Started thread abc-123\n").threadID == "abc-123")
    }

    @Test(arguments: [
        "Project not found for path",
        "No T3 Code project matches '/Users/hy/Developer/jev-router'",
    ])
    func unknownProjectIsAddedThenRetriedOnce(missing: String) async throws {
        let attempts = Locked(0)
        let runner = FakeRunner { call in
            if call.arguments.starts(with: ["thread", "start"]) {
                var n = 0
                attempts.mutate { $0 += 1; n = $0 }
                return n == 1 ? ProcessResult(exitCode: 1, stdout: "", stderr: missing) : ProcessResult(exitCode: 0, stdout: #"{"threadId":"t2"}"#)
            }
            return ProcessResult(exitCode: 0, stdout: "")
        }
        let launcher = T3CodeLauncher(executable: "/bin/t3", runner: runner, service: offlineT3Service())
        let result = try await launcher.launch(command())
        #expect(result.hostThreadID == "t2")
        let args = runner.calls.get().map(\.arguments)
        #expect(args.count == 3)
        #expect(args[1] == ["project", "add", "--", "/Users/hy/Developer/jev-router"])
    }

    @Test func otherFailuresSurfaceStderr() async {
        let runner = FakeRunner { _ in ProcessResult(exitCode: 1, stdout: "", stderr: "server not running") }
        let launcher = T3CodeLauncher(executable: "/bin/t3", runner: runner, service: offlineT3Service())
        await #expect(throws: LaunchError.failed("t3 thread start failed: server not running")) {
            _ = try await launcher.launch(command())
        }
    }

    @Test func missingCLIIsReported() async {
        let launcher = T3CodeLauncher(executable: nil, runner: FakeRunner())
        #expect(!launcher.isAvailable())
        await #expect(throws: LaunchError.self) { _ = try await launcher.launch(command()) }
    }

    @Test func scratchCreatesFolderGitRepoAndProject() async throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("jevbar-test-\(UUID().uuidString)/Scratch").path
        defer { try? FileManager.default.removeItem(atPath: (dir as NSString).deletingLastPathComponent) }
        let runner = FakeRunner { call in
            call.arguments.first == "thread" ? ProcessResult(exitCode: 0, stdout: #"{"threadId":"s1"}"#) : ProcessResult(exitCode: 0, stdout: "")
        }
        let launcher = T3CodeLauncher(executable: "/bin/t3", runner: runner, service: offlineT3Service())
        let result = try await launcher.launch(command(.scratch, path: dir, strategy: .root, baseRef: nil))
        #expect(result.hostThreadID == "s1")
        #expect(FileManager.default.fileExists(atPath: dir))
        let calls = runner.calls.get()
        #expect(calls.contains { $0.arguments == ["init", "-b", "main"] && $0.cwd == dir })
        #expect(calls.contains { $0.arguments == ["project", "add", "--title", "Scratch", "--", dir] })
        #expect(calls.last?.arguments.starts(with: ["thread", "start"]) == true)
    }

    @Test func focusOpensTheProjectInTheDesktopApp() async {
        let runner = FakeRunner()
        let opener = RecordingOpener()
        let launcher = T3CodeLauncher(executable: "/bin/t3", runner: runner, opener: opener)
        await launcher.focus(threadID: "t1", focusURL: "https://app.t3.codes/threads/x/t1", projectPath: "/p")
        #expect(runner.calls.get().map(\.arguments) == [["app", "--", "/p"]])
        #expect(opener.opened.get().isEmpty)

        let failing = T3CodeLauncher(executable: "/bin/t3", runner: FakeRunner { _ in ProcessResult(exitCode: 1, stdout: "") }, opener: opener)
        await failing.focus(threadID: "t1", focusURL: "https://app.t3.codes/threads/x/t1", projectPath: "/p")
        #expect(opener.opened.get().map(\.absoluteString) == ["https://app.t3.codes/threads/x/t1"])
    }
}

@Suite("Omnigent launcher")
struct OmnigentLauncherTests {
    let claude = HostBinding(harnessID: "claude-code", model: "claude-opus-5-5", options: ["effort": "high"])

    static func omnigentServer(agents: [[String: Any]] = [
        ["id": "ag_claude", "harness": "claude-native", "model": "claude-opus-5-5"],
        ["id": "ag_codex", "harness": "codex-native", "model": "gpt-6.2-sol"],
    ]) -> FakeTransport {
        let agentsBody = json(["data": agents])
        return FakeTransport { request in
            switch (request.method, request.url.path) {
            case ("GET", "/.well-known/omnigent.json") where request.url.port == 6767:
                return json(["manifest_version": 1, "server_version": "0.24.0"])
            case ("GET", "/v1/agents"): return agentsBody
            case ("GET", "/v1/hosts"): return json(["hosts": [["host_id": "mac-1", "status": "online"], ["host_id": "old", "status": "offline"]]])
            case ("POST", "/v1/projects"): return json(["id": "proj_9", "name": "todo-app"])
            case ("POST", "/v1/sessions"): return json(["id": "sess_1", "model_override": "claude-opus-5-5", "reasoning_effort": "high", "harness": "claude-native", "agent_id": "ag_claude"])
            case ("POST", "/v1/sessions/sess_1/events"): return json([:])
            default: return json(["error": ["message": "unexpected \(request.url.path)"]], status: 404)
            }
        }
    }

    @Test func localProbeFindsAndCachesTheServerForLaunchAndFocus() async throws {
        let transport = Self.omnigentServer()
        let runner = FakeRunner()
        let opener = RecordingOpener()
        let launcher = OmnigentLauncher(baseURL: nil, executable: nil, runner: runner, transport: transport, opener: opener)
        #expect(!launcher.isAvailable())
        #expect(transport.requests.get().isEmpty)

        let cmd = command(binding: claude, host: .omnigent)
        let result = try await launcher.launch(cmd)
        #expect(launcher.isAvailable())
        #expect(result.focusURL == "http://127.0.0.1:6767/c/sess_1")
        await launcher.focus(threadID: result.hostThreadID, focusURL: nil, projectPath: nil)
        #expect(opener.opened.get().map(\.absoluteString) == ["http://127.0.0.1:6767/c/sess_1"])
        _ = try await launcher.launch(cmd)

        let probes = transport.requests.get().filter { $0.url.path == "/.well-known/omnigent.json" }
        #expect(probes.count == 1)
        #expect(probes.first?.url.absoluteString == "http://127.0.0.1:6767/.well-known/omnigent.json")
        #expect(probes.first?.timeout == 1)
        #expect(runner.calls.get().isEmpty)
    }

    @Test func statusDiscoversAServerOnAnotherPortWhenTheProbeFails() async throws {
        let server = Self.omnigentServer()
        let transport = FakeTransport { request in
            if request.url.port == 6767 { throw URLError(.cannotConnectToHost) }
            return try server.handler(request)
        }
        let runner = FakeRunner { _ in
            ProcessResult(exitCode: 0, stdout: "Background server: running at http://127.0.0.1:7100 (pid 111, port 7100)\n")
        }
        let launcher = OmnigentLauncher(baseURL: nil, executable: "/usr/local/bin/omni", runner: runner, transport: transport)
        let result = try await launcher.launch(command(binding: claude, host: .omnigent))
        #expect(result.focusURL == "http://127.0.0.1:7100/c/sess_1")
        #expect(runner.calls.get().map(\.arguments) == [["server", "status"]])
        #expect(transport.requests.get().first?.url.port == 6767)
        #expect(transport.requests.get().dropFirst().allSatisfy { $0.url.port == 7100 })
    }

    @Test func environmentURLSkipsDiscovery() async throws {
        let base = OmnigentLauncher.environmentURL(["JEV_ROUTER_OMNIGENT_URL": "http://configured:7100", "OMNIGENT_URL": "http://other:7100"])
        let transport = Self.omnigentServer()
        let runner = FakeRunner()
        let launcher = OmnigentLauncher(baseURL: base, executable: "/usr/local/bin/omni", runner: runner, transport: transport)
        let result = try await launcher.launch(command(binding: claude, host: .omnigent))
        #expect(result.focusURL == "http://configured:7100/c/sess_1")
        #expect(transport.requests.get().allSatisfy { $0.url.host == "configured" })
        #expect(runner.calls.get().isEmpty)
    }

    @Test func restResolvesAgentAndHostThenSendsThePrompt() async throws {
        let transport = Self.omnigentServer()
        let launcher = OmnigentLauncher(baseURL: URL(string: "http://localhost:7100/")!, executable: nil, runner: FakeRunner(), transport: transport)
        let result = try await launcher.launch(command(binding: claude, branch: "jev/x", host: .omnigent))
        #expect(result.hostThreadID == "sess_1")
        #expect(result.focusURL == "http://localhost:7100/c/sess_1")
        #expect(result.observedBinding == HostBinding(harnessID: "claude-native", agentID: "ag_claude", model: "claude-opus-5-5", options: ["effort": "high"]))

        let requests = transport.requests.get()
        #expect(requests.map { "\($0.method) \($0.url.path)" } == [
            "GET /v1/agents", "GET /v1/hosts", "POST /v1/sessions", "POST /v1/sessions/sess_1/events",
        ])
        let session = jsonObject(requests[2].body!)
        #expect(session["agent_id"] as? String == "ag_claude")
        #expect(session["model_override"] as? String == "claude-opus-5-5")
        #expect(session["reasoning_effort"] as? String == "high")
        #expect(session["workspace"] as? String == "/Users/hy/Developer/jev-router")
        #expect(session["host_id"] as? String == "mac-1")
        #expect(session["host_type"] as? String == "external")
        let git = try #require(session["git"] as? [String: Any])
        #expect(git["branch_name"] as? String == "jev/x")
        #expect(git["base_branch"] as? String == "origin/main")

        let event = jsonObject(requests[3].body!)
        #expect(event["type"] as? String == "message")
        let content = ((event["data"] as? [String: Any])?["content"] as? [[String: Any]])?.first
        #expect(content?["type"] as? String == "input_text")
        #expect(content?["text"] as? String == "Fix the flaky OAuth refresh race")
    }

    @Test func newProjectIsCreatedFirst() async throws {
        let transport = Self.omnigentServer()
        let launcher = OmnigentLauncher(baseURL: URL(string: "http://o:1")!, executable: nil, runner: FakeRunner(), transport: transport)
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("jevbar-omni-\(UUID().uuidString)").path
        var cmd = command(.newProject, path: dir, strategy: .root, baseRef: nil, binding: claude, host: .omnigent)
        cmd.projectTitle = "todo-app"
        _ = try await launcher.launch(cmd)
        let requests = transport.requests.get()
        #expect(requests.map(\.url.path).contains("/v1/projects"))
        #expect(jsonObject(requests.first { $0.url.path == "/v1/projects" }!.body!)["name"] as? String == "todo-app")
        let session = jsonObject(requests.first { $0.url.path == "/v1/sessions" }!.body!)
        #expect(session["project_id"] as? String == "proj_9")
        #expect(session.keys.contains("git"))
        #expect(session["git"] is NSNull)
    }

    @Test func ambiguousAgentsAreRefused() async {
        let transport = Self.omnigentServer(agents: [
            ["id": "a1", "harness": "claude-native", "model": "claude-sonnet"],
            ["id": "a2", "harness": "claude-native", "model": "claude-haiku"],
        ])
        let launcher = OmnigentLauncher(baseURL: URL(string: "http://o:1")!, executable: nil, runner: FakeRunner(), transport: transport)
        await #expect(throws: LaunchError.self) { _ = try await launcher.launch(command(binding: claude, host: .omnigent)) }
    }

    @Test func knownAgentIDSkipsTheLookup() async throws {
        let transport = Self.omnigentServer()
        let launcher = OmnigentLauncher(baseURL: URL(string: "http://o:1")!, executable: nil, runner: FakeRunner(), transport: transport)
        var binding = claude
        binding.agentID = "ag_pinned"
        _ = try await launcher.launch(command(strategy: .root, binding: binding, host: .omnigent))
        let paths = transport.requests.get().map(\.url.path)
        #expect(!paths.contains("/v1/agents"))
        #expect(jsonObject(transport.requests.get().first { $0.url.path == "/v1/sessions" }!.body!)["agent_id"] as? String == "ag_pinned")
    }

    @Test func cliFallbackSendsPromptOnStdin() async throws {
        let runner = FakeRunner { call in
            if call.arguments == ["server", "status"] {
                return ProcessResult(exitCode: 0, stdout: "Background server: stopped")
            }
            return ProcessResult(exitCode: 0, stdout: #"{"session_id":"sess_2","message_queued":true,"model":"claude-opus-5-5"}"#)
        }
        let launcher = OmnigentLauncher(baseURL: nil, executable: "/usr/local/bin/omni", runner: runner, transport: FakeTransport { _ in json([:]) })
        let result = try await launcher.launch(command(strategy: .root, binding: claude, host: .omnigent))
        #expect(result.hostThreadID == "sess_2")
        let calls = runner.calls.get()
        #expect(calls.count == 2)
        #expect(calls.first?.arguments == ["server", "status"])
        let call = try #require(calls.last)
        #expect(call.arguments == [
            "session", "create", "--agent", "claude", "--model", "claude-opus-5-5",
            "--json", "--message-file", "-", "--reasoning-effort", "high",
            "--workspace", "/Users/hy/Developer/jev-router",
        ])
        #expect(call.stdin == "Fix the flaky OAuth refresh race")
    }

    @Test func missingServerExplainsHowToStartItForWorktreesScratchAndNewProjects() async {
        let runner = FakeRunner { _ in ProcessResult(exitCode: 1, stdout: "Background server: stopped") }
        let transport = FakeTransport { _ in json([:], status: 404) }
        let launcher = OmnigentLauncher(baseURL: nil, executable: "/usr/local/bin/omni", runner: runner, transport: transport)
        let commands = [
            command(binding: claude, host: .omnigent),
            command(.scratch, strategy: .root, binding: claude, host: .omnigent),
            command(.newProject, strategy: .root, binding: claude, host: .omnigent),
        ]
        for cmd in commands {
            await #expect(throws: LaunchError.failed("Omnigent's server wasn't found. Start it with `omni start` or `omni server --background` to use worktrees, Scratch or new projects.")) {
                _ = try await launcher.launch(cmd)
            }
        }
        #expect(runner.calls.get().map(\.arguments) == Array(repeating: ["server", "status"], count: 3))
        #expect(transport.requests.get().count == 3)
    }

    @Test func cliRefusesUnqueuedPrompts() async {
        let launcher = OmnigentLauncher(baseURL: nil, executable: "/usr/local/bin/omni",
                                        runner: FakeRunner { _ in ProcessResult(exitCode: 0, stdout: #"{"id":"s","message_queued":false}"#) },
                                        transport: FakeTransport { _ in json([:]) })
        await #expect(throws: LaunchError.failed("Omnigent created session s but did not queue the prompt.")) {
            _ = try await launcher.launch(command(strategy: .root, binding: claude, host: .omnigent))
        }
    }

    @Test func harnessNamesMatchTheRouter() {
        #expect(OmnigentLauncher.harness("claude-code") == "claude-native")
        #expect(OmnigentLauncher.harness("codex") == "codex-native")
        #expect(OmnigentLauncher.harness("custom") == "custom")
        #expect(OmnigentLauncher.environmentURL(["OMNIGENT_URL": "http://a"])?.absoluteString == "http://a")
        #expect(OmnigentLauncher.environmentURL(["OMNIGENT_URL": "http://a", "JEV_ROUTER_OMNIGENT_URL": "http://b"])?.absoluteString == "http://b")
    }

    @Test func unavailableOrUnroutedLaunchesFail() async {
        let launcher = OmnigentLauncher(baseURL: nil, executable: nil, runner: FakeRunner(), transport: FakeTransport { _ in json([:]) })
        #expect(!launcher.isAvailable())
        await #expect(throws: LaunchError.self) { _ = try await launcher.launch(command(binding: claude, host: .omnigent)) }
        let rest = OmnigentLauncher(baseURL: URL(string: "http://o:1")!, executable: nil, runner: FakeRunner(), transport: Self.omnigentServer())
        await #expect(throws: LaunchError.self) { _ = try await rest.launch(command(binding: nil, host: .omnigent)) }
    }

    @Test func httpErrorsSurfaceTheRouterStyleMessage() async {
        let launcher = OmnigentLauncher(baseURL: URL(string: "http://o:1")!, executable: nil, runner: FakeRunner(),
                                        transport: FakeTransport { _ in json(["error": ["type": "x", "message": "agents offline"]], status: 503) })
        await #expect(throws: LaunchError.failed("Omnigent replied HTTP 503: agents offline")) {
            _ = try await launcher.launch(command(binding: claude, host: .omnigent))
        }
    }

    @Test func focusOpensTheSessionPage() async {
        let opener = RecordingOpener()
        let launcher = OmnigentLauncher(baseURL: URL(string: "http://o:1")!, executable: nil, runner: FakeRunner(),
                                        transport: FakeTransport { _ in json([:]) }, opener: opener)
        await launcher.focus(threadID: "sess_1", focusURL: nil, projectPath: nil)
        await launcher.focus(threadID: "sess_1", focusURL: "sess_1", projectPath: nil)  // a bare id is not a URL
        #expect(opener.opened.get().map(\.absoluteString) == ["http://o:1/c/sess_1", "http://o:1/c/sess_1"])
    }
}

@Suite("Context detection")
struct ContextDetectorTests {
    let projects = [
        ProjectRef(name: "jev-router", path: "/Users/hy/Developer/jev-router", isGitRepo: true, lastActivity: Date(timeIntervalSince1970: 10)),
        ProjectRef(name: "jev", path: "/Users/hy/Developer/jev", isGitRepo: true, lastActivity: Date(timeIntervalSince1970: 30)),
        ProjectRef(name: "metro-home", path: "/Users/hy/Developer/metro-home", isGitRepo: true, lastActivity: Date(timeIntervalSince1970: 20)),
    ]

    @Test func titleMatchPrefersWholeWordsAndLongestName() {
        #expect(ContextDetector.matchTitle("jev-router — zsh — 120×40", in: projects)?.name == "jev-router")
        #expect(ContextDetector.matchTitle("Notes about jev", in: projects)?.name == "jev")
        #expect(ContextDetector.matchTitle("/Users/hy/Developer/metro-home/src/app.ts", in: projects)?.name == "metro-home")
        #expect(ContextDetector.matchTitle("Inbox (3)", in: projects) == nil)
    }

    @Test func rankingOrder() {
        let byActivity = ContextDetector.rank(projects, recent: [], windowTitle: nil).map(\.name)
        #expect(byActivity == ["jev", "metro-home", "jev-router"])
        let byRecent = ContextDetector.rank(projects, recent: ["/Users/hy/Developer/jev-router"], windowTitle: nil).map(\.name)
        #expect(byRecent.first == "jev-router")
        let byWindow = ContextDetector.rank(projects, recent: ["/Users/hy/Developer/jev-router"], windowTitle: "metro-home – Cursor").map(\.name)
        #expect(byWindow == ["metro-home", "jev-router", "jev"])
    }

    @Test func scanFindsGitReposOnly() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent("jevbar-scan-\(UUID().uuidString)")
        defer { try? FileManager.default.removeItem(at: root) }
        for name in ["alpha", "beta", ".hidden"] {
            try FileManager.default.createDirectory(at: root.appendingPathComponent("\(name)/.git"), withIntermediateDirectories: true)
        }
        try FileManager.default.createDirectory(at: root.appendingPathComponent("not-a-repo"), withIntermediateDirectories: true)
        let found = ContextDetector(projectRoots: [root.path, "/does/not/exist"]).scan().map(\.name).sorted()
        #expect(found == ["alpha", "beta"])
    }

    @Test func slugs() {
        #expect(ContextDetector.slug("My New App!") == "my-new-app")
        #expect(ContextDetector.slug("  ") == "")
    }

    @Test func configFileOverridesDefaults() throws {
        let body = #"{"scratch_path":"~/Scratch","catalogs":{"omnigent":{"targets":[{"harness_id":"codex","model":"gpt-6.2-sol","options":{"effort":["low"]}}]}}}"#
        let config = try JSONDecoder().decode(JevBarConfig.self, from: Data(body.utf8))
        #expect(config.scratchPath == "~/Scratch")
        #expect(config.catalog(for: .omnigent).targets.count == 1)
        #expect(config.catalog(for: .t3Code).targets.count == 6)
        #expect(config.projectRoots == JevBarConfig.default.projectRoots)
    }
}
