"""Policy for native admission, same-model effort, and explicit escalation."""

from __future__ import annotations

import asyncio
import re
import sqlite3
import time
from collections import OrderedDict
from dataclasses import dataclass, replace
from typing import Any, Callable

from . import effort, policy, scrub
from .config import AliasCfg, NativePairCfg, NativeStakes, NativeStakesCfg, NativeTargetCfg, RouterConfig
from .features import Features, extract_features
from .native_quota import NativeQuota
from .native_store import NativeStore, host_thread_id, native_id, opaque_key, structured
from .native_types import (
    CatalogTarget, EscalateRequest, FeedbackRequest, HostBinding, HostCatalog,
    LaunchRequest, ObservedBinding, ReceiptRequest, TurnRequest, Workspace, omnigent_harness,
)
from .semantic import SemanticResult, digest
from .state import is_short_continuation, turn_state_v1

PREVIEW_TTL = 30
PREVIEW_LIMIT = 128
HANDOFF = (
    "Continue this task in the existing worktree. Use the source thread's handoff summary "
    "for the goal, constraints, changes already made, verification and the next unresolved step. "
    "Check the current workspace before editing."
)
_CONFIRMATION = re.compile(r"(?:yes|yep|ok(?:ay)?|sure|go ahead|continue)[.! ]*", re.I)
_COMMAND = (
    r"(?:commit(?: (?:it|this|the changes))?|push(?: (?:it|this|the branch))?|"
    r"open (?:an? )?(?:draft )?(?:pr|pull request)|"
    r"run (?:the )?(?:tests|test suite|pytest(?: -q)?)|"
    r"format(?: (?:the code|it|the files|the changes))?|lgtm)"
)
_WRAP_UP = re.compile(
    rf"(?:(?:looks good|lgtm|thanks|okay)[,!.— -]+)?(?:please )?{_COMMAND}"
    rf"(?:(?:[,;] *(?:(?:and|then) )?| (?:and|then) ){_COMMAND})*[.! ]*",
    re.I,
)


class NativeError(Exception):
    def __init__(self, status: int, kind: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.kind = kind


@dataclass(frozen=True)
class Candidate:
    lane: str
    pair: NativePairCfg
    entry: CatalogTarget
    binding: HostBinding
    ladder: list[str]


def _message_features(message: str) -> Features:
    return replace(extract_features({"messages": [{"role": "user", "content": message}]}), has_tools=True)


def _value(answers: dict[str, Any], name: str, kind: str) -> Any:
    answer = answers.get(name, {})
    return answer.get(kind) if isinstance(answer, dict) else None


def _elapsed(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 3)


def _matches_host(expected: Any, entry: HostBinding, host: str) -> bool:
    if host == "t3_code":
        return (
            entry.provider_instance_id == expected.provider_instance_id
            and entry.driver_kind in (None, expected.driver_kind)
        )
    return bool(entry.harness_id and omnigent_harness(entry.harness_id) == omnigent_harness(expected.harness_id))


def _effort_key(target: NativeTargetCfg, host: str, options: dict[str, Any]) -> str:
    preferred = target.hosts[host].effort_option_key or target.effort_option_key
    if preferred in options:
        return preferred
    if target.effort_option_key in options:
        return target.effort_option_key
    return preferred


def workspace_identity(workspace: Workspace) -> tuple[str | None, str | None]:
    # Prefer the project root, which stays the same across fresh worktrees.
    path = workspace.path
    key = path.rstrip("/\\") if path else workspace.project_id
    hint = scrub.workspace_hint(f"<cwd>{path}</cwd>") if path else None
    if key and workspace.environment_id:
        return opaque_key("workspace", f"{workspace.environment_id}\0{key}"), hint
    return (opaque_key("workspace", key) if key else None, hint)


class NativeService:
    def __init__(
        self, config: RouterConfig, store: NativeStore, quota: NativeQuota,
        decider: Callable[[], Any],
    ) -> None:
        self.config = config
        self.cfg = config.native_orchestration
        self.store = store
        self.quota = quota
        self._decider = decider
        self.ranks = {name: rank for rank, name in enumerate(self.cfg.lanes)}
        self.preview: OrderedDict[str, tuple[float, SemanticResult]] = OrderedDict()
        self.assessments: dict[str, asyncio.Task[SemanticResult]] = {}

    async def stop_assessments(self) -> None:
        tasks = list(self.assessments.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _classify(
        self, features: Features, timeout: float, questions: list[str], state: Any = None,
    ) -> SemanticResult:
        classify = getattr(self._decider(), "classify", None)
        if classify is None or not questions:
            return SemanticResult(error="classifier unavailable")
        try:
            async with asyncio.timeout(max(0, timeout)):
                return await classify(
                    features, AliasCfg(state_builder="coding_state_v1"),
                    state=state, question_ids=questions, shadow_ids=[],
                )
        except TimeoutError:
            return SemanticResult(error="timeout")
        except Exception:
            return SemanticResult(error="classifier unavailable")

    async def _launch_assessment(self, key: str, features: Features, timeout: float) -> SemanticResult:
        try:
            result = await self._classify(
                features, timeout,
                [q for q in ("task", "difficulty", "harm_if_wrong") if q in self.config.questions],
            )
            if result.ok and all(
                _value(result.answers, name, kind) is not None
                for name, kind in (("difficulty", "score"), ("harm_if_wrong", "noul"))
            ):
                # Cache typed answers, never Jev's prompt-bearing state.
                result = SemanticResult(answers=result.answers)
                self.preview[key] = (time.monotonic(), result)
                if len(self.preview) > PREVIEW_LIMIT:
                    self.preview.popitem(last=False)
            elif result.ok:
                result = SemanticResult(error="classification missing scores")
            return result
        finally:
            self.assessments.pop(key, None)

    def _candidates(self, host: str, catalog: HostCatalog) -> list[Candidate]:
        out = []
        for lane, cfg in self.cfg.lanes.items():
            for pair in cfg.pairs:
                target = self.cfg.targets[pair.target]
                expected = target.hosts.get(host)
                if expected is None:
                    continue
                for item in catalog.targets:
                    if not item.available or item.model != target.model or not _matches_host(expected, item, host):
                        continue
                    option_key = _effort_key(target, host, item.options)
                    supported = item.options.get(option_key, [])
                    if pair.effort not in supported:
                        continue
                    ladder = [rung for rung in target.effort_ladder if rung in supported]
                    binding = HostBinding(
                        provider_instance_id=expected.provider_instance_id, driver_kind=expected.driver_kind,
                        harness_id=item.harness_id, agent_id=item.agent_id,
                        model=target.model, options={option_key: pair.effort},
                    )
                    out.append(Candidate(lane, pair, item, binding, ladder))
                    break
        return out

    def _selected(self, candidate: Candidate) -> dict[str, Any]:
        target = self.cfg.targets[candidate.pair.target]
        return {
            "target_key": candidate.pair.target, "harness": target.harness,
            "model": target.model, "effort": candidate.pair.effort,
            "host_binding": candidate.binding.model_dump(exclude_none=True),
            "qualification_ref": candidate.pair.qualification_ref,
        }

    def _adaptive(self, candidate: Candidate | None) -> dict[str, Any]:
        if candidate is None:
            return {"enabled": False, "effort_ladder": [], "cache_safe_policy": "false"}
        guard = self.cfg.targets[candidate.pair.target].cache_safe_effort_change
        return {
            "enabled": candidate.entry.adaptive_effort and len(candidate.ladder) > 1 and guard is not False,
            "effort_ladder": candidate.ladder,
            "cache_safe_policy": guard or "false",
        }

    def _lane(
        self, stakes_name: NativeStakes, requested_protection: bool,
        answers: dict[str, Any], features: Features,
    ) -> tuple[str, str, bool, NativeStakesCfg]:
        stakes = self.cfg.stakes.get(stakes_name) or NativeStakesCfg()
        lanes = list(self.ranks)
        floor = "native_workhorse" if "native_workhorse" in self.ranks else lanes[0]
        lane = lanes[0]
        rule = "default"
        policy_protected = False
        if answers:
            for item in self.config.policy.rules:
                mapped = self.cfg.rule_lanes.get(item.name)
                if mapped and policy.matches(item.when, answers, features):
                    lane, rule, policy_protected = mapped, item.name, item.protected
                    break
            # Design and prose have lanes of their own, but only below the
            # hard, harm and careful rules, which keep the lane they chose.
            task = _value(answers, "task", "choice")
            special = self.cfg.task_lanes.get(task) if isinstance(task, str) else None
            if special and not policy_protected and self.ranks[lane] <= self.ranks[floor]:
                lane, rule = special, f"task:{task}"
        else:
            lane, rule = floor, "classifier_fallback"
        # A high-consequence rule protects admission even when a harder rule
        # matched earlier in the HTTP policy's order.
        harm_rule = next((item for item in self.config.policy.rules if item.name == "high_harm"), None)
        if harm_rule and harm_rule.protected and policy.matches(harm_rule.when, answers, features):
            harm_lane = self.cfg.rule_lanes.get(harm_rule.name)
            if harm_lane and self.ranks[harm_lane] > self.ranks[lane]:
                lane, rule = harm_lane, harm_rule.name
            policy_protected = True
        protected = requested_protection or stakes.protected or policy_protected
        if stakes_name != "quick" and self.ranks[lane] < self.ranks[floor]:
            lane = floor
        if stakes.min_lane and self.ranks[lane] < self.ranks[stakes.min_lane]:
            lane = stakes.min_lane
        if stakes.preferred_lane_cap and not protected and answers:
            if self.ranks[lane] > self.ranks[stakes.preferred_lane_cap]:
                lane = stakes.preferred_lane_cap
        return lane, rule, protected, stakes

    def _pick(
        self, candidates: list[Candidate], lane: str, quota: list[dict[str, Any]], allow: bool,
    ) -> tuple[Candidate | None, Candidate | None]:
        # A specialist lane is nobody's fallback: only its own work lands there.
        same_or_stronger = [
            c for c in candidates
            if self.ranks[c.lane] >= self.ranks[lane] and (c.lane == lane or not self.cfg.lanes[c.lane].specialist)
        ]
        intended = next(iter(same_or_stronger), None)
        if intended is None or not allow:
            return intended, intended
        by_harness = {row["id"]: row for row in quota}

        def pressure(c: Candidate) -> tuple[bool, float]:
            row = by_harness.get(self.cfg.targets[c.pair.target].harness, {})
            return row.get("exhausted", False), row.get("pressure", 0.0)

        spent, score = pressure(intended)
        if not spent and score <= self.config.quota_policy.demote_above:
            return intended, intended
        peers = [
            c for c in same_or_stronger if c.lane == intended.lane and c.pair.equivalent
        ]
        selected = min([intended, *peers], key=pressure)
        return selected, intended

    async def launch(self, req: LaunchRequest) -> dict[str, Any]:
        started = time.perf_counter()
        host = req.host or self.cfg.default_host
        idem = opaque_key("native-launch", req.idempotency_key) if req.mode == "commit" else None
        if idem and (stored := self.store.by_key(idem)):
            return {**stored["response_json"], "cache_hit": True, "latency_ms": _elapsed(started)}
        catalog = req.host_catalog.model_dump(exclude_none=True)
        key = digest([req.prompt, host, catalog])
        cached = self.preview.get(key)
        hit = cached is not None and time.monotonic() - cached[0] < PREVIEW_TTL
        features = _message_features(req.prompt)
        timeout = self.cfg.launch_timeout_ms / 1000 - (time.perf_counter() - started)
        if hit:
            self.preview.move_to_end(key)
            result = cached[1]
        else:
            task = self.assessments.get(key)
            if task is None:
                task = asyncio.create_task(self._launch_assessment(key, features, timeout))
                self.assessments[key] = task
            try:
                async with asyncio.timeout(max(0, timeout)):
                    result = await asyncio.shield(task)
            except TimeoutError:
                result = SemanticResult(error="timeout")
        answers = result.answers if result.ok else {}
        lane, rule, protected, stakes = self._lane(req.stakes, req.protected, answers, features)
        candidates = self._candidates(host, req.host_catalog)
        quota = self.quota.view()
        picked, intended = self._pick(candidates, lane, quota, stakes.allow_quota_steering and not protected and result.ok)
        if result.error and req.host_catalog.default_binding:
            default = req.host_catalog.default_binding
            picked = next(
                (c for c in candidates if self.ranks[c.lane] >= self.ranks[lane]
                 and c.binding.model == default.model
                 and _matches_host(self.cfg.targets[c.pair.target].hosts[host], default, host)
                 and c.binding.options == default.options),
                picked,
            )
            intended = picked
        selected = self._selected(picked) if picked else None
        for row in quota:
            row["picked"] = bool(selected and row["id"] == selected["harness"])
        scores = {
            "difficulty": _value(answers, "difficulty", "score"),
            "harm_if_wrong": _value(answers, "harm_if_wrong", "noul"),
            "task": _value(answers, "task", "choice"),
        }
        steered = bool(picked and picked != intended)
        if picked is None:
            summary = "No qualified target is available at the required lane. Use the host picker."
        elif result.error:
            summary = "Classification was unavailable. Using a qualified fallback for this host."
        elif steered:
            summary = f"Selected a qualified alternative in {picked.lane} because of quota pressure."
        else:
            summary = f"Selected the qualified {picked.lane} target."
        decision_id = native_id("ndec") if idem else None
        alternatives = []
        if picked:
            lower = next((c for c in candidates if self.ranks[c.lane] < self.ranks[picked.lane]), None)
            higher = next((
                c for c in candidates
                if self.ranks[c.lane] > self.ranks[picked.lane] and not self.cfg.lanes[c.lane].specialist
            ), None)
            for alternative, label in ((higher, "Stronger"), (lower, "Faster")):
                if alternative:
                    alternatives.append({
                        **self._selected(alternative), "label": label,
                    })
        response = structured({
            "decision_id": decision_id or f"nprev_{key[:32]}", "cache_hit": hit, "latency_ms": _elapsed(started),
            "selected": selected or {}, "fallback": "manual" if picked is None else "qualified" if result.error else None,
            "explanation": {
                "rule": rule, "lane": picked.lane if picked else lane, "summary": summary,
                "scores": scores, "quota_steered": steered, "protected": protected,
                "intended_target": intended.pair.target if intended else None,
            },
            "adaptive_effort": self._adaptive(picked), "alternatives": alternatives, "quota_snapshot": quota,
        })
        if not idem:
            return response
        workspace_key, workspace_hint = workspace_identity(req.workspace)
        workspace_target = req.workspace.model_dump(
            include={"kind", "project_id", "environment_id"}, exclude_none=True,
        ) if host == "t3_code" and req.workspace.environment_id else None
        return self.store.save_decision({
            "decision_id": decision_id, "idempotency_key": idem, "created_at": time.time(),
            "host": host, "stakes": req.stakes, "protected": int(protected),
            "workspace_key": workspace_key, "workspace_hint": workspace_hint, "workspace_target": workspace_target,
            "title": self.store.text(req.prompt, scrub.TITLE_MAX_CHARS),
            "prompt_preview": self.store.text(req.prompt, scrub.PREVIEW_MAX_CHARS),
            "config_hash": self.config.config_hash, "rule_name": rule,
            "lane_name": picked.lane if picked else lane, "requested_target": selected,
            "answers_json": answers, "features_json": features.to_facts(),
            "pressures_json": {row["id"]: row["pressure"] for row in quota},
            "catalog_json": catalog, "response_json": response,
        })

    def _decision(self, decision_id: str) -> dict[str, Any]:
        row = self.store.decision(decision_id)
        if row is None:
            raise NativeError(404, "unknown_decision", "Native decision was not found")
        return row

    def _thread(
        self, decision_id: str | None, host: str | None, thread_id: str | None,
    ) -> dict[str, Any]:
        if decision_id:
            row = self._decision(decision_id)
            if (host and host != row["host"]) or (thread_id and host_thread_id(thread_id) != row["host_thread_id"]):
                raise NativeError(409, "thread_mismatch", "Native decision is bound to a different thread")
            return row
        row = self.store.by_thread(host or self.cfg.default_host, thread_id) if thread_id else None
        if row is None:
            raise NativeError(404, "unknown_thread", "Native thread has no launch receipt")
        return row

    def _match_target(self, host: str, binding: HostBinding) -> str | None:
        for key, target in self.cfg.targets.items():
            expected = target.hosts.get(host)
            if expected and target.model == binding.model and _matches_host(expected, binding, host):
                return key
        return None

    def _actual(self, row: dict[str, Any]) -> tuple[str | None, str | None]:
        observed = row["observed_target"]
        requested = row["requested_target"] or {}
        if not observed:
            key = requested.get("target_key")
            target = self.cfg.targets.get(key)
            if row["overridden"] or target is None or row["host"] not in target.hosts:
                return None, None
            return key, requested.get("effort")
        binding = ObservedBinding.model_validate(observed)
        if binding.model is None and not row["overridden"]:
            binding.model = requested.get("model")
        if binding.model is None:
            return None, None
        if not row["overridden"]:
            fallback = requested.get("host_binding", {})
            binding = ObservedBinding.model_validate({**fallback, **binding.model_dump(exclude_none=True)})
        key = self._match_target(row["host"], binding)
        if key is None:
            return None, None
        rung = binding.options.get(_effort_key(self.cfg.targets[key], row["host"], binding.options))
        if rung is None and not row["overridden"] and key == requested.get("target_key"):
            rung = requested.get("effort")
        return key, rung if isinstance(rung, str) else None

    def receipt(self, req: ReceiptRequest) -> dict[str, Any]:
        row = self._decision(req.decision_id)
        if req.host and req.host != row["host"]:
            raise NativeError(409, "host_mismatch", "Receipt host differs from the requested host")
        if row["host_thread_id"] and req.host_thread_id and row["host_thread_id"] != host_thread_id(req.host_thread_id):
            raise NativeError(409, "thread_mismatch", "Decision already has a different thread receipt")
        requested = (row["requested_target"] or {}).get("host_binding", {})
        observed = req.observed_binding.model_dump(exclude_none=True) if req.observed_binding else None
        overridden = req.override.overridden
        if observed and requested:
            overridden |= any(
                key in observed and (
                    omnigent_harness(observed[key]) != omnigent_harness(requested[key])
                    if key == "harness_id" else observed[key] != requested[key]
                )
                for key in ("provider_instance_id", "driver_kind", "harness_id", "agent_id", "model")
                if key in requested
            ) or any(
                key in observed["options"] and observed["options"][key] != value
                for key, value in requested["options"].items()
            )
        try:
            saved = self.store.save_receipt(req, observed, overridden)
        except sqlite3.IntegrityError:
            raise NativeError(409, "thread_mismatch", "Thread already has another native decision") from None
        if not saved:
            raise NativeError(409, "thread_mismatch", "Decision already has a different thread receipt")
        return {
            "decision_id": req.decision_id,
            "status": self._decision(req.decision_id)["launch_status"],
            "overridden": bool(row["overridden"] or overridden),
        }

    async def plan_native_turn(self, req: TurnRequest) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            row = self._thread(req.decision_id, req.host, req.host_thread_id)
        except NativeError as exc:
            if exc.status != 404:
                raise
            return self._turn_response(req, started, "unbound", "Thread has no native launch receipt")
        target_key, _ = self._actual(row)
        if target_key != req.current_target_key:
            return self._turn_response(req, started, "binding_mismatch", "Current target could not be confirmed")
        target = self.cfg.targets[target_key]
        if req.current_effort not in target.effort_ladder:
            return self._turn_response(req, started, "unsupported", "The host reported an unsupported current effort")
        if prior := self.store.turn(row["decision_id"], req.turn_index):
            if prior["from_effort"] != req.current_effort:
                return self._turn_response(req, started, "binding_mismatch", "Current effort changed since planning")
            return prior["response_json"]

        catalog = HostCatalog.model_validate(row["catalog_json"] or {})
        entry = next((item for item in catalog.targets if item.available and item.model == target.model
                      and _matches_host(target.hosts[row["host"]], item, row["host"])), None)
        option_key = _effort_key(target, row["host"], entry.options if entry else {})
        ladder = [
            rung for rung in target.effort_ladder
            if entry and rung in entry.options.get(option_key, [])
        ]
        response, result, corrective, recommendation = await self._plan(
            req, row, started, target, entry, ladder, option_key,
        )
        saved = self.store.save_turn({
            "turn_plan_id": response["turn_plan_id"], "decision_id": row["decision_id"],
            "host_thread_id": row["host_thread_id"], "turn_index": req.turn_index, "created_at": time.time(),
            "path": response["path"], "action": response["action"],
            "from_effort": req.current_effort, "to_effort": response["to_effort"],
            "observed_target": {"target_key": target_key, "model": target.model, "effort": req.current_effort},
            "requested_target": {"target_key": target_key, "model": target.model, "effort": response["to_effort"]},
            "answers_json": result.answers, "recommendation": recommendation,
            "reason": response["reason"], "latency_ms": response["latency_ms"], "response_json": response,
        }, previous_applied=req.previous_turn.effort_applied, corrective=corrective)
        if saved["from_effort"] != req.current_effort:
            return self._turn_response(req, started, "binding_mismatch", "Current effort changed since planning")
        return saved

    def _turn_response(
        self, req: TurnRequest, started: float, path: str, reason: str,
        effort_to: str | None = None, option: str | None = None, suggest: bool = False,
    ) -> dict[str, Any]:
        to = effort_to or req.current_effort
        change = req.current_effort != to and option is not None
        return {
            "turn_plan_id": native_id("nturn"), "action": effort.CHANGE if change else effort.KEEP,
            "from_effort": req.current_effort, "to_effort": to,
            "host_option_patch": {option: to} if change else {},
            "path": path, "latency_ms": _elapsed(started),
            "badge": f"effort: {req.current_effort} → {to}" + (" · wrap-up" if path == "local_fast_path" else "") if change else None,
            "reason": reason, "suggest_escalate": suggest,
        }

    async def _plan(
        self, req: TurnRequest, row: dict[str, Any], started: float,
        target: NativeTargetCfg, entry: CatalogTarget | None, ladder: list[str], option_key: str,
    ) -> tuple[dict[str, Any], SemanticResult, bool, str | None]:
        current = req.current_effort
        prev = req.previous_turn
        mode = target.cache_safe_effort_change
        supported = bool(entry and entry.adaptive_effort and current in ladder)
        result = SemanticResult()
        path = "local_fast_path"
        wanted: str | None = None
        suggest = corrective = False
        recommendation = None
        message = req.user_message.strip()
        local = self.cfg.short_turn_fast_path and len(message) <= 160
        if local and (_CONFIRMATION.fullmatch(message) or is_short_continuation(message)):
            reason = "Short continuation keeps the current effort"
        elif local and prev.settled and prev.tool_failures == 0 and _WRAP_UP.fullmatch(message):
            reason = "Short mechanical wrap-up with settled prior turn"
            if mode == "verified" and supported and "low" in ladder:
                wanted = "low"
            else:
                reason = "Mechanical wrap-up keeps the current effort under the cache policy"
        elif not supported:
            path, reason = "unsupported", "The host has no supported effort ladder for this binding"
        else:
            path = "jev"
            cfg = self.config.adaptive_effort()
            observations = []
            questions = ["difficulty", "harm_if_wrong", "corrective_followup"]
            if prev.tool_failures:
                observations.append({
                    "source": "harness", "kind": "tool_failure", "status": "failure",
                    "summary": f"{prev.tool_failures} tool calls failed on the previous turn",
                })
                questions.append("failure_mode")
            state = turn_state_v1({
                "current_user_request": message,
                "task_request": row["prompt_preview"] if self.store.log_state else None,
                "observations": observations,
            })
            result = await self._classify(
                _message_features(message), self.cfg.turn_timeout_ms / 1000 - (time.perf_counter() - started),
                [q for q in questions if q in self.config.questions], state,
            )
            if result.error:
                path = "fallback_timeout" if result.error == "timeout" else "fallback_error"
                reason = "Classification unavailable. Keeping the current effort."
            else:
                answers = result.answers
                evidence = effort.Evidence(
                    difficulty=_value(answers, "difficulty", "score"),
                    p_hard=policy.p_hard(answers.get("difficulty")),
                    harm_if_wrong=_value(answers, "harm_if_wrong", "noul"),
                    corrective_followup=_value(answers, "corrective_followup", "noul"),
                    failure_mode=_value(answers, "failure_mode", "choice"),
                    short_continuation=bool(_CONFIRMATION.fullmatch(message) or is_short_continuation(message)),
                )
                priors = self.store.turns(row["decision_id"], req.turn_index, cfg.downgrade_confirmations)
                # Missing or intervening turns break consecutive confirmations.
                by_index = {row["turn_index"]: row for row in priors}
                recommendations = [
                    item["recommendation"] if item and item["from_effort"] == current else None
                    for item in (
                        by_index.get(index)
                        for index in range(max(2, req.turn_index - cfg.downgrade_confirmations), req.turn_index)
                    )
                ]
                base = self._actual(row)[1]
                plan = effort.plan_turn(
                    cfg=cfg, ladder=ladder, current=current, base=base if base in ladder else current,
                    floor=ladder[0], evidence=evidence, recommendations=recommendations,
                    protected=bool(row["protected"]),
                )
                reason, recommendation = plan.reason, plan.recommendation
                wanted = plan.to_effort
                corrective = (
                    evidence.corrective_followup is not None
                    and evidence.corrective_followup >= cfg.thresholds.corrective_followup
                    and evidence.failure_mode not in effort.NOT_A_REASONING_PROBLEM
                )
                suggest = current == ladder[-1] and (
                    corrective or (evidence.difficulty is not None and evidence.difficulty >= 3.0)
                    or (evidence.p_hard is not None and evidence.p_hard >= cfg.targets.p_hard_top)
                )
                if wanted != current and mode is False:
                    wanted, reason = None, "The target's cache policy disables effort changes"
                if wanted and ladder.index(wanted) < ladder.index(current) and mode == "up_only":
                    if prev.estimated_context_tokens is None or prev.estimated_context_tokens > 16_000:
                        wanted, reason = None, "The cache policy blocks lowering effort at this context size"
        return (
            self._turn_response(req, started, path, reason, wanted, option_key, suggest),
            result, corrective, recommendation,
        )

    def rank(self, key: str | None, rung: str | None) -> int | None:
        target = self.cfg.targets.get(key or "")
        if target is None or rung not in target.effort_ladder:
            return None
        index = target.effort_ladder.index(rung)
        ranks = [
            self.ranks[name] for name, lane in self.cfg.lanes.items() for pair in lane.pairs
            if pair.target == key and target.effort_ladder.index(pair.effort) <= index
        ]
        return max(ranks, default=None)

    def escalate(self, req: EscalateRequest) -> dict[str, Any]:
        row = self._thread(req.decision_id, req.host, req.host_thread_id)
        key, initial_rung = self._actual(row)
        rung = initial_rung
        turns = self.store.turns(row["decision_id"], 2**63 - 1, 1)
        if turns and turns[0]["observed_target"]["target_key"] == key:
            rung = turns[0]["observed_target"]["effort"]
        rung = req.current_effort or rung
        ladder = self.cfg.targets[key].effort_ladder if key in self.cfg.targets else []
        if initial_rung in ladder and rung in ladder and ladder.index(initial_rung) > ladder.index(rung):
            rung = initial_rung
        rank = self.rank(key, rung)
        initial_rank = self.rank(key, initial_rung)
        if rank is None:
            rank = initial_rank
        elif initial_rank is not None:
            rank = max(rank, initial_rank)
        if rank is None:
            raise NativeError(409, "unqualified_binding", "Current binding has no qualified lane")
        host = req.target_host or row["host"]
        catalog = req.host_catalog.model_dump(exclude_none=True)
        idem = opaque_key(
            f"native-escalate:{row['decision_id']}",
            req.idempotency_key or digest([host, catalog, key, rung]),
        )
        if stored := self.store.by_key(idem):
            return stored["response_json"]
        picked = next((
            c for c in self._candidates(host, req.host_catalog)
            if self.ranks[c.lane] > rank and not self.cfg.lanes[c.lane].specialist and (
                c.pair.target != key or
                self.cfg.targets[key].effort_ladder.index(c.pair.effort)
                > self.cfg.targets[key].effort_ladder.index(rung)
            )
        ), None)
        if picked is None:
            raise NativeError(409, "no_stronger_target", "No strictly stronger qualified target is available")
        escalation_id = native_id("ndec")
        selected = self._selected(picked)
        response = structured({
            "escalation_decision_id": escalation_id, "parent_decision_id": row["decision_id"],
            "target_binding": selected["host_binding"], "selected": selected,
            "host": host, "handoff_prompt_template": HANDOFF,
        })
        return self.store.save_decision({
            "decision_id": escalation_id, "idempotency_key": idem, "created_at": time.time(),
            "host": host, "parent_decision_id": row["decision_id"],
            "escalation_reason": self.store.text(req.reason), "stakes": row["stakes"],
            "protected": row["protected"], "workspace_key": row["workspace_key"],
            "workspace_hint": row["workspace_hint"],
            "workspace_target": row["workspace_target"] if host == "t3_code" else None,
            "title": row["title"] if self.store.log_state else None,
            "config_hash": self.config.config_hash, "rule_name": "escalation", "lane_name": picked.lane,
            "requested_target": selected, "catalog_json": catalog, "response_json": response,
        }, parent=row["decision_id"])

    def feedback(self, req: FeedbackRequest) -> dict[str, Any]:
        self._decision(req.decision_id)
        signal_id, _ = self.store.signal(
            req.decision_id, "explicit_feedback", req.verdict, 2.0,
            {"note": self.store.text(req.note)},
        )
        return {"decision_id": req.decision_id, "signal_id": signal_id, "verdict": req.verdict}

    def status(self) -> dict[str, Any]:
        recent = []
        for row in self.store.recent():
            decision = row["decision_id"]
            key, current_effort = self._actual(row)
            requested = row["requested_target"] or {}
            target = self.cfg.targets.get(key or "")
            turns = self.store.turns(decision, 2**63 - 1, 1)
            feedback = self.store.feedback_state(decision)
            recent.append({
                "decision_id": decision, "parent_decision_id": row["parent_decision_id"],
                "created_at": row["created_at"], "title": row["title"] or "Native thread",
                "host": row["host"], "host_thread_id": row["host_thread_id"],
                "focus_handle": row["focus_handle"] or row["host_thread_id"],
                "focus_url": row["focus_handle"], "stakes": row["stakes"],
                "workspace_target": row["workspace_target"],
                "harness": target.harness if target else requested.get("harness"),
                "model": (row["observed_target"] or {}).get("model", requested.get("model")),
                "effort": turns[0]["from_effort"] if turns else current_effort,
                "requested_target": row["requested_target"],
                "observed_binding": row["observed_target"], "overridden": bool(row["overridden"]),
                "launch_status": row["launch_status"], "feedback": feedback, "feedback_state": feedback,
                "effort_transitions": list(reversed(self.store.transitions(decision))),
            })
        proposals = [
            {
                "id": row["proposal_id"], "proposal_id": row["proposal_id"],
                "headline": row["headline"], "evidence_counts": row["evidence_json"]["counts"],
                "preview_url": f"/dashboard#rules?proposal={row['proposal_id']}",
            }
            for row in self.store.pending_proposals()
            if row["evidence_json"].get("config_hash") == self.config.config_hash
        ]
        return {
            "quota_snapshot": self.quota.view(), "recent_decisions": recent,
            "pending_proposals": proposals, "eval_proposals": proposals,
        }

    def collect_signals(self, adapters: Any, *, since_ts: float | None = None) -> dict[str, Any]:
        from .native_signals import collect_signals

        return collect_signals(self, adapters, since_ts=since_ts)
