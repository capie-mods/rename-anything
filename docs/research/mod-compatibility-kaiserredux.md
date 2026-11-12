# Mod compatibility: Rename Anything on KaiserreduX (and other total conversions)

Research note, 2026-11-01. Untracked, not committed.

- RA: `rename-anything-wt-030`, branch `ra-0.3.0` (0.3.0 RC).
- CAPIE: `capie-wt-api8`, branch `api8-layers` (1.6.0 RC, API 8).
- KaiserreduX (KRX) is Workshop item 2076426030.
- Game: HOI4 1.19.4.0.

**Direction set by the maintainer during this research.** RA must work with any total-conversion mod without a patch or a generated build for each mod. So option (a), a compatibility patch for each mod, is ruled out. Option (b), running the generator for each mod, is only a developer tool. The recommendation (section 5) is built on (c), runtime catalogs read through CAPIE, and (d), graceful degradation. The static vanilla catalogs stay only as a fallback or cache.

## A. Top finding: on KRX, RA is unloaded by `replace_path` because of load order

**Live session (maintainer, 2026-11-01).** The playset was KaiserreduX, Rename Anything (dev) and CAPIE (dev), all loaded. RA showed nowhere in the game. error.log had zero lines mentioning `rn_`, `rename` or `capie`. That is what happens when RA's script files are never read: no parse errors, no hooks.

The user confirmed what was missing:

- the CAPIE main-menu mark;
- RA's game rules in the game rules screen;
- every rename option in game.

That matches A.2 (the game rules, decisions, scripted GUIs and effects folders were unloaded) and A.6 (KRX's `frontendmainview.gui` wins over the dev CAPIE copy).

### A.1 HOI4 load-order rules

Source: the community wiki text bundled with the hoi4-modding plugin, `modding_documentation.txt:241-255, 466-482`.

- **Order:**
  1. Base game.
  2. DLC folders, by internal ID.
  3. The user directory.
  4. Mods, **sorted by the file name of the user-side descriptor** in `Documents/Paradox Interactive/Hearts of Iron IV/mod/*.mod`, compared character by character. Later mods win on identical paths.
- **The launcher playset order and the order in `dlc_load.json` are not used.**
- **`dependencies = { "Mod name" ... }`** in a descriptor forces this mod to load **after** every listed mod. Matching is by the `name=` value. The wiki says it "doesn't make this mod require the listed mods". It also ensures "any `replace_path` within the dependency mod will leave this mod's files untouched" (`:469`).
- **`replace_path = "dir"`** unloads every file already loaded from `dir` at main-menu indexing time, meaning files from the base game and from mods earlier in the order. It does not touch files from mods loaded later. It is not recursive: subfolders are kept (`:473-474`).
- **Files loaded by direct link** (a sprite's `texturefile`, flags loaded by name) are not affected. `replace_path = "gfx/flags"` "will not change anything" (`:478`).

### A.2 Why the live session fails

The user-side descriptors sort as follows (ASCII):

- `capie.mod` < `rename_anything_dev.mod` < `ugc_2076426030.mod` (KRX).

So KRX loads last, and its `replace_path` unloads every RA file in these 10 folders:

| Folder replaced by KRX | RA files lost |
|---|---|
| `common/scripted_effects` | 29 (all RA logic, catalogs, CAPIE contract `rn_capie_v1.txt`) |
| `common/scripted_guis` | 8 (every RA window and in-place hook) |
| `common/scripted_localisation` | 12 |
| `common/scripted_triggers` | 10 |
| `common/decisions` | `rn_entry_layout.txt` |
| `common/decisions/categories` | `rn_entry_layout.txt` (the RA decision category) |
| `common/game_rules` | `rn_rules.txt`, `rn_feature_rules.txt` |
| `common/on_actions` | 4 |
| `common/scripted_diplomatic_actions` | `rn_inline_subjects.txt` |
| `events` | `rn_rename_events.txt` |

The following RA files survive, because no TC replaces their folders: `interface/*.gui` and `*.gfx`, `gfx/interface/rename_anything/*`, and `localisation/*`. They are inert without the script.

- CAPIE dev (`capie.mod`) is not hit by this, since it ships only `interface/` and `localisation/`.
- CAPIE's own script contract lives in RA's files, so it is gone too.

### A.3 Exposure in other total conversions

These are the `replace_path` entries that hit RA folders, taken from each Workshop `descriptor.mod`:

| Mod (ugc id) | RA folders it replaces |
|---|---|
| Kaiserreich (1521695605) | All 10 above (74 `replace_path` lines) |
| KaiserreduX (2076426030) | All 10 above (87 lines) |
| Old World Blues (2265420196) | decisions, decisions/categories, on_actions, scripted_effects, scripted_localisation, scripted_triggers, events |
| The New Order (2438003901, installed) | events, on_actions, decisions, decisions/categories, scripted_guis, scripted_effects, scripted_triggers, scripted_localisation |
| Millennium Dawn (2777392649) | events, decisions, decisions/categories, scripted_effects, scripted_localisation, scripted_triggers, scripted_diplomatic_actions |
| The Road to 56 (820260968) | None (only `history/states`, `map/strategicregions`) |
| The Road to 56 RP (2790635823) | None (purely additive) |

### A.4 With the published Workshop items

The released RA is `ugc_3819937546.mod`, and that string sorts after every `ugc_1…`, `ugc_2…` and `ugc_3[0-7]…` descriptor. So **the Workshop RA already loads after KR, KRX, OWB, TNO and MD.** The failure is specific to the dev descriptors (`rename_anything_dev.mod`, `capie.mod`), which sort before every `ugc_` file.

It is fragile, though:

- Any total conversion whose Workshop ID string sorts higher than `3819937546` loads after RA and would unload it. That covers every TC published after RA, and old short IDs such as `ugc_820260968` (R56, harmless today) or `ugc_8…` and `ugc_9…` items.
- A local or non-Steam copy of RA (`rename_anything.mod`, `r…` < `u…`) fails exactly like the dev build.

### A.5 Generic fix (no per-mod build)

1. **`dependencies` in RA's descriptor** (both `descriptor.mod` and the launcher copy), listing the TCs that replace script folders:
   - `dependencies = { "Kaiserreich" "KaiserreduX" "Old World Blues" "The New Order: Last Days of Europe" "Millennium Dawn: A Modern Day Mod" … }`
   - This is a curated list of names, not a build. It is the documented mechanism for submods.
   - Risks to test:
     - whether the launcher warns about listed mods that are missing (the wiki says they are not required);
     - names that change between versions (match the exact `name=`);
     - the list needs updating when a new TC appears.
   - CAPIE's switch item needs the same entries if it ever ships script.
2. **Dev descriptors:** name them so they sort after `ugc_`, e.g. `zz_rename_anything_dev.mod` and `zz_capie_dev.mod`, and add the same `dependencies`. That is enough to rerun the live KRX test today.
3. **Moving RA's files to folders no TC replaces is not possible.** Scripted effects, GUIs, triggers, localisation, decisions, game rules and on_actions are only read from their own folders. There is no include mechanism. Subfolders are also unusable: `replace_path` is not recursive, but HOI4 does not read nested subfolders of `common/scripted_effects` and the like as content (unverified). This is worth a one-line test only.
4. **Runtime detection, as a fallback for TCs not in the list:**
   - Script cannot detect its own absence.
   - **CAPIE** can: the DLL is loaded regardless of `replace_path`. If CAPIE sees no `rn_*` scripted effect, or no RA decision category in the database after load, it logs a clear line. It could also show a main-menu or console notice: "Rename Anything is loaded before <mod> and was unloaded by its replace_path; RA needs a dependency entry for <mod>". CAPIE can read the active mod list and descriptors.
   - This is the generic safety net.

### A.6 CAPIE switch mod: `interface/frontendmainview.gui` collides with every TC's main menu

- CAPIE's switch item (`ugc_3819929471`, dev `capie_dev`) ships a full copy of vanilla `interface/frontendmainview.gui` with one added `capie_menu_mark` icon (dev copy is 18 343 bytes, vanilla 17 757; the diff is only the `# CAPIE BEGIN … END` block).
- KRX ships its own `frontendmainview.gui` (18 942 bytes, 476 differing lines, with `kx_logo_holder`, `kx_logo`, `kx_banners` and `version_label`).
- So do KR, OWB, TNO, MD, R56 and R56 RP: every TC checked has one.
- Same path means the whole file is taken from whichever mod loads later:

| Setup | Winner | Result |
|---|---|---|
| Dev (`capie.mod` < `ugc_2076426030.mod`) | KRX | KRX menu intact. No CAPIE mark. |
| Workshop (`ugc_3819929471` > `ugc_2076426030`) | CAPIE | **KRX's menu is replaced by vanilla's plus the mark.** KRX logo, banners and version label are lost. It may also break KRX menu features if its GUI references them. |
| Workshop CAPIE with R56 (`ugc_820260968` > `ugc_3819929471`) | R56 | No mark. |

Fixes:

- Do not ship a `frontendmainview.gui` override. Let the CAPIE DLL draw or indicate its status natively, or put the mark in a new GUI file that does not replace any vanilla file. Main-menu windows from other files are not shown, so the honest answer is native drawing or no mark.
- Otherwise, accept "no mark with TCs" by giving the switch item a `dependencies` list so TCs load later. Note that this is the opposite of what RA needs.
- Do not add `dependencies` to the CAPIE switch item to load after TCs. That makes it win and break their menus.

## 0. Method

`scratchpad/xcheck.py` (session scratchpad, not in the repo) builds the file view HOI4 sees for "vanilla + KRX". It honours KRX's `replace_path` list. It then compares every vanilla-derived item that RA ships with that view:

- tags in `original_tag =` and `tag =`;
- `is_character` tokens;
- state IDs and VP provinces;
- flag and portrait texture paths;
- file paths;
- vanilla sprites used by RA's `.gui` files.

A run with an empty mod folder is the baseline. It shows 0 missing flags and tags. The 483 and 1674 portrait textures it reports as missing are DLC textures, not KRX effects.

The user's playset at the time of writing was `dlc_load.json`: `ugc_2076426030.mod` (KRX), then `rename_anything_dev.mod` (identical to `mod/`, same hash of `rn_char_portraits.txt`), then `capie.mod`. A live session with that playset started at 17:18. Its error.log findings will be added below when the maintainer sends them (section 6).

## 1. What breaks or misbehaves on KRX

### 1.1 KRX replaces whole folders that RA ships files into (load order is critical; see section A)

> **Corrections from section A, which override the text below:**
>
> - The order is by descriptor file name or `dependencies`, not the playset order.
> - KRX also replaces `common/game_rules` and `events`. That makes 10 RA folders, not 8.
> - The `gfx/flags` replacement does not unload direct-link textures.

KRX's `descriptor.mod` has 88 `replace_path` lines. These cover folders RA writes into:

- `common/scripted_effects`, `common/scripted_guis`, `common/scripted_localisation`, `common/scripted_triggers`
- `common/decisions`, `common/decisions/categories`
- `common/on_actions`, `common/scripted_diplomatic_actions`
- `gfx/flags`, `portraits`
- `common/characters`, `common/countries`, `common/country_tags`
- `history/countries`, `history/states`, `common/names`

RA has files in eight of these:

- `mod/common/scripted_effects/*` (29 files)
- `scripted_guis/*` (8), `scripted_localisation/*` (12), `scripted_triggers/*` (10)
- `decisions/rn_entry_layout.txt`, `decisions/categories/rn_entry_layout.txt`
- `on_actions/*` (4), `scripted_diplomatic_actions/rn_inline_subjects.txt`

`replace_path` hides the folder's files from vanilla and from mods loaded before KRX. When RA loads before KRX, every RA effect, GUI, decision category, game rule, on_action and event disappears, and RA is dead. This is exactly the live session.

- RA's descriptor (`mod/descriptor.mod:1-8`) declares no `dependencies`, so nothing enforces this order.
- The order comes from descriptor file names, not the playset (section A).

*Action:* section A.5.

### 1.2 File collisions

There are none apart from `descriptor.mod`:

- No RA path exists in KRX.
- Every RA file has an `rn_` or `rename_anything` prefix.

KRX does redefine 10 of the 20 vanilla sprites that RA's GUI files use. They are reskins, not breakages: `GFX_pol_leader_frame`, `GFX_pol_idea`, `GFX_pol_power`, `GFX_button_123x34`, `GFX_button_261x34`, `GFX_button_94x31`, `GFX_army_experience`, `GFX_navy_experience`, `GFX_edit_designer_notes_button`, `GFX_preset_button_save`.

### 1.3 GUI hooks

The RA windows attach with `parent_window_token = politics_tab`, `selected_country_view_diplomacy` and `selected_state_view`:

- `mod/common/scripted_guis/rn_in_place_ui.txt:9,37,88,126`
- `rn_flag_picker.txt:10,211`
- `rn_portrait_picker.txt:8,457`
- `rn_colour_picker.txt:10,281`
- `rn_inline_subjects.txt:11,56,100`
- `rn_inline_factions.txt:7`
- `rename_anything_scripted_gui.txt:369`

These are engine tokens, so the windows still appear. Their positions are hard-coded for the vanilla layout, and KRX overrides `countrypoliticsview.gui`, `countrydiplomacyview.gui`, `countrystateview.gui` and `topbar.gui` (33 vanilla `.gui` files in total). For example:

- Vanilla `leader_name` is at y = 262 (`interface/countrypoliticsview.gui:585`).
- KRX's is at y = 271 (`KRX interface/countrypoliticsview.gui:436`).
- RA's leader launcher sits at y = 242 and its editor at `x = 18 y = 262` (`mod/interface/rn_in_place_ui.gui:14,43`).

So the in-place leader and party buttons will be about 9 px off on KRX, and possibly over other KRX widgets. The decision category and the main windows (`rn_main_*_window`, no parent token) are unaffected, provided the load order is right.

### 1.4 Country tags: 183 vanilla tags RA references do not exist in KRX

- KRX defines 406 tags (its own `common/country_tags`, replaced). Vanilla defines 439.
- RA's generated script references 364 tags through `original_tag =` or `tag =`. 183 of them are not in KRX, including `SOV`, `YUG`, `RAJ`, `PAK`, `ISR`, `KAZ`, `SAX`, `WUR` and all `RK*`.
- First references:
  - `rn_char_portraits.txt:14` (AFA), `:4983` (SOV), `:5953` (YUG)
  - `rn_flag_catalog.txt:17` (ADU, inside `rn_fp_group_of`)
  - `rn_colour_catalog.txt:595` (ANU)

Effect:

- At load, a trigger with an undefined tag may write one error.log line per reference, up to about 700 lines. This is not confirmed; see section 6.
- At runtime these branches are dead code, which is harmless.
- The real problem is the reverse: KRX tags that vanilla lacks fall into group 0 ("none") in `rn_fp_group_of`, `rn_pp_group_of` and the colour catalog. Their own flag and portrait pools are empty, and only the "all" rule offers anything.

### 1.5 Characters: none of RA's 5322 tokens exist in KRX

- `rn_char_portraits.txt` holds 5322 `is_character` tokens. 0 of them exist in KRX.
- KRX's `common/characters` (replaced) holds only 264 static characters in 66 `KX_*.txt` files, mostly scientists (e.g. `KX_AUS.txt`: `AUS_Otto_Robert_Frisch`).
- Leaders, generals and advisers are created at runtime: there are about 14 000 `create_country_leader` occurrences in KRX `common`, `events` and `history/countries`.

Effect:

- No error.log spam. The `has_character` guard is silent (`tools/modgen/features/char_portraits.py:333-339`, Ghidra `3F2B10`).
- Every row of the Characters list shows the unknown portrait (value 0).
- The list itself works, because it is built with `every_character` (`mod/common/scripted_effects/rename_anything_effects.txt:72-78`), which is scope-based.
- Leader renaming and the portrait layer work on KRX characters, because both are character-scope.
- Correction (RA 0.5.0, from a save): KRX creates a ruler with one `create_country_leader` per ideology, all with the same name, so several characters share one token. The country's character manager is keyed by token, so `every_character`/`any_character` see one of them, often not the ruler, and `is_country_leader` is false for it: the leader pencil did nothing ("RN inline leader Open rejected: current candidates 0"). RA now reads the ruler from the country value `country_leader` (`rn_ruler_get` in `tools/inline_editor/common/scripted_effects/rn_inline_leader.txt`). Remaining limit: `set_character_name` renames only the ruling duplicate; after an ideology change another duplicate rules with the old name.

### 1.6 Flags: the catalog is vanilla artwork; KRX's flags are not offered

- The flag catalog sprites `GFX_rnf_<n>` and `GFX_rnfm_<n>` point at `gfx/flags/<stem>.tga` and `gfx/flags/medium/<stem>.tga` (`mod/interface/rn_flag_catalog.gfx:5-6`).
- KRX has `replace_path = "gfx/flags"`, and a file-view check counts 2170 of the 2206 large textures as hidden. Only 36 stems exist in KRX too.
- But the wiki states that `replace_path` does not affect textures loaded by direct link, and that `gfx/flags` replacement "will not change anything" (`modding_documentation.txt:478`). Sprite `texturefile`s and CAPIE's by-name flag load are direct links.
- So the expected result is that all 2206 entries still load, showing **vanilla artwork**. KRX's own file wins for the 36 shared stems. **To verify in game** by opening the picker preview on KRX. If the preview is blank, the file-view reading is right and CAPIE would mix sizes: per atlas, the large one fails closed to KRX's own flag while medium and small load the vanilla file (`capie-wt-api8/plugin/capie/src/features/country/flag_layer_hooks.hpp:5-16`).

Effect:

- **Picker:** vanilla flags, such as the vanilla German flags in a Kaiserreich world. They are applied as vanilla flags.
- **Not offered:** KRX's 3987 flag stems (3972 with a medium size). 3951 of them are not in the catalog.
- **Cosmetic tag snapshot:** KRX cosmetic tags are unknown to `rn_fp_cos_write` and `rn_fp_cos_match` (`rn_flag_catalog.txt:16687,17341`), so the snapshot stays absent. A custom flag then survives a KRX `set_cosmetic_tag`, unlike on vanilla.
- **Current flag:** `rn_fp_resolve_game` (`:2606`) can misreport which flag is current.

### 1.7 Portraits

- Portrait textures under `gfx/leaders` are not replaced (KRX replaces `portraits`, which holds generic portraits).
- So the 1153-entry portrait catalog loads exactly as on vanilla. There are 0 KRX overrides and 0 extra missing textures beyond the DLC baseline.
- The pools are vanilla people grouped by vanilla tag, so Germany offers Hitler in a Kaiserreich world.
- None of KRX's 2424 `GFX_Portrait*` sprites in `interface/*.gfx` are offered.
- The layer itself works with any sprite name (CONTRACT section 18, `capie-wt-api8/plugin/capie/CONTRACT.md:670-674`: "a sprite of a mod works the same as a vanilla one"; catalog indexes are forbidden).

### 1.8 States, VPs, cities

KRX ships its own map:

- `map/definition.csv` has 16 102 lines against vanilla's 13 414.
- The first about 10 000 provinces are identical.
- KRX has 1367 states (`history/states`, replaced); vanilla has 1081.

`rn_load_selected_state` (`mod/common/scripted_effects/rename_anything_generated_effects.txt:5`) has one `state = <id>` branch for each of the 1081 vanilla states, with vanilla VP provinces. On KRX:

- States 1082-1367 (286 states) have no branch, so the Cities tab shows nothing for them.
- 864 of the 1081 shared IDs have different VP lists. For example, state 1000 is vanilla `1896` and KRX `10472, 13671`; state 10 lost VP `402`.
- The Cities tab lists the wrong provinces, and renames go to provinces that are not VPs in KRX, so they are invisible on the map.

## 2. Flags from mods

- **How KRX does it:** flat `gfx/flags/<TAG>[_<COSMETIC>][_<ideology>].tga` with `medium/` and `small/` copies. CAPIE never needs the cosmetic list, only the stem.
  - **Counts:** 3987 large, 3983 medium and 3980 small files, against vanilla's 2207, 2222 and 2318. KRX ideologies are its own: `GER_totalist`, `GER_syndicalist`, `GER_radical_socialist`, `DKB_auto_rekom_national_populist`. So RA's hard-coded four vanilla ideologies (`flags.py` `IDEOLOGIES`) do not apply either.
  - **Cosmetic tags:** about 1224 defined in `common/countries/cosmetic.txt`, with 2655 distinct `set_cosmetic_tag` values (2947 in events, 955 in common, 31 in history) and 404 `drop_cosmetic_tag`.
  - **Other mods:** KR has 984 flags, MD 4474 (MD does not replace `gfx/flags`), R56 RP 817 (additive).
- **Generator against a merged view:** this would work technically.
  - The readers (`tools/modgen/features/flags.py:5-45`, `portraits.py`, `char_portraits.py`, `rncommon/game_data.py`) take one root folder.
  - A merged-view folder that honours `replace_path` (for example junctions built by a small tool) would produce a KRX catalog.
  - Under the maintainer's direction this is only a developer tool: one build per mod and per mod version, and stale indexes after every mod update.
- **What a runtime catalog needs:** the list of flag stems the running game can load. The game has no flag list; flags are probed by name (Ghidra review B4, `capie/docs/research/ghidra-review-2026-10-28.md:260-273`: `BuildFlagCandidates 1518DE0`, `LoadCountryFlag`). Two sources:
  1. **Virtual file system (VFS) listing:** list `gfx/flags/*.tga` through the game's VFS (PhysFS-style, mod-aware, honours `replace_path`), and keep stems that also exist in `medium/` and `small/`. This is the most direct source. Read-only, done once at load.
  2. **Candidate probing:** for each country, its tag times its cosmetic tags (when known) times the ideologies, tested with the texture lookup. This misses formable or unused flags.

  The cosmetic tags in use can be read from each country (the field that `has_cosmetic_tag` compares), so the snapshot no longer needs a static list.
- **Script and GUI side:** script cannot hold strings. So CAPIE would expose:
  - a count, read through `capie_*` variables or a console query;
  - per index, a packed stem (the same 3-char packing as CONTRACT 17.3), so RA can write `capie_cf_s` without a generated table;
  - per index, a display image.

  The grid cannot use generated `GFX_rnf_<n>` sprites for modded flags. Options:
  - a. CAPIE registers sprites `GFX_capie_flag_<n>` at runtime in the sprite database (port notes: sprite DB `3453090`/`3500ED0`, `sprite_find 2238DF0`);
  - b. the grid shows country flags through the native flag icon path (`BDD5B0`, value `0x12`, review R2). That covers only a country's current flag, so (a) is needed for a picker.

  **Multiplayer:** the catalog order must be identical on all machines. Sort stems by byte order, and include a hash of the list in the MP handshake (CONTRACT section 12). An index then means the same flag everywhere. Better still, RA stores the stem (it already does in `capie_cf_s`), never the index.

## 3. Leaders and portraits from mods

- **How KRX does it:** 2424 `GFX_Portrait*` sprites in `interface/*.gfx`. Textures live under `gfx/leaders/...` of the mod. 264 static characters reference them by sprite name (`portraits = { army = { large = GFX_Portrait_AUS_... } }`), and the rest are created at runtime.
- **Runtime creation, KRX counts by folder (events / common / history):**
  - `create_country_leader` 7946 / 3288 / 2783
  - `create_corps_commander` 507 / 213 / 2191
  - `create_field_marshal` 164 / 41 / 380
  - `create_navy_leader` 37 / 16 / 447
  - `generate_character` 0 / 5 / 52
  - `recruit_character` 0 / 0 / 263
- **Many of those use a direct texture path, not a sprite.** For example, `events/Abkhazia.txt:2272` has `picture = "gfx/leaders/ABK/Portrait_ABK_Aleksandr_Chachba.png"`. About 13 950 `picture =` values point at `gfx/leaders/...` paths, and `gfx/leaders` holds 9667 `.png` files. **CAPIE's portrait layer only takes `GFX_` sprite names (CONTRACT 18), so those portraits cannot be applied today.** API 9 needs either a texture-path variant of the layer or runtime sprite registration (the same mechanism as for flags).
- **For comparison:** KR and MD define characters in `common/characters` (about 7035 and 2775) and use `recruit_character` (7103 and 2242 in history). Their tokens exist, but they are not vanilla tokens. MD still has 3918 `create_country_leader` in `common`.
- **The token problem:** KRX creates nearly all its leaders with `create_country_leader` and similar effects, about 14 000 occurrences. These have no static token, so any token-based table (the RA char portrait chain, `has_character`/`is_character`) can never see them. A static catalog can still see their sprite names, because those are written in script. It cannot see which country uses them or when.
- **Runtime catalog through CAPIE:**
  - **Characters:** walk `gamestate+0x310` countries, then `CCountry+0xFF0` (character manager, `716D30`), then the sorted array `+0x28` (count `+0x34`, 16-byte `{token, character*}`). Resolve each portrait with the hooked `ResolvePortrait`, validated by `PortraitEntryValid 1438E40` (review B4).
  - **Portrait list for the picker:** the sprite database filtered by a prefix rule (`GFX_portrait*`, `GFX_Portrait*`, `GFX_leader*`) or by texture folder (`gfx/leaders/`), plus every sprite the walk above actually resolves.
- **Mini portraits:** no catalog is needed. Review R2 shows `image = "portrait"` in a character-scoped window or entry draws that character's portrait natively, with the game's fallback (`BDD5B0`, `B9B1F0`). If the in-game test confirms this, `rn_char_portraits.txt` (855 KB), `rn_char_portraits.gfx` (356 KB) and the DLC mapping can be deleted, and the feature works for every mod.

## 4. Options

| Option | Effort | Risk | MP safety | Verdict |
|---|---|---|---|---|
| (a) Patch for each mod (separate Workshop item) | M for each mod, recurring on every mod update | Stale on every mod update; N items to maintain | Good (static) | **Ruled out** by the maintainer |
| (b) Generator mode that builds a merged view, run by a player or modder | M once | Players run Python; builds differ between players, so mismatched indexes in MP | Poor unless everyone runs the same build | **Developer tool only** (testing, KRX baseline) |
| (c) CAPIE runtime catalogs (API 9) | L (B4 walk, VFS listing, runtime sprite registration, script exposure) | Native work on each game port; new pins | Good if read-only, sorted, hashed into the handshake, and RA stores names, not indexes | **Recommended as the target** |
| (d) Graceful degradation in RA script | S-M | Low | Good | **Do first; needed regardless** |

### (d) What RA should do now, before (c) exists

1. **Load order (section A.5):**
   - a `dependencies` list of the script-replacing TCs in RA's descriptor;
   - `zz_` names for the dev descriptors;
   - a CAPIE-side check that logs or shows "RA unloaded by <mod>'s replace_path" when the DLL finds no RA script (the script itself cannot detect its own absence).
2. **Unknown tag (group 0).**
   - Flag picker: offer the country's current flag family by probing stems derived from its tag (needs CAPIE). Without CAPIE, show a clear "no flags known for this country (mod content)" message instead of an empty grid.
   - Portrait picker: same message, and keep "all portraits".
3. **Flags in the static catalog:** only offer an entry when its large texture exists. Script cannot test that, so hide the vanilla catalog whenever CAPIE reports a catalog hash different from the vanilla one, or when a "foreign content" signal is set:
   - vanilla's tag count differs, or
   - a vanilla anchor tag such as `SOV` does not exist (`NOT = { country_exists = SOV }` is not enough; use `CAPIE: tag table size`).
4. **Never write a stem that the running game cannot load at all three sizes.** CAPIE should refuse a stem whose large, medium or small file is missing, instead of loading each atlas separately. That ends the mixed-size flags.
5. **Cosmetic snapshot:** when the cosmetic tag is unknown, CAPIE should take the snapshot itself from the country (native read). The custom flag then resets on any cosmetic change, as on vanilla.
6. **Cities and states:** when the selected state has no table row (ID above 1081), or the table is "vanilla" while the map is not, show "Cities: not available for this map" instead of wrong provinces.
7. **Characters list:** the unknown portrait is already graceful. Switch to `image = "portrait"` (R2) once tested.
8. **Load-time errors:** keep tags out of generated triggers where possible. For the colour, flag and portrait groups, dispatch on a CAPIE-provided tag index or on `rn_*` variables instead of `original_tag = XXX` literals.

### Which static data must become runtime-driven or mod-tolerant

| Data (file) | Today | Needed |
|---|---|---|
| Char portraits chain (`rn_char_portraits.txt`, `rn_char_portraits.gfx`) | 5322 vanilla tokens grouped by `original_tag` | **Delete** in favour of `image = "portrait"` (R2). Fallback: CAPIE writes the sprite name of the character to a variable. |
| Flag catalog (`rn_flag_catalog.txt/.gfx/.yml`, scripted loc) | 2206 vanilla stems, pools by tag, cosmetic snapshot table | **Runtime** (CAPIE VFS listing, packed stems, runtime sprites). Keep vanilla as a cache that is valid only when the catalog hash matches. |
| Cosmetic tag snapshot (`rn_fp_cos_write`, `rn_fp_cos_match`) | Static list of `set_cosmetic_tag` values | **Runtime**: CAPIE reads the country's cosmetic tag. |
| Portrait catalog (`rn_portrait_catalog.*`) | 1153 vanilla sprites by tag | **Runtime**: sprite DB listing plus B4 character walk. Store sprite names (already the contract). |
| State to VP table (`rn_load_selected_state`) | 1081 vanilla states, vanilla VPs | **Runtime**: CAPIE exposes a state's numeric ID and its VP provinces (map data, read-only). Script cannot compare a state scope with an ID. |
| City names (VP loc buckets, `rename_anything_scripted_loc.txt`) | `VICTORY_POINTS_<id>` keys from vanilla | Mod-tolerant: use the game's own province name getter when CAPIE gives the province, and do not pre-bucket by vanilla IDs. |
| Colour catalog natives (`rn_colour_catalog.txt`) | `tag = X` table of vanilla colours | Runtime read of the country colour (CAPIE colour layer already reads it), or "My colour" only. |
| Tag groups (`rn_fp_group_of`, `rn_pp_group_of`) | `original_tag` literals | Derived at runtime from the catalog (prefix match on the tag string). |

## 5. Recommended plan

0. **Now, a blocker for any TC test:**
   - rename the dev descriptors to `zz_*.mod`;
   - add `dependencies` (Kaiserreich, KaiserreduX, Old World Blues, The New Order: Last Days of Europe, Millennium Dawn: A Modern Day Mod) to RA's descriptor and test the launcher's reaction when they are absent;
   - stop CAPIE's switch item from overriding `interface/frontendmainview.gui` (section A.6).
1. **0.3.x (script only, small):**
   - in-game KRX test (section 6);
   - "not available for this mod" messages for group 0, unknown states and missing VPs;
   - test R2 `image = "portrait"` and, if it works, drop the char portrait chain.
2. **CAPIE 1.7 / API 9, "runtime catalogs", read-only, logic thread, sorted, hashed:**
   - flag stems (VFS listing, all three sizes required) with runtime sprites;
   - country cosmetic tag read for the snapshot;
   - portrait sprite list plus the character walk (B4), and a texture-path portrait variant (KRX `.png` leaders);
   - a self-check that RA's script is loaded (section A.5.4);
   - state ID and VP province accessor.

   Each list is exposed to script as a count plus packed names, and its hash goes into the MP handshake (CONTRACT section 12) so mismatched machines are detected.
3. **RA 0.4:**
   - use the runtime catalogs when `capie_ver` is 9 or higher;
   - keep the vanilla static catalogs as the fallback for no CAPIE and as a cache when the runtime hash equals the vanilla hash;
   - store names (stems, sprites), never indexes, in saved state.
4. **Developer tool:** a merged-view generator mode (b) for regression testing against KRX, R56, KR and MD. It is not shipped to players.

## 6. In-game test checklist (KRX + RA + CAPIE 1.6.0 RC)

- **Load order:** rerun with `zz_rename_anything_dev.mod` (or `dependencies = { "KaiserreduX" }`).
  - Expect the decision category, the game rules and every RA window to be present.
  - The current names reproduce the failure (confirmed live).
  - Also check the launcher's behaviour with a listed dependency that is not installed.
- **Main menu:**
  - with the Workshop CAPIE (`ugc_3819929471`), expect KRX's logo and banners to be gone and the CAPIE mark shown;
  - with `capie.mod` (dev), expect KRX's menu and no mark.
- **error.log:**
  - lines mentioning `rn_` files at load (undefined tags in `original_tag`/`tag`, about 183 tags);
  - "texture not found" for `gfx/flags/*.tga` when opening the flag picker;
  - no `is not a valid character` lines (guard).
- **Politics tab:** check the position of the leader and party launchers against KRX's moved `leader_name` (y 262 against 271).
- **Flag picker on a KRX-only tag:** expect an empty own pool.
- **Flag picker on GER:** expect vanilla flags in the grid. Check whether the large preview loads (direct-link rule, section 1.6). Apply one and compare the large, medium and small flag.
- **KRX cosmetic change** (an event that calls `set_cosmetic_tag`) while a custom flag is set: expect the custom flag to persist.
- **Portrait picker:** vanilla pool shown. Apply works on a KRX ruling leader.
- **Characters list:** all unknown portraits. Renaming works.
- **Cities tab:** a state with ID 1082 or higher shows nothing. A changed state (e.g. 1000) shows vanilla VPs.

**Live session findings (maintainer, 2026-11-01):**

- Setup: KRX, RA dev and CAPIE dev.
- RA was not visible anywhere.
- error.log had 0 lines with `rn_`, `rename` or `capie`.

This is explained by section A: KRX's `replace_path` unloaded RA's 10 script folders, because `rename_anything_dev.mod` sorts before `ugc_2076426030.mod`. The items above can only be tested after the load-order fix.

Other notes:

- No collision with KRX's own `common/scripted_effects/_rename_scripted_effects.txt` (`rename_state_effect`, different name).
- R56 ships `rename_state_party_faction` files with a different prefix, so no collision there either.
