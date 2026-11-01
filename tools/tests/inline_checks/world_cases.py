"""Safe mode (``modgen.features.world``): the world check and every guarded table.

Two parts.

* Structure. No script file of ``mod/`` has a block keyed by a country tag outside a
  ``meta_effect`` text (hoi4.exe 1.19.4.0 rejects such a block at load when another mod
  removed the tag: "Invalid effect"), and every generated effect that compares a literal
  tag or a state ID calls ``rn_world_ensure`` and has a safe-mode branch.
* VM. :class:`~inline_checks.flag_cases.FlagVM` runs the generated ``rn_world_check`` on
  the base game's world and on worlds of another mod (more states, an anchor state in
  another strategic region, a missing anchor tag), the once-per-build caching, and then
  the guarded tables in both worlds: the Cities state table, the flag picker (own pool,
  the country list, Apply), the portrait pool and Apply, the map colour of the country
  and the character portraits.

The VM is not the HOI4 parser; it checks that the script does what the design says.
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from inline_checks import flag_cases as fc
from inline_checks.constants import MOD
from inline_checks.fixtures import parse
from inline_checks.flag_cases import FlagVM, Inputs, Nation, Ref, layer, pool_of
from inline_checks.portrait_cases import PortraitInputs, _own_tags
from inline_checks.tree import declarations, walk
from modgen.features.portraits import LEADER

KEYWORDS = frozenset({"AND", "NOT"})
"""Upper-case script keywords that look like a tag."""

GUARDED_FILES = (
    "rn_flag_catalog.txt",
    "rn_portrait_catalog.txt",
    "rn_colour_catalog.txt",
    "rn_char_portraits.txt",
    "rename_anything_generated_effects.txt",
)
"""Generated effect files with tables of the base game."""

SCOPE_WORDS = frozenset({"ROOT", "PREV", "THIS", "FROM"})
"""Scope keywords that ``tag`` also takes."""


def _literal(node: tuple[str, str, Any]) -> bool:
    """Return whether a node compares with a literal tag or state ID.

    Args:
        node: ``(key, operator, value)``.

    Returns:
        True for ``tag = XXX``, ``original_tag = XXX`` and ``state = <number>``.
    """
    key, _, value = node
    if not isinstance(value, str):
        return False
    if key in {"tag", "original_tag"}:
        return bool(fc.TAG_LITERAL.fullmatch(value)) and value not in SCOPE_WORDS
    return key == "state" and value.isdigit()


# ----------------------------------------------------------------------------- structure


def _tag_blocks(nodes: list[Any], path: str) -> list[str]:
    """Return tag-keyed blocks that are not inside a ``meta_effect`` text.

    Args:
        nodes: Parse-tree nodes.
        path: Where the nodes are (for the message).

    Returns:
        One line per offending block.
    """
    bad = []
    for key, _, value in nodes:
        if not isinstance(value, list):
            continue
        if key == "meta_effect":
            continue
        if fc.TAG_LITERAL.fullmatch(key) and key not in KEYWORDS:
            bad.append(f"{path}: {key} = {{ ... }}")
        bad += _tag_blocks(value, f"{path}/{key}")
    return bad


def check_world_structure() -> int:
    """Check that no tag block loads outside a ``meta_effect`` and every table is guarded.

    Returns:
        Number of checked declarations.
    """
    bad: list[str] = []
    checked = 0
    for folder in ("scripted_effects", "scripted_triggers", "scripted_guis", "on_actions"):
        for path in sorted((MOD / "common" / folder).glob("*.txt")):
            for name, _, body in parse(path.read_text(encoding="utf-8-sig")):
                checked += 1
                if isinstance(body, list):
                    bad += _tag_blocks(body, f"{path.name}:{name}")
    assert not bad, ("tag blocks fail to load in another mod's world", bad[:5])
    effects = MOD / "common" / "scripted_effects"
    for file in GUARDED_FILES:
        for name, body in declarations(effects, file).items():
            if not any(_literal(n) for n in walk(body)):
                continue
            keys = [n[0] for n in walk(body)]
            assert "rn_world_ensure" in keys, ("table without rn_world_ensure", file, name)
            levels = {"rn_world_foreign", "rn_world_map_foreign"} & set(keys)
            assert levels, ("table without a safe-mode branch", file, name)
            checked += 1
    return checked


# ----------------------------------------------------------------------------- the check


def _levels(vm: FlagVM) -> tuple[bool, bool]:
    """Run ``rn_world_ensure`` and return both levels.

    Args:
        vm: VM.

    Returns:
        ``(rn_world_map_foreign, rn_world_foreign)``.
    """
    vm.run("rn_world_ensure")
    return (
        vm.condition([("rn_world_map_foreign", "=", "yes")]),
        vm.condition([("rn_world_foreign", "=", "yes")]),
    )


def make_foreign(vm: FlagVM) -> None:
    """Give the VM the world of a total conversion (more states, SOV removed), unchecked.

    Args:
        vm: VM.
    """
    vm.global_flags.clear()
    vm.world_states[max(vm.world_states) + 1] = 0
    vm.world_tags.discard("SOV")


def make_edited_map(vm: FlagVM) -> None:
    """Give the VM an edited base map with the base game's countries (one state more), unchecked.

    Args:
        vm: VM.
    """
    vm.global_flags.clear()
    vm.world_states[max(vm.world_states) + 1] = 0


def run_world_check(inp: Inputs) -> int:
    """Run ``rn_world_check`` on the base game and on other worlds.

    Args:
        inp: Inputs.

    Returns:
        Number of cases.
    """
    cases = 0
    vm = inp.vm()
    vm.global_flags.clear()
    assert _levels(vm) == (False, False), "the base game"
    checked = [f for f in vm.global_flags if f.startswith("rn_world_") and f[9:].isdigit()]
    assert len(checked) == 1, checked
    cases += 1

    anchors = [s for s, r in vm.world_states.items() if r]
    filler = next(s for s, r in vm.world_states.items() if not r)

    def move(v: FlagVM, states: list[int]) -> None:
        """Put anchor states in a strategic region of another map.

        Args:
            v: VM.
            states: Anchor states.
        """
        for s in states:
            v.world_states[s] = 9999

    # (map, countries) per world.
    worlds: dict[str, tuple[Any, tuple[bool, bool]]] = {
        "one state more (Road to 56 RP)": (make_edited_map, (True, False)),
        "one state less": (lambda v: v.world_states.pop(filler), (True, False)),
        "one anchor in another region": (lambda v: move(v, anchors[-1:]), (True, False)),
        "one anchor state missing": (lambda v: v.world_states.pop(anchors[0]), (True, False)),
        "half the anchors moved": (lambda v: move(v, anchors[: len(anchors) // 2]), (True, False)),
        "most anchors moved (Millennium Dawn)": (
            lambda v: move(v, anchors[: len(anchors) // 2 + 1]),
            (True, True),
        ),
        "anchor tag missing, base map": (lambda v: v.world_tags.discard("SOV"), (False, True)),
        "total conversion (Kaiserreich)": (make_foreign, (True, True)),
        "only more countries": (lambda v: v.world_tags.update({"KRX", "D01"}), (False, False)),
    }
    for label, (mutate, expected) in worlds.items():
        other = inp.vm()
        other.global_flags.clear()
        mutate(other)
        assert _levels(other) == expected, (label, _levels(other), expected)
        cases += 1

    # Once per save and build: a checked save is not checked again ...
    assert vm.global_flags == {checked[0]}
    vm.world_states[max(vm.world_states) + 1] = 0
    vm.world_tags.discard("SOV")
    assert _levels(vm) == (False, False), "the result is kept for the save"
    # ... but a save checked by another build (another fingerprint) is, and so is a save
    # that came from another world with a stale result.
    vm.global_flags = {"rn_world_1", "rn_world_foreign"}
    assert _levels(vm) == (True, True)
    fresh = inp.vm()
    fresh.global_flags = {"rn_world_1", "rn_world_foreign", "rn_world_map_foreign"}
    assert _levels(fresh) == (False, False), "a stale result of another build is recomputed"
    cases += 2
    return cases


# ----------------------------------------------------------------------------- the tables


def run_cities(inp: Inputs) -> int:
    """Run ``rn_load_selected_state`` for a known state, an unknown state and in safe mode.

    Args:
        inp: Inputs.

    Returns:
        Number of cases.
    """
    effects = {
        **inp.effects,
        **declarations(
            MOD / "common" / "scripted_effects", "rename_anything_generated_effects.txt"
        ),
    }
    text = (
        MOD / "common" / "scripted_effects" / "rename_anything_generated_effects.txt"
    ).read_text(encoding="utf-8")
    known = re.search(
        r"state = (\d+) \} ROOT = \{ set_variable = \{ rn_sel_state_id = \1 \} "
        r"set_variable = \{ rn_vp_cnt = (\d+) \} set_variable = \{ rn_vp_0 = (\d+) \}",
        text,
    )
    assert known, "a state with a victory point"
    state, count, vp = int(known[1]), int(known[2]), int(known[3])

    def load(vm: FlagVM, state_id: int) -> Nation:
        """Select a state on the Cities tab (its table row is loaded in its scope).

        Args:
            vm: VM.
            state_id: ID of the selected state.

        Returns:
            ROOT, the player.
        """
        root = vm.nations[vm.root]
        root.vars.update(rn_vp_cnt=Decimal(0), rn_sel_state_id=Decimal(0), rn_cities_na=Decimal(0))
        vm.nations["S"] = Nation("S", state_id=state_id)
        vm.scoped("S", lambda: vm.run("rn_load_selected_state"))
        return root

    cases = 0
    root = load(_with_root(effects, inp), state)
    assert (root.vars["rn_sel_state_id"], root.vars["rn_vp_cnt"], root.vars["rn_vp_0"]) == (
        state,
        count,
        vp,
    )
    assert root.vars["rn_cities_na"] == 0
    cases += 1

    root = load(_with_root(effects, inp), 1_000_000)
    assert root.vars["rn_cities_na"] == 1, "a state of another map: not available"
    assert root.vars["rn_vp_cnt"] == 0
    cases += 1

    for change in (make_foreign, make_edited_map):
        vm = _with_root(effects, inp)
        change(vm)
        root = load(vm, state)
        assert root.vars["rn_cities_na"] == 1, ("another map: not available", change.__name__)
        assert root.vars["rn_vp_cnt"] == 0, ("no cities of the base map", change.__name__)
        cases += 1
    return cases


def _with_root(effects: dict[str, Any], inp: Inputs) -> FlagVM:
    """Return a VM with the human FRA and the given effects.

    Args:
        effects: Effects.
        inp: Inputs (for the triggers).

    Returns:
        The VM.
    """
    vm = FlagVM(effects, inp.triggers, "FRA")
    vm.nation("FRA", ai=False, government="democratic")
    return vm


def run_flags(inp: Inputs) -> int:
    """Run the flag picker in the base game and in safe mode.

    Args:
        inp: Inputs.

    Returns:
        Number of cases.
    """
    cat = inp.cat
    fra_pool = pool_of(cat, "FRA")
    cases = 0

    vm = inp.vm()
    fc.open_own(vm)
    assert vm.nations["FRA"].arrays["rn_fp_cells"], "base game: own pool"
    cases += 1

    vm = inp.vm()
    make_foreign(vm)
    fc.open_own(vm)
    root = vm.nations["FRA"]
    assert not root.arrays.get("rn_fp_cells"), "safe mode: no base-game flags"
    assert root.vars["rn_fp_sel"] == 0, "safe mode: the game's flag is not resolved"
    vm.temp = {}
    vm.scoped("FRA", lambda: vm.run("rn_fp_group_of"))
    assert vm.temp["rn_fp_g"] == 0
    cases += 1

    # The country list (rule "every flag") and the Other pool are empty too.
    for tag in cat.tags:
        vm.nation(tag)
    vm.temp = {"rn_fp_lt": Decimal(6)}
    vm.run("rn_fp_pick_letter")
    assert not root.arrays.get("rn_fp_rows"), "safe mode: no country list"
    vm.temp = {"rn_fp_lt": Decimal(27)}
    vm.run("rn_fp_pick_letter")
    assert not root.arrays.get("rn_fp_cells"), "safe mode: no Other pool"
    cases += 1

    # Apply of a base-game flag is refused (the pool), and nothing is written.
    vm.temp = {}
    fc.open_own(vm)
    assert fc._apply(vm, fra_pool[0]) == fc.ERR["pool"]  # noqa: SLF001 - shared VM helper
    assert layer(vm, "FRA") is None
    cases += 1

    # The base game: the same Apply works.
    vm = inp.vm()
    fc.open_own(vm)
    assert fc._apply(vm, fra_pool[-1]) == 0  # noqa: SLF001 - shared VM helper
    assert layer(vm, "FRA") == cat.stems[fra_pool[-1] - 1]
    cases += 1
    return cases


def run_portraits(inp: PortraitInputs) -> int:
    """Run the portrait pool and the Apply check in the base game and in safe mode.

    Args:
        inp: Inputs.

    Returns:
        Number of cases.
    """
    own, sub = _own_tags(inp.cat)
    leader = inp.cat.pool(own, LEADER, 0)[0]
    cases = 0
    for foreign in (False, True):
        vm = inp.vm(own, sub)
        if foreign:
            make_foreign(vm)
        vm.temp = {}
        vm.scoped(own, lambda vm=vm: vm.run("rn_pp_group_of"))
        assert (vm.temp["rn_pp_g"] == 0) == foreign, ("portrait group", foreign)
        root = vm.nations[own]
        root.vars.update(rn_pp_target=Ref(own), rn_pp_sel=Decimal(leader))
        vm.temp = {}
        vm.run("rn_pp_sel_allowed")
        assert (vm.temp["rn_pp_ok"] == 1) != foreign, ("portrait Apply allowed", foreign)
        cases += 1
    return cases


def run_colour_native(inp: Inputs) -> int:
    """Run the base game's map colour of a country in both worlds.

    Args:
        inp: Inputs.

    Returns:
        Number of cases.
    """
    effects = {
        **inp.effects,
        **declarations(MOD / "common" / "scripted_effects", "rn_colour_catalog.txt"),
    }
    cases = 0
    for foreign in (False, True):
        vm = _with_root(effects, inp)
        if foreign:
            make_foreign(vm)
        vm.temp = {}
        vm.scoped("FRA", lambda vm=vm: vm.run("rn_cp_native"))
        assert vm.temp["rn_cp_nk"] == (0 if foreign else 1), ("native colour", foreign)
        cases += 1
    return cases


def run_char_portraits(inp: Inputs) -> int:
    """Run the Characters list portrait of a character in safe mode: the unknown portrait.

    Args:
        inp: Inputs.

    Returns:
        Number of cases.
    """
    effects = {
        **inp.effects,
        **declarations(MOD / "common" / "scripted_effects", "rn_char_portraits.txt"),
    }
    vm = _with_root(effects, inp)
    make_foreign(vm)
    vm.nation("c_FRA")
    vm.temp = {}
    vm.scoped("c_FRA", lambda: vm.run("rn_char_portrait_index"))
    assert vm.temp["rn_cp_t"] == 0, "safe mode: the unknown portrait"
    assert vm.nations["c_FRA"].vars["rn_cp_v"] == 0
    return 1


def run_world_cases() -> dict[str, int]:
    """Run every safe-mode check.

    Returns:
        Case counts by group.
    """
    inp = Inputs()
    return {
        "world_structure_checks": check_world_structure(),
        "world_check_cases": run_world_check(inp),
        "world_city_cases": run_cities(inp),
        "world_flag_cases": run_flags(inp),
        "world_portrait_cases": run_portraits(PortraitInputs()),
        "world_colour_cases": run_colour_native(inp),
        "world_char_portrait_cases": run_char_portraits(inp),
    }
