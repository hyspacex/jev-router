import CryptoKit
import Foundation
import os

/// Gets a short-lived MCP token that may start threads in a chosen runtime mode.
///
/// A session from `t3 auth session issue` has no mode ceiling of its own, so T3
/// caps threads it starts at Supervised. T3's MCP OAuth flow lets a caller ask
/// for an access level. JevBar runs it headless, with a pairing code from the CLI
/// standing in for the person who would approve it in a browser:
///
/// 1. `POST /oauth/mcp/register` gives a client id (cached per server).
/// 2. `t3 auth pairing create` gives a one-time pairing code.
/// 3. `POST /oauth/mcp/decision` approves the request with that code and the
///    chosen access, and returns a redirect URL with the authorization code.
///    Nothing listens on the redirect URL; JevBar only reads it.
/// 4. `POST /oauth/mcp/token` swaps the code (with the PKCE verifier) for a token.
///
/// The token is revoked with `POST /oauth/mcp/revoke` as soon as the launch ends.
/// Never log the pairing code, the authorization code, the verifier or the token.
struct T3LaunchGrant: Sendable {
    static let redirectURI = "http://127.0.0.1/jevbar/callback"

    let origin: URL
    let executable: String
    let home: URL
    let runner: any ProcessRunner
    let transport: any HTTPTransport
    let clientIDs: T3ClientIDCache

    var resource: String { origin.appending(path: "mcp").absoluteString }

    /// One failed step. `detail` never holds a secret.
    struct Failure: Error, CustomStringConvertible {
        let step: String
        let detail: String
        var description: String { "\(step): \(detail)" }
    }

    func token(access: T3RuntimeMode) async throws -> String {
        let clientID = try await registeredClientID()
        do {
            return try await authorize(clientID: clientID, access: access)
        } catch {
            // A stale client id would fail every later launch; register again next time.
            clientIDs.forget(origin)
            throw error
        }
    }

    func revoke(_ token: String) async {
        let request = formRequest("oauth/mcp/revoke", ["token": token])
        do {
            let response = try await transport.send(request)
            if !(200..<300).contains(response.status) {
                t3Log.error("OAuth revoke returned HTTP \(response.status)")
            }
        } catch {
            t3Log.error("OAuth revoke failed: \(error.localizedDescription, privacy: .public)")
        }
    }

    // MARK: Steps

    private func registeredClientID() async throws -> String {
        if let cached = clientIDs.get(origin) { return cached }
        let body: [String: JSONValue] = [
            "client_name": .string("JevBar"), "redirect_uris": .array([.string(Self.redirectURI)]),
        ]
        let reply = try await send(jsonRequest("oauth/mcp/register", body), step: "register")
        guard case .string(let id)? = reply["client_id"], !id.isEmpty else {
            throw Failure(step: "register", detail: "no client_id in the reply")
        }
        clientIDs.set(id, for: origin)
        return id
    }

    private struct Pairing: Decodable {
        let id: String?
        let credential: String
    }

    private func authorize(clientID: String, access: T3RuntimeMode) async throws -> String {
        let pairing = try await createPairing()
        let verifier = Self.randomToken(bytes: 48)
        let state = Self.randomToken(bytes: 16)
        let code: String
        do {
            code = try await decide(clientID: clientID, access: access, pairing: pairing.credential,
                                    challenge: Self.challenge(for: verifier), state: state)
        } catch {
            // The code was not used, so don't leave it valid for its full lifetime.
            if let id = pairing.id {
                _ = try? await runner.run(executable, ["auth", "pairing", "revoke", "--base-dir", home.path, id])
            }
            throw error
        }
        let reply = try await send(formRequest("oauth/mcp/token", [
            "grant_type": "authorization_code", "code": code, "redirect_uri": Self.redirectURI,
            "client_id": clientID, "code_verifier": verifier, "resource": resource,
        ]), step: "token")
        guard case .string(let token)? = reply["access_token"], !token.isEmpty else {
            throw Failure(step: "token", detail: "no access_token in the reply")
        }
        return token
    }

    private func createPairing() async throws -> Pairing {
        // A code can only approve access its scopes cover. These four are what T3
        // grants a full-access client, so they cover every mode and nothing more
        // (no terminal, filesystem or provider scopes).
        var args = ["auth", "pairing", "create", "--base-dir", home.path, "--ttl", "2m",
                    "--label", "JevBar sign-in", "--json"]
        for scope in ["orchestration:read", "orchestration:operate", "settings:write", "source-control:write"] {
            args += ["--scope", scope]
        }
        let result: ProcessResult
        do {
            result = try await runner.run(executable, args)
        } catch {
            throw Failure(step: "pairing", detail: error.localizedDescription)
        }
        // stdout holds the pairing code, so only its exit status is logged.
        guard result.succeeded else {
            throw Failure(step: "pairing", detail: "exit \(result.exitCode): \(result.stderr.prefix(200))")
        }
        guard let pairing = try? JSONDecoder().decode(Pairing.self, from: Data(result.stdout.utf8)),
              !pairing.credential.isEmpty else {
            throw Failure(step: "pairing", detail: "unreadable pairing JSON")
        }
        return pairing
    }

    private func decide(clientID: String, access: T3RuntimeMode, pairing: String,
                        challenge: String, state: String) async throws -> String {
        let body: [String: JSONValue] = [
            "authorization": .object([
                "response_type": .string("code"), "client_id": .string(clientID),
                "redirect_uri": .string(Self.redirectURI), "code_challenge": .string(challenge),
                "code_challenge_method": .string("S256"), "state": .string(state), "resource": .string(resource),
            ]),
            "decision": .object([
                "_tag": .string("pairing-code"), "access": .string(access.rawValue), "code": .string(pairing),
            ]),
        ]
        let reply = try await send(jsonRequest("oauth/mcp/decision", body), step: "decision")
        guard case .string(let redirect)? = reply["redirectTo"],
              let items = URLComponents(string: redirect)?.queryItems else {
            throw Failure(step: "decision", detail: "no redirectTo in the reply")
        }
        func value(_ name: String) -> String? { items.first { $0.name == name }?.value }
        guard value("state") == state else {
            throw Failure(step: "decision", detail: "the state in the redirect does not match")
        }
        guard let code = value("code"), !code.isEmpty else {
            throw Failure(step: "decision", detail: value("error_description") ?? value("error") ?? "no code in the redirect")
        }
        return code
    }

    // MARK: HTTP

    private func jsonRequest(_ path: String, _ body: [String: JSONValue]) -> HTTPRequest {
        HTTPRequest(method: "POST", url: origin.appending(path: path),
                    headers: ["Content-Type": "application/json", "Accept": "application/json"],
                    body: try? JSONEncoder().encode(body), timeout: 5)
    }

    private func formRequest(_ path: String, _ fields: [String: String]) -> HTTPRequest {
        HTTPRequest(method: "POST", url: origin.appending(path: path),
                    headers: ["Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"],
                    body: Data(Self.formEncode(fields).utf8), timeout: 5)
    }

    private func send(_ request: HTTPRequest, step: String) async throws -> [String: JSONValue] {
        let response: HTTPResponse
        do {
            response = try await transport.send(request)
        } catch {
            throw Failure(step: step, detail: error.localizedDescription)
        }
        let object: [String: JSONValue]
        if case .object(let o)? = try? JSONDecoder().decode(JSONValue.self, from: response.body) { object = o } else { object = [:] }
        guard (200..<300).contains(response.status) else {
            // OAuth error fields carry no secrets; the rest of the body is not logged.
            var detail = "HTTP \(response.status)"
            for key in ["error_description", "error", "message"] {
                if case .string(let text)? = object[key] { detail += ": \(text.prefix(200))"; break }
            }
            throw Failure(step: step, detail: detail)
        }
        return object
    }

    // MARK: Encoding

    static func formEncode(_ fields: [String: String]) -> String {
        var allowed = CharacterSet.alphanumerics
        allowed.insert(charactersIn: "-._~")
        return fields.sorted { $0.key < $1.key }.map { key, value in
            let k = key.addingPercentEncoding(withAllowedCharacters: allowed) ?? key
            let v = value.addingPercentEncoding(withAllowedCharacters: allowed) ?? value
            return "\(k)=\(v)"
        }.joined(separator: "&")
    }

    /// PKCE S256: base64url(sha256(verifier)) without padding.
    static func challenge(for verifier: String) -> String {
        base64URL(Data(SHA256.hash(data: Data(verifier.utf8))))
    }

    /// Random bytes as base64url, which only uses PKCE's allowed characters.
    /// 48 bytes give a 64-character verifier.
    static func randomToken(bytes: Int) -> String {
        var generator = SystemRandomNumberGenerator()
        return base64URL(Data((0..<bytes).map { _ in UInt8.random(in: .min ... .max, using: &generator) }))
    }

    static func base64URL(_ data: Data) -> String {
        data.base64EncodedString()
            .replacingOccurrences(of: "+", with: "-")
            .replacingOccurrences(of: "/", with: "_")
            .replacingOccurrences(of: "=", with: "")
    }
}

/// OAuth client ids per T3 server. They are signed and stateless, so one per
/// server is enough for the life of the app. Kept in memory only.
final class T3ClientIDCache: Sendable {
    private let ids = OSAllocatedUnfairLock<[String: String]>(initialState: [:])

    init() {}

    func get(_ origin: URL) -> String? { ids.withLock { $0[origin.absoluteString] } }
    func set(_ id: String, for origin: URL) { ids.withLock { $0[origin.absoluteString] = id } }
    func forget(_ origin: URL) { ids.withLock { $0[origin.absoluteString] = nil } }
}
