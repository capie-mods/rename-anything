"""Tests of the runtime catalogs (CAPIE API level 9): names, limits, sprites, keys and windows.

The names follow CAPIE's exact grammar (``plugin/capie/src/features/catalog/catalog_names.hpp``,
CONTRACT section 21, spec 4.1, 4.5 and 5.1); the limits are spec 3.3.
"""

from __future__ import annotations

import re

from modgen.common import LANGS, MOD
from modgen.features import catalog_views, flag_picker, portrait_picker, runtime_catalog
from modgen.features.catalog_views import VIEWS

ID = re.compile(r"[a-z0-9]{1,12}")
"""A mod or view id."""

ACTIONS = (
    "flag",
    "flagown",
    "portrait",
    "portraitown",
    "vp",
    "first",
    "prev",
    "next",
    "last",
    "pick",
)
"""Every action of the grammar."""

MAX_MODEL = 40
"""Longest model name (catalog_names.hpp ``max_model_name``)."""

MAX_SELECTOR = 59
"""Longest selector (catalog_names.hpp ``max_selector``)."""

MAX_SLOTS = 48
"""Most slot sprites per set (spec 3.3)."""

MAX_SPRITE = 45
"""Longest slot sprite name (spec 4.1)."""


def test_names_follow_the_capie_grammar() -> None:
    """Ids, models, selectors, sprites and keys parse as CAPIE parses them."""
    for view in VIEWS:
        assert ID.fullmatch(view.mod), view
        assert ID.fullmatch(view.view), view
        assert view.model == f"capie_v1_cat__{view.mod}__{view.view}"
        assert len(view.model) <= MAX_MODEL
        for verb in ACTIONS:
            assert len(view.action(verb) + "_click") <= MAX_SELECTOR
        assert view.key("COUNT") == f"CAPIE_V1_T__{view.mod.upper()}__{view.view.upper()}__COUNT"
        for s in catalog_views.SETS:
            for k in range(view.slots):
                name = view.sprite(s, k)
                assert re.fullmatch(r"GFX_capie_v1_s__[a-z0-9]+__[a-z0-9]+__[01]_\d{1,2}", name)
                assert len(name) <= MAX_SPRITE
            assert len(view.preview(s)) <= MAX_SPRITE


def test_view_limits() -> None:
    """At most 16 views, 4 per mod id; picker pages of 1..48 slots; vp views have no sprites."""
    assert len(VIEWS) <= 16  # noqa: PLR2004 - spec 3.3
    per_mod: dict[str, int] = {}
    for view in VIEWS:
        per_mod[view.mod] = per_mod.get(view.mod, 0) + 1
        if view.catalog == "vp":
            assert view.slots == 0
        else:
            assert 1 <= view.slots <= MAX_SLOTS
    assert max(per_mod.values()) <= 4  # noqa: PLR2004 - spec 3.3
    assert len({v.model for v in VIEWS}) == len(VIEWS)
    # The flag and portrait mod id does not reach the editors' id space (CAPIE counts both).
    assert {v.mod for v in VIEWS}.isdisjoint({"rnpt", "rncc"})


def test_page_sizes_are_the_static_grids() -> None:
    """A runtime page fills exactly the static picker's grid."""
    assert catalog_views.FLAG_PAGE == flag_picker.GRID_COLUMNS * flag_picker.GRID_ROWS
    assert catalog_views.PORTRAIT_PAGE == portrait_picker.PAGE


def test_slot_sprites_and_placeholders() -> None:
    """Both sets and both previews of every picker view, on a placeholder of the mod."""
    gfx = runtime_catalog.gfx()
    files = runtime_catalog.textures()
    for view in VIEWS:
        if not view.slots:
            assert f"__{view.view}__" not in gfx
            continue
        sprites = runtime_catalog.sprites(view)
        assert len(sprites) == 2 * view.slots + 2
        for name, texture in sprites:
            assert f'name = "{name}" texturefile = "{texture}"' in gfx
            assert texture.rsplit("/", 1)[1] in files
            assert (MOD / texture).is_file(), texture
    assert "noOfFrames" not in gfx, "one frame (spec 4.1)"


def test_every_key_has_a_fallback_in_every_language() -> None:
    """The keys CAPIE answers are defined empty, so the game shows nothing without CAPIE."""
    for lang in LANGS:
        text = runtime_catalog.keys_loc(lang)
        assert text.startswith(f"l_{lang}:\n")
        for view in VIEWS:
            for key in view.text_keys():
                assert f' {key}: ""\n' in text


def test_scripted_loc_reads_the_keys() -> None:
    """Every picker label goes through a wrapper (spec 4.5: a wrapper is re-evaluated)."""
    text = runtime_catalog.scripted_loc()
    for view in VIEWS:
        if not view.slots:
            continue
        for suffix in ("SEL", "PAGE", "COUNT"):
            assert f"localization_key = {view.key(suffix)}" in text
        for k in range(view.slots):
            trigger = f"check_variable = {{ {catalog_views.SLOT_VALUE} = {k} }}"
            assert f"{trigger} }} localization_key = {view.key(k)}" in text


def test_picker_windows_carry_every_action() -> None:
    """Each runtime picker has its actions as buttons and effects, the pick in a slot entry."""
    gui = runtime_catalog.gui()
    sgui = runtime_catalog.scripted_guis()
    for p in runtime_catalog.PICKERS:
        own, every = ("flagown", "flag") if p.kind == "flag" else ("portraitown", "portrait")
        for verb in (own, every, "first", "prev", "next", "last", "pick"):
            assert f'name = "{p.view.action(verb)}"' in gui, (p.view, verb)
            assert f"{p.view.action(verb)}_click = {{" in sgui, (p.view, verb)
        entry = gui[gui.index(f'name = "{p.prefix}_cell_{p.view.view}"') :]
        entry = entry[: entry.index("\n\t}\n")]
        assert f'name = "{p.view.action("pick")}"' in entry
        assert f'spriteType = "{p.view.sprite(0, 0)}"' in entry
        block = sgui[sgui.index(f"\t{p.view.model} = {{") :]
        block = block[: block.index("\n\t}\n")]
        assert f"value = {catalog_views.SLOT_VALUE}" in block
        assert f'entry_container = "{p.prefix}_cell_{p.view.view}"' in block
        assert f"[?ROOT.{p.prefix}_par|0]_[?{catalog_views.SLOT_VALUE}|0]" in block
        assert f"{p.view.preview(0)[:-1]}[?ROOT.{p.prefix}_ppar|0]" in block
        # The click sends a name; the slot never reaches an effect as data.
        assert "rn_fpr_sel = capie_v1_slot" not in block
        assert "temp_var:capie_v1_slot" not in block


def test_runtime_and_static_windows_exclude_each_other() -> None:
    """The static editor shows only in mode 2, the runtime window in every other mode."""
    runtime = runtime_catalog.scripted_guis()
    static = flag_picker.scripted_guis((1,)) + portrait_picker.scripted_guis(
        portrait_picker.Layout((1,), {1: "always = yes"}, ("",))
    )
    for p in runtime_catalog.PICKERS:
        mode = f"{p.prefix}_mode"
        block = runtime[runtime.index(f"\t{p.view.model} = {{") :]
        visible = block[block.index("visible = {") : block.index("\n", block.index("visible = {"))]
        assert f"NOT = {{ check_variable = {{ {mode} = 2 }} }}" in visible
        ed = runtime_catalog.static_picker(p)
        sblock = static[static.index(f"\t{ed.key} = {{") :]
        svisible = sblock[
            sblock.index("visible = {") : sblock.index("\n", sblock.index("visible = {"))
        ]
        assert f"ROOT = {{ check_variable = {{ {mode} = 2 }} }}" in svisible
        assert ed.parent in block
        assert ed.context in block


def test_pager_stays_inside_and_clear_of_the_buttons() -> None:
    """The pager ends inside the window; the first-page pair starts after the All button."""
    for p in runtime_catalog.PICKERS:
        g = runtime_catalog.geometry(p)
        width = flag_picker.WIDTH if p.kind == "flag" else runtime_catalog.static_picker(p).width  # type: ignore[union-attr]
        left = g.pager_x - runtime_catalog.ARROW - runtime_catalog.DOUBLE
        assert g.pager_x + runtime_catalog.PAGER_W <= width, p.view
        if p.kind == "flag":
            assert left >= g.nav[0] + runtime_catalog.NAV_W + 94, p.view
        else:
            assert g.pager_y + runtime_catalog.ARROW <= g.nav[1], p.view


def test_record_copies_cover_the_longest_names() -> None:
    """21 elements of a stem or a cosmetic tag, 42 of a sprite name or path (spec 5.3)."""
    text = runtime_catalog.records_effects()
    assert "temp_var:capie_sel_20 }" in text
    assert "temp_var:capie_sel_21 }" not in text.split("rn_ppr_take_sel")[0]
    assert "temp_var:capie_cos_20 }" in text
    assert "temp_var:capie_cos_21 }" not in text
    assert "temp_var:capie_sel_41 }" in text
    assert "temp_var:capie_sml_41 }" in text
    assert "temp_var:capie_sel_42 }" not in text
    assert "temp_var:capie_vp_4 }" in text
    assert "temp_var:capie_vp_5 }" not in text


def test_hand_written_effects_use_the_contract_codes() -> None:
    """The rules check the catalog codes and formats this module names."""
    source = (
        MOD.parent
        / "tools"
        / "inline_editor"
        / "common"
        / "scripted_effects"
        / "rn_runtime_catalog.txt"
    ).read_text(encoding="utf-8")
    for cat in (runtime_catalog.CAT_FLAG, runtime_catalog.CAT_PORTRAIT, runtime_catalog.CAT_VP):
        assert f"check_variable = {{ temp_var:capie_cat = {cat} }}" in source
    for fmt in (runtime_catalog.FMT_FLAG, runtime_catalog.FMT_PATH):
        assert f"check_variable = {{ temp_var:capie_sel_fmt = {fmt} }}" in source
    assert f"capie_sel_len < {runtime_catalog.MAX_FLAG_LEN + 1} }}" in source
    assert f"capie_sel_len < {runtime_catalog.MAX_NAME_LEN + 1} }}" in source
