import Foundation

public struct ProjectRef: Sendable, Hashable, Identifiable, Codable {
    public var name: String
    public var path: String
    public var isGitRepo: Bool
    public var lastActivity: Date?
    public var projectID: String?
    public var environmentID: String?

    public var id: String { environmentID.map { "\($0):\(projectID ?? path)" } ?? path }

    public init(
        name: String, path: String, isGitRepo: Bool, lastActivity: Date? = nil,
        projectID: String? = nil, environmentID: String? = nil
    ) {
        self.name = name
        self.path = path
        self.isGitRepo = isGitRepo
        self.lastActivity = lastActivity
        self.projectID = projectID
        self.environmentID = environmentID
    }

    public init(path: String) {
        let url = URL(fileURLWithPath: path)
        let git = FileManager.default.fileExists(atPath: url.appendingPathComponent(".git").path)
        self.init(name: url.lastPathComponent, path: url.path, isGitRepo: git, lastActivity: ContextDetector.gitActivity(at: url.path))
    }
}

/// Guesses which project the user is working in, without any permissions beyond
/// reading folder metadata. The app adds the frontmost window title when
/// Accessibility access is already granted; nothing here asks for it.
public struct ContextDetector: Sendable {
    public var projectRoots: [String]
    public var maxProjects: Int

    public init(projectRoots: [String], maxProjects: Int = 40) {
        self.projectRoots = projectRoots
        self.maxProjects = maxProjects
    }

    /// Git repos one level under each root, most recently active first.
    public func scan() -> [ProjectRef] {
        let fm = FileManager.default
        var found: [ProjectRef] = []
        for root in projectRoots {
            let rootPath = (root as NSString).expandingTildeInPath
            guard let names = try? fm.contentsOfDirectory(atPath: rootPath) else { continue }
            for name in names where !name.hasPrefix(".") {
                let path = (rootPath as NSString).appendingPathComponent(name)
                var isDir: ObjCBool = false
                guard fm.fileExists(atPath: path, isDirectory: &isDir), isDir.boolValue,
                      fm.fileExists(atPath: (path as NSString).appendingPathComponent(".git"))
                else { continue }
                found.append(ProjectRef(name: name, path: path, isGitRepo: true, lastActivity: Self.gitActivity(at: path)))
            }
        }
        found.sort { ($0.lastActivity ?? .distantPast) > ($1.lastActivity ?? .distantPast) }
        return Array(found.prefix(maxProjects))
    }

    /// Orders candidates: a project named in the frontmost window title first, then
    /// recently used in JevBar, then most recent git activity.
    public static func rank(_ candidates: [ProjectRef], recent: [String], windowTitle: String?) -> [ProjectRef] {
        var pool = candidates
        // Recently used projects may not live under a scanned root.
        for path in recent where !pool.contains(where: { $0.path == path }) {
            if FileManager.default.fileExists(atPath: path) { pool.append(ProjectRef(path: path)) }
        }
        let hinted = windowTitle.flatMap { title in matchTitle(title, in: pool) }
        return pool.sorted { a, b in
            if a.path == hinted?.path { return true }
            if b.path == hinted?.path { return false }
            let ra = recent.firstIndex(of: a.path) ?? Int.max
            let rb = recent.firstIndex(of: b.path) ?? Int.max
            if ra != rb { return ra < rb }
            return (a.lastActivity ?? .distantPast) > (b.lastActivity ?? .distantPast)
        }
    }

    /// Finds the project a window title refers to. Prefers full paths, then the
    /// longest project name that appears as a whole word ("jev-router — zsh").
    public static func matchTitle(_ title: String, in projects: [ProjectRef]) -> ProjectRef? {
        let expanded = title.replacingOccurrences(of: "~", with: FileManager.default.homeDirectoryForCurrentUser.path)
        if let byPath = projects.filter({ expanded.contains($0.path) }).max(by: { $0.path.count < $1.path.count }) {
            return byPath
        }
        let separators = CharacterSet.alphanumerics.union(CharacterSet(charactersIn: "-_.")).inverted
        let words = Set(title.lowercased().components(separatedBy: separators).filter { !$0.isEmpty })
        return projects
            .filter { words.contains($0.name.lowercased()) }
            .max { $0.name.count < $1.name.count }
    }

    /// Latest mtime among the files git touches on everyday work.
    public static func gitActivity(at path: String) -> Date? {
        let fm = FileManager.default
        let gitDir = (path as NSString).appendingPathComponent(".git")
        let files = ["HEAD", "index", "FETCH_HEAD", "logs/HEAD"].map { (gitDir as NSString).appendingPathComponent($0) }
        return files
            .compactMap { (try? fm.attributesOfItem(atPath: $0))?[.modificationDate] as? Date }
            .max()
    }

    /// `origin/main` style base for new worktrees; `HEAD` when there is no remote default.
    public static func defaultBaseRef(for path: String, runner: any ProcessRunner, git: String? = ExecutableLocator.find("git")) async -> String {
        guard let git,
              let result = try? await runner.run(git, ["-C", path, "symbolic-ref", "--short", "refs/remotes/origin/HEAD"]),
              result.succeeded
        else { return "HEAD" }
        let ref = result.stdout.trimmingCharacters(in: .whitespacesAndNewlines)
        return ref.isEmpty ? "HEAD" : ref
    }

    /// Lowercase, dash-separated folder name for a new project.
    public static func slug(_ name: String) -> String {
        let allowed = CharacterSet.alphanumerics
        let parts = name.lowercased().unicodeScalars.split { !allowed.contains($0) }.map { String(String.UnicodeScalarView($0)) }
        return parts.joined(separator: "-")
    }
}
