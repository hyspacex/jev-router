import CryptoKit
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
            #expect(args["runtimeMode"] as? String == "full-access")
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
            idempotencyKey: "launch-id", branch: strategy == .worktree ? "new-branch" : nil,
            runtimeMode: .fullAccess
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
        // Only the first launch opened a session. Its token came through OAuth, not a CLI session.
        let calls = runner.calls.get()
        #expect(calls.count == 1)
        #expect(calls.allSatisfy { $0.arguments.starts(with: ["auth", "pairing", "create"]) && $0.cwd == nil })
        let revoked = transport.requests.get().filter { $0.url.path == "/oauth/mcp/revoke" }
        #expect(revoked.map { String(decoding: $0.body ?? Data(), as: UTF8.self) } == ["token=fake-token"])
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

    @Test func launchArgumentsCarryTheRuntimeModeOnlyWhenSet() throws {
        let linked = Workspace(kind: .project, projectID: "p", environmentID: "air")
        var command = NativeLaunchCommand(host: .t3Code, prompt: "Hi", workspace: linked, binding: nil, idempotencyKey: "k")
        #expect(try T3CodeService.launchArguments(command)["runtimeMode"] == nil)
        command.runtimeMode = .autoAcceptEdits
        #expect(try T3CodeService.launchArguments(command)["runtimeMode"] == .string("auto-accept-edits"))

        command.workspace = Workspace(kind: .project, path: "/repo", strategy: .root)
        command.runtimeMode = .supervised
        let local = T3CodeService.localLaunchArguments(command, projectID: "local-p")
        #expect(local["runtimeMode"] == .string("approval-required"))
        #expect(local["projectId"] == .string("local-p"))
        #expect(local["environmentId"] == nil)
    }

    @Test func parsesTheProjectIDThatProjectAddPrints() {
        #expect(T3CodeLauncher.parseProjectAdd("Added project 0f9c-12 (jev-router) at /repo.\n") == "0f9c-12")
        #expect(T3CodeLauncher.parseProjectAdd("Added project p1 (x) at /x. It also covers 2 other folders.") == "p1")
        #expect(T3CodeLauncher.parseProjectAdd("Unarchived project p2 (x) at /x.") == "p2")
        #expect(T3CodeLauncher.parseProjectAdd("") == nil)
    }

    @Test func localLaunchRegistersAnUnknownFolderThenLaunchesOverMCP() async throws {
        let home = try fakeHome()
        defer { try? FileManager.default.removeItem(at: home) }
        try Data("local-env\n".utf8).write(to: home.appending(path: "userdata/environment-id"))
        let runner = cli(projectAdd: "Added project proj-new (jev-router) at /repo.\n")
        let launches = Locked(0)
        let transport = mcp { name, args in
            if name == "t3_project_list" {
                #expect(args["environmentId"] == nil)
                return ["projects": [["id": "other", "title": "Other", "workspaceRoot": "/other"]], "nextCursor": NSNull()]
            }
            #expect(name == "t3_thread_launch")
            launches.mutate { $0 += 1 }
            #expect(args["projectId"] as? String == "proj-new")
            #expect(args["environmentId"] == nil)
            #expect(args["runtimeMode"] as? String == "auto")
            #expect(args["message"] as? String == "Fix the race\nwith tests")
            #expect(args["title"] as? String == "Fix the race")
            #expect(args["clientRequestId"] as? String == "launch-id")
            #expect(args["workspaceStrategy"] as? [String: String] == ["type": "worktree", "baseRef": "origin/main"])
            let selection = try #require(args["modelSelection"] as? [String: Any])
            #expect(selection["instanceId"] as? String == "codex")
            #expect(selection["model"] as? String == "gpt-6.2-sol")
            return ["threadId": "local-thread", "link": "[Fix](t3-thread://v2/local-env/local-thread)",
                    "modelSelection": ["instanceId": "codex", "model": "gpt-6.2-sol"]]
        }
        let service = T3CodeService(executable: "/bin/t3", runner: runner, transport: transport, home: home)
        let launcher = T3CodeLauncher(executable: "/bin/t3", runner: runner, service: service)
        let binding = HostBinding(providerInstanceID: "codex", model: "gpt-6.2-sol", options: ["reasoningEffort": "high"])
        let command = NativeLaunchCommand(
            host: .t3Code, prompt: "Fix the race\nwith tests",
            workspace: Workspace(kind: .project, path: "/repo", strategy: .worktree, baseRef: "origin/main"),
            binding: binding, idempotencyKey: "launch-id", runtimeMode: .auto
        )
        let result = try await launcher.launch(command)
        #expect(result.hostThreadID == "local-thread")
        #expect(result.projectPath == "/repo")
        #expect(result.focusURL == "t3code://threads/local-env/local-thread")
        #expect(result.observedBinding == binding)
        #expect(result.notice == nil)
        #expect(launches.get() == 1)
        let calls = runner.calls.get()
        #expect(calls.map { Array($0.arguments.prefix(2)) } == [["auth", "pairing"], ["project", "add"]])
        #expect(calls[1].arguments == ["project", "add", "--", "/repo"])
        #expect(calls[1].cwd == "/repo")
        #expect(!calls.contains { $0.arguments.first == "thread" })
    }

    @Test func scratchLaunchUsesTheProjectIDFromProjectAdd() async throws {
        let home = try fakeHome()
        defer { try? FileManager.default.removeItem(at: home) }
        let dir = home.appending(path: "Scratch").path
        let runner = cli(projectAdd: "Added project scratch-id (Scratch) at \(dir).\n")
        let transport = mcp { name, args in
            #expect(name == "t3_thread_launch")
            #expect(args["projectId"] as? String == "scratch-id")
            #expect(args["runtimeMode"] as? String == "full-access")
            #expect(args["workspaceStrategy"] == nil)
            #expect(args["scratch"] == nil)
            return ["threadId": "s1"]
        }
        let service = T3CodeService(executable: "/bin/t3", runner: runner, transport: transport, home: home)
        let launcher = T3CodeLauncher(executable: "/bin/t3", runner: runner, service: service)
        let command = NativeLaunchCommand(
            host: .t3Code, prompt: "Try something",
            workspace: Workspace(kind: .scratch, path: dir, strategy: .worktree, baseRef: "origin/main"),
            binding: nil, idempotencyKey: "launch-id", projectTitle: "Scratch", runtimeMode: .fullAccess
        )
        let result = try await launcher.launch(command)
        #expect(result.hostThreadID == "s1")
        #expect(FileManager.default.fileExists(atPath: dir))
        let calls = runner.calls.get()
        #expect(calls.contains { $0.arguments == ["project", "add", "--title", "Scratch", "--", dir] })
        #expect(!calls.contains { $0.arguments.first == "thread" })
    }

    @Test func knownLocalProjectLaunchesWithoutRegistering() async throws {
        let home = try fakeHome()
        defer { try? FileManager.default.removeItem(at: home) }
        let runner = cli()
        let transport = mcp { name, args in
            if name == "t3_project_list" {
                return ["projects": [
                    ["id": "archived", "title": "Old", "workspaceRoot": "/repo", "archivedAt": "2026-12-01T00:00:00Z"],
                    ["id": "known", "title": "Repo", "workspaceRoot": "/repo/"],
                ]]
            }
            #expect(args["projectId"] as? String == "known")
            return ["threadId": "t"]
        }
        let service = T3CodeService(executable: "/bin/t3", runner: runner, transport: transport, home: home)
        let launcher = T3CodeLauncher(executable: "/bin/t3", runner: runner, service: service)
        let command = NativeLaunchCommand(host: .t3Code, prompt: "Hi", workspace: Workspace(kind: .project, path: "/repo"),
                                          binding: nil, idempotencyKey: "k", runtimeMode: .fullAccess)
        _ = try await launcher.launch(command)
        #expect(!runner.calls.get().contains { $0.arguments.first == "project" })
    }

    @Test func aStaleProjectIDIsRegisteredAgainAndRetriedOnce() async throws {
        let home = try fakeHome()
        defer { try? FileManager.default.removeItem(at: home) }
        let runner = cli(projectAdd: "Added project fresh (Repo) at /repo.")
        let projects = Locked<[String]>([])
        let transport = mcp { name, args in
            #expect(name == "t3_thread_launch")
            let id = try #require(args["projectId"] as? String)
            projects.mutate { $0.append(id) }
            if id == "gone" { throw LaunchError.failed("Project 'gone' not found.") }
            return ["threadId": "t"]
        }
        let service = T3CodeService(executable: "/bin/t3", runner: runner, transport: transport, home: home)
        let launcher = T3CodeLauncher(executable: "/bin/t3", runner: runner, service: service)
        let command = NativeLaunchCommand(host: .t3Code, prompt: "Hi",
                                          workspace: Workspace(kind: .project, projectID: "gone", path: "/repo"),
                                          binding: nil, idempotencyKey: "k", runtimeMode: .fullAccess)
        _ = try await launcher.launch(command)
        #expect(projects.get() == ["gone", "fresh"])
    }

    @Test(arguments: [false, true])
    func unreachableMCPFallsBackToTheCLIWithANotice(serverFileExists: Bool) async throws {
        let home = try fakeHome()
        defer { try? FileManager.default.removeItem(at: home) }
        if !serverFileExists { try FileManager.default.removeItem(at: home.appending(path: "userdata/server-runtime.json")) }
        let runner = FakeRunner { call in
            call.arguments.first == "thread" ? ProcessResult(exitCode: 0, stdout: #"{"threadId":"cli-thread"}"#)
                : ProcessResult(exitCode: 0, stdout: "")
        }
        // Connection refused.
        let transport = FakeTransport { _ in throw URLError(.cannotConnectToHost) }
        let service = T3CodeService(executable: "/bin/t3", runner: runner, transport: transport, home: home)
        let launcher = T3CodeLauncher(executable: "/bin/t3", runner: runner, service: service)
        let command = NativeLaunchCommand(host: .t3Code, prompt: "Hi", workspace: Workspace(kind: .project, path: "/repo"),
                                          binding: nil, idempotencyKey: "k", runtimeMode: .fullAccess)
        let result = try await launcher.launch(command)
        #expect(result.hostThreadID == "cli-thread")
        #expect(result.notice == "Started in T3's default mode: T3 server not reachable over MCP.")
        #expect(transport.requests.get().count == (serverFileExists ? 1 : 0))
        let calls = runner.calls.get()
        #expect(calls.count == 1)
        #expect(calls[0].arguments.starts(with: ["thread", "start"]))
        #expect(calls[0].stdin == "Hi")
    }

    @Test(arguments: [
        "Child runtime mode full-access is broader than parent mode auto.",
        #"{"code":"runtime_mode_escalation_denied","message":"Child runtime mode full-access is broader than parent mode auto."}"#,
    ])
    func aRefusedModeIsRetriedOnceWithoutIt(refusal: String) async throws {
        let home = try fakeHome()
        defer { try? FileManager.default.removeItem(at: home) }
        let sent = Locked<[[String: Any]]>([])
        let transport = mcp { name, args in
            #expect(name == "t3_thread_launch")
            sent.mutate { $0.append(args) }
            if args["runtimeMode"] != nil { throw LaunchError.failed(refusal) }
            return ["threadId": "t"]
        }
        let service = T3CodeService(executable: "/bin/t3", runner: cli(), transport: transport, home: home)
        let launcher = T3CodeLauncher(executable: "/bin/t3", runner: cli(), service: service)
        let command = NativeLaunchCommand(host: .t3Code, prompt: "Hi",
                                          workspace: Workspace(kind: .project, projectID: "p", path: "/repo"),
                                          binding: nil, idempotencyKey: "k", runtimeMode: .fullAccess)
        let result = try await launcher.launch(command)
        #expect(result.notice == "T3 refused Full access, so the thread started in Auto mode.")
        #expect(sent.get().map { $0["runtimeMode"] as? String } == ["full-access", nil])
        #expect(sent.get().allSatisfy { $0["clientRequestId"] as? String == "k" })
    }

    @Test func otherLaunchErrorsAreNotRetried() async throws {
        let home = try fakeHome()
        defer { try? FileManager.default.removeItem(at: home) }
        let attempts = Locked(0)
        let transport = mcp { _, _ in
            attempts.mutate { $0 += 1 }
            throw LaunchError.failed("Provider codex is not signed in.")
        }
        let service = T3CodeService(executable: "/bin/t3", runner: cli(), transport: transport, home: home)
        let workspace = Workspace(kind: .project, projectID: "p", environmentID: "air")
        let command = NativeLaunchCommand(host: .t3Code, prompt: "Hi", workspace: workspace,
                                          binding: HostBinding(providerInstanceID: "codex", model: "m"),
                                          idempotencyKey: "k", runtimeMode: .fullAccess)
        await #expect(throws: LaunchError.failed("Provider codex is not signed in.")) { _ = try await service.launch(command) }
        #expect(attempts.get() == 1)
    }

    @Test func launchTokenComesFromOAuthWithTheChosenAccessAndIsRevoked() async throws {
        let home = try fakeHome()
        defer { try? FileManager.default.removeItem(at: home) }
        let runner = cli()
        let transport = mcp { _, _ in ["threadId": "t"] }
        let service = T3CodeService(executable: "/bin/t3", runner: runner, transport: transport, home: home)
        let command = NativeLaunchCommand(host: .t3Code, prompt: "Hi",
                                          workspace: Workspace(kind: .project, projectID: "p", environmentID: "air"),
                                          binding: nil, idempotencyKey: "k", runtimeMode: .auto)
        let result = try await service.launch(command)
        #expect(result.notice == nil)

        let requests = transport.requests.get()
        let oauth = requests.filter { $0.url.path.hasPrefix("/oauth/") }
        #expect(oauth.map(\.url.path) == ["/oauth/mcp/register", "/oauth/mcp/decision", "/oauth/mcp/token", "/oauth/mcp/revoke"])
        #expect(oauth.allSatisfy { $0.method == "POST" && $0.url.host == "127.0.0.1" && $0.url.port == 3773 })

        let register = jsonObject(try #require(oauth[0].body))
        #expect(register["client_name"] as? String == "JevBar")
        #expect(register["redirect_uris"] as? [String] == ["http://127.0.0.1/jevbar/callback"])

        let decision = jsonObject(try #require(oauth[1].body))
        let authorization = try #require(decision["authorization"] as? [String: String])
        #expect(authorization["response_type"] == "code")
        #expect(authorization["client_id"] == "client-1")
        #expect(authorization["redirect_uri"] == "http://127.0.0.1/jevbar/callback")
        #expect(authorization["code_challenge_method"] == "S256")
        #expect(authorization["resource"] == "http://127.0.0.1:3773/mcp")
        #expect(decision["decision"] as? [String: String] == ["_tag": "pairing-code", "access": "auto", "code": "pair-secret"])

        #expect(oauth[2].headers["Content-Type"] == "application/x-www-form-urlencoded")
        let form = formFields(try #require(oauth[2].body))
        #expect(form["grant_type"] == "authorization_code")
        #expect(form["code"] == "auth-code")
        #expect(form["redirect_uri"] == "http://127.0.0.1/jevbar/callback")
        #expect(form["client_id"] == "client-1")
        #expect(form["resource"] == "http://127.0.0.1:3773/mcp")
        let verifier = try #require(form["code_verifier"])
        #expect((43...128).contains(verifier.count))
        #expect(verifier.allSatisfy { $0.isLetter || $0.isNumber || "-._~".contains($0) })
        #expect(T3LaunchGrant.challenge(for: verifier) == authorization["code_challenge"])

        #expect(formFields(try #require(oauth[3].body)) == ["token": "fake-token"])
        // The token is revoked after the launch call, not before.
        let launchIndex = try #require(requests.firstIndex { request in
            guard request.url.path == "/mcp", let body = request.body else { return false }
            return ((jsonObject(body)["params"] as? [String: Any])?["name"] as? String) == "t3_thread_launch"
        })
        #expect(requests.firstIndex { $0.url.path == "/oauth/mcp/revoke" }! > launchIndex)
        let calls = runner.calls.get()
        #expect(calls.map(\.arguments) == [["auth", "pairing", "create", "--base-dir", home.path, "--ttl", "2m",
                                             "--label", "JevBar sign-in", "--json",
                                             "--scope", "orchestration:read", "--scope", "orchestration:operate",
                                             "--scope", "settings:write", "--scope", "source-control:write"]])
    }

    @Test func theClientIDIsRegisteredOncePerServer() async throws {
        let home = try fakeHome()
        defer { try? FileManager.default.removeItem(at: home) }
        let transport = mcp { _, _ in ["threadId": "t"] }
        let service = T3CodeService(executable: "/bin/t3", runner: cli(), transport: transport, home: home)
        let command = NativeLaunchCommand(host: .t3Code, prompt: "Hi",
                                          workspace: Workspace(kind: .project, projectID: "p", environmentID: "air"),
                                          binding: nil, idempotencyKey: "k", runtimeMode: .fullAccess)
        _ = try await service.launch(command)
        _ = try await service.launch(command)
        let paths = transport.requests.get().map(\.url.path)
        #expect(paths.filter { $0 == "/oauth/mcp/register" }.count == 1)
        #expect(paths.filter { $0 == "/oauth/mcp/token" }.count == 2)
    }

    @Test(arguments: [FakeOAuth.missing, .wrongState, .denied, .noToken])
    func anOAuthFailureFallsBackToACLISessionWithANotice(oauth: FakeOAuth) async throws {
        let home = try fakeHome()
        defer { try? FileManager.default.removeItem(at: home) }
        let runner = cli()
        let modes = Locked<[String?]>([])
        let transport = mcp(oauth: oauth) { _, args in
            modes.mutate { $0.append(args["runtimeMode"] as? String) }
            // What T3 says to a CLI session outside any thread.
            if args["runtimeMode"] != nil {
                throw LaunchError.failed("Child runtime mode full-access is broader than parent mode approval-required.")
            }
            return ["threadId": "t"]
        }
        let service = T3CodeService(executable: "/bin/t3", runner: runner, transport: transport, home: home)
        let command = NativeLaunchCommand(host: .t3Code, prompt: "Hi",
                                          workspace: Workspace(kind: .project, projectID: "p", environmentID: "air"),
                                          binding: nil, idempotencyKey: "k", runtimeMode: .fullAccess)
        let result = try await service.launch(command)
        #expect(result.hostThreadID == "t")
        #expect(result.notice == "T3 didn't grant Full access, so the thread started in Supervised mode.")
        #expect(modes.get() == ["full-access", nil])
        let calls = runner.calls.get().map { Array($0.arguments.prefix(3)) }
        #expect(calls.contains(["auth", "session", "issue"]))
        #expect(calls.contains(["auth", "session", "revoke"]))
        // A pairing code that was never used is revoked.
        if oauth == .wrongState || oauth == .denied {
            #expect(runner.calls.get().contains { $0.arguments == ["auth", "pairing", "revoke", "--base-dir", home.path, "pair-1"] })
        }
        // No token was granted, so there is nothing to revoke over OAuth.
        #expect(!transport.requests.get().contains { $0.url.path == "/oauth/mcp/revoke" })
    }

    @Test func readSessionsStillUseTheCLI() async throws {
        let home = try fakeHome()
        defer { try? FileManager.default.removeItem(at: home) }
        let runner = cli()
        let transport = mcp { _, _ in ["projects": []] }
        let service = T3CodeService(executable: "/bin/t3", runner: runner, transport: transport, home: home)
        await service.refreshInventory { _ in }
        #expect(!transport.requests.get().contains { $0.url.path.hasPrefix("/oauth/") })
        #expect(!runner.calls.get().contains { $0.arguments.starts(with: ["auth", "pairing"]) })
    }

    private func formFields(_ body: Data) -> [String: String] {
        var fields: [String: String] = [:]
        for pair in String(decoding: body, as: UTF8.self).split(separator: "&") {
            let parts = pair.split(separator: "=", maxSplits: 1).map { String($0).removingPercentEncoding ?? String($0) }
            fields[parts[0]] = parts.count > 1 ? parts[1] : ""
        }
        return fields
    }

    private func fakeHome() throws -> URL {
        let folder = FileManager.default.temporaryDirectory.appending(path: UUID().uuidString)
        let userdata = folder.appending(path: "userdata")
        try FileManager.default.createDirectory(at: userdata, withIntermediateDirectories: true)
        try Data(#"{"origin":"http://127.0.0.1:3773"}"#.utf8).write(to: userdata.appending(path: "server-runtime.json"))
        return folder
    }

    private func cli(projectAdd: String = "") -> FakeRunner {
        FakeRunner { call in
            if call.arguments.starts(with: ["auth", "session", "issue"]) {
                return ProcessResult(exitCode: 0, stdout: #"{"sessionId":"local-credential","token":"fake-token"}"#)
            }
            if call.arguments.starts(with: ["auth", "pairing", "create"]) {
                return ProcessResult(exitCode: 0, stdout: #"{"id":"pair-1","credential":"pair-secret","label":"JevBar sign-in","scopes":[],"expiresAt":"2026-12-09T00:02:00Z"}"#)
            }
            if call.arguments.starts(with: ["project", "add"]) {
                return ProcessResult(exitCode: 0, stdout: projectAdd)
            }
            return ProcessResult(exitCode: 0, stdout: "")
        }
    }

    private func mcp(oauth: FakeOAuth = .works,
                     tool: @escaping @Sendable (String, [String: Any]) throws -> [String: Any]) -> FakeTransport {
        let sessions = Locked(Set<String>())
        return FakeTransport { request in
            if request.method == "GET" { return json([:], status: 401) }
            if request.url.path.hasPrefix("/oauth/") { return oauth.reply(to: request) }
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

/// T3's MCP OAuth endpoints. A working server grants "fake-token", the same
/// bearer the CLI fake issues, so the MCP fake accepts either.
enum FakeOAuth: Sendable, CustomTestStringConvertible {
    case works, missing, wrongState, denied, noToken

    var testDescription: String { "\(self)" }

    func reply(to request: HTTPRequest) -> HTTPResponse {
        switch request.url.path {
        case "/oauth/mcp/register":
            return self == .missing ? json(["error": "not_found"], status: 404) : json(["client_id": "client-1"], status: 201)
        case "/oauth/mcp/decision":
            let body = jsonObject(request.body ?? Data())
            let state = ((body["authorization"] as? [String: Any])?["state"] as? String) ?? ""
            let redirect: String
            switch self {
            case .wrongState: redirect = "http://127.0.0.1/jevbar/callback?code=auth-code&state=other"
            case .denied: redirect = "http://127.0.0.1/jevbar/callback?error=access_denied&error_description=Pairing%20code%20expired&state=\(state)"
            default: redirect = "http://127.0.0.1/jevbar/callback?code=auth-code&state=\(state)&iss=http%3A%2F%2F127.0.0.1%3A3773"
            }
            return json(["redirectTo": redirect])
        case "/oauth/mcp/token":
            if self == .noToken { return json(["error": "invalid_grant", "error_description": "Code already used"], status: 400) }
            let form = String(decoding: request.body ?? Data(), as: UTF8.self)
            guard form.contains("code=auth-code"), form.contains("code_verifier=") else { return json(["error": "invalid_request"], status: 400) }
            return json(["access_token": "fake-token", "token_type": "Bearer", "expires_in": 2_592_000, "scope": "mcp"])
        case "/oauth/mcp/revoke":
            return HTTPResponse(status: 200, body: Data())
        default:
            return json([:], status: 404)
        }
    }
}
