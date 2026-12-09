"""Additive native routing storage on the router's existing SQLite connection."""

from __future__ import annotations

import json
import re
import time
from hashlib import sha256
from typing import Any
from uuid import uuid4

from . import scrub
from .pins import Store, migrate
from .semantic import digest

SCHEMA = """
CREATE TABLE IF NOT EXISTS native_decisions (
    decision_id TEXT PRIMARY KEY,
    idempotency_key TEXT UNIQUE,
    created_at REAL NOT NULL,
    host TEXT NOT NULL,
    host_thread_id TEXT,
    parent_decision_id TEXT REFERENCES native_decisions(decision_id),
    escalation_reason TEXT,
    stakes TEXT NOT NULL,
    protected INTEGER NOT NULL DEFAULT 0,
    workspace_key TEXT,
    workspace_hint TEXT,
    workspace_target TEXT,
    title TEXT,
    prompt_preview TEXT,
    focus_handle TEXT,
    config_hash TEXT NOT NULL,
    rule_name TEXT,
    lane_name TEXT,
    requested_target TEXT,
    observed_target TEXT,
    overridden INTEGER NOT NULL DEFAULT 0,
    override_reason TEXT,
    answers_json TEXT,
    features_json TEXT,
    pressures_json TEXT,
    catalog_json TEXT,
    response_json TEXT NOT NULL,
    launch_status TEXT NOT NULL DEFAULT 'pending',
    launch_latency_ms INTEGER
);
CREATE INDEX IF NOT EXISTS native_recent ON native_decisions (created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS native_host_thread
    ON native_decisions (host, host_thread_id) WHERE host_thread_id IS NOT NULL;
CREATE TABLE IF NOT EXISTS native_turn_plans (
    turn_plan_id TEXT PRIMARY KEY,
    decision_id TEXT NOT NULL REFERENCES native_decisions(decision_id),
    host_thread_id TEXT NOT NULL,
    turn_index INTEGER NOT NULL,
    created_at REAL NOT NULL,
    path TEXT NOT NULL,
    action TEXT NOT NULL,
    from_effort TEXT NOT NULL,
    to_effort TEXT NOT NULL,
    requested_target TEXT NOT NULL,
    observed_target TEXT NOT NULL,
    applied INTEGER,
    answers_json TEXT,
    recommendation TEXT,
    reason TEXT,
    latency_ms INTEGER,
    response_json TEXT NOT NULL,
    UNIQUE (decision_id, turn_index)
);
CREATE TABLE IF NOT EXISTS native_signals (
    signal_id TEXT PRIMARY KEY,
    decision_id TEXT NOT NULL REFERENCES native_decisions(decision_id),
    created_at REAL NOT NULL,
    kind TEXT NOT NULL,
    value TEXT,
    weight REAL NOT NULL DEFAULT 1.0,
    detail_json TEXT,
    source_key TEXT UNIQUE
);
CREATE INDEX IF NOT EXISTS native_feedback_by_decision
    ON native_signals (decision_id, kind, created_at DESC);
CREATE INDEX IF NOT EXISTS native_signals_recent ON native_signals (created_at DESC);
CREATE TABLE IF NOT EXISTS eval_proposals (
    proposal_id TEXT PRIMARY KEY,
    created_at REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    headline TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    draft_yaml_diff TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS native_proposals_recent ON eval_proposals (created_at DESC);
"""

JSON_COLUMNS = (
    "requested_target", "observed_target", "answers_json", "features_json",
    "pressures_json", "catalog_json", "response_json", "detail_json", "evidence_json", "workspace_target",
)
_SENSITIVE = re.compile(
    r"api.?key|secret|access.?token|refresh.?token|oauth|credential|authorization|"
    r"password|passwd|cookie|private.?key|^token$",
    re.I,
)
_URL_CREDENTIAL = re.compile(r"(https?://)[^/\s@]+@", re.I)
_URL_QUERY = re.compile(r"(https?://[^\s?#]+)[?#][^\s]+", re.I)


def opaque_key(namespace: str, value: str) -> str:
    return sha256(f"{namespace}\0{value}".encode()).hexdigest()


def native_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


def structured(value: Any, limit: int = scrub.DEFAULT_TEXT_MAX_CHARS) -> Any:
    """Scrub host-supplied keys and omit credential-bearing fields entirely."""
    if isinstance(value, dict):
        return {
            scrub.clean(key, limit): structured(item, limit)
            for key, item in value.items() if not _SENSITIVE.search(str(key))
        }
    if isinstance(value, list):
        return [structured(item, limit) for item in value]
    if isinstance(value, str):
        value = _URL_QUERY.sub(r"\1", _URL_CREDENTIAL.sub(r"\1", value))
    return scrub.scrub_state(value, limit)


def host_thread_id(value: str) -> str:
    scrubbed = structured(value, 512)
    return value if scrubbed == value else f"redacted:{opaque_key('thread', value)}"


def _row(row: Any) -> dict[str, Any] | None:
    if row is None:
        return None
    out = dict(row)
    for key in JSON_COLUMNS:
        if out.get(key) is not None:
            out[key] = json.loads(out[key])
    return out


class NativeStore:
    def __init__(self, store: Store, *, log_state: bool) -> None:
        self.store = store
        self.log_state = log_state and store.log_state
        with store.lock:
            store.conn.executescript(SCHEMA)
            migrate(store.conn, {"native_decisions": [("workspace_target", "TEXT")]})

    def text(self, value: Any, limit: int | None = None) -> str | None:
        if not self.log_state:
            return None
        return self.store.text(structured(value, self.store.text_max_chars), limit)

    def _insert(self, table: str, values: dict[str, Any], conflict: str = "") -> int:
        columns = ", ".join(values)
        marks = ", ".join("?" for _ in values)
        args = [
            json.dumps(structured(val, self.store.text_max_chars))
            if name in JSON_COLUMNS and val is not None else val
            for name, val in values.items()
        ]
        return self.store.conn.execute(
            f"INSERT INTO {table} ({columns}) VALUES ({marks}) {conflict}", args
        ).rowcount

    def _one(self, sql: str, *params: Any) -> dict[str, Any] | None:
        return _row(self.store.conn.execute(sql, params).fetchone())

    def _many(self, sql: str, *params: Any) -> list[dict[str, Any]]:
        return [_row(row) for row in self.store.conn.execute(sql, params).fetchall()]

    def decision(self, decision_id: str) -> dict[str, Any] | None:
        with self.store.lock:
            return self._one("SELECT * FROM native_decisions WHERE decision_id = ?", decision_id)

    def by_key(self, key: str) -> dict[str, Any] | None:
        with self.store.lock:
            return self._one("SELECT * FROM native_decisions WHERE idempotency_key = ?", key)

    def by_thread(self, host: str, thread_id: str) -> dict[str, Any] | None:
        with self.store.lock:
            return self._one(
                "SELECT * FROM native_decisions WHERE host = ? AND host_thread_id = ?",
                host, host_thread_id(thread_id),
            )

    def save_decision(self, values: dict[str, Any], parent: str | None = None) -> dict[str, Any]:
        with self.store.lock, self.store.conn:
            inserted = self._insert(
                "native_decisions", values, "ON CONFLICT(idempotency_key) DO NOTHING",
            )
            if not inserted:
                return self._one(
                    "SELECT * FROM native_decisions WHERE idempotency_key = ?",
                    values["idempotency_key"],
                )["response_json"]
            if parent:
                self._signal(
                    parent, "escalate", "too_weak", 2.0,
                    {"escalation_decision_id": values["decision_id"]}, f"escalate:{values['decision_id']}",
                )
            return values["response_json"]

    def save_receipt(self, req: Any, observed: dict[str, Any] | None, overridden: bool) -> bool:
        thread = host_thread_id(req.host_thread_id) if req.host_thread_id else None
        reason = self.text(req.override.reason)
        # Preserve observations on status-only receipts. Status may advance
        # from a failed attempt to a successful retry on the same decision.
        with self.store.lock, self.store.conn:
            updated = self.store.conn.execute(
                """
                UPDATE native_decisions SET
                    host_thread_id = COALESCE(?, host_thread_id),
                    observed_target = COALESCE(?, observed_target),
                    overridden = MAX(overridden, ?),
                    override_reason = COALESCE(?, override_reason),
                    launch_status = CASE WHEN launch_status='launched'
                        THEN launch_status ELSE ? END,
                    launch_latency_ms = CASE WHEN launch_status='launched' AND ? != 'launched'
                        THEN launch_latency_ms ELSE COALESCE(?, launch_latency_ms) END,
                    title = COALESCE(?, title),
                    focus_handle = COALESCE(?, focus_handle)
                WHERE decision_id = ? AND (? IS NULL OR host_thread_id IS NULL OR host_thread_id = ?)
                """,
                (
                    thread, json.dumps(structured(observed)) if observed else None,
                    int(overridden), reason, req.status, req.status, req.launch_latency_ms,
                    self.text(req.title, scrub.TITLE_MAX_CHARS), structured(req.focus_handle, 512),
                    req.decision_id, thread, thread,
                ),
            ).rowcount
            if updated and overridden:
                self._signal(
                    req.decision_id, "override", "overridden", 1.5,
                    {"reason": reason, "observed_binding": observed},
                    f"override:{req.decision_id}",
                )
            return bool(updated)

    def turn(self, decision_id: str, index: int) -> dict[str, Any] | None:
        with self.store.lock:
            return self._one(
                "SELECT * FROM native_turn_plans WHERE decision_id = ? AND turn_index = ?",
                decision_id, index,
            )

    def turns(self, decision_id: str, before: int, limit: int) -> list[dict[str, Any]]:
        with self.store.lock:
            return self._many(
                """SELECT turn_index, from_effort, observed_target, recommendation
                   FROM native_turn_plans WHERE decision_id = ? AND turn_index < ?
                   ORDER BY turn_index DESC LIMIT ?""",
                decision_id, before, limit,
            )

    def transitions(self, decision_id: str) -> list[dict[str, Any]]:
        with self.store.lock:
            return self._many(
                """SELECT turn_index, from_effort, to_effort, applied FROM native_turn_plans
                   WHERE decision_id = ? AND action = 'change_effort' ORDER BY turn_index DESC LIMIT 10""",
                decision_id,
            )

    def save_turn(
        self, values: dict[str, Any], *, previous_applied: bool | None, corrective: bool
    ) -> dict[str, Any]:
        decision, index = values["decision_id"], values["turn_index"]
        with self.store.lock, self.store.conn:
            inserted = self._insert(
                "native_turn_plans", values, "ON CONFLICT(decision_id, turn_index) DO NOTHING",
            )
            if not inserted:
                return self._one(
                    "SELECT response_json FROM native_turn_plans WHERE decision_id = ? AND turn_index = ?",
                    decision, index,
                )["response_json"]
            if previous_applied is not None:
                self.store.conn.execute(
                    """UPDATE native_turn_plans SET applied = ? WHERE decision_id = ?
                       AND turn_index = ? AND applied IS NULL AND action = 'change_effort'""",
                    (int(previous_applied), decision, index - 1),
                )
            if corrective:
                self._signal(
                    decision, "corrective_turn", "too_weak", 0.5, {"turn_index": index},
                    f"corrective:{decision}:{index}",
                )
        return values["response_json"]

    def _signal(
        self, decision: str, kind: str, value: str, weight: float,
        detail: dict[str, Any] | None, source_key: str | None,
    ) -> tuple[str, bool]:
        signal_id = native_id("nsig")
        inserted = self._insert("native_signals", {
            "signal_id": signal_id, "decision_id": decision, "created_at": time.time(),
            "kind": kind, "value": value, "weight": weight, "detail_json": detail,
            "source_key": source_key,
        }, "ON CONFLICT(source_key) DO NOTHING")
        if not inserted:
            signal_id = self._one(
                "SELECT signal_id FROM native_signals WHERE source_key = ?", source_key,
            )["signal_id"]
        return signal_id, bool(inserted)

    def signal(
        self, decision: str, kind: str, value: str, weight: float = 1.0,
        detail: dict[str, Any] | None = None, source_key: str | None = None,
    ) -> tuple[str, bool]:
        with self.store.lock, self.store.conn:
            return self._signal(decision, kind, value, weight, detail, source_key)

    def recent(self, limit: int = 10) -> list[dict[str, Any]]:
        with self.store.lock:
            return self._many(
                """SELECT decision_id, parent_decision_id, created_at, title, host, stakes,
                          host_thread_id, focus_handle, requested_target, observed_target,
                          overridden, launch_status, workspace_target
                   FROM native_decisions ORDER BY created_at DESC LIMIT ?""",
                limit,
            )

    def launched_since(self, since: float) -> list[dict[str, Any]]:
        with self.store.lock:
            return self._many(
                """SELECT * FROM native_decisions WHERE created_at >= ? AND host_thread_id IS NOT NULL
                   ORDER BY created_at""", since,
            )

    def feedback_state(self, decision: str) -> str | None:
        with self.store.lock:
            row = self._one(
                """SELECT value FROM native_signals WHERE decision_id = ?
                   AND kind IN ('explicit_feedback','escalate','abandon_restart')
                   ORDER BY (kind = 'explicit_feedback') DESC, created_at DESC LIMIT 1""",
                decision,
            )
        return row["value"] if row else None

    def signals_since(self, since: float) -> list[dict[str, Any]]:
        with self.store.lock:
            return self._many(
                """SELECT s.*, d.rule_name, d.lane_name, d.protected, d.stakes,
                          d.config_hash, d.overridden
                   FROM native_signals s JOIN native_decisions d USING (decision_id)
                   WHERE s.created_at >= ? ORDER BY s.created_at""", since,
            )

    def save_proposal(self, headline: str, evidence: dict[str, Any], draft: str) -> bool:
        with self.store.lock, self.store.conn:
            return bool(self._insert("eval_proposals", {
                "proposal_id": f"nprop_{digest(evidence)[:32]}", "created_at": time.time(),
                "headline": scrub.clean(headline), "evidence_json": evidence,
                "draft_yaml_diff": scrub.clean(draft),
            }, "ON CONFLICT(proposal_id) DO NOTHING"))

    def pending_proposals(self) -> list[dict[str, Any]]:
        with self.store.lock:
            return self._many(
                """SELECT * FROM eval_proposals WHERE status IN ('pending','previewed')
                   ORDER BY created_at DESC LIMIT 10"""
            )

    def proposal(self, proposal_id: str) -> dict[str, Any] | None:
        with self.store.lock:
            return self._one(
                "SELECT * FROM eval_proposals WHERE proposal_id = ? AND status IN ('pending','previewed')",
                proposal_id,
            )
