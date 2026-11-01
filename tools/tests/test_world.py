"""Safe mode (``modgen.features.world``): the world reader, the check text and its VM cases."""

from __future__ import annotations

from pathlib import Path

import pytest

from inline_checks import world_cases
from inline_checks.flag_cases import Inputs
from modgen.features import world
from rncommon.game_data import DEFAULT_GAME, GameInstallation

KAISERREDUX = r"C:\Program Files (x86)\Steam\steamapps\workshop\content\394360\2076426030"
"""KaiserreduX, a total conversion that replaces the map and the countries."""

needs_game = pytest.mark.skipif(
    not GameInstallation(DEFAULT_GAME).has_state_history(), reason="HOI4 is not installed"
)

SAMPLE = world.MapData(
    states={1: [10, 11], 2: [20], 3: [30, 31], 4: [40]},
    regions={10: 100, 11: 100, 20: 200, 30: 300, 31: 301, 40: 400},
    tags=frozenset(world.ANCHOR_TAGS) | {"POL"},
)
"""A tiny map: state 3 spans two strategic regions, so it is never an anchor."""

SAME = world.Verdict(map_foreign=False, foreign=False, reasons=())
"""The verdict for the generator's own world."""

MIN_BASE_STATES = 1000
"""The base game has more states than this (1081 in 1.19.4.0)."""

TABLE_CASES = (4, 5, 2, 1)
"""Cases of the Cities, flag, colour and character portrait VM runs."""


def test_world_of_picks_single_region_anchors() -> None:
    """Anchors are states in one strategic region; the fingerprint follows every value."""
    found = world.world_of(SAMPLE)
    assert found.states == len(SAMPLE.states)
    assert (3, 300) not in found.regions
    assert all(SAMPLE.region_of(s) == r for s, r in found.regions)
    assert found.tags == world.ANCHOR_TAGS
    other = world.World(found.states + 1, found.regions, found.tags)
    assert other.fingerprint != found.fingerprint
    assert found.checked_flag == f"rn_world_{found.fingerprint}"


def test_world_of_refuses_a_game_without_the_anchor_tags() -> None:
    """The generator itself must run on the base game."""
    with pytest.raises(ValueError, match="anchor tags"):
        world.world_of(world.MapData(SAMPLE.states, SAMPLE.regions, frozenset({"POL"})))


def test_verdict_mirrors_the_script() -> None:
    """Every compared value of another world gives one reason; the same world none."""
    found = world.world_of(SAMPLE)
    assert world.verdict(found, SAMPLE) == SAME
    state, _ = found.regions[0]
    moved = {**SAMPLE.regions, SAMPLE.states[state][0]: 999}
    other = world.MapData({**SAMPLE.states, 99: [990]}, moved, SAMPLE.tags - {"SOV"} | {"KRX"})
    result = world.verdict(found, other)
    assert (result.map_foreign, result.foreign) == (True, True)
    assert result.reasons[0].startswith("states: 5")
    assert any(r.startswith(f"state {state}:") for r in result.reasons)
    assert "tag SOV is not defined" in result.reasons


def test_an_edited_base_map_turns_off_only_the_cities() -> None:
    """More states and one anchor moved (The Road to 56): the countries are the base game's."""
    found = world.world_of(SAMPLE)
    state, _ = found.regions[0]
    edited = world.MapData(
        {**SAMPLE.states, 99: [990]},
        {**SAMPLE.regions, SAMPLE.states[state][0]: 999},
        SAMPLE.tags | {"R56"},
    )
    result = world.verdict(found, edited)
    assert (result.map_foreign, result.foreign) == (True, False)
    gone = world.MapData(SAMPLE.states, dict.fromkeys(SAMPLE.regions, 999), SAMPLE.tags)
    assert world.verdict(found, gone).foreign, "most anchors moved: another world"


def test_effects_and_guarded_chain() -> None:
    """The check compares the count, the anchors and the tags; a guarded chain starts empty."""
    found = world.world_of(SAMPLE)
    text = world.effects(found)
    assert f"has_global_flag = {found.checked_flag}" in text
    assert f"temp_var:rn_world_n = {found.states}" in text
    assert "array = global.countries" in text
    assert text.count("{") == text.count("}")
    chain = world.guarded_chain(["\tif = { limit = { tag = GER } }\n", "\telse_if = { x }\n"])
    assert chain == [
        "\trn_world_ensure = yes\n",
        "\tif = { limit = { rn_world_foreign = yes } }\n",
        "\telse_if = { limit = { tag = GER } }\n",
        "\telse_if = { x }\n",
    ]
    with pytest.raises(ValueError, match="does not start"):
        world.guarded_chain(["\telse_if = { x }\n"])


def test_tag_scopes_are_a_meta_effect() -> None:
    """A tag scope list is read only when it runs."""
    text = world.tag_scopes(("GER", "SOV"), "rn_fp_list")
    assert text.startswith("meta_effect = { text = { GER = { ROOT = ")
    assert text.endswith('} A = "rn_fp_list" }')


@needs_game
def test_base_game_world_passes_its_own_check() -> None:
    """The generator's world matches the base game it was read from."""
    data = world.read_map(DEFAULT_GAME)
    found = world.world_of(data)
    assert found.states > MIN_BASE_STATES
    assert len(found.regions) == world.STATE_ANCHORS
    assert world.verdict(found, data) == SAME


@needs_game
@pytest.mark.skipif(not Path(KAISERREDUX).is_dir(), reason="KaiserreduX is not installed")
def test_kaiserredux_is_detected() -> None:
    """KaiserreduX over the base game: more states, other regions and no SOV."""
    found = world.read_world(DEFAULT_GAME)
    result = world.verdict(found, world.read_map(DEFAULT_GAME, KAISERREDUX))
    assert (result.map_foreign, result.foreign) == (True, True)
    assert result.reasons[0].startswith("states: ")
    assert "tag SOV is not defined" in result.reasons


@pytest.fixture(scope="module")
def inputs() -> Inputs:
    """Return the flag VM inputs (catalog and effects), read once.

    Returns:
        The inputs.
    """
    return Inputs()


def test_world_structure() -> None:
    """No tag block outside a meta_effect; every generated table is guarded."""
    assert world_cases.check_world_structure() > 0


def test_world_check_vm(inputs: Inputs) -> None:
    """The check passes on the base game and fails on other worlds, once per build.

    Args:
        inputs: The flag VM inputs.
    """
    assert world_cases.run_world_check(inputs) > 0


def test_world_tables_vm(inputs: Inputs) -> None:
    """Cities, flags, colours and character portraits in both worlds.

    Args:
        inputs: The flag VM inputs.
    """
    counts = (
        world_cases.run_cities(inputs),
        world_cases.run_flags(inputs),
        world_cases.run_colour_native(inputs),
        world_cases.run_char_portraits(inputs),
    )
    assert counts == TABLE_CASES


def test_world_portraits_vm() -> None:
    """The portrait pool and Apply in both worlds."""
    assert world_cases.run_portraits(world_cases.PortraitInputs()) == len((False, True))
