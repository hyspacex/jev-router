import pytest
from helpers import t

from kiln.errors import CycleError
from kiln.graph import build_order, dependents


def test_dependencies_come_first():
    targets = {
        "lib": t("lib", "copy", outputs=["x"]),
        "app": t("app", "copy", outputs=["y"], deps=["lib"]),
    }
    assert build_order(targets, "app") == ["lib", "app"]


def test_cycle_is_reported():
    targets = {
        "a": t("a", "copy", outputs=["x"], deps=["b"]),
        "b": t("b", "copy", outputs=["y"], deps=["a"]),
    }
    with pytest.raises(CycleError) as info:
        build_order(targets, "a")
    assert info.value.cycle == ["a", "b", "a"]


def test_dependents():
    targets = {
        "a": t("a", "copy", outputs=["x"]),
        "b": t("b", "copy", outputs=["y"], deps=["a"]),
        "c": t("c", "copy", outputs=["z"], deps=["b"]),
    }
    assert dependents(targets, "a") == {"b", "c"}
