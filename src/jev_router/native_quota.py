"""Background CodexBar reads for native harnesses, isolated from proxy pressure."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from .config import RouterConfig
from .quota import (
    FRESH, CodexBarSource, QuotaMonitor, QuotaSnapshot, compute_pressure, exhausted_window,
    read_widget_snapshot, snapshot_status, snapshot_windows, steering_label, window_view,
)

log = logging.getLogger(__name__)
LABELS = {"codex": "Codex", "antigravity": "Antigravity", "claudeAgent": "Claude Max"}


class NativeQuota:
    def __init__(self, config: RouterConfig, shared: QuotaMonitor) -> None:
        self.config = config
        self.shared = shared
        self.snapshots: dict[str, QuotaSnapshot] = {}
        self.sources: dict[str, CodexBarSource] = {}
        self.linked: dict[str, str] = {}
        self.task: asyncio.Task[None] | None = None
        if not config.codexbar.enabled:
            return
        for harness, binding in config.native_orchestration.quota_bindings.items():
            if not binding.enabled:
                continue
            for provider in shared.sources:
                quota = config.quota_cfg(provider)
                if quota.source == "codexbar" and quota.codexbar_provider == binding.codexbar_provider:
                    self.linked[harness] = provider
                    break
            else:
                self.sources[harness] = CodexBarSource(
                    harness, binding.codexbar_provider, config.codexbar, clock=shared.clock,
                )

    async def poll(self) -> None:
        if not self.sources:
            return
        widget, why = await asyncio.to_thread(read_widget_snapshot, self.config.codexbar)
        results = await asyncio.gather(
            *(source.fetch_from(widget, why) for source in self.sources.values()),
            return_exceptions=True,
        )
        self.snapshots = {
            harness: result for harness, result in zip(self.sources, results, strict=True)
            if isinstance(result, QuotaSnapshot)
        }

    async def _loop(self) -> None:
        while True:
            try:
                await self.poll()
            except Exception:
                log.exception("could not refresh native CodexBar quota")
            await asyncio.sleep(self.config.codexbar.poll_interval_seconds)

    def start(self) -> None:
        if self.sources and self.task is None:
            self.task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        if self.task is not None:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
            self.task = None

    def view(self, picked: str | None = None) -> list[dict[str, Any]]:
        now = self.shared.clock()
        knobs = self.config.quota_policy
        out = []
        for harness, binding in self.config.native_orchestration.quota_bindings.items():
            provider = self.linked.get(harness)
            enabled = self.config.codexbar.enabled and binding.enabled
            snap = None
            age = self.config.codexbar.stale_after_seconds
            if enabled:
                if provider:
                    snap = self.shared.states[provider].snapshot
                    age = self.config.quota_cfg(provider).stale_after_seconds
                else:
                    snap = self.snapshots.get(harness)
            status = snapshot_status(snap, now, age)
            pressure = 0.0
            exhausted = False
            if enabled and status == FRESH and knobs.enabled:
                pressure = compute_pressure(snap, knobs, now, stale_after_seconds=age)[0]
                exhausted = exhausted_window(snap, knobs, now, age) is not None
            windows = [window_view(window, now) for window in snapshot_windows(snap)]
            window = max(windows, key=lambda w: w["used_percent"] or 0, default={})
            used = window.get("used_percent")
            delta = window.get("pace_delta")
            reset = window.get("resets_at")
            pace = "unknown"
            if status == FRESH:
                if exhausted or pressure > knobs.demote_above:
                    pace = "hot"
                elif delta is not None:
                    pace = "under_pace" if delta < -5 else "over_pace" if delta > 5 else "on_pace"
            out.append({
                "id": harness, "label": LABELS.get(harness, harness), "pct_used": used,
                "pace": pace, "resets_in_sec": max(0, int(reset - now)) if reset else None,
                "picked": harness == picked, "pressure": round(pressure, 4),
                "status": status, "enabled": enabled, "exhausted": exhausted, "windows": windows,
                "steering": steering_label(pressure, status, exhausted, knobs, enabled),
            })
        return out
