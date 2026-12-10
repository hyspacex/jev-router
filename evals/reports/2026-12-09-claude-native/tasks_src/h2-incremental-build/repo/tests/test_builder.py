from helpers import chain, write

from kiln.builder import Builder


def test_first_build_runs_everything_and_second_runs_nothing(tmp_path):
    write(tmp_path, "src/a.txt", "a\n")
    write(tmp_path, "src/b.txt", "b\n")
    assert Builder(tmp_path, chain()).build("bundle") == ["shout", "bundle"]
    assert (tmp_path / "dist/out.txt").read_text() == "A\nb\n"
    assert Builder(tmp_path, chain()).build("bundle") == []


def test_editing_a_source_rebuilds_what_depends_on_it(tmp_path):
    # `kiln watch` keeps one Builder for the whole session.
    write(tmp_path, "src/a.txt", "a\n")
    write(tmp_path, "src/b.txt", "b\n")
    builder = Builder(tmp_path, chain())
    builder.build("bundle")
    write(tmp_path, "src/a.txt", "changed\n")
    assert builder.build("bundle") == ["shout", "bundle"]
    assert (tmp_path / "dist/out.txt").read_text() == "CHANGED\nb\n"


def test_missing_output_is_rebuilt(tmp_path):
    write(tmp_path, "src/a.txt", "a\n")
    write(tmp_path, "src/b.txt", "b\n")
    Builder(tmp_path, chain()).build("bundle")
    (tmp_path / "dist/out.txt").unlink()
    assert Builder(tmp_path, chain()).build("bundle") == ["bundle"]
