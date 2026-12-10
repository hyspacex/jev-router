# `jev-router` v3 Design — Native Thread Orchestration, Adaptive Effort & `JevBar`

**Status:** Draft (2026-12-07)  
**First-batch orchestrators:** T3 Code, Omnigent  
**Primary desktop UI:** Lightweight native macOS SwiftUI app (`JevBar`: `NSPanel` Command Bar + `MenuBarExtra`)  
**Scope:** New native control-plane API (`/router/native/*`), `router.yaml` additive native-target schema, additive SQLite tables, T3 Code & Omnigent adapters, and `JevBar` macOS companion. Existing strict HTTP proxy routing (`/router/resolve`, `/v1/chat/completions`, Pi integration) remains intact and backward-compatible.

---

## 1. Motivation & Strategic Shift

`jev-router` v1–v2 proved the routing brain: Jev semantic assessment, inspectable YAML policy, evidence-gated `quality_lanes` (`POOL.md`), pace-based CodexBar quota steering, and replayable decision auditing.

However, daily adoption hit a structural distribution wall:

1. **Subscription ToS vs. HTTP proxying:** Most individual developers pay for bundled first-party coding subscriptions (ChatGPT Pro / Codex, Google AI Pro / Antigravity, Claude Code Max) whose terms prohibit extracting OAuth tokens or reverse-proxying raw model traffic into third-party harnesses.
2. **Main-thread model-picker fatigue:** An MCP server alone only routes subagent delegations; users still pick the main harness, model, and effort manually at the start of every thread.
3. **In-thread effort friction:** Users do not want to manually toggle reasoning effort (`low` / `medium` / `high` / `xhigh`) on every follow-up turn—nor burn `xhigh` on *"commit and open a draft PR"* or starve a hard debugging turn on `low`.
4. **Orchestrator churn:** Agent GUIs evolve rapidly. Deeply embedding routing policy, quota logic, or eval state inside any single orchestrator risks rewriting everything if the preferred UI changes.

### The Core Repositioning

Separate the **control plane** from the **execution plane**:

- **`jev-router` (portable forever)** becomes the **policy engine for starting native threads and tuning per-turn effort**. It owns task assessment, YAML rules, `quality_lanes`, CodexBar quota pacing, decision receipts, passive eval signals, and replay/preview.
- **Orchestrators (T3 Code & Omnigent in Batch 1)** own everything user-facing and subscription-facing: native auth, streaming, tool execution, approvals, diffs, worktrees, history, resume, and handoffs.
- **`JevBar` (lightweight SwiftUI app)** provides the fast, platform-agnostic macOS front door (`⌥Space` Command Bar + Menu Bar) so starting a task, starting a new project, watching quota headroom, and approving weekly rule nudges feel effortless from anywhere on the desktop.

```mermaid
flowchart LR
    User["Developer on macOS"] --> Bar["JevBar Command Bar (Option+Space)"]
    User --> MB["JevBar Menu Bar"]
    User --> HostUI["T3 Code / Omnigent UI"]

    Bar -->|"1. POST /router/native/launch"| Core["jev-router Control Plane"]
    MB -->|"GET /router/native/status"| Core
    HostUI -->|"2. Pre-submit hook: POST /router/native/turn"| Core
    HostUI -->|"3. Escalate: POST /router/native/escalate"| Core

    Core --> Jev["TypeSafe Jev (pinned)"]
    Core --> CB["CodexBar Quota Snapshot"]
    Core --> DB["SQLite + Replay Workbench"]

    Bar -->|"Launch native thread"| Adapters["Thin Orchestrator Adapters"]
    Adapters --> T3["T3 Code Adapter"]
    Adapters --> Omni["Omnigent Adapter"]

    T3 --> Native["Sanctioned Native Harnesses (Codex, Antigravity, Claude Code)"]
    Omni --> Native
```

---

## 2. Core Invariants & ToS Posture

Every component in v3 preserves five hard invariants:

1. **Zero credential handling & zero subscription proxying:** `jev-router` and `JevBar` never read, store, or forward provider OAuth tokens and never proxy inference for subscription-backed native harnesses. The orchestrator invokes its own sanctioned driver and login path.
2. **Model stays locked per thread; effort breathes per turn:**
   - Turn 1 binds a thread to one `(harness, model)` pair. `jev-router` never silently switches models mid-thread.
   - Turn 2+ may adjust *only* reasoning effort on the already-bound model, subject to per-provider prompt-cache safety rules (§9).
   - Moving to a stronger model/harness is always **explicit and user-triggered** via **Escalate** (using the host's native handoff/fork).
3. **Requested vs. Observed are distinct facts:** Every launch and turn plan records both `requested_target` (what `jev-router` advised) and `observed_target` (what the orchestrator actually executed). Drift or user overrides are logged as first-class data, never hidden.
4. **Evidence-gated substitution carries over:** Just as `quality_lanes` require a `qualification_ref` in `POOL.md`, `native_lanes` qualify concrete `(harness, model, effort)` tuples—because the harness changes tool behavior, context management, and real outcomes.
5. **Fail-open, never trap the user:** If `jev-router` or Jev times out, launch falls back cleanly to the host's default/manual picker (<1.5s budget), and per-turn effort keeps the current effort (<500ms budget). Missing or stale CodexBar telemetry contributes pressure `0`.

### Provider Subscription Matrix (Batch 1 Pilot)

| Native Target | Auth Owner | Pilot Eligibility | Notes |
|---|---|---|---|
| **Codex** (`codex`) | Host (T3 Code / Omnigent) | **Day-1 eligible** | Uses official Codex app-server / sanctioned sign-in path. Per-turn `reasoningEffort` supported. |
| **Antigravity** (`antigravity`) | Host (T3 Code / Omnigent) | **Day-1 eligible** | Unmodified harness via supported interface (ACP/CLI). Per-turn `thought_level` supported. |
| **Claude Code** (`claudeAgent`) | Host (T3 Code / Omnigent) | **Eligible once host driver/auth path is verified** | Must use host's sanctioned unmodified Claude Code binary sign-in or authorized API/cloud auth; never proxy consumer OAuth tokens. |
| **Open-weight / API** (`pi`, `ollama`, etc.) | Optional HTTP proxy or host | **Always eligible** | Existing `/router/resolve` + `/v1/chat/completions` path continues to work unchanged. |

---

## 3. Configuration Model (`router.yaml` Extensions)

All additions to `router.yaml` are **additive** so existing deployments continue to validate with `jev-router check-config`.

```yaml
native_orchestration:
  enabled: true
  default_host: t3_code                 # t3_code | omnigent
  launch_timeout_ms: 1500               # total Jev + policy budget for Turn 1
  turn_timeout_ms: 500                  # tight budget for Turn 2+ effort nudges
  short_turn_fast_path: true            # <5ms local classifier for mechanical wrap-ups

  # Maps native harness identifiers to existing CodexBar / quota sources.
  # Unlike external_subscriptions (display-only), linked entries participate in pressure.
  quota_bindings:
    codex:
      source: codexbar
      codexbar_provider: codex
      enabled: true
    antigravity:
      source: codexbar
      codexbar_provider: antigravity
      enabled: true
    claudeAgent:
      source: codexbar
      codexbar_provider: claude
      enabled: true

  # Intent-level stakes replace raw model IDs in the UI.
  # Stakes can raise the lane/effort floor or disable quota steering, never bypass qualification.
  stakes:
    quick:
      label: Quick
      preferred_lane_cap: native_fast
      allow_quota_steering: true
    normal:
      label: Normal
      min_lane: null
      allow_quota_steering: true
    careful:
      label: Careful
      min_lane: native_frontier
      protected: true                   # ignores quota pressure

  # Concrete (harness, model) capabilities and per-turn effort metadata.
  targets:
    antigravity_neon:
      harness: antigravity
      model: gemini-4-neon
      effort_option_key: thought_level
      effort_ladder: [low, medium, high]
      cache_safe_effort_change: verify  # verified | up_only | false (see §9)
      hosts:
        t3_code: { provider_instance_id: antigravity, driver_kind: antigravity }
        omnigent: { harness_id: antigravity }

    codex_sol:
      harness: codex
      model: gpt-6.2-sol
      effort_option_key: reasoningEffort
      effort_ladder: [low, medium, high, xhigh]
      cache_safe_effort_change: verify
      hosts:
        t3_code: { provider_instance_id: codex, driver_kind: codex }
        omnigent: { harness_id: codex }

    claude_opus:
      harness: claudeAgent
      model: claude-opus-5-5
      effort_option_key: effort
      effort_ladder: [low, medium, high, xhigh, max]
      cache_safe_effort_change: verify
      hosts:
        t3_code: { provider_instance_id: claudeAgent, driver_kind: claudeAgent }
        omnigent: { harness_id: claude-code }

  # Evidence-gated native lanes (same qualification_ref invariant as quality_lanes).
  lanes:
    native_fast:
      pairs:
        - { target: antigravity_neon, effort: low, qualification_ref: "Native Pilot (2026-12)" }
        - { target: codex_sol, effort: low, equivalent: true, qualification_ref: "Native Pilot (2026-12)" }
    native_workhorse:
      pairs:
        - { target: codex_sol, effort: medium, qualification_ref: "Native Pilot (2026-12)" }
        - { target: antigravity_neon, effort: medium, equivalent: true, qualification_ref: "Native Pilot (2026-12)" }
    native_hard:
      pairs:
        - { target: codex_sol, effort: high, qualification_ref: "Native Pilot (2026-12)" }
        - { target: claude_opus, effort: medium, equivalent: true, qualification_ref: "Native Pilot (2026-12)" }
    native_frontier:
      pairs:
        - { target: claude_opus, effort: high, qualification_ref: "Native Pilot (2026-12)" }
        - { target: codex_sol, effort: xhigh, equivalent: true, qualification_ref: "Native Pilot (2026-12)" }
```

### Workhorse Floor for Coding Threads

Learning directly from the Turn 1 reconnaissance trap (`docs/OBSERVABILITY_V2_1_DESIGN.md`), native coding threads default to a **workhorse floor** unless the user explicitly chooses `stakes: quick`: a thread starting with *"where is QuotaMonitor defined?"* lands on a target with upward effort headroom (`low → medium → high → xhigh`) rather than a dead-end model.

---

> **Update, 2026-12-09.** The shipped lanes have moved on from the example
> above: `router.yaml` now also has specialist lanes (`native_writing`,
> `native_design`) reached through `task_lanes`, a top lane `native_apex`
> for escalation, and targets for Gemini 4 Hydrogen, Gemini 4 Carbon and
> Claude Fable 5.2. `POOL.md`, "Claude and Gemini native lanes (2026-12-09)",
> has the reasons.

## 4. The Native Control-Plane Contract (`/router/native/*`)

Why a sibling namespace instead of overloading `POST /router/resolve`?  
`POST /router/resolve` (`src/jev_router/app.py:924`) manages strict HTTP proxy bindings whose state machine transitions (`prepared → active`) depend on `managed_execution` observing upstream HTTP headers (`src/jev_router/sessions.py:46`). Keeping `/router/native/*` separate preserves 100% of strict proxy invariants while reusing the exact same Jev classifier, YAML rule evaluator, CodexBar quota monitor, `effort.py` planner, and secret scrubber.

All endpoints require `X-Router-Admin-Token` and bind to loopback (`127.0.0.1:8318`) by default.

### 4.1 `POST /router/native/launch` (Turn 1 / New Thread / New Project)

Decides the initial `(harness, model, effort)` for a fresh native thread. Supports both **live decision** (`mode: "commit"`) and **command-bar preview** (`mode: "preview"`, no DB write, cached for ~30s by prompt+catalog hash so pressing `↵` right after previewing reuses the decision with zero extra Jev call).

**Request:**
```json
{
  "schema_version": "1",
  "mode": "commit",
  "idempotency_key": "launch-019b2e...",
  "host": "t3_code",
  "stakes": "normal",
  "prompt": "Fix the flaky OAuth token refresh race in auth_client.py and add a regression test",
  "workspace": {
    "kind": "project",
    "project_id": "proj_jev_router",
    "path": "/Users/hy/Developer/jev-router",
    "strategy": "worktree",
    "base_ref": "origin/main"
  },
  "host_catalog": {
    "targets": [
      {
        "provider_instance_id": "codex",
        "driver_kind": "codex",
        "model": "gpt-6.2-sol",
        "options": { "reasoningEffort": ["low", "medium", "high", "xhigh"] }
      },
      {
        "provider_instance_id": "antigravity",
        "driver_kind": "antigravity",
        "model": "gemini-4-neon",
        "options": { "thought_level": ["low", "medium", "high"] }
      }
    ]
  }
}
```

**Response (`200 OK`):**
```json
{
  "decision_id": "ndec_019b2e...",
  "cache_hit": false,
  "latency_ms": 412,
  "selected": {
    "target_key": "codex_sol",
    "harness": "codex",
    "model": "gpt-6.2-sol",
    "effort": "high",
    "host_binding": {
      "provider_instance_id": "codex",
      "driver_kind": "codex",
      "model": "gpt-6.2-sol",
      "options": { "reasoningEffort": "high" }
    }
  },
  "explanation": {
    "rule": "hard_code",
    "lane": "native_hard",
    "summary": "Concurrency bug + test coverage (difficulty 2.6, harm 0.6). Spared Claude (84% 5h window); routed to Codex (38%, on pace).",
    "scores": { "difficulty": 2.6, "harm_if_wrong": 0.6, "task": "code-fix" },
    "quota_steered": true,
    "intended_target": "claude_opus"
  },
  "adaptive_effort": {
    "enabled": true,
    "effort_ladder": ["low", "medium", "high", "xhigh"],
    "cache_safe_policy": "up_only"
  },
  "alternatives": [
    { "target_key": "claude_opus", "effort": "high", "label": "Stronger (Careful)" },
    { "target_key": "antigravity_neon", "effort": "low", "label": "Faster (Quick)" }
  ],
  "quota_snapshot": [
    { "id": "codex", "label": "Codex", "pct_used": 38, "pace": "on_pace", "resets_in_sec": 7800, "picked": true },
    { "id": "antigravity", "label": "Antigravity", "pct_used": 14, "pace": "under_pace", "resets_in_sec": 14400, "picked": false },
    { "id": "claudeAgent", "label": "Claude Max", "pct_used": 84, "pace": "hot", "resets_in_sec": 4200, "picked": false }
  ]
}
```

**Idempotency:** Retrying `mode: "commit"` with the same `idempotency_key` returns the stored `decision_id` and `selected` payload without re-calling Jev.

### 4.2 `POST /router/native/receipt` (Launch & Override Telemetry)

Called by the adapter immediately after launching (or if the user pressed `⌘E` to override before launching).

```json
{
  "decision_id": "ndec_019b2e...",
  "status": "launched",
  "host": "t3_code",
  "host_thread_id": "thread:...",
  "observed_binding": {
    "provider_instance_id": "codex",
    "model": "gpt-6.2-sol",
    "options": { "reasoningEffort": "high" }
  },
  "override": {
    "overridden": false,
    "reason": null
  },
  "launch_latency_ms": 620
}
```

### 4.3 `POST /router/native/turn` (Turn 2+ Same-Model Effort Scaling)

Called by the orchestrator's thin pre-submit hook right before sending a follow-up user turn on an existing thread. **Never switches the model or harness**—purely wraps `src/jev_router/effort.py:plan_turn` with a local mechanical fast-path.

**Request:**
```json
{
  "schema_version": "1",
  "host": "t3_code",
  "host_thread_id": "thread:...",
  "turn_index": 3,
  "current_target_key": "codex_sol",
  "current_effort": "high",
  "user_message": "Looks good—run pytest, commit, and open a draft PR.",
  "previous_turn": {
    "settled": true,
    "tool_failures": 0,
    "estimated_context_tokens": 42000
  }
}
```

**Response (`200 OK`):**
```json
{
  "turn_plan_id": "nturn_019b2f...",
  "action": "change_effort",
  "from_effort": "high",
  "to_effort": "low",
  "host_option_patch": { "reasoningEffort": "low" },
  "path": "local_fast_path",
  "latency_ms": 3,
  "badge": "effort: high → low · wrap-up",
  "reason": "Short mechanical wrap-up with settled prior turn"
}
```

**Decision flow inside `/router/native/turn`:**
1. **Local fast-path (<5ms):** Short mechanical confirmations/wrap-ups (`commit`, `push`, `open PR`, `run tests`, `format`, `lgtm`) with zero prior tool failures step down to `low` (only if `cache_safe_effort_change == true`; otherwise `keep`). Short continuations (`continue`, `go ahead`, `yes`) always `keep` (matching `effort.py:78`).
2. **Tight Jev check (<500ms timeout):** Evaluates `difficulty`, `harm_if_wrong`, `corrective_followup`, and (when tool errors exist) `failure_mode`. On timeout or error, returns `action: "keep"` so the user is never stalled.
3. **Cache-safety guard:** If the target's `cache_safe_effort_change == "up_only"` and `estimated_context_tokens > 16_000`, suppress downward transitions and allow only upward escalations.
4. **Escalation hint:** If the turn scores `very_hard` or `corrective_followup` when the thread is *already* at the top rung of `effort_ladder`, returns `suggest_escalate: true` so the host UI can quietly illuminate the `↑ Escalate` button without switching models behind the user's back.

### 4.4 `POST /router/native/escalate` (Explicit Handoff to Stronger Harness)

Triggered when the user clicks `↑ Escalate` in the thread HUD (or Menu Bar).

- Looks up the thread's current `native_decisions` row and selects the next strictly stronger qualified pair from `native_lanes` available in `host_catalog`.
- Returns `{ escalation_decision_id, target_binding, handoff_prompt_template }`.
- Automatically writes an implicit `too_weak` feedback signal against the parent `decision_id` and records `parent_decision_id` lineage.
- The orchestrator adapter executes the host's native handoff/fork on the **same worktree**, then posts a `/router/native/receipt` with the new thread/session ID.

### 4.5 `GET /router/native/status` (Single Payload for `JevBar`)

Returns in <20ms from local memory + SQLite:
- Live CodexBar quota pace bars (linked subscriptions + pressure state).
- 10 most recent auto-routed native threads (title, host, harness/model, effort transitions, feedback state, deep-link/focus handle).
- Any pending weekly passive-eval nudge (`id`, plain-English headline, evidence counts, preview URL into `/dashboard#rules?proposal=<id>`).

---

## 5. Orchestrator Adapters (Batch 1: T3 Code & Omnigent)

Each orchestrator is wrapped behind a small, well-bounded adapter interface (~150–250 LOC) so the routing brain never imports host-specific types:

```python
class OrchestratorAdapter(Protocol):
    host_id: str  # "t3_code" | "omnigent"

    def is_available(self) -> bool: ...
    def catalog(self) -> HostCatalog: ...
    def list_projects(self) -> list[ProjectRef]: ...
    def create_project(self, spec: NewProjectSpec) -> ProjectRef: ...
    def launch_thread(self, req: NativeLaunchCommand) -> LaunchReceipt: ...
    def focus_thread(self, host_thread_id: str) -> None: ...
    def configure_effort(self, host_thread_id: str, option_patch: dict[str, Any]) -> bool: ...
    def escalate_thread(self, host_thread_id: str, target: HostBinding, note: str | None) -> LaunchReceipt: ...
    def collect_thread_signals(self, since_ts: float) -> list[HostSignal]: ...
```

### 5.1 Adapter 1: T3 Code (Primary Daily Driver)

T3 Code already exposes every primitive needed for full lifecycle coverage:

| Capability | T3 Code Mechanism | Notes |
|---|---|---|
| **Catalog discovery** | `orchestrator_capabilities` (via T3 external MCP / CLI) | Returns enabled `providerInstanceId`, `driverKind`, available `models`, and valid `options` (`reasoningEffort`, `effort`, `thought_level`). |
| **Projects & Greenfield** | `t3_project_list`, `t3_project_create`, or `scratch: true` | Supports launching into an existing project, creating a new git-initialized project folder, or opening a Scratch thread in one step. |
| **Native thread launch** | `t3_thread_launch` / T3 CLI (`--provider`, `--model`, `--option`, `--worktree`) | Passes `modelSelection: { provider, instanceId, model, options }`, `workspaceStrategy` (`worktree` / `root` / `existing_worktree`), `message`, and `clientRequestId` (mapped from `idempotency_key` to prevent duplicate threads on retry). |
| **Focus launched thread** | T3 deep-link (`t3-thread://...`) or CLI open | Verified in Week 1 smoke test so pressing `↵` in `JevBar` immediately brings the live T3 thread to front. |
| **Per-turn adaptive effort** | **Thin pre-submit hook in T3 composer** (~80–120 LOC) + `t3_thread_configure` semantics | Before submitting Turn 2+ on a thread with adaptive effort enabled, T3 calls `POST /router/native/turn` (500ms timeout) and applies `host_option_patch` via its own `modelSelection.options` update path. Displays a subtle inline chip (`effort: med → high · diagnosis`). |
| **Explicit escalation** | T3 **portable handoff** (or `t3_thread_transfer` fork) | Preserves the visible thread and worktree while starting a new provider session with a budgeted summary handoff. |
| **Passive signals** | `t3_thread_read` / local thread metadata | Reads thread completion status, turn count, quick abandon-and-restart in the same project, and manual `modelSelection` overrides. |

**Staging for T3 Code (Zero Upstream Blocker on Day 1):**
- **Stage A (Weeks 1–3):** `JevBar` launches native T3 threads using T3's *existing* launch API/CLI—zero changes to T3 Code required to start dogfooding immediately.
- **Stage B (Weeks 4–6):** Add the thin pre-submit hook + `Auto` composer selector + inline effort/escalate chip inside T3 Code (calling `/router/native/launch`, `/router/native/turn`, `/router/native/escalate`).

### 5.2 Adapter 2: Omnigent (Portability Proof & Second Host)

Omnigent validates that `/router/native/*` is genuinely host-agnostic, not a disguised T3 API:

| Capability | Omnigent Mechanism | Verification Checkpoint |
|---|---|---|
| **Catalog discovery** | Omnigent harness configuration / REST endpoint | Map configured harnesses (`codex`, `antigravity`, `claude-code`) and allowed models into `host_catalog`. |
| **Native session launch** | Omnigent REST / CLI session creation | Creates an ordinary UI-visible session with host, workspace, harness, model, effort option, and initial prompt. Verify effort option honors requested level per harness. |
| **Focus & Resume** | Omnigent UI deep-link / session ID resume | Resume existing conversation IDs without re-running Turn 1 admission. |
| **Per-turn adaptive effort** | Omnigent in-session effort control API (for supported harnesses) | Gracefully set `adaptive_effort.enabled = false` for harnesses that do not expose live effort mutation. |
| **Explicit escalation** | Omnigent native **fork** (new conversation + stronger runner on same workspace) | Verify which workspace state and history summary survive a cross-harness fork. |
| **Passive signals** | Omnigent REST session history / status polling | Same `HostSignal` shape fed into `jev-router signals`. |

---

## 6. macOS Native UI: `JevBar` (Lightweight SwiftUI App)

`JevBar` is a small, zero-Electron macOS 14+ SwiftUI app (`~600–900 LOC` for MVP) that lives alongside CodexBar and talks to `jev-router` over loopback HTTP (`http://127.0.0.1:8318`).

### 6.1 App Architecture

```text
JevBar.app (SwiftUI, macOS 14+)
├── JevBarApp.swift              # MenuBarExtra + global hotkey (⌥Space via Carbon/KeyboardShortcuts)
├── CommandBar/
│   ├── FloatingPanel.swift      # Non-activating NSPanel, centered, escapes on Esc/blur, <50ms open
│   ├── CommandBarView.swift     # Prompt field, Host › Machine › Project breadcrumb, routing pick, Live Preview
│   └── ContextDetector.swift    # Active-window project guess (T3 Code / Terminal / Cursor / Finder)
├── MenuBar/
│   ├── MenuBarView.swift        # CodexBar pace strips, Recent threads, Weekly Nudge card
│   └── QuotaBadgeView.swift     # Compact menu-bar icon + pace dots
├── Client/
│   ├── RouterClient.swift       # Typed URLSession client for /router/native/* (Keychain admin token)
│   └── HostLauncher.swift       # Invokes local T3 Code / Omnigent launch adapter & focuses thread
└── State/
    └── AppStore.swift           # Debounced preview (400ms), cached catalog, optimistic launch
```

### 6.2 Key UX Mechanics

1. **Launch-first, inspect-on-pause:**
   - Press `⌥Space` → type prompt → press `↵` immediately: `JevBar` commits `/router/native/launch`, dispatches the native thread in T3 Code or Omnigent, focuses the window, and closes the panel. Total friction: one hotkey, one prompt, one Enter.
   - Pause for ~400ms (or press `Tab`): the glass-box preview drawer slides open showing chosen `harness · model · effort`, plain-English *why*, and live CodexBar quota rings. The routing pick also sits in the context row; clicking it opens the same drawer.
   - There is no stakes picker. JevBar omits `stakes`, so the router uses `normal`: Jev scores the prompt and the router picks.
   - Press `⌘E` to override with any alternative or raw target from `host_catalog` (recorded cleanly as an override signal).
2. **All three developer journeys in one surface:**
   - **Start a task:** Active repo auto-selected, `New worktree` defaulted for git repos.
   - **Start a new project:** Press `⌘N` to toggle `New project…` (name + folder → creates git repo via host) or `Scratch` (zero-setup sandbox).
   - **Continue work:** Click any recent thread in the Menu Bar (or search in `JevBar` when input starts with `/resume`) to focus it, or hit `👍` / `↑ Escalate` directly.
3. **Ambient Menu Bar (replaces checking a web dashboard):**
   - Top bar shows compact subscription pace (e.g., `◆ 38% | 14% | 84%`).
   - Clicking opens quota resets, recent auto-routed threads, and at most **one** weekly passive-eval nudge card (*"Preview rule change"* opens `/dashboard#rules?proposal=<id>` in the browser).
4. **In-Thread Micro-HUD (inside T3 Code / Omnigent):**
   - Header pill: `Locked: Codex · gpt-6.2-sol · Adaptive effort`.
   - Per-turn chip only when effort changes: `effort: medium → high · concurrency diagnosis`.
   - Quiet action strip on settled turns: `↑ Escalate harness` · `✓ Good fit` · `? Why`.

---

## 7. Data Model & Passive Eval / Learning Loop

### 7.1 Additive SQLite Schema (in `~/.jev-router/router.db`)

All existing tables (`sessions`, `decisions`, `feedback`, `config_snapshots`) remain untouched. Four additive tables support native orchestration (all prompt/summary text passes through `scrub.py` before write, honoring `settings.log_state`):

```sql
CREATE TABLE IF NOT EXISTS native_decisions (
    decision_id TEXT PRIMARY KEY,
    idempotency_key TEXT UNIQUE,
    created_at REAL NOT NULL,
    host TEXT NOT NULL,                    -- t3_code | omnigent
    host_thread_id TEXT,                   -- populated by /receipt
    parent_decision_id TEXT,               -- set on explicit escalation
    escalation_reason TEXT,
    stakes TEXT NOT NULL,                  -- quick | normal | careful
    workspace_hint TEXT,
    prompt_preview TEXT,                   -- scrubbed
    config_hash TEXT NOT NULL,
    rule_name TEXT,
    lane_name TEXT,
    requested_target TEXT NOT NULL,        -- JSON: target_key, harness, model, effort
    observed_target TEXT,                  -- JSON: actual host execution
    overridden INTEGER NOT NULL DEFAULT 0,
    override_reason TEXT,
    answers_json TEXT,                     -- Jev answers for offline replay
    features_json TEXT,
    pressures_json TEXT,                   -- CodexBar pressures at decision time
    catalog_json TEXT,                     -- host_catalog snapshot for exact replay
    launch_status TEXT DEFAULT 'pending',  -- pending | launched | failed | cancelled
    launch_latency_ms INTEGER
);

CREATE TABLE IF NOT EXISTS native_turn_plans (
    turn_plan_id TEXT PRIMARY KEY,
    decision_id TEXT NOT NULL,
    host_thread_id TEXT NOT NULL,
    turn_index INTEGER NOT NULL,
    created_at REAL NOT NULL,
    path TEXT NOT NULL,                    -- local_fast_path | jev | fallback_timeout
    action TEXT NOT NULL,                  -- keep | change_effort
    from_effort TEXT NOT NULL,
    to_effort TEXT NOT NULL,
    applied INTEGER,                       -- 1 confirmed, 0 rejected/unsupported, NULL unknown
    answers_json TEXT,
    reason TEXT,
    latency_ms INTEGER
);

CREATE TABLE IF NOT EXISTS native_signals (
    signal_id TEXT PRIMARY KEY,
    decision_id TEXT NOT NULL,
    created_at REAL NOT NULL,
    kind TEXT NOT NULL,                    -- explicit_feedback | override | escalate | abandon_restart | corrective_turn | test_pass | test_fail
    value TEXT,
    weight REAL NOT NULL DEFAULT 1.0,
    detail_json TEXT
);

CREATE TABLE IF NOT EXISTS eval_proposals (
    proposal_id TEXT PRIMARY KEY,
    created_at REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending', -- pending | previewed | applied | dismissed
    headline TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    draft_yaml_diff TEXT NOT NULL
);
```

### 7.2 Closing the "Unilever Gap" with Zero-Setup Passive Evals

Instead of asking the user to curate YAML eval sets by hand, `jev-router signals` (a lightweight background/nightly job) converts everyday usage into labeled evidence:

| Passive Signal | How It's Detected | Eval Interpretation |
|---|---|---|
| **Pre-launch override (`⌘E`)** | `/router/native/receipt` with `overridden: true` | High-weight correction (tells tuner the user disagreed at admission). |
| **Explicit Escalation (`↑ Escalate`)** | `/router/native/escalate` | Strong `too_weak` label against the parent `decision_id`. |
| **Abandon & Restart** | Thread closed/abandoned after ≤2 turns, followed within 10 min by a new thread in the same `workspace_hint` on a stronger model | Implicit `too_weak` candidate. |
| **Corrective follow-ups** | Off-path Jev `corrective_followup` on later turns (or host thread transcript via `collect_thread_signals`) | Measures hidden human verification / recovery cost. |
| **Clean completion (`✓ Good fit` or zero escalations + passing tests)** | Explicit click or host thread settled cleanly | Confirms current lane or flags over-routed frontier candidates for cheaper lanes. |

**Weekly Nudge Flow (Human Always in Charge):**
1. `evals/tune.py` ingests `native_decisions`, `native_signals`, and `golden_cases.jsonl` (fixing the stale hardcoded `gpt-6-astra` label to *"next qualified lane up"*).
2. When replay finds a candidate cutoff or lane improvement that keeps under-routing ≤5% and meaningfully improves speed or quota headroom, it writes an `eval_proposals` row.
3. `JevBar`'s Menu Bar displays the plain-English summary. Clicking **Preview rule change** opens the existing Rules Workbench (`/dashboard#rules`) with the diff pre-loaded and replayed against recent threads. Nothing changes until the user clicks **Apply**.

### 7.3 Connecting to the Personal Agent Eval Framework

Whenever a new model or harness release drops, your personal agent eval framework tests **whole `(harness, model, effort)` tuples** on realistic multi-turn coding tasks—reporting:
- **Outcome pass rate** (hidden fail-before checks),
- **Wall-clock time** (latency feel), and
- **Corrective turns** (human verification cost).

Passing runs emit a verdict heading in `POOL.md`, which unlocks the `qualification_ref` needed to promote that tuple into `native_orchestration.lanes`.

---

## 8. Prompt-Cache Safety & Latency Budgets

Per-turn effort scaling only helps if it does not destroy prompt caches or stall typing.

### 8.1 Mandatory Cache-Safety Probe (Before Enabling Downward Effort Scaling)

Before turning on downward effort changes (`high → low`) for any native harness, run a 3-turn live probe per provider (`codex`, `antigravity`, `claudeAgent`) at ~30k context tokens:
- **Turn A (`medium`) → Turn B (`high`) → Turn C (`low`)**, recording cached vs. uncached input tokens and TTFT from provider telemetry/logs.
- Set `cache_safe_effort_change` per target based on measured reality:
  - `verified`: effort changes preserve prefix cache → allow both step-up and step-down freely.
  - `up_only`: changing effort invalidates prefix cache → allow step-up (worth paying when stuck) and step-down only when `estimated_context_tokens <= 16_000`.
  - `false`: disable between-turn effort changes on that target until the provider supports cache-preserving effort switches.

### 8.2 Hard Latency Budgets

| Operation | Target p95 | Timeout Fallback |
|---|---|---|
| `JevBar` panel open (`⌥Space`) | `< 50 ms` | Native SwiftUI `NSPanel` (no webview cold start) |
| `/router/native/launch` (Turn 1) | `< 1,500 ms` (cached preview: `< 10 ms`) | Fallback to host default target + show non-blocking notice |
| `/router/native/turn` (local fast-path) | `< 5 ms` | N/A |
| `/router/native/turn` (Jev path) | `< 500 ms` | Return `action: "keep"` (never stall message send) |
| `/router/native/status` (Menu Bar) | `< 20 ms` | Cached in-memory snapshot |

---

## 9. Phased Delivery Plan & Go/No-Go Gates

### Milestone 1 (Weeks 1–2): Native Control Plane + T3 Code Launch Smoke Test
- **Deliverables:**
  - Add `native_orchestration` config parsing (`config.py`) + additive SQLite tables (`sessions.py` / `pins.py`).
  - Implement `/router/native/launch`, `/router/native/receipt`, and `/router/native/status`, wired to Jev + CodexBar linked quotas (Codex + Antigravity).
  - Implement `T3CodeAdapter` launch path (`t3_thread_launch` / CLI, worktree, Scratch, `clientRequestId` idempotency, focus).
- **Exit gate:** Automated offline tests + live smoke test on T3 Code proving model/effort fidelity, matching approval mode, worktree creation, restart/resume, and zero duplicate threads on retry.

### Milestone 2 (Weeks 2–4): `JevBar` SwiftUI App MVP → Daily Dogfooding
- **Deliverables:**
  - Build `JevBar.app`: `⌥Space` floating `NSPanel` Command Bar (prompt, active-project detection, worktree/Scratch/New Project, launch-first + pause-to-preview, `⌘E` override) + `MenuBarExtra` (live CodexBar pace + recent threads + 1-click feedback).
- **Go/No-Go Gate (critical):** **1 full week of real daily work (≥20 starts)** using `JevBar → T3 Code`.
  - Pass criteria: ≥80% of starts need zero manual model-picker edits, p95 routing overhead <2s, zero duplicate threads.
  - If you still reach for the manual picker, inspect recorded overrides and fix policy/UX before expanding scope.

### Milestone 3 (Weeks 4–6): Per-Turn Adaptive Effort & Explicit Escalation
- **Deliverables:**
  - Run the 3-provider prompt-cache safety probe (§8.1) and lock `cache_safe_effort_change` per target.
  - Implement `/router/native/turn` (local fast-path + `effort.py:plan_turn`) and `/router/native/escalate`.
  - Wire the thin pre-submit hook + inline effort chip + `↑ Escalate` (T3 portable handoff) in T3 Code.
  - Admit Claude Code once its T3 driver/auth path is verified cleanly.

### Milestone 4 (Weeks 6–8): Omnigent Adapter (Batch 1 Complete)
- **Deliverables:**
  - Implement `OmnigentAdapter` (catalog discovery, REST/CLI native session launch, focus/resume, fork-based escalation, in-session effort where supported).
  - Add host switcher (`T3 Code` / `Omnigent`, sticky per-project) in `JevBar`.
- **Exit gate:** Zero changes to `/router/native/*` schemas or core policy required to bring Omnigent online—proving orchestrator portability.

### Milestone 5 (Weeks 8–10): Passive Signals & Weekly Nudge Loop
- **Deliverables:**
  - Ship `jev-router signals` off-path collector (overrides, escalations, abandon-and-restart, `corrective_followup`).
  - Update `evals/tune.py` to ingest `native_signals` + `golden_cases.jsonl` and replace the hardcoded `gpt-6-astra` fallback with *"next qualified lane up"*.
  - Surface weekly plain-English `eval_proposals` in `JevBar`'s Menu Bar linked straight into the Rules Preview workbench.
  - Split `src/jev_router/app.py` along clean module boundaries (`routes_proxy.py`, `routes_native.py`, `routes_audit.py`) as native routes mature.

---

## 10. Explicit Non-Goals (Not in Batch 1)

- **No silent mid-thread model switching**—not even automatic grace-window rebinding by default.
- **No custom ACP meta-agent wrapper** in Batch 1 (avoids owning auth, permissions, attachments, and crash recovery across every client; revisit only if a target IDE like Zed strictly requires ACP).
- **No auto-applying policy edits from passive signals**—proposals only; human approves via Rules Preview.
- **No OAuth token extraction or reverse-proxying** of consumer coding subscriptions.
- **No multi-tenant auth / SaaS / multi-process SQLite coordination**—remains a single-owner local tool.
- **No visual drag-and-drop rule editor**—YAML + Preview workbench remains the policy interface.
