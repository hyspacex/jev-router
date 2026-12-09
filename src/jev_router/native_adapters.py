"""Host-owned execution using the T3 CLI and Omnigent session interfaces."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
import webbrowser
from pathlib import Path
from typing import Any, Callable, Protocol
from urllib.parse import quote, urlsplit

import httpx

from .config import NativeOrchestrationCfg
from .native_types import (
    CatalogTarget, HostBinding, HostCatalog, HostSignal, LaunchReceipt, NativeLaunchCommand,
    ProjectRef, Workspace, omnigent_harness,
)
from .quota import parse_timestamp


class AdapterError(RuntimeError):
    pass


class OrchestratorAdapter(Protocol):
    host_id: str

    def is_available(self) -> bool: ...
    def catalog(self) -> HostCatalog: ...
    def list_projects(self) -> list[ProjectRef]: ...
    def create_project(self, spec: Workspace) -> ProjectRef: ...
    def launch_thread(self, req: NativeLaunchCommand) -> LaunchReceipt: ...
    def focus_thread(self, host_thread_id: str) -> None: ...
    def configure_effort(self, host_thread_id: str, option_patch: dict[str, Any]) -> bool: ...
    def escalate_thread(self, host_thread_id: str, target: HostBinding, note: str | None) -> LaunchReceipt: ...
    def collect_thread_signals(self, since_ts: float) -> list[HostSignal]: ...


def _run(argv: list[str], *, input: str | None, cwd: str | None, timeout: float) -> subprocess.CompletedProcess:
    return subprocess.run(argv, input=input, cwd=cwd, timeout=timeout, capture_output=True, text=True)


class _CLI:
    def __init__(
        self, binary: str, runner: Callable[..., subprocess.CompletedProcess], timeout: float,
        lookup: Callable[[str], str | None],
    ) -> None:
        self.binary = os.path.expanduser(binary)
        self.runner = runner
        self.timeout = timeout
        self.lookup = lookup

    def is_available(self) -> bool:
        return bool(self.lookup(self.binary))

    def run(self, argv: list[str], *, prompt: str | None = None, cwd: str | None = None) -> subprocess.CompletedProcess:
        try:
            return self.runner([self.binary, *argv], input=prompt, cwd=cwd, timeout=self.timeout)
        except (OSError, subprocess.TimeoutExpired):
            raise AdapterError("Host command could not be completed") from None

    def json(self, argv: list[str], *, prompt: str | None = None, partial: bool = False) -> Any:
        result = self.run(argv, prompt=prompt)
        if result.returncode and not partial:
            raise AdapterError(f"Host command exited with status {result.returncode}")
        try:
            return json.loads(result.stdout)
        except (ValueError, TypeError):
            raise AdapterError(f"Host command returned no usable JSON (status {result.returncode})") from None


def _rows(payload: Any, key: str = "data") -> list[dict[str, Any]]:
    items = payload.get(key, []) if isinstance(payload, dict) else payload
    return [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []


def _binding(row: dict[str, Any]) -> HostBinding | None:
    model = row.get("model")
    if not isinstance(model, str) or not model:
        return None
    options = row.get("options") or {}
    return HostBinding(
        provider_instance_id=row.get("providerInstanceId"), driver_kind=row.get("driverKind"),
        model=model, options=options if isinstance(options, dict) else {},
    )


def _t3_receipt(payload: Any, started: float) -> LaunchReceipt:
    row = payload.get("thread") or payload if isinstance(payload, dict) else {}
    ident = row.get("threadId") or row.get("id")
    if not ident:
        raise AdapterError("T3 did not return a thread ID")
    return LaunchReceipt(
        status="launched", host_thread_id=ident, focus_handle=row.get("link"),
        observed_binding=_binding(row), launch_latency_ms=round((time.perf_counter() - started) * 1000),
    )


def t3_catalog(capabilities: dict[str, Any]) -> HostCatalog:
    """Translate the host's orchestrator_capabilities result."""
    targets = []
    for provider in _rows(capabilities, "providers"):
        for model in _rows(provider, "models"):
            if not (provider.get("providerInstanceId") and provider.get("driverKind") and model.get("id")):
                continue
            targets.append(CatalogTarget(
                provider_instance_id=provider["providerInstanceId"], driver_kind=provider["driverKind"],
                model=model["id"], options={
                    row["id"]: row["values"] for row in _rows(model, "options")
                    if row.get("id") and isinstance(row.get("values"), list)
                },
            ))
    return HostCatalog(targets=targets)


class T3CodeAdapter:
    host_id = "t3_code"

    def __init__(
        self, binary: str = "t3", *, runner: Callable = _run,
        lookup: Callable = shutil.which, timeout: float = 15.0,
        projects: list[ProjectRef] | None = None,
        catalog_reader: Callable[[], HostCatalog | dict[str, Any]] | None = None,
        project_reader: Callable[[], list[ProjectRef]] | None = None,
        effort_updater: Callable[[str, dict[str, Any]], bool] | None = None,
        handoff: Callable[[str, HostBinding, str | None], LaunchReceipt] | None = None,
        open_link: Callable[[str], Any] = webbrowser.open,
    ) -> None:
        self.cli = _CLI(binary, runner, timeout, lookup)
        self.projects = list(projects or [])
        self.catalog_reader = catalog_reader
        self.project_reader = project_reader
        self.effort_updater = effort_updater
        self.handoff = handoff
        self.open_link = open_link
        self._launched: dict[str, LaunchReceipt] = {}
        self._workspaces: dict[str, Workspace] = {}

    def is_available(self) -> bool:
        return self.cli.is_available()

    def catalog(self) -> HostCatalog:
        # The CLI does not expose capabilities. Use the host's actual catalog
        # (for example orchestrator_capabilities), supplied by the integrator.
        if self.catalog_reader is None:
            return HostCatalog()
        data = self.catalog_reader()
        return data if isinstance(data, HostCatalog) else t3_catalog(data)

    def list_projects(self) -> list[ProjectRef]:
        return self.project_reader() if self.project_reader else list(self.projects)

    def create_project(self, spec: Workspace) -> ProjectRef:
        if spec.environment_id is not None:
            raise AdapterError("Linked T3 projects require the T3 MCP API")
        path = spec.path
        if spec.kind == "scratch" and path is None:
            path = tempfile.mkdtemp(prefix="jev-t3-")
        if not path or not Path(path).is_absolute():
            raise AdapterError("T3 project creation needs an absolute workspace path")
        if spec.kind == "new_project":
            Path(path).mkdir(parents=True, exist_ok=True)
        args = ["project", "add"]
        if spec.name:
            args += ["--title", spec.name]
        result = self.cli.run([*args, path])
        if result.returncode:
            raise AdapterError(f"T3 project add exited with status {result.returncode}")
        project = ProjectRef(path=path, name=spec.name or Path(path).name)
        self.projects.append(project)
        return project

    def launch_thread(self, req: NativeLaunchCommand) -> LaunchReceipt:
        if req.workspace.environment_id is not None:
            raise AdapterError("Linked T3 launches require the T3 MCP API")
        if req.idempotency_key and req.idempotency_key in self._launched:
            return self._launched[req.idempotency_key]
        workspace, binding = req.workspace, req.binding
        if not binding.provider_instance_id:
            raise AdapterError("T3 launch needs a provider instance ID")
        if workspace.strategy == "existing_worktree":
            raise AdapterError("Attaching an existing worktree requires the T3 host launch API")
        project = workspace.project_id or workspace.path
        if workspace.kind in {"new_project", "scratch"} and not workspace.project_id:
            project = self.create_project(workspace).path
        if not project:
            raise AdapterError("T3 launch needs a project ID or path")
        args = ["thread", "start", "--provider", binding.provider_instance_id, "--model", binding.model]
        for key, value in binding.options.items():
            args += ["--option", f"{key}={json.dumps(value) if not isinstance(value, str) else value}"]
        if workspace.strategy == "worktree":
            args += ["--worktree", workspace.base_ref or "HEAD"]
            if workspace.branch:
                args += ["--branch", workspace.branch]
        started = time.perf_counter()
        receipt = _t3_receipt(
            self.cli.json([*args, "--generate-title", "--json", "--", project, "-"], prompt=req.prompt),
            started,
        )
        self._workspaces[receipt.host_thread_id] = workspace
        if req.idempotency_key:
            self._launched[req.idempotency_key] = receipt
        return receipt

    def _show(self, ident: str) -> dict[str, Any]:
        payload = self.cli.json(["thread", "show", "--messages", "0", "--json", "--", ident])
        return payload.get("thread") or payload if isinstance(payload, dict) else {}

    def focus_thread(self, host_thread_id: str) -> None:
        workspace = self._workspaces.get(host_thread_id)
        try:
            link = self._show(host_thread_id).get("link")
        except AdapterError:
            link = None
        if link:
            self.open_link(link)
        elif workspace and workspace.path:
            result = self.cli.run(["app", "--", workspace.path])
            if result.returncode:
                raise AdapterError(f"T3 app exited with status {result.returncode}")
        else:
            raise AdapterError("T3 returned no link or project path to focus")

    def configure_effort(self, host_thread_id: str, option_patch: dict[str, Any]) -> bool:
        return bool(self.effort_updater and _effort_only(option_patch)
                    and self.effort_updater(host_thread_id, option_patch))

    def escalate_thread(self, host_thread_id: str, target: HostBinding, note: str | None) -> LaunchReceipt:
        if self.handoff:
            return self.handoff(host_thread_id, target, note)
        raise AdapterError("T3 portable handoff requires the host handoff API")

    def collect_thread_signals(self, since_ts: float) -> list[HostSignal]:
        signals = []
        for project in self.list_projects():
            selector = project.project_id or project.path
            if not selector:
                continue
            rows = _rows(self.cli.json(["thread", "list", "--project", selector, "--json"]), "threads")
            for row in rows:
                updated = parse_timestamp(row.get("updatedAt"))
                if not row.get("threadId") or updated is None or updated < since_ts:
                    continue
                # Only look up age/turn-count details for possible abandonments.
                if row.get("status") in {"archived", "closed", "abandoned", "cancelled"}:
                    row = {**row, **self._show(row["threadId"])}
                signals.append(HostSignal(
                    host_thread_id=row["threadId"], workspace=project.path or selector,
                    created_at=parse_timestamp(row.get("createdAt")), updated_at=updated,
                    status="archived" if row.get("archived") else row.get("status", ""),
                    turn_count=row.get("runCount"), binding=_binding(row),
                ))
        return signals

    def inspect_thread(self, ident: str) -> HostSignal:
        row = self._show(ident)
        return HostSignal(
            host_thread_id=ident, workspace=row.get("worktreePath"),
            created_at=parse_timestamp(row.get("createdAt")), updated_at=parse_timestamp(row.get("updatedAt")),
            status="archived" if row.get("archived") else row.get("status", ""),
            turn_count=row.get("runCount"), binding=_binding(row),
        )


_EFFORT_KEYS = {"reasoningEffort", "thought_level", "effort", "reasoning_effort"}
_OMNI_CLI_AGENTS = {"codex-native": "codex", "claude-native": "claude", "antigravity-native": "agy"}
_OMNI_LIVE_EFFORT = {"codex", "codex-native", "claude-sdk", "claude-native"}


def _effort_only(options: dict[str, Any]) -> str | None:
    if len(options) != 1:
        return None
    key, value = next(iter(options.items()))
    return value if key in _EFFORT_KEYS and isinstance(value, str) and value else None


def _model_efforts(options: dict[str, Any], model: str) -> list[str]:
    row = next((item for item in _rows(options, "models") if model in (item.get("id"), item.get("model"))), None)
    if row is None:
        return []
    efforts = [
        effort["reasoningEffort"] for effort in _rows(row, "supportedReasoningEfforts")
        if effort.get("reasoningEffort")
    ]
    return efforts or ([row["defaultReasoningEffort"]] if row.get("defaultReasoningEffort") else [])


class OmnigentAdapter:
    host_id = "omnigent"

    def __init__(
        self, base_url: str | None = None, binary: str = "omni", *,
        config: NativeOrchestrationCfg | None = None, http: httpx.Client | None = None,
        runner: Callable = _run, lookup: Callable = shutil.which, timeout: float = 15.0,
        open_link: Callable[[str], Any] = webbrowser.open, host_id: str | None = None,
    ) -> None:
        if base_url:
            url = urlsplit(base_url)
            if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.query or url.fragment:
                raise ValueError("Omnigent needs an HTTP base URL without embedded credentials")
        self.base_url = base_url.rstrip("/") if base_url else None
        self.config = config or NativeOrchestrationCfg()
        self.http = http
        self.cli = _CLI(binary, runner, timeout, lookup)
        self.timeout = timeout
        self.open_link = open_link
        self.connected_host = host_id
        self._focus: dict[str, str] = {}
        self._launched: dict[str, LaunchReceipt] = {}

    def _request(self, method: str, path: str, *, timeout: float | None = None, **kwargs: Any) -> Any:
        if self.base_url is None:
            raise AdapterError("Omnigent REST URL is not configured")
        client = self.http or httpx
        try:
            response = client.request(method, f"{self.base_url}{path}", timeout=timeout or self.timeout, **kwargs)
            response.raise_for_status()
            return response.json() if response.content else {}
        except httpx.HTTPStatusError as exc:
            raise AdapterError(f"Omnigent replied HTTP {exc.response.status_code}") from None
        except (httpx.HTTPError, ValueError):
            raise AdapterError("Omnigent REST request could not be completed") from None

    def is_available(self) -> bool:
        if self.base_url:
            try:
                self._request("GET", "/v1/agents", params={"limit": 1}, timeout=1.0)
                return True
            except AdapterError:
                return False
        return self.cli.is_available()

    def _agents(self) -> list[dict[str, Any]]:
        return _rows(self._request("GET", "/v1/agents", params={"limit": 1000}))

    def _online_host(self) -> str | None:
        if self.connected_host:
            return self.connected_host
        hosts = _rows(self._request("GET", "/v1/hosts"), "hosts")
        online = [row["host_id"] for row in hosts if row.get("status") == "online" and row.get("host_id")]
        return online[0] if len(online) == 1 else None

    def catalog(self) -> HostCatalog:
        if not self.base_url:
            return HostCatalog()
        try:
            agents = self._agents()
        except AdapterError:
            return HostCatalog()
        targets = []
        unresolved = []
        for target in self.config.targets.values():
            binding = target.hosts.get(self.host_id)
            if binding is None:
                continue
            harness = omnigent_harness(binding.harness_id)
            option_key = binding.effort_option_key or target.effort_option_key
            for agent in agents:
                if agent.get("harness") != harness or agent.get("available") is False:
                    continue
                models = agent.get("models") or [agent.get("model")]
                if target.model not in models:
                    unresolved.append((target, binding, option_key, harness, agent))
                    continue
                efforts = agent.get("effort_levels")
                if efforts is None:
                    level = agent.get("reasoning_effort")
                    efforts = [level] if level else []
                rungs = [rung for rung in target.effort_ladder if rung in efforts]
                if not rungs:
                    unresolved.append((target, binding, option_key, harness, agent))
                    continue
                targets.append(CatalogTarget(
                    harness_id=binding.harness_id, model=target.model, agent_id=agent.get("id"),
                    options={option_key: rungs},
                    adaptive_effort=bool(agent.get("adaptive_effort", harness in _OMNI_LIVE_EFFORT)),
                ))
        if unresolved:
            try:
                host = self._online_host()
            except AdapterError:
                host = None
            options = {}
            for target, binding, option_key, harness, agent in unresolved if host else []:
                if harness not in options:
                    try:
                        options[harness] = self._request(
                            "GET", f"/v1/hosts/{quote(host, safe='')}/harnesses/{quote(harness, safe='')}/model-options",
                        )
                    except AdapterError:
                        options[harness] = {}
                efforts = _model_efforts(options[harness], target.model)
                rungs = [rung for rung in target.effort_ladder if rung in efforts]
                if rungs and agent.get("id"):
                    targets.append(CatalogTarget(
                        harness_id=binding.harness_id, model=target.model, agent_id=agent["id"],
                        options={option_key: rungs},
                        adaptive_effort=bool(agent.get("adaptive_effort", harness in _OMNI_LIVE_EFFORT)),
                    ))
        return HostCatalog(targets=targets)

    def list_projects(self) -> list[ProjectRef]:
        if not self.base_url:
            return []
        return [
            ProjectRef(project_id=row.get("id"), name=row.get("name"), path=row.get("workspace"))
            for row in _rows(self._request("GET", "/v1/projects"))
        ]

    def create_project(self, spec: Workspace) -> ProjectRef:
        payload = self._request("POST", "/v1/projects", json={"name": spec.name or Path(spec.path or "Scratch").name})
        return ProjectRef(project_id=payload["id"], name=payload.get("name"), path=spec.path)

    def _agent_id(self, binding: HostBinding) -> str:
        if binding.agent_id:
            return binding.agent_id
        harness = omnigent_harness(binding.harness_id)
        found = [
            row for row in self._agents()
            if row.get("harness") == harness and row.get("available") is not False and row.get("id")
        ]
        exact = [row for row in found if row.get("model") == binding.model]
        if len(exact or found) != 1:
            raise AdapterError("Omnigent needs an unambiguous configured agent for this harness")
        return (exact or found)[0]["id"]

    def _session(self, session_id: str) -> dict[str, Any]:
        return self._request(
            "GET", f"/v1/sessions/{quote(session_id, safe='')}",
            params={"include_items": "false", "include_usage": "false"},
        )

    def _event(self, session_id: str, text: str) -> None:
        self._request("POST", f"/v1/sessions/{quote(session_id, safe='')}/events", json={
            "type": "message", "data": {"role": "user", "content": [{"type": "input_text", "text": text}]},
        })

    def _receipt(
        self, row: dict[str, Any], binding: HostBinding, started: float, status: str = "launched",
    ) -> LaunchReceipt:
        ident = row.get("id") or row.get("session_id")
        if not ident:
            raise AdapterError("Omnigent did not return a session ID")
        link = row.get("url") or (f"{self.base_url}/c/{quote(ident, safe='')}" if self.base_url else None)
        if link:
            self._focus[ident] = link
        observed = None
        if model := row.get("model_override") or row.get("llm_model") or row.get("model"):
            observed = HostBinding(
                harness_id=row.get("harness_override") or row.get("harness") or binding.harness_id,
                agent_id=row.get("agent_id"), model=model,
                options={key: row["reasoning_effort"] for key in binding.options if row.get("reasoning_effort")},
            )
        return LaunchReceipt(
            status=status, host_thread_id=ident, observed_binding=observed, focus_handle=link,
            launch_latency_ms=round((time.perf_counter() - started) * 1000),
        )

    def _launch_cli(self, req: NativeLaunchCommand, started: float) -> LaunchReceipt:
        ws, binding = req.workspace, req.binding
        if ws.strategy != "root" or ws.kind != "project":
            raise AdapterError("Omnigent worktree or project creation requires the REST adapter")
        harness = omnigent_harness(binding.harness_id)
        select = ["--agent-id", binding.agent_id] if binding.agent_id else ["--agent", _OMNI_CLI_AGENTS.get(harness, harness)]
        args = ["session", "create", *select, "--model", binding.model, "--json", "--message-file", "-"]
        if rung := _effort_only(binding.options):
            args += ["--reasoning-effort", rung]
        for flag, value in (("--workspace", ws.path), ("--project-id", ws.project_id), ("--host-id", ws.host_id)):
            if value:
                args += [flag, value]
        row = self.cli.json(args, prompt=req.prompt, partial=True)
        return self._receipt(row, binding, started, "launched" if row.get("message_queued") is True else "failed")

    def launch_thread(self, req: NativeLaunchCommand) -> LaunchReceipt:
        if req.idempotency_key and req.idempotency_key in self._launched:
            return self._launched[req.idempotency_key]
        if not req.binding.harness_id or (req.binding.options and not _effort_only(req.binding.options)):
            raise AdapterError("Omnigent launch needs a harness and a supported effort option")
        started = time.perf_counter()
        if self.base_url:
            receipt = self._launch_rest(req, started)
        elif self.cli.is_available():
            receipt = self._launch_cli(req, started)
        else:
            raise AdapterError("Omnigent is not installed and no REST URL is configured")
        if req.idempotency_key:
            self._launched[req.idempotency_key] = receipt
        return receipt

    def _launch_rest(self, req: NativeLaunchCommand, started: float) -> LaunchReceipt:
        ws, binding = req.workspace, req.binding
        payload = {"agent_id": self._agent_id(binding), "model_override": binding.model}
        if rung := _effort_only(binding.options):
            payload["reasoning_effort"] = rung
        if ws.path:
            payload["workspace"] = ws.path
        host = ws.host_id or (self._online_host() if ws.path or not ws.project_id else None)
        if host:
            payload.update(host_id=host, host_type="external")
        elif ws.path:
            raise AdapterError("Omnigent needs a connected host for this workspace")
        if ws.kind == "new_project" and not ws.project_id:
            ws = ws.model_copy(update={"project_id": self.create_project(ws).project_id})
        if ws.project_id:
            payload["project_id"] = ws.project_id
            if ws.strategy == "root":
                payload["git"] = None
        if ws.strategy != "root":
            if not host or not ws.path:
                raise AdapterError("Omnigent worktrees need a connected host and path")
            git = {"branch_name": ws.branch or f"jev-{time.time_ns():x}"}
            if ws.strategy == "existing_worktree":
                if not ws.branch:
                    raise AdapterError("Existing worktree needs its branch name")
                git["existing_worktree"] = True
            elif ws.base_ref:
                git["base_branch"] = ws.base_ref
            payload["git"] = git
        row = self._request("POST", "/v1/sessions", json=payload)
        receipt = self._receipt(row, binding, started)
        try:
            self._event(receipt.host_thread_id, req.prompt)
        except AdapterError:
            return receipt.model_copy(update={"status": "failed"})
        return receipt.model_copy(update={"launch_latency_ms": round((time.perf_counter() - started) * 1000)})

    def focus_thread(self, host_thread_id: str) -> None:
        url = self._focus.get(host_thread_id)
        if not url and self.base_url:
            url = f"{self.base_url}/c/{quote(host_thread_id, safe='')}"
        if not url:
            raise AdapterError("Omnigent returned no session URL")
        self.open_link(url)

    def configure_effort(self, host_thread_id: str, option_patch: dict[str, Any]) -> bool:
        rung = _effort_only(option_patch)
        if not rung or not self.base_url:
            return False
        try:
            session = self._session(host_thread_id)
            if (session.get("harness_override") or session.get("harness")) not in _OMNI_LIVE_EFFORT:
                return False
            reply = self._request("PATCH", f"/v1/sessions/{quote(host_thread_id, safe='')}", json={"reasoning_effort": rung})
            return reply.get("reasoning_effort") == rung
        except AdapterError:
            return False

    def escalate_thread(self, host_thread_id: str, target: HostBinding, note: str | None) -> LaunchReceipt:
        if not self.base_url:
            raise AdapterError("Cross-harness Omnigent escalation requires the REST adapter")
        started = time.perf_counter()
        source = self._session(host_thread_id)
        workspace, host = source.get("workspace"), source.get("host_id")
        if not workspace or not host:
            raise AdapterError("Omnigent source has no connected workspace to preserve")
        payload = {"agent_id": self._agent_id(target), "model_override": target.model}
        if rung := _effort_only(target.options):
            payload["reasoning_effort"] = rung
        row = self._request("POST", f"/v1/sessions/{quote(host_thread_id, safe='')}/fork", json=payload)
        receipt = self._receipt(row, target, started)
        try:
            self._request("POST", f"/v1/hosts/{quote(host, safe='')}/runners", json={
                "session_id": receipt.host_thread_id, "workspace": workspace,
            })
            if note:
                self._event(receipt.host_thread_id, note)
        except AdapterError:
            return receipt.model_copy(update={"status": "failed"})
        return receipt.model_copy(update={"launch_latency_ms": round((time.perf_counter() - started) * 1000)})

    def collect_thread_signals(self, since_ts: float) -> list[HostSignal]:
        if not self.base_url:
            return []
        out = []
        params = {"limit": 100, "sort_by": "updated_at", "include_archived": "true"}
        cursor = None
        while True:
            if cursor:
                params["after"] = cursor
            payload = self._request("GET", "/v1/sessions", params=params)
            rows = _rows(payload)
            for row in rows:
                updated = parse_timestamp(row.get("updated_at"))
                if not row.get("id") or updated is None or updated < since_ts:
                    continue
                out.append(self._host_signal(row, updated))
            next_cursor = payload.get("last_id")
            if not payload.get("has_more") or not next_cursor or next_cursor == cursor:
                return out
            if rows and (parse_timestamp(rows[-1].get("updated_at")) or 0) < since_ts:
                return out
            cursor = next_cursor

    def _host_signal(self, row: dict[str, Any], updated: float | None) -> HostSignal:
        harness = row.get("harness_override") or row.get("harness")
        model = row.get("model_override") or row.get("llm_model") or row.get("model")
        binding = None
        for target in self.config.targets.values():
            host = target.hosts.get(self.host_id)
            if host and omnigent_harness(host.harness_id) == omnigent_harness(harness) and target.model == model:
                rung = row.get("reasoning_effort")
                binding = HostBinding(
                    harness_id=host.harness_id, model=model, agent_id=row.get("agent_id"),
                    options={(host.effort_option_key or target.effort_option_key): rung} if rung else {},
                )
                break
        return HostSignal(
            host_thread_id=row["id"], workspace=row.get("workspace"),
            created_at=parse_timestamp(row.get("created_at")), updated_at=updated,
            status="archived" if row.get("archived") else row.get("status", ""),
            turn_count=row.get("turn_count"), binding=binding,
        )

    def inspect_thread(self, ident: str) -> HostSignal:
        row = self._session(ident)
        signal = self._host_signal(row, parse_timestamp(row.get("updated_at")))
        if signal.status != "archived" or signal.turn_count is not None:
            return signal
        count = 0
        cursor = None
        for _ in range(3):
            params = {"type": "message", "limit": 20}
            if cursor:
                params["after"] = cursor
            page = self._request("GET", f"/v1/sessions/{quote(ident, safe='')}/items", params=params)
            count += sum(item.get("role") == "user" and not item.get("is_meta") for item in _rows(page))
            if count > 2 or not page.get("has_more"):
                return signal.model_copy(update={"turn_count": count})
            cursor = page.get("last_id")
            if not cursor:
                break
        return signal
