"""Wire types shared by the native router and host adapters."""

from __future__ import annotations

from typing import Literal

from pydantic import AliasChoices, Field, model_validator

from .config import Base, NativeHost, NativeStakes

Option = str | bool | int | float
LAUNCH_STATUS = Literal["pending", "launched", "failed", "cancelled"]
Verdict = Literal["good", "too_weak", "too_strong"]


def omnigent_harness(value: str | None) -> str | None:
    return {
        "codex": "codex-native", "claude-code": "claude-native", "claude": "claude-native",
        "antigravity": "antigravity-native", "agy": "antigravity-native",
    }.get(value, value)


class HostBinding(Base):
    provider_instance_id: str | None = None
    driver_kind: str | None = None
    harness_id: str | None = None
    agent_id: str | None = None
    model: str = Field(min_length=1, max_length=256)
    options: dict[str, Option] = Field(default_factory=dict, max_length=32)


class ObservedBinding(HostBinding):
    model: str | None = Field(default=None, min_length=1, max_length=256)


class CatalogTarget(HostBinding):
    options: dict[str, list[Option]] = Field(default_factory=dict, max_length=32)
    adaptive_effort: bool = True
    available: bool = True


class HostCatalog(Base):
    targets: list[CatalogTarget] = Field(default_factory=list, max_length=256)
    default_binding: HostBinding | None = None


class Workspace(Base):
    kind: Literal["project", "new_project", "scratch"] = "project"
    project_id: str | None = None
    environment_id: str | None = Field(default=None, min_length=1, max_length=512)
    path: str | None = None
    strategy: Literal["root", "worktree", "existing_worktree"] = "root"
    base_ref: str | None = None
    branch: str | None = None
    name: str | None = None
    host_id: str | None = None


class LaunchRequest(Base):
    schema_version: Literal["1"] = "1"
    mode: Literal["preview", "commit"] = "commit"
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=512)
    host: NativeHost | None = None
    stakes: NativeStakes = "normal"
    protected: bool = False
    prompt: str = Field(min_length=1)
    workspace: Workspace = Field(default_factory=Workspace)
    host_catalog: HostCatalog

    @model_validator(mode="after")
    def _check_commit(self) -> LaunchRequest:
        if not self.prompt.strip():
            raise ValueError("prompt must contain text")
        if self.mode == "commit" and not (self.idempotency_key or "").strip():
            raise ValueError("commit needs an idempotency_key")
        return self


class Override(Base):
    overridden: bool = False
    reason: str | None = None


class ReceiptRequest(Base):
    schema_version: Literal["1"] = "1"
    decision_id: str
    status: LAUNCH_STATUS = Field(validation_alias=AliasChoices("status", "launch_status"))
    host: NativeHost | None = None
    host_thread_id: str | None = Field(default=None, min_length=1, max_length=512)
    observed_binding: ObservedBinding | None = None
    override: Override = Field(default_factory=Override)
    overridden: bool | None = None
    override_reason: str | None = None
    launch_latency_ms: int | None = Field(default=None, ge=0, le=2**31 - 1)
    title: str | None = None
    focus_handle: str | None = Field(default=None, validation_alias=AliasChoices("focus_handle", "focus_url", "deep_link"))

    @model_validator(mode="after")
    def _check_launch(self) -> ReceiptRequest:
        if self.status == "launched" and not self.host_thread_id:
            raise ValueError("a launched receipt needs a host_thread_id")
        if self.overridden is not None:
            self.override.overridden = self.overridden
        if self.override_reason is not None:
            self.override.reason = self.override_reason
        return self


class PreviousTurn(Base):
    settled: bool = False
    tool_failures: int | None = Field(default=None, ge=0)
    estimated_context_tokens: int | None = Field(default=None, ge=0)
    effort_applied: bool | None = None


class TurnRequest(Base):
    schema_version: Literal["1"] = "1"
    host: NativeHost | None = None
    host_thread_id: str = Field(min_length=1, max_length=512)
    decision_id: str | None = None
    turn_index: int = Field(ge=2, le=2**31 - 1)
    current_target_key: str
    current_effort: str
    user_message: str = Field(min_length=1)
    previous_turn: PreviousTurn = Field(default_factory=PreviousTurn)


class EscalateRequest(Base):
    schema_version: Literal["1"] = "1"
    decision_id: str | None = None
    host: NativeHost | None = None
    host_thread_id: str | None = None
    target_host: NativeHost | None = None
    current_effort: str | None = None
    reason: str | None = Field(default=None, validation_alias=AliasChoices("reason", "escalation_reason", "note"))
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=512)
    host_catalog: HostCatalog

    @model_validator(mode="after")
    def _check_parent(self) -> EscalateRequest:
        if not (self.decision_id or self.host_thread_id):
            raise ValueError("escalation needs a decision_id or host_thread_id")
        return self


class FeedbackRequest(Base):
    schema_version: Literal["1"] = "1"
    decision_id: str
    verdict: Verdict = Field(validation_alias=AliasChoices("verdict", "feedback", "value"))
    note: str | None = None


class ProjectRef(Base):
    project_id: str | None = None
    path: str | None = None
    name: str | None = None


class NativeLaunchCommand(Base):
    binding: HostBinding
    workspace: Workspace
    prompt: str
    idempotency_key: str | None = None


class LaunchReceipt(Base):
    status: LAUNCH_STATUS
    host_thread_id: str | None = None
    observed_binding: HostBinding | None = None
    launch_latency_ms: int | None = None
    focus_handle: str | None = None


class HostSignal(Base):
    host_thread_id: str
    workspace: str | None = None
    created_at: float | None = None
    updated_at: float | None = None
    status: str = ""
    turn_count: int | None = None
    binding: HostBinding | None = None
