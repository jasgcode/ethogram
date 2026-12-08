"""Properties of a run's recipe and fingerprint, over generated configs.

The example tests in ``test_loop.py`` and ``test_team.py`` pin what the fingerprint covers; these
check the rules every recipe must obey. Equal configs give the same recipe text however their
numbers were written, a change to any one field changes the text, and a recipe read back from
``run.json`` keeps its fingerprint. Run them under CrossHair's solver with
``--hypothesis-profile=crosshair``.
"""

import dataclasses
import json
import math

from hypothesis import assume, given
from hypothesis import strategies as st

from harness.chat import OpenAIChat, ScriptedChat, SlowedChat
from harness.images import ImageSettings
from harness.loop import AgentConfig
from harness.monitor import MonitorNotice
from harness.records import AgentPrompt, RunHeader, canonical_json, config_recipe
from harness.repl import ReplConfig

# Integers above this lose precision as floats, so an int there is not equal to its float spelling.
EXACT_FLOAT_INT = 2**53

floats = st.floats(allow_nan=False, allow_infinity=False) | st.integers(-1000, 1000).map(float)
agent_configs = st.builds(
    AgentConfig,
    instructions=st.text(),
    max_steps=st.integers(),
    keep_images=st.integers(),
    time_limit=st.none() | floats,
    monitor_notice=st.sampled_from(MonitorNotice),
)
repl_configs = st.builds(
    ReplConfig,
    max_output_chars=st.integers(),
    max_images_per_cell=st.integers(),
    cell_timeout=st.none() | floats,
    images=st.builds(ImageSettings, max_side=st.integers(), quality=st.integers()),
)


def _respelled(x: float | None) -> float | None:
    """An equal value written another way: an integral float as an int, a zero with the other sign."""
    if x is None:
        return None
    if x == 0:
        return math.copysign(0.0, -math.copysign(1.0, x))
    if x.is_integer() and abs(x) < EXACT_FLOAT_INT:
        return int(x)
    return x


def _header(agent: AgentConfig, repl: ReplConfig) -> RunHeader:
    recipe = {"agent": config_recipe(agent), "repl": config_recipe(repl)}
    return RunHeader("run", "task", (AgentPrompt(None, "world", "protocol"),), recipe, {}, None)


@given(agent_configs, repl_configs)
def test_equal_configs_share_a_fingerprint_however_their_numbers_are_written(agent, repl):
    respelled_agent = dataclasses.replace(agent, time_limit=_respelled(agent.time_limit))
    respelled_repl = dataclasses.replace(repl, cell_timeout=_respelled(repl.cell_timeout))
    assert (respelled_agent, respelled_repl) == (agent, repl)
    assert _header(respelled_agent, respelled_repl).fingerprint == _header(agent, repl).fingerprint


@given(agent_configs, agent_configs, st.sampled_from([f.name for f in dataclasses.fields(AgentConfig)]))
def test_changing_one_field_of_an_agent_config_changes_its_recipe(config, other, name):
    changed = dataclasses.replace(config, **{name: getattr(other, name)})
    assume(changed != config)
    assert canonical_json(config_recipe(changed)) != canonical_json(config_recipe(config))


@given(repl_configs, repl_configs, st.sampled_from([f.name for f in dataclasses.fields(ReplConfig)]))
def test_changing_one_field_of_a_repl_config_changes_its_recipe(config, other, name):
    changed = dataclasses.replace(config, **{name: getattr(other, name)})
    assume(changed != config)
    assert canonical_json(config_recipe(changed)) != canonical_json(config_recipe(config))


@given(agent_configs, repl_configs)
def test_a_recipe_read_back_from_its_record_keeps_its_fingerprint(agent, repl):
    header = _header(agent, repl)
    read_back = dataclasses.replace(header, recipe=json.loads(json.dumps(header.recipe)))
    assert read_back.fingerprint == header.fingerprint


@given(floats)
def test_a_chat_models_float_settings_are_recorded_by_value(x):
    respelled = _respelled(x)
    assert respelled is not None and respelled == x
    openai = [OpenAIChat("m", "http://x", "key", temperature=t).recipe() for t in (x, respelled)]
    slowed = [SlowedChat(ScriptedChat([]), extra_seconds=t).recipe() for t in (x, respelled)]
    assert canonical_json(openai[0]) == canonical_json(openai[1])
    assert canonical_json(slowed[0]) == canonical_json(slowed[1])


@dataclasses.dataclass(frozen=True)
class Containers:
    weights: tuple[float, ...]
    gains: dict[str, float]
    either: int | float
    flag: bool


def test_numbers_inside_declared_containers_are_written_by_value_and_ints_that_may_be_ints_are_kept():
    recipe = config_recipe(Containers(weights=(1, -0.0), gains={"p": 2}, either=3, flag=True))

    assert canonical_json(recipe) == canonical_json(
        {"weights": [1.0, 0.0], "gains": {"p": 2.0}, "either": 3, "flag": True}
    )
    assert json.dumps(recipe["either"]) == "3" and recipe["flag"] is True
