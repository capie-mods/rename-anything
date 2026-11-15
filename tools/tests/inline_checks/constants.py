"""Paths, limits and error codes of the in-place editor test."""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
"""Repository root (three levels above ``tools/tests/inline_checks/``)."""

SOURCE = REPO / "tools" / "inline_editor"
"""In-place editor source that ``tools/gen.py`` copies into ``mod/``."""

MOD = REPO / "mod"
"""Generated mod folder."""

APPLY_QA = REPO / "probes" / "rn_inline_editor_apply_qa"
"""Retired fixture whose party buffer table must stay byte-identical to the source."""

GROUPS = [(1, "democratic"), (2, "communism"), (3, "fascism"), (4, "neutrality")]
"""Logical party group number and HOI4 base ideology group."""

GROUP_KEYS = ["DEMOCRATIC", "COMMUNISM", "FASCISM", "NEUTRALITY"]
"""Suffix of the per-group short-name localisation keys, in :data:`GROUPS` order."""

PAYLOAD_HASHES = {
    "rn_inline_payload.txt": "3034DEA7AD53BA51B64EF0321520F47CEA430DA6190B1BAF00A6ADFD256A03ED",
    "rn_inline_pair_payload.txt": (
        "0D637AA9554210A9D5182BD6E627B3226CB1A0769076F0442EA28EF2AD057F16"
    ),
}
"""SHA-256 (LF line endings) of the payload validators. They changed once, for the move from 32
to 64 code slots (unrolled slot copies, length bound ``< 65``); any other change is a mistake."""

BIG_ICON_SPRITES = {"GFX_edit_designer_notes_button", "GFX_preset_button_save"}
"""Vanilla sprites with 30x30 frames that ignore ``size`` and must use ``scale``."""

FONT_WIDEST = {"hoi_18": 11, "hoi_16mbs": 12}
"""Largest glyph advance in pixels over the 84-character alphabet (vanilla ``.fnt``)."""

LEADER_NAME = (18, 262, 173, 298)
"""Vanilla ``leader_name`` text box in the politics panel (left, top, right, bottom)."""

RULING_PARTY_INFO = (88, 305, 343, 365)
"""Vanilla ``ruling_party_info`` box in the politics panel."""

PIE_CHART_X = 270
"""Left edge of the vanilla party pie chart."""

ACTIONS_Y = 383
"""Top of the vanilla bottom decoration above the occupied/subjects/collaboration buttons."""

PANEL_WIDTH = 550
"""Width of the vanilla politics panel."""

RULES_ICON_X = 460
"""Left edge of the vanilla rules icon on the politics title line."""

TITLE_LINE_BOTTOM = 30
"""Lowest y the country pencil may reach to stay on the politics title line."""

MAX_NAME = 64
"""Transport limit of one name field in characters."""

FIELD_FIT_CHARS = 32
"""Characters of the widest glyph that fit the 356 px edit boxes. Longer names (up to
:data:`MAX_NAME`) are typed into the same box and scroll or clip there; the limit is by design
not a box of 64 widest glyphs (704 px), which does not fit the editor windows."""

VM_TODAY = 1000
"""``global.num_days`` used by every ApplyVM case."""

VM_EPOCH = 7
"""Opening epoch (and fresh command epoch) of the base ApplyVM state."""

REV_CAP = 999
"""Highest caption revision counter value; the native bridge refuses Apply at it."""

REASONS = ["EMPTY", "LONG", "CHAR"]
"""Status-line reasons in ``rn_ip_status_why`` order (1 empty, 2 too long, 3 character)."""

FIELD_LABELS = {
    "rn_ipc_name_label": "RN_IPC_LABEL_NAME",
    "rn_ipc_adj_label": "RN_IPC_LABEL_ADJ",
    "rn_ip_party_neutrality_short_label": "RN_IPP_LABEL_SHORT",
    "rn_ip_party_neutrality_long_label": "RN_IPP_LABEL_LONG",
}
"""Visible field labels of the two-field editors (design system) and their keys."""

LABEL_PITCH = 12
"""Height a field label adds above its frame (design-system editor grid)."""

STATUS_HEIGHT = 14
"""Height of the one-line status under the last field."""

STALE_SENTINEL = -1
"""Command epoch the bridge sends for a stale editor (reopening helps)."""

REFUSED_SENTINELS = {-2: 13, -3: 14, -4: 19}
"""Cause-coded command epochs (rev7: -2 no caption counter, -3 counter at 999; CAPIE 1.7: -4 CAPIE
stopped) and status codes."""

REFUSED_KEYS = {
    13: "RN_IP_ERR_NO_COUNTER",
    14: "RN_IP_ERR_RENAME_LIMIT",
    19: "RN_IP_ERR_CAPIE_STOPPED",
}
"""Status code of a cause-coded refusal and its status-line key."""

ERR_CLOSED = 7
"""Guard error: editor closed, legacy editor open or wrong country."""

ERR_EPOCH = 8
"""Guard error: missing or stale command epoch."""

ERR_TARGET = 9
"""Guard error: pin or party group does not match."""

ERR_CAPABILITY = 10
"""Country guard error: no fresh native country capability."""

ERR_COOLDOWN = 11
"""Guard error: the rename cooldown of this type is active."""

STATUS_NO_BRIDGE = 12
"""Status code shown when Apply arrived without the editor bridge."""

ERR_NATIVE = 1
"""Validator error: the native encoder rejected the field (ok = 0)."""

ERR_LENGTH = 4
"""Validator error: the length is outside 1..64 or not whole."""

ERR_CODE = 5
"""Validator error: a character code outside 1..84."""

Rect = tuple[int, int, int, int]
"""Rectangle as (left, top, right, bottom) in politics panel coordinates."""
