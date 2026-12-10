"""Offline coverage of the native contract and its SQLite evidence."""

import asyncio
import json
import time
from pathlib import Path

import httpx
import pytest

from jev_router.app import create_app
from jev_router.cli import main
from jev_router.config import ConfigError, config_from_text, load_config
from jev_router.native_quota import NativeQuota
from jev_router.native_types import HostBinding, HostSignal
from jev_router.pins import Store
from jev_router.quota import QuotaSnapshot, QuotaWindow
from jev_router.semantic import SemanticResult

ROOT = Path(__file__).resolve().parents[1]
TOKEN = {"X-Router-Admin-Token": "test-native-admin"}


def host_catalog(cfg, host="t3_code"):
    return {"targets": [
        {
            **target.hosts[host].model_dump(exclude_none=True, exclude={"effort_option_key"}),
            "model": target.model,
            "options": {target.hosts[host].effort_option_key or target.effort_option_key: target.effort_ladder},
        }
        for target in cfg.targets.values()
    ]}


class Classifier:
    def __init__(self):
        self.calls = []
        self.difficulty = 1.5
        self.task = "code-edit"
        self.harm = 0.1
        self.corrective = 0.0
        self.failure = "environment_problem"
        self.delay = 0

    async def classify(self, features, alias, *, state, question_ids, shadow_ids):
        self.calls.append((question_ids, state))
        await asyncio.sleep(self.delay)
        answers = {
            "task": {"type": "choice", "choice": self.task},
            "difficulty": {"type": "score", "score": self.difficulty},
            "harm_if_wrong": {"type": "noul", "noul": self.harm},
            "corrective_followup": {"type": "noul", "noul": self.corrective},
            "failure_mode": {"type": "choice", "choice": self.failure},
        }
        return SemanticResult(answers={qid: answers[qid] for qid in question_ids})


@pytest.fixture
async def harness(monkeypatch):
    cfg = load_config(ROOT / "router.yaml")
    monkeypatch.setenv(cfg.settings.admin_token_env, TOKEN["X-Router-Admin-Token"])
    cfg.native_orchestration.targets["codex_sol"].cache_safe_effort_change = "verified"
    store = Store(":memory:", log_state=True)
    app = create_app(cfg, store)
    router = app.state.router
    jev = Classifier()
    router.decider = jev
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test", headers=TOKEN) as client:
        yield router, jev, client
    await router.aclose()


def request(router, **changes):
    return {
        "mode": "commit", "idempotency_key": "sample-launch", "host": "t3_code",
        "prompt": "Find the handler and update its tests", "stakes": "normal",
        "workspace": {"path": "/Users/developer/workspace/router"},
        "host_catalog": host_catalog(router.config.native_orchestration),
        **changes,
    }


async def post(client, action, payload):
    response = await client.post(f"/router/native/{action}", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


async def launched(harness, ident="thread:sample", **changes):
    router, _, client = harness
    launch = await post(client, "launch", request(router, **changes))
    await post(client, "receipt", {
        "decision_id": launch["decision_id"], "status": "launched",
        "host": "t3_code", "host_thread_id": ident,
        "observed_binding": launch["selected"]["host_binding"], "launch_latency_ms": 22,
    })
    return launch


def turn(ident="thread:sample", effort="high", message="Looks good—run pytest, commit, and open a draft PR.", **changes):
    return {
        "host": "t3_code", "host_thread_id": ident, "turn_index": 2,
        "current_target_key": "codex_sol", "current_effort": effort, "user_message": message,
        "previous_turn": {"settled": True, "tool_failures": 0, "estimated_context_tokens": 28_000},
        **changes,
    }


async def test_auth_and_validation(harness, monkeypatch):
    router, _, client = harness
    client.headers.clear()
    for route in ("launch", "receipt", "turn", "escalate", "feedback", "status"):
        response = await client.request("GET" if route == "status" else "POST", f"/router/native/{route}")
        assert response.status_code == 401
    monkeypatch.delenv(router.config.settings.admin_token_env)
    client.headers.update(TOKEN)
    assert (await client.get("/router/native/status")).status_code == 401
    monkeypatch.setenv(router.config.settings.admin_token_env, TOKEN["X-Router-Admin-Token"])
    response = await client.post("/router/native/launch", json=request(router, idempotency_key=None))
    assert response.status_code == 422
    response = await client.post("/router/native/launch", json=request(router, host_catalog={"targets": [], "password": "hidden-value"}))
    assert response.status_code == 422
    assert "hidden-value" not in response.text


async def test_preview_stakes_and_commit_reuse_the_same_jev_scores(harness):
    router, jev, client = harness
    quick = await post(client, "launch", request(router, mode="preview", stakes="quick"))
    normal = await post(client, "launch", request(router, mode="preview"))
    careful = await post(client, "launch", request(router, mode="preview", stakes="careful"))
    assert [plan["selected"]["target_key"] for plan in (quick, normal, careful)] == [
        "antigravity_hydrogen", "codex_sol", "claude_opus",
    ]
    assert quick["cache_hit"] is False and normal["cache_hit"] and careful["cache_hit"]
    assert careful["explanation"]["protected"] and quick["decision_id"].startswith("nprev_")
    assert router.native.store.recent() == []
    committed = await post(client, "launch", request(router))
    retry = await post(client, "launch", request(router, stakes="careful"))
    assert retry["decision_id"] == committed["decision_id"]
    assert retry["selected"] == committed["selected"]
    assert committed["cache_hit"] and len(jev.calls) == 1
    assert len(router.native.store.recent()) == 1
    changed = request(router, mode="preview")
    changed["host_catalog"]["targets"].pop()
    await post(client, "launch", changed)
    assert len(jev.calls) == 2


async def test_concurrent_launch_commit_and_timeout(harness):
    router, jev, client = harness
    jev.delay = 0.02
    rows = await asyncio.gather(*(post(client, "launch", request(router)) for _ in range(5)))
    assert len({row["decision_id"] for row in rows}) == 1
    assert len(router.native.store.recent()) == len(jev.calls) == 1
    jev.delay = 0.25
    router.native.cfg.launch_timeout_ms = 15
    response = await post(client, "launch", request(router, mode="preview", prompt="Another task"))
    assert response["fallback"] == "qualified"
    assert response["latency_ms"] < 150
    response = await post(client, "launch", request(router, mode="preview", host_catalog={"targets": []}))
    assert response["fallback"] == "manual"
    assert response["selected"] == {}


async def test_only_available_qualified_tuples_and_no_floor_underflow(harness):
    router, jev, client = harness
    jev.difficulty = 2.6
    catalog = host_catalog(router.native.cfg)
    catalog["targets"][1]["options"]["reasoningEffort"] = ["low", "medium"]
    result = await post(client, "launch", request(router, mode="preview", host_catalog=catalog))
    assert result["selected"]["target_key"] == "claude_opus"
    assert result["selected"]["effort"] == "medium"
    catalog["targets"][2]["available"] = False
    result = await post(client, "launch", request(router, mode="preview", host_catalog=catalog))
    # The top lane is the last fallback when nothing weaker is on the host.
    assert (result["selected"]["target_key"], result["explanation"]["lane"]) == ("claude_fable", "native_apex")
    for entry in catalog["targets"]:
        entry["available"] = entry["model"] == "gpt-6.2-sol"
    result = await post(client, "launch", request(router, mode="preview", host_catalog=catalog))
    assert result["selected"] == {}
    omni_catalog = host_catalog(router.native.cfg, "omnigent")
    omni_catalog["targets"][1]["agent_id"] = "ag_codex"
    result = await post(client, "launch", request(router, mode="preview", host="omnigent", host_catalog=omni_catalog))
    assert result["selected"]["host_binding"]["agent_id"] == "ag_codex"
    assert result["selected"]["host_binding"]["options"] == {"effort": "high"}


async def test_receipt_observation_and_feedback_scrub_secrets(harness):
    router, _, client = harness
    secret = "sk-" + "x" * 26
    launch = await post(client, "launch", request(router, prompt=f"Please rotate {secret}"))
    ident = launch["decision_id"]
    binding = launch["selected"]["host_binding"]
    binding["options"]["reasoningEffort"] = "high"
    binding["options"]["refresh_token"] = "unrecognizable-private-value"
    receipt = {
        "decision_id": ident, "status": "launched", "host_thread_id": "thread:override",
        "host": "t3_code", "observed_binding": binding, "launch_latency_ms": 33,
        "override": {"overridden": True, "reason": f"Authorization: Bearer {secret}"},
    }
    assert (await post(client, "receipt", receipt))["overridden"]
    await post(client, "receipt", receipt)
    await post(client, "feedback", {"decision_id": ident, "verdict": "good", "note": f"Token {secret}"})
    status = (await client.get("/router/native/status")).json()
    recent = status["recent_decisions"][0]
    assert recent["observed_binding"]["options"] == {"reasoningEffort": "high"}
    assert recent["requested_target"]["effort"] == "medium"
    assert recent["feedback_state"] == "good" and recent["focus_handle"] == "thread:override"
    signals = router.native.store.signals_since(0)
    assert {s["kind"] for s in signals} == {"override", "explicit_feedback"} and len(signals) == 2
    raw = "\n".join(router.store.conn.iterdump())
    assert secret not in raw and "unrecognizable-private-value" not in raw
    assert "/Users/developer/workspace/" not in raw and "[REDACTED_SECRET]" in raw
    response = await client.post("/router/native/receipt", json={**receipt, "host_thread_id": "other"})
    assert response.status_code == 409


async def test_omnigent_alias_receipt_and_turn_use_the_advertised_option(harness):
    router, _, client = harness
    catalog = host_catalog(router.native.cfg, "omnigent")
    launch = await post(client, "launch", request(router, host="omnigent", host_catalog=catalog))
    assert launch["selected"]["host_binding"]["harness_id"] == "codex"
    assert launch["adaptive_effort"]["cache_safe_policy"] == "verified"
    receipt = await post(client, "receipt", {
        "decision_id": launch["decision_id"], "status": "launched", "host_thread_id": "conv_1",
        "observed_binding": {"harness_id": "codex-native", "options": {"effort": "medium"}},
        "focus_url": "http://localhost:6767/c/conv_1",
    })
    assert receipt["overridden"] is False
    plan = await post(client, "turn", turn(ident="conv_1", host="omnigent"))
    assert plan["host_option_patch"] == {"effort": "low"}
    recent = (await client.get("/router/native/status")).json()["recent_decisions"][0]
    assert recent["focus_url"] == "http://localhost:6767/c/conv_1"


async def test_disabled_log_state_keeps_structured_facts_without_user_text(harness):
    router, _, client = harness
    router.native.store.log_state = False
    launch = await launched(harness, prompt="Private prompt should never be stored")
    decision = launch["decision_id"]
    await post(client, "feedback", {"decision_id": decision, "verdict": "too_strong", "note": "A private note"})
    row = router.native.store.decision(decision)
    assert row["prompt_preview"] is None and row["title"] is None
    assert row["answers_json"]["difficulty"]["score"] == 1.5
    assert "A private note" not in "\n".join(router.store.conn.iterdump())


async def test_turn_path_same_model_and_observed_effort(harness):
    router, jev, client = harness
    launch = await launched(harness)
    local = await post(client, "turn", turn())
    assert local["host_option_patch"] == {"reasoningEffort": "low"}
    assert local["path"] == "local_fast_path" and local["latency_ms"] < 5
    assert len(jev.calls) == 1
    assert await post(client, "turn", turn()) == local
    yes = turn(effort="low", message="yes", turn_index=3, previous_turn={"effort_applied": True})
    assert (await post(client, "turn", yes))["action"] == "keep"
    jev.difficulty, jev.corrective = 2.7, 0.95
    hard = await post(client, "turn", turn(effort="low", message="Handle the missed shutdown race.", turn_index=4))
    assert hard["path"] == "jev" and hard["host_option_patch"] == {"reasoningEffort": "xhigh"}
    top = await post(client, "turn", turn(effort="xhigh", message="The shutdown race is still present.", turn_index=5))
    assert top["action"] == "keep" and top["suggest_escalate"]
    bad = await post(client, "turn", turn(current_target_key="claude_opus", turn_index=6))
    assert bad["action"] == "keep" and bad["path"] == "binding_mismatch"
    plan = router.native.store.turn(launch["decision_id"], 2)
    assert plan["observed_target"]["effort"] == "high"
    assert plan["requested_target"]["effort"] == "low" and plan["applied"] == 1
    status = (await client.get("/router/native/status")).json()["recent_decisions"][0]
    assert [item["to_effort"] for item in status["effort_transitions"]] == ["low", "xhigh"]


@pytest.mark.parametrize("guard,context,expected", [
    ("up_only", 16_000, "medium"), ("up_only", 16_001, "high"),
    ("up_only", None, "high"), (False, 10_000, "high"),
])
async def test_cache_safety_guard(harness, guard, context, expected):
    router, jev, client = harness
    router.native.cfg.targets["codex_sol"].cache_safe_effort_change = guard
    await launched(harness)
    jev.difficulty = 0.1
    router.config.experiments.adaptive_effort.hysteresis = False
    previous = {"settled": True, "tool_failures": 0, "estimated_context_tokens": context}
    out = await post(client, "turn", turn(message="Summarize what the assertion checks.", previous_turn=previous))
    assert out["to_effort"] == expected
    jev.difficulty = 2.7
    raise_plan = await post(client, "turn", turn(effort="low", message="Track the race between callbacks.", turn_index=3))
    assert raise_plan["to_effort"] == ("high" if guard else "low")


async def test_turn_timeout_and_harness_failure_question(harness):
    router, jev, client = harness
    await launched(harness)
    jev.difficulty, jev.corrective = 0.1, 1.0
    previous = {"settled": True, "tool_failures": 1, "estimated_context_tokens": 2000}
    response = await post(client, "turn", turn(message="commit", previous_turn=previous))
    assert response["path"] == "jev"
    assert "failure_mode" in jev.calls[-1][0] and jev.calls[-1][1]["facts"]["failure_observations_available"]
    assert response["action"] == "keep"
    jev.delay = 0.3
    router.native.cfg.turn_timeout_ms = 15
    response = await post(client, "turn", turn(message="Debug the lifecycle failure.", turn_index=3))
    assert response["path"] == "fallback_timeout" and response["action"] == "keep" and response["latency_ms"] < 150


async def test_escalation_persists_lineage_without_stealing_parent_thread(harness):
    router, _, client = harness
    parent = await launched(harness)
    payload = {
        "host_thread_id": "thread:sample", "host_catalog": host_catalog(router.native.cfg),
        "note": "The first attempt missed a case",
    }
    escalated = await post(client, "escalate", payload)
    assert escalated["selected"]["effort"] == "high" and escalated["selected"]["target_key"] == "codex_sol"
    assert escalated["parent_decision_id"] == parent["decision_id"] and escalated["handoff_prompt_template"]
    assert await post(client, "escalate", payload) == escalated
    assert router.native.store.by_thread("t3_code", "thread:sample")["decision_id"] == parent["decision_id"]
    assert router.native.store.decision(escalated["escalation_decision_id"])["parent_decision_id"] == parent["decision_id"]
    assert [s["value"] for s in router.native.store.signals_since(0)] == ["too_weak"]
    top = await post(client, "escalate", {**payload, "current_effort": "xhigh"})
    assert (top["selected"]["target_key"], top["selected"]["effort"]) == ("claude_fable", "high")
    no_fable = host_catalog(router.native.cfg)
    no_fable["targets"] = [entry for entry in no_fable["targets"] if entry["model"] != "claude-fable-5-2"]
    response = await client.post(
        "/router/native/escalate", json={**payload, "current_effort": "xhigh", "host_catalog": no_fable},
    )
    assert response.status_code == 409 and response.json()["error"]["type"] == "no_stronger_target"


async def test_linked_workspace_survives_receipt_and_escalation(harness):
    router, _, client = harness
    path = "/Users/developer/workspace/router"
    local = await post(client, "launch", request(router, idempotency_key="local", workspace={"path": path}))
    target = {"kind": "project", "project_id": "mcp:project", "environment_id": "air"}
    remote = await launched(harness, workspace={**target, "path": path})
    local_row = router.native.store.decision(local["decision_id"])
    remote_row = router.native.store.decision(remote["decision_id"])
    assert local_row["workspace_key"] != remote_row["workspace_key"]
    status = (await client.get("/router/native/status")).json()
    receipt = next(row for row in status["recent_decisions"] if row["decision_id"] == remote["decision_id"])
    assert receipt["workspace_target"] == target
    escalated = await post(client, "escalate", {
        "decision_id": remote["decision_id"], "host_catalog": host_catalog(router.native.cfg),
    })
    assert router.native.store.decision(escalated["escalation_decision_id"])["workspace_target"] == target


@pytest.mark.parametrize("hot,stakes,difficulty,expected", [
    ("antigravity", "quick", 0.3, "codex_sol"),
    ("codex", "normal", 1.5, "antigravity_hydrogen"),
    ("claudeAgent", "normal", 3.0, "codex_sol"),
    ("claudeAgent", "careful", 3.0, "claude_opus"),
])
async def test_codexbar_quota_steers_inside_qualified_lane(harness, hot, stakes, difficulty, expected):
    router, jev, client = harness
    router.config.codexbar.enabled = True
    jev.difficulty = difficulty
    now = time.time()
    router.native.quota.snapshots[hot] = QuotaSnapshot(
        provider=hot, fetched_at=now, windows=(QuotaWindow(name="five hours", used_percent=100),),
    )
    response = await post(client, "launch", request(router, mode="preview", stakes=stakes))
    assert response["selected"]["target_key"] == expected
    assert response["explanation"]["quota_steered"] == (stakes != "careful")
    assert next(q for q in response["quota_snapshot"] if q["id"] == hot)["pace"] == "hot"
    protected = await post(client, "launch", request(router, mode="preview", stakes=stakes, protected=True))
    assert not protected["explanation"]["quota_steered"]
    router.native.quota.snapshots[hot] = QuotaSnapshot(
        provider=hot, fetched_at=now - 10000, windows=(QuotaWindow(name="old", used_percent=100),),
    )
    stale = await post(client, "launch", request(router, mode="preview", stakes=stakes))
    assert not stale["explanation"]["quota_steered"]
    assert next(q for q in stale["quota_snapshot"] if q["id"] == hot)["pressure"] == 0


async def test_collect_signals_and_draft_a_proposal(harness):
    router, jev, client = harness
    jev.difficulty = 2.6
    old = await launched(harness, ident="old")
    now = time.time()
    binding = HostBinding(
        provider_instance_id="claudeAgent", model="claude-opus-5-5", options={"effort": "high"},
    )

    class Signals:
        host_id = "t3_code"

        @staticmethod
        def is_available():
            return True

        @staticmethod
        def collect_thread_signals(since_ts):
            return [
                HostSignal(host_thread_id="old", updated_at=now, status="archived", turn_count=2),
                HostSignal(host_thread_id="new", workspace="/Users/developer/workspace/router",
                           created_at=now + 60, binding=binding),
                HostSignal(host_thread_id="unrelated", workspace="/Users/other/router",
                           created_at=now + 17, binding=binding),
            ]

    for i in range(2):
        row = await post(client, "launch", request(router, idempotency_key=f"proposal-{i}"))
        await post(client, "feedback", {"decision_id": row["decision_id"], "verdict": "too_weak"})
    first = router.native.collect_signals([Signals()])
    assert first["new_signals"] == first["new_proposals"] == 1
    again = router.native.collect_signals([Signals()])
    assert again["new_signals"] == again["new_proposals"] == 0
    evidence = next(s for s in router.native.store.signals_since(0) if s["kind"] == "abandon_restart")
    assert evidence["decision_id"] == old["decision_id"]
    assert evidence["detail_json"]["replacement_thread_id"] == "new"
    proposal = (await client.get("/router/native/status")).json()["pending_proposals"][0]
    assert proposal["evidence_counts"] == {"abandon_restart": 1, "explicit_feedback": 2}
    assert proposal["preview_url"].endswith(proposal["id"])
    preview = await client.get("/router/config", params={"proposal": proposal["id"]})
    assert preview.status_code == 200, preview.text
    proposal_view = preview.json()["native_proposal"]
    assert proposal_view["remaining_weak"] == 0 and proposal_view["labeled_threads"] == 3
    assert "    hard: native_frontier\n" in proposal_view["draft_yaml"]
    assert router.native.cfg.rule_lanes["hard"] == "native_hard"


async def test_native_quota_uses_actual_widget_and_keeps_proxy_pressure_untouched(harness, tmp_path):
    router, _, client = harness
    data = json.loads((ROOT / "tests/fixtures/codexbar_widget_snapshot.json").read_text())
    now = time.time()
    data["generatedAt"] = now
    for entry in data["entries"]:
        entry["updatedAt"] = now
        for window in ("primary", "secondary", "tertiary"):
            if window in entry:
                entry[window]["resetsAt"] = now + 3600
    fixture = tmp_path / "widget.json"
    fixture.write_text(json.dumps(data))
    router.config.codexbar.enabled = True
    router.config.codexbar.cli_binary = ""
    router.config.codexbar.snapshot_path = str(fixture)
    router.native.quota = NativeQuota(router.config, router.quota)
    await router.native.quota.poll()
    response = (await client.get("/router/native/status")).json()
    quotas = {row["id"]: row for row in response["quota_snapshot"]}
    assert quotas["codex"]["pct_used"] == 40 and quotas["claudeAgent"]["pct_used"] == 43
    assert quotas["antigravity"]["pct_used"] == 60 and quotas["antigravity"]["status"] == "fresh"
    assert router.quota.pressures() == {}
    assert "owner-key-that-must-never-leave" not in json.dumps(quotas)


def test_cli_signals_works_without_installed_hosts(tmp_path, capsys):
    text = (ROOT / "router.yaml").read_text().replace("~/.jev-router/router.db", str(tmp_path / "state.db"))
    path = tmp_path / "router.yaml"
    path.write_text(text)
    assert main(["-c", str(path), "signals", "--t3-binary", "missing-t3", "--omnigent-binary", "missing-omni"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "new_signals": 0, "new_proposals": 0,
        "checked_hosts": [], "unavailable_hosts": ["t3_code", "omnigent"],
    }


@pytest.mark.parametrize("task,difficulty,stakes,expected", [
    ("design-or-review", 1.5, "normal", ("antigravity_neon", "high", "native_design", "task:design-or-review")),
    ("design-or-review", 0.3, "normal", ("antigravity_neon", "high", "native_design", "task:design-or-review")),
    ("creative-prose", 1.5, "normal", ("claude_opus", "medium", "native_writing", "task:creative-prose")),
    ("high-stakes-writing", 0.3, "normal", ("claude_opus", "medium", "native_writing", "task:high-stakes-writing")),
    ("everyday-polish", 1.5, "normal", ("codex_sol", "medium", "native_workhorse", "moderate_tools")),
    ("design-or-review", 2.6, "normal", ("codex_sol", "high", "native_hard", "hard")),
    ("design-or-review", 1.5, "quick", ("antigravity_hydrogen", "medium", "native_fast", "task:design-or-review")),
    ("creative-prose", 1.5, "careful", ("claude_opus", "high", "native_frontier", "task:creative-prose")),
])
async def test_task_lanes_claim_only_work_below_the_hard_rules(harness, task, difficulty, stakes, expected):
    router, jev, client = harness
    jev.task, jev.difficulty = task, difficulty
    plan = await post(client, "launch", request(router, mode="preview", stakes=stakes))
    assert (
        plan["selected"]["target_key"], plan["selected"]["effort"],
        plan["explanation"]["lane"], plan["explanation"]["rule"],
    ) == expected


async def test_specialist_lanes_stay_off_the_ladder(harness):
    router, jev, client = harness
    # Ordinary work never falls into a specialist lane, and "Stronger" skips them.
    plan = await post(client, "launch", request(router, mode="preview"))
    stronger = next(item for item in plan["alternatives"] if item["label"] == "Stronger")
    assert (stronger["target_key"], stronger["effort"]) == ("codex_sol", "high")
    catalog = host_catalog(router.native.cfg)
    for entry in catalog["targets"]:
        entry["available"] = entry["model"] in {"gemini-4-neon", "claude-opus-5-5"}
    plan = await post(client, "launch", request(router, mode="preview", host_catalog=catalog))
    assert (plan["selected"]["target_key"], plan["explanation"]["lane"]) == ("claude_opus", "native_hard")
    # Prose with no writer on the host goes up the ladder, not to the design lane.
    jev.task = "creative-prose"
    catalog = host_catalog(router.native.cfg)
    for entry in catalog["targets"]:
        entry["available"] = entry["model"] in {"gemini-4-neon", "gpt-6.2-sol"}
    plan = await post(client, "launch", request(router, mode="preview", host_catalog=catalog))
    assert (plan["selected"]["target_key"], plan["explanation"]["lane"]) == ("codex_sol", "native_hard")
    # A thread that started in a specialist lane escalates to the ladder above it.
    jev.task = "design-or-review"
    await launched(harness, ident="thread:design", idempotency_key="design-launch")
    escalated = await post(client, "escalate", {
        "host_thread_id": "thread:design", "host_catalog": host_catalog(router.native.cfg),
    })
    assert (escalated["selected"]["target_key"], escalated["selected"]["effort"]) == ("codex_sol", "high")


@pytest.mark.parametrize("old,new,message", [
    ("    creative-prose: native_writing", "    creative-prose: native_hard", "not a specialist lane"),
    ("    easy: native_fast", "    easy: native_design", "unknown or specialist lane"),
])
def test_task_and_rule_lanes_are_kept_apart(old, new, message):
    text = (ROOT / "router.yaml").read_text()
    assert old in text
    with pytest.raises(ConfigError, match=message):
        config_from_text(text.replace(old, new))


def test_native_qualification_must_resolve_to_pool():
    text = (ROOT / "router.yaml").read_text().replace("Native Pilot (2026-12)", "Absent Pilot")
    with pytest.raises(ConfigError, match=r"qualification_ref 'Absent Pilot'.*POOL.md"):
        config_from_text(text)
