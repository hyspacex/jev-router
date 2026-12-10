import json

import pytest
from helpers import chain, t, write

from kiln.builder import Builder
from kiln.errors import BuildError, MissingInputError


def test_reused_builder_sees_edits_between_builds(tmp_path):
    write(tmp_path, "src/a.txt", "a\n")
    write(tmp_path, "src/b.txt", "b\n")
    builder = Builder(tmp_path, chain())
    assert builder.build("bundle") == ["shout", "bundle"]
    assert builder.build("bundle") == []
    write(tmp_path, "src/a.txt", "again\n")
    assert builder.build("bundle") == ["shout", "bundle"]
    assert (tmp_path / "dist/out.txt").read_text() == "AGAIN\nb\n"
    assert builder.stats["ran"] == 2
    write(tmp_path, "src/b.txt", "bee\n")
    assert builder.build("bundle") == ["bundle"]
    assert (tmp_path / "dist/out.txt").read_text() == "AGAIN\nbee\n"
    assert Builder(tmp_path, chain()).build("bundle") == []


def counting_targets():
    return {
        "count": t("count", "wordcount", ["src/text.txt"], ["build/count.txt"]),
        "report": t("report", "render", ["src/report.tmpl", "build/count.txt"],
                    ["dist/report.txt"], deps=["count"]),
    }


def test_early_cutoff(tmp_path):
    write(tmp_path, "src/text.txt", "one two three\n")
    write(tmp_path, "src/report.tmpl", "words: $count\n")
    builder = Builder(tmp_path, counting_targets())
    assert builder.build("report") == ["count", "report"]
    write(tmp_path, "src/text.txt", "four five six\n")     # same number of words
    assert builder.build("report") == ["count"]
    write(tmp_path, "src/text.txt", "four five six seven\n")
    assert builder.build("report") == ["count", "report"]
    assert (tmp_path / "dist/report.txt").read_text() == "words: 4\n"


def test_deps_are_built_in_listed_order(tmp_path):
    for name in ("zeta", "alpha", "mid", "beta"):
        write(tmp_path, f"src/{name}.txt", name + "\n")
    targets = {
        "beta": t("beta", "copy", ["src/beta.txt"], ["build/beta.txt"]),
        "zeta": t("zeta", "copy", ["src/zeta.txt"], ["build/zeta.txt"], deps=["beta"]),
        "alpha": t("alpha", "copy", ["src/alpha.txt"], ["build/alpha.txt"]),
        "mid": t("mid", "copy", ["src/mid.txt"], ["build/mid.txt"], deps=["beta", "alpha"]),
        "all": t("all", "concat", ["build/zeta.txt", "build/alpha.txt", "build/mid.txt"],
                 ["dist/all.txt"], deps=["zeta", "alpha", "mid"]),
    }
    assert Builder(tmp_path, targets).build("all") == ["beta", "zeta", "alpha", "mid", "all"]
    assert (tmp_path / "dist/all.txt").read_text() == "zeta\nalpha\nmid\n"


def diamond():
    return {
        "left": t("left", "upper", ["src/in.txt"], ["build/left.txt"]),
        "right": t("right", "wordcount", ["src/in.txt"], ["build/right.txt"]),
        "top": t("top", "concat", ["build/left.txt", "build/right.txt"], ["dist/top.txt"],
                 deps=["left", "right"]),
    }


def test_each_file_is_hashed_once_per_build(tmp_path):
    write(tmp_path, "src/in.txt", "x y\n")
    builder = Builder(tmp_path, diamond())
    assert builder.build("top") == ["left", "right", "top"]
    assert builder.build("top") == []
    assert builder.stats == {"hashed": 3, "ran": 0}
    assert builder.build("top") == []
    assert builder.stats["hashed"] == 3
    write(tmp_path, "src/in.txt", "x z\n")
    assert builder.build("top") == ["left", "right", "top"]
    assert builder.stats == {"hashed": 3, "ran": 3}
    assert (tmp_path / "dist/top.txt").read_text() == "X Z\n2\n"


def failing_targets():
    return {
        "a": t("a", "upper", ["src/shared.txt"], ["build/a.txt"]),
        "b": t("b", "render", ["src/b.tmpl", "src/shared.txt"], ["build/b.txt"], vars={"x": "1"}),
        "all": t("all", "concat", ["build/a.txt", "build/b.txt"], ["dist/all.txt"],
                 deps=["a", "b"]),
    }


GOOD = "head\n$shared $x\n"
BAD = "head\n$shared $missing\n"


def test_work_before_a_failure_is_kept(tmp_path):
    write(tmp_path, "src/shared.txt", "v1")
    write(tmp_path, "src/b.tmpl", GOOD)
    assert Builder(tmp_path, failing_targets()).build("all") == ["a", "b", "all"]

    write(tmp_path, "src/shared.txt", "v2")
    write(tmp_path, "src/b.tmpl", BAD)
    builder = Builder(tmp_path, failing_targets())
    with pytest.raises(BuildError) as info:
        builder.build("all")
    assert info.value.target == "b"
    assert isinstance(info.value.__cause__, KeyError)
    assert (tmp_path / "build/a.txt").read_text() == "V2"
    records = json.loads((tmp_path / ".kiln/cache.json").read_text())
    assert "a" in records and "b" not in records

    write(tmp_path, "src/b.tmpl", GOOD)
    assert Builder(tmp_path, failing_targets()).build("all") == ["b", "all"]
    assert (tmp_path / "dist/all.txt").read_text() == "V2head\nv2 1\n"


def test_failed_target_runs_again_after_a_revert(tmp_path):
    write(tmp_path, "src/shared.txt", "v1")
    write(tmp_path, "src/b.tmpl", GOOD)
    builder = Builder(tmp_path, failing_targets())
    builder.build("all")
    write(tmp_path, "src/b.tmpl", BAD)
    with pytest.raises(BuildError):
        builder.build("all")
    assert (tmp_path / "build/b.txt").read_text() == "head\n"   # half-written
    write(tmp_path, "src/b.tmpl", GOOD)                          # back to what it was
    assert builder.build("all") == ["b"]       # same output again: `all` is cut off
    assert (tmp_path / "build/b.txt").read_text() == "head\nv1 1\n"
    assert (tmp_path / "dist/all.txt").read_text() == "V1head\nv1 1\n"


def test_params_are_part_of_the_fingerprint(tmp_path):
    write(tmp_path, "src/shared.txt", "v1")
    write(tmp_path, "src/b.tmpl", GOOD)
    targets = failing_targets()
    Builder(tmp_path, targets).build("all")
    targets["b"] = t("b", "render", ["src/b.tmpl", "src/shared.txt"], ["build/b.txt"],
                     vars={"x": "2"})
    assert Builder(tmp_path, targets).build("all") == ["b", "all"]


def test_missing_input(tmp_path):
    write(tmp_path, "src/b.txt", "b\n")
    with pytest.raises(MissingInputError) as info:
        Builder(tmp_path, chain()).build("bundle")
    assert info.value.target == "shout"
