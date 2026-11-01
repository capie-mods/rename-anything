"""Safe mode: notice that the running game is not the world this mod was generated for.

The generator reads the base game's files: the states and their victory points, the
flag and portrait catalogs with their pools by country tag, the characters of the
Characters list and the map colours. A total conversion (Kaiserreich, KaiserreduX,
The New Order, Millennium Dawn, ...) brings its own map and countries, and then those
tables are wrong: cities of another state, vanilla flags and leaders for a country
that is different in that mod, colours of another country. There is no per-mod build.

So the script checks once per save (and again after an update of this mod) whether
the world matches, and switches the static tables off when it does not. It compares:

* the number of states of the map (``every_state``);
* a few anchor states, spread over the ID range, whose provinces all lie in one
  strategic region: ``state = <id> region = <region>`` (``region`` reads the static map,
  so the result does not depend on the date);
* a few anchor tags, the base game's major powers, which must be defined
  (``global.countries`` holds every defined country, also those not on the map).

There are two levels, because many mods edit the base game's map but keep its countries
(The Road to 56 adds and splits states; Road to 56 RP adds one state):

* Map (global flag and trigger ``rn_world_map_foreign``): any difference. The state and
  victory point table does not fit, so the Cities tab says that city names are not
  available with this mod (a state of the base map could have lost provinces).
* Countries (``rn_world_foreign``, "safe mode"): an anchor tag is missing, or fewer than
  half of the anchor states are in their region, so this is another world (Kaiserreich,
  KaiserreduX, The New Order, Millennium Dawn, Old World Blues). The flag and portrait
  pickers then say their lists are not available with this mod instead of offering the
  base game's flags and leaders, the Characters list shows the game's unknown portrait and
  the colour picker does not offer the base game's colour of the country.

Renaming states, cities, characters and countries and every Restore keep working in both
levels, because they act on scopes, not on tables. A state or country the tables do not
know gets the same "not available" message in the base game's world too.

hoi4.exe 1.19.4.0 evaluates ``tag``, ``original_tag``, ``state`` and ``region`` with an
unknown value silently (false), so the check and the tables write nothing to error.log in
another world. A block keyed by an unknown tag (``ABK = { ... }``) is different: it is
rejected when the file loads ("Invalid effect"), so the generated lists that need a tag
scope use ``meta_effect`` (read only when it runs), which never runs in safe mode.

``rn_world_ensure`` runs the check when the save has not been checked by this build
(``has_global_flag = rn_world_<fingerprint>``); every guarded effect calls it first. The
result depends only on the game state, so it is the same for every player in multiplayer.
"""

from __future__ import annotations

import glob
import os
import re
from dataclasses import dataclass
from pathlib import Path

from modgen.common import GEN_HEADER
from modgen.features.catalog_common import fingerprint

EFFECTS_FILE = "common/scripted_effects/rn_world.txt"
"""The check, relative to ``mod/``."""

TRIGGERS_FILE = "common/scripted_triggers/rn_world.txt"
"""The ``rn_world_foreign`` trigger, relative to ``mod/``."""

FOREIGN_FLAG = "rn_world_foreign"
"""Global flag of safe mode: the countries are not the base game's."""

FOREIGN = "rn_world_foreign = yes"
"""Trigger text of safe mode (the country tables are off)."""

MAP_FOREIGN_FLAG = "rn_world_map_foreign"
"""Global flag: the map is not the base game's (the state table is off)."""

MAP_FOREIGN = "rn_world_map_foreign = yes"
"""Trigger text of the map level."""

ENSURE = "rn_world_ensure = yes"
"""Effect text that runs the check when this save has not been checked by this build."""

ANCHOR_TAGS = ("GER", "SOV", "ENG", "FRA", "ITA", "JAP", "USA", "CHI")
"""Tags that must all be defined: the base game's major powers."""

STATE_ANCHORS = 8
"""Number of anchor states, spread evenly over the sorted state IDs."""


COMMENT = re.compile(r"#[^\n]*")
"""A comment of a script file."""

ID = re.compile(r"\bid\s*=\s*(\d+)")
"""The ``id`` of a state or a strategic region."""

PROVINCES = re.compile(r"\bprovinces\s*=\s*\{([^}]*)\}")
"""The province list of a state or a strategic region."""

TAG_LINE = re.compile(r"\s*([A-Z][A-Z0-9]{2})\s*=")
"""A tag definition of ``common/country_tags``."""

REPLACE_PATH = re.compile(r'replace_path\s*=\s*"([^"]+)"')
"""A ``replace_path`` line of a mod descriptor."""


@dataclass(frozen=True)
class World:
    """What the check compares: the generator's view of the base game."""

    states: int
    """Number of states of the map."""

    regions: tuple[tuple[int, int], ...]
    """Anchor ``(state ID, strategic region ID)`` pairs."""

    tags: tuple[str, ...]
    """Anchor tags."""

    @property
    def fingerprint(self) -> int:
        """Return a number that changes when any compared value changes.

        Returns:
            The fingerprint (below one million).
        """
        parts = [str(self.states), *(f"{s}:{r}" for s, r in self.regions), *self.tags]
        return fingerprint(parts)

    @property
    def same_world(self) -> int:
        """Return how many anchor states must be in place for the countries to be the base game's.

        Returns:
            Half of the anchors, rounded up.
        """
        return (len(self.regions) + 1) // 2

    @property
    def checked_flag(self) -> str:
        """Return the global flag that marks a save as checked by this build.

        Returns:
            ``rn_world_<fingerprint>``.
        """
        return f"rn_world_{self.fingerprint}"


@dataclass(frozen=True)
class MapData:
    """The parts of a game folder (or a mod over it) that the check looks at."""

    states: dict[int, list[int]]
    """State ID to its provinces, in file order."""

    regions: dict[int, int]
    """Province to strategic region."""

    tags: frozenset[str]
    """Defined country tags."""

    def region_of(self, state: int) -> int | None:
        """Return the strategic region of a state as the game sees it (its first province).

        Args:
            state: State ID.

        Returns:
            Region ID, or None for an unknown state or province.
        """
        provinces = self.states.get(state)
        return self.regions.get(provinces[0]) if provinces else None


def _replaced(mod: str) -> set[str]:
    """Return the folders a mod's ``descriptor.mod`` replaces.

    Args:
        mod: Mod folder.

    Returns:
        Relative folder paths with forward slashes.
    """
    path = Path(mod) / "descriptor.mod"
    if not path.is_file():
        return set()
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    return {m.replace("\\", "/").strip("/") for m in REPLACE_PATH.findall(text)}


def _files(root: str, rel: str, mod: str | None) -> list[str]:
    """Return the ``*.txt`` files of a folder as the game loads them: the mod over the game.

    A mod file replaces the game file of the same name; ``replace_path`` drops every game
    file of the folder.

    Args:
        root: Game folder.
        rel: Folder relative to the game or mod root.
        mod: Mod folder, or None for the game alone.

    Returns:
        Paths sorted by file name.
    """
    found: dict[str, str] = {}
    if mod is None or rel not in _replaced(mod):
        for path in glob.glob(os.path.join(root, rel, "*.txt")):  # noqa: PTH118, PTH207
            found[os.path.basename(path)] = path  # noqa: PTH119
    if mod is not None:
        for path in glob.glob(os.path.join(mod, rel, "*.txt")):  # noqa: PTH118, PTH207
            found[os.path.basename(path)] = path  # noqa: PTH119
    return [found[name] for name in sorted(found)]


def _text(path: str) -> str:
    """Return a script file without comments.

    Args:
        path: File.

    Returns:
        Its text.
    """
    return COMMENT.sub("", Path(path).read_text(encoding="utf-8-sig", errors="replace"))


def read_map(root: str, mod: str | None = None) -> MapData:
    """Read states, strategic regions and tags of the game, or of a mod over the game.

    Args:
        root: Game folder.
        mod: Mod folder (for example a Workshop item), or None.

    Returns:
        The data.
    """
    states: dict[int, list[int]] = {}
    for path in _files(root, "history/states", mod):
        text = _text(path)
        state, provinces = ID.search(text), PROVINCES.search(text)
        if state and provinces:
            states.setdefault(int(state[1]), [int(p) for p in provinces[1].split()])
    regions: dict[int, int] = {}
    for path in _files(root, "map/strategicregions", mod):
        text = _text(path)
        region, provinces = ID.search(text), PROVINCES.search(text)
        if region and provinces:
            for p in provinces[1].split():
                regions[int(p)] = int(region[1])
    tags = {
        m[1]
        for path in _files(root, "common/country_tags", mod)
        for m in map(TAG_LINE.match, _text(path).splitlines())
        if m
    }
    return MapData(states, regions, frozenset(tags))


def world_of(data: MapData) -> World:
    """Return the generator's world: state count, anchor states and anchor tags.

    An anchor is the first state at or after each eighth of the sorted IDs whose provinces
    all lie in one strategic region, so the order of its provinces does not matter.

    Args:
        data: The base game's map data.

    Returns:
        The world.

    Raises:
        ValueError: An anchor tag is not defined, or no anchor state was found.
    """
    missing = [t for t in ANCHOR_TAGS if t not in data.tags]
    if missing:
        msg = f"anchor tags not defined by the game: {missing}"
        raise ValueError(msg)
    ids = sorted(data.states)
    anchors: list[tuple[int, int]] = []
    for k in range(STATE_ANCHORS):
        for state in ids[k * len(ids) // STATE_ANCHORS :]:
            regions = {data.regions.get(p) for p in data.states[state]}
            if len(regions) == 1 and None not in regions and state not in dict(anchors):
                anchors.append((state, next(iter(regions))))  # type: ignore[arg-type]
                break
    if not anchors:
        msg = "no anchor state with a single strategic region"
        raise ValueError(msg)
    return World(len(data.states), tuple(anchors), ANCHOR_TAGS)


def read_world(root: str) -> World:
    """Read the base game's world.

    Args:
        root: Game folder.

    Returns:
        The world.
    """
    return world_of(read_map(root))


@dataclass(frozen=True)
class Verdict:
    """What ``rn_world_check`` would decide in another game, and why."""

    map_foreign: bool
    """The state table is off (``rn_world_map_foreign``)."""

    foreign: bool
    """Safe mode: the country tables are off (``rn_world_foreign``)."""

    reasons: tuple[str, ...]
    """One line per failed comparison."""


def verdict(world: World, data: MapData) -> Verdict:
    """Return what the check would decide in another game; this mirrors ``rn_world_check``.

    Args:
        world: The generator's world.
        data: Map data of the game the mod would run in (see :func:`read_map`).

    Returns:
        Both levels and the reasons.
    """
    reasons = []
    if len(data.states) != world.states:
        reasons.append(f"states: {len(data.states)}, expected {world.states}")
    in_place = 0
    for state, region in world.regions:
        found = data.region_of(state)
        if found == region:
            in_place += 1
        else:
            reasons.append(f"state {state}: strategic region {found}, expected {region}")
    missing = [t for t in world.tags if t not in data.tags]
    reasons += [f"tag {t} is not defined" for t in missing]
    map_foreign = len(data.states) != world.states or in_place != len(world.regions)
    foreign = bool(missing) or in_place < world.same_world
    return Verdict(map_foreign, foreign, tuple(reasons))


def effects(world: World) -> str:
    """Return ``rn_world_ensure`` and ``rn_world_check``.

    Args:
        world: The generator's world.

    Returns:
        Contents of :data:`EFFECTS_FILE`.
    """
    anchors = " ".join(f"AND = {{ state = {s} region = {r} }}" for s, r in world.regions)
    tags = " ".join(f"tag = {t}" for t in world.tags)
    return (
        f"{GEN_HEADER}# Safe mode (tools/modgen/features/world.py): is this the world the static\n"
        "# tables of this mod were generated for? Any scope; runs once per save and build.\n"
        "rn_world_ensure = {\n"
        f"\tif = {{ limit = {{ NOT = {{ has_global_flag = {world.checked_flag} }} }}"
        " rn_world_check = yes }\n"
        "}\n\n"
        f"# {world.states} states, {len(world.regions)} anchor states in their strategic"
        f" region, {len(world.tags)} anchor tags.\n"
        f"# Any difference sets {MAP_FOREIGN_FLAG} (the state table is off). A missing tag or\n"
        f"# fewer than {world.same_world} anchor states in place sets {FOREIGN_FLAG}: another"
        " world\n# whose countries are not the base game's (safe mode).\n"
        "rn_world_check = {\n"
        f"\tset_global_flag = {world.checked_flag}\n"
        "\tset_temp_variable = { rn_world_n = 0 }\n"
        "\tset_temp_variable = { rn_world_r = 0 }\n"
        "\tevery_state = {\n"
        "\t\tadd_to_temp_variable = { rn_world_n = 1 }\n"
        f"\t\tif = {{ limit = {{ OR = {{ {anchors} }} }}"
        " add_to_temp_variable = { rn_world_r = 1 } }\n"
        "\t}\n"
        "\tset_temp_variable = { rn_world_t = 0 }\n"
        "\tfor_each_scope_loop = {\n"
        "\t\tarray = global.countries\n"
        f"\t\tif = {{ limit = {{ OR = {{ {tags} }} }}"
        " add_to_temp_variable = { rn_world_t = 1 } }\n"
        "\t}\n"
        "\tif = {\n"
        "\t\tlimit = {\n"
        f"\t\t\tcheck_variable = {{ temp_var:rn_world_n = {world.states} }}\n"
        f"\t\t\tcheck_variable = {{ temp_var:rn_world_r = {len(world.regions)} }}\n"
        "\t\t}\n"
        f"\t\tclr_global_flag = {MAP_FOREIGN_FLAG}\n"
        "\t}\n"
        f"\telse = {{ set_global_flag = {MAP_FOREIGN_FLAG} }}\n"
        "\tif = {\n"
        "\t\tlimit = {\n"
        f"\t\t\tcheck_variable = {{ temp_var:rn_world_t = {len(world.tags)} }}\n"
        f"\t\t\tNOT = {{ check_variable = {{ temp_var:rn_world_r < {world.same_world} }} }}\n"
        "\t\t}\n"
        f"\t\tclr_global_flag = {FOREIGN_FLAG}\n"
        "\t}\n"
        f"\telse = {{ set_global_flag = {FOREIGN_FLAG} }}\n"
        "}\n"
    )


def triggers() -> str:
    """Return the ``rn_world_foreign`` and ``rn_world_map_foreign`` scripted triggers.

    Returns:
        Contents of :data:`TRIGGERS_FILE`.
    """
    return (
        f"{GEN_HEADER}# Safe mode (tools/modgen/features/world.py). Valid after rn_world_ensure,\n"
        "# which every guarded effect runs first.\n"
        "# Another world: the countries are not the base game's (flag, portrait, colour and\n"
        "# character tables off).\n"
        f"rn_world_foreign = {{ has_global_flag = {FOREIGN_FLAG} }}\n"
        "# The map is not the base game's (state and victory point table off).\n"
        f"rn_world_map_foreign = {{ has_global_flag = {MAP_FOREIGN_FLAG} }}\n"
    )


def guarded_chain(lines: list[str], indent: str = "\t", trigger: str = FOREIGN) -> list[str]:
    """Put a safe-mode branch that does nothing in front of an ``if``/``else_if`` chain.

    In safe mode the chain's outputs keep the defaults set before it.

    Args:
        lines: The chain; its first line starts (after ``indent``) with ``if = {``.
        indent: Indentation of the chain's lines.
        trigger: The level: :data:`FOREIGN` (countries) or :data:`MAP_FOREIGN` (map).

    Returns:
        ``rn_world_ensure``, the empty safe-mode ``if`` and the chain whose first
        ``if`` became an ``else_if``.

    Raises:
        ValueError: The first line is not an ``if``.
    """
    if not lines:
        return [f"{indent}{ENSURE}\n"]
    head = f"{indent}if = "
    if not lines[0].startswith(head):
        msg = f"chain does not start with an if: {lines[0][:40]!r}"
        raise ValueError(msg)
    return [
        f"{indent}{ENSURE}\n",
        f"{indent}if = {{ limit = {{ {trigger} }} }}\n",
        f"{indent}else_if = " + lines[0][len(head) :],
        *lines[1:],
    ]


def tag_scopes(tags: tuple[str, ...] | list[str], array: str) -> str:
    """Return a ``meta_effect`` that adds the countries of ``tags``, in order, to a ROOT array.

    A tag scope also reaches a country that is not on the map. ``meta_effect`` text is
    read when it runs, so a tag that another mod removed is no error when the file loads.

    Args:
        tags: Tags in output order.
        array: Array on ROOT.

    Returns:
        One ``meta_effect`` block.
    """
    adds = " ".join(f"{t} = {{ ROOT = {{ add_to_array = {{ [A] = PREV }} }} }}" for t in tags)
    return f'meta_effect = {{ text = {{ {adds} }} A = "{array}" }}'


def write_files(world: World) -> list[tuple[str, str, bool]]:
    """Return the safe-mode files.

    Args:
        world: The generator's world.

    Returns:
        ``(relative path, text, bom)`` pairs.
    """
    return [(EFFECTS_FILE, effects(world), False), (TRIGGERS_FILE, triggers(), False)]
