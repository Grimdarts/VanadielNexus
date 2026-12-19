# Vana'diel Nexus 2.11.0 — draft (for the owner to read before release)

2.10.0 shipped 2026-12-16; its notes are in `docs/archive/`. Addon 1.18.23, GearSwap framework 1.2.40.
Updated with the 12-18/12-19 test fixes; for the owner to approve.

## Turn addons on or off for each character

**Addons & Plugins** has a box for each character on every addon, Nexus and Windower alike. A second character no
longer has to load everything the first one runs.

- Ticking or unticking a box loads or unloads the addon on that character right away, quietly. The boxes replace
  the old Load and Unload buttons.
- Choices are saved and come back when you log in again.
- An addon that doesn't start with the game starts with every box unticked.
- **Reload** reloads the addon on every online character that has it ticked.

## Pick a font for each overlay

Every Nexus overlay's font choice now shows in game, not only in the preview: Enemy Target Bar, Skillchain box,
Info line, Player Bars and Party panel. "Follow app default" uses the font in **Shared Overlay Defaults**.

## Enemy bar: new looks

- Pick a look in **Addons & Plugins → Enemy Target Bar**: Original Nexus bar, Framed (with Aether Crystal, Forged Brass
  and Carved Runestone), Classic FFXI, Classic FFXIV, Classic FFXIV-Legacy, or **Same as Player bar** (which takes
  the Player bar's colours too).
- **Show box behind enemy bar**: turn it off to have the name, bars and icons sit straight on the game.
- **Enemy bar health always red**: keeps the enemy's HP bar red at any health instead of green → gold → red.
- Buff and debuff icons now come from the same icon pack as your own (XI-View HD through XIPivot, if you use it).

## Real item icons in the app

The item popup, the Sets gear grid and Inventory show each item's in-game icon, read from your own EquipViewer
addon folder (nothing extra to download). Items without an icon keep the plain slot badge.

## G13

- G13 overlay settings live on **G13 Controls**, with a live preview: size, see-through and font now reach the game.
- Subjob actions show under scopes like "SMN (all subjobs)", in their own group.
- Runes are easier to find: **Job Abilities → Runes & Wards** starts with Use Selected Rune, Next rune and the
  Select <rune> keys.

## Hotkeys

Everything the G13 list offers can go on a keyboard hotkey too: job modes, runes, steps, Quick Draw, Ready moves,
Blood Pacts, ninjutsu shortcuts, and Windower addon commands (Parse reset, Treasury lot all, Home Point warp and more).
An addon command only works on a character that has that addon loaded: tick it in **Addons & Plugins**.

## Pages tidied up

- **Item popup**: stats grouped in a 2×2 grid.
- **Sets**: base set first, then each mode's sets in rotation order (and the order no longer shuffles itself);
  **Compare Swaps** beside the gear grid with a stat list that fills the page; Needs Attention under the grid.
- **Skillchain Calculator** reads left to right, strongest chains first.
- **Addons & Plugins** (renamed): one card per addon with a checkbox, description and settings that open in place, a
  live preview for overlays, and Nexus addons on their own tab. **Settings** keeps only app settings.
- **Layout** only places overlays, with a Nexus Overlays section.
- **Wishlist & Goals**: Goals moved here from JSE & PREMA.
- **Guide Upgrades**: drop-downs under the search bar, clearer set names, plain source descriptions.
- Text buttons like "Add action…" now look like buttons; page names in title case; the window keeps its size and
  position between launches.
- Every divider you drag between two panels stays where you leave it, including a new one on the Windower Addons
  tab between the addons you can edit and the full list.

## Fixes

- No more small windows flashing open and shut while the app starts.
- Addon descriptions read from an addon's README show plain words, not link code, and no longer stop mid-sentence.
- **Setup** shows which Nexus addon version is installed and which one the app will install.
- Enemy bar, Framed with the box off: the name no longer sits on the line under it.

## Updating

After the app updates: **Setup → Install** the Nexus addon, then `//lua reload vanadielnexus` in each game window.
In **Settings → GearSwap framework** click **Update** (your old one is backed up), then `//gs reload`.
