# Vana'diel Nexus 2.11.0 — draft (for the owner to read before release)

2.10.0 shipped 2026-12-16; its notes are in `docs/archive/`. Addon 1.18.22, GearSwap framework 1.2.40.
Fill in anything tonight's test changes before release.

## Turn addons on or off for each character

**Addons & Plugins** has a row for each character on every addon, Nexus and Windower alike. A second character no
longer has to load everything the first one runs. Choices are saved and come back when you log in again.
Ticking or unticking a box loads or unloads the addon on that character right away; the boxes replace the old
Load and Unload buttons, and **Reload** reloads the addon on every online character that has it ticked.

## Pick a font for each overlay

Every Nexus overlay's font choice now shows in game, not only in the preview: Enemy Target Bar, Skillchain box,
Info line, Player Bars and Party panel. "Follow app default" uses the font in **Shared Overlay Defaults**.

## Enemy bar: new looks

- Pick a look in **Addons & Plugins → Enemy Target Bar**: Current panel, Framed (with Aether Crystal, Forged Brass
  and Carved Runestone), Classic FFXI, Classic FFXIV, Classic FFXIV-Legacy, or **Same as Player bar**.
- **Show box behind enemy bar**: turn it off to have the name, bars and icons sit straight on the game.
- **Enemy bar health always red**: keeps the enemy's HP bar red at any health instead of green → gold → red.
- Buff and debuff icons now come from the same icon pack as your own (XI-View HD through XIPivot, if you use it).

## Real item icons in the app

The item popup, the Sets gear grid and Inventory show each item's in-game icon, read from your own EquipViewer
addon folder (nothing extra to download). Items without an icon keep the plain slot badge.

## G13

- G13 overlay settings live on **G13 Controls**, with a live preview: size, see-through and font now reach the game.
- Subjob actions show under scopes like "SMN (all subjobs)", in their own group.
- On /RUN, "Next rune" is easy to find.

## Hotkeys

Everything the G13 list offers can go on a keyboard hotkey too: job modes, runes, steps, Quick Draw, Ready moves,
Blood Pacts, ninjutsu shortcuts, and Windower addon commands (Parse reset, Treasury lot all, Home Point warp and more).

## Pages tidied up

- **Item popup**: stats grouped in a 2×2 grid.
- **Sets**: base set first, then each mode's sets in rotation order (and the order no longer shuffles itself); a
  tabbed right-hand panel; Compare Swaps in columns beside the gear grid.
- **Skillchain Calculator** reads left to right, strongest chains first.
- **Addons & Plugins** (renamed): one card per addon with a checkbox, description and settings that open in place, a
  live preview for overlays, and Nexus addons on their own tab. **Settings** keeps only app settings.
- **Layout** only places overlays, with a Nexus Overlays section.
- **Wishlist & Goals**: Goals moved here from JSE & PREMA.
- **Guide Upgrades**: drop-downs under the search bar, clearer set names, plain source descriptions.
- **TheBrain**: shows online characters by default, with pinned characters on top.
- Text buttons like "Add action…" now look like buttons; page names in title case; the window keeps its size and
  position between launches.

## Updating

After the app updates: **Setup → Install** the Nexus addon, then `//lua reload vanadielnexus` in each game window.
In **Settings → GearSwap framework** click **Update** (your old one is backed up), then `//gs reload`.
