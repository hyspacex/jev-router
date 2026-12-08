import Foundation

/// Any JSON value. Used for fields whose shape the router may grow
/// (`explanation.scores`, proposal evidence) so a new key never breaks decoding.
public enum JSONValue: Codable, Sendable, Hashable {
    case string(String)
    case number(Double)
    case bool(Bool)
    case object([String: JSONValue])
    case array([JSONValue])
    case null

    public init(from decoder: Decoder) throws {
        let c = try decoder.singleValueContainer()
        if c.decodeNil() { self = .null }
        else if let b = try? c.decode(Bool.self) { self = .bool(b) }
        else if let n = try? c.decode(Double.self) { self = .number(n) }
        else if let s = try? c.decode(String.self) { self = .string(s) }
        else if let a = try? c.decode([JSONValue].self) { self = .array(a) }
        else { self = .object(try c.decode([String: JSONValue].self)) }
    }

    public func encode(to encoder: Encoder) throws {
        var c = encoder.singleValueContainer()
        switch self {
        case .string(let s): try c.encode(s)
        case .number(let n): try c.encode(n)
        case .bool(let b): try c.encode(b)
        case .object(let o): try c.encode(o)
        case .array(let a): try c.encode(a)
        case .null: try c.encodeNil()
        }
    }

    /// Short display form: `2.6`, `code-fix`, `true`.
    public var display: String {
        switch self {
        case .string(let s): return s
        case .number(let n):
            return n.rounded() == n ? String(Int(n)) : String(format: "%.2g", n)
        case .bool(let b): return b ? "yes" : "no"
        case .null: return "–"
        case .array(let a): return a.map(\.display).joined(separator: ", ")
        case .object(let o): return o.keys.sorted().joined(separator: ", ")
        }
    }

    public var intValue: Int? {
        switch self {
        case .number(let n): return Int(n)
        case .string(let s): return Int(s)
        default: return nil
        }
    }
}

extension KeyedDecodingContainer {
    /// Decodes an optional field, treating a type mismatch as absent.
    /// Status payloads are display-only, so one odd field must not blank the menu bar.
    func lossy<T: Decodable>(_ type: T.Type, _ key: Key) -> T? {
        (try? decodeIfPresent(type, forKey: key)) ?? nil
    }

    /// Decodes an array, dropping elements that fail to decode.
    func lossyArray<T: Decodable>(_ type: T.Type, _ key: Key) -> [T] {
        guard let raw = lossy([JSONValue].self, key) else { return [] }
        let encoder = JSONEncoder()
        let decoder = JSONDecoder()
        return raw.compactMap { value in
            guard let data = try? encoder.encode(value) else { return nil }
            return try? decoder.decode(T.self, from: data)
        }
    }
}
