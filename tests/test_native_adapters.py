"""Offline tests for host command and REST contracts."""

import json
import subprocess
from pathlib import Path

import httpx
import pytest

from jev_router.config import load_config
from jev_router.native_adapters import AdapterError, OmnigentAdapter, T3CodeAdapter
from jev_router.native_types import HostBinding, NativeLaunchCommand, ProjectRef, Workspace

ROOT = Path(__file__).resolve().parents[1]


def t3_binding():
    return HostBinding(provider_instance_id="codex", driver_kind="codex", model="gpt-6.2-sol", options={"reasoningEffort": "high"})


def omni_binding():
    return HostBinding(harness_id="codex-native", agent_id="ag_codex", model="gpt-6.2-sol", options={"reasoningEffort": "high"})


class Runner:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.calls = []

    def __call__(self, argv, *, input, timeout, cwd):
        self.calls.append((argv, input, timeout, cwd))
        payload = next(self.responses)
        code, content = payload if isinstance(payload, tuple) else (0, payload)
        return subprocess.CompletedProcess(argv, code, json.dumps(content), "")


def test_t3_launch_uses_verified_flags_and_never_claims_unobserved_effort():
    runner = Runner(
        {"threadId": "thread:1", "providerInstanceId": "codex", "model": "gpt-6.2-sol"},
        {"thread": {"link": "https://t3.example/thread/1"}},
    )
    opened = []
    adapter = T3CodeAdapter("/custom/t3", runner=runner, lookup=lambda cmd: cmd, open_link=opened.append)
    command = NativeLaunchCommand(
        binding=t3_binding(), workspace=Workspace(
            project_id="proj_router", strategy="worktree", base_ref="origin/main", branch="repair",
        ), prompt="Fix the issue", idempotency_key="replay",
    )
    receipt = adapter.launch_thread(command)
    assert adapter.launch_thread(command) == receipt
    assert runner.calls[0][:2] == ([
        "/custom/t3", "thread", "start", "--provider", "codex", "--model", "gpt-6.2-sol",
        "--option", "reasoningEffort=high", "--worktree", "origin/main", "--branch", "repair",
        "--generate-title", "--json", "--", "proj_router", "-",
    ], "Fix the issue")
    assert receipt.host_thread_id == "thread:1"
    assert receipt.observed_binding.options == {}
    adapter.focus_thread("thread:1")
    assert opened == ["https://t3.example/thread/1"]
    assert len(runner.calls) == 2
    assert not adapter.configure_effort("thread:1", {"reasoningEffort": "high"})
    with pytest.raises(AdapterError, match="handoff"):
        adapter.escalate_thread("thread:1", t3_binding(), None)


def test_t3_project_signals_and_host_callbacks(tmp_path):
    runner = Runner(
        {}, [{"threadId": "a", "status": "closed", "createdAt": 50, "updatedAt": 110,
              "providerInstanceId": "codex", "model": "gpt-6.2-sol"}],
        {"thread": {"runCount": 2, "archived": True}},
    )
    path = tmp_path / "project"
    adapter = T3CodeAdapter(
        runner=runner, effort_updater=lambda thread, patch: thread == "a",
        handoff=lambda thread, binding, note: (thread, binding, note),
    )
    adapter.create_project(Workspace(kind="new_project", path=str(path), name="Work"))
    assert path.is_dir()
    assert adapter.list_projects() == [ProjectRef(path=str(path), name="Work")]
    [signal] = adapter.collect_thread_signals(100)
    assert signal.turn_count == 2 and signal.status == "archived"
    assert signal.workspace == str(path)
    assert adapter.configure_effort("a", {"reasoningEffort": "high"})
    assert not adapter.configure_effort("a", {"model": "gpt-6.2-sol"})
    assert adapter.escalate_thread("a", t3_binding(), "Continue")[2] == "Continue"


def test_t3_cli_adapter_never_uses_a_linked_workspace_locally(tmp_path):
    runner = Runner()
    adapter = T3CodeAdapter(runner=runner)
    path = tmp_path / "remote-repo"
    workspace = Workspace(kind="new_project", path=str(path), environment_id="air")
    with pytest.raises(AdapterError, match="MCP"):
        adapter.create_project(workspace)
    with pytest.raises(AdapterError, match="MCP"):
        adapter.launch_thread(NativeLaunchCommand(binding=t3_binding(), workspace=workspace, prompt="Hello"))
    assert not path.exists()
    assert not runner.calls


def test_t3_catalog_translates_host_capabilities():
    adapter = T3CodeAdapter(catalog_reader=lambda: {"providers": [{
        "providerInstanceId": "codex", "driverKind": "codex",
        "models": [{"id": "gpt-6.2-sol", "options": [
            {"id": "reasoningEffort", "values": ["low", "medium", "high", "xhigh"]},
            {"id": "fastMode", "values": [True, False]},
        ]}],
    }]})
    [target] = adapter.catalog().targets
    assert target.model == "gpt-6.2-sol" and target.provider_instance_id == "codex"
    assert target.options["reasoningEffort"] == ["low", "medium", "high", "xhigh"]
    assert target.options["fastMode"] == [True, False]


def test_omnigent_rest_catalog_launch_fork_and_effort():
    config = load_config(ROOT / "router.yaml").native_orchestration
    requests = []

    def api(request):
        path = request.url.path
        body = json.loads(request.content) if request.content else {}
        requests.append((request.method, path, body))
        if path == "/v1/agents":
            return httpx.Response(200, json={"data": [
                {"id": "ag_codex", "harness": "codex-native", "model": "gpt-6.2-sol", "effort_levels": ["low", "high"]},
                {"id": "ag_antigravity", "harness": "antigravity-native", "models": ["gemini-4-neon"],
                 "effort_levels": ["low", "medium"], "adaptive_effort": False},
                {"id": "ag_claude", "harness": "claude-native", "model": "claude-opus-5-5",
                 "reasoning_effort": "high"},
            ]})
        if path.endswith("/events"):
            return httpx.Response(202)
        if path == "/v1/hosts":  # targets no agent lists are looked up per host
            return httpx.Response(200, json={"hosts": []})
        if path == "/v1/sessions" and request.method == "POST":
            return httpx.Response(201, json={"id": "conv1", **body})
        if path == "/v1/sessions/conv1/fork":
            return httpx.Response(201, json={"id": "conv2", **body})
        if path == "/v1/hosts/host1/runners":
            return httpx.Response(201, json={"runner_id": "runner2"})
        if path == "/v1/sessions/conv1" and request.method == "PATCH":
            return httpx.Response(200, json=body)
        if path == "/v1/sessions/conv1":
            return httpx.Response(200, json={"harness": "codex-native", "host_id": "host1", "workspace": "/work/branch"})
        raise AssertionError((request.method, path))

    with httpx.Client(transport=httpx.MockTransport(api)) as http:
        adapter = OmnigentAdapter("http://localhost:6767", config=config, http=http)
        assert adapter.is_available()
        catalog = adapter.catalog()
        assert len(catalog.targets) == 3 and catalog.targets[0].adaptive_effort is False
        launch = NativeLaunchCommand(
            binding=omni_binding(), workspace=Workspace(path="/work/main", host_id="host1"),
            prompt="Review the repo", idempotency_key="one",
        )
        receipt = adapter.launch_thread(launch)
        assert adapter.launch_thread(launch) == receipt
        assert receipt.host_thread_id == "conv1" and receipt.observed_binding.options == {"reasoningEffort": "high"}
        assert adapter.configure_effort("conv1", {"reasoningEffort": "low"})
        target = HostBinding(harness_id="claude-native", agent_id="ag_claude", model="claude-opus-5-5", options={"effort": "high"})
        fork = adapter.escalate_thread("conv1", target, "Continue this work")
        assert fork.host_thread_id == "conv2"
    assert ("POST", "/v1/sessions", {
        "agent_id": "ag_codex", "model_override": "gpt-6.2-sol", "reasoning_effort": "high",
        "workspace": "/work/main", "host_id": "host1", "host_type": "external",
    }) in requests
    assert ("POST", "/v1/sessions/conv1/fork", {
        "agent_id": "ag_claude", "model_override": "claude-opus-5-5", "reasoning_effort": "high",
    }) in requests
    assert ("POST", "/v1/hosts/host1/runners", {"session_id": "conv2", "workspace": "/work/branch"}) in requests
    assert ("POST", "/v1/sessions/conv2/events", {
        "type": "message", "data": {"role": "user", "content": [{"type": "input_text", "text": "Continue this work"}]},
    }) in requests


def test_omnigent_loads_exact_efforts_from_live_host_catalog():
    config = load_config(ROOT / "router.yaml").native_orchestration

    def api(request):
        if request.url.path == "/v1/agents":
            return httpx.Response(200, json={"data": [{"id": "ag_native", "harness": "codex-native"}]})
        if request.url.path == "/v1/hosts":
            return httpx.Response(200, json={"hosts": [{"host_id": "h", "status": "online"}]})
        assert request.url.path == "/v1/hosts/h/harnesses/codex-native/model-options"
        return httpx.Response(200, json={"models": [{
            "id": "gpt-6.2-sol", "supportedReasoningEfforts": [{"reasoningEffort": "xhigh"}],
        }]})

    with httpx.Client(transport=httpx.MockTransport(api)) as http:
        adapter = OmnigentAdapter("http://localhost:6767", http=http, config=config)
        [target] = adapter.catalog().targets
    assert target.agent_id == "ag_native" and target.options == {"effort": ["xhigh"]}


def test_omnigent_cli_receipt_and_missing_install():
    fake = Runner((1, {"session_id": "conv-made", "message_queued": False, "url": "http://localhost:6767/c/conv-made"}))
    adapter = OmnigentAdapter(binary="/test/omni", runner=fake, lookup=lambda cmd: cmd)
    req = NativeLaunchCommand(
        binding=omni_binding(), workspace=Workspace(path="/repo"),
        prompt="-follow these steps", idempotency_key="stable",
    )
    receipt = adapter.launch_thread(req)
    assert receipt.status == "failed" and receipt.host_thread_id == "conv-made"
    assert adapter.launch_thread(req) == receipt and len(fake.calls) == 1
    assert fake.calls[0][:2] == ([
        "/test/omni", "session", "create", "--agent-id", "ag_codex", "--model", "gpt-6.2-sol",
        "--json", "--message-file", "-", "--reasoning-effort", "high", "--workspace", "/repo",
    ], "-follow these steps")
    missing = OmnigentAdapter(binary="/missing/omnigent", lookup=lambda cmd: None)
    assert not missing.is_available()
    assert not missing.catalog().targets
    with pytest.raises(AdapterError, match="not installed"):
        missing.launch_thread(req)


def test_omnigent_archive_history_bounded_by_timestamp():
    cfg = load_config(ROOT / "router.yaml").native_orchestration

    def api(request):
        assert request.url.params["include_archived"] == "true"
        if request.url.params.get("after"):
            return httpx.Response(200, json={"data": [{
                "id": "olds", "created_at": 5, "updated_at": 10,
            }], "has_more": False})
        return httpx.Response(200, json={"data": [{
            "id": "archived", "created_at": 70, "updated_at": 120,
            "archived": True, "turn_count": 2, "workspace": "/work",
            "harness": "codex-native", "model_override": "gpt-6.2-sol", "reasoning_effort": "medium",
        }], "has_more": True, "last_id": "archived"})

    with httpx.Client(transport=httpx.MockTransport(api)) as http:
        adapter = OmnigentAdapter("http://localhost:6767", config=cfg, http=http)
        [signal] = adapter.collect_thread_signals(60)
    assert signal.turn_count == 2 and signal.binding.options == {"effort": "medium"}
