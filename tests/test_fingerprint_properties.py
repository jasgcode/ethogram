"""Properties of a run's recipe and fingerprint, over generated configs.

The example tests in ``test_loop.py`` and ``test_team.py`` pin what the fingerprint covers; these
check the rules every recipe must obey. Equal configs give the same recipe text however their
numbers were written, unequal ones give different text, key order never matters, and a recipe read
back from ``run.json`` keeps its fingerprint. Run them under CrossHair's solver with
``--hypothesis-profile=crosshair``.
"""

import dataclasses
import json
import math

from hypothesis import assume, given
from hypothesis import strategies as st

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


@given(agent_configs, agent_configs)
def test_unequal_configs_give_different_recipes(a, b):
    assume(a != b)
    assert canonical_json(config_recipe(a)) != canonical_json(config_recipe(b))


@given(agent_configs, repl_configs)
def test_a_recipe_read_back_from_its_record_keeps_its_fingerprint(agent, repl):
    header = _header(agent, repl)
    read_back = dataclasses.replace(header, recipe=json.loads(json.dumps(header.recipe)))
    assert read_back.fingerprint == header.fingerprint


@given(st.dictionaries(st.text(), st.integers() | floats))
def test_a_mapping_encodes_the_same_whatever_order_its_keys_were_inserted_in(mapping):
    assert canonical_json(mapping) == canonical_json(dict(reversed(mapping.items())))
