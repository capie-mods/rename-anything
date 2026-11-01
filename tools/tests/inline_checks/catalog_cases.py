"""Runtime catalogs (CAPIE API level 9): paging, pick and Apply flows in the VM.

:class:`FakeCapie` plays CAPIE's part of CONTRACT section 21 (spec 5.3): it keeps a local view of
a list of names (a filter, a page, the shown slot set) and returns the records a click carries.
The VM (:class:`~inline_checks.flag_cases.FlagVM`) then runs the real effects with those records:
the hand-written rules (``tools/inline_editor/.../rn_runtime_catalog.txt``), the generated record
copies (``mod/.../rn_runtime_catalog_records.txt``) and the carriers.

What the cases show:

* the picker opens waiting for a list click (or as the static picker once the records said CAPIE
  is older than 1.7), a list click with the catalog shows the runtime page, every other click
  falls back to the static picker in the view asked for;
* paging stores CAPIE's page, page count, item count and slot set, and the grid cells
  ``0 .. pn - 1``; a click that CAPIE answered with a passing sentinel changes nothing;
* a pick stores the item's NAME exactly as packed in the records (a flag stem in 17.3 packing, a
  sprite name or a texture path in packing B), never a position, and Apply writes it to the
  layer: CONTRACT 17.5 for a flag (with the cosmetic snapshot), CONTRACT 18 format 2 for a
  portrait; rights, switches, cooldown and the game rule still decide;
* a Cities click with the vp records loads the state's id and VP provinces, and the Cities rows
  keep them; without the records the generated table is used, as before.

Mutated effects must make the cases fail.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from inline_checks.constants import MOD, SOURCE
from inline_checks.flag_cases import FlagVM, Inputs, Ref, decode, root_err
from inline_checks.tree import declarations
from modgen.common import TAB_CITIES
from modgen.features import catalog_views, runtime_catalog
from modgen.features.catalog_common import pack

API = Decimal(catalog_views.API_LEVEL)
"""``capie_cap`` of CAPIE 1.7."""

ERR = {"cooldown": 11, "old": 15, "pool": 17, "leader": 18, "rights": 20, "off": 21}
"""Picker error codes reused by the runtime Apply."""

ERR_CATALOG_OFF = 22
"""CAPIE 1.7 without its catalog: the static picker is shown."""

ERR_RETRY = 23
"""A passing sentinel, a bad pick, or Apply without a pick."""

ACT_OWN, ACT_ALL, ACT_PAGE = 1, 2, 3
"""``temp rn_cat_act`` of the list buttons."""

MODE_STATIC = 2
"""``rn_fpr_mode`` / ``rn_ppr_mode`` of the static picker."""

FORMAT_2 = 2
"""``capie_pt_ver`` of a portrait named in packing B (CONTRACT 18 amendment)."""

B_ALPHABET = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-./'")
"""Packing B characters (CONTRACT 21.3)."""


def pack_b(name: str) -> list[Decimal]:
    """Pack a name in packing B: three ASCII codes per element, ``c0 * 16384 + c1 * 128 + c2``.

    Args:
        name: 1..126 characters of :data:`B_ALPHABET`.

    Returns:
        The elements.
    """
    assert 0 < len(name) <= runtime_catalog.MAX_NAME_LEN
    assert set(name) <= B_ALPHABET, name
    codes = [ord(c) for c in name]
    codes += [0] * (-len(codes) % 3)
    return [Decimal(a * 16384 + b * 128 + c) for a, b, c in zip(*[iter(codes)] * 3, strict=True)]


def unpack_b(elements: list[Any], length: Any) -> str:  # noqa: ANN401 - VM values
    """Decode packing B (the inverse of :func:`pack_b`).

    Args:
        elements: Packed elements.
        length: Number of characters.

    Returns:
        The name.
    """
    codes: list[int] = []
    for e in elements:
        v = int(e)
        codes += [v // 16384, v // 128 % 128, v % 128]
    n = int(length)
    assert all(c == 0 for c in codes[n:]), "padding"
    return "".join(chr(c) for c in codes[:n])


@dataclass
class FakeCapie:
    """CAPIE's local view of one catalog view (spec 3 to 5), enough for the records."""

    items: list[str]
    """Every item of the catalog, in CAPIE's order."""

    own: list[str]
    """The items of the scope country (the ``*own`` filter)."""

    page_size: int
    """Slot sprites per set."""

    catalog: int
    """``capie_cat``: 1 flag, 2 portrait."""

    shown: list[str] = field(default_factory=list)
    """The filtered view."""

    page: int = 1
    """Page shown (1-based)."""

    par: int = 0
    """Slot set shown."""

    ppar: int = 0
    """Preview set shown."""

    def _pages(self) -> int:
        """Return the number of pages.

        Returns:
            ceil(shown / page size), 0 when empty.
        """
        return -(-len(self.shown) // self.page_size)

    def _page_records(self) -> dict[str, Decimal]:
        """Return the records of every action (5.3, first table).

        Returns:
            Records.
        """
        pages = self._pages()
        start = (self.page - 1) * self.page_size
        on_page = len(self.shown[start : start + self.page_size]) if pages else 0
        return {
            "capie_cap": API,
            "capie_ver": Decimal(10700),
            "capie_catalog": Decimal(1),
            "capie_cat": Decimal(self.catalog),
            "capie_cn": Decimal(len(self.shown)),
            "capie_pg": Decimal(self.page if pages else 0),
            "capie_pgs": Decimal(pages),
            "capie_pn": Decimal(on_page),
            "capie_par": Decimal(self.par),
            "capie_ppar": Decimal(self.ppar),
        }

    def action(self, verb: str) -> dict[str, Decimal]:
        """Run a list action: load the page into the hidden set and show it.

        Args:
            verb: ``own``, ``all``, ``first``, ``prev``, ``next`` or ``last``.

        Returns:
            The click's records.
        """
        if verb in {"own", "all"}:
            self.shown = list(self.own if verb == "own" else self.items)
            self.page = 1
        elif verb == "first":
            self.page = 1
        elif verb == "prev":
            self.page = max(1, self.page - 1)
        elif verb == "next":
            self.page = min(max(1, self._pages()), self.page + 1)
        elif verb == "last":
            self.page = max(1, self._pages())
        self.par = 1 - self.par
        return self._page_records()

    def pick(self, slot: int, *, cosmetic: str | None = "") -> dict[str, Decimal]:
        """Pick slot ``slot`` of the page: the item's name goes into the records.

        Args:
            slot: Slot of the page.
            cosmetic: Flags only: the scope country's cosmetic tag (``""`` none, None not
                packable, so ``capie_cos_len = -1``).

        Returns:
            The click's records.
        """
        name = self.shown[(self.page - 1) * self.page_size + slot]
        self.ppar = 1 - self.ppar
        out = self._page_records()
        if self.catalog == runtime_catalog.CAT_FLAG:
            out |= _named("capie_sel", name, [Decimal(v) for v in pack(name)])
            out["capie_sel_fmt"] = Decimal(runtime_catalog.FMT_FLAG)
            if cosmetic is None:
                out["capie_cos_len"] = Decimal(-1)
            elif cosmetic == "":
                out["capie_cos_len"] = Decimal(0)
            else:
                out |= _named("capie_cos", cosmetic, [Decimal(v) for v in pack(cosmetic)])
        else:
            # The sprite's _small one when its name fits, else the same name (spec 5.3).
            fits = "/" not in name and len(name) + len("_small") <= runtime_catalog.MAX_NAME_LEN
            small = f"{name}_small" if fits else name
            out |= _named("capie_sel", name, pack_b(name))
            out |= _named("capie_sml", small, pack_b(small))
            out["capie_sel_fmt"] = Decimal(runtime_catalog.FMT_PATH)
        return out


def _named(prefix: str, name: str, elements: list[Decimal]) -> dict[str, Decimal]:
    """Return the length and element records of a packed name.

    Args:
        prefix: ``capie_sel``, ``capie_sml`` or ``capie_cos``.
        name: The name.
        elements: Its packed elements.

    Returns:
        Records.
    """
    out = {f"{prefix}_len": Decimal(len(name))}
    out |= {f"{prefix}_{k}": e for k, e in enumerate(elements)}
    return out


# ----------------------------------------------------------------------------- inputs


class CatalogInputs:
    """Effects and triggers of the runtime catalog cases (flags, portraits, cities)."""

    def __init__(self) -> None:
        """Load the source, the generated record copies and both static catalogs."""
        base = Inputs()
        scripted = MOD / "common" / "scripted_effects"
        self.effects = {
            **base.effects,
            **declarations(scripted, "rn_portrait_catalog.txt"),
            **declarations(scripted, "rn_runtime_catalog_records.txt"),
            **declarations(scripted, "rename_anything_generated_effects.txt"),
            **declarations(scripted, "rename_anything_effects.txt"),
        }
        self.triggers = {
            **base.triggers,
            **declarations(SOURCE / "common" / "scripted_triggers", "rn_runtime_catalog.txt"),
            **declarations(MOD / "common" / "scripted_triggers", "rename_anything_*.txt"),
        }
        self.flags = base.cat

    def vm(self, effects: dict[str, Any] | None = None) -> FlagVM:
        """Return a VM: a human ``FRA`` with a leader, its subject ``POL`` and ``ITA``.

        Args:
            effects: Replacement effects (mutations).

        Returns:
            The VM.
        """
        vm = FlagVM(effects if effects is not None else self.effects, self.triggers, "FRA")
        vm.rules.update(
            rn_portrait_pool="RN_PORTRAIT_POOL_ANY_LEADER",
            rn_portrait_subjects="RN_PORTRAIT_SUBJECTS_BOTH",
        )
        vm.nation("FRA", ai=False, government="democratic")
        vm.nation("POL", overlord="FRA")
        vm.nation("ITA", government="fascism")
        for tag in ("FRA", "POL", "ITA"):
            leader = vm.nation(f"c_{tag}", leader=True)
            vm.nations[tag].characters = [leader.tag]
        for tag in self.flags.tags:
            vm.nation(tag)
        return vm


def click(vm: FlagVM, effect: str, records: dict[str, Decimal], **temps: int) -> None:
    """Run a list click: the records (and the button's own temps) are the command's temps.

    Args:
        vm: VM.
        effect: ``rn_fpr_action``, ``rn_fpr_pick``, ``rn_ppr_*`` or ``rn_vp_rt_load``.
        records: The click's CAPIE records (empty: no CAPIE).
        **temps: ``rn_cat_act`` and the like.
    """
    vm.temp = {**records, **{k: Decimal(v) for k, v in temps.items()}}
    vm.run(effect)


def root(vm: FlagVM) -> dict[str, Any]:
    """Return the player's variables.

    Args:
        vm: VM.

    Returns:
        The live dict.
    """
    return vm.nations[vm.root].vars


def _cells(vm: FlagVM, prefix: str) -> list[int]:
    """Return the grid cells of a runtime picker.

    Args:
        vm: VM.
        prefix: ``rn_fpr`` or ``rn_ppr``.

    Returns:
        Slot numbers.
    """
    return [int(c) for c in vm.nations[vm.root].arrays.get(f"{prefix}_cells", [])]


# ----------------------------------------------------------------------------- flags


FLAG_ITEMS = [f"FRA_{i:02d}" for i in range(23)] + ["GER", "GER_fascism", "POL_KINGDOM"]
"""A running game's flag list (a mod adds ``FRA_00`` .. ``FRA_22``)."""


def _flag_capie() -> FakeCapie:
    """Return CAPIE's view of the flag list, own country FRA.

    Returns:
        The view.
    """
    own = [s for s in FLAG_ITEMS if s.startswith("FRA")]
    return FakeCapie(FLAG_ITEMS, own, runtime_catalog.FLAG_PAGE, runtime_catalog.CAT_FLAG)


def open_flag(vm: FlagVM) -> None:
    """Open the own flag picker.

    Args:
        vm: VM.
    """
    vm.temp = {}
    vm.run("rn_fp_open_own")


def run_flag_paging(inp: CatalogInputs) -> int:
    """Open, list, page through and fall back.

    Args:
        inp: Inputs.

    Returns:
        Number of cases.
    """
    vm = inp.vm()
    capie = _flag_capie()
    open_flag(vm)
    assert root(vm)["rn_fpr_mode"] == 0, "a fresh save waits for the first list click"
    click(vm, "rn_fpr_action", capie.action("own"), rn_cat_act=ACT_OWN)
    r = root(vm)
    assert (r["rn_fpr_mode"], r["rn_fpr_all"], r["rn_capie_api"]) == (1, 0, API)
    assert (r["rn_fpr_pg"], r["rn_fpr_pgs"], r["rn_fpr_cn"], r["rn_fpr_pn"]) == (1, 3, 23, 10)
    assert _cells(vm, "rn_fpr") == list(range(10))
    par = r["rn_fpr_par"]
    cases = 3
    for verb, page, on_page in (("next", 2, 10), ("next", 3, 3), ("next", 3, 3), ("prev", 2, 10)):
        click(vm, "rn_fpr_action", capie.action(verb), rn_cat_act=ACT_PAGE)
        assert (r["rn_fpr_pg"], r["rn_fpr_pn"]) == (page, on_page), verb
        assert _cells(vm, "rn_fpr") == list(range(on_page)), verb
        assert r["rn_fpr_par"] != par, "every page load shows the other slot set"
        assert r["rn_fpr_all"] == 0, "a page keeps the filter"
        par = r["rn_fpr_par"]
        cases += 1
    for verb, page in (("last", 3), ("first", 1)):
        click(vm, "rn_fpr_action", capie.action(verb), rn_cat_act=ACT_PAGE)
        assert r["rn_fpr_pg"] == page, verb
        cases += 1
    click(vm, "rn_fpr_action", capie.action("all"), rn_cat_act=ACT_ALL)
    assert (r["rn_fpr_all"], r["rn_fpr_cn"], r["rn_fpr_pgs"]) == (1, len(FLAG_ITEMS), 3)
    # A records value out of range is clamped (pn to the page size, par to 0..1).
    bad = capie.action("first") | {"capie_pn": Decimal(99), "capie_par": Decimal(7)}
    click(vm, "rn_fpr_action", bad, rn_cat_act=ACT_PAGE)
    assert (r["rn_fpr_pn"], r["rn_fpr_par"]) == (10, 1)
    # An empty filter: no cells, page 0 of 0.
    empty = FakeCapie(FLAG_ITEMS, [], runtime_catalog.FLAG_PAGE, runtime_catalog.CAT_FLAG)
    click(vm, "rn_fpr_action", empty.action("own"), rn_cat_act=ACT_OWN)
    assert (r["rn_fpr_mode"], r["rn_fpr_pn"], r["rn_fpr_pgs"], _cells(vm, "rn_fpr")) == (
        1,
        0,
        0,
        [],
    )
    cases += 3
    # Passing sentinels (-1, -4, -5): status "click again", the page stays.
    for code in (-1, -4, -5):
        click(vm, "rn_fpr_action", capie.action("own"), rn_cat_act=ACT_OWN)
        before = dict(r)
        sentinel = {"capie_cap": API, "capie_ver": Decimal(10700), "capie_catalog": Decimal(code)}
        click(vm, "rn_fpr_action", sentinel, rn_cat_act=ACT_PAGE)
        assert root_err(vm) == ERR_RETRY, code
        assert {k: v for k, v in r.items() if k.startswith("rn_fpr")} == {
            k: v for k, v in before.items() if k.startswith("rn_fpr")
        }, code
        cases += 1
    # A page arrow CAPIE cannot serve (no list of this view, e.g. after loading a save with the
    # picker open, CONTRACT 21.7): back to waiting for This country or All, "click again".
    click(vm, "rn_fpr_action", capie.action("own"), rn_cat_act=ACT_OWN)
    lost = {"capie_cap": API, "capie_ver": Decimal(10700), "capie_catalog": Decimal(0)}
    click(vm, "rn_fpr_action", lost, rn_cat_act=ACT_PAGE)
    assert r["rn_fpr_mode"] == 0
    assert root_err(vm) == ERR_RETRY
    assert not _cells(vm, "rn_fpr")
    cases += 1
    return cases + run_flag_fallback(inp)


def run_flag_fallback(inp: CatalogInputs) -> int:
    """Without CAPIE 1.7 the list buttons open the static picker, and later openings do so at once.

    Args:
        inp: Inputs.

    Returns:
        Number of cases.
    """
    cases = 0
    for label, records, err in (
        ("no CAPIE", {}, 0),
        # Without CAPIE nothing strips capie_ temps: a page record alone is not a catalog.
        ("forged page", {"capie_cat": Decimal(1), "capie_pn": Decimal(3)}, 0),
        ("CAPIE 1.6", {"capie_cap": Decimal(8), "capie_ver": Decimal(10600)}, 0),
        (
            "catalog off",
            {"capie_cap": API, "capie_ver": Decimal(10700), "capie_catalog": Decimal(0)},
            ERR_CATALOG_OFF,
        ),
        (
            "view invalid",
            {"capie_cap": API, "capie_ver": Decimal(10700), "capie_catalog": Decimal(-3)},
            ERR_CATALOG_OFF,
        ),
    ):
        for act, view in ((ACT_OWN, 1), (ACT_ALL, 2)):
            vm = inp.vm()
            open_flag(vm)
            click(vm, "rn_fpr_action", records, rn_cat_act=act)
            r = root(vm)
            assert r["rn_fpr_mode"] == MODE_STATIC, label
            assert r["rn_fp_view"] == view, (label, "the static picker in the view asked for")
            assert root_err(vm) == err, label
            assert "rn_capie_seen" in vm.nations["FRA"].flags, label
            open_flag(vm)
            want = 0 if records.get("capie_cap", 0) > 8 else 2  # noqa: PLR2004 - API level 8
            assert r["rn_fpr_mode"] == want, (label, "the next opening")
            cases += 2
    return cases


def run_flag_apply(inp: CatalogInputs) -> int:  # noqa: PLR0915 - one scenario per rule
    """Pick and Apply: the stem and the cosmetic snapshot reach the layer; the rules still decide.

    Args:
        inp: Inputs.

    Returns:
        Number of cases.
    """
    cases = 0
    for slot, cosmetic in ((0, ""), (9, "FRA_PEOPLES"), (4, None)):
        vm = inp.vm()
        capie = _flag_capie()
        open_flag(vm)
        click(vm, "rn_fpr_action", capie.action("own"), rn_cat_act=ACT_OWN)
        click(vm, "rn_fpr_action", capie.action("next"), rn_cat_act=ACT_PAGE)
        records = capie.pick(slot, cosmetic=cosmetic)
        click(vm, "rn_fpr_pick", records)
        r = root(vm)
        stem = capie.shown[10 + slot]
        assert r["rn_fpr_sel"] == 1
        assert decode(vm.nations["FRA"].arrays["rn_fpr_s"], r["rn_fpr_len"]) == stem
        assert r["rn_fpr_ppar"] == records["capie_ppar"]
        vm.temp = {}
        vm.run("rn_fpr_apply")
        assert root_err(vm) == 0, (slot, cosmetic)
        fra = vm.nations["FRA"]
        assert decode(fra.arrays["capie_cf_s"], fra.vars["capie_cf_len"]) == stem
        assert (fra.vars["capie_cf_ver"], fra.vars["capie_cf_rev"]) == (1, 1)
        assert "rn_cf_idx" not in fra.vars, "no catalog index is stored"
        if cosmetic is None:
            assert "capie_cf_cos_len" not in fra.vars, "no snapshot when CAPIE could not pack it"
        elif cosmetic == "":
            assert fra.vars["capie_cf_cos_len"] == 0
        else:
            assert decode(fra.arrays["capie_cf_cos"], fra.vars["capie_cf_cos_len"]) == cosmetic
        assert fra.vars["rn_ip_cd_flag_until"] > 0, "the flag cooldown starts"
        assert "rn_fpr_mode" not in r, "the picker closes"
        assert "rn_fp_open_own" not in fra.flags, "the picker closes"
        cases += 1
    # The rules: "All" needs the rule "every flag"; cooldown; host switch; no pick.
    for label, setup, want in (
        ("all, own rule", lambda vm: vm.rules.update(rn_flag_pool="RN_FLAG_POOL_OWN"), ERR["pool"]),
        (
            "cooldown",
            lambda vm: root(vm).update(rn_ip_cd_flag_until=Decimal(10**9)),
            ERR["cooldown"],
        ),
        ("switch", lambda vm: vm.rules.update(rn_feature_flag="RN_FEATURE_FLAG_OFF"), ERR["off"]),
    ):
        vm = inp.vm()
        capie = _flag_capie()
        open_flag(vm)
        click(vm, "rn_fpr_action", capie.action("all"), rn_cat_act=ACT_ALL)
        click(vm, "rn_fpr_pick", capie.pick(2))
        setup(vm)
        vm.temp = {}
        vm.run("rn_fpr_apply")
        assert root_err(vm) == want, label
        assert "capie_cf_ver" not in vm.nations["FRA"].vars, label
        cases += 1
    vm = inp.vm()
    open_flag(vm)
    vm.temp = {}
    vm.run("rn_fpr_apply")
    assert root_err(vm) == ERR_RETRY, "Apply without a pick"
    # A bad pick: another format, a length out of range, no catalog. Nothing is selected.
    for label, change in (
        ("format 2", {"capie_sel_fmt": Decimal(2)}),
        ("length 0", {"capie_sel_len": Decimal(0)}),
        ("length 64", {"capie_sel_len": Decimal(64)}),
        ("portrait records", {"capie_cat": Decimal(2)}),
        ("catalog off", {"capie_catalog": Decimal(0)}),
    ):
        vm = inp.vm()
        capie = _flag_capie()
        open_flag(vm)
        click(vm, "rn_fpr_action", capie.action("own"), rn_cat_act=ACT_OWN)
        click(vm, "rn_fpr_pick", capie.pick(1) | change)
        assert "rn_fpr_sel" not in root(vm), label
        assert root_err(vm) == ERR_RETRY, label
        cases += 1
    # The subject picker of a country the player may not change: rights.
    vm = inp.vm()
    capie = _flag_capie()
    vm.temp = {}
    vm.scoped("POL", lambda: vm.run("rn_fp_open_sub"))
    click(vm, "rn_fpr_action", capie.action("own"), rn_cat_act=ACT_OWN)
    click(vm, "rn_fpr_pick", capie.pick(0))
    vm.nations["POL"].overlord = None
    vm.temp = {}
    vm.run("rn_fpr_apply")
    assert root_err(vm) == ERR["rights"]
    return cases + 2


# ----------------------------------------------------------------------------- portraits


PORTRAIT_ITEMS = [
    "GFX_portrait_FRA_leon_blum",
    "gfx/leaders/FRA/Portrait_FRA_Generic_1.png",
    "gfx/leaders/FRA/Portrait_FRA_Charles-de_Gaulle's.dds",
    "GFX_Portrait_FRA_kx_" + "x" * 106,
    "GFX_portrait_GER_adolf_hitler",
    "gfx/leaders/ABK/Portrait_ABK_Generic.png",
]
"""A running game's portraits: sprites, KaiserreduX-style paths, a 126-character name."""


def _portrait_capie() -> FakeCapie:
    """Return CAPIE's view of the portrait list, own country FRA.

    Returns:
        The view.
    """
    own = [n for n in PORTRAIT_ITEMS if "_FRA_" in n or "/FRA/" in n]
    return FakeCapie(
        PORTRAIT_ITEMS, own, runtime_catalog.PORTRAIT_PAGE, runtime_catalog.CAT_PORTRAIT
    )


def open_portrait(vm: FlagVM) -> None:
    """Open the own portrait picker.

    Args:
        vm: VM.
    """
    vm.temp = {}
    vm.run("rn_pp_open_own")


def _depose(vm: FlagVM) -> None:
    """Make the pinned leader of FRA no longer its leader.

    Args:
        vm: VM.
    """
    vm.nations["c_FRA"].leader = False


def run_portrait_flows(inp: CatalogInputs) -> int:  # noqa: PLR0915 - one scenario per step
    """List, pick and Apply portraits: CONTRACT 18 format 2 on the ruling leader.

    Args:
        inp: Inputs.

    Returns:
        Number of cases.
    """
    cases = 0
    assert len(PORTRAIT_ITEMS[3]) == runtime_catalog.MAX_NAME_LEN
    for slot in range(4):
        vm = inp.vm()
        capie = _portrait_capie()
        open_portrait(vm)
        assert root(vm)["rn_ppr_mode"] == 0
        click(vm, "rn_ppr_action", capie.action("own"), rn_cat_act=ACT_OWN)
        r = root(vm)
        assert (r["rn_ppr_mode"], r["rn_ppr_pn"], _cells(vm, "rn_ppr")) == (1, 4, [0, 1, 2, 3])
        records = capie.pick(slot)
        click(vm, "rn_ppr_pick", records)
        name = capie.shown[slot]
        arrays = vm.nations["FRA"].arrays
        assert unpack_b(arrays["rn_ppr_s"], r["rn_ppr_len"]) == name
        vm.temp = {}
        vm.run("rn_ppr_apply")
        assert root_err(vm) == 0, name
        leader = vm.nations["c_FRA"]
        fits = "/" not in name and len(name) + len("_small") <= runtime_catalog.MAX_NAME_LEN
        small = f"{name}_small" if fits else name
        assert leader.vars["capie_pt_ver"] == FORMAT_2, "format 2"
        assert unpack_b(leader.arrays["capie_pt_s"], leader.vars["capie_pt_len"]) == name
        assert unpack_b(leader.arrays["capie_pt_ss"], leader.vars["capie_pt_slen"]) == small
        assert "rn_pt_idx" not in leader.vars, "no catalog index is stored"
        assert vm.nations["FRA"].vars["capie_pt_rev"] == 1, "committed on the country"
        cases += 1
    # No small name sent: the game's small portrait stays (CONTRACT 18.2).
    vm = inp.vm()
    capie = _portrait_capie()
    open_portrait(vm)
    click(vm, "rn_ppr_action", capie.action("own"), rn_cat_act=ACT_OWN)
    click(vm, "rn_ppr_pick", capie.pick(0) | {"capie_sml_len": Decimal(0)})
    vm.temp = {}
    vm.run("rn_ppr_apply")
    leader = vm.nations["c_FRA"]
    assert "capie_pt_slen" not in leader.vars
    assert not leader.arrays.get("capie_pt_ss")
    cases += 1
    # Rules and rights: an "All" pick under the own-only rule, a new leader, a flag record.
    for label, verb, setup, want in (
        (
            "all, own rule",
            "all",
            lambda vm: vm.rules.update(rn_portrait_pool="RN_PORTRAIT_POOL_OWN"),
            ERR["pool"],
        ),
        ("new leader", "own", _depose, ERR["leader"]),
    ):
        vm = inp.vm()
        capie = _portrait_capie()
        open_portrait(vm)
        click(
            vm,
            "rn_ppr_action",
            capie.action(verb),
            rn_cat_act=ACT_OWN if verb == "own" else ACT_ALL,
        )
        click(vm, "rn_ppr_pick", capie.pick(1))
        setup(vm)
        vm.temp = {}
        vm.run("rn_ppr_apply")
        assert root_err(vm) == want, label
        assert "capie_pt_ver" not in vm.nations["c_FRA"].vars, label
        cases += 1
    for label, change in (
        ("flag format", {"capie_sel_fmt": Decimal(1)}),
        ("length 127", {"capie_sel_len": Decimal(127)}),
        ("flag records", {"capie_cat": Decimal(1)}),
    ):
        vm = inp.vm()
        capie = _portrait_capie()
        open_portrait(vm)
        click(vm, "rn_ppr_action", capie.action("own"), rn_cat_act=ACT_OWN)
        click(vm, "rn_ppr_pick", capie.pick(0) | change)
        assert "rn_ppr_sel" not in root(vm), label
        assert root_err(vm) == ERR_RETRY, label
        cases += 1
    # Without CAPIE 1.7: the static picker.
    vm = inp.vm()
    open_portrait(vm)
    click(vm, "rn_ppr_action", {}, rn_cat_act=ACT_OWN)
    assert (root(vm)["rn_ppr_mode"], root(vm)["rn_pp_view"]) == (2, 1)
    return cases + 1


# ----------------------------------------------------------------------------- cities


def _city_vm(inp: CatalogInputs) -> FlagVM:
    """Return a VM with a state of the player (``S_1``) and one of ``ITA`` (``S_2``).

    ``rn_set_tab`` is a stub that runs only ``rn_select_state``, and ``rn_refresh_lists`` is
    empty (the VM has no owned-state or character lists).

    Args:
        inp: Inputs.

    Returns:
        The VM.
    """
    effects = dict(inp.effects)
    effects["rn_refresh_lists"] = []
    effects["rn_set_tab"] = [
        ("set_variable", "=", [("rn_tab", "=", "rn_newtab")]),
        ("rn_select_state", "=", "yes"),
    ]
    vm = inp.vm(effects)
    vm.nation("S_1", owner="FRA")
    vm.nation("S_2", owner="ITA")
    return vm


def _vp_records(state: int, provinces: list[tuple[int, int]]) -> dict[str, Decimal]:
    """Return the records of a vp click (spec 5.3, CAPIE's order: value, then id).

    Args:
        state: State id.
        provinces: ``(province id, VP value)``.

    Returns:
        Records.
    """
    rows = sorted(provinces, key=lambda p: (-p[1], p[0]))[:32]
    out = {
        "capie_cap": API,
        "capie_ver": Decimal(10700),
        "capie_catalog": Decimal(1),
        "capie_cat": Decimal(runtime_catalog.CAT_VP),
        "capie_cn": Decimal(len(rows)),
        "capie_st": Decimal(state),
    }
    for k, (pid, value) in enumerate(rows):
        out[f"capie_vp_{k}"] = Decimal(pid)
        out[f"capie_vpv_{k}"] = Decimal(value)
    return out


def run_city_flows(inp: CatalogInputs) -> int:
    """A Cities click loads the running game's VPs; the rows keep them and their names.

    Args:
        inp: Inputs.

    Returns:
        Number of cases.
    """
    cases = 0
    provinces = [(13671, 5), (10472, 30), (900, 1), (901, 1), (11, 3), (12, 3), (13, 2)]
    for src in (1, 2):
        vm = _city_vm(inp)
        vm.scoped(
            "S_1",
            lambda vm=vm, src=src: click(
                vm, "rn_vp_rt_load", _vp_records(1000, provinces), rn_vp_src=src
            ),
        )
        r = root(vm)
        assert (r["rn_vp_rt"], r["rn_sel_state_id"], r["rn_vp_cnt"], r["rn_vp_rt_n"]) == (
            src,
            1000,
            5,
            7,
        )
        assert [r[f"rn_vp_{k}"] for k in range(5)] == [10472, 13671, 11, 12, 13]
        assert r["rn_tab"] == TAB_CITIES
        assert r["rn_cities_na"] == 0
        assert vm.nations["FRA"].arrays["rn_sel_state_arr"] == [Ref("S_1")]
        assert ("rn_open" in vm.nations["FRA"].flags) == (src == 1), "the panel opens the window"
        # A later tab switch keeps the click's VPs (no command carries them again).
        vm.temp = {"rn_newtab": Decimal(4)}
        vm.run("rn_set_tab")
        assert (r["rn_vp_rt"], r["rn_vp_0"]) == (src, 10472)
        # A city renamed in this list: the name goes to ROOT's row buffer, not to the state.
        vm.nations["FRA"].arrays["rn_buf"] = [Decimal(1), Decimal(2)]
        r["rn_len"] = Decimal(2)
        r["rn_tslot"] = Decimal(1)
        vm.scoped("S_1", lambda vm=vm: vm.run("rn_vp_store_name"))
        assert vm.nations["FRA"].arrays["rn_vpc_1"] == [Decimal(1), Decimal(2)]
        assert r["rn_vpc_1_len"] == len("ab")
        assert "rn_vpn_1" not in vm.nations["S_1"].arrays
        vm.scoped("S_1", lambda vm=vm: vm.run("rn_vp_forget_name"))
        assert r["rn_vpc_1_len"] == 0
        assert not vm.nations["FRA"].arrays.get("rn_vpc_1")
        cases += 4
    # Without the records (no CAPIE 1.7): the generated table, as before (rn_vp_rt 0).
    vm = _city_vm(inp)
    vm.nations["S_1"].state_id = 1
    vm.scoped("S_1", lambda: click(vm, "rn_vp_rt_load", {}, rn_vp_src=2))
    assert root(vm)["rn_vp_rt"] == 0
    assert root(vm)["rn_capie_api"] == 0
    assert "rn_capie_seen" in vm.nations["FRA"].flags
    # A state of another country: nothing.
    vm = _city_vm(inp)
    vm.scoped("S_2", lambda: click(vm, "rn_vp_rt_load", _vp_records(2, provinces), rn_vp_src=2))
    assert "rn_sel_state" not in root(vm)
    assert "rn_vp_rt" not in root(vm)
    # Opening the window again starts from the generated table.
    vm = _city_vm(inp)
    vm.scoped("S_1", lambda: click(vm, "rn_vp_rt_load", _vp_records(1000, provinces), rn_vp_src=1))
    root(vm)["rn_tab"] = Decimal(1)
    vm.temp = {}
    vm.run("rn_open_main")
    assert root(vm)["rn_vp_rt"] == 0
    return cases + 3


# ----------------------------------------------------------------------------- mutations


def _without(effects: dict[str, Any], name: str, test: Any) -> dict[str, Any]:  # noqa: ANN401 - predicate
    """Return effects with every node of ``name`` that matches ``test`` removed (one level deep).

    Args:
        effects: Effects.
        name: Effect to mutate.
        test: Predicate over a node.

    Returns:
        A mutated copy.
    """
    out = copy.deepcopy(effects)

    def strip(nodes: list[Any]) -> list[Any]:
        """Remove matching nodes, also inside if/limit blocks.

        Args:
            nodes: Nodes.

        Returns:
            The nodes without matches.
        """
        kept = []
        for node in nodes:
            if test(node):
                continue
            key, op, value = node
            kept.append((key, op, strip(value)) if isinstance(value, list) else node)
        return kept

    out[name] = strip(out[name])
    return out


def run_catalog_mutations(inp: CatalogInputs) -> int:
    """Each mutation of the runtime effects must make a case fail.

    Args:
        inp: Inputs.

    Returns:
        Number of mutations rejected.

    Raises:
        AssertionError: A mutation passed every case.
    """
    mutations = {
        "no catalog check": _without(
            inp.effects, "rn_fpr_action", lambda n: n == ("rn_cat_records_ok", "=", "yes")
        ),
        "no format check": _without(
            inp.effects,
            "rn_fpr_pick",
            lambda n: n[0] == "check_variable" and "capie_sel_fmt" in str(n),
        ),
        "no rule check": _without(
            inp.effects, "rn_fpr_apply", lambda n: n[0] == "if" and "RN_FLAG_POOL_ALL" in str(n)
        ),
        "no rights": _without(
            inp.effects, "rn_ppr_apply", lambda n: n == ("rn_pp_rights", "=", "yes")
        ),
        "format 1 portrait": {
            **inp.effects,
            "rn_character_portrait_carrier_set_named": [
                n
                if n[0] != "set_variable" or "capie_pt_ver" not in str(n)
                else ("set_variable", "=", [("capie_pt_ver", "=", "1")])
                for n in inp.effects["rn_character_portrait_carrier_set_named"]
            ],
        },
        "no snapshot": _without(
            inp.effects, "rn_country_flag_carrier_set_named", lambda n: n[0] == "if"
        ),
        "runtime cities dropped": _without(
            inp.effects, "rn_select_state", lambda n: n[0] == "if" and "rn_vp_rt" in str(n[2][0])
        ),
    }
    rejected = 0
    for label, effects in mutations.items():
        mutated = copy.copy(inp)
        mutated.effects = effects
        try:
            run_flag_paging(mutated)
            run_flag_apply(mutated)
            run_portrait_flows(mutated)
            run_city_flows(mutated)
        except (AssertionError, KeyError):
            rejected += 1
            continue
        msg = f"mutation not caught: {label}"
        raise AssertionError(msg)
    return rejected


def run_catalog_cases() -> dict[str, int]:
    """Run every runtime catalog case.

    Returns:
        Case counts by group.
    """
    inp = CatalogInputs()
    return {
        "catalog_paging_cases": run_flag_paging(inp),
        "catalog_flag_apply_cases": run_flag_apply(inp),
        "catalog_portrait_cases": run_portrait_flows(inp),
        "catalog_city_cases": run_city_flows(inp),
        "catalog_mutations_rejected": run_catalog_mutations(inp),
    }
