import Foundation
import Testing
@testable import JevBarCore

private let linksJSON = """
{"links":[
  {"environmentId":"air","label":"Harry’s MacBook Air","status":"reachable","access":"full-access","urls":["https://air.example"]},
  {"environmentId":"mini","label":"Mac mini","status":"unreachable","access":"read-only"}
]}
"""

private let projectJSON = """
{"projects":[
  {"id":"mcp:project","title":"jev-router","workspaceRoot":"/repo","repositoryIdentity":{"displayName":"jev-router","canonicalKey":"github.com/example/jev-router"},"archivedAt":null,"deletedAt":null},
  {"id":"archived","title":"Archived","workspaceRoot":"/archive","archivedAt":"2026-12-01T00:00:00Z"},
  {"id":"deleted","title":"Deleted","workspaceRoot":"/deleted","deletedAt":"2026-12-01T00:00:00Z"}
],"nextCursor":100}
"""

@Suite("T3 Code linked machines")
struct T3CodeServiceTests {
    @Test func parsesActiveProjectsWithoutConfusingPathsAcrossMachines() throws {
        let page = try JSONDecoder().decode(T3CodeService.ProjectPage.self, from: Data(projectJSON.utf8))
        let remote = try #require(page.refs(environmentID: "air").only)
        let local = try #require(page.refs(environmentID: nil).only)
        #expect(page.nextCursor == 100)
        #expect(remote.projectID == "mcp:project")
        #expect(remote.name == "jev-router")
        #expect(remote.isGitRepo)
        #expect(remote.path == local.path)
        #expect(remote.id != local.id)
        #expect(remote.environmentID == "air")
        #expect(remote.repositoryCanonicalKey == "github.com/example/jev-router")
        #expect(local.repositoryCanonicalKey == remote.repositoryCanonicalKey)
    }

    @Test func listsBothMachinesAndFollowsProjectCursors() async throws {
        let home = try fakeHome()
        defer { try? FileManager.default.removeItem(at: home) }
        let runner = cli()
        let transport = mcp { name, args in
            if name == "t3_environment_links" {
                #expect(args.isEmpty)
                return jsonObject(Data(linksJSON.utf8))
            }
            #expect(name == "t3_project_list")
            let id = args["environmentId"] as? String
            #expect(id == nil || id == "air")
            if args["cursor"] as? Int == 100 {
                return ["projects": [], "nextCursor": NSNull()]
            }
            return jsonObject(Data(projectJSON.utf8))
        }
        let service = T3CodeService(executable: "/bin/t3", runner: runner, transport: transport, home: home)
        let snapshot = Locked(T3Inventory())
        await service.refreshInventory { update in snapshot.mutate { $0.apply(update) } }
        let inventory = snapshot.get()
        #expect(inventory.machines.map(\.id) == [nil, "air", "mini"])
        #expect(inventory.machines.dropFirst().map(\.label) == ["Harry’s MacBook Air", "Mac mini"])
        #expect(inventory.machines.map(\.isReachable) == [true, true, false])
        #expect(inventory.machines.last?.access == "read-only")
        #expect(Set(inventory.projects.map(\.environmentID)) == [nil, "air"])
        #expect(transport.bodies(path: "/mcp").filter { $0["method"] as? String == "tools/call" }.count == 5)
        let credentials = runner.calls.get().filter { $0.arguments.starts(with: ["auth", "session", "issue"]) }
        #expect(credentials.count == 3)
        #expect(credentials.allSatisfy { !$0.arguments.contains("orchestration:operate") })
        let revocations = runner.calls.get().filter { $0.arguments.starts(with: ["auth", "session", "revoke"]) }
        #expect(revocations.count == 3)
        #expect(revocations.allSatisfy { $0.arguments.last == "local-credential" })
        let closed = transport.requests.get().filter { $0.method == "DELETE" }
        #expect(Set(closed.compactMap { $0.headers["Mcp-Session-Id"] }).count == 3)
    }

    @Test func aFailedProjectCallKeepsCachedProjectsAndRevokesItsCredential() async throws {
        let home = try fakeHome()
        defer { try? FileManager.default.removeItem(at: home) }
        let runner = cli()
        let transport = mcp { name, args in
            if name == "t3_environment_links" { return jsonObject(Data(linksJSON.utf8)) }
            if args["environmentId"] as? String == "air" { throw URLError(.timedOut) }
            return ["projects": []]
        }
        let air = T3Machine(environmentId: "air", label: "MacBook Air", status: "unavailable", access: "full-access")
        let remote = ProjectRef(name: "Router", path: "/air/router", isGitRepo: true, projectID: "remote", environmentID: "air")
        let service = T3CodeService(executable: "/bin/t3", runner: runner, transport: transport, home: home)
        let snapshot = Locked(T3Inventory(machines: [.local, air], projects: [remote]))
        await service.refreshInventory { update in snapshot.mutate { $0.apply(update) } }
        #expect(snapshot.get().machines.first { $0.id == "air" }?.status == "unavailable")
        #expect(snapshot.get().projects == [remote])
        #expect(runner.calls.get().filter { $0.arguments.starts(with: ["auth", "session", "revoke"]) }.count == 3)
        #expect(transport.requests.get().filter { $0.method == "DELETE" }.count == 3)
    }

    @Test func localCLIUsesProjectFolderAndProjectID() {
        let workspace = Workspace(kind: .project, projectID: "local-project", path: "/repo", strategy: .root)
        let command = NativeLaunchCommand(host: .t3Code, prompt: "hello", workspace: workspace,
                                          binding: nil, idempotencyKey: "launch-id")
        let arguments = T3CodeLauncher.threadStartArguments(command).arguments
        #expect(arguments.suffix(3) == ["--", "local-project", "-"])
        #expect(!arguments.contains("--worktree"))
        #expect(!arguments.contains("--branch"))
    }

    @Test(arguments: [WorkspaceStrategy.root, .worktree])
    func remoteLaunchBuildsToolRequestSkipsLocalStepsAndFocusesLink(strategy: WorkspaceStrategy) async throws {
        let home = try fakeHome()
        defer { try? FileManager.default.removeItem(at: home) }
        let remotePath = home.appending(path: "only-on-peer").path
        let runner = cli()
        let transport = mcp { name, args in
            #expect(name == "t3_thread_launch")
            #expect(args["environmentId"] as? String == "air")
            #expect(args["projectId"] as? String == "mcp:project")
            #expect(args["clientRequestId"] as? String == "launch-id")
            #expect(args["message"] as? String == "--hello\nfrom JevBar")
            #expect(args["path"] == nil)
            let selection = try #require(args["modelSelection"] as? [String: Any])
            #expect(selection["instanceId"] as? String == "codex")
            #expect(selection["model"] as? String == "test-model")
            #expect((selection["options"] as? [[String: Any]])?.first?["value"] as? Bool == true)
            if strategy == .root {
                #expect(args["workspaceStrategy"] == nil)
            } else {
                #expect(args["workspaceStrategy"] as? [String: String] == [
                    "type": "worktree", "baseRef": "origin/main", "branch": "new-branch",
                ])
            }
            return ["threadId": "mcp:launch:remote-thread", "link": "[Hello](t3-thread://v2/air/mcp:launch:remote-thread)"]
        }
        let service = T3CodeService(executable: "/bin/t3", runner: runner, transport: transport, home: home)
        let opener = RecordingOpener()
        let launcher = T3CodeLauncher(executable: "/bin/t3", runner: runner, opener: opener, service: service)
        var command = NativeLaunchCommand(
            host: .t3Code, prompt: "--hello\nfrom JevBar",
            workspace: Workspace(kind: .project, projectID: "mcp:project", environmentID: "air", path: remotePath,
                                 strategy: strategy, baseRef: strategy == .worktree ? "origin/main" : nil),
            binding: HostBinding(providerInstanceID: "codex", model: "test-model", options: ["fastMode": "true"]),
            idempotencyKey: "launch-id", branch: strategy == .worktree ? "new-branch" : nil
        )
        let result = try await launcher.launch(command)
        #expect(result.hostThreadID == "mcp:launch:remote-thread")
        #expect(result.projectPath == nil)
        await launcher.focus(threadID: result.hostThreadID, focusURL: result.focusURL, projectPath: result.projectPath)
        #expect(opener.opened.get().map(\.absoluteString) == ["t3code://threads/air/mcp%3Alaunch%3Aremote-thread"])

        for kind in [WorkspaceKind.scratch, .newProject] {
            command.workspace.kind = kind
            await #expect(throws: LaunchError.self) { _ = try await launcher.launch(command) }
        }
        #expect(!FileManager.default.fileExists(atPath: remotePath))
        let calls = runner.calls.get()
        #expect(calls.count == 2)
        #expect(calls.allSatisfy { $0.arguments.starts(with: ["auth", "session"]) && $0.cwd == nil })
        #expect(calls[0].arguments.contains("orchestration:operate"))
        #expect(calls[1].arguments.last == "local-credential")
    }

    @Test func remoteProjectWithoutADefaultUsesAnAvailableFavorite() async throws {
        let home = try fakeHome()
        defer { try? FileManager.default.removeItem(at: home) }
        let transport = mcp { name, args in
            #expect(args["environmentId"] as? String == "air")
            if name == "orchestrator_capabilities" {
                return ["providers": [
                    ["providerInstanceId": "disabled", "canRunChildTask": false, "models": [["id": "unavailable", "favorite": true]]],
                    ["providerInstanceId": "codex", "canRunChildTask": true, "models": [["id": "first"], ["id": "favorite", "favorite": true]]],
                ]]
            }
            guard let model = args["modelSelection"] as? [String: String] else {
                throw LaunchError.failed("Pass modelSelection: the project has no default model.")
            }
            #expect(model == ["instanceId": "codex", "model": "favorite"])
            #expect(args["clientRequestId"] as? String == "launch-id")
            return ["threadId": "remote-thread", "modelSelection": model]
        }
        let service = T3CodeService(executable: "/bin/t3", runner: cli(), transport: transport, home: home)
        let workspace = Workspace(kind: .project, projectID: "mcp:project", environmentID: "air")
        let command = NativeLaunchCommand(host: .t3Code, prompt: "Hello", workspace: workspace,
                                          binding: nil, idempotencyKey: "launch-id")
        let result = try await service.launch(command)
        #expect(result.observedBinding?.model == "favorite")
    }

    private func fakeHome() throws -> URL {
        let folder = FileManager.default.temporaryDirectory.appending(path: UUID().uuidString)
        let userdata = folder.appending(path: "userdata")
        try FileManager.default.createDirectory(at: userdata, withIntermediateDirectories: true)
        try Data(#"{"origin":"http://127.0.0.1:3773"}"#.utf8).write(to: userdata.appending(path: "server-runtime.json"))
        return folder
    }

    private func cli() -> FakeRunner {
        FakeRunner { call in
            if call.arguments.starts(with: ["auth", "session", "issue"]) {
                return ProcessResult(exitCode: 0, stdout: #"{"sessionId":"local-credential","token":"fake-token"}"#)
            }
            return ProcessResult(exitCode: 0, stdout: "")
        }
    }

    private func mcp(tool: @escaping @Sendable (String, [String: Any]) throws -> [String: Any]) -> FakeTransport {
        let sessions = Locked(Set<String>())
        return FakeTransport { request in
            if request.method == "GET" { return json([:], status: 401) }
            #expect(request.headers["Authorization"] == "Bearer fake-token")
            if request.method == "DELETE" { return json([:]) }
            let body = jsonObject(try #require(request.body))
            let id = body["id"] ?? NSNull()
            if body["method"] as? String == "initialize" {
                var response = json(["id": id, "result": ["protocolVersion": "2025-06-18"]])
                let session = try #require(id as? String)
                sessions.mutate { $0.insert(session) }
                response.headers["mcp-session-id"] = session
                return response
            }
            let session = try #require(request.headers["Mcp-Session-Id"])
            #expect(sessions.get().contains(session))
            #expect(request.headers["Mcp-Protocol-Version"] == "2025-06-18")
            if body["method"] as? String == "notifications/initialized" { return json([:], status: 202) }
            let params = try #require(body["params"] as? [String: Any])
            let name = try #require(params["name"] as? String)
            let args = try #require(params["arguments"] as? [String: Any])
            let result: [String: Any]
            do {
                result = ["structuredContent": try tool(name, args)]
            } catch LaunchError.failed(let message) {
                result = ["isError": true, "content": [["type": "text", "text": message]]]
            }
            let envelope = json(["id": id, "result": result])
            return HTTPResponse(status: 200, body: Data("event: message\r\ndata: \(String(decoding: envelope.body, as: UTF8.self))\r\n\r\n".utf8),
                                headers: ["content-type": "text/event-stream"])
        }
    }
}

private extension Array {
    var only: Element? { count == 1 ? self[0] : nil }
}
