import Foundation
import SystemConfiguration
import os

let t3Log = Logger(subsystem: "local.jev-router.JevBar", category: "t3")

public struct T3Machine: Codable, Sendable, Hashable, Identifiable {
    public let environmentId: String?
    public let label: String
    public var status: String
    public let access: String?

    public var id: String? { environmentId }
    public var isChecking: Bool { status == "checking" }
    public var isReachable: Bool { status == "reachable" }
    public var canLaunch: Bool { isReachable && access != "read-only" }

    public static let local = T3Machine(
        environmentId: nil, label: (SCDynamicStoreCopyComputerName(nil, nil) as String?) ?? "This Mac", status: "reachable", access: nil
    )
}

public struct T3Inventory: Codable, Sendable {
    public var machines: [T3Machine]
    public var projects: [ProjectRef]

    public init(machines: [T3Machine] = [.local], projects: [ProjectRef] = []) {
        self.machines = machines
        self.projects = projects
    }

    mutating func setLinkedStatus(_ status: String) {
        for index in machines.indices where machines[index].id != nil {
            machines[index].status = status
        }
    }

    mutating func apply(_ update: T3InventoryUpdate) {
        switch update {
        case .linkedMachines(let linked):
            guard let linked else {
                setLinkedStatus("unavailable")
                return
            }
            machines = [.local] + linked
            let linkedIDs = Set(linked.compactMap(\.id))
            projects.removeAll { project in
                guard let id = project.environmentID else { return false }
                return !linkedIDs.contains(id)
            }
        case .projects(let machine, let rows):
            guard let index = machines.firstIndex(where: { $0.id == machine.id }) else { return }
            machines[index] = machine
            guard let rows else { return }
            projects.removeAll { $0.environmentID == machine.id }
            projects.append(contentsOf: rows.filter { !$0.isT3Placeholder })
        }
    }
}

public enum T3InventoryUpdate: Sendable {
    /// A failed listing leaves known links in place.
    case linkedMachines([T3Machine]?)
    /// A failed project list leaves the machine's previous projects in place.
    case projects(machine: T3Machine, rows: [ProjectRef]?)
}

/// Uses the external MCP tools exposed by the local T3 server. T3 forwards
/// calls with an environmentId through its existing peer link.
public struct T3CodeService: Sendable {
    private static let localTransport = URLSessionTransport(
        session: URLSession(configuration: .ephemeral, delegate: NoRedirects(), delegateQueue: nil)
    )

    private let executable: String?
    private let runner: any ProcessRunner
    private let transport: any HTTPTransport
    private let home: URL

    public init(
        executable: String? = ExecutableLocator.find("t3"),
        runner: any ProcessRunner = SystemProcessRunner(timeout: 2),
        transport: (any HTTPTransport)? = nil,
        home: URL = defaultHome()
    ) {
        self.executable = executable
        self.runner = runner
        self.transport = transport ?? Self.localTransport
        self.home = home
    }

    public static func defaultHome() -> URL {
        let path = ProcessInfo.processInfo.environment["T3CODE_HOME"].flatMap { $0.isEmpty ? nil : $0 }
        return path.map { URL(fileURLWithPath: $0, isDirectory: true) }
            ?? FileManager.default.homeDirectoryForCurrentUser.appending(path: ".t3", directoryHint: .isDirectory)
    }

    private struct EnvironmentLinks: Decodable { let links: [T3Machine] }

    struct ProjectPage: Decodable {
        struct Row: Decodable {
            let id: String
            let title: String
            let workspaceRoot: String
            let repositoryIdentity: [String: JSONValue]?
            let archivedAt: String?
            let deletedAt: String?
        }

        let projects: [Row]
        let nextCursor: Int?

        func refs(environmentID: String?) -> [ProjectRef] {
            projects.compactMap { row in
                guard row.archivedAt == nil, row.deletedAt == nil, !row.id.isEmpty, !row.workspaceRoot.isEmpty else { return nil }
                // For a remote path only use T3's repository metadata.
                let local = environmentID == nil ? ProjectRef(path: row.workspaceRoot) : nil
                let canonicalKey: String?
                if case .string(let key) = row.repositoryIdentity?["canonicalKey"] { canonicalKey = key }
                else { canonicalKey = nil }
                return ProjectRef(name: row.title, path: row.workspaceRoot,
                                  isGitRepo: row.repositoryIdentity != nil || local?.isGitRepo == true,
                                  lastActivity: local?.lastActivity, projectID: row.id, environmentID: environmentID,
                                  repositoryCanonicalKey: canonicalKey)
            }
        }
    }

    public func refreshInventory(publish: @escaping @Sendable (T3InventoryUpdate) async -> Void) async {
        // Separate MCP sessions let the local list finish while T3 probes a peer.
        async let local: Void = refreshProjects(on: .local, timeout: 3, publish: publish)
        async let linked: Void = refreshLinkedMachines(publish: publish)
        _ = await (local, linked)
    }

    private func refreshLinkedMachines(publish: @escaping @Sendable (T3InventoryUpdate) async -> Void) async {
        let start = ContinuousClock.now
        let links: [T3Machine]
        do {
            links = try await withSession(operate: false, timeout: 3) { session in
                try await session.call("t3_environment_links", [:], as: EnvironmentLinks.self, timeout: 15).links
            }.filter { $0.id != nil }
        } catch {
            t3Log.error("environment links failed after \(String(describing: start.duration(to: .now)), privacy: .public): \(String(describing: error), privacy: .public)")
            await publish(.linkedMachines(nil))
            return
        }
        let elapsed = String(describing: start.duration(to: .now))
        t3Log.debug("environment links: \(links.count) linked machines in \(elapsed, privacy: .public)")
        let machines = links.map { machine in
            var pending = machine
            pending.status = machine.isReachable ? "checking" : "unavailable"
            return pending
        }
        await publish(.linkedMachines(machines))
        await withTaskGroup(of: Void.self) { group in
            for machine in links {
                if machine.isReachable {
                    group.addTask { await refreshProjects(on: machine, timeout: 12, publish: publish) }
                } else {
                    t3Log.debug("project list \(machine.label, privacy: .public) skipped: unavailable after \(elapsed, privacy: .public)")
                }
            }
        }
    }

    private func refreshProjects(on machine: T3Machine, timeout: TimeInterval,
                                 publish: @Sendable (T3InventoryUpdate) async -> Void) async {
        let start = ContinuousClock.now
        do {
            let projects = try await withSession(operate: false, timeout: 3) { session in
                try await session.projects(environmentID: machine.id, timeout: timeout)
            }
            t3Log.debug("project list \(machine.label, privacy: .public): \(projects.count) projects in \(String(describing: start.duration(to: .now)), privacy: .public)")
            await publish(.projects(machine: machine, rows: projects))
        } catch {
            t3Log.error("project list \(machine.label, privacy: .public) failed after \(String(describing: start.duration(to: .now)), privacy: .public): \(String(describing: error), privacy: .public)")
            var failed = machine
            if machine.id != nil { failed.status = "unavailable" }
            await publish(.projects(machine: failed, rows: nil))
        }
    }

    static func launchArguments(_ command: NativeLaunchCommand) throws -> [String: JSONValue] {
        let workspace = command.workspace
        guard workspace.kind == .project, let environmentID = workspace.environmentID, !environmentID.isEmpty,
              let projectID = workspace.projectID, !projectID.isEmpty else {
            throw LaunchError.failed("Choose a registered T3 project on the linked machine.")
        }
        let title = command.prompt.split(whereSeparator: \.isNewline).first.map {
            String($0.trimmingCharacters(in: .whitespaces).prefix(80))
        }
        var arguments: [String: JSONValue] = [
            "environmentId": .string(environmentID), "projectId": .string(projectID),
            "title": .string(title.flatMap { $0.isEmpty ? nil : $0 } ?? "JevBar task"),
            "message": .string(command.prompt), "generateTitle": .bool(true),
            "clientRequestId": .string(command.idempotencyKey),
        ]
        if let binding = command.binding, let provider = binding.providerInstanceID ?? binding.harnessID,
           let model = binding.model {
            var selection: [String: JSONValue] = ["instanceId": .string(provider), "model": .string(model)]
            if let options = binding.options, !options.isEmpty {
                selection["options"] = .array(options.sorted(by: { $0.key < $1.key }).map { key, value in
                    let option: JSONValue
                    switch value {
                    case "true": option = .bool(true)
                    case "false": option = .bool(false)
                    default: option = .string(value)
                    }
                    return .object(["id": .string(key), "value": option])
                })
            }
            arguments["modelSelection"] = .object(selection)
        }
        if workspace.strategy == .worktree {
            var strategy: [String: JSONValue] = ["type": .string("worktree"), "baseRef": .string(workspace.baseRef ?? "HEAD")]
            if let branch = command.branch, !branch.isEmpty { strategy["branch"] = .string(branch) }
            arguments["workspaceStrategy"] = .object(strategy)
        }
        return arguments
    }

    func launch(_ command: NativeLaunchCommand) async throws -> LaunchResult {
        let args = try Self.launchArguments(command)
        let launched = try await withSession(operate: true, timeout: 35) { session in
            do {
                return try await session.startThread(args)
            } catch LaunchError.failed(let message) where args["modelSelection"] == nil
                && message.contains("the project has no default model") {
                // T3 returns this before it creates a thread. Choose from the linked machine's catalog.
                var fallback = args
                guard let environment = args["environmentId"] else { throw LaunchError.failed(message) }
                let capabilities = try await session.call("orchestrator_capabilities",
                    ["environmentId": environment], as: Capabilities.self)
                guard let model = capabilities.preferredModel else { throw LaunchError.failed(message) }
                fallback["modelSelection"] = .object(model)
                return try await session.startThread(fallback)
            }
        }
        let observed = launched.modelSelection.map { model in
            HostBinding(providerInstanceID: model.instanceId, model: model.model,
                        options: model.options.map { options in
                            Dictionary(options.map { ($0.id, $0.text) }, uniquingKeysWith: { _, latest in latest })
                        })
        }
        return LaunchResult(hostThreadID: launched.threadId,
                            focusURL: Self.focusLink(launched.link, environmentID: command.workspace.environmentID,
                                                     threadID: launched.threadId),
                            observedBinding: T3CodeLauncher.observed(observed, requested: command.binding),
                            projectPath: nil)
    }

    private static func focusLink(_ link: String?, environmentID: String?, threadID: String) -> String? {
        if let link, let url = URL(string: link), url.host != nil,
           ["https", "http", "t3code", "t3code-dev"].contains(url.scheme) {
            return url.absoluteString
        }
        // Peers return Markdown thread chips. The desktop app registers t3code://threads.
        let allowed = CharacterSet(charactersIn: "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")
        guard let environment = environmentID?.addingPercentEncoding(withAllowedCharacters: allowed),
              let thread = threadID.addingPercentEncoding(withAllowedCharacters: allowed) else { return nil }
        return "t3code://threads/\(environment)/\(thread)"
    }

    private struct Capabilities: Decodable {
        struct Provider: Decodable {
            struct Model: Decodable {
                let id: String
                let favorite: Bool?
            }

            let providerInstanceId: String
            let canRunChildTask: Bool
            let models: [Model]
        }

        let providers: [Provider]

        var preferredModel: [String: JSONValue]? {
            let choices = providers.filter(\.canRunChildTask).flatMap { provider in
                provider.models.map { (provider.providerInstanceId, $0) }
            }
            guard let (provider, model) = choices.first(where: { $0.1.favorite == true }) ?? choices.first else { return nil }
            return ["instanceId": .string(provider), "model": .string(model.id)]
        }
    }

    private struct ThreadLaunch: Decodable, Sendable {
        struct Selection: Decodable {
            struct Option: Decodable {
                let id: String
                let value: JSONValue
                var text: String {
                    if case .bool(let flag) = value { return String(flag) }
                    return value.display
                }
            }

            let instanceId: String
            let model: String
            let options: [Option]?
        }

        let threadId: String
        let link: String?
        let modelSelection: Selection?
    }

    private struct Runtime: Decodable { let origin: URL }
    private struct Credential: Decodable {
        let sessionId: String
        let token: String
    }

    private func endpoint() throws -> URL {
        let file = home.appending(path: "userdata/server-runtime.json")
        guard let data = try? Data(contentsOf: file), let runtime = try? JSONDecoder().decode(Runtime.self, from: data),
              ["http", "https"].contains(runtime.origin.scheme),
              ["127.0.0.1", "localhost", "[::1]"].contains(runtime.origin.host),
              runtime.origin.user == nil, runtime.origin.password == nil else {
            throw LaunchError.hostUnavailable("The local T3 Code server is unavailable.")
        }
        return runtime.origin.appending(path: "mcp")
    }

    private func withSession<T: Sendable>(
        operate: Bool, timeout: TimeInterval, run: (Session) async throws -> T
    ) async throws -> T {
        guard let executable else { throw LaunchError.hostUnavailable("T3 Code CLI not found.") }
        let url = try endpoint()
        // Check the running server before asking the CLI for a short-lived bearer.
        let probe = try await transport.send(HTTPRequest(method: "GET", url: url, timeout: min(timeout, 1)))
        guard probe.status == 401 else {
            throw LaunchError.hostUnavailable("The local T3 Code server did not advertise MCP authentication.")
        }
        var args = ["auth", "session", "issue", "--base-dir", home.path, "--subject", "mcp-client",
                    "--scope", "orchestration:read", "--ttl", "2m", "--label", "JevBar", "--json"]
        if operate { args += ["--scope", "orchestration:operate"] }
        let result = try await runner.run(executable, args)
        if !result.succeeded {
            t3Log.error("auth session issue exit=\(result.exitCode) err=\(result.stderr.prefix(300), privacy: .public)")
        }
        guard result.succeeded, let auth = try? JSONDecoder().decode(Credential.self, from: Data(result.stdout.utf8)) else {
            throw LaunchError.failed("T3 Code could not issue a JevBar session.")
        }
        var session = Session(url: url, transport: transport, token: auth.token, timeout: timeout)
        let outcome: Result<T, Error>
        do {
            try await session.initialize()
            outcome = .success(try await run(session))
        } catch {
            outcome = .failure(error)
        }
        // Await cleanup even when a refresh or launch was cancelled.
        await Task.detached {
            await session.close()
            _ = try? await runner.run(executable, ["auth", "session", "revoke", "--base-dir", home.path, auth.sessionId])
        }.value
        return try outcome.get()
    }

    private struct Session: Sendable {
        let url: URL
        let transport: any HTTPTransport
        let token: String
        let timeout: TimeInterval
        var id: String?
        var version: String?

        var headers: [String: String] {
            var headers = ["Authorization": "Bearer \(token)", "Content-Type": "application/json",
                           "Accept": "application/json, text/event-stream"]
            headers["Mcp-Session-Id"] = id
            headers["Mcp-Protocol-Version"] = version
            return headers
        }

        mutating func initialize() async throws {
            let requestID = UUID().uuidString
            let response = try await send("initialize", id: requestID, params: [
                "protocolVersion": .string("2025-06-18"),
                "clientInfo": .object(["name": .string("JevBar"), "version": .string("1")]),
                "capabilities": .object([:]),
            ])
            id = response.headers["mcp-session-id"]
            let envelope: Envelope<Initialization> = try Self.decode(response, id: requestID)
            version = try envelope.value().protocolVersion
            _ = try await send("notifications/initialized")
        }

        func close() async {
            guard id != nil else { return }
            _ = try? await transport.send(HTTPRequest(method: "DELETE", url: url, headers: headers, timeout: 1))
        }

        func projects(environmentID: String?, timeout: TimeInterval) async throws -> [ProjectRef] {
            var cursor = 0
            var projects: [ProjectRef] = []
            let clock = ContinuousClock()
            let deadline = clock.now + .seconds(timeout)
            repeat {
                let remaining = clock.now.duration(to: deadline)
                guard remaining > .zero else { throw URLError(.timedOut) }
                var args: [String: JSONValue] = ["cursor": .number(Double(cursor)), "limit": .number(100)]
                args["environmentId"] = environmentID.map(JSONValue.string)
                let seconds = Double(remaining.components.seconds) + Double(remaining.components.attoseconds) / 1e18
                let page = try await call("t3_project_list", args, as: ProjectPage.self, timeout: seconds)
                projects += page.refs(environmentID: environmentID)
                guard let next = page.nextCursor, next > cursor else { break }
                cursor = next
            } while true
            return projects
        }

        func startThread(_ arguments: [String: JSONValue]) async throws -> ThreadLaunch {
            // Retry a lost reply with the original credential and client request ID.
            do {
                return try await call("t3_thread_launch", arguments, as: ThreadLaunch.self)
            } catch let error as URLError where error.code == .networkConnectionLost || error.code == .timedOut {
                return try await call("t3_thread_launch", arguments, as: ThreadLaunch.self)
            }
        }

        func call<T: Decodable>(_ name: String, _ arguments: [String: JSONValue], as: T.Type,
                                timeout: TimeInterval? = nil) async throws -> T {
            let id = UUID().uuidString
            let response = try await send("tools/call", id: id, params: [
                "name": .string(name), "arguments": .object(arguments),
            ], timeout: timeout)
            let envelope: Envelope<ToolReply<T>> = try Self.decode(response, id: id)
            let reply = try envelope.value()
            if reply.isError == true {
                let message = reply.content?.compactMap(\.text).first
                let failure = message.flatMap { try? JSONDecoder().decode(Failure.self, from: Data($0.utf8)) }
                throw LaunchError.failed(failure?.message ?? message ?? "T3 Code declined \(name).")
            }
            guard let result = reply.structuredContent else {
                throw LaunchError.failed("T3 Code returned no result for \(name).")
            }
            return result
        }

        private func send(_ method: String, id: String? = nil, params: [String: JSONValue]? = nil,
                          timeout: TimeInterval? = nil) async throws -> HTTPResponse {
            var body: [String: JSONValue] = ["jsonrpc": .string("2.0"), "method": .string(method)]
            body["id"] = id.map(JSONValue.string)
            body["params"] = params.map(JSONValue.object)
            let request = HTTPRequest(method: "POST", url: url, headers: headers, body: try JSONEncoder().encode(body),
                                      timeout: timeout ?? self.timeout)
            let response = try await transport.send(request)
            guard (200..<300).contains(response.status) else {
                throw LaunchError.failed("The T3 Code MCP request returned HTTP \(response.status).")
            }
            return response
        }

        private static func decode<T>(_ response: HTTPResponse, id: String) throws -> Envelope<T> {
            let decoder = JSONDecoder()
            if response.headers["content-type"]?.hasPrefix("text/event-stream") == true {
                let events = String(decoding: response.body, as: UTF8.self)
                    .replacingOccurrences(of: "\r\n", with: "\n")
                    .components(separatedBy: "\n\n")
                for event in events {
                    let data = event.split(separator: "\n").filter { $0.hasPrefix("data:") }
                        .map { $0.dropFirst(5) }.joined(separator: "\n")
                    if let reply = try? decoder.decode(Envelope<T>.self, from: Data(data.utf8)), reply.id == id { return reply }
                }
            } else if let reply = try? decoder.decode(Envelope<T>.self, from: response.body), reply.id == id {
                return reply
            }
            throw LaunchError.failed("T3 Code returned an unreadable MCP reply.")
        }

        private struct Initialization: Decodable { let protocolVersion: String }

        private struct Failure: Decodable { let message: String }
        private struct ToolReply<T: Decodable>: Decodable {
            struct Content: Decodable { let text: String? }
            let isError: Bool?
            let structuredContent: T?
            let content: [Content]?
        }

        private struct Envelope<T: Decodable>: Decodable {
            let id: String?
            let result: T?
            let error: Failure?

            func value() throws -> T {
                guard let result else { throw LaunchError.failed(error?.message ?? "T3 Code returned no MCP result.") }
                return result
            }
        }
    }

    private final class NoRedirects: NSObject, URLSessionTaskDelegate {
        func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                        newRequest request: URLRequest, completionHandler: @escaping @Sendable (URLRequest?) -> Void) {
            completionHandler(nil)
        }
    }
}
