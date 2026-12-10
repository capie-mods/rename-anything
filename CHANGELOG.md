# Rename Anything changelog

Change notes of the Rename Anything Steam Workshop item (`mod/`). `tools/release/release.py`
turns the section of the version in `mod/descriptor.mod` into the Workshop change note
(BBCode). Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.5.1] - 2026-11-20

- Marked as made for Hearts of Iron IV 1.20. Needs CAPIE 1.7.2 or newer: 1.7.2 supports the 1.20.0.0 game build, 1.7.3 the 1.20.1.0 build, 1.7.4 the 1.20.2.0 build.

## [0.5.0] - 2026-11-15

- Names can be up to 64 characters long instead of 32: country name and adjective, leader name,
  party names, faction name, and the names of subjects, states and cities typed in the text
  field. Some vanilla names, such as the Polish "BBWR" country name, have more than 32
  characters, and renaming those failed with "Name not accepted: up to 32 characters". Needs
  CAPIE with the 64-character limit; with an older CAPIE the editors still refuse names over 32
  characters (the red line then says 64). The text field keeps its width, so a very long name can be wider than the field while you
  type.
- New, needs CAPIE 1.7.1: the flag and portrait pickers list the flags and portraits of the game
  you are playing, with every loaded mod: KaiserreduX, Kaiserreich, The New Order, Millennium
  Dawn, The Road to 56 and others. Open the picker and choose "This country" or "All"; page with
  the arrows (the double arrows go to the first and the last page). Image portraits of mods such
  as KaiserreduX's leaders can be chosen too.
- A chosen flag or portrait is stored by its name, not by its place in a list, so saves and
  multiplayer games stay valid when other players or later versions have other mods.
- New, needs CAPIE 1.7.1: the Cities tab lists a state's cities from the game you are playing,
  with the names the game shows (also names set by other mods or events). Press "Cities" in a
  state's panel on the map or on the States tab.
- New, needs CAPIE 1.7.1: the Characters list shows each character's own portrait, also for
  leaders that a mod creates during the game.
- Without CAPIE 1.7.1 the lists are the base game's, as before; in a new game the first flag or
  portrait picker you open asks once for "This country" or "All". In a total conversion the
  flag, portrait and city lists say that CAPIE 1.7.1 is needed for that mod's flags, leaders and
  cities.
- Works better with total conversions such as Kaiserreich, KaiserreduX, The New Order, Millennium
  Dawn and Old World Blues. Lists that come from the base game are no longer offered there: the
  Cities tab, the flag list and the portrait list say they are not available with this mod
  instead of showing cities, flags and leaders of the base game. Renaming countries, leaders,
  parties, states and cities and every "Restore" keep working.
- With a mod that changes the base game's map (such as The Road to 56), only the city lists are
  turned off; flags and portraits stay.
- A state or country that the lists do not know shows the same message instead of an empty or
  wrong list.
- No more error log lines when another mod removes countries of the base game.
- For total conversions, Rename Anything has to load after them. The Workshop version already
  does.
- When CAPIE has stopped after an error, every editor now says "CAPIE stopped after an error.
  Save, then restart the game." instead of asking you to open the editor again, which could not
  help. Needs CAPIE 1.7.1; with an older CAPIE you see the old message.
- Fixed: in KaiserreduX and its submods (such as "Miracles on Vistula") the leader pencil did
  nothing. These mods create the ruler once per ideology with the same name, and the mod looked
  for the ruler among characters where the game lists only one of them. The leader editor, the
  portrait picker, a subject's leader and the Characters list now take the ruler the game shows.
  Limit: the rename applies to the character that rules now; after a change of ideology another
  of those characters rules with the old name, so rename it again. A country without a ruling
  leader now says so on the pencil instead of doing nothing.
- No more error log lines for the flag list's ideology checks in a total conversion with its own
  ideologies (KaiserreduX logged about 4,000).

## [0.3.0] - 2026-11-01

- New, needs CAPIE 1.6: country colours on the map. Open the "Colour" tab of the country name
  editor or the flag picker; for another country, "Change map colour" in its Diplomacy view or
  "Map colour" in a subject's flag picker. Then Apply. The name and the flag do not change.
- 90 colours to pick from, grouped by hue, with a row of the great powers' own map colours.
- Red, green and blue can be changed by 1, 10 or 50, and the code under the preview shows the
  exact colour as #RRGGBB.
- Type a colour code: six hex digits such as 1E5AA0, or red, green and blue such as 30 90 160.
  Use the keypad in the picker or your keyboard. A wrong code shows what is wrong and is not
  applied.
- For a subject: "My colour" gives it your country's current colour; "Reset" brings back its
  own colour. "Reset" works for your own country too, and a change of the country's form of
  state also brings its own colour back.
- New game rule "Rename Anything: Country map colour": own country and subjects (default),
  own country only, any country (the host), or off. Colours follow the rename cooldown.

## [0.2.1] - 2026-10-28

- Fixed: opening the Characters tab wrote up to 100,000 lines to the game's error.log. It now
  writes none.
- Fixed: about 1,800 characters showed the unknown portrait in the Characters tab, mostly
  characters from DLC. A DLC portrait shows when you own that DLC; without it you see the
  unknown portrait, as elsewhere in the game.
- The portrait list has 10 more leader and general portraits (from Together for Victory, Death
  or Dishonor, Waking the Tiger and Man the Guns, which every player now has). The Anniversary
  Pack portraits are no longer offered: the game cannot check that DLC, which caused an error.
- Portraits you already chose stay as they are; the portrait list may start from the first
  entry again.

## [0.2.0] - 2026-10-28

- HOI4 1.19.4.0: the features that need CAPIE work again with CAPIE 1.5.1, which supports the
  new game build.
- New game rule "Rename Anything: rename cooldown": no cooldown, 1, 5 (default), 15 or 30 days
  between two renames of the same kind. It applies to every rename type.
- The Characters tab shows a small portrait next to every character (base-game characters;
  characters from other mods show the game's unknown portrait).
- The flag and portrait lists and the city lists follow HOI4 1.19.4.0 (19 more flags, one more
  portrait, two more cities). Flags and portraits already chosen in a saved game stay as they are.
- Fixed: 69 portraits from South American countries showed as blank cells; portraits that need a
  DLC are listed only with that DLC.
- Fixed: renaming a subject's country needed an up-to-date CAPIE but did not check for it;
  "Restore name" on a country without a custom name no longer sends a news event.

## [0.1.0] - unreleased

- First Workshop release: rename countries, leaders, parties, factions, states and cities in
  game, with cooldowns and game rules for who may rename what.
- With CAPIE: free-text names typed in place, custom country flags from the game's catalogue.
- Without CAPIE: the on-screen keyboard editor.
- Not declared multiplayer-compatible yet.
