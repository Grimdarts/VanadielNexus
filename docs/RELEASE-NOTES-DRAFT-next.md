# Vana'diel Nexus (next update) — draft

2.9.0 shipped 2026-12-13; its notes are in `docs/archive/`.

Addon 1.18.15, GearSwap framework 1.2.37. Live-tested by Jason 2026-12-13 to 2026-12-16 (running list O1-O12).

## Overlays: Nexus draws them itself

Turn each one on in **Settings**. All of them are off until you do, they share one set of themes, and each can be
dragged where you want it. If you used the old addon for one of these, Nexus stops loading that addon while its own
version is on.

- **Enemy target bar.** Name, level and HP of your target, for enemies and, if you like, players and NPCs. Drag the
  whole box; it stays up with menus open (or hides in menus, your choice) and goes away after a kill.
- **Skillchain box.** Opens when a weapon skill lands and lists every weapon skill of yours that closes the chain,
  colored by the skillchain it makes, with a WAIT / GO! cue and sound. On a mage job the box switches to a **burst
  look** as soon as the chain lands: the burst elements glow around the box (Astral Halo, Ember Veil, Crystal
  Lattice, or Off). The timer, time bar and border turn orange for the last two seconds. **Skillchain box size** goes from 50 to 150%.
  Trusts' special moves show by name.
- **Info line.** Speed, height and pet distance in one line, as **Boxes with icons** or a **Thin strip**.
- **Player Bars and pet bar.** HP, MP and TP bars in the classic artwork or any theme, with sizes, and settings you
  can import from another character.
- **Party Bars.** TP numbers on the game's own party list, or a **Compact** or **Wide** panel. When a member is
  ready for a weapon skill, the yellow box shows their TP.
- **G13 overlay.** New **Keycaps** and **Flat and compact** looks replace the old text grid. It needs G13 controls
  on (G13 controls page → Turn Controls on), then Alt+F12 shows it.
- **Clean screen key.** Press it once to hide the Nexus overlays and again to bring them back.

## Small in-game tools

**Settings → In-game tools**, each off until you turn it on:

- **AzureSets only when needed.** Nexus loads AzureSets on BLU main or /BLU and unloads it on every other job.
- **Accept invites from.** A list of names whose party invites are accepted for you.
- **Find items in chat.** With Nexus open, `//vn find <part of a name>` lists where matching items are: count,
  character, bag and how old the scan is. It shows up to 8; add more of the name to narrow it down.

## Other changes

- **Treasury lists.** **Settings → Treasury → Edit Treasury lists…** edits the pass, lot and drop lists, and warns
  before you drop something.
- **FFXI keys on Hotkeys.** The Hotkeys page shows which keys FFXI already uses and warns before you override one.
- **Inventory: Export CSV** saves your items as a spreadsheet file.
- **Addon pages.** An addon that describes its own controls gets its own page in Nexus, with its own sidebar icon,
  for as long as it is loaded.
- **Light themes:** small words stay readable, and dark text stays crisp on bright buttons.

## Fixes

- Changing job no longer loads an old addon that a Nexus feature you turned on replaces (saved layouts could do it).
- The Settings descriptions under some checkboxes were hidden under the next dropdown.
- Party TP numbers return to the game's party list when you switch back from a panel look.
- The Info line speed reading was cut off at two-digit speeds.

## Credits

XIVPetBar and EnemyHUD are credited in the notices.
