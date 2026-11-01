"""Runtime catalogs (CAPIE API level 9, CAPIE 1.7): flags, portraits and cities of the running game.

The static catalogs (:mod:`flags`, :mod:`portraits`, the state table) are generated from the base
game. With CAPIE 1.7 the pickers browse what the running game has instead, whatever mods are
loaded, with no file generated per mod. Design: CAPIE
``docs/contributing/api9-runtime-catalogs-spec.md``
section 11 and the CONTRACT section 21 (API level 9) with the section 18 amendment (portrait
format 2). Every CAPIE name comes from :mod:`modgen.features.catalog_views`, so a contract change
is one edit there.

How a view works (spec sections 2, 4 and 5):

* a *catalog view* is a scripted GUI named ``capie_v1_cat__<mod>__<view>``; its buttons
  ``capie_v1_cat__<mod>__<view>__<action>`` are the actions (``flagown``, ``flag``,
  ``portraitown``, ``portrait``, ``vp``, ``first``, ``prev``, ``next``, ``last``, ``pick``);
* the mod declares two sets of slot sprites per view (``GFX_capie_v1_s__<mod>__<view>__<set>_<k>``)
  and a preview per set (``__p<set>``), all pointing at a placeholder of the mod; CAPIE re-points
  the hidden set to the page's textures and the click's records tell the script which set to
  show (``capie_par``, ``capie_ppar``);
* CAPIE answers the text keys ``CAPIE_V1_T__<MOD>__<VIEW>__<k>``, ``__SEL``, ``__PAGE`` and
  ``__COUNT``; the mod reads them through scripted localisation and defines them empty as the
  fallback;
* a pick sends the item's NAME (a flag stem, a sprite name or a texture path) in the click's
  records, never an index; the script stores that name, so a save or a multiplayer game holds
  the same value everywhere (spec section 10).

What this module writes:

* the slot sprites and their transparent placeholders;
* the runtime flag and portrait windows (one catalog view per picker: own country in the
  politics view, another country in its diplomacy view). A runtime window is shown *instead of*
  the static editor (``rn_fpr_mode`` / ``rn_ppr_mode`` on the player: 0 waiting for the first
  list click, 1 runtime list, 2 the static picker), so two sibling windows never overlap;
* the record copies (``rn_fpr_take_*``, ``rn_ppr_take_*``, ``rn_vp_take``): a record cannot be
  read by a computed name, so each element is copied by its own line;
* the scripted localisation wrappers of the keys CAPIE answers, and the keys' empty fallback.

The rules (rights, cooldown, game rules, the carriers) are hand-written in
``tools/inline_editor/common/scripted_effects/rn_runtime_catalog.txt``.
"""

from __future__ import annotations

from dataclasses import dataclass

from modgen.common import GEN_HEADER, LANGS, VP_SLOTS
from modgen.features import flag_picker, portrait_picker
from modgen.features.catalog_views import (
    FLAG_OWN,
    FLAG_PAGE,
    FLAG_SUB,
    PORTRAIT_OWN,
    PORTRAIT_PAGE,
    PORTRAIT_SUB,
    SETS,
    SLOT_VALUE,
    VIEWS,
    View,
)
from modgen.features.picker_common import button, captioned, gridbox, icon, text
from modgen.features.textures import TEXTURE_DIR, tga, transparent_px

MAX_FLAG_LEN = 63
"""Longest flag stem (17.3 packing, ``capie_sel_fmt = 1``)."""

MAX_NAME_LEN = 126
"""Longest sprite name or path (packing B, ``capie_sel_fmt = 2``)."""

MAX_COSMETIC_LEN = 63
"""Longest cosmetic tag snapshot (``capie_cos_*``, 17.3 packing)."""

CHARS_PER_ELEMENT = 3
"""Characters per packed element in both packings."""

CAT_FLAG = 1
"""``capie_cat`` of the flag catalog."""

CAT_PORTRAIT = 2
"""``capie_cat`` of the portrait catalog."""

CAT_VP = 3
"""``capie_cat`` of the state/VP view."""

FMT_FLAG = 1
"""``capie_sel_fmt`` of a flag stem (17.3 packing)."""

FMT_PATH = 2
"""``capie_sel_fmt`` of a sprite name or path (packing B)."""

MAX_VP_RECORDS = 32
"""``capie_vp_0`` .. ``capie_vp_31``; the Cities tab shows the first :data:`VP_SLOTS`."""


if (FLAG_PAGE, PORTRAIT_PAGE) != (
    flag_picker.GRID_COLUMNS * flag_picker.GRID_ROWS,
    portrait_picker.PAGE,
):  # pragma: no cover - a layout change must change the views' page sizes too
    msg = "runtime page sizes differ from the static grids"
    raise ValueError(msg)

GFX_FILE = "interface/rn_runtime_catalog.gfx"
"""Slot sprites, relative to ``mod/``."""

GUI_FILE = "interface/rn_runtime_catalog.gui"
"""Runtime picker windows, relative to ``mod/``."""

SCRIPTED_GUI_FILE = "common/scripted_guis/rn_runtime_catalog.txt"
"""Runtime picker scripted GUIs, relative to ``mod/``."""

RECORDS_FILE = "common/scripted_effects/rn_runtime_catalog_records.txt"
"""Record copies, relative to ``mod/``."""

SCRIPTED_LOC_FILE = "common/scripted_localisation/rn_runtime_catalog_keys.txt"
"""Wrappers of the keys CAPIE answers, relative to ``mod/``."""

PLACEHOLDERS = {
    "flag_medium": ("rn_cat_flag_medium.tga", (41, 26)),
    "flag_large": ("rn_cat_flag_large.tga", (82, 52)),
    "portrait": ("rn_cat_portrait.tga", (156, 210)),
}
"""Transparent placeholders: what a slot shows before CAPIE fills it (sizes of the real images)."""


def keys_loc_file(lang: str) -> str:
    """Return the path of the key fallback file of one language.

    Args:
        lang: Game language.

    Returns:
        Path relative to ``mod/``.
    """
    return f"localisation/{lang}/rn_runtime_catalog_keys_l_{lang}.yml"


def _placeholder(view: View, *, preview: bool) -> str:
    """Return the placeholder texture of a slot or preview sprite.

    Args:
        view: A flag or portrait view.
        preview: The preview sprite (the large flag) instead of a grid slot.

    Returns:
        Texture path.
    """
    flag = "flag_large" if preview else "flag_medium"
    name = "portrait" if view.catalog == "portrait" else flag
    return f"{TEXTURE_DIR}/{PLACEHOLDERS[name][0]}"


def sprites(view: View) -> list[tuple[str, str]]:
    """Return the slot sprites of a view with their placeholder textures.

    Args:
        view: A flag or portrait view.

    Returns:
        ``(sprite, texture)``: set 0 slots, set 1 slots, then the two previews (spec 4.1).
    """
    out = [
        (view.sprite(s, k), _placeholder(view, preview=False))
        for s in SETS
        for k in range(view.slots)
    ]
    out += [(view.preview(s), _placeholder(view, preview=True)) for s in SETS]
    return out


def gfx() -> str:
    """Return the sprite file of every picker view.

    Returns:
        Contents of :data:`GFX_FILE`.
    """
    body = "".join(
        f'\tspriteType = {{ name = "{name}" texturefile = "{texture}" }}\n'
        for view in VIEWS
        if view.slots
        for name, texture in sprites(view)
    )
    return (
        GEN_HEADER
        + "# Slot sprites of the runtime catalogs (CAPIE API level 9, spec 4.1). CAPIE points the\n"
        "# hidden set at the page's textures; without CAPIE they show the transparent\n"
        "# placeholder.\n"
        "spriteTypes = {\n" + body + "}\n"
    )


def textures() -> dict[str, bytes]:
    """Return the transparent placeholder textures.

    Returns:
        File name (in :data:`~modgen.features.textures.TEXTURE_DIR`) to TGA bytes.
    """
    return {file: tga(w, h, transparent_px) for file, (w, h) in PLACEHOLDERS.values()}


# ----------------------------------------------------------------------------- record copies


def _copy_elements(record: str, array: str, count: int) -> str:
    """Return the lines that copy a packed name from its records into an array.

    Element ``k`` exists when the length is above ``3 * k`` (``^num`` = ceil(length / 3)).

    Args:
        record: Record prefix (``capie_sel``, ``capie_sml`` or ``capie_cos``).
        array: Destination array in the current scope.
        count: Number of element records (``capie_<x>_0`` .. ``capie_<x>_<count - 1>``).

    Returns:
        Effect lines (one tab of indentation).
    """
    return "".join(
        f"\tif = {{ limit = {{ check_variable = {{ temp_var:{record}_len > "
        f"{CHARS_PER_ELEMENT * k} }} }} add_to_array = {{ {array} = temp_var:{record}_{k} }} }}\n"
        for k in range(count)
    )


def _elements(length: int) -> int:
    """Return the number of packed elements of a name length.

    Args:
        length: Characters.

    Returns:
        ceil(length / 3).
    """
    return -(-length // CHARS_PER_ELEMENT)


def _take_page(prefix: str, page: int) -> str:
    """Return ``<prefix>_take_page``: the paging records of a click, and the grid cells.

    Args:
        prefix: ``rn_fpr`` or ``rn_ppr``.
        page: Slots of the view.

    Returns:
        The effect.
    """
    cells = "".join(
        f"\tif = {{ limit = {{ check_variable = {{ {prefix}_pn > {k} }} }} "
        f"add_to_array = {{ {prefix}_cells = {k} }} }}\n"
        for k in range(page)
    )
    return (
        f"# ROOT scope. Paging records of a list click (spec 5.3) and the grid cells 0 .. pn - 1\n"
        f"# ({SLOT_VALUE} of each cell). Nothing here is an index into a catalog.\n"
        f"{prefix}_take_page = {{\n"
        f"\tset_variable = {{ {prefix}_par = temp_var:capie_par }}\n"
        f"\tset_variable = {{ {prefix}_pg = temp_var:capie_pg }}\n"
        f"\tset_variable = {{ {prefix}_pgs = temp_var:capie_pgs }}\n"
        f"\tset_variable = {{ {prefix}_cn = temp_var:capie_cn }}\n"
        f"\tset_variable = {{ {prefix}_pn = temp_var:capie_pn }}\n"
        f"\tclamp_variable = {{ var = {prefix}_pn min = 0 max = {page} }}\n"
        f"\tclamp_variable = {{ var = {prefix}_par min = 0 max = 1 }}\n"
        f"\tclear_array = {prefix}_cells\n{cells}}}\n"
    )


def _take_flag() -> str:
    """Return ``rn_fpr_take_sel``: the picked flag stem and the cosmetic tag snapshot.

    Returns:
        The effect.
    """
    return (
        "# ROOT scope. A flag pick (capie_sel_fmt = 1): the stem in 17.3 packing, and the scope\n"
        "# country's cosmetic tag when CAPIE could pack it (capie_cos_len -1: none known, so no\n"
        "# snapshot; 0: no cosmetic tag; 1..63: its length). The caller checked the format.\n"
        "rn_fpr_take_sel = {\n"
        "\tclear_array = rn_fpr_s\n"
        + _copy_elements("capie_sel", "rn_fpr_s", _elements(MAX_FLAG_LEN))
        + "\tset_variable = { rn_fpr_len = temp_var:capie_sel_len }\n"
        "\tclear_array = rn_fpr_cos\n"
        "\tset_variable = { rn_fpr_cos_len = -1 }\n"
        "\tif = {\n"
        "\t\tlimit = { NOT = { check_variable = { temp_var:capie_cos_len < 0 } } "
        f"check_variable = {{ temp_var:capie_cos_len < {MAX_COSMETIC_LEN + 1} }} }}\n"
        "\t\tset_variable = { rn_fpr_cos_len = temp_var:capie_cos_len }\n"
        + _copy_elements("capie_cos", "rn_fpr_cos", _elements(MAX_COSMETIC_LEN)).replace(
            "\tif = ", "\t\tif = "
        )
        + "\t}\n}\n"
    )


def _take_portrait() -> str:
    """Return ``rn_ppr_take_sel``: the picked sprite name or path, large and small.

    Returns:
        The effect.
    """
    sel = _copy_elements("capie_sel", "rn_ppr_s", _elements(MAX_NAME_LEN))
    sml = _copy_elements("capie_sml", "rn_ppr_ss", _elements(MAX_NAME_LEN)).replace(
        "\tif = ", "\t\tif = "
    )
    return (
        "# ROOT scope. A portrait pick (capie_sel_fmt = 2, packing B): the sprite name or\n"
        "# path, and its small one (capie_sml_*). A small one CAPIE did not send leaves\n"
        "# rn_ppr_slen at 0, so the carrier keeps the game's small portrait (CONTRACT 18.2).\n"
        "# The caller checked the format.\n"
        "rn_ppr_take_sel = {\n"
        "\tclear_array = rn_ppr_s\n"
        + sel
        + "\tset_variable = { rn_ppr_len = temp_var:capie_sel_len }\n"
        "\tclear_array = rn_ppr_ss\n"
        "\tset_variable = { rn_ppr_slen = 0 }\n"
        "\tif = {\n"
        "\t\tlimit = { check_variable = { temp_var:capie_sml_len > 0 } "
        f"check_variable = {{ temp_var:capie_sml_len < {MAX_NAME_LEN + 1} }} }}\n"
        "\t\tset_variable = { rn_ppr_slen = temp_var:capie_sml_len }\n" + sml + "\t}\n}\n"
    )


def _take_vp() -> str:
    """Return ``rn_vp_take``: the state id and its first VP provinces from a ``vp`` click.

    Returns:
        The effect.
    """
    buffers = "".join(
        f"\tclear_array = rn_vpc_{k}\n\tset_variable = {{ rn_vpc_{k}_len = 0 }}\n"
        for k in range(VP_SLOTS)
    )
    slots = "".join(
        f"\tset_variable = {{ rn_vp_{k} = 0 }}\n"
        f"\tif = {{ limit = {{ check_variable = {{ rn_vp_cnt > {k} }} }} "
        f"set_variable = {{ rn_vp_{k} = temp_var:capie_vp_{k} }} }}\n"
        for k in range(VP_SLOTS)
    )
    return (
        "# ROOT scope (the player). A vp click (spec 5.3): the state id replaces the generated\n"
        "# state table, and the first VP provinces (highest value first) fill the Cities rows.\n"
        f"# The tab shows {VP_SLOTS} rows, as for the base game; rn_vp_rt_n keeps CAPIE's count.\n"
        "rn_vp_take = {\n"
        "\tset_variable = { rn_sel_state_id = temp_var:capie_st }\n"
        "\tset_variable = { rn_vp_rt_n = temp_var:capie_cn }\n"
        "\tset_variable = { rn_vp_cnt = temp_var:capie_cn }\n"
        f"\tclamp_variable = {{ var = rn_vp_cnt min = 0 max = {VP_SLOTS} }}\n"
        + slots
        + "\t# Names applied in this list show from here on (rn_vp_store_name).\n"
        + buffers
        + "}\n"
    )


def records_effects() -> str:
    """Return the record copy effects.

    Returns:
        Contents of :data:`RECORDS_FILE`.
    """
    return (
        GEN_HEADER
        + "# Runtime catalogs (CAPIE API level 9): copies of a click's records into the player's\n"
        "# variables. Records are temporary variables of that one command; every client runs\n"
        "# the command with the same records, so these variables are the same everywhere.\n"
        "# Called only by tools/inline_editor/common/scripted_effects/rn_runtime_catalog.txt.\n\n"
        + _take_page("rn_fpr", FLAG_PAGE)
        + "\n"
        + _take_page("rn_ppr", PORTRAIT_PAGE)
        + "\n"
        + _take_flag()
        + "\n"
        + _take_portrait()
        + "\n"
        + _take_vp()
    )


# ----------------------------------------------------------------------------- localisation


def _short(view: View) -> str:
    """Return the upper-case view id used in scripted localisation names.

    Args:
        view: The view.

    Returns:
        For example ``FP``.
    """
    return view.view.upper()


def loc_name(view: View, suffix: str) -> str:
    """Return the scripted localisation wrapper of a key.

    Args:
        view: The view.
        suffix: ``SEL``, ``PAGE``, ``COUNT`` or ``ROW``.

    Returns:
        ``RN_CAT_<VIEW>_<suffix>``.
    """
    return f"RN_CAT_{_short(view)}_{suffix}"


def scripted_loc() -> str:
    """Return the wrappers of the keys CAPIE answers (spec 4.5: a wrapper is re-evaluated).

    ``RN_CAT_<VIEW>_ROW`` picks the slot's key by the entry's ``capie_v1_slot``; it is the
    tooltip of a grid cell.

    Returns:
        Contents of :data:`SCRIPTED_LOC_FILE`.
    """
    out = [
        GEN_HEADER,
        (
            "# Runtime catalogs: the text CAPIE answers per view (CONTRACT 21), read through\n"
            "# scripted localisation. Without CAPIE the keys are empty\n"
            "# (rn_runtime_catalog_keys_l_*.yml).\n"
        ),
    ]
    for view in VIEWS:
        if not view.slots:
            continue
        out.extend(
            f"defined_text = {{ name = {loc_name(view, suffix)} "
            f"text = {{ localization_key = {view.key(suffix)} }} }}\n"
            for suffix in ("SEL", "PAGE", "COUNT")
        )
        rows = "".join(
            f"\ttext = {{ trigger = {{ check_variable = {{ {SLOT_VALUE} = {k} }} }} "
            f"localization_key = {view.key(k)} }}\n"
            for k in range(view.slots)
        )
        out.append(
            f"defined_text = {{\n\tname = {loc_name(view, 'ROW')}\n{rows}"
            "\ttext = { localization_key = RN_CH_0 }\n}\n"
        )
    return "".join(out)


def keys_loc(lang: str) -> str:
    """Return the empty fallback of every key CAPIE answers.

    Args:
        lang: Game language (the file is the same in every language).

    Returns:
        A localisation file (without BOM).
    """
    lines = "".join(f' {key}: ""\n' for view in VIEWS for key in view.text_keys())
    tips = "".join(
        f' {loc_name(view, "ROW")}_TT: "[This.{loc_name(view, "ROW")}]"\n'
        for view in VIEWS
        if view.slots
    )
    return (
        f"l_{lang}:\n # GENERATED by tools/gen.py: CAPIE answers these keys (API level 9); "
        f"without CAPIE they stay empty.\n{lines}{tips}"
    )


# ----------------------------------------------------------------------------- picker windows

NAV_W = 96
"""Distance between the This country and All buttons."""

ARROW = 17
"""Side of the vanilla arrows."""

DOUBLE = 6
"""Offset of the second arrow of a first/last button."""

PAGE_LABEL_W = 34
"""Width of the page label between the arrows."""

PAGER_W = ARROW + PAGE_LABEL_W + ARROW + ARROW + DOUBLE
"""From the previous-page arrow to the right end of the last-page pair (91 px): previous,
label, next, last and its second arrow."""

PAGER_MARGIN = 9
"""Gap between the flag pager and the window edge; its first-page pair then starts at x 297,
clear of the All button (x 200 to 294)."""


@dataclass(frozen=True)
class Picker:
    """One runtime picker: its view and what it shares with the static editor."""

    view: View
    """The catalog view."""

    prefix: str
    """Variable and element prefix: ``rn_fpr`` (flags) or ``rn_ppr`` (portraits)."""

    static: str
    """Prefix of the static picker (``rn_fp`` or ``rn_pp``)."""

    open_flag: str
    """Country flag on the player while the picker is open."""

    @property
    def kind(self) -> str:
        """Return ``flag`` or ``portrait``.

        Returns:
            The catalog of the view.
        """
        return self.view.catalog

    @property
    def own(self) -> bool:
        """Return whether this is the own country's picker.

        Returns:
            True in the politics view.
        """
        return self.view in {FLAG_OWN, PORTRAIT_OWN}


PICKERS = (
    Picker(FLAG_OWN, "rn_fpr", "rn_fp", flag_picker.OWN.open_flag),
    Picker(FLAG_SUB, "rn_fpr", "rn_fp", flag_picker.SUBJECT.open_flag),
    Picker(PORTRAIT_OWN, "rn_ppr", "rn_pp", portrait_picker.OWN.open_flag),
    Picker(PORTRAIT_SUB, "rn_ppr", "rn_pp", portrait_picker.SUBJECT.open_flag),
)
"""The four runtime pickers."""


def static_picker(p: Picker) -> flag_picker.Picker | portrait_picker.Picker:
    """Return the static editor a runtime picker replaces.

    Args:
        p: Runtime picker.

    Returns:
        The static editor (its position, tabs, context and parent are shared).
    """
    if p.kind == "flag":
        return flag_picker.OWN if p.own else flag_picker.SUBJECT
    return portrait_picker.OWN if p.own else portrait_picker.SUBJECT


def _arrow(name: str, pos: tuple[int, int], *, left: bool, tip: str, double: str = "") -> str:
    """Return a page arrow (a double one for first and last).

    Args:
        name: Element name.
        pos: Position of the clickable arrow.
        left: Points left.
        tip: Tooltip key.
        double: Name of a second, decorative arrow next to it (first or last page), outside the
            reserved ``capie_`` names; empty for a single arrow.

    Returns:
        Element blocks.
    """
    sprite = "GFX_opinion_arrow_left" if left else "GFX_opinion_arrow_right"
    out = ""
    if double:
        x = pos[0] - DOUBLE if left else pos[0] + DOUBLE
        out += icon(double, (x, pos[1]), sprite, attrs="\t\t\talwaystransparent = yes\n")
    return out + button(name, pos, sprite, attrs=f'\t\t\tpdx_tooltip = "{tip}"\n')


@dataclass(frozen=True)
class Geometry:
    """Where the runtime parts sit in a picker window (the static editor's own places)."""

    preview: tuple[int, int]
    """Preview sprite."""

    preview_attrs: str
    """Extra attributes of the preview (its scale)."""

    frame: tuple[str, tuple[int, int], str]
    """Preview frame: sprite, position, attributes."""

    name: tuple[tuple[int, int], tuple[int, int]]
    """Name of the selected item: position and size."""

    grid: tuple[int, int]
    """Grid position."""

    cell: tuple[int, int]
    """Grid slot."""

    columns: int
    """Slots per row."""

    rows: int
    """Rows."""

    empty: tuple[tuple[int, int], tuple[int, int]]
    """Hint or empty line: position and size."""

    apply: tuple[int, int]
    """Apply button."""

    cancel: tuple[int, int]
    """Cancel button."""

    nav: tuple[int, int]
    """This country button (All follows at :data:`NAV_W`)."""

    pager_x: int
    """Left edge of the previous-page arrow."""

    pager_y: int
    """Top of the arrows."""

    status: tuple[tuple[int, int], int]
    """Status line: position and width."""

    reset: tuple[int, int]
    """Restore button."""


def geometry(p: Picker) -> Geometry:
    """Return the layout of a runtime picker, taken from its static editor.

    Args:
        p: Runtime picker.

    Returns:
        The layout.
    """
    if p.kind == "flag":
        fp = flag_picker
        return Geometry(
            fp.PREVIEW_FLAG,
            "",
            ("GFX_large_flag_frame", fp.PREVIEW_FRAME, "\t\t\talwaystransparent = yes\n"),
            ((0, fp.NAME_Y), (fp.NAME_W, 26)),
            (fp.GRID_X, fp.CONTENT_Y),
            fp.CELL,
            fp.GRID_COLUMNS,
            fp.GRID_ROWS,
            ((fp.GRID_X, fp.CONTENT_Y + 32), (fp.GRID_W, 42)),
            (fp.APPLY_X, fp.CONTENT_Y + 3),
            (fp.CANCEL_X, fp.CONTENT_Y + 5),
            (fp.GRID_X, fp.NAV_Y),
            fp.WIDTH - PAGER_MARGIN - PAGER_W,
            fp.NAV_Y + 7,
            ((6, fp.STATUS_Y), fp.WIDTH - 12),
            fp.RESET_POS,
        )
    pp = portrait_picker
    w = static_picker(p).width  # type: ignore[union-attr]
    scale = f"\t\t\tscale = {pp.PREVIEW_SCALE}\n"
    return Geometry(
        pp.PREVIEW_PORTRAIT,
        scale,
        ("GFX_pol_leader_frame", pp.PREVIEW_FRAME, scale + "\t\t\talwaystransparent = yes\n"),
        ((0, pp.NAME_Y), (pp.NAME_W, 40)),
        (pp.GRID_X, pp.CONTENT_Y),
        pp.CELL,
        pp.GRID_COLUMNS,
        pp.GRID_ROWS,
        ((pp.GRID_X, pp.CONTENT_Y + 60), (pp.CELL[0] * pp.GRID_COLUMNS, 56)),
        (w - 50, pp.CONTENT_Y + 3),
        (w - 24, pp.CONTENT_Y + 5),
        (0, pp.SCOPE_Y),
        w - PAGER_W,
        pp.KIND_Y + 7,
        ((6, pp.STATUS_Y), w - 12),
        (w - 123, pp.RESET_Y),
    )


def _verbs(p: Picker) -> tuple[str, str]:
    """Return the own and all actions of a picker.

    Args:
        p: Runtime picker.

    Returns:
        ``(own, all)``.
    """
    return ("flagown", "flag") if p.kind == "flag" else ("portraitown", "portrait")


def window(p: Picker) -> str:
    """Return the runtime window of one picker: the static editor's frame with a runtime grid.

    Tabs, Cancel, Restore, the status line and (subject flag picker) "Map colour" are the
    static editor's elements with the same names and effects. The grid, the page arrows, the
    This country / All buttons, the preview and Apply are runtime ones.

    Args:
        p: Runtime picker.

    Returns:
        The ``containerWindowType`` block.
    """
    ed = static_picker(p)
    g = geometry(p)
    x, y = ed.position
    width = flag_picker.WIDTH if p.kind == "flag" else ed.width  # type: ignore[union-attr]
    height = flag_picker.HEIGHT if p.kind == "flag" else portrait_picker.HEIGHT
    own, every = _verbs(p)
    s = p.static
    tip = "RN_FP" if p.kind == "flag" else "RN_PP"
    tabs = "".join(
        button(
            f"{s}_{ed.editor}_tab_{suffix}", (i * 96, 0), "GFX_button_94x31", attrs=captioned(t, tt)
        )
        for i, (suffix, t, tt) in enumerate(ed.tabs)
    )
    pager = g.pager_x
    parts = [
        f'\tcontainerWindowType = {{\n\t\tname = "{p.view.model}"\n',
        f"\t\tposition = {{ x = {x} y = {y} }}\n",
        f"\t\tsize = {{ width = {width} height = {height} }}\n",
        "\t\torientation = upper_left\n\t\tclipping = no\n",
        '\t\tbackground = { name = "Background" quadTextureSprite = "GFX_generic_bg2" }\n',
        tabs,
        "\t\t# Preview: CAPIE loads the picked item into the hidden preview sprite (capie_ppar).\n",
        icon(f"{p.prefix}_preview", g.preview, p.view.preview(0), attrs=g.preview_attrs),
        icon(f"{s}_frame", g.frame[1], g.frame[0], attrs=g.frame[2]),
        text(f"{p.prefix}_name", g.name[0], f"[ROOT.{loc_name(p.view, 'SEL')}]", g.name[1]),
        "\t\t# The page of the running game's list (slot sprites re-pointed by CAPIE).\n",
        gridbox(f"{p.prefix}_grid", g.grid, g.cell, g.columns, g.rows),
        text(f"{p.prefix}_empty", g.empty[0], f"[ROOT.{p.prefix.upper()}_EMPTY]", g.empty[1]),
        button(
            f"{p.prefix}_apply",
            g.apply,
            "GFX_preset_button_save",
            attrs=(
                "\t\t\tscale = 0.67 # 20x20\n"
                f'\t\t\tpdx_tooltip = "{tip}_APPLY_TT"\n\t\t\tshortcut = "RETURN"\n'
            ),
            quad=True,
        ),
        button(
            f"{s}_cancel",
            g.cancel,
            "GFX_closebutton_16",
            attrs='\t\t\tpdx_tooltip = "RN_IP_CANCEL"\n',
            quad=True,
        ),
        "\t\t# This country (its own items) or every item of the running game (game rule).\n",
        button(
            p.view.action(own),
            g.nav,
            "GFX_button_94x31",
            attrs=captioned("RN_FP_NAV_OWN", f"RN_CAT_{p.kind.upper()}_OWN_TT"),
        ),
        button(
            p.view.action(every),
            (g.nav[0] + NAV_W, g.nav[1]),
            "GFX_button_94x31",
            attrs=captioned("RN_FP_NAV_ALL", f"RN_CAT_{p.kind.upper()}_ALL_TT"),
        ),
        _arrow(
            p.view.action("first"),
            (pager - ARROW, g.pager_y),
            left=True,
            double=f"{p.prefix}_first_2",
            tip="RN_CAT_FIRST_TT",
        ),
        _arrow(
            p.view.action("prev"),
            (pager, g.pager_y),
            left=True,
            tip="RN_FP_PREV_TT",
        ),
        text(
            f"{p.prefix}_page",
            (pager + ARROW, g.pager_y + 1),
            f"[ROOT.{loc_name(p.view, 'PAGE')}]",
            (PAGE_LABEL_W, 14),
            extra="\t\t\tformat = centre\n",
        ),
        _arrow(
            p.view.action("next"),
            (pager + ARROW + PAGE_LABEL_W, g.pager_y),
            left=False,
            tip="RN_FP_NEXT_TT",
        ),
        _arrow(
            p.view.action("last"),
            (pager + 2 * ARROW + PAGE_LABEL_W, g.pager_y),
            left=False,
            double=f"{p.prefix}_last_2",
            tip="RN_CAT_LAST_TT",
        ),
        text(f"{s}_status", g.status[0], f"[This.{tip}_STATUS]", (g.status[1], 14)),
        button(
            f"{s}_reset",
            g.reset,
            "GFX_button_123x34",
            attrs=captioned(f"{tip}_RESET", f"{tip}_RESET_TT"),
        ),
    ]
    if p.view is FLAG_SUB:
        parts.append(
            button(
                "rn_fp_colour",
                flag_picker.COLOUR_POS,
                "GFX_button_123x34",
                attrs=captioned("RN_CP_OPEN", "RN_CP_TAB_TT"),
            )
        )
    parts.append("\t}\n")
    return "".join(parts)


def cell_entry(p: Picker) -> str:
    """Return the grid entry of one picker: its pick button shows slot ``capie_v1_slot``.

    Args:
        p: Runtime picker.

    Returns:
        The ``containerWindowType`` block of the entry.
    """
    g = geometry(p)
    tip = f'\t\t\tpdx_tooltip = "{loc_name(p.view, "ROW")}_TT"\n'
    if p.kind == "flag":
        body = button(
            p.view.action("pick"), flag_picker.CELL_FLAG, p.view.sprite(0, 0), attrs=tip
        ) + icon(
            f"{p.prefix}_cell_frame",
            (0, 0),
            "GFX_small_flag_frame_selectable",
            attrs="\t\t\tframe = 1\n\t\t\talwaystransparent = yes\n",
        )
    else:
        body = button(
            p.view.action("pick"),
            portrait_picker.CELL_PORTRAIT,
            p.view.sprite(0, 0),
            attrs=f"\t\t\tscale = {portrait_picker.CELL_SCALE}\n" + tip,
        )
    return (
        f'\tcontainerWindowType = {{\n\t\tname = "{p.prefix}_cell_{p.view.view}"\n'
        f"\t\tsize = {{ width = {g.cell[0]} height = {g.cell[1]} }}\n\t\tclipping = no\n"
        + body
        + "\t}\n"
    )


def gui() -> str:
    """Return the window file of the runtime pickers.

    Returns:
        Contents of :data:`GUI_FILE`.
    """
    return (
        GEN_HEADER
        + "# Runtime flag and portrait pickers (CAPIE API level 9), shown instead of the static\n"
        "# editors (tools/modgen/features/runtime_catalog.py). Vanilla sprites and slot sprites.\n"
        "guiTypes = {\n"
        + "".join(window(p) for p in PICKERS)
        + "".join(cell_entry(p) for p in PICKERS)
        + "}\n"
    )


def _visible(p: Picker) -> str:
    """Return the visible trigger of a runtime window: the static editor's, any mode but 2.

    Args:
        p: Runtime picker.

    Returns:
        Trigger body.
    """
    ed = static_picker(p)
    base = (
        flag_picker._visible(ed)  # noqa: SLF001 - the same window conditions, one source
        if p.kind == "flag"
        else portrait_picker._visible(ed)  # noqa: SLF001
    )
    return f"{base} ROOT = {{ NOT = {{ check_variable = {{ {p.prefix}_mode = 2 }} }} }}"


def _rule_all(p: Picker) -> str:
    """Return the trigger of the game rule that offers every item.

    Args:
        p: Runtime picker.

    Returns:
        Trigger text.
    """
    return flag_picker.ALL_RULE if p.kind == "flag" else portrait_picker.ALL_RULE


def _switched_on(p: Picker) -> str:
    """Return the host-switch condition of Apply and Restore (ADR-0036).

    Args:
        p: Runtime picker.

    Returns:
        Trigger text.
    """
    out = f"NOT = {{ rn_feature_{p.kind}_off = yes }}"
    if not p.own:
        out += " NOT = { rn_feature_subjects_off = yes }"
    return out


def _tab_lines(p: Picker) -> tuple[list[str], list[str]]:
    """Return the tab effects and triggers, the static editor's own.

    Args:
        p: Runtime picker.

    Returns:
        ``(effects, triggers)``.
    """
    ed = static_picker(p)
    if p.kind == "flag":
        return (
            flag_picker._tab_effects(ed),  # noqa: SLF001
            flag_picker._tab_triggers(ed),  # noqa: SLF001
        )
    return portrait_picker._tabs(ed)  # noqa: SLF001


def scripted_gui(p: Picker) -> str:
    """Return the scripted GUI of one runtime picker (a catalog view).

    Args:
        p: Runtime picker.

    Returns:
        The ``<model> = { ... }`` block.
    """
    ed = static_picker(p)
    own, every = _verbs(p)
    a = p.view.action
    r = p.prefix
    s = p.static
    tab_effects, tab_triggers = _tab_lines(p)
    act = "\t\t\t{name}_click = {{ ROOT = {{ set_temp_variable = {{ rn_cat_act = {n} }} {r}_action = yes }} }}\n"  # noqa: E501
    effects = [
        act.format(name=a(own), n=1, r=r),
        act.format(name=a(every), n=2, r=r),
        *(act.format(name=a(v), n=3, r=r) for v in ("first", "prev", "next", "last")),
        f"\t\t\t{a('pick')}_click = {{ ROOT = {{ {r}_pick = yes }} }}\n",
        f"\t\t\t{r}_apply_click = {{ ROOT = {{ {r}_apply = yes }} }}\n",
        f"\t\t\t{s}_cancel_click = {{ ROOT = {{ {s}_close = yes rn_cv1_status_clear = yes }} }}\n",
        f"\t\t\t{s}_reset_click = {{ ROOT = {{ {s}_reset = yes }} }}\n",
        *tab_effects,
    ]
    on = "ROOT = { check_variable = { " + r + "_mode = 1 } }"
    paged = f"ROOT = {{ check_variable = {{ {r}_mode = 1 }} check_variable = {{ {r}_pgs > 1 }} }}"
    has_layer = (
        "has_variable = capie_cf_ver"
        if p.kind == "flag"
        else "ROOT = { has_country_flag = rn_pp_has_layer }"
    )
    cooldown = f"NOT = {{ {s}_cooldown_active = yes }}"
    triggers = [
        (
            f"\t\t\t{r}_apply_click_enabled = {{ ROOT = {{ has_country_flag = {p.open_flag} "
            f"check_variable = {{ {r}_mode = 1 }} check_variable = {{ {r}_sel = 1 }} }} "
            f"{cooldown} {_switched_on(p)} }}\n"
        ),
        f"\t\t\t{r}_preview_visible = {{ ROOT = {{ check_variable = {{ {r}_sel = 1 }} }} }}\n",
        f"\t\t\t{r}_name_visible = {{ ROOT = {{ check_variable = {{ {r}_sel = 1 }} }} }}\n",
        f"\t\t\t{r}_grid_visible = {{ {on} }}\n",
        (
            f"\t\t\t{r}_empty_visible = {{ ROOT = {{ OR = {{ NOT = {{ check_variable = "
            f"{{ {r}_mode = 1 }} }} NOT = {{ check_variable = {{ {r}_pn > 0 }} }} }} }} }}\n"
        ),
        f"\t\t\t{a(every)}_visible = {{ {_rule_all(p)} }}\n",
        (
            f"\t\t\t{a(own)}_click_enabled = {{ ROOT = {{ OR = {{ NOT = {{ check_variable = "
            f"{{ {r}_mode = 1 }} }} check_variable = {{ {r}_all = 1 }} }} }} }}\n"
        ),
        (
            f"\t\t\t{a(every)}_click_enabled = {{ ROOT = {{ OR = {{ NOT = {{ check_variable = "
            f"{{ {r}_mode = 1 }} }} NOT = {{ check_variable = {{ {r}_all = 1 }} }} }} }} }}\n"
        ),
        *(
            f"\t\t\t{name}_visible = {{ {paged} }}\n"
            for v in ("first", "prev", "next", "last")
            for name in (a(v), *((f"{r}_{v}_2",) if v in {"first", "last"} else ()))
        ),
        f"\t\t\t{r}_page_visible = {{ {paged} }}\n",
        (
            f"\t\t\t{a('first')}_click_enabled = {{ ROOT = {{ check_variable = "
            f"{{ {r}_pg > 1 }} }} }}\n"
        ),
        f"\t\t\t{a('prev')}_click_enabled = {{ ROOT = {{ check_variable = {{ {r}_pg > 1 }} }} }}\n",
        (
            f"\t\t\t{a('next')}_click_enabled = {{ ROOT = {{ check_variable = "
            f"{{ {r}_pg < {r}_pgs }} }} }}\n"
        ),
        (
            f"\t\t\t{a('last')}_click_enabled = {{ ROOT = {{ check_variable = "
            f"{{ {r}_pg < {r}_pgs }} }} }}\n"
        ),
        f"\t\t\t{s}_reset_visible = {{ {has_layer} }}\n",
        f"\t\t\t{s}_reset_click_enabled = {{ {has_layer} {cooldown} {_switched_on(p)} }}\n",
        *tab_triggers,
    ]
    dirty = f"\t\tdirty = {s}_dirty\n" if p.own else ""
    lines = [
        f"\t{p.view.model} = {{\n",
        f"\t\tcontext_type = {ed.context}\n",
        f"\t\tparent_window_token = {ed.parent}\n",
        f'\t\twindow_name = "{p.view.model}"\n',
        f"\t\tvisible = {{ {_visible(p)} }}\n",
        "\t\tai_enabled = { always = no }\n",
        dirty,
        "\t\teffects = {\n",
        *effects,
        "\t\t}\n",
        "\t\ttriggers = {\n",
        *triggers,
        "\t\t}\n",
        "\t\tproperties = {\n",
        f'\t\t\t{r}_preview = {{ image = "{p.view.preview(0)[:-1]}[?ROOT.{r}_ppar|0]" }}\n',
        (
            f"\t\t\t{a('pick')} = {{ image = "
            f'"{p.view.sprite(0, 0)[: -len("0_0")]}[?ROOT.{r}_par|0]_[?{SLOT_VALUE}|0]" }}\n'
        ),
        "\t\t}\n",
        "\t\tdynamic_lists = {\n",
        f"\t\t\t{r}_grid = {{\n",
        f"\t\t\t\tarray = ROOT.{r}_cells\n",
        f"\t\t\t\tvalue = {SLOT_VALUE}\n",
        "\t\t\t\tchange_scope = no\n",
        f'\t\t\t\tentry_container = "{r}_cell_{p.view.view}"\n',
        "\t\t\t}\n",
        "\t\t}\n",
        "\t}\n",
    ]
    return "".join(lines)


def scripted_guis() -> str:
    """Return the scripted GUI file of the runtime pickers.

    Returns:
        Contents of :data:`SCRIPTED_GUI_FILE`.
    """
    return (
        GEN_HEADER
        + "# Runtime flag and portrait pickers: CAPIE catalog views (API level 9, CONTRACT 21).\n"
        "# ROOT is the player; THIS the country whose flag or leader portrait changes. Every\n"
        "# click is a list action whose records the effects (rn_runtime_catalog.txt) copy and\n"
        "# check; a pick stores the item's name, never a position in CAPIE's list.\n"
        "scripted_gui = {\n" + "".join(scripted_gui(p) for p in PICKERS) + "}\n"
    )


def write_files() -> list[tuple[str, str, bool]]:
    """Return every text file of the runtime catalogs.

    Returns:
        ``(path relative to mod/, text, needs BOM)`` per file.
    """
    files = [
        (GFX_FILE, gfx(), False),
        (GUI_FILE, gui(), False),
        (SCRIPTED_GUI_FILE, scripted_guis(), False),
        (RECORDS_FILE, records_effects(), False),
        (SCRIPTED_LOC_FILE, scripted_loc(), False),
    ]
    files += [(keys_loc_file(lang), keys_loc(lang), True) for lang in LANGS]
    return files
