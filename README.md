<p align="center"><img src="docs/screenshots/icon.png" width="128" alt="Vana'diel Nexus icon"></p>

# Vana'diel Nexus

A companion app for **Final Fantasy XI** players using **Windower 4**. Run it on a second monitor or
alt-tab to it: it tracks the gear you have and the gear you're chasing, counts the materials you
already hold across every bag and character, and keeps your Windower addons, their settings and your
key bindings in one place.

It can also draw overlays in the game: party bars, an enemy bar, a skillchain box, a damage board, live stats, bag
space and loot pop-ups. Every overlay is off until you turn it on, and each can be on or off per character.

![JSE & PREMA page](docs/screenshots/gear.png)

## What it does

| Page | What you get |
|------|--------------|
| **JSE & PREMA** | JSE armor, necklaces and earrings by job, and REMA and Prime weapons, with progress cards. An upgrade guide beside the table shows each item's next step and a materials checklist counted from your bags. |
| **Inventory** | Every item across all bags and characters, with stacks rolled up, items split across bags flagged, and anything you're tracking marked. Refreshes from the game, and imports or exports a CSV. |
| **Wishlist & Goals** | Gear you want, where it drops and what it costs. Item names autocomplete from the game's own equipment list, BG-Wiki / FFXIAH / FFXIclopedia links import in one paste, items you already own are flagged, and anything can become a tracked goal. The **Goals** tab holds your own goals with progress; goals can count an item straight from your inventory. |
| **Sets** | Every set in your GearSwap job file, read the way GearSwap reads it, grouped by what it's for and drawn as the in-game 4×4 equipment grid. Each slot says whether you own the piece in a bag GearSwap can equip from, have it stored away, own it on another character, or don't have it. Swap pieces in and compare stats before changing anything. Your own hand-written Lua is never changed; jobs set up with the app's GearSwap framework can be filled from the guides, auto-built from your bags and edited from this page. |
| **Guide Upgrades** | Recommended gear sets for all 22 jobs (522), compared against one character's saved inventory. Pick a set by what it's for (idle, TP, a weapon skill, fast cast, cures…). Each slot says whether you're ready, own it in the wrong bag, need the right augments or a second copy, or are missing it. Save sets as targets with your own augment or bag notes; corrected guides never change a saved target until you review and accept the update. **Fill GearSwap set…** sends a guide set to the Sets page. |
| **Skillchain Calculator** | Set up a party of one to six players with their weapons, weapon skills and, for SCH, BLU, SMN, BST and PUP, their chain spells and pet moves. See every skillchain the party can make, or the shortest routes to the one you want, with the magic burst elements at each step. Filter by who opens, who closes and what you want to burst, save parties by name, and copy a route for party chat. Knows Prime and Aeonic weapon skills from your exact weapon. |
| **Combat Parser** | Live damage for your party or alliance: totals, damage per second, weapon skills, accuracy, skillchains, bursts and defense, with a chart and an in-game board. Export for Discord, game chat, CSV or JSON. |
| **World Map** | Every zone on one map, grouped by region and era. Pick where you are and where you're going and it draws the route step by step. **Zone map** opens that zone's maps (NM, elemental, gathering and fishing spots, every floor), fetched from FFXIclopedia once and kept on your PC; about 190 zones so far. |
| **Addons & Plugins** | The Nexus overlays, each with its own settings and live preview, and all your Windower addons and plugins: turn each on or off per character, edit settings (with a backup first), see commands, and **Scan for updates** against GitHub. A **Treasury** tab edits that addon's Pass, Lot and Drop lists. |
| **Layout** | Arrange every overlay and addon window that draws on the game screen, on a picture of your screen or in game (`//vn layout`). Each job keeps its own layout, windows move when you change job, and an addon can be shown on some jobs and hidden on others. |
| **Hotkeys** | Put the GearSwap framework's actions on keys in plain words: switch idle or TP gear, lock weapons, use Echo Drops, a warp ring, cast a spell. Press the key you want, or click it on the on-screen keyboard (six sizes, from full size down to 60%). Keys can be for every job or just one. Other tabs show the keys the game, Windower, addons and your own job files already use, with real clashes marked, and a job-file key can move into Nexus in one click. Nothing is saved until you press **Apply**, which keeps a backup and loads the keys in game straight away. |
| **G13 Controls** | *Optional.* For Logitech G13 owners: a picture of the keypad where you put spells, abilities, weapon skills and addon actions on G1–G22 for each job, give the M1–M3 pages your own names, turn Controls on or off, and show the keys in game with recasts (see [Optional integrations](#optional-integrations)). |
| **Settings** | Windower folder, nine app themes, text size, default wiki site, the GearSwap framework (install, update, add jobs), where your data lives, and updates. |

Right-click any item on JSE & PREMA, Sets, Wishlist, Inventory or Guide Upgrades to open it on BG-Wiki, FFXIAH or FFXIclopedia; **Settings** picks the site that double-click (on Inventory and Guide Upgrades) and the Open wiki buttons use.

## What's new in 2.12

- **Combat Parser:** a live damage board in game and a full page in the app.
- **Party Bars, redesigned:** new layouts and styles, with optional job icons, buffs and casting.
- **Stats Overlay and Bag Readout:** the stats you pick for each job, and the space left in your bags.
- **Loot Pop-ups:** see drops as they happen and click to cast lots. Nothing is lotted without your click.
- **Nine themes** for the app, and the same size scale on every overlay.
- **Skillchain Calculator:** longer chains, more filters and saved parties.
- **For multiboxers:** turn each addon on or off per character, and put your characters in the order you like.

Full notes for every version: [releases page](https://github.com/Grimdarts/VanadielNexus/releases).

![Party Bars settings with a live preview](docs/guide/party-bars.png)

**Known limits** are listed in the player guide:
[Known limits and what's next](docs/USER-GUIDE.md#known-issues-and-whats-next).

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
app and addon updates on GitHub, and to download a zone map the first time you open it.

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
