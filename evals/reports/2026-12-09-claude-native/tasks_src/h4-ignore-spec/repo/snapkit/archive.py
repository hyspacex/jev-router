"""Pack a snapshot into a tar archive."""

from __future__ import annotations

import tarfile
from pathlib import Path

from snapkit.manifest import Entry, to_json

MANIFEST_NAME = ".snap-manifest.json"


def pack(root: str | Path, entries: list[Entry], out: str | Path, compression: str = "none") -> Path:
    root, out = Path(root), Path(out)
    mode = "w:gz" if compression == "gz" else "w"
    with tarfile.open(out, mode) as tar:
        for entry in entries:
            info = tar.gettarinfo(root / entry.path, arcname=entry.path)
            # Snapshots are content-addressed; owner and mtime would make two
            # identical snapshots differ.
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            info.mtime = 0
            with open(root / entry.path, "rb") as handle:
                tar.addfile(info, handle)
        data = to_json(entries).encode()
        info = tarfile.TarInfo(MANIFEST_NAME)
        info.size = len(data)
        import io

        tar.addfile(info, io.BytesIO(data))
    return out
