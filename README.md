<p align="center"><img src="docs/screenshots/icon.png" width="128" alt="Vana'diel Nexus icon"></p>

# Vana'diel Nexus

A companion app for **Final Fantasy XI** players using **Windower 4**. Run it on a second monitor or
alt-tab to it: it tracks the gear you have and the gear you're chasing, counts the materials you
already hold across every bag and character, and keeps your Windower addons, their settings and your
key bindings in one place.

It is a normal desktop window, not an in-game overlay. In-game overlays stay as Windower addons; the app
installs, configures and reloads them for you.

![JSE & PREMA page](docs/screenshots/gear.png)

## What it does

| Page | What you get |
|------|--------------|
| **JSE & PREMA** | JSE armor by job, REMA weapons and your own goals, with progress cards. An upgrade guide beside the table shows each item's next step and a materials checklist counted from your bags. Goals can count an item straight from your inventory. |
| **Sets** | Every set in your GearSwap job file, read the way GearSwap reads it, grouped by what it's for and drawn as the in-game 4×4 equipment grid. Each slot says whether you own the piece in a bag GearSwap can equip from, have it stored away, own it on another character, or don't have it. Swap pieces in and compare stats before changing anything. Your own hand-written Lua is never changed; jobs set up with the app's GearSwap framework can be filled from the guides, auto-built from your bags and edited from this page. |
| **Guide upgrades** | Recommended gear sets for all 22 jobs (522), compared against one character's saved inventory. Pick a set by what it's for (idle, TP, a weapon skill, fast cast, cures…). Each slot says whether you're ready, own it in the wrong bag, need the right augments or a second copy, or are missing it. Save sets as targets with your own augment or bag notes; corrected guides never change a saved target until you review and accept the update. **Fill GearSwap set…** sends a guide set to the Sets page. |
| **Wishlist** | Gear you want, where it drops and what it costs. Item names autocomplete from the game's own equipment list, BG-Wiki / FFXIAH / FFXIclopedia links import in one paste, items you already own are flagged, and anything can become a tracked goal. |
| **Inventory** | Every item across all bags and characters, with stacks rolled up, items split across bags flagged, and anything you're tracking marked. Refreshes from the game or imports a CSV. |
| **Skillchain Calculator** | *Preview.* Set up a party of one to six players with their weapons, weapon skills and, for SCH, BLU, SMN, BST and PUP, their chain spells and pet moves. See every skillchain the party can make, or the shortest routes to the one you want, with the magic burst elements at each step. Knows Prime and Aeonic weapon skills from your exact weapon. |
| **World Map** | Every zone on one map, grouped by region and era. Pick where you are and where you're going and it draws the route step by step. **Zone map** opens that zone's maps (NM, elemental, gathering and fishing spots, every floor), fetched from FFXIclopedia once and kept on your PC; about 190 zones so far. |
| **Addons** | All your addons and plugins with descriptions, what starts with the game, load / unload / reload, and a settings editor for each addon (switches, numbers, colors) that backs up before saving. **Scan for updates** checks addons against their GitHub source and updates only changed files, never your saved settings. A **My Addons** tab helps you write and install your own addons. |
| **Layout** | Arrange every addon window that draws on the game screen, on a picture of your screen or in game (`//vn layout`). Each job keeps its own layout, windows move when you change job, and an addon can be shown on some jobs and hidden on others. |
| **Hotkeys** | Every key bind from the game, Windower `init.txt`, GearSwap job files and addons, with only real conflicts flagged (job files that never load together don't count). Change a key or turn a bind off, with a backup. |
| **G13 controls** | *Optional.* For Logitech G13 owners: a picture of the keypad where you put spells, abilities, weapon skills and addon actions on G1–G22 for each job (see [Optional integrations](#optional-integrations)). |
| **Settings** | Windower folder, text size, default wiki site, the GearSwap framework (install, update, add jobs), where your data lives, and updates. |

Right-click any item on JSE & PREMA, Sets, Wishlist, Inventory or Guide upgrades to open it on BG-Wiki, FFXIAH or FFXIclopedia; **Settings** picks the site that double-click (on Inventory and Guide upgrades) and the Open wiki buttons use.

## What's new in 2.3.0

- **GearSwap framework 1.2.1.** Settings sets up GearSwap for any of your characters and jobs, then keeps it up
  to date. It sits beside the GearSwap files you wrote yourself and never changes them. It adds Utility and
  Overlay sets (Kiting, Town idle, Obi / Orpheus, Max-TP earring, Lugra and more), job-specific rules,
  and a **GearSwap settings** window for features, lockstyle and macros.
- **Fill from Guide and Auto-Build.** Fill one set from a guide, or build every set for a job at once, using only
  gear you own. Weapons are left alone.
- **Swap and compare** on Sets: try pieces in a set and see every stat you gain and lose before anything is saved.
- **World Map** with zone maps, and the **Skillchain Calculator** (preview).
- **A new item popup** with plain-language details, your copies and augments, side by side on Sets.
- **G13 controls editor** for Logitech G13 owners, with a button that sets up the Windower keys for you.
- **Guide upgrades** grows to 522 recommended sets.
- Windower addon **1.7.0**. The app offers to update it from the Setup checklist.

Full notes are on the [2.3.0 release page](https://github.com/Grimdarts/VanadielNexus/releases/tag/v2.3.0).

## Coming next

- A cleaner, more visual Skillchain Calculator, then live skillchains: an in-game display of what's open on your
  target, how long the window lasts, what closes it and what to burst.
- World Map endgame pass: Sortie floor maps and the missing Dynamis and Abyssea maps.
- G13: one-click Controls on/off, nameable M-banks, and the G13 screen showing status, timers and the Vana'diel
  clock for every job.
- Hotkeys: put GearSwap framework mode and lock commands on F9–F12 without typing commands.
- A simpler Guide upgrades page with the 4×4 gear grid.
- Layout picks up windows you move in game.

**Known issues** are listed in the player guide:
[Known issues and what's next](docs/USER-GUIDE.md#known-issues-and-whats-next).

**New here? Read the [player guide](docs/USER-GUIDE.md).** It walks through setup, every page, the in-game
commands, where your data lives, and what to do when something doesn't connect.

## Install

1. Download `VanadielNexus.exe` from the [latest release](https://github.com/Grimdarts/VanadielNexus/releases/latest)
   and put it in its own folder (next to your `Windower4` folder works well).
2. Run it. The **Setup** checklist finds Windower, installs the small `VanadielNexus` Windower addon that
   lets the app see your character and bags, and can add it to your startup scripts.
3. In game, type `//lua load vanadielnexus` (or restart the game).

Windows may show a SmartScreen warning the first time because the exe isn't code-signed. Choose
*More info* then *Run anyway*.

A new install starts with an empty tracker; your gear, goals and wishlist are yours to add. Full walkthrough: [player guide → Install and first run](docs/USER-GUIDE.md#install-and-first-run).

**Updates:** the app checks GitHub when it starts and offers new versions. Only the exe is replaced;
your `data` folder is never touched.

**Your data stays on your PC.** Tracker, wishlist, inventory and settings live in the `data` folder next
to the exe, and every save keeps the previous copy as a `.bak`. The app only goes online to check for
app and addon updates on GitHub.

Requirements: Windows 10 or 11, Windower 4.

Guide data is a dated snapshot with source links; owning an augmentable base item does not certify
completion of a guide's path/rank/augment target.

### Optional integrations

The **G13 controls** page is for Logitech G13 owners whose characters use the app's GearSwap framework
(Settings → GearSwap framework). Pick a key, pick an action, and **Save & Apply** updates your running game
without a `//gs reload`. **Set up G13 keys…** writes the Windower keys the G13 needs, and you own that file
afterwards. Without a G13 the page simply waits, and every other page works normally. Details:
[player guide → G13 controls](docs/USER-GUIDE.md#g13-controls).

## Credits

Made by Grimdarts with a team of AI coding assistants:

- **Claude** (Anthropic, Claude Code): the app, integration and releases.
- **Nova** (OpenAI Codex): the GearSwap framework, the job files and the Skillchain Calculator.
- **Vesper** (Google Antigravity / Gemini): the gear popup, the G13 controls editor, the 2.3.0 live testing and
  fixes, and the first version of the app.

Title font: [Cinzel](https://github.com/NDISCOVER/Cinzel) (SIL Open Font License). Final Fantasy XI is a
trademark of Square Enix; this is an unofficial fan project and isn't affiliated with Square Enix or Windower.
