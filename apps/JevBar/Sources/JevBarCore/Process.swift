import Foundation

public struct ProcessResult: Sendable, Hashable {
    public var exitCode: Int32
    public var stdout: String
    public var stderr: String

    public init(exitCode: Int32, stdout: String, stderr: String = "") {
        self.exitCode = exitCode
        self.stdout = stdout
        self.stderr = stderr
    }

    public var succeeded: Bool { exitCode == 0 }
}

/// Runs a child process. Launchers only talk to the outside world through this
/// (and `HTTPTransport`), so tests can check exact argv without starting sessions.
public protocol ProcessRunner: Sendable {
    func run(_ executable: String, _ arguments: [String], stdin: String?, cwd: String?) async throws -> ProcessResult
}

extension ProcessRunner {
    public func run(_ executable: String, _ arguments: [String]) async throws -> ProcessResult {
        try await run(executable, arguments, stdin: nil, cwd: nil)
    }
}

public struct SystemProcessRunner: ProcessRunner {
    public var timeout: TimeInterval

    public init(timeout: TimeInterval = 30) {
        self.timeout = timeout
    }

    public func run(_ executable: String, _ arguments: [String], stdin: String?, cwd: String?) async throws -> ProcessResult {
        let timeout = self.timeout
        return try await withCheckedThrowingContinuation { continuation in
            DispatchQueue.global(qos: .userInitiated).async {
                let process = Process()
                process.executableURL = URL(fileURLWithPath: executable)
                process.arguments = arguments
                if let cwd { process.currentDirectoryURL = URL(fileURLWithPath: cwd) }
                // GUI apps start with a bare PATH; child tools (t3 spawns node, git) need the usual one.
                var env = ProcessInfo.processInfo.environment
                env["PATH"] = ExecutableLocator.searchPath(env["PATH"]).joined(separator: ":")
                process.environment = env

                let out = Pipe(), err = Pipe(), input = Pipe()
                process.standardOutput = out
                process.standardError = err
                process.standardInput = stdin == nil ? FileHandle.nullDevice : input
                do {
                    try process.run()
                } catch {
                    continuation.resume(throwing: error)
                    return
                }
                if let stdin {
                    input.fileHandleForWriting.write(Data(stdin.utf8))
                    try? input.fileHandleForWriting.close()
                }
                let killer = DispatchWorkItem { if process.isRunning { process.terminate() } }
                DispatchQueue.global().asyncAfter(deadline: .now() + timeout, execute: killer)
                // Read before waiting so a full pipe cannot deadlock the child.
                let outData = out.fileHandleForReading.readDataToEndOfFile()
                let errData = err.fileHandleForReading.readDataToEndOfFile()
                process.waitUntilExit()
                killer.cancel()
                continuation.resume(returning: ProcessResult(
                    exitCode: process.terminationStatus,
                    stdout: String(decoding: outData, as: UTF8.self),
                    stderr: String(decoding: errData, as: UTF8.self)
                ))
            }
        }
    }
}

public enum ExecutableLocator {
    static let extraDirectories: [String] = {
        let home = FileManager.default.homeDirectoryForCurrentUser.path
        return ["\(home)/.local/bin", "\(home)/.t3/bin", "/opt/homebrew/bin", "/usr/local/bin", "\(home)/.bun/bin", "\(home)/.npm-global/bin"]
    }()

    static func searchPath(_ path: String?) -> [String] {
        var dirs = (path ?? "/usr/bin:/bin:/usr/sbin:/sbin").split(separator: ":").map(String.init)
        for extra in extraDirectories where !dirs.contains(extra) { dirs.append(extra) }
        return dirs
    }

    /// First executable named `name` on PATH plus the usual user tool folders.
    public static func find(_ name: String, environment: [String: String] = ProcessInfo.processInfo.environment) -> String? {
        if name.contains("/") { return FileManager.default.isExecutableFile(atPath: name) ? name : nil }
        for dir in searchPath(environment["PATH"]) {
            let candidate = (dir as NSString).appendingPathComponent(name)
            if FileManager.default.isExecutableFile(atPath: candidate) { return candidate }
        }
        return nil
    }
}

/// Opens URLs (deep links, dashboard). AppKit's NSWorkspace in the app; a recorder in tests.
public protocol URLOpener: Sendable {
    func open(_ url: URL) async -> Bool
}
