import Foundation
import Testing
@testable import JevBarCore

@Suite("Admin token and router client")
struct RouterClientTests {
    @Test func keychainWinsOverEnvironment() throws {
        let secrets = FakeSecrets()
        try secrets.write("from-keychain", service: "jev-router", account: "admin-token")
        let resolver = TokenResolver(store: secrets, environment: ["JEV_ROUTER_ADMIN_TOKEN": "from-env"])
        #expect(resolver.resolve().token == "from-keychain")
        #expect(resolver.resolve().source == .keychain)
    }

    @Test func environmentIsTheFallback() {
        let resolver = TokenResolver(store: FakeSecrets(), environment: ["JEV_ROUTER_ADMIN_TOKEN": "  from-env\n"])
        #expect(resolver.resolve().token == "from-env")
        #expect(resolver.resolve().source == .environment)
    }

    @Test func blankValuesCountAsMissing() throws {
        let secrets = FakeSecrets()
        try secrets.write("   ", service: "jev-router", account: "admin-token")
        let resolver = TokenResolver(store: secrets, environment: ["JEV_ROUTER_ADMIN_TOKEN": ""])
        #expect(resolver.resolve().token == nil)
        #expect(resolver.resolve().source == .none)
    }

    @Test func savingBlankDeletesTheKeychainItem() throws {
        let secrets = FakeSecrets()
        let resolver = TokenResolver(store: secrets, environment: [:])
        try resolver.save(" tok ")
        #expect(secrets.values["jev-router/admin-token"] == "tok")
        try resolver.save("")
        #expect(secrets.values["jev-router/admin-token"] == nil)
    }

    @Test func requestsCarryTokenAndHitNativePaths() async throws {
        let transport = FakeTransport { request in
            switch request.url.path {
            case "/router/native/launch": return HTTPResponse(status: 200, body: Data(launchResponseJSON.utf8))
            case "/router/native/status": return json(["quota_snapshot": [], "recent_decisions": [], "pending_proposals": []])
            default: return json([:])
            }
        }
        let secrets = FakeSecrets()
        try secrets.write("s3cret", service: TokenResolver.service, account: TokenResolver.account)
        let client = RouterClient(baseURL: URL(string: "http://127.0.0.1:9999")!, transport: transport,
                                  tokens: TokenResolver(store: secrets, environment: [:]))

        let launch = try await client.launch(LaunchRequest(mode: .preview, idempotencyKey: "k", host: .t3Code, stakes: .quick,
                                                           prompt: "p", workspace: Workspace(kind: .scratch),
                                                           hostCatalog: HostCatalog(targets: [])))
        #expect(launch.decisionID == "ndec_019b2e")
        try await client.receipt(ReceiptRequest(decisionID: "d", status: .launched, host: .t3Code, hostThreadID: "t",
                                                observedBinding: nil, override: OverrideInfo(overridden: false), launchLatencyMs: 1))
        try await client.feedback(FeedbackRequest(decisionID: "d", verdict: .good))
        _ = try await client.status()

        let requests = transport.requests.get()
        #expect(requests.map(\.url.absoluteString) == [
            "http://127.0.0.1:9999/router/native/launch",
            "http://127.0.0.1:9999/router/native/receipt",
            "http://127.0.0.1:9999/router/native/feedback",
            "http://127.0.0.1:9999/router/native/status",
        ])
        #expect(requests.map(\.method) == ["POST", "POST", "POST", "GET"])
        #expect(requests.allSatisfy { $0.headers["X-Router-Admin-Token"] == "s3cret" })
        #expect(requests[0].headers["Content-Type"] == "application/json")
        #expect(requests[3].body == nil)
        #expect(requests[0].timeout <= 2)
    }

    @Test func noTokenMeansNoHeader() async throws {
        let transport = FakeTransport { _ in json([:]) }
        let client = RouterClient(transport: transport, tokens: TokenResolver(store: FakeSecrets(), environment: [:]))
        _ = try await client.status()
        #expect(transport.requests.get()[0].headers["X-Router-Admin-Token"] == nil)
        #expect(transport.requests.get()[0].url.absoluteString == "http://127.0.0.1:8318/router/native/status")
    }

    @Test func errorsAreTyped() async {
        let unauthorized = RouterClient(transport: FakeTransport { _ in json(["detail": "bad token"], status: 401) },
                                        tokens: TokenResolver(store: FakeSecrets(), environment: [:]))
        await #expect(throws: RouterError.unauthorized) { _ = try await unauthorized.status() }

        let disabled = RouterClient(transport: FakeTransport { _ in json(["error": ["type": "native_disabled", "message": "Native orchestration is disabled"]], status: 404) },
                                    tokens: TokenResolver(store: FakeSecrets(), environment: [:]))
        await #expect(throws: RouterError.http(status: 404, detail: "Native orchestration is disabled")) { _ = try await disabled.status() }

        let broken = RouterClient(transport: FakeTransport { _ in json(["detail": "native_orchestration disabled"], status: 409) },
                                  tokens: TokenResolver(store: FakeSecrets(), environment: [:]))
        await #expect(throws: RouterError.http(status: 409, detail: "native_orchestration disabled")) { _ = try await broken.status() }

        struct Down: Error {}
        let offline = RouterClient(transport: FakeTransport { _ in throw Down() },
                                   tokens: TokenResolver(store: FakeSecrets(), environment: [:]))
        do {
            _ = try await offline.status()
            Issue.record("expected a throw")
        } catch let error as RouterError {
            if case .transport = error {} else { Issue.record("expected transport, got \(error)") }
        } catch {
            Issue.record("untyped error \(error)")
        }

        let garbage = RouterClient(transport: FakeTransport { _ in HTTPResponse(status: 200, body: Data("<html>".utf8)) },
                                   tokens: TokenResolver(store: FakeSecrets(), environment: [:]))
        do {
            _ = try await garbage.status()
            Issue.record("expected a throw")
        } catch let error as RouterError {
            if case .decoding = error {} else { Issue.record("expected decoding, got \(error)") }
        } catch {
            Issue.record("untyped error \(error)")
        }
    }

    @Test func dashboardURL() {
        let client = RouterClient(baseURL: URL(string: "https://jev.example")!, transport: FakeTransport { _ in json([:]) })
        #expect(client.dashboardURL().absoluteString == "https://jev.example/dashboard")
        #expect(client.dashboardURL(fragment: "rules").absoluteString == "https://jev.example/dashboard#rules")
    }
}
