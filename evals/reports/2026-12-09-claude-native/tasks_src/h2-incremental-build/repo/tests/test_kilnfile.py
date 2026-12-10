import json
from pathlib import Path

import pytest

from kiln.errors import KilnfileError
from kiln.kilnfile import load, parse

EXAMPLE = Path(__file__).resolve().parent.parent / "example"


def test_example_kilnfile_loads():
    targets = load(EXAMPLE)
    assert set(targets) == {"title", "words", "page", "site"}
    assert targets["page"].deps == ("title", "words")


def test_two_targets_cannot_write_the_same_file():
    data = {"targets": {
        "a": {"action": "copy", "inputs": ["x"], "outputs": ["out"]},
        "b": {"action": "copy", "inputs": ["y"], "outputs": ["out"]},
    }}
    with pytest.raises(KilnfileError):
        parse(json.loads(json.dumps(data)))
