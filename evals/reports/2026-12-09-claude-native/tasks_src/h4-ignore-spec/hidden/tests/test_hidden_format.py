import pytest

from snapkit.config import load_rules
from snapkit.ignore import IgnoreRules
from snapkit.walker import collect


def rules(*lines):
    return IgnoreRules.from_lines(lines)


def excluded(lines, path, is_dir=False):
    return IgnoreRules.from_lines(lines).is_ignored(path, is_dir)


# The examples table in docs/IGNORE_FORMAT.md, verbatim.
@pytest.mark.parametrize("lines,path,is_dir,want", [
    (["*.pyc"], "a/b/c.pyc", False, True),
    (["tmp/"], "src/tmp", True, True),
    (["tmp/"], "src/tmp", False, False),
    (["tmp/"], "src/tmp/x.txt", False, True),
    (["/out"], "lib/out", True, False),
    (["*.log", "!keep.log"], "x/keep.log", False, False),
    (["!keep.log", "*.log"], "x/keep.log", False, True),
    (["logs/", "!logs/a.txt"], "logs/a.txt", False, True),
    (["a/**/z"], "a/z", False, True),
    (["\\#x"], "#x", False, True),
    (["f\\*"], "fa", False, False),
])
def test_examples_table(lines, path, is_dir, want):
    assert excluded(lines, path, is_dir) is want


def test_blank_and_comment_lines():
    r = rules("# comment", "", "   ", "*.o", "!x.o\n")
    assert len(r) == 2
    assert excluded(["\\#notes"], "#notes")
    assert excluded(["\\#notes"], "deep/dir/#notes")
    assert not excluded(["#notes"], "#notes")


def test_trailing_and_leading_spaces():
    assert excluded(["foo   "], "foo")
    assert excluded(["name\\ "], "name ")
    assert not excluded(["name\\ "], "name")
    assert excluded([" lead"], " lead")
    assert not excluded([" lead"], "lead")


def test_crlf_line_endings():
    r = rules("*.tmp\r\n", "!keep.tmp\r\n", "dist/\r\n")
    assert r.is_ignored("a.tmp")
    assert not r.is_ignored("keep.tmp")
    assert r.is_ignored("dist", is_dir=True)


def test_from_file_with_crlf(tmp_path):
    path = tmp_path / ".snapignore"
    path.write_bytes(b"# generated\r\n*.tmp\r\n!keep.tmp\r\n")
    r = IgnoreRules.from_file(path)
    assert len(r) == 2
    assert r.is_ignored("x/a.tmp")
    assert not r.is_ignored("keep.tmp")
    assert len(IgnoreRules.from_file(tmp_path / "missing")) == 0


def test_escaped_bang_and_negation():
    assert excluded(["\\!important"], "!important")
    assert not excluded(["\\!important"], "important")
    assert not excluded(["*.txt", "!a.txt"], "a.txt")


def test_backslash_escapes():
    assert excluded(["f\\*"], "f*")
    assert excluded(["a\\?"], "a?")
    assert not excluded(["a\\?"], "ab")
    assert excluded(["\\[x]"], "[x]")
    assert not excluded(["\\[x]"], "x")
    assert excluded(["back\\\\slash"], "back\\slash")
    assert excluded(["trail\\"], "trail")


def test_directory_only_patterns():
    assert excluded(["build/"], "build", is_dir=True)
    assert not excluded(["build/"], "build", is_dir=False)
    assert excluded(["build/"], "a/b/build", is_dir=True)
    assert excluded(["build/"], "a/build/out.bin")
    assert not excluded(["out.bin/"], "a/out.bin")


@pytest.mark.parametrize("pattern,path,want", [
    ("*.log", "a.log", True),
    ("*.log", "x/a.log", True),
    ("*.log", "x/y/a.log", True),
    ("/todo.txt", "todo.txt", True),
    ("/todo.txt", "docs/todo.txt", False),
    ("docs/*.md", "docs/a.md", True),
    ("docs/*.md", "docs/x/a.md", False),
    ("docs/*.md", "x/docs/a.md", False),
    ("src/gen", "src/gen", True),
    ("src/gen", "lib/src/gen", False),
])
def test_anchoring(pattern, path, want):
    assert excluded([pattern], path) is want


@pytest.mark.parametrize("pattern,path,want", [
    ("a*", "a", True),
    ("a?c", "abc", True),
    ("a?c", "ac", False),
    ("docs/a?b", "docs/a/b", False),
    ("x/*", "x/y/z", True),          # excluded because its directory x/y is
    ("[a-c]x", "bx", True),
    ("[a-c]x", "dx", False),
    ("[!a-c]x", "dx", True),
    ("[!a-c]x", "ax", False),
    ("[]]x", "]x", True),
    ("[!]]x", "ax", True),
    ("[!]]x", "]x", False),
    ("x[", "x[", True),
    ("x[ab", "x[ab", True),
    ("*.PNG", "a.png", False),
    ("*.png", "a.PNG", False),
])
def test_wildcards(pattern, path, want):
    assert excluded([pattern], path) is want


@pytest.mark.parametrize("pattern,path,is_dir,want", [
    ("**/cache", "cache", True, True),
    ("**/cache", "a/b/cache", True, True),
    ("**/cache", "a/b/cache", False, True),
    ("**/cache/x", "cache/x", False, True),
    ("**/cache/x", "a/b/cache/x", False, True),
    ("**/cache/x", "cache/y/x", False, False),
    ("logs/**", "logs/a", False, True),
    ("logs/**", "logs/a/b", False, True),
    ("logs/**", "logs", True, False),
    ("logs/**", "x/logs/a", False, False),
    ("a/**/b", "a/b", False, True),
    ("a/**/b", "a/x/b", False, True),
    ("a/**/b", "a/x/y/b", False, True),
    ("a/**/b", "a/xb", False, False),
    ("a/**/b", "x/a/b", False, False),
    ("a**b", "axxb", False, True),
    ("a**b", "ax/b", False, False),
])
def test_double_star(pattern, path, is_dir, want):
    assert excluded([pattern], path, is_dir) is want


def test_excluded_directory_cannot_be_reincluded():
    r = rules("build/", "!build/keep.txt")
    assert r.is_ignored("build/keep.txt")
    r = rules("vendor", "!vendor/lib/keep.c")
    assert r.is_ignored("vendor/lib/keep.c")
    r = rules("node_modules/")
    assert r.is_ignored("web/node_modules/pkg/index.js")


def test_excluding_contents_allows_reinclusion():
    r = rules("build/*", "!build/keep.txt")
    assert not r.is_ignored("build", is_dir=True)
    assert not r.is_ignored("build/keep.txt")
    assert r.is_ignored("build/other.txt")
    assert r.is_ignored("build/sub/x.o")
    r = rules("logs/*", "!logs/keep/")
    assert not r.is_ignored("logs/keep", is_dir=True)
    assert not r.is_ignored("logs/keep/a.txt")
    assert r.is_ignored("logs/keep", is_dir=False)
    assert r.is_ignored("logs/old.txt")


def test_rules_concatenate_in_order():
    combined = rules("*.bak") + rules("!keep.bak")
    assert not combined.is_ignored("keep.bak")
    assert len(combined) == 2


# --- config and walker -------------------------------------------------------

def make(root, *paths):
    for path in paths:
        full = root / path
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_text(path)


def test_extra_ignore_comes_after_the_file(tmp_path):
    (tmp_path / ".snapignore").write_text("*.bak\n!draft.tmp\n")
    (tmp_path / "snap.toml").write_text('extra_ignore = ["!important.bak", "*.tmp"]\n')
    r = load_rules(tmp_path)
    assert r.is_ignored("old.bak")
    assert not r.is_ignored("important.bak")
    assert r.is_ignored("draft.tmp")


def test_collect_whole_tree(tmp_path):
    make(
        tmp_path,
        "README.md",
        "src/app.py",
        "src/app.pyc",
        "src/__pycache__/app.cpython-313.pyc",
        "build/keep.txt",
        "build/out.bin",
        "dist/keep.txt",
        "dist/pkg.whl",
        "dist/sub/deep.txt",
        "notes/private.md",
        "notes/shared.md",
        "docs/todo.txt",
        "todo.txt",
        "old.bak",
        "important.bak",
        "#scratch",
        "a/x/y/z.gen",
        "a/z.gen",
        "b/z.gen",
    )
    (tmp_path / ".snapignore").write_text(
        "# generated\n"
        "*.pyc\n"
        "__pycache__/\n"
        "build/\n"
        "!build/keep.txt\n"
        "dist/*\n"
        "!dist/keep.txt\n"
        "notes/*\n"
        "!notes/shared.md\n"
        "/todo.txt\n"
        "\\#scratch\n"
        "a/**/z.gen\n"
        "*.bak\n"
    )
    (tmp_path / "snap.toml").write_text('extra_ignore = [".*", "!important.bak"]\n')
    assert collect(tmp_path) == [
        ".snapignore",
        "README.md",
        "b/z.gen",
        "dist/keep.txt",
        "docs/todo.txt",
        "important.bak",
        "notes/shared.md",
        "snap.toml",
        "src/app.py",
    ]
