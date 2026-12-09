import Foundation
import Testing
@testable import JevBarCore

@Suite("Wire contract")
struct ModelsTests {
    let catalog = JevBarConfig.default.catalog(for: .t3Code)

    @Test func launchRequestUsesDesignDocFieldNames() throws {
        let request = LaunchRequest(
            mode: .commit,
            idempotencyKey: "launch-019b2e",
            host: .t3Code,
            prompt: "Fix the flaky OAuth token refresh race",
            workspace: Workspace(kind: .project, projectID: "proj_jev_router", path: "/Users/hy/Developer/jev-router",
                                 strategy: .worktree, baseRef: "origin/main"),
            hostCatalog: HostCatalog(targets: [catalog.targets[0]])
        )
        let object = jsonObject(try JSONEncoder().encode(request))
        #expect(Set(object.keys) == ["schema_version", "mode", "idempotency_key", "host", "prompt", "workspace", "host_catalog"])
        #expect(object["schema_version"] as? String == "1")
        #expect(object["mode"] as? String == "commit")
        #expect(object["host"] as? String == "t3_code")
        let workspace = try #require(object["workspace"] as? [String: Any])
        #expect(workspace["kind"] as? String == "project")
        #expect(workspace["project_id"] as? String == "proj_jev_router")
        #expect(workspace["strategy"] as? String == "worktree")
        #expect(workspace["base_ref"] as? String == "origin/main")
        let targets = try #require((object["host_catalog"] as? [String: Any])?["targets"] as? [[String: Any]])
        #expect(targets[0]["provider_instance_id"] as? String == "codex")
        #expect(targets[0]["driver_kind"] as? String == "codex")
        #expect(targets[0]["model"] as? String == "gpt-6.2-sol")
        // Option names are host vocabulary and must not be snake_cased.
        #expect((targets[0]["options"] as? [String: [String]])?["reasoningEffort"] == ["low", "medium", "high", "xhigh"])
        #expect(targets[0]["harness_id"] == nil)

        let back = try JSONDecoder().decode(LaunchRequest.self, from: try JSONEncoder().encode(request))
        #expect(back == request)
    }

    @Test func previewModeEncodesWithoutStakes() throws {
        let request = LaunchRequest(mode: .preview, idempotencyKey: "k", host: .omnigent, prompt: "p",
                                    workspace: Workspace(kind: .scratch, path: "/tmp/s", strategy: .root),
                                    hostCatalog: HostCatalog(targets: []))
        let data = try JSONEncoder().encode(request)
        let object = jsonObject(data)
        #expect(object["mode"] as? String == "preview")
        #expect(object["host"] as? String == "omnigent")
        // Absent, not null: the router rejects a null stakes value.
        #expect(!object.keys.contains("stakes"))
        #expect(!String(decoding: data, as: UTF8.self).contains("stakes"))
    }

    @Test func launchResponseDecodesDesignDocExample() throws {
        let r = try JSONDecoder().decode(LaunchResponse.self, from: Data(launchResponseJSON.utf8))
        #expect(r.decisionID == "ndec_019b2e")
        #expect(r.cacheHit == false)
        #expect(r.latencyMs == 412)
        #expect(r.selected.targetKey == "codex_sol")
        #expect(r.selected.hostBinding == HostBinding(providerInstanceID: "codex", driverKind: "codex", model: "gpt-6.2-sol",
                                                      options: ["reasoningEffort": "high"]))
        #expect(r.explanation?.lane == "native_hard")
        #expect(r.explanation?.scores?["difficulty"] == .number(2.6))
        #expect(r.explanation?.scores?["task"] == .string("code-fix"))
        #expect(r.explanation?.quotaSteered == true)
        #expect(r.explanation?.intendedTarget == "claude_opus")
        #expect(r.adaptiveEffort?.cacheSafePolicy == "up_only")
        #expect(r.alternatives.map(\.targetKey) == ["claude_opus", "antigravity_neon"])
        #expect(r.quotaSnapshot.count == 3)
        #expect(r.quotaSnapshot[2].paceLevel == .hot)
        #expect(r.quotaSnapshot[0].picked == true)
        #expect(r.quotaSnapshot[1].resetsInSec == 14400)

        let roundTrip = try JSONDecoder().decode(LaunchResponse.self, from: try JSONEncoder().encode(r))
        #expect(roundTrip == r)
    }

    @Test func launchResponseToleratesMissingAndOddFields() throws {
        let body = #"{"decision_id":"d","selected":{"harness":"codex","effort":3},"alternatives":[{"label":"no key"},{"target_key":"x"}],"quota_snapshot":"soon","new_field":{"a":1}}"#
        let r = try JSONDecoder().decode(LaunchResponse.self, from: Data(body.utf8))
        #expect(r.selected.harness == "codex")
        #expect(r.selected.effort == nil)
        #expect(r.alternatives.map(\.targetKey) == ["x"])
        #expect(r.quotaSnapshot.isEmpty)
        #expect(r.explanation == nil)
    }

    @Test func receiptMatchesSection42() throws {
        let receipt = ReceiptRequest(
            decisionID: "ndec_019b2e", status: .launched, host: .t3Code, hostThreadID: "thread:abc",
            observedBinding: HostBinding(providerInstanceID: "codex", model: "gpt-6.2-sol", options: ["reasoningEffort": "high"]),
            override: OverrideInfo(overridden: false), launchLatencyMs: 620
        )
        let object = jsonObject(try JSONEncoder().encode(receipt))
        #expect(Set(object.keys) == ["decision_id", "status", "host", "host_thread_id", "observed_binding", "override", "launch_latency_ms"])
        #expect(object["status"] as? String == "launched")
        #expect(object["host_thread_id"] as? String == "thread:abc")
        #expect(object["launch_latency_ms"] as? Int == 620)
        let override = try #require(object["override"] as? [String: Any])
        #expect(override["overridden"] as? Bool == false)
        #expect(override.keys.contains("reason"))
        #expect(override["reason"] is NSNull)
        let observed = try #require(object["observed_binding"] as? [String: Any])
        #expect(observed["provider_instance_id"] as? String == "codex")
        #expect((observed["options"] as? [String: String])?["reasoningEffort"] == "high")

        let back = try JSONDecoder().decode(ReceiptRequest.self, from: try JSONEncoder().encode(receipt))
        #expect(back == receipt)
    }

    @Test func routerOptionsOfAnyScalarTypeBecomeStrings() throws {
        let b = try JSONDecoder().decode(HostBinding.self, from: Data(#"{"provider_instance_id":"claudeAgent","model":"m","options":{"effort":"high","fastMode":true,"budget":2}}"#.utf8))
        #expect(b.options == ["effort": "high", "fastMode": "true", "budget": "2"])
    }

    @Test func failedReceiptKeepsNullThreadID() throws {
        let receipt = ReceiptRequest(decisionID: "d", status: .failed, host: .omnigent, hostThreadID: nil, observedBinding: nil,
                                     override: OverrideInfo(overridden: true, reason: "picked Claude"), launchLatencyMs: nil)
        let object = jsonObject(try JSONEncoder().encode(receipt))
        #expect(object["status"] as? String == "failed")
        #expect(object["host_thread_id"] is NSNull)
        #expect((object["override"] as? [String: Any])?["reason"] as? String == "picked Claude")
    }

    @Test func escalateRoundTrip() throws {
        let request = EscalateRequest(decisionID: "d1", host: .t3Code, hostThreadID: "t1", hostCatalog: catalog, note: "stuck")
        let object = jsonObject(try JSONEncoder().encode(request))
        #expect(Set(object.keys) == ["decision_id", "host", "host_thread_id", "host_catalog", "note"])
        #expect(try JSONDecoder().decode(EscalateRequest.self, from: try JSONEncoder().encode(request)) == request)

        let body = #"{"escalation_decision_id":"ndec_2","target_binding":{"provider_instance_id":"claudeAgent","model":"claude-opus-5-5","options":{"effort":"high"}},"handoff_prompt_template":"Continue…"}"#
        let response = try JSONDecoder().decode(EscalateResponse.self, from: Data(body.utf8))
        #expect(response.escalationDecisionID == "ndec_2")
        #expect(response.targetBinding?.effort == "high")
        #expect(response.handoffPromptTemplate == "Continue…")
        #expect(try JSONDecoder().decode(EscalateResponse.self, from: try JSONEncoder().encode(response)) == response)
    }

    @Test func feedbackVerdicts() throws {
        for (verdict, raw) in [(Verdict.good, "good"), (.tooWeak, "too_weak"), (.tooStrong, "too_strong")] {
            let object = jsonObject(try JSONEncoder().encode(FeedbackRequest(decisionID: "d", verdict: verdict, note: nil)))
            #expect(object["verdict"] as? String == raw)
            #expect(object["decision_id"] as? String == "d")
        }
        let withNote = FeedbackRequest(decisionID: "d", verdict: .good, note: "nice")
        #expect(try JSONDecoder().decode(FeedbackRequest.self, from: try JSONEncoder().encode(withNote)) == withNote)
    }

    @Test func statusDecodesAndSurvivesSurprises() throws {
        let body = """
        {
          "quota_snapshot": [{"id": "codex", "pct_used": 38.4, "pace": "on_pace", "resets_in_sec": 7800.0, "enabled": true, "status": "fresh"}, {"pct_used": 3}],
          "recent_decisions": [
            {"decision_id": "a", "created_at": 1765000000.5, "title": "Fix OAuth race", "host": "t3_code",
             "host_thread_id": "t1", "requested_target": {"target_key": "codex_sol", "harness": "codex", "model": "gpt-6.2-sol", "effort": "high"},
             "overridden": 1, "feedback": "good", "workspace_hint": "/Users/hy/Developer/jev-router"},
            {"decision_id": "b", "created_at": "2026-12-07T10:00:00Z", "prompt_preview": "line one\\nline two", "harness": "antigravity", "verdict": "too_weak", "deep_link": "t3://x"},
            {"no_id": true}
          ],
          "pending_proposals": [{"id": "prop_1", "headline": "Send short lookups to Neon low", "evidence_counts": {"overrides": 12, "escalations": 4}}]
        }
        """
        let s = try JSONDecoder().decode(StatusResponse.self, from: Data(body.utf8))
        #expect(s.quotaSnapshot.map(\.id) == ["codex"])
        #expect(s.quotaSnapshot[0].resetsInSec == 7800)
        #expect(s.quotaSnapshot[0].enabled == true)
        #expect(s.quotaSnapshot[0].status == "fresh")
        #expect(s.recentDecisions.map(\.decisionID) == ["a", "b"])
        let a = s.recentDecisions[0]
        #expect(a.targetKey == "codex_sol")
        #expect(a.model == "gpt-6.2-sol")
        #expect(a.overridden == true)
        #expect(a.hostID == .t3Code)
        #expect(a.workspacePath == "/Users/hy/Developer/jev-router")
        #expect(a.createdAt == Date(timeIntervalSince1970: 1765000000.5))
        let b = s.recentDecisions[1]
        #expect(b.displayTitle == "line one")
        #expect(b.feedback == "too_weak")
        #expect(b.focusURL == "t3://x")
        #expect(b.createdAt != nil)
        #expect(s.pendingProposals.first?.proposalID == "prop_1")
        #expect(s.pendingProposals.first?.evidenceSummary == "4 escalations · 12 overrides")

        #expect(try JSONDecoder().decode(StatusResponse.self, from: try JSONEncoder().encode(s)) == s)
        #expect(try JSONDecoder().decode(StatusResponse.self, from: Data("{}".utf8)) == StatusResponse())
    }

    @Test func proposalLinksIntoRulesWorkbench() {
        let base = URL(string: "http://127.0.0.1:8318")!
        #expect(Proposal(proposalID: "prop_1", headline: "h").workbenchURL(base: base).absoluteString
            == "http://127.0.0.1:8318/dashboard#rules?proposal=prop_1")
        #expect(Proposal(proposalID: "p", headline: "h", previewURL: "/dashboard#rules?proposal=p&diff=1").workbenchURL(base: base).absoluteString
            == "http://127.0.0.1:8318/dashboard#rules?proposal=p&diff=1")
    }

    @Test func bindingShapesPerHost() {
        let codex = catalog.targets[0]
        #expect(HostBinding.make(for: codex, effort: "high", host: .t3Code)
            == HostBinding(providerInstanceID: "codex", driverKind: "codex", model: "gpt-6.2-sol", options: ["reasoningEffort": "high"]))
        let omni = JevBarConfig.default.catalog(for: .omnigent).targets[2]
        #expect(HostBinding.make(for: omni, effort: "max", host: .omnigent)
            == HostBinding(harnessID: "claude-code", model: "claude-opus-5-5", options: ["effort": "max"]))
    }
}

@Suite("Formatting")
struct FormatTests {
    @Test func durations() {
        #expect(Format.duration(7800) == "2h 10m")
        #expect(Format.duration(14400) == "4h")
        #expect(Format.duration(30) == "<1m")
        #expect(Format.duration(90000) == "1d 1h")
        #expect(Format.duration(nil) == nil)
    }

    @Test func quotaOrderIsCodexAntigravityClaude() {
        let entries = [
            QuotaEntry(id: "claudeAgent", pctUsed: 84),
            QuotaEntry(id: "codex", pctUsed: 38.4),
            QuotaEntry(id: "antigravity", pctUsed: nil),
        ]
        #expect(Format.orderedQuota(entries).map(\.id) == ["codex", "antigravity", "claudeAgent"])
        #expect(Format.orderedQuota([]).isEmpty)
    }

    @Test func hotQuotaFindsTheFirstWindowRunningHot() {
        let cool = QuotaEntry(id: "codex", pctUsed: 38, pace: "on_pace")
        let hotPace = QuotaEntry(id: "claudeAgent", label: "Claude", pctUsed: 70, pace: "hot")
        let nearlyFull = QuotaEntry(id: "antigravity", pctUsed: 92, pace: "under_pace")
        #expect(Format.hotQuota([cool]) == nil)
        #expect(Format.hotQuota([]) == nil)
        #expect(Format.hotQuota([cool, hotPace])?.id == "claudeAgent")
        // 92% used counts even when the pace looks fine, and menu bar order picks the first.
        #expect(Format.hotQuota([hotPace, nearlyFull, cool])?.id == "antigravity")
    }

    @Test func disabledQuotaShowsTheSetupHint() throws {
        let data = Data(#"{"id":"codex","enabled":false,"status":"unknown"}"#.utf8)
        let disabled = try JSONDecoder().decode(QuotaEntry.self, from: data)
        #expect(disabled.enabled == false)
        #expect(Format.quotaStatus(disabled) == "Quota off")
        #expect(Format.quotaSetupHint([disabled]) == "Quota off. Turn on codexbar in the router config.")
        #expect(Format.quotaSetupHint([disabled, QuotaEntry(id: "antigravity", enabled: true)]) == nil)
        #expect(Format.quotaSetupHint([]) == nil)
    }

    @Test func unavailableQuotaShowsItsStatusAndKeepsOldUsageOutOfTheBadge() {
        let unknown = QuotaEntry(id: "codex", enabled: true, status: "unknown")
        let stale = QuotaEntry(id: "antigravity", pctUsed: 62, enabled: true, status: "stale")
        let error = QuotaEntry(id: "claudeAgent", enabled: true, status: "error")
        let fresh = QuotaEntry(id: "codex", pctUsed: 0, enabled: true, status: "fresh")
        #expect(Format.quotaStatus(unknown) == "Quota unknown")
        #expect(Format.quotaStatus(stale) == "Quota data is stale")
        #expect(Format.quotaStatus(error) == "Couldn’t read quota")
        #expect(Format.quotaStatus(fresh) == nil)
        #expect(Format.hotQuota([fresh, stale, error]) == nil)
        let staleButHot = QuotaEntry(id: "claudeAgent", pctUsed: 97, pace: "hot", enabled: true, status: "stale")
        #expect(Format.hotQuota([staleButHot]) == nil)
    }

    @Test func ago() {
        let now = Date(timeIntervalSince1970: 100_000)
        #expect(Format.ago(now.addingTimeInterval(-30), now: now) == "now")
        #expect(Format.ago(now.addingTimeInterval(-720), now: now) == "12m ago")
        #expect(Format.ago(now.addingTimeInterval(-7200), now: now) == "2h ago")
        #expect(Format.ago(nil, now: now) == nil)
    }

    @Test func age() {
        let now = Date(timeIntervalSince1970: 1_000_000)
        #expect(Format.age(now.addingTimeInterval(-30), now: now) == "now")
        #expect(Format.age(now.addingTimeInterval(-720), now: now) == "12m")
        #expect(Format.age(now.addingTimeInterval(-7200), now: now) == "2h")
        #expect(Format.age(now.addingTimeInterval(-3 * 86400), now: now) == "3d")
        #expect(Format.age(nil, now: now) == nil)
    }
}

@Suite("T3 runtime mode config")
struct T3RuntimeModeConfigTests {
    @Test func defaultIsFullAccessWithWireValuesAndLabels() {
        #expect(T3RuntimeMode.default == .fullAccess)
        #expect(JevBarConfig.default.t3RuntimeMode == nil)
        #expect(T3RuntimeMode.allCases.map(\.rawValue) == ["approval-required", "auto-accept-edits", "auto", "full-access"])
        #expect(T3RuntimeMode.allCases.map(\.label) == ["Supervised", "Auto-accept edits", "Auto", "Full access"])
        #expect(T3RuntimeMode.allCases.allSatisfy { !$0.summary.isEmpty })
    }

    @Test func configFileSetsTheDefaultAndIgnoresUnknownModes() throws {
        let auto = try JSONDecoder().decode(JevBarConfig.self, from: Data(#"{"t3_runtime_mode":"auto"}"#.utf8))
        #expect(auto.t3RuntimeMode == .auto)
        #expect(auto.scratchPath == JevBarConfig.default.scratchPath)
        let unknown = try JSONDecoder().decode(JevBarConfig.self, from: Data(#"{"t3_runtime_mode":"yolo","scratch_path":"~/S"}"#.utf8))
        #expect(unknown.t3RuntimeMode == nil)
        #expect(unknown.scratchPath == "~/S")
    }
}
