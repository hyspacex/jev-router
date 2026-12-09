import Foundation
@testable import JevBarCore

/// Thread-safe box for recording calls from Sendable fakes.
final class Locked<Value>: @unchecked Sendable {
    private var value: Value
    private let lock = NSLock()
    init(_ value: Value) { self.value = value }
    func get() -> Value { lock.withLock { value } }
    func mutate(_ body: (inout Value) -> Void) { lock.withLock { body(&value) } }
}

struct FakeTransport: HTTPTransport {
    let requests = Locked<[HTTPRequest]>([])
    let handler: @Sendable (HTTPRequest) throws -> HTTPResponse

    init(handler: @escaping @Sendable (HTTPRequest) throws -> HTTPResponse) {
        self.handler = handler
    }

    func send(_ request: HTTPRequest) async throws -> HTTPResponse {
        requests.mutate { $0.append(request) }
        return try handler(request)
    }

    func bodies(path: String) -> [[String: Any]] {
        requests.get()
            .filter { $0.url.path == path }
            .compactMap { $0.body.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] } }
    }
}

struct FakeRunner: ProcessRunner {
    struct Call: Equatable {
        var executable: String
        var arguments: [String]
        var stdin: String?
        var cwd: String?
    }

    let calls = Locked<[Call]>([])
    let respond: @Sendable (Call) -> ProcessResult

    init(respond: @escaping @Sendable (Call) -> ProcessResult = { _ in ProcessResult(exitCode: 0, stdout: "") }) {
        self.respond = respond
    }

    func run(_ executable: String, _ arguments: [String], stdin: String?, cwd: String?) async throws -> ProcessResult {
        let call = Call(executable: executable, arguments: arguments, stdin: stdin, cwd: cwd)
        calls.mutate { $0.append(call) }
        return respond(call)
    }
}

final class FakeSecrets: SecretStore, @unchecked Sendable {
    var values: [String: String] = [:]
    func read(service: String, account: String) -> String? { values["\(service)/\(account)"] }
    func write(_ value: String, service: String, account: String) throws { values["\(service)/\(account)"] = value }
    func delete(service: String, account: String) throws { values["\(service)/\(account)"] = nil }
}

struct RecordingOpener: URLOpener {
    let opened = Locked<[URL]>([])
    func open(_ url: URL) async -> Bool {
        opened.mutate { $0.append(url) }
        return true
    }
}

struct FakeLauncher: HostLauncher {
    let host: HostID
    let commands = Locked<[NativeLaunchCommand]>([])
    let focused = Locked<[String?]>([])
    let focusedPaths = Locked<[String?]>([])
    var result: @Sendable (NativeLaunchCommand) throws -> LaunchResult = { cmd in
        LaunchResult(hostThreadID: "thread-1", focusURL: "https://t3.example/thread-1", observedBinding: cmd.binding, projectPath: cmd.workspace.path)
    }

    func isAvailable() -> Bool { true }

    func launch(_ command: NativeLaunchCommand) async throws -> LaunchResult {
        commands.mutate { $0.append(command) }
        return try result(command)
    }

    func focus(threadID: String?, focusURL: String?, projectPath: String?) async {
        focused.mutate { $0.append(threadID) }
        focusedPaths.mutate { $0.append(projectPath) }
    }
}

func json(_ object: Any, status: Int = 200) -> HTTPResponse {
    HTTPResponse(status: status, body: try! JSONSerialization.data(withJSONObject: object))
}

func jsonObject(_ data: Data) -> [String: Any] {
    (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] ?? [:]
}

/// The §4.1 response example from docs/NATIVE_ORCHESTRATION_DESIGN.md, verbatim.
let launchResponseJSON = """
{
  "decision_id": "ndec_019b2e",
  "cache_hit": false,
  "latency_ms": 412,
  "selected": {
    "target_key": "codex_sol",
    "harness": "codex",
    "model": "gpt-6.2-sol",
    "effort": "high",
    "host_binding": {
      "provider_instance_id": "codex",
      "driver_kind": "codex",
      "model": "gpt-6.2-sol",
      "options": { "reasoningEffort": "high" }
    }
  },
  "explanation": {
    "rule": "hard_code",
    "lane": "native_hard",
    "summary": "Concurrency bug + test coverage (difficulty 2.6, harm 0.6). Spared Claude (84% 5h window); routed to Codex (38%, on pace).",
    "scores": { "difficulty": 2.6, "harm_if_wrong": 0.6, "task": "code-fix" },
    "quota_steered": true,
    "intended_target": "claude_opus"
  },
  "adaptive_effort": {
    "enabled": true,
    "effort_ladder": ["low", "medium", "high", "xhigh"],
    "cache_safe_policy": "up_only"
  },
  "alternatives": [
    { "target_key": "claude_opus", "effort": "high", "label": "Stronger (Careful)" },
    { "target_key": "antigravity_neon", "effort": "low", "label": "Faster (Quick)" }
  ],
  "quota_snapshot": [
    { "id": "codex", "label": "Codex", "pct_used": 38, "pace": "on_pace", "resets_in_sec": 7800, "picked": true },
    { "id": "antigravity", "label": "Antigravity", "pct_used": 14, "pace": "under_pace", "resets_in_sec": 14400, "picked": false },
    { "id": "claudeAgent", "label": "Claude Max", "pct_used": 84, "pace": "hot", "resets_in_sec": 4200, "picked": false }
  ]
}
"""
