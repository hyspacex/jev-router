"""Architectural invariants enforced as offline tests rather than prose."""

from __future__ import annotations

import ast
import dataclasses
import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

from jev_router import dashboard, effort, pins, policy, semantic, sessions, workbench
from jev_router.app import create_app
from jev_router.config import config_warnings, load_config
from jev_router.pins import Store

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = REPO_ROOT / "src" / "jev_router"

PURE_MODULES = ("policy.py", "features.py", "effort.py", "scrub.py")
FORBIDDEN_PURE_IMPORTS = {
    "os",
    "sys",
    "pathlib",
    "sqlite3",
    "httpx",
    "urllib",
    "socket",
    "subprocess",
    "time",
    "datetime",
    "random",
    "secrets",
    "shutil",
    "tempfile",
    "jev_router.pins",
    "jev_router.sessions",
    "jev_router.quota",
    "jev_router.providers",
    "jev_router.app",
    "jev_router.deciders",
    "jev_router.dashboard",
    "jev_router.workbench",
}
FORBIDDEN_PURE_REL_MODULES = {
    "pins",
    "sessions",
    "quota",
    "providers",
    "app",
    "deciders",
    "dashboard",
    "workbench",
}


def _imported_roots(tree: ast.AST) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.add(alias.name)
                found.add(alias.name.split(".", 1)[0])
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if node.level > 0:
                if mod:
                    found.add(mod)
                    found.add(mod.split(".", 1)[0])
                for alias in node.names:
                    found.add(alias.name)
            elif mod:
                found.add(mod)
                found.add(mod.split(".", 1)[0])
                if mod.startswith("jev_router."):
                    parts = mod.split(".")
                    if len(parts) >= 2:
                        found.add(f"{parts[0]}.{parts[1]}")
    return found


def _call_names(node: ast.AST) -> set[str]:
    names: set[str] = set()
    for child in ast.walk(node):
        if isinstance(child, ast.Call):
            fn = child.func
            if isinstance(fn, ast.Name):
                names.add(fn.id)
            elif isinstance(fn, ast.Attribute):
                names.add(fn.attr)
    return names


def _find_func_or_method(tree: ast.AST, name: str) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return node
    return None


def test_pure_modules_have_no_io_clock_randomness_or_state():
    for rel in PURE_MODULES:
        tree = ast.parse((SRC_ROOT / rel).read_text())
        imports = _imported_roots(tree)
        bad_imports = sorted(
            imports & (FORBIDDEN_PURE_IMPORTS | FORBIDDEN_PURE_REL_MODULES)
        )
        assert not bad_imports, f"{rel} imports forbidden modules: {bad_imports}"
        assert "open" not in _call_names(tree), f"{rel} calls builtin open()"


def test_effort_never_selects_models_and_classify_never_routes():
    effort_tree = ast.parse((SRC_ROOT / "effort.py").read_text())
    effort_imports = _imported_roots(effort_tree)
    assert "policy" not in effort_imports and "jev_router.policy" not in effort_imports

    plan_fields = {f.name for f in dataclasses.fields(effort.TurnPlan)}
    assert "model" not in plan_fields
    assert "provider" not in plan_fields

    jev_tree = ast.parse((SRC_ROOT / "deciders" / "jev.py").read_text())
    classify_fn = _find_func_or_method(jev_tree, "classify")
    assert classify_fn is not None
    calls = _call_names(classify_fn)
    assert "select" not in calls
    assert "evaluate" not in calls


def test_codex_adapter_remains_a_stateless_client():
    tree = ast.parse((SRC_ROOT / "integrations" / "codex" / "adapter.py").read_text())
    imports = _imported_roots(tree)
    forbidden = {
        "sqlite3",
        "pins",
        "sessions",
        "policy",
        "effort",
        "jev_router.pins",
        "jev_router.sessions",
        "jev_router.policy",
        "jev_router.effort",
    }
    assert not (imports & forbidden), f"codex adapter imported {sorted(imports & forbidden)}"


def test_http_request_handlers_never_poll_quota_or_snapshot_configs():
    app_tree = ast.parse((SRC_ROOT / "app.py").read_text())
    for handler_name in (
        "chat_completions",
        "responses",
        "compact_responses",
        "resolve_session",
        "managed_execution",
        "turn_plan",
    ):
        fn = _find_func_or_method(app_tree, handler_name)
        assert fn is not None, f"missing handler {handler_name}"
        calls = _call_names(fn)
        assert not (calls & {"poll_once", "poll_all", "poll_tracked", "fetch"}), (
            f"{handler_name} appears to poll quota on the request path"
        )
        if handler_name in ("chat_completions", "responses", "managed_execution"):
            assert "snapshot_running_config" not in calls


def test_audit_routes_are_readonly_workbench_is_separate_and_snapshots_not_served(tmp_path):
    cfg = load_config(REPO_ROOT / "router.yaml")
    cfg.settings.sqlite_path = str(tmp_path / "arch.db")
    store = Store(cfg.settings.sqlite_path)
    app = create_app(cfg, store)
    try:
        for route in app.routes:
            path = getattr(route, "path", "")
            methods = set(getattr(route, "methods", set()) or set())
            if path.startswith("/router/audit") or path.startswith("/dashboard"):
                assert methods <= {"GET", "HEAD"}, f"{path} allows non-GET methods {methods}"
            assert "config-snapshots" not in path and "config_snapshots" not in path

        for path, _handler, _verbs in workbench.ROUTES:
            assert not path.startswith("/router/audit")

        dash_tree = ast.parse((SRC_ROOT / "dashboard.py").read_text())
        dash_imports = _imported_roots(dash_tree)
        assert not (dash_imports & {"workbench", "deciders", "httpx"})
        for node in ast.walk(dash_tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                upper = node.value.upper()
                for kw in ("INSERT ", "UPDATE ", "DELETE ", "DROP ", "ALTER "):
                    assert kw not in upper, f"dashboard.py string literal contains {kw!r}"

        public = sessions._public_session(
            {
                "session_id": "s1",
                "owner": "secret-owner-hash",
                "fingerprint": "secret-fp",
                "alias": "auto",
            }
        )
        assert "owner" not in public
        assert "fingerprint" not in public
    finally:
        store.close()


def test_sqlite_migrations_are_forward_only_and_additive():
    for rel in ("pins.py", "sessions.py"):
        src = (SRC_ROOT / rel).read_text()
        upper = src.upper()
        assert "DROP TABLE" not in upper
        assert "DROP COLUMN" not in upper
        assert not re.search(r"ALTER\s+TABLE\s+\S+\s+RENAME", upper)

    # Every column map must stay strictly nullable (never NOT NULL).
    for mod in (pins, sessions):
        for name, value in vars(mod).items():
            if not name.endswith("_COLUMNS") or not isinstance(value, dict):
                continue
            for table, cols in value.items():
                for col_name, ddl in cols:
                    assert "NOT NULL" not in ddl.upper(), (
                        f"{mod.__name__}.{name}[{table}].{col_name} must be nullable: {ddl!r}"
                    )

    # Every migrate(...) call in Store.__init__ / Sessions.__init__ must bind self.migrated*.
    for rel, cls_name in (("pins.py", "Store"), ("sessions.py", "Sessions")):
        mod_tree = ast.parse((SRC_ROOT / rel).read_text())
        cls_node = next(
            node for node in mod_tree.body if isinstance(node, ast.ClassDef) and node.name == cls_name
        )
        init_fn = next(
            node
            for node in cls_node.body
            if isinstance(node, ast.FunctionDef) and node.name == "__init__"
        )
        for stmt in ast.walk(init_fn):
            if (
                isinstance(stmt, ast.Expr)
                and isinstance(stmt.value, ast.Call)
                and "migrate" in _call_names(stmt.value)
            ):
                raise AssertionError(f"{rel}:{cls_name}.__init__ discards migrate() return value")
        migrated_attrs = [
            stmt
            for stmt in ast.walk(init_fn)
            if isinstance(stmt, ast.Assign)
            and any(
                isinstance(t, ast.Attribute)
                and isinstance(t.value, ast.Name)
                and t.value.id == "self"
                and t.attr.startswith("migrated")
                for t in stmt.targets
            )
        ]
        assert migrated_attrs, f"{rel}:{cls_name}.__init__ records no self.migrated* attributes"

    # Every CREATE INDEX in pins/sessions must carry IF NOT EXISTS.
    for mod in (pins, sessions):
        for name, value in vars(mod).items():
            if not isinstance(value, str) or "CREATE " not in value.upper():
                continue
            for stmt in re.findall(r"CREATE\s+(?:UNIQUE\s+)?INDEX[^;\n]*", value, flags=re.I):
                assert "IF NOT EXISTS" in stmt.upper(), f"{mod.__name__}.{name}: {stmt}"

    # Main schema scripts must not embed CREATE UNIQUE INDEX (legacy DB safety).
    assert "CREATE UNIQUE INDEX" not in pins.SCHEMA.upper()
    assert "CREATE UNIQUE INDEX" not in sessions.SESSION_SCHEMA.upper()


def test_shipped_router_yaml_invariants():
    cfg = load_config(REPO_ROOT / "router.yaml")
    assert config_warnings(cfg) == []
    assert cfg.settings.scrub_secrets is True
    assert cfg.session_routing.require_control_token is True
    assert cfg.experiments.adaptive_effort.mode == "off"
    for mid, mcfg in cfg.models.items():
        assert mcfg.effort_control.qualification != "verified", (
            f"shipped router.yaml must not mark {mid!r} verified"
        )
        assert 0.0 < mcfg.quota_cost <= 1.0, f"{mid!r} quota_cost out of bounds: {mcfg.quota_cost}"

    assert cfg.semantic_policy.distribution_policy == "off"
    assert set(cfg.semantic_policy.active_questions).isdisjoint(
        cfg.semantic_policy.shadow_questions
    )
    assert cfg.codexbar.enabled is False
    for pname, pcfg in cfg.providers.items():
        if pcfg.quota is not None:
            assert pcfg.quota.enabled is False, f"shipped {pname!r} quota must default off"

    for lname, lane in cfg.quality_lanes.items():
        for ref in (lane.qualification_ref, *(q.qualification_ref for q in lane.qualified)):
            fname = ref.split(": ", 1)[0].strip()
            assert (REPO_ROOT / fname).is_file(), (
                f"quality_lanes.{lname} qualification_ref missing file: {fname!r}"
            )


def test_evals_tune_never_writes_files_and_dataset_hygiene_holds():
    tune_tree = ast.parse((REPO_ROOT / "evals" / "tune.py").read_text())
    calls = _call_names(tune_tree)
    assert "write_text" not in calls
    assert "write_bytes" not in calls
    for node in ast.walk(tune_tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "open":
            modes = [
                a.value
                for a in node.args[1:2]
                if isinstance(a, ast.Constant) and isinstance(a.value, str)
            ] + [
                kw.value.value
                for kw in node.keywords
                if kw.arg == "mode"
                and isinstance(kw.value, ast.Constant)
                and isinstance(kw.value.value, str)
            ]
            assert not any(any(ch in m for ch in "wxa+") for m in modes)

    gitignore = (REPO_ROOT / ".gitignore").read_text()
    assert "evals/cases_public.yaml" in gitignore
    assert "evals/cases_public_labels.yaml" in gitignore

    raw_cases: Any = yaml.safe_load((REPO_ROOT / "evals" / "cases.yaml").read_text())
    cases = raw_cases["cases"] if isinstance(raw_cases, dict) else raw_cases
    for case in cases:
        exp = set((case.get("expected") or {}).keys())
        lbl = set((case.get("labels") or {}).keys())
        assert exp.isdisjoint(lbl), f"{case.get('id')}: labels overlaps expected on {sorted(exp & lbl)}"


def test_sessions_prune_clears_metadata_and_audit_where_ignores_none_filters(tmp_path):
    where_sql, where_args = sessions.audit_where(
        {
            k: None
            for k in (
                "client",
                "model",
                "rule",
                "state",
                "adaptation",
                "feedback",
                "since",
                "pinned",
                "search",
            )
        }
    )
    assert where_sql == ""
    assert where_args == []

    store = Store(tmp_path / "prune.db")
    sess = sessions.Sessions(store, guard=False)
    try:
        sess.create(
            {
                "session_id": "sess-prune-arch",
                "owner": "owner-secret",
                "alias": "auto",
                "model_key": "big",
                "binding_revision": "sha256:abc",
                "fingerprint": "fp-secret",
                "title": "Confidential title",
                "prompt_preview": "Confidential prompt",
                "workspace_hint": "/tmp/ws",
            }
        )
        counts = sess.prune(-1)
        assert counts["sessions"] == 1
        row = sess.get("sess-prune-arch", "owner-secret")
        assert row is not None
        assert row["state"] == "closed"
        assert row["tombstone"] == 1
        for col in (
            "alias",
            "model_key",
            "binding_revision",
            "fingerprint",
            "title",
            "prompt_preview",
            "workspace_hint",
        ):
            assert row[col] is None, f"pruned tombstone retained {col}={row[col]!r}"
    finally:
        sess.close()
        store.close()


def test_replay_inspector_and_workbench_agree_on_strict_admission(tmp_path):
    cfg = load_config(REPO_ROOT / "router.yaml")
    cfg.settings.sqlite_path = str(tmp_path / "parity.db")
    store = Store(cfg.settings.sqlite_path)
    try:
        alias_cfg = cfg.aliases["auto"]
        answers = {
            "task": {"type": "choice", "choice": "debugging", "confidence": 0.95},
            "difficulty": {"type": "score", "score": 0.5, "confidence": 0.95},
            "harm_if_wrong": {"type": "noul", "noul": 0.2},
        }
        facts = {
            "client": "",
            "alias": "auto",
            "message_count": 1,
            "est_tokens": 100,
            "budget_tokens": 200,
            "has_tools": False,
            "has_images": False,
            "has_code": False,
            "effort_support": "all",
            "thinking_budget": 0,
            "max_tokens": 100,
        }
        selected = policy.select(cfg, alias_cfg, answers, semantic.features_from_facts(facts), {})
        row = {
            "decision_id": "dec-parity-1",
            "alias": "auto",
            "config_hash": cfg.config_hash,
            "model": selected.model,
            "effort": selected.effort,
            "rule": selected.rule,
            "answers": answers,
            "features": facts,
            "pressures": {},
        }
        rep = semantic.replay_decision(cfg, row)
        assert rep.error == ""
        assert rep.replayed == (selected.model, selected.effort)
        assert rep.replayed_rule == selected.rule

        insp = dashboard.explain_admission(row, cfg, store)
        assert insp["available"] is True
        assert (insp["replayed"]["model"], insp["replayed"]["effort"], insp["replayed"]["rule"]) == (
            selected.model,
            selected.effort,
            selected.rule,
        )

        wb = workbench._route_under(cfg, row)
        assert (wb["model"], wb["effort"], wb["rule"]) == (
            selected.model,
            selected.effort,
            selected.rule,
        )
    finally:
        store.close()


def test_markdown_relative_links_resolve():
    tracked_mds = subprocess.check_output(
        ["git", "ls-files", "*.md"], cwd=str(REPO_ROOT), text=True
    ).splitlines()
    link_re = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)")
    broken: list[str] = []
    for rel in tracked_mds:
        if rel.startswith(("evals/reports/", "evals/results/")):
            continue
        doc = REPO_ROOT / rel
        if not doc.is_file():
            continue
        for lineno, line in enumerate(doc.read_text(errors="replace").splitlines(), 1):
            for match in link_re.finditer(line):
                target = match.group(1).strip()
                if not target or target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                if not (doc.parent / target).exists():
                    broken.append(f"{rel}:{lineno}: ({target})")
    assert not broken, "broken markdown links:\n" + "\n".join(broken)
