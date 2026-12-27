# Vana'diel Nexus 2.12.0

The biggest update so far: a combat parser, party bars, a stats readout, a bag readout and loot pop-ups in game, plus
themes for the app. Every new overlay is **off until you turn it on** in **Addons & Plugins**, and each can be on or off
per character.

## Combat parser

- A live damage board in game, and a **Combat Parser** page in the app with a chart and details for each player.
- The clock stops by itself between fights and starts again on the next hit. Start, Pause and Reset are on the board too.
- Only one character does the counting, so a second character isn't slowed down. You pick which one.
- Export for Discord, game chat, CSV or JSON, or send one summary line to party or linkshell. Nothing is posted by itself.

## Party bars, redesigned

- New **Stacked** and **Wide** layouts sit over the game's own party list, in several styles. **Numbers only** is still there.
- Optional extras: job headpiece icons, each member's buffs, and what they are casting.
- Members in another zone show the zone's name.
- A member who is `/anon` shows a diamond instead of a job icon, because the game hides their job.

## Stats Overlay

- Accuracy, attack, defense, haste, Dual Wield needed, Store TP, damage taken and many more. Pick the stats, where each one
  sits, the style and the colors, for each job.
- Numbers marked `~` are estimates. `~partial` means a buff's exact strength isn't known.
- Save the buff gear of players you group with, such as an Idris, so their buffs are counted properly.

## Bag Readout

Space in each bag, colored green, orange or red as it fills, and your gil. You choose the bags and when the colors change.

## Loot Pop-ups

- See what dropped as it drops. Click an item to cast lots, or use the small Pass button. **Nothing is lotted without your
  click.**
- They show who holds the high lot and who won.
- `//vn loot` brings back what is still in the pool.
- New **Treasury** tab: edit the Pass, Lot and Drop lists of the Treasury addon, if you use it. The pop-ups don't need it.

## Themes for the app

Nine themes in **Settings**: Nexus, Vana'diel, Gunmetal, Crimson, Emerald, Amethyst, Midnight, Parchment and Frost. A
checkbox there keeps the app and the overlays on the same theme.

## Overlays

- **One size scale:** 100% now means the same on every overlay, and each has its own size. Your current sizes are kept.
  Click the number beside a slider to type an exact size.
- **Enemy bar:** countdowns on debuffs, and a separate length for the HP bar. Countdowns use the basic durations, without
  gear or merits. A debuff whose length can't be known shows no number.
- **Info line:** any reading can be split off and placed on its own.
- **Docking:** the parser board and G13 overlay can tuck into a screen edge. Click the tab, or use `//vn dock parser` and
  `//vn dock g13`.
- Stats, bags and loot pop-ups can each hide while a game menu is open. The game counts a fight as a menu too.
- Previews in the app now follow every setting.

## G13 and GearSwap

- The G13 overlay has recast countdowns, keys colored by action type, and a tidier header that fits at small sizes. Its box
  can be turned off.
- Picking a weapon skill on **G13 Controls** shows which of your other bound ones it chains with, and tells you when your
  job or level can't use an action.
- **Job Status Panel:** job details in game, such as ninja tools and shadows.
- **Custom modes:** add your own modes on the **Sets** page and give them gear.
- Utsusemi pulls ninja tools from the Satchel and opens a toolbag when you run out.
- Chat messages from Nexus show the part that changed in color.

## Skillchain Calculator

- Longer chains, and filters for the opener, the closer and the Magic Burst element.
- **Everyone takes part**, **No back-to-back turns** and **Rest 2 steps**.
- It remembers your party and settings, saves parties by name, and copies a route as one line for party chat.

## Also new

- **JSE & PREMA** tracks each job's necklace and earring.
- Addons have a details panel with their settings and in-game commands, and show which characters have them loaded.
- **Character pills, for multiboxers:** the row of character names at the top of the app can be put in any order by dragging.
  Right-click one to set it as your main; it gets a star and always comes first.
- Trusted names for automatic invites are now a proper list.
- Closing the window keeps Nexus running by the clock. Right-click its icon to quit, or turn this off in **Settings**.

## Fixes

- The quiet enemy level check stays out of chat, also with Battlemod.
- `//vn layout` tells you to pick the character in Nexus when a different one is selected.
- Scrolling a page no longer changes a slider or dropdown you pass over.
- Fixed a crash when closing an addon's details after saving.

## Updating

After the app updates: **Setup → Install** the Nexus addon, then `//lua reload vanadielnexus` in each game window.
In **Settings → GearSwap framework** click **Update** (your old one is backed up), then `//gs reload`.

Addon 1.24.9, GearSwap framework 1.4.7.
