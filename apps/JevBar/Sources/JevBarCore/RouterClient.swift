import Foundation
import Security

// MARK: - Transport

public struct HTTPRequest: Sendable, Hashable {
    public var method: String
    public var url: URL
    public var headers: [String: String]
    public var body: Data?
    public var timeout: TimeInterval

    public init(method: String, url: URL, headers: [String: String] = [:], body: Data? = nil, timeout: TimeInterval) {
        self.method = method
        self.url = url
        self.headers = headers
        self.body = body
        self.timeout = timeout
    }
}

public struct HTTPResponse: Sendable, Hashable {
    public var status: Int
    public var body: Data
    public var headers: [String: String]

    public init(status: Int, body: Data, headers: [String: String] = [:]) {
        self.status = status
        self.body = body
        self.headers = headers
    }
}

/// Everything network-shaped goes through this, so tests never open a socket.
public protocol HTTPTransport: Sendable {
    func send(_ request: HTTPRequest) async throws -> HTTPResponse
}

public struct URLSessionTransport: HTTPTransport {
    let session: URLSession

    public init(session: URLSession = .shared) {
        self.session = session
    }

    public func send(_ request: HTTPRequest) async throws -> HTTPResponse {
        var r = URLRequest(url: request.url, timeoutInterval: request.timeout)
        r.httpMethod = request.method
        r.httpBody = request.body
        for (k, v) in request.headers { r.setValue(v, forHTTPHeaderField: k) }
        let (data, response) = try await session.data(for: r)
        let http = response as? HTTPURLResponse
        var headers: [String: String] = [:]
        for (name, value) in http?.allHeaderFields ?? [:] {
            if let name = name as? String, let value = value as? String {
                headers[name.lowercased()] = value
            }
        }
        return HTTPResponse(status: http?.statusCode ?? 0, body: data, headers: headers)
    }
}

// MARK: - Admin token

/// Where the router admin token lives. The Keychain is the default; tests use a fake.
public protocol SecretStore: Sendable {
    func read(service: String, account: String) -> String?
    func write(_ value: String, service: String, account: String) throws
    func delete(service: String, account: String) throws
}

public struct KeychainStore: SecretStore {
    public init() {}

    public func read(service: String, account: String) -> String? {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne,
        ]
        var item: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &item) == errSecSuccess,
              let data = item as? Data,
              let text = String(data: data, encoding: .utf8)
        else { return nil }
        return text
    }

    public func write(_ value: String, service: String, account: String) throws {
        let base: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
        ]
        let data = Data(value.utf8)
        let update = SecItemUpdate(base as CFDictionary, [kSecValueData as String: data] as CFDictionary)
        if update == errSecSuccess { return }
        guard update == errSecItemNotFound else { throw KeychainError(status: update) }
        var add = base
        add[kSecValueData as String] = data
        add[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        let status = SecItemAdd(add as CFDictionary, nil)
        guard status == errSecSuccess else { throw KeychainError(status: status) }
    }

    public func delete(service: String, account: String) throws {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
        ]
        let status = SecItemDelete(query as CFDictionary)
        guard status == errSecSuccess || status == errSecItemNotFound else { throw KeychainError(status: status) }
    }
}

public struct KeychainError: Error, LocalizedError, Sendable {
    public let status: OSStatus
    public var errorDescription: String? {
        let message = SecCopyErrorMessageString(status, nil) as String? ?? "unknown"
        return "Keychain error \(status): \(message)"
    }
}

public enum TokenSource: String, Sendable {
    case keychain
    case environment
    case none
}

/// Resolves `X-Router-Admin-Token`: Keychain first, then `JEV_ROUTER_ADMIN_TOKEN`.
public struct TokenResolver: Sendable {
    public static let service = "jev-router"
    public static let account = "admin-token"
    public static let envKey = "JEV_ROUTER_ADMIN_TOKEN"

    let store: any SecretStore
    let environment: [String: String]

    public init(store: any SecretStore = KeychainStore(), environment: [String: String] = ProcessInfo.processInfo.environment) {
        self.store = store
        self.environment = environment
    }

    public func resolve() -> (token: String?, source: TokenSource) {
        if let t = store.read(service: Self.service, account: Self.account)?.trimmingCharacters(in: .whitespacesAndNewlines), !t.isEmpty {
            return (t, .keychain)
        }
        if let t = environment[Self.envKey]?.trimmingCharacters(in: .whitespacesAndNewlines), !t.isEmpty {
            return (t, .environment)
        }
        return (nil, .none)
    }

    public func save(_ token: String) throws {
        let trimmed = token.trimmingCharacters(in: .whitespacesAndNewlines)
        if trimmed.isEmpty {
            try store.delete(service: Self.service, account: Self.account)
        } else {
            try store.write(trimmed, service: Self.service, account: Self.account)
        }
    }
}

// MARK: - Client

public enum RouterError: Error, LocalizedError, Sendable, Equatable {
    case unauthorized
    case http(status: Int, detail: String)
    case decoding(String)
    case transport(String)

    public var errorDescription: String? {
        switch self {
        case .unauthorized: return "Router rejected the admin token. Set it in JevBar settings."
        case .http(let status, let detail): return "Router returned \(status): \(detail)"
        case .decoding(let what): return "Unexpected router response: \(what)"
        case .transport(let what): return "Router unreachable: \(what)"
        }
    }
}

/// Talks to jev-router's loopback native control plane.
public struct RouterClient: Sendable {
    public static let defaultBaseURL = URL(string: "http://127.0.0.1:8318")!
    public static let tokenHeader = "X-Router-Admin-Token"

    /// Seconds. Launch carries the §8.2 1.5s routing budget plus loopback overhead.
    public struct Timeouts: Sendable {
        public var launch: TimeInterval = 1.8
        public var status: TimeInterval = 2.0
        public var write: TimeInterval = 3.0
        public init() {}
    }

    public var baseURL: URL
    public var timeouts: Timeouts
    let transport: any HTTPTransport
    let tokens: TokenResolver

    public init(
        baseURL: URL = RouterClient.defaultBaseURL,
        transport: any HTTPTransport = URLSessionTransport(),
        tokens: TokenResolver = TokenResolver(),
        timeouts: Timeouts = Timeouts()
    ) {
        self.baseURL = baseURL
        self.transport = transport
        self.tokens = tokens
        self.timeouts = timeouts
    }

    public func launch(_ request: LaunchRequest) async throws -> LaunchResponse {
        try await post("/router/native/launch", request, timeout: timeouts.launch, as: LaunchResponse.self)
    }

    public func receipt(_ request: ReceiptRequest) async throws {
        _ = try await postRaw("/router/native/receipt", request, timeout: timeouts.write)
    }

    public func escalate(_ request: EscalateRequest) async throws -> EscalateResponse {
        try await post("/router/native/escalate", request, timeout: timeouts.write, as: EscalateResponse.self)
    }

    public func feedback(_ request: FeedbackRequest) async throws {
        _ = try await postRaw("/router/native/feedback", request, timeout: timeouts.write)
    }

    public func status() async throws -> StatusResponse {
        let response = try await send(method: "GET", path: "/router/native/status", body: nil, timeout: timeouts.status)
        return try decode(StatusResponse.self, response.body)
    }

    public func dashboardURL(fragment: String? = nil) -> URL {
        let path = fragment.map { "/dashboard#\($0)" } ?? "/dashboard"
        return URL(string: path, relativeTo: baseURL)!.absoluteURL
    }

    // MARK: Plumbing

    private func post<Body: Encodable, Out: Decodable>(
        _ path: String, _ body: Body, timeout: TimeInterval, as: Out.Type
    ) async throws -> Out {
        let response = try await postRaw(path, body, timeout: timeout)
        return try decode(Out.self, response.body)
    }

    private func postRaw<Body: Encodable>(_ path: String, _ body: Body, timeout: TimeInterval) async throws -> HTTPResponse {
        let data: Data
        do {
            data = try JSONEncoder().encode(body)
        } catch {
            throw RouterError.decoding("could not encode request: \(error)")
        }
        return try await send(method: "POST", path: path, body: data, timeout: timeout)
    }

    private func send(method: String, path: String, body: Data?, timeout: TimeInterval) async throws -> HTTPResponse {
        guard let url = URL(string: path, relativeTo: baseURL)?.absoluteURL else {
            throw RouterError.transport("bad URL \(baseURL)\(path)")
        }
        var headers = ["Accept": "application/json"]
        if body != nil { headers["Content-Type"] = "application/json" }
        if let token = tokens.resolve().token { headers[Self.tokenHeader] = token }
        let response: HTTPResponse
        do {
            response = try await transport.send(HTTPRequest(method: method, url: url, headers: headers, body: body, timeout: timeout))
        } catch let error as RouterError {
            throw error
        } catch {
            throw RouterError.transport(error.localizedDescription)
        }
        switch response.status {
        case 200..<300: return response
        case 401, 403: throw RouterError.unauthorized
        default: throw RouterError.http(status: response.status, detail: Self.detail(from: response.body))
        }
    }

    private func decode<T: Decodable>(_ type: T.Type, _ data: Data) throws -> T {
        do {
            return try JSONDecoder().decode(T.self, from: data)
        } catch {
            throw RouterError.decoding(String(describing: error))
        }
    }

    /// jev-router's `{"error": {"message": ...}}`, FastAPI's `{"detail": ...}`, or the first 200 bytes.
    static func detail(from body: Data) -> String {
        if let obj = try? JSONDecoder().decode([String: JSONValue].self, from: body) {
            if case .object(let error)? = obj["error"], case .string(let message)? = error["message"] { return message }
            if let detail = obj["detail"] { return detail.display }
        }
        return String(decoding: body.prefix(200), as: UTF8.self)
    }
}
