"""Collect native host metadata and turn repeated feedback into reviewable proposals."""

from __future__ import annotations

import time
from collections import Counter, defaultdict
from typing import TYPE_CHECKING, Any

import yaml

from .native_store import host_thread_id, opaque_key
from .native_types import HostCatalog

if TYPE_CHECKING:
    from .native import NativeService
    from .native_adapters import OrchestratorAdapter
    from .native_types import HostSignal

RESTART_SECONDS = 10 * 60
REVIEW_SECONDS = 7 * 24 * 60 * 60
ABANDONED = {"abandoned", "archived", "closed", "cancelled", "canceled"}


def _signal_rank(service: NativeService, host: str, signal: HostSignal) -> int | None:
    if signal.binding is None:
        return None
    key = service._match_target(host, signal.binding)
    if key is None:
        return None
    target = service.cfg.targets[key]
    option = target.hosts[host].effort_option_key or target.effort_option_key
    rung = signal.binding.options.get(option, signal.binding.options.get(target.effort_option_key))
    if isinstance(rung, str):
        return service.rank(key, rung)
    # If the host reports only a model, use its weakest qualified rung.
    # The replacement must be strictly stronger even at that setting.
    return min(
        (service.ranks[name] for name, lane in service.cfg.lanes.items()
         if any(pair.target == key for pair in lane.pairs)),
        default=None,
    )


def _restarts(
    service: NativeService, host: str, signals: list[HostSignal], decisions: list[dict[str, Any]],
) -> int:
    by_id = {host_thread_id(signal.host_thread_id): signal for signal in signals}
    candidates: dict[str, list[tuple[float, str, int]]] = defaultdict(list)
    for signal in signals:
        if not signal.workspace or signal.created_at is None:
            continue
        rank = _signal_rank(service, host, signal)
        if rank is not None:
            key = opaque_key("workspace", signal.workspace.rstrip("/\\"))
            candidates[key].append((signal.created_at, host_thread_id(signal.host_thread_id), rank))
    local = {row["host_thread_id"]: row for row in decisions if row["host"] == host}
    for ident, row in local.items():
        key = row["workspace_key"]
        rank = service.rank(*service._actual(row))
        signal = by_id.get(ident)
        if key and rank is not None and signal and signal.created_at is not None:
            candidates[key].append((signal.created_at, ident, rank))

    inserted = 0
    for ident, row in local.items():
        observed = by_id.get(ident)
        if (
            observed is None or observed.status.lower() not in ABANDONED or observed.updated_at is None
            or observed.turn_count is None or observed.turn_count > 2
        ):
            continue
        rank = service.rank(*service._actual(row))
        if rank is None:
            continue
        restart = min(
            (item for item in candidates[row["workspace_key"]]
             if item[1] != ident and item[2] > rank
             and 0 <= item[0] - observed.updated_at <= RESTART_SECONDS),
            default=None,
        )
        if restart is None:
            continue
        restarted = local.get(restart[1])
        # The explicit escalation already carries stronger evidence.
        if restarted and restarted["parent_decision_id"] == row["decision_id"]:
            continue
        _, added = service.store.signal(
            row["decision_id"], "abandon_restart", "too_weak", 1.0,
            {"replacement_decision_id": restarted["decision_id"] if restarted else None,
             "replacement_thread_id": restart[1], "seconds_after_close": round(restart[0] - observed.updated_at)},
            source_key=f"abandon_restart:{row['decision_id']}",
        )
        inserted += added
    return inserted


def _overrides(
    service: NativeService, host: str, signals: list[HostSignal], decisions: list[dict[str, Any]],
) -> int:
    observed = {host_thread_id(signal.host_thread_id): signal.binding for signal in signals}
    inserted = 0
    for row in decisions:
        if row["host"] != host or row["overridden"]:
            continue
        binding = observed.get(row["host_thread_id"])
        requested = row["observed_target"] or (row["requested_target"] or {}).get("host_binding")
        if not binding or not requested:
            continue
        actual = binding.model_dump(exclude_none=True, exclude={"options"})
        if not any(field in actual and actual[field] != requested.get(field, actual[field])
                   for field in ("model", "provider_instance_id", "harness_id", "agent_id")):
            continue
        _, added = service.store.signal(
            row["decision_id"], "override", "overridden", 1.5,
            {"source": "host_metadata", "observed_binding": actual},
            source_key=f"override:{row['decision_id']}",
        )
        inserted += added
    return inserted


def _fill_thread_metadata(
    adapter: OrchestratorAdapter, signals: list[HostSignal], decisions: list[dict[str, Any]], since: float,
) -> list[HostSignal]:
    inspect_thread = getattr(adapter, "inspect_thread", None)
    if inspect_thread is None:
        return signals
    by_id = {host_thread_id(signal.host_thread_id): signal for signal in signals}
    for row in decisions:
        ident = row["host_thread_id"]
        if row["host"] != adapter.host_id or ident.startswith("redacted:"):
            continue
        known = by_id.get(ident)
        if known and (known.turn_count is not None or known.status.lower() not in ABANDONED):
            continue
        try:
            observed = inspect_thread(ident)
        except Exception:
            continue
        if observed.updated_at is not None and observed.updated_at >= since:
            by_id[ident] = observed
    return list(by_id.values())


def _propose(service: NativeService, since: float) -> int:
    groups: dict[tuple[str, str], dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in service.store.signals_since(since):
        rule, lane = row["rule_name"], row["lane_name"]
        if (
            not rule or lane not in service.ranks or row["protected"] or row["overridden"]
            or row["stakes"] != "normal" or row["config_hash"] != service.config.config_hash
            or service.cfg.rule_lanes.get(rule) != lane
            or row["kind"] not in {"explicit_feedback", "escalate", "abandon_restart", "corrective_turn"}
        ):
            continue
        labels = groups[rule, lane]
        decision = row["decision_id"]
        prior = labels.get(decision)
        # Latest explicit feedback wins, and a click outranks inference.
        if prior is None or (row["kind"] == "explicit_feedback" and prior["kind"] != "explicit_feedback"):
            labels[decision] = row
    pending_rules = {
        row["evidence_json"].get("rule") for row in service.store.pending_proposals()
        if row["evidence_json"].get("config_hash") == service.config.config_hash
    }
    names = list(service.ranks)
    new = 0
    for (rule, lane), labels in groups.items():
        if rule in pending_rules:
            continue
        weak = [row for row in labels.values() if row["value"] == "too_weak" and row["weight"] >= 1]
        if len(weak) < 3 or len(weak) / len(labels) < 0.6:
            continue
        # The next lane up the ladder; specialist lanes are not on it.
        stronger = next(
            (name for name in names[service.ranks[lane] + 1:] if not service.cfg.lanes[name].specialist), None,
        )
        if stronger is None:
            continue
        index = service.ranks[stronger]
        # Replay the promotion against the host catalog recorded for each
        # labeled launch. A host without a suitable binding counts as weak.
        remaining_weak = 0
        for signal in weak:
            row = service.store.decision(signal["decision_id"])
            candidates = service._candidates(row["host"], HostCatalog.model_validate(row["catalog_json"] or {}))
            if not any(service.ranks[c.lane] >= index and not service.cfg.lanes[c.lane].specialist for c in candidates):
                remaining_weak += 1
        if remaining_weak / len(labels) > 0.05:
            continue
        draft = f"--- running/router.yaml\n+++ draft/router.yaml\n@@ native_orchestration.rule_lanes @@\n-    {rule}: {lane}\n+    {rule}: {stronger}\n"
        counts = dict(Counter(row["kind"] for row in weak))
        new += service.store.save_proposal(
            f"Try {stronger} for {rule}. {len(weak)} separate threads needed stronger routing.",
            {"rule": rule, "from_lane": lane, "to_lane": stronger, "counts": counts,
             "decision_ids": sorted(row["decision_id"] for row in weak), "labeled_threads": len(labels),
             "config_hash": service.config.config_hash, "remaining_weak": remaining_weak},
            draft,
        )
    return new


def proposal_preview(service: NativeService, proposal_id: str, text: str) -> dict[str, Any] | None:
    row = service.store.proposal(proposal_id)
    if not row or row["evidence_json"]["config_hash"] != service.config.config_hash:
        return None
    evidence = row["evidence_json"]
    node = yaml.compose(text)
    for name in ("native_orchestration", "rule_lanes", evidence["rule"]):
        node = next(
            (value for key, value in node.value if key.value == name), None,
        ) if isinstance(node, yaml.MappingNode) else None
    if not isinstance(node, yaml.ScalarNode) or node.value != evidence["from_lane"]:
        return None
    draft = text[:node.start_mark.index] + evidence["to_lane"] + text[node.end_mark.index:]
    return {
        "id": row["proposal_id"], "headline": row["headline"], "draft_yaml": draft,
        "labeled_threads": evidence["labeled_threads"], "before_weak": sum(evidence["counts"].values()),
        "remaining_weak": evidence["remaining_weak"],
    }


def collect_signals(
    service: NativeService, adapters: list[OrchestratorAdapter], *, since_ts: float | None = None,
) -> dict[str, Any]:
    since = since_ts if since_ts is not None else time.time() - REVIEW_SECONDS
    decisions = service.store.launched_since(since - RESTART_SECONDS)
    collected = 0
    checked = []
    unavailable = []
    for adapter in adapters:
        try:
            if not adapter.is_available():
                unavailable.append(adapter.host_id)
                continue
            signals = adapter.collect_thread_signals(since)
        except Exception:
            unavailable.append(adapter.host_id)
            continue
        signals = _fill_thread_metadata(adapter, signals, decisions, since)
        collected += _restarts(service, adapter.host_id, signals, decisions)
        collected += _overrides(service, adapter.host_id, signals, decisions)
        checked.append(adapter.host_id)
    return {
        "new_signals": collected, "new_proposals": _propose(service, since),
        "checked_hosts": checked, "unavailable_hosts": unavailable,
    }
