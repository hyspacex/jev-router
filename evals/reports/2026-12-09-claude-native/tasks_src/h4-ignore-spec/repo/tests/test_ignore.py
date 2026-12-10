from snapkit.ignore import IgnoreRules


def rules(*lines):
    return IgnoreRules.from_lines(lines)


def test_basename_glob():
    r = rules("*.pyc")
    assert r.is_ignored("a.pyc")
    assert r.is_ignored("pkg/mod/a.pyc")
    assert not r.is_ignored("a.py")


def test_comments_and_blank_lines_are_not_patterns():
    r = rules("# build output", "", "*.o")
    assert len(r) == 1
    assert r.is_ignored("x.o")


def test_negation_last_match_wins():
    r = rules("*.log", "!keep.log")
    assert r.is_ignored("a.log")
    assert not r.is_ignored("keep.log")
