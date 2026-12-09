# JevBar

JevBar is the macOS front door for jev-router's native orchestration (design: `docs/NATIVE_ORCHESTRATION_DESIGN.md` §6). Press `⌥Space`, type a task, press `↵`. JevBar asks jev-router which harness, model and effort fit, starts an ordinary thread in T3 Code or Omnigent, brings it to front, and reports what launched. The menu bar shows subscription pace, recent routed threads with one-click feedback, and the weekly rule nudge.

JevBar never sees provider credentials and never proxies inference. The host (T3 Code or Omnigent) signs in and runs the harness. JevBar only passes `--provider`, `--model` and `--option` to the host.

## Requirements

- macOS 14 or later, Swift 6 toolchain (Xcode 16+ or the matching Command Line Tools).
- jev-router running with the `/router/native/*` endpoints (default `http://127.0.0.1:8318`).
- T3 Code with its CLI at `~/.local/bin/t3` (or anywhere on `PATH`), and/or Omnigent (REST URL or the `omni` CLI, see below).

## Build, test, run

```sh
cd apps/JevBar
swift build          # debug build
swift test           # unit tests; no network, no processes, no live sessions
swift run JevBar     # menu bar app; ⌥Space opens the command bar
./scripts/bundle.sh  # release dist/JevBar.app (LSUIElement, ad-hoc signed)
```

`swift run` works for development. Use the bundle for daily use so macOS treats JevBar as a menu bar app and remembers its settings under one bundle id.

On a Mac with only the Command Line Tools (no Xcode), the newest SDK may fail on SwiftUI's `@State` because its macro plugin ships with Xcode. Point the build at an older SDK from the same tools, and give `swift test` the Testing plugin path:

```sh
export SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk   # any installed SDK that builds
swift build && ./scripts/bundle.sh
swift test -Xswiftc -plugin-path -Xswiftc /Library/Developer/CommandLineTools/usr/lib/swift/host/plugins/testing
```

The bundle is ad-hoc signed, so macOS asks again for Keychain access after each rebuild. Click **Always Allow**.

## Connect to jev-router

1. Start the router: `uv run jev-router serve` (from the repo root).
2. Give JevBar the admin token (the value of the environment variable named by `settings.admin_token_env` in the router's config). Either open the menu bar popover → gear → **Admin token** → **Save to Keychain**, or export `JEV_ROUTER_ADMIN_TOKEN` before launching. The Keychain item (service `jev-router`, account `admin-token`) wins over the environment variable.
3. To use a router other than `http://127.0.0.1:8318`, set it in the same settings panel or export `JEV_ROUTER_URL`. The saved setting wins.

The popover header says **Online**, **Token needed** (401/403) or **Offline**. When the router is offline or needs the token, a banner under the header says what to do.

The Command Bar preview and menu bar popover show a setup hint when subscription quota is off. To turn it on locally, set `codexbar.enabled: true` in a copy of `router.yaml` and start the router with `JEV_ROUTER_CONFIG` pointing to that copy. The views label unknown, stale, and failed reads in place of the usage bar.

## Using the command bar

| Key | Action |
|---|---|
| `⌥Space` | Open or close the command bar |
| `↵` | Route, launch, focus the thread, close |
| `⇧↵` or `⌥↵` | New line in the prompt |
| `⇥` | Open or close the routing preview ("why") |
| `⌘E` | Override the pick (alternatives first, then every catalog target and effort) |
| `⌘N` | Cycle project → New project → Scratch |
| `⌘R` | Refresh the preview |
| `esc` | Close the override list, then the bar |

The bar has three parts:

- The prompt.
- A context row. On the left is where the thread runs: host › machine (T3 Code only) › project. Each part is a menu. On the right is the routing pick, such as `Codex · gpt-6.2-sol · high`, or `Auto` before the router has answered. It turns accent-colored with a hand icon when you override it. Click it to open or close the preview, the same as `⇥`.
- A footer with the status line and key hints.

There is no stakes choice. JevBar leaves `stakes` out of the launch request, so the router uses its `normal` policy: Jev scores the prompt and the router picks.

Launch-first: pressing `↵` right away commits `/router/native/launch` (`mode: "commit"`), starts the thread, posts `/router/native/receipt`, and closes the panel. Pausing for 400 ms sends `mode: "preview"` (no database write) and opens the preview with the chosen target, the router's plain-English reason, score chips, and a quota ring each for Codex, Antigravity and Claude Max.

Fail-open: if the router is down or slow (1.8 s client timeout), JevBar still launches with the host's default model and shows a notice. If the host launch fails, the draft stays in the bar, a `failed` receipt is posted, and pressing `↵` again retries with the same `idempotency_key`, so the router returns the same decision instead of a second one.

Workspaces:

- **Project**: git repos one level under `~/Developer`, `~/Projects` and `~/Code`, ranked by the frontmost window title (only if Accessibility access was already granted; JevBar never asks for it), then projects you launched into recently, then recent git activity. The thread runs in the project folder.
- **New project**: type a name; JevBar creates `~/Developer/<slug>`, runs `git init -b main`, registers it with `t3 project add`, then starts the thread.
- **Scratch**: one shared sandbox at `~/Developer/Scratch`, created and registered on first use.

The host (T3 Code or Omnigent) is remembered per project.

## Menu bar

The menu bar shows one diamond, no text. It is a template glyph, so it follows the menu bar's light, dark and tinted looks.

- Filled: all is well.
- Half filled: a subscription is running hot (hot pace, or 92% or more used). Stale or unreadable quota never counts.
- Hollow: the router is offline or needs the admin token.

VoiceOver reads the reason, for example "JevBar, router offline" or "JevBar, Claude Max running hot".

Click the diamond for the popover. From top to bottom:

- Header: router health as a small dot and one word (**Online**, **Connecting**, **Token needed**, **Offline**) and a refresh button. Hover it to see when the status last updated.
- Problem banner, only when something needs you. Offline shows the router address and **Retry**. Token needed shows **Add token**, which opens settings.
- **Start a task…** opens the command bar, same as `⌥Space`.
- One ring per subscription (Codex, Antigravity, Claude) with percent used, colored by pace, and the reset time below. Status is polled from `GET /router/native/status` every 30 s. When quota is off, a setup hint shows instead.
- At most one weekly nudge. **Preview** opens `/dashboard#rules?proposal=<id>` (or the proposal's `preview_url`). Nothing changes until you apply it in the dashboard.
- The last notice from JevBar, if any, on one orange line. Hover it for the full text.
- Recent: the last five threads. The icon shows the host, the subtitle shows harness, model, effort and the linked machine. Click a row to focus the thread. Hover a row to swap its age for `👍` (good fit) and `↑` (too weak). A verdict you already sent stays visible. Right-click for **Too strong** and **Escalate to a stronger model** (calls `/router/native/escalate`, starts the returned target in the same project with the handoff prompt, and posts a receipt for the new thread).
- Footer: **Dashboard**, the settings gear (router URL and admin token) and quit.

## How launches reach the hosts

T3 Code (Stage A in §5.1, no T3 changes needed):

```sh
echo "<prompt>" | t3 thread start --provider codex --model gpt-6.2-sol --option reasoningEffort=high \
  --worktree origin/main --generate-title --json -- /path/to/project -
```

Every key in the router's `host_binding.options` becomes one `--option key=value`. The prompt always goes on stdin, the same as the Python `T3CodeAdapter`. If T3 does not know the project yet, JevBar runs `t3 project add -- <path>` and retries once. The thread id comes from `threadId` in the JSON output and the thread `link` is sent back as the receipt's `focus_handle`. Focus runs `t3 app -- <project>` and falls back to opening the link.

Omnigent follows the Python `OmnigentAdapter` in `src/jev_router/native_adapters.py`. Omnigent always needs a routed target, so there is no fail-open launch on this host.

- JevBar uses `JEV_ROUTER_OMNIGENT_URL` or `OMNIGENT_URL` if set, in that order. Otherwise it checks `http://127.0.0.1:6767` at launch, then tries `omni server status`. It caches the discovered URL for later launches and opens sessions at `<url>/c/<id>` if the server supplies no link.
- With a server URL, JevBar uses REST to find the configured agent and online host, create the session, and send the first message. New project also creates an Omnigent project, and worktree launches send the branch and base ref.
- If JevBar finds only the CLI, it runs `omni session create` with the prompt on stdin for project-folder launches. Start a server with `omni start` or `omni server --background` to use worktrees, Scratch or New project.

## Configuration

Optional `~/.config/jevbar/config.json`; any field you leave out keeps its default.

```json
{
  "project_roots": ["~/Developer"],
  "scratch_path": "~/Developer/Scratch",
  "new_project_root": "~/Developer",
  "status_poll_seconds": 30,
  "target_keys": { "codex_sol": "codex", "antigravity_neon": "antigravity", "claude_opus": "claudeAgent" },
  "catalogs": {
    "t3_code": { "targets": [
      { "provider_instance_id": "codex", "driver_kind": "codex", "model": "gpt-6.2-sol",
        "options": { "reasoningEffort": ["low", "medium", "high", "xhigh"] } }
    ] }
  }
}
```

`catalogs` is the `host_catalog` JevBar sends with every launch, per host. The defaults match the `native_orchestration.targets` example in the design doc: Codex `gpt-6.2-sol`, Antigravity `gemini-4-neon` and Claude `claude-opus-5-5` for both hosts. `target_keys` maps router.yaml target keys to catalog entries so `alternatives` from the router can be launched from `⌘E`.

## Layout

```text
Package.swift                 JevBar (app), JevBarCore (library), JevBarTests
Sources/JevBarCore/
  Models.swift                /router/native/* DTOs (explicit snake_case keys, lossy optional fields)
  JSONValue.swift             Any-JSON value + lossy decoding helpers
  RouterClient.swift          URLSession client, HTTPTransport, Keychain/env token resolution
  Process.swift               ProcessRunner, executable lookup, URLOpener
  HostLauncher.swift          T3CodeLauncher, OmnigentLauncher
  ContextDetector.swift       project scan, ranking, window-title matching, base ref
  Config.swift                defaults, config.json, preferences store
  Formatting.swift            durations, ages, quota order and hot check
  AppStore.swift              @MainActor @Observable state: preview, commit, override, feedback, escalate
Sources/JevBar/
  JevBarApp.swift             MenuBarExtra + app delegate + ⌥Space
  FloatingPanel.swift         non-activating NSPanel, placement, keyboard routing
  CommandBarView.swift        prompt, breadcrumb, routing pick, preview, override list
  MenuBarView.swift           menu bar icon, quota rings, nudge card, recent threads, settings
  Components.swift            vibrancy background, quota bars, breadcrumb menus, chips, keycaps
  SystemServices.swift        NSWorkspace opener, frontmost window hint, Carbon hot key
```

## Status payload assumptions

§4.5 lists what `GET /router/native/status` contains but not every field name. The fields below match what `src/jev_router/native.py` returns today. JevBar decodes each list item on its own and skips items it cannot read, so one odd row never blanks the menu. It reads:

- `quota_snapshot[]`: same shape as in the launch response.
- `recent_decisions[]`: `decision_id` (required), `created_at` (epoch seconds or ISO 8601), `title` or `prompt_preview`, `host`, `host_thread_id`, `target_key`/`harness`/`model`/`effort` (or a `requested_target` object with those keys), `launch_status`, `feedback` or `verdict`, `overridden` (bool or 0/1), `focus_url` or `deep_link`, `workspace_path` or `workspace_hint`.
- `pending_proposals[]`: `proposal_id` or `id`, `headline`, `evidence_counts` or `evidence`, optional `preview_url`.
