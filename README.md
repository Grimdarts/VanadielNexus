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
| **JSE & PREMA** | JSE armor by job and REMA weapons, with progress cards. An upgrade guide beside the table shows each item's next step and a materials checklist counted from your bags. |
| **Inventory** | Every item across all bags and characters, with stacks rolled up, items split across bags flagged, and anything you're tracking marked. Refreshes from the game or imports a CSV. |
| **Wishlist & Goals** | Gear you want, where it drops and what it costs. Item names autocomplete from the game's own equipment list, BG-Wiki / FFXIAH / FFXIclopedia links import in one paste, items you already own are flagged, and anything can become a tracked goal. The **Goals** tab holds your own goals with progress; goals can count an item straight from your inventory. |
| **Sets** | Every set in your GearSwap job file, read the way GearSwap reads it, grouped by what it's for and drawn as the in-game 4×4 equipment grid. Each slot says whether you own the piece in a bag GearSwap can equip from, have it stored away, own it on another character, or don't have it. Swap pieces in and compare stats before changing anything. Your own hand-written Lua is never changed; jobs set up with the app's GearSwap framework can be filled from the guides, auto-built from your bags and edited from this page. |
| **Guide Upgrades** | Recommended gear sets for all 22 jobs (522), compared against one character's saved inventory. Pick a set by what it's for (idle, TP, a weapon skill, fast cast, cures…). Each slot says whether you're ready, own it in the wrong bag, need the right augments or a second copy, or are missing it. Save sets as targets with your own augment or bag notes; corrected guides never change a saved target until you review and accept the update. **Fill GearSwap set…** sends a guide set to the Sets page. |
| **Skillchain Calculator** | *Preview.* Set up a party of one to six players with their weapons, weapon skills and, for SCH, BLU, SMN, BST and PUP, their chain spells and pet moves. See every skillchain the party can make, or the shortest routes to the one you want, with the magic burst elements at each step. Knows Prime and Aeonic weapon skills from your exact weapon. |
| **World Map** | Every zone on one map, grouped by region and era. Pick where you are and where you're going and it draws the route step by step. **Zone map** opens that zone's maps (NM, elemental, gathering and fishing spots, every floor), fetched from FFXIclopedia once and kept on your PC; about 190 zones so far. |
| **Addons & Plugins** | All your addons and plugins with descriptions, what starts with the game, load / unload / reload, and a settings editor for each addon (switches, numbers, colors) that backs up before saving. **Scan for updates** checks addons against their GitHub source and updates only changed files, never your saved settings. A **My Addons** tab helps you write and install your own addons. |
| **Layout** | Arrange every addon window that draws on the game screen, on a picture of your screen or in game (`//vn layout`). Each job keeps its own layout, windows move when you change job, and an addon can be shown on some jobs and hidden on others. |
| **Hotkeys** | Put the GearSwap framework's actions on keys in plain words: switch idle or TP gear, lock weapons, use Echo Drops, a warp ring, cast a spell. Press the key you want, or click it on the on-screen keyboard (six sizes, from full size down to 60%). Keys can be for every job or just one. Other tabs show the keys the game, Windower, addons and your own job files already use, with real clashes marked, and a job-file key can move into Nexus in one click. Nothing is saved until you press **Apply**, which keeps a backup and loads the keys in game straight away. |
| **G13 Controls** | *Optional.* For Logitech G13 owners: a picture of the keypad where you put spells, abilities, weapon skills and addon actions on G1–G22 for each job, give the M1–M3 pages your own names, and turn Controls on or off (see [Optional integrations](#optional-integrations)). |
| **Settings** | Windower folder, text size, default wiki site, the GearSwap framework (install, update, add jobs), where your data lives, and updates. |

Right-click any item on JSE & PREMA, Sets, Wishlist, Inventory or Guide Upgrades to open it on BG-Wiki, FFXIAH or FFXIclopedia; **Settings** picks the site that double-click (on Inventory and Guide Upgrades) and the Open wiki buttons use.

## What's new in 2.4.0

- **A new Hotkeys page.** Pick an action in plain words, press the key you want (or click it on the on-screen
  keyboard) and press **Apply**. The keys work in game straight away, only while the chat line is closed, so they
  never get in the way of typing. Keys can be for every job or one job, the page warns before you take a key the
  game or another file already uses, and nothing is lost if you close the app or switch characters before
  applying. The search also finds spells, abilities, weapon skills and items to put on a key. Needs the GearSwap
  framework; without it the page still shows every key in use.
- **Weapon Sets.** Name the weapon pairs you use and switch with one key (Win+F8, or Win+Shift+F8 for dual wield
  sets). The set you pick stays locked on; Default hands weapons back to your sets. Dual wield sets only show when
  your subjob can dual wield, and in a fight spells and abilities never change your weapons, so you keep your TP.
- **New sidebar order:** JSE & PREMA, Inventory, Wishlist, Sets, Guide Upgrades, then the rest as before.
- **G13 Controls:** name your M1–M3 pages (for every job or one job), a **Turn Controls on/off** button in the
  toolbar, and a **Controls start on** box that remembers your choice across logins.
- **A clearer update window** with the full release notes, scrolling, and **Update now** / **Later** buttons.
- **Sets:** Auto-Build offers empty Town, Kiting and utility sets when no guide covers them; **New set…** uses
  checkboxes with Select all / Clear all; the mouse wheel over a dropdown you haven't clicked scrolls the page.
- **JSE & PREMA:** Artifact and Relic armor now go to +4 (Empyrean stays at +3).
- **Fixes:** the game no longer freezes when you drag the in-game G13 picture; on /NIN or /DNC your full Engaged
  set goes on under the DW set (and Idle under Town); the CP mantle comes off when CP mode goes off; a half-finished
  inventory scan can't replace your saved inventory.
- **GearSwap framework 1.2.19:** plain-English chat lines, one bad hotkey is skipped instead of stopping your
  profile, your Hotkeys page keys, warp and teleport rings on a key, a smaller in-game G13
  picture, named G13 pages, new weapon routes for RUN (Epeolatry Aftermath 3), BLU (Tizona Aftermath 3),
  SAM (Dojikiri) and DRK (great swords), and new optional SMN sets (idle sets per avatar and per spirit, Ifrit pact accuracy,
  and an Engaged Perpetuation switch that is off unless you turn it on; Burning Strike and Flaming Crush always
  use your Hybrid set).

Earlier versions: see the [releases page](https://github.com/Grimdarts/VanadielNexus/releases).

## Coming next

- A cleaner, more visual Skillchain Calculator, then live skillchains: an in-game display of what's open on your
  target, how long the window lasts, what closes it and what to burst.
- World Map endgame pass: Sortie floor maps and the missing Dynamis and Abyssea maps.
- G13: the G13 screen showing status, timers and the Vana'diel clock for every job.
- More weapon routes in the GearSwap framework, starting with Summoner.
- A simpler Guide Upgrades page with the 4×4 gear grid.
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

The gear guides are a snapshot from a set date, with links to their sources. Owning the base item doesn't mean
you have the path, rank or augments a guide asks for, so Guide Upgrades marks those pieces for you to check.

### Optional integrations

The **G13 Controls** page is for Logitech G13 owners whose characters use the app's GearSwap framework
(Settings → GearSwap framework). Pick a key, pick an action, and **Save & Apply** updates your running game
without a `//gs reload`. **Set up G13 keys…** writes the Windower keys the G13 needs, and you own that file
afterwards. **Rename page…** gives M1–M3 your own names, and **Controls start on** decides whether the G-keys are
on when you log in. Without a G13 the page simply waits, and every other page works normally. Details:
[player guide → G13 Controls](docs/USER-GUIDE.md#g13-controls).

## Credits

Made by Grimdarts with a team of AI coding assistants:

- **Claude** (Anthropic, Claude Code): the app, integration and releases.
- **Nova** (OpenAI Codex): the GearSwap framework, the job files and the Skillchain Calculator.
- **Vesper** (Google Antigravity / Gemini): the gear popup, the G13 Controls editor, the 2.3.0 live testing and
  fixes, and the first version of the app.

Title font: [Cinzel](https://github.com/NDISCOVER/Cinzel) (SIL Open Font License). Final Fantasy XI is a
trademark of Square Enix; this is an unofficial fan project and isn't affiliated with Square Enix or Windower.
