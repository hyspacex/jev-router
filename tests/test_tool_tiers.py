"""Shipped policy: tool availability is not a frontier requirement."""

import pytest

from jev_router.config import load_config
from jev_router.features import Features
from jev_router.policy import select


@pytest.mark.parametrize(
    "task,difficulty,harm,tools,model,effort,rule",
    [
        # Tool schemas at moderate difficulty reach the mid model at high
        # effort, which is what the bounded pilot qualified.
        ("debugging", 2.2, .37, True,
         "ollama/glm-5.3", "high", "moderate_tools"),
        ("agentic-tool-task", 1.78, .16, True,
         "ollama/glm-5.3", "high", "moderate_tools"),
        ("code-edit", 1.4, .5, True,
         "ollama/glm-5.3", "high", "moderate_tools"),
        # Faithfulness-sensitive work is still frontier, tools or not, because
        # moderate_careful is matched before moderate_tools.
        ("summarise-or-extract", 1.8, .5, True,
         "gpt-6-astra", "medium", "moderate_careful"),
        ("debugging", 2.2, .5, True,
         "gpt-6-astra", "medium", "moderate_careful"),
        # The same request without tools: the tool rule is what adds the
        # reasoning effort, not the difficulty.
        ("code-edit", 1.8, .2, False,
         "ollama/glm-5.3", "none", "moderate"),
    ],
)
def test_shipped_tool_tiers(task, difficulty, harm, tools, model, effort, rule):
    cfg = load_config("router.yaml")
    answers = {
        "task": {"type": "choice", "choice": task, "confidence": .9},
        "difficulty": {"type": "score", "score": difficulty, "confidence": .9},
        "harm_if_wrong": {"type": "noul", "noul": harm},
    }
    features = Features(model="auto", message_count=1, est_tokens=100,
                        has_tools=tools)
    chosen = select(cfg, cfg.aliases["auto"], answers, features)
    assert (chosen.model, chosen.effort, chosen.rule) == (model, effort, rule)



@pytest.mark.parametrize(
    "busy,task,difficulty,harm,tools,images,model,effort",
    [
        # Ollama is busy: easy and moderate work moves to OpenAI's cheap
        # models, which the admission test found as good for that work.
        ("ollama", "quick-question", .5, .1, False, False, "gpt-6-luna", "low"),
        ("ollama", "code-edit", 1.8, .2, False, False, "gpt-6.2-sol", "low"),
        ("ollama", "code-edit", 1.8, .2, True, False, "gpt-6-sol", "low"),
        # Nothing there sends an image to a model that misread one.
        ("ollama", "quick-question", .5, .1, False, True, "ollama/gemma4-31b", None),
        # OpenAI is busy: careful work moves to glm-5.3, hard work from astra
        # to the cheaper sol.
        ("openai", "summarise-or-extract", 1.8, .5, False, False, "ollama/glm-5.3", "none"),
        ("openai", "debugging", 2.6, .1, False, False, "gpt-6-sol", "xhigh"),
        # Below 0.75, gpt-6.2-astra high's pressure (scaled by its 0.8
        # quota_cost) is still under the threshold, so it takes hard work first.
        ("openai@0.7", "debugging", 2.6, .1, False, False, "gpt-6.2-astra", "high"),
        # The hardest band's only other pair is gpt-6-astra xhigh, which costs
        # more, so it stays on gpt-6.2-astra however busy OpenAI is. High harm
        # and images have no measured equivalent and stay on gpt-6-astra.
        ("openai", "debugging", 3.2, .1, False, False, "gpt-6.2-astra", "xhigh"),
        ("openai", "debugging", 2.0, .9, False, False, "gpt-6-astra", "medium"),
        ("openai", "debugging", 2.0, .1, False, True, "gpt-6-astra", "medium"),
    ],
)
def test_auto_balances_either_way_inside_measured_lanes(
    busy, task, difficulty, harm, tools, images, model, effort
):
    cfg = load_config("router.yaml")
    answers = {
        "task": {"type": "choice", "choice": task, "confidence": .9},
        "difficulty": {"type": "score", "score": difficulty, "confidence": .9},
        "harm_if_wrong": {"type": "noul", "noul": harm},
    }
    features = Features(model="auto", message_count=1, est_tokens=100,
                        has_tools=tools, has_images=images)
    provider, _, level = busy.partition("@")
    chosen = select(cfg, cfg.aliases["auto"], answers, features, {provider: float(level or 0.9)})
    assert (chosen.model, chosen.effort) == (model, effort)
    assert chosen.evidence == "qualified"


def test_refresh_does_not_promote_unqualified_pairs():
    cfg = load_config("router.yaml")
    assert "ollama/deepseek-v4.1-flash:1017" not in cfg.models
    admitted = [
        name for name, lane in cfg.quality_lanes.items()
        if lane.allows("gpt-6.1-sol", "low")
    ]
    assert admitted == ["moderate-work"]
    assert cfg.models["gpt-6.1-sol"].supports_vision is False
    # Keep old profiles available: adding a candidate must not invalidate
    # existing strict bindings by removing their model from the pool.
    for alias in cfg.aliases.values():
        assert alias.allowed_models is not None
        assert "gpt-6-sol" in alias.allowed_models
        assert "ollama/glm-5.3" in alias.allowed_models


def test_gpt62_pairs_sit_only_in_the_lanes_they_were_measured_for():
    cfg = load_config("router.yaml")

    def lanes(model, effort):
        return sorted(
            name for name, lane in cfg.quality_lanes.items() if lane.allows(model, effort)
        )

    assert lanes("gpt-6.2-sol", "low") == ["moderate-work"]
    assert lanes("gpt-6.2-sol", "xhigh") == ["hard-work"]
    assert lanes("gpt-6.2-astra", "medium") == ["careful-moderate"]
    assert lanes("gpt-6.2-astra", "high") == ["hard-work"]
    assert lanes("gpt-6.2-astra", "xhigh") == ["hardest-work"]
    # Image and high-harm work was not moved: those lanes keep gpt-6-astra only.
    for lane in ("vision-work", "high-consequence", "simple-vision"):
        assert not cfg.quality_lanes[lane].allows("gpt-6.2-astra", "medium")
    assert cfg.models["gpt-6.2-sol"].supports_vision is False
    assert cfg.models["gpt-6.2-astra"].quota_cost == 0.8
    # The old models stay, so existing strict bindings keep their model.
    for alias in cfg.aliases.values():
        for model in ("gpt-6-astra", "gpt-6.1-sol", "gpt-6.2-astra", "gpt-6.2-sol"):
            assert model in alias.allowed_models


@pytest.mark.parametrize(
    "task,difficulty,harm,images,rule,model",
    [
        ("debugging", 3.2, .1, False, "very_hard", "gpt-6.2-astra"),
        ("debugging", 2.6, .1, False, "hard", "gpt-6-astra"),
        ("debugging", 2.0, .9, False, "high_harm", "gpt-6-astra"),
        ("debugging", 2.0, .1, True, "images_need_vision", "gpt-6-astra"),
    ],
)
def test_frontier_primaries_after_the_gpt62_admission(task, difficulty, harm, images, rule, model):
    cfg = load_config("router.yaml")
    answers = {
        "task": {"type": "choice", "choice": task, "confidence": .9},
        "difficulty": {"type": "score", "score": difficulty, "confidence": .9},
        "harm_if_wrong": {"type": "noul", "noul": harm},
    }
    features = Features(model="auto", message_count=1, est_tokens=100, has_images=images)
    chosen = select(cfg, cfg.aliases["auto"], answers, features)
    assert (chosen.rule, chosen.model) == (rule, model)
    assert chosen.evidence == "qualified"


def test_the_retired_alias_routes_exactly_as_auto():
    cfg = load_config("router.yaml")
    retired, auto = cfg.aliases["auto-conserve"], cfg.aliases["auto"]
    assert retired.rules == auto.rules
    assert retired.allowed_models == auto.allowed_models
    assert retired.admission_fallback == auto.admission_fallback
