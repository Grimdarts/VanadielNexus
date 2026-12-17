# Running live-test list (next update, after 2.10.0)

Started 2026-12-17, the day after 2.10.0 went out. The full list from 2.5.0 through 2.10.0, with every check, result
and fix, is in `docs/archive/LIVE-TEST-RUNNING-LIST-2.10.0.md`. The numbers below (S = suggestion, I = small note)
are the same as there, so you can look up the history of any item.

The owner's plan: **finish building first, then test everything in one session**, one check at a time. Rare edge
cases are left to the automated tests. Claude adds every new sheet here as work lands. Ideas found while testing go
in "Suggestions"; small fixes can join this update, bigger ones go to the next.

## Before the session

1. Close the desktop app. Only one Vana'diel Nexus can run at a time (shared ports).
2. Refresh the test app's data from your real data: Claude backs up `VN-app\data`, then copies
   `VanadielNexus\data` over it.
3. Start `%USERPROFILE%\Games\VN-app\VanadielNexus.exe`, update the GearSwap framework and the Nexus addon from the
   app, then `//gs reload` in game.

## What this update holds

Picked by the owner from the list below (Claude fills this in once he chooses).

| # | Item | Who | State |
|---|---|---|---|

## Test sheets

None yet.

## Open items carried over from 2.10.0

### Page cleanup and Hotkeys (the owner: plan S40 before new features)

| # | What | Notes |
|---|---|---|
| S40 | Page-by-page deep dive with the owner: formatting, layout, wording | One or two pages per update, Hotkeys first, then World Map |
| S38 / I36 | Show the game's own key assignments on Hotkeys and warn when a bind would override one | One of the first fixes (owner) |
| S41 | Next rune hard to find on /RUN (Add action… hides it unless Job says the main job) | With S40 |
| S42 | Everything the G13 list offers is also on Hotkeys | App part first, addon actions second |
| S43 | Add action… and other text-only buttons don't look pressable | With S40 |
| S48 | G13 controls: subjob actions hidden under "SMN (all subjobs)" scope | With S40-S42 |
| S39 | One wording style for labels across the app | With S40 |

### Addons page redesign (design talk first)

| # | What | Notes |
|---|---|---|
| S47 | Settings for each addon vs settings all addons share | Design talk |
| S44 | Info line: size setting, each reading can split into its own pill | |
| S45 | Choose overlays per character (alts draw nothing nobody watches) | Matters most for Blunt's multibox |
| S46 | Character pills: mark a main, drag into order | Small-medium |
| S49 | G13 overlay polish (cut-off header) and colors by action type | Design talk with S47 |
| S50 | Recast countdowns on the G13 overlay keycaps | Plan with S49 |
| S51 | Setting for how many `//vn find` results show | Small |
| — | Font choices (8 Windows fonts, one main + per overlay) | Decided 2026-12-13, not built |

### Overlays still to come (`ADDONS-INTO-NEXUS-PLAN.md`, `docs/designs/skillchain-overlay.md`)

| # | What | Notes |
|---|---|---|
| SC3 | Skillchains party from the page: owned weapons, skill levels, Close with covers everyone | Slice 3 |
| SC4 | Plans in game: Use in game, plan strip, Off plan | Slice 4 |
| S35 | Share a skillchain plan with the party + vote | Slice 6, needs friends running Nexus |
| SC8 | Swap: Skillchains/EnemyHUD off for good after a few sessions | Slice 8 |
| S17 | Debuff timers (Phase 5): three looks decided | Biggest field test |
| S37 | Chain log: what each player used and the damage | Later |
| O11 | Multibox stutter/memory check with burst glows | Blunt tests it |

### Gear, sets and framework

| # | What | Notes |
|---|---|---|
| S13 | Framework covers every job as well as the best community files | A few jobs per batch |
| S31 | Ring and earring sides consistent across every job file | Agent job; owner picks who |
| S19 | Typed AzureSets commands don't switch the macro page | Framework |
| S3 | Kiting-set-missing line should say what to do | Small, framework |
| S52 | No personal name in the pinned framework Lua comments | Next framework version |
| I19 | Sort framework chat messages into problem (red) vs status colors | Owner asked for it |
| I10 | Move old hand-typed `rema_weapons` / `jse_by_job` records to an archive file | Owner: after the update |

### Maps and world

| # | What | Notes |
|---|---|---|
| S24 | Warp points in the zone you're in | Medium-large (data) |
| S25 | Your character's marker on the zone map, moving live | Large |
| I18 | Map settings table editor | Owner to decide |

### Inventory and loading

| # | What | Notes |
|---|---|---|
| S7 | Use items straight from Satchel/Sack/Case in the field | `INVENTORY-MOVES-PLAN.md` M4-M5; check what shipped |
| I6 | Loading crystal barely spins while the main window builds | Look at moving heavy first loads |
| I32 | Close warning | Owner: doesn't hold a release |

### Rendezvous Point ideas (wait on decision NOVA-20261212-01)

| # | What |
|---|---|
| S27 | Gear Guide set gaps and upgrade priorities (start with RDM casting sets) |
| S28 | Best set I can build with my gear |
| S29 | What can I get in this zone or event? |
| S30 | Materials and RP still needed (start with JSE) |
