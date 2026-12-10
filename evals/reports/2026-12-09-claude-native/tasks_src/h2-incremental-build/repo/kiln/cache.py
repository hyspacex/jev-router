"""The on-disk record of what was built from what."""

from __future__ import annotations

import json
import os
from pathlib import Path


class BuildCache:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._records: dict[str, str] = {}
        if self.path.exists():
            self._records = json.loads(self.path.read_text())

    def get(self, name: str) -> str | None:
        return self._records.get(name)

    def record(self, name: str, fingerprint: str) -> None:
        self._records[name] = fingerprint

    def forget(self, name: str) -> None:
        self._records.pop(name, None)

    def clear(self) -> None:
        self._records.clear()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._records, indent=2, sort_keys=True))
        os.replace(tmp, self.path)

    def snapshot(self) -> dict[str, str]:
        return dict(self._records)
