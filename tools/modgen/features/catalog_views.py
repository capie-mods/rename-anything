"""The CAPIE catalog views of Rename Anything (CAPIE API level 9): every CAPIE name in one place.

CONTRACT section 21 and CAPIE ``docs/contributing/api9-runtime-catalogs-spec.md`` (sections 4.1,
4.5, 5.1 and 11). This module has no dependencies inside :mod:`modgen.features`, so the
Cities and States tabs and the pickers can all import it.
"""

from __future__ import annotations

from dataclasses import dataclass

from modgen.common import VP_SLOTS

API_LEVEL = 9
"""CAPIE API level of the runtime catalogs (``capie_cap >= 9``)."""

CAPIE_RELEASE = "1.7"
"""CAPIE release that brings API level 9 (named in the messages)."""

SLOT_VALUE = "capie_v1_slot"
"""Value variable of a grid entry; CAPIE reads it as the clicked slot (spec 5.2)."""

SETS = (0, 1)
"""The two slot sets of a view (spec 4.4)."""

FLAG_PAGE = 10
"""Flags per runtime page: the static flag grid's 5 x 2 cells."""

PORTRAIT_PAGE = 6
"""Portraits per runtime page: the static portrait grid's 3 x 2 cells."""


@dataclass(frozen=True)
class View:
    """One catalog view: its CAPIE ids and how many slot sprites it declares."""

    mod: str
    """Mod id (``[a-z0-9]{1,12}``)."""

    view: str
    """View id (``[a-z0-9]{1,12}``)."""

    catalog: str
    """``flag``, ``portrait`` or ``vp``."""

    slots: int = 0
    """Slot sprites per set (the page size); 0 for a ``vp`` view, which has no sprites."""

    @property
    def model(self) -> str:
        """Return the scripted GUI key (the "model" CAPIE parses).

        Returns:
            ``capie_v1_cat__<mod>__<view>``.
        """
        return f"capie_v1_cat__{self.mod}__{self.view}"

    def action(self, verb: str) -> str:
        """Return the element name of an action button.

        Args:
            verb: ``flagown``, ``flag``, ``portraitown``, ``portrait``, ``vp``, ``first``,
                ``prev``, ``next``, ``last`` or ``pick``.

        Returns:
            ``capie_v1_cat__<mod>__<view>__<verb>``; its click selector adds ``_click``.
        """
        return f"{self.model}__{verb}"

    def sprite(self, slot_set: int, slot: int) -> str:
        """Return a slot sprite name.

        Args:
            slot_set: 0 or 1.
            slot: 0 .. ``slots - 1``.

        Returns:
            ``GFX_capie_v1_s__<mod>__<view>__<set>_<slot>``.
        """
        return f"GFX_capie_v1_s__{self.mod}__{self.view}__{slot_set}_{slot}"

    def preview(self, slot_set: int) -> str:
        """Return the preview sprite of a set.

        Args:
            slot_set: 0 or 1.

        Returns:
            ``GFX_capie_v1_s__<mod>__<view>__p<set>``.
        """
        return f"GFX_capie_v1_s__{self.mod}__{self.view}__p{slot_set}"

    def key(self, suffix: str | int) -> str:
        """Return a text key CAPIE answers for this view.

        Args:
            suffix: Slot ``k``, ``SEL``, ``PAGE`` or ``COUNT``.

        Returns:
            ``CAPIE_V1_T__<MOD>__<VIEW>__<suffix>``.
        """
        return f"CAPIE_V1_T__{self.mod.upper()}__{self.view.upper()}__{suffix}"

    def text_keys(self) -> list[str]:
        """Return every text key of the view that the mod reads.

        Returns:
            Row keys (one per slot, or :data:`~modgen.common.VP_SLOTS` rows for a ``vp`` view),
            then ``SEL``, ``PAGE`` and ``COUNT``.
        """
        rows = self.slots if self.catalog != "vp" else VP_SLOTS
        return [self.key(k) for k in range(rows)] + [self.key(s) for s in ("SEL", "PAGE", "COUNT")]


FLAG_OWN = View("rn", "fp", "flag", FLAG_PAGE)
"""Flag picker of the player's own country (politics view)."""

FLAG_SUB = View("rn", "fps", "flag", FLAG_PAGE)
"""Flag picker of another country (its diplomacy view)."""

PORTRAIT_OWN = View("rn", "pp", "portrait", PORTRAIT_PAGE)
"""Portrait picker of the player's own leader (politics view)."""

PORTRAIT_SUB = View("rn", "pps", "portrait", PORTRAIT_PAGE)
"""Portrait picker of another country's leader (its diplomacy view)."""

CITY_PANEL = View("rnct", "vp", "vp")
"""Cities of the state shown in the game's state view (the "Cities" button of RA's panel)."""

CITY_LIST = View("rnct", "st", "vp")
"""Cities of a state of the States tab (its "Cities" button)."""

VIEWS = (FLAG_OWN, FLAG_SUB, PORTRAIT_OWN, PORTRAIT_SUB, CITY_PANEL, CITY_LIST)
"""Every view; at most four per mod id (spec 3.3), so the cities use their own id ``rnct``."""

CITY_SOURCE = {CITY_PANEL: 1, CITY_LIST: 2}
"""``rn_vp_rt`` per city view: which view's text keys the Cities tab rows read."""
