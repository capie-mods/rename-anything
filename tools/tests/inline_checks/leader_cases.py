"""Own leader editor and Characters list: the ruler comes from ``country_leader``.

KaiserreduX and its submods create a ruler with one ``create_country_leader`` per ideology, all
with the same name, so several characters share one token. The country's character list is keyed
by token and holds only one of them, often not the ruler; ``is_country_leader`` is false for it.
RA 0.5.0 read the ruler from that list and the pencil did nothing. The ruler now comes from the
country value ``country_leader``.

The cases run the real pencil click, Apply and the legacy Characters list in the FlagVM, where a
country's ``ruler`` can be a character that its ``characters`` list does not hold:

* one ruler (the base game): the pencil opens on it, Apply renames it and closes;
* a duplicate-token ruler: the list holds a non-ruling namesake, the ruler is still pinned,
  renamed and listed first;
* no ruler: the editor stays closed and the launcher shows status 22, which the next click
  clears;
* the ruler changes while the editor is open: Apply is refused (9) and renames nobody.

A ``var:<name>`` scope of an unset variable fails the VM, so no case scopes into "no ruler".
A mutation that finds the ruler in the character list again (the RA 0.5.0 way) must fail them.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, override

from inline_checks.constants import MAX_NAME, VM_TODAY
from inline_checks.fixtures import parse
from inline_checks.flag_cases import FlagVM, Ref
from inline_checks.tree import get, legacy

OWN = "POL"
"""Player tag."""

EPOCH = 5
"""Editor epoch before the opening."""

ERR_TARGET = 9
"""Guard error: the pinned character no longer rules."""

STATUS_NO_RULER = 22
"""Status of a pencil click that found no ruling leader."""

LIST_RULER = parse(
    "rn_ruler_get = { set_temp_variable = { rn_ruler = 0 } every_character = { limit = {"
    " is_country_leader = yes } set_temp_variable = { rn_ruler = THIS } } }"
)[0][2]
"""Mutation: the ruler from the country's character list, as RA 0.5.0 found it."""

NAME = (12, 1, 14)
"""Payload codes of the typed name (any valid 1..84 codes)."""


class LeaderVM(FlagVM):
    """FlagVM that records ``set_character_name`` per character instead of running it."""

    def __init__(self, effects: dict[str, Any], triggers: dict[str, Any]) -> None:
        """Create the player ``POL``.

        Args:
            effects: Source and legacy effects.
            triggers: Source scripted triggers.
        """
        super().__init__(effects, triggers, OWN)
        self.nation(OWN, ai=False, government="neutrality")
        self.renames: list[str] = []
        """Characters a ``set_character_name`` ran in, in order."""

    @override
    def meta_effect(self, value: list[Any]) -> None:
        """Record a character rename; run any other ``meta_effect``.

        Args:
            value: The ``meta_effect`` body.
        """
        text = get(value, "text")
        if [k for k, _, _ in text] == ["set_character_name"]:
            assert self.here.tag != OWN, "set_character_name in a country scope"
            self.renames.append(self.here.tag)
            return
        super().meta_effect(value)

    def characters(self, *listed: str, ruler: str | None) -> None:
        """Give the player its character list and its ruler.

        Args:
            listed: Characters the country's list holds.
            ruler: The character ``country_leader`` returns, or None for no ruler.
        """
        for tag in listed:
            self.nation(tag)
        if ruler is not None:
            self.nation(ruler).leader = True
        self.nations[OWN].characters = list(listed)
        # A listed ruler is found as the base game finds it; another one only by country_leader.
        self.nations[OWN].ruler = None if ruler in listed else ruler

    def click(self, model: list[Any], name: str) -> None:
        """Run a scripted GUI click effect of a politics model.

        Args:
            model: Scripted GUI model.
            name: Effect name.
        """
        self.temp = {}
        self.execute(get(get(model, "effects"), name))

    def apply(self, model: list[Any]) -> None:
        """Run the leader Apply with a valid payload and the current command epoch.

        Args:
            model: The leader editor's scripted GUI model.
        """
        root = self.nations[OWN]
        self.temp = {
            "rn_ip_cmd_epoch": root.vars["rn_ip_epoch"],
            "rn_native_ok": Decimal(1),
            "rn_native_len": Decimal(len(NAME)),
            **{f"rn_native_{i}": Decimal(NAME[i] if i < len(NAME) else 0) for i in range(MAX_NAME)},
        }
        self.execute(get(get(model, "effects"), "rn_ip_leader_apply_click"))


class Leader:
    """The leader models and a factory of fresh VMs."""

    def __init__(
        self,
        effects: dict[str, Any],
        models: dict[str, Any],
        triggers: dict[str, Any],
        locs: dict[str, Any],
    ) -> None:
        """Store the inputs.

        Args:
            effects: Source and legacy effects.
            models: Source scripted GUI models.
            triggers: Source scripted triggers (the legacy ones are added).
            locs: Source scripted localisation.
        """
        self.effects = effects
        self.triggers = {**triggers, **legacy("common/scripted_triggers")}
        self.locs = locs
        self.launcher = models["rn_ip_leader_launcher_gui"]
        self.editor = models["rn_ip_leader_gui"]
        # The status 22 line is its own top-level window; its window ``visible`` is the condition.
        self.no_ruler = get(models["rn_ip_leader_no_ruler_gui"], "visible")
        self.enabled = get(get(self.editor, "triggers"), "rn_ip_leader_apply_click_enabled")

    def fresh(self, *listed: str, ruler: str | None) -> LeaderVM:
        """Return a VM whose player lists ``listed`` and is ruled by ``ruler``.

        Args:
            listed: The country's character list.
            ruler: ``country_leader``, or None.

        Returns:
            The VM, editor closed, epoch :data:`EPOCH`.
        """
        vm = LeaderVM(self.effects, self.triggers)
        vm.characters(*listed, ruler=ruler)
        vm.nations[OWN].vars["rn_ip_epoch"] = Decimal(EPOCH)
        # CAPIE 1.7: the Characters list draws the game's own portraits (no generated table).
        vm.nations[OWN].vars["rn_capie_api"] = Decimal(9)
        return vm

    def status(self, vm: LeaderVM) -> str | None:
        """Return the localisation key the leader status line shows.

        Args:
            vm: VM.

        Returns:
            The key of the first matching branch of ``RN_IP_STATUS``, or None.
        """
        for key, _, text in self.locs["RN_IP_STATUS"]:
            if key == "text" and vm.condition(next((v for k, _, v in text if k == "trigger"), [])):
                return str(get(text, "localization_key"))
        return None


def _rulers(lead: Leader) -> int:
    """One ruler in the list (the base game) and a duplicate-token ruler (KaiserreduX).

    Args:
        lead: Inputs.

    Returns:
        Number of cases.
    """
    cases = 0
    for listed, ruler in (
        (("POL_leader", "POL_general"), "POL_leader"),
        (("POL_namesake", "POL_general"), "POL_ruler"),
    ):
        vm = lead.fresh(*listed, ruler=ruler)
        root = vm.nations[OWN]
        vm.click(lead.launcher, "rn_ip_leader_open_click")
        assert "rn_ip_leader_open" in root.flags, ruler
        assert root.vars["rn_ip_leader_identity"] == Ref(ruler)
        assert root.arrays["rn_ip_leader_target"] == [Ref(ruler)]
        assert not vm.condition(lead.no_ruler)
        assert vm.condition(lead.enabled), "Apply is enabled for the pinned ruler"
        vm.apply(lead.editor)
        assert vm.renames == [ruler], (ruler, vm.renames)
        assert "rn_ip_leader_open" not in root.flags, "a successful Apply closes the editor"
        assert root.vars["rn_ip_cd_leader_until"] > VM_TODAY, "the leader cooldown starts"
        assert "rn_ip_status_err" not in root.vars
        cases += 1
        # The Characters list (legacy tab): the ruler first, then the non-ruling characters.
        vm.temp = {}
        vm.run("rn_refresh_chars")
        assert root.arrays["rn_chars_all"][0] == Ref(ruler)
        rest = sorted(r.tag for r in root.arrays["rn_chars_all"][1:])
        assert rest == sorted(c for c in listed if c != ruler)
        cases += 1
    return cases


def _no_ruler(lead: Leader) -> int:
    """No ruler: the editor stays closed, the launcher says why, the next click clears it.

    Args:
        lead: Inputs.

    Returns:
        Number of cases.
    """
    vm = lead.fresh("POL_namesake", ruler=None)
    root = vm.nations[OWN]
    vm.click(lead.launcher, "rn_ip_leader_open_click")
    assert "rn_ip_leader_open" not in root.flags
    assert root.vars["rn_ip_status_err"] == STATUS_NO_RULER
    assert vm.condition(lead.no_ruler), "the launcher shows status 22"
    assert lead.status(vm) == "RN_IP_ERR_NO_RULER"
    assert root.vars["rn_ip_epoch"] == EPOCH, "nothing opened"
    # Another editor takes its place at once, and clearing the status hides the line.
    root.flags.add("rn_pp_open_own")
    assert not vm.condition(lead.no_ruler), "hidden while the portrait editor is open"
    root.flags.discard("rn_pp_open_own")
    assert vm.condition(lead.no_ruler)
    vm.run("rn_ip_status_clear")
    assert not vm.condition(lead.no_ruler), "hidden once the status is cleared"
    vm.click(lead.launcher, "rn_ip_leader_open_click")
    assert vm.condition(lead.no_ruler)
    vm.temp = {}
    vm.run("rn_refresh_chars")
    assert root.arrays["rn_chars_all"] == [Ref("POL_namesake")], "no ruler, no leader row"
    vm.characters("POL_namesake", ruler="POL_ruler")
    vm.click(lead.launcher, "rn_ip_leader_open_click")
    assert "rn_ip_status_err" not in root.vars
    assert not vm.condition(lead.no_ruler)
    assert "rn_ip_leader_open" in root.flags
    return 2


def _ruler_changed(lead: Leader) -> int:
    """The ruler changes while the editor is open: refused (9), nobody is renamed.

    Args:
        lead: Inputs.

    Returns:
        Number of cases.
    """
    cases = 0
    for still_leads in (False, True):
        vm = lead.fresh("POL_namesake", ruler="POL_ruler")
        root = vm.nations[OWN]
        vm.click(lead.launcher, "rn_ip_leader_open_click")
        vm.nations["POL_ruler"].leader = still_leads
        vm.nation("POL_successor", leader=True)
        root.ruler = "POL_successor"
        assert not vm.condition(lead.enabled), "Apply is disabled: the pin no longer rules"
        vm.apply(lead.editor)
        assert vm.renames == [], still_leads
        assert root.vars["rn_ip_status_err"] == ERR_TARGET
        assert "rn_ip_leader_open" in root.flags, "a refused Apply keeps the editor open"
        assert "rn_ip_cd_leader_until" not in root.vars
        cases += 1
    return cases


def run_leader_cases(
    effects: dict[str, Any], models: dict[str, Any], triggers: dict[str, Any], locs: dict[str, Any]
) -> int:
    """Run the pencil, Apply and Characters list cases.

    Args:
        effects: Source and legacy effects.
        models: Source scripted GUI models.
        triggers: Source scripted triggers.
        locs: Source scripted localisation.

    Returns:
        Number of cases.
    """
    lead = Leader(effects, models, triggers, locs)
    return _rulers(lead) + _no_ruler(lead) + _ruler_changed(lead)


def run_leader_mutation(
    effects: dict[str, Any], models: dict[str, Any], triggers: dict[str, Any], locs: dict[str, Any]
) -> None:
    """Check that the leader cases reject a ruler found in the character list.

    Args:
        effects: Source and legacy effects.
        models: Source scripted GUI models.
        triggers: Source scripted triggers.
        locs: Source scripted localisation.
    """
    caught = False
    try:
        run_leader_cases({**effects, "rn_ruler_get": LIST_RULER}, models, triggers, locs)
    except AssertionError:
        caught = True
    assert caught, "leader cases accept a ruler from the character list"


__all__ = ["run_leader_cases", "run_leader_mutation"]
