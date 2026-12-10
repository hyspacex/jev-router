from snapkit.walker import collect


def make(root, *paths):
    for path in paths:
        full = root / path
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_text(path)


def test_collect_skips_ignored_files(tmp_path):
    make(tmp_path, "a.py", "a.pyc", "pkg/b.py", "pkg/b.pyc")
    (tmp_path / ".snapignore").write_text("*.pyc\n")
    assert collect(tmp_path) == [".snapignore", "a.py", "pkg/b.py"]


def test_config_files_are_always_kept(tmp_path):
    make(tmp_path, "x.txt")
    (tmp_path / ".snapignore").write_text(".*\n*.toml\n")
    (tmp_path / "snap.toml").write_text('extra_ignore = ["*.bak"]\n')
    assert collect(tmp_path) == [".snapignore", "snap.toml", "x.txt"]
