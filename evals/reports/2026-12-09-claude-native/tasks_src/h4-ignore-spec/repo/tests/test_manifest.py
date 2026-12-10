import tarfile

from snapkit.archive import MANIFEST_NAME, pack
from snapkit.manifest import build_manifest, manifest_digest


def test_manifest_and_pack(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "a.txt").write_text("alpha")
    (root / "b.txt").write_text("beta")
    entries = build_manifest(root, ["a.txt", "b.txt"])
    assert [e.size for e in entries] == [5, 4]
    assert manifest_digest(entries) == manifest_digest(list(reversed(entries)))
    out = pack(root, entries, tmp_path / "snap.tar")
    with tarfile.open(out) as tar:
        assert sorted(tar.getnames()) == [MANIFEST_NAME, "a.txt", "b.txt"]
