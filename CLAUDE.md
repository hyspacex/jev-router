# CLAUDE.md

```sh
uv run pytest -q
uv run jev-router check-config
uv run ruff check src tests
cd integrations/pi && npm test
```

Do not run live quota-spending scripts in `evals/` (`run_eval.py`, `run_outcomes.py`, `tune.py`, live `run_sessions.py`) during offline checks.
