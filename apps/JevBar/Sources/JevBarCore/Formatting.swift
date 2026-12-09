import Foundation

public enum Format {
    /// `2h 10m`, `45m`, `3d 4h`, `<1m`.
    public static func duration(_ seconds: Int?) -> String? {
        guard let seconds, seconds >= 0 else { return nil }
        let minutes = seconds / 60
        if minutes < 1 { return "<1m" }
        let days = minutes / 1440, hours = (minutes % 1440) / 60, mins = minutes % 60
        if days > 0 { return hours > 0 ? "\(days)d \(hours)h" : "\(days)d" }
        if hours > 0 { return mins > 0 ? "\(hours)h \(mins)m" : "\(hours)h" }
        return "\(mins)m"
    }

    /// `now`, `12m ago`, `3h ago`, `2d ago`.
    public static func ago(_ date: Date?, now: Date = Date()) -> String? {
        guard let age = age(date, now: now) else { return nil }
        return age == "now" ? age : "\(age) ago"
    }

    /// `now`, `12m`, `3h`, `2d`. The short form for tight spaces such as a row's trailing edge.
    public static func age(_ date: Date?, now: Date = Date()) -> String? {
        guard let date else { return nil }
        let s = Int(now.timeIntervalSince(date))
        if s < 60 { return "now" }
        if s < 3600 { return "\(s / 60)m" }
        if s < 86400 { return "\(s / 3600)h" }
        return "\(s / 86400)d"
    }

    /// Codex, Antigravity, Claude first, so the menu bar reads the same every time.
    public static func orderedQuota(_ entries: [QuotaEntry]) -> [QuotaEntry] {
        func rank(_ e: QuotaEntry) -> Int {
            let id = e.id.lowercased()
            if id.hasPrefix("codex") { return 0 }
            if id.hasPrefix("antigravity") { return 1 }
            if id.hasPrefix("claude") { return 2 }
            return 3
        }
        return entries.enumerated().sorted { a, b in
            let ra = rank(a.element), rb = rank(b.element)
            return ra != rb ? ra < rb : a.offset < b.offset
        }.map(\.element)
    }

    public static func quotaSetupHint(_ entries: [QuotaEntry]) -> String? {
        guard !entries.isEmpty, entries.allSatisfy({ $0.enabled == false }) else { return nil }
        return "Quota off. Turn on codexbar in the router config."
    }

    /// A status to show in place of the usage bar. Older responses can omit `status`.
    public static func quotaStatus(_ entry: QuotaEntry) -> String? {
        if entry.enabled == false { return "Quota off" }
        switch entry.status {
        case "stale": return "Quota data is stale"
        case "error": return "Couldn’t read quota"
        case nil, "fresh": return entry.pctUsed == nil ? "Quota unknown" : nil
        default: return "Quota unknown"
        }
    }

    /// The first subscription that is running hot (hot pace, or 92% or more used), in
    /// menu bar order. Stale, unknown or unreadable readings never count, so old numbers
    /// don't raise an alarm.
    public static func hotQuota(_ entries: [QuotaEntry]) -> QuotaEntry? {
        orderedQuota(entries).first { entry in
            guard quotaStatus(entry) == nil else { return false }
            return entry.paceLevel == .hot || (entry.pctUsed ?? 0) >= 92
        }
    }
}
