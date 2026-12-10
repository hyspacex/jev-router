# kiln

A small incremental build tool for documentation sites and data bundles. A
`Kilnfile.json` declares targets; `kiln build GOAL` brings GOAL and everything
it depends on up to date, re-running only what changed.

```sh
python -m kiln.cli build site         # in a directory with Kilnfile.json
python -m kiln.cli watch site         # rebuild whenever a file changes
python -m kiln.cli clean
python -m pytest -q tests/
```

How a build decides what to run is specified in [docs/DESIGN.md](docs/DESIGN.md).
`example/` is a tiny project to try it on.
