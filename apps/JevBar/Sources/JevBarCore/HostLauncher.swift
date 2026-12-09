import Foundation
import os

/// What to start in the host: one fresh native thread.
public struct NativeLaunchCommand: Sendable, Hashable {
    public var host: HostID
    public var prompt: String
    public var workspace: Workspace
    /// The routed (or overridden) target. `nil` means fail-open: let the host use its default.
    public var binding: HostBinding?
    public var idempotencyKey: String
    /// Display name for a new project or scratch space.
    public var projectTitle: String?
    /// Branch name for a new worktree. `nil` lets the host pick.
    public var branch: String?
    /// T3 Code only: how much the thread may do without asking. `nil` leaves it to T3.
    public var runtimeMode: T3RuntimeMode?

    public init(
        host: HostID,
        prompt: String,
        workspace: Workspace,
        binding: HostBinding?,
        idempotencyKey: String,
        projectTitle: String? = nil,
        branch: String? = nil,
        runtimeMode: T3RuntimeMode? = nil
    ) {
        self.host = host
        self.prompt = prompt
        self.workspace = workspace
        self.binding = binding
        self.idempotencyKey = idempotencyKey
        self.projectTitle = projectTitle
        self.branch = branch
        self.runtimeMode = runtimeMode
    }
}

public struct LaunchResult: Sendable, Hashable {
    public var hostThreadID: String?
    /// Link that brings the thread to front (T3 thread link, Omnigent session URL).
    public var focusURL: String?
    /// What the host says it is running, falling back to what we asked for.
    public var observedBinding: HostBinding?
    public var projectPath: String?
    /// Something the user should know about a launch that still worked,
    /// such as the thread starting in a different runtime mode than asked.
    public var notice: String?

    public init(hostThreadID: String?, focusURL: String? = nil, observedBinding: HostBinding?, projectPath: String?,
                notice: String? = nil) {
        self.hostThreadID = hostThreadID
        self.focusURL = focusURL
        self.observedBinding = observedBinding
        self.projectPath = projectPath
        self.notice = notice
    }
}

public enum LaunchError: Error, LocalizedError, Sendable, Equatable {
    case hostUnavailable(String)
    case failed(String)

    public var errorDescription: String? {
        switch self {
        case .hostUnavailable(let what): return what
        case .failed(let what): return what
        }
    }
}

public protocol HostLauncher: Sendable {
    var host: HostID { get }
    func isAvailable() -> Bool
    func launch(_ command: NativeLaunchCommand) async throws -> LaunchResult
    func focus(threadID: String?, focusURL: String?, projectPath: String?) async
}

// MARK: - T3 Code

/// Launches through the local T3 CLI or through the local server's linked environments.
public struct T3CodeLauncher: HostLauncher {
    public let host = HostID.t3Code
    public var executable: String?
    let runner: any ProcessRunner
    let opener: (any URLOpener)?
    let service: T3CodeService

    public init(
        executable: String? = ExecutableLocator.find("t3"),
        runner: any ProcessRunner = SystemProcessRunner(),
        opener: (any URLOpener)? = nil,
        service: T3CodeService? = nil
    ) {
        self.executable = executable
        self.runner = runner
        self.opener = opener
        self.service = service ?? T3CodeService(executable: executable)
    }

    public func isAvailable() -> Bool { executable != nil }

    /// `t3 thread start [--provider p --model m --option k=v…] [--worktree ref [--branch b]] --generate-title --json -- <project> -`
    ///
    /// The prompt always goes on stdin (`-`), as in the Python T3CodeAdapter: no argv
    /// length limit, and a prompt starting with `-` can't parse as a flag.
    public static func threadStartArguments(_ command: NativeLaunchCommand) -> (arguments: [String], stdin: String) {
        var args = ["thread", "start"]
        if let binding = command.binding, let provider = binding.providerInstanceID ?? binding.harnessID, let model = binding.model {
            args += ["--provider", provider, "--model", model]
            // `--option` needs --provider and --model, so it only goes in this branch.
            for (key, value) in (binding.options ?? [:]).sorted(by: { $0.key < $1.key }) {
                args += ["--option", "\(key)=\(value)"]
            }
        }
        if command.workspace.strategy == .worktree, command.workspace.kind == .project {
            args += ["--worktree", command.workspace.baseRef ?? "HEAD"]
            if let branch = command.branch, !branch.isEmpty { args += ["--branch", branch] }
        }
        args += ["--generate-title", "--json", "--", command.workspace.projectID ?? command.workspace.path ?? ".", "-"]
        return (args, command.prompt)
    }

    /// Linked machines go through T3's MCP tools. Local launches use MCP too, so the
    /// runtime mode can be set. If the local server can't be reached over MCP, the
    /// launch falls back to `t3 thread start`, which starts in T3's default mode.
    public func launch(_ command: NativeLaunchCommand) async throws -> LaunchResult {
        guard let t3 = executable else {
            throw LaunchError.hostUnavailable("T3 Code CLI not found. Install it so `t3` is on PATH or in ~/.local/bin.")
        }
        if command.workspace.environmentID != nil { return try await service.launch(command) }
        guard let path = command.workspace.path else { throw LaunchError.failed("No workspace path to launch in.") }

        var addedProjectID: String?
        switch command.workspace.kind {
        case .scratch, .newProject:
            addedProjectID = try await prepareFolder(path, title: command.projectTitle, t3: t3)
        case .project:
            break
        }

        do {
            return try await service.launchLocal(command, path: path, projectID: addedProjectID) {
                try await addProject(path: path, title: command.projectTitle, t3: t3)
            }
        } catch let unreachable as T3ServerUnreachable {
            t3Log.error("local MCP launch unavailable, using the CLI: \(unreachable.reason, privacy: .public)")
            var result = try await launchWithCLI(command, path: path, t3: t3)
            if command.runtimeMode != nil {
                result.notice = "Started in T3's default mode: T3 server not reachable over MCP."
            }
            return result
        }
    }

    /// `t3 thread start` for the given folder. It has no runtime mode flag.
    private func launchWithCLI(_ command: NativeLaunchCommand, path: String, t3: String) async throws -> LaunchResult {
        let (args, stdin) = Self.threadStartArguments(command)
        var result = try await runner.run(t3, args, stdin: stdin, cwd: path)
        if !result.succeeded, Self.looksLikeMissingProject(result) {
            // Picked from disk but never opened in T3: register it, then retry once.
            _ = try await addProject(path: path, title: command.projectTitle, t3: t3)
            var retry = command
            retry.workspace.projectID = nil
            result = try await runner.run(t3, Self.threadStartArguments(retry).arguments, stdin: stdin, cwd: path)
        }
        guard result.succeeded else {
            let message = result.stderr.isEmpty ? result.stdout : result.stderr
            throw LaunchError.failed("t3 thread start failed: \(message.trimmingCharacters(in: .whitespacesAndNewlines))")
        }
        let parsed = Self.parseThreadStart(result.stdout)
        return LaunchResult(
            hostThreadID: parsed.threadID,
            focusURL: parsed.link,
            observedBinding: Self.observed(parsed.observed, requested: command.binding),
            projectPath: path
        )
    }

    /// The host's own report wins. When it names the same model but leaves out the
    /// options, the requested options were passed on the command line, so keep them
    /// rather than logging a false effort drift.
    static func observed(_ reported: HostBinding?, requested: HostBinding?) -> HostBinding? {
        guard var reported else { return requested }
        if reported.options == nil, let requested,
           reported.providerInstanceID == requested.providerInstanceID, reported.model == requested.model {
            reported.options = requested.options
            reported.driverKind = reported.driverKind ?? requested.driverKind
        }
        return reported
    }

    public func focus(threadID: String?, focusURL: String?, projectPath: String?) async {
        if let t3 = executable, let projectPath {
            if let r = try? await runner.run(t3, ["app", "--", projectPath], stdin: nil, cwd: nil), r.succeeded { return }
        }
        if let focusURL, let url = URL(string: focusURL), let opener {
            _ = await opener.open(url)
        }
    }

    public static func projectAddArguments(path: String, title: String?) -> [String] {
        var args = ["project", "add"]
        if let title, !title.isEmpty { args += ["--title", title] }
        args += ["--", path]
        return args
    }

    /// Creates the folder, gives it a git repo, and registers it with T3.
    /// Returns the new project's id when T3 printed one.
    private func prepareFolder(_ path: String, title: String?, t3: String) async throws -> String? {
        let fm = FileManager.default
        do {
            try fm.createDirectory(atPath: path, withIntermediateDirectories: true)
        } catch {
            throw LaunchError.failed("Could not create \(path): \(error.localizedDescription)")
        }
        if !fm.fileExists(atPath: (path as NSString).appendingPathComponent(".git")), let git = ExecutableLocator.find("git") {
            _ = try await runner.run(git, ["init", "-b", "main"], stdin: nil, cwd: path)
        }
        return try await addProject(path: path, title: title, t3: t3)
    }

    /// `t3 project add`. Fails harmlessly when the project already exists; then there is no id to return.
    private func addProject(path: String, title: String?, t3: String) async throws -> String? {
        let result = try await runner.run(t3, Self.projectAddArguments(path: path, title: title), stdin: nil, cwd: path)
        return result.succeeded ? Self.parseProjectAdd(result.stdout) : nil
    }

    /// `t3 project add` prints `Added project <id> (<title>) at <path>.`, or
    /// `Unarchived project <id> …` for a folder it had archived.
    static func parseProjectAdd(_ stdout: String) -> String? {
        for prefix in ["Added project ", "Unarchived project "] {
            guard let range = stdout.range(of: prefix) else { continue }
            let id = stdout[range.upperBound...].prefix { !$0.isWhitespace }
            if !id.isEmpty { return String(id) }
        }
        return nil
    }

    static func looksLikeMissingProject(_ result: ProcessResult) -> Bool {
        T3CodeService.looksLikeMissingProject(result.stderr + result.stdout)
    }

    /// Reads `threadId` (or `thread_id` / `id`), `link`, and the model the thread
    /// actually runs from `t3 thread start --json`. Accepts a nested `thread` object.
    public static func parseThreadStart(_ stdout: String) -> (threadID: String?, link: String?, observed: HostBinding?) {
        let trimmed = stdout.trimmingCharacters(in: .whitespacesAndNewlines)
        let data = Data(trimmed.utf8)
        guard let json = try? JSONDecoder().decode(JSONValue.self, from: data) else {
            // Plain-text output: take the first thing that looks like an id.
            let token = trimmed.split(whereSeparator: { $0.isWhitespace }).last.map(String.init)
            return (token?.isEmpty == false ? token : nil, nil, nil)
        }
        var object: [String: JSONValue] = [:]
        if case .object(let o) = json { object = o }
        if case .object(let nested)? = object["thread"] { object.merge(nested) { current, _ in current } }
        func string(_ keys: String...) -> String? {
            for key in keys { if case .string(let s)? = object[key], !s.isEmpty { return s } }
            return nil
        }
        let threadID = string("threadId", "thread_id", "id")
        let link = string("link", "url", "deepLink")
        var observed: HostBinding?
        if let provider = string("providerInstanceId", "provider_instance_id"), let model = string("model") {
            var options: [String: String]?
            if case .object(let o)? = object["modelOptions"] ?? object["options"] {
                options = o.compactMapValues { if case .string(let s) = $0 { return s } else { return nil } }
            }
            observed = HostBinding(providerInstanceID: provider, model: model, options: options)
        }
        return (threadID, link, observed)
    }
}

// MARK: - Omnigent

/// Launches an ordinary UI-visible Omnigent session. Uses REST with a configured
/// or discovered server URL and falls back to the `omni` CLI.
///
/// REST flow: resolve the agent (`GET /v1/agents`) and the connected host
/// (`GET /v1/hosts`), create the session (`POST /v1/sessions`), then send the prompt
/// as the first message (`POST /v1/sessions/{id}/events`). Sessions open at `/c/{id}`.
public struct OmnigentLauncher: HostLauncher {
    public let host = HostID.omnigent
    public var baseURL: URL?
    public var executable: String?
    let runner: any ProcessRunner
    let transport: any HTTPTransport
    let opener: (any URLOpener)?
    private let discoveredURL = OSAllocatedUnfairLock<URL?>(initialState: nil)

    public static func environmentURL(_ env: [String: String] = ProcessInfo.processInfo.environment) -> URL? {
        (env["JEV_ROUTER_OMNIGENT_URL"] ?? env["OMNIGENT_URL"]).flatMap(URL.init(string:))
    }

    public static func environmentBinary(_ env: [String: String] = ProcessInfo.processInfo.environment) -> String? {
        if let name = env["JEV_ROUTER_OMNIGENT_BINARY"] { return ExecutableLocator.find(name) }
        return ExecutableLocator.find("omni") ?? ExecutableLocator.find("omnigent")
    }

    public init(
        baseURL: URL? = OmnigentLauncher.environmentURL(),
        executable: String? = OmnigentLauncher.environmentBinary(),
        runner: any ProcessRunner = SystemProcessRunner(),
        transport: any HTTPTransport = URLSessionTransport(),
        opener: (any URLOpener)? = nil
    ) {
        self.baseURL = baseURL
        self.executable = executable
        self.runner = runner
        self.transport = transport
        self.opener = opener
    }

    private var serverURL: URL? { baseURL ?? discoveredURL.withLock { $0 } }

    public func isAvailable() -> Bool { serverURL != nil || executable != nil }

    /// Omnigent's harness names: `codex` → `codex-native`, `claude-code` → `claude-native`.
    public static func harness(_ id: String?) -> String? {
        guard let id else { return nil }
        let map = ["codex": "codex-native", "claude-code": "claude-native", "claude": "claude-native",
                   "antigravity": "antigravity-native", "agy": "antigravity-native"]
        return map[id] ?? id
    }

    /// Agent names the `omni` CLI accepts.
    static func cliAgent(_ harness: String?) -> String? {
        guard let harness else { return nil }
        return ["codex-native": "codex", "claude-native": "claude", "antigravity-native": "agy"][harness] ?? harness
    }

    public func launch(_ command: NativeLaunchCommand) async throws -> LaunchResult {
        guard let binding = command.binding, binding.harnessID ?? binding.providerInstanceID != nil, binding.model != nil else {
            throw LaunchError.failed("Omnigent needs a routed harness and model; JevBar can't fall back to an Omnigent default.")
        }
        if let base = await resolveServerURL() { return try await launchREST(command, binding: binding, base: base) }
        if let executable { return try await launchCLI(command, binding: binding, omni: executable) }
        throw LaunchError.hostUnavailable("Omnigent not found. Set JEV_ROUTER_OMNIGENT_URL or put `omni` on PATH.")
    }

    private func resolveServerURL() async -> URL? {
        if let serverURL { return serverURL }
        guard let found = await discoverServer() else { return serverURL }
        return discoveredURL.withLock { cached in
            if cached == nil { cached = found }
            return cached
        }
    }

    private func discoverServer() async -> URL? {
        let local = URL(string: "http://127.0.0.1:6767")!
        let probe = HTTPRequest(method: "GET", url: local.appending(path: ".well-known/omnigent.json"), timeout: 1)
        if let response = try? await transport.send(probe), (200..<300).contains(response.status),
           let manifest = try? JSONDecoder().decode(JSONValue.self, from: response.body),
           Self.string(manifest, "server_version") != nil {
            return local
        }

        guard let executable, let status = try? await runner.run(executable, ["server", "status"]), status.succeeded else {
            return nil
        }
        let output = status.stdout + "\n" + status.stderr
        guard let marker = output.range(of: "running at "),
              let address = output[marker.upperBound...].split(whereSeparator: \.isWhitespace).first,
              let url = URL(string: String(address)),
              url.scheme == "http" || url.scheme == "https", url.host != nil else { return nil }
        return url
    }

    // MARK: REST

    /// `POST /v1/sessions` body.
    public static func sessionPayload(
        _ command: NativeLaunchCommand, binding: HostBinding, agentID: String, hostID: String?, projectID: String?
    ) -> [String: JSONValue] {
        var payload: [String: JSONValue] = ["agent_id": .string(agentID)]
        if let model = binding.model { payload["model_override"] = .string(model) }
        if let effort = binding.effort { payload["reasoning_effort"] = .string(effort) }
        let ws = command.workspace
        if let path = ws.path { payload["workspace"] = .string(path) }
        if let hostID {
            payload["host_id"] = .string(hostID)
            payload["host_type"] = .string("external")
        }
        if let projectID {
            payload["project_id"] = .string(projectID)
            if ws.strategy != .worktree { payload["git"] = .null }
        }
        if ws.kind == .project, ws.strategy == .worktree {
            var git: [String: JSONValue] = ["branch_name": .string(command.branch ?? "jev-\(command.idempotencyKey.suffix(12))")]
            if let base = ws.baseRef { git["base_branch"] = .string(base) }
            payload["git"] = .object(git)
        }
        return payload
    }

    /// The first message, sent once the session exists.
    public static func messageEvent(_ prompt: String) -> [String: JSONValue] {
        ["type": .string("message"),
         "data": .object(["role": .string("user"),
                          "content": .array([.object(["type": .string("input_text"), "text": .string(prompt)])])])]
    }

    private func launchREST(_ command: NativeLaunchCommand, binding: HostBinding, base: URL) async throws -> LaunchResult {
        let agentID = try await resolveAgent(binding, base: base)
        let hostID = try await onlineHost(base: base)
        if command.workspace.path != nil, hostID == nil {
            throw LaunchError.failed("Omnigent needs exactly one connected host to open this workspace.")
        }
        var projectID = command.workspace.projectID
        if command.workspace.kind == .newProject, projectID == nil {
            let name = command.projectTitle ?? command.workspace.path.map { URL(fileURLWithPath: $0).lastPathComponent } ?? "Scratch"
            let created = try await request("POST", "/v1/projects", base: base, body: ["name": .string(name)])
            projectID = Self.string(created, "id")
        }
        let payload = Self.sessionPayload(command, binding: binding, agentID: agentID, hostID: hostID, projectID: projectID)
        let row = try await request("POST", "/v1/sessions", base: base, body: payload)
        guard let id = Self.string(row, "id", "session_id") else { throw LaunchError.failed("Omnigent did not return a session ID.") }
        let encoded = id.addingPercentEncoding(withAllowedCharacters: .urlPathAllowed) ?? id
        _ = try await request("POST", "/v1/sessions/\(encoded)/events", base: base, body: Self.messageEvent(command.prompt))
        return LaunchResult(
            hostThreadID: id,
            focusURL: Self.string(row, "url") ?? Self.sessionURL(base: base, id: id),
            observedBinding: Self.observed(row, requested: binding),
            projectPath: command.workspace.path
        )
    }

    private func resolveAgent(_ binding: HostBinding, base: URL) async throws -> String {
        if let agent = binding.agentID { return agent }
        let harness = Self.harness(binding.harnessID ?? binding.providerInstanceID)
        let rows = Self.rows(try await request("GET", "/v1/agents?limit=1000", base: base, body: nil))
        let found = rows.filter { row in
            Self.string(row, "harness") == harness && Self.string(row, "id") != nil && row["available"] != .bool(false)
        }
        let exact = found.filter { Self.string($0, "model") == binding.model }
        let pool = exact.isEmpty ? found : exact
        guard pool.count == 1, let id = Self.string(pool[0], "id") else {
            throw LaunchError.failed("Omnigent needs exactly one configured agent for \(harness ?? "this harness").")
        }
        return id
    }

    private func onlineHost(base: URL) async throws -> String? {
        let hosts = Self.rows(try await request("GET", "/v1/hosts", base: base, body: nil), key: "hosts")
        let online = hosts.filter { Self.string($0, "status") == "online" }.compactMap { Self.string($0, "host_id") }
        return online.count == 1 ? online[0] : nil
    }

    private func request(_ method: String, _ path: String, base: URL, body: [String: JSONValue]?) async throws -> JSONValue {
        guard let url = URL(string: base.absoluteString.trimmingCharacters(in: CharacterSet(charactersIn: "/")) + path) else {
            throw LaunchError.failed("Bad Omnigent URL")
        }
        var headers = ["Accept": "application/json"]
        var data: Data?
        if let body {
            headers["Content-Type"] = "application/json"
            data = try JSONEncoder().encode(body)
        }
        let response: HTTPResponse
        do {
            response = try await transport.send(HTTPRequest(method: method, url: url, headers: headers, body: data, timeout: 15))
        } catch {
            throw LaunchError.failed("Omnigent unreachable: \(error.localizedDescription)")
        }
        guard (200..<300).contains(response.status) else {
            throw LaunchError.failed("Omnigent replied HTTP \(response.status): \(RouterClient.detail(from: response.body))")
        }
        if response.body.isEmpty { return .object([:]) }
        return (try? JSONDecoder().decode(JSONValue.self, from: response.body)) ?? .object([:])
    }

    // MARK: CLI

    /// `omni session create --agent <a> --model <m> --json --message-file - [--reasoning-effort r] [--workspace p]`
    public static func cliArguments(_ command: NativeLaunchCommand, binding: HostBinding) -> [String] {
        var args = ["session", "create"]
        if let agent = binding.agentID {
            args += ["--agent-id", agent]
        } else if let agent = cliAgent(harness(binding.harnessID ?? binding.providerInstanceID)) {
            args += ["--agent", agent]
        }
        if let model = binding.model { args += ["--model", model] }
        args += ["--json", "--message-file", "-"]
        if let effort = binding.effort { args += ["--reasoning-effort", effort] }
        if let path = command.workspace.path { args += ["--workspace", path] }
        if let project = command.workspace.projectID { args += ["--project-id", project] }
        return args
    }

    private func launchCLI(_ command: NativeLaunchCommand, binding: HostBinding, omni: String) async throws -> LaunchResult {
        guard command.workspace.kind == .project, command.workspace.strategy != .worktree else {
            throw LaunchError.failed("Omnigent's server wasn't found. Start it with `omni start` or `omni server --background` to use worktrees, Scratch or new projects.")
        }
        let result = try await runner.run(omni, Self.cliArguments(command, binding: binding), stdin: command.prompt, cwd: command.workspace.path)
        guard result.succeeded else { throw LaunchError.failed("omni session create failed: \(result.stderr)") }
        let row = (try? JSONDecoder().decode(JSONValue.self, from: Data(result.stdout.utf8))) ?? .object([:])
        guard let id = Self.string(row, "id", "session_id") else { throw LaunchError.failed("omni did not return a session ID.") }
        guard case .object(let o) = row, o["message_queued"] == .bool(true) else {
            throw LaunchError.failed("Omnigent created session \(id) but did not queue the prompt.")
        }
        return LaunchResult(hostThreadID: id, focusURL: Self.string(row, "url"),
                            observedBinding: Self.observed(row, requested: binding), projectPath: command.workspace.path)
    }

    // MARK: Focus and parsing

    public func focus(threadID: String?, focusURL: String?, projectPath: String?) async {
        guard let opener else { return }
        if let focusURL, let url = URL(string: focusURL), url.scheme != nil {
            _ = await opener.open(url)
        } else if let base = serverURL, let threadID, let url = URL(string: Self.sessionURL(base: base, id: threadID)) {
            _ = await opener.open(url)
        }
    }

    static func sessionURL(base: URL, id: String) -> String {
        let encoded = id.addingPercentEncoding(withAllowedCharacters: .urlPathAllowed) ?? id
        return base.absoluteString.trimmingCharacters(in: CharacterSet(charactersIn: "/")) + "/c/\(encoded)"
    }

    static func observed(_ row: JSONValue, requested: HostBinding) -> HostBinding? {
        guard let model = string(row, "model_override", "llm_model", "model") else { return nil }
        var options: [String: String]?
        if let effort = string(row, "reasoning_effort"), let key = requested.options?.keys.sorted().first {
            options = [key: effort]
        }
        return HostBinding(
            harnessID: string(row, "harness_override", "harness") ?? requested.harnessID,
            agentID: string(row, "agent_id"),
            model: model,
            options: options
        )
    }

    static func rows(_ payload: JSONValue, key: String = "data") -> [[String: JSONValue]] {
        let items: [JSONValue]
        switch payload {
        case .array(let a): items = a
        case .object(let o): if case .array(let a)? = o[key] { items = a } else { items = [] }
        default: items = []
        }
        return items.compactMap { if case .object(let o) = $0 { return o } else { return nil } }
    }

    static func string(_ row: JSONValue, _ keys: String...) -> String? {
        guard case .object(let o) = row else { return nil }
        return first(o, keys)
    }

    static func string(_ row: [String: JSONValue], _ keys: String...) -> String? { first(row, keys) }

    private static func first(_ o: [String: JSONValue], _ keys: [String]) -> String? {
        for key in keys { if case .string(let s)? = o[key], !s.isEmpty { return s } }
        return nil
    }
}
