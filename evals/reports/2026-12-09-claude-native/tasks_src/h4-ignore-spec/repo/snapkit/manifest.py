"""Content manifests: what is in a snapshot, by hash."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

CHUNK = 1 << 16


@dataclass(frozen=True)
class Entry:
    path: str
    size: int
    sha256: str


def hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(root: str | Path, paths: list[str]) -> list[Entry]:
    root = Path(root)
    entries = []
    for rel in paths:
        full = root / rel
        entries.append(Entry(rel, full.stat().st_size, hash_file(full)))
    return entries


def manifest_digest(entries: list[Entry]) -> str:
    """A digest of the whole snapshot; independent of entry order."""
    digest = hashlib.sha256()
    for entry in sorted(entries, key=lambda e: e.path):
        digest.update(f"{entry.path}\0{entry.size}\0{entry.sha256}\n".encode())
    return digest.hexdigest()


def to_json(entries: list[Entry]) -> str:
    return json.dumps(
        {"files": [entry.__dict__ for entry in entries], "digest": manifest_digest(entries)},
        indent=2,
    ) + "\n"
