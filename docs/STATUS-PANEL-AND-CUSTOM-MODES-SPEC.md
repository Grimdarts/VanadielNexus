# Job Status Panel and custom modes — spec

Owner request, 2026-12-20. Both parts are built in the same round. Reference: Gemini's handoff
`Hub/Projects/Vana'diel Nexus/2026-12-16T1937-ET__GEMINI__FFXI-GEARSWAP-JOB-HUD-OVERLAY__HANDOFF.md` and the
NextGames Ambuscade video (`https://youtu.be/BQKiGsO87Q4`), where a small panel near the player's gear info lists the
GearSwap modes and ninja tool counts. Gemini's notes assume Mote-based job files; this spec follows the Nexus
framework (`gearswap/PlayerSystem`) instead.

Status: **approved 2026-12-20** (decision CLAUDE-20261220-01, mockups in Hub `Page Review Screenshots/Status-Panel-2026-12-20`):
1 Look **C** (mode rows, On/Off toggles as chips that hide when off) · 2 NIN tools as **four full-name rows** plus a
spare-toolbags row and a shadows row (mockup option B) · 3 **`+ Add mode`** on each family header and right-click ·
4 weapon set name muted on the right of the header · 5 **all** Part 2a built-in values · its own Addons-page card.

## Why

1. The owner can never be sure which set a mode is in without typing `gs c ps status`. A small always-on panel
   shows every mode at a glance, and anything off its default stands out.
2. Each job has its own live numbers worth watching (ninja tools and shadows, runes, rolls).
3. Players want sets the framework does not offer yet (a Store TP engaged set, for example). Today the mode list
   per job is fixed in `PlayerSystem/jobs/<JOB>.lua` (`mode_order`), so a new value needs a framework release.

## What exists today (checked 2026-12-20)

- Mode families: `base_modes` in `core/managed_data.lua` (`Idle`, `Engaged`, `Casting`, `WS`, `CP`), plus `TH`,
  `DWTier` on dual-wield jobs, and each job's own families and values in `jobs/<JOB>.lua` `mode_order`
  (NIN: `Elemental`, `Proc`, `Futae`, nine `Engaged` values …). Saved defaults: `Settings.lua`
  `jobs.<JOB>.default_modes`. Commands: `gs c ps mode|cycle|toggle|status`.
- Routing is already generic (`core/routing.lua`, the `variant` block): a mode value `V` looks for `<base>.V`, lays
  it over `<base>`, and falls back to `<base>` when `<base>.V` has no set. **A new value needs no routing change.**
- The G13 overlay (`modules/g13_overlay.lua`) already draws with Windower `texts`, reads its look from
  `data/small-addons.txt` (`|g13,...|g13font,...|g13box,...|`), saves a per-character position, hides on Clean
  Screen and Layout, and docks. The status panel copies that plumbing rather than inventing its own.

## Part 1 — Job Status Panel (in game)

### Content

- **Header:** main job / sub job (e.g. `NIN / WAR`), optionally the weapon set name.
- **Modes:** one row per mode family the current job has, in the job's order: `Engaged  Haste30`, `Idle  Normal`,
  `WS  Normal`, `Casting  MagicBurst`, then job families (`Elemental  Hyoton`, `Futae  Auto` …). Custom values
  (Part 2) show like built-in ones.
- **Highlight:** a value that is not that family's default is drawn in the accent colour (Defensive, Accuracy,
  Kiting, TH on …). Defaults are drawn plain, so a normal setup reads calm.
- **Toggles:** `TH`, `Kiting`, `CP`, `Proc` and other On/Off families show only a short tag when on (e.g. a
  `TH Tag` chip), to keep the panel short. (Mockup question: chips vs rows.)
- **Job lines** (Part 1b): each job may add a few live lines through an optional `job.status_lines(ctx)` hook that
  returns `{label, value, tone}` rows. Jobs without the hook show modes only.

### Job lines, first round

| Job | Lines |
|---|---|
| NIN (first) | Tool counts in Inventory by type: Shihei, Shikanofuda, Chonofuda, Inoshishinofuda, plus spare toolbags in Satchel/Sack/Case. Colour: normal, yellow at or under `nin.tool_warning`, red at 0. Utsusemi shadows left (Copy Image buffs). |
| Others | Added after the owner approves the NIN panel, one job per small slice (RUN runes, COR rolls, RDM enspell/composure, BLU unbridled, PUP maneuvers …). |

### Behaviour

- Lightweight for multiboxing: redraw only on a mode change, job/sub change, buff change or an Inventory change
  (inventory counted at most once a second). No per-frame work.
- Hides with Clean Screen and the Layout screen, like the G13 overlay. Per-character position, drag to place, and a
  Layout entry. Edge-docking support is a later slice unless the owner asks for it now.
- Per-character on/off (Tiny can run without it). Off by default for new players.
- Commands: `gs c ps panel [on|off|toggle]`, `gs c ps panel reset` (back to the default spot).

### Settings in the app

A new card on the Addons page, beside the Target, Parser and G13 overlay cards (not inside In-Game Tools, which has
no font or size controls): on/off + per-character row, font (the same font list the G13 overlay offers), size,
see-through, "Show box behind status panel" (default on), and "Show job lines". The look follows the Nexus theme
like the other overlays. Settings travel to the game the same way as the G13 look (`data/small-addons.txt`, new
`|panel,...|` and `|panelfont,...|` parts; older addons ignore unknown parts).

## Part 2 — Custom modes and the built-in mode list

### 2a. More built-in values (every player gets these)

The owner wants the framework to cover every set a player would reasonably build. Proposed additions, for the owner
to confirm in the decision file (Nova checks each against current gearing guides before building):

| Family | Today | Proposed additions |
|---|---|---|
| Engaged | Normal, Accuracy, Defensive (+ job values) | **StoreTP** (all melee jobs), Hybrid (DT + TP, where missing), Crit, SubtleBlow, Evasion (tank/evasion jobs) |
| Idle | Normal, Defensive, Recovery (+ job values) | Refresh (mages, where missing), Regen, Regain, MagicEvasion |
| WS | Normal, Accuracy | PDL (attack-capped content), DT (WS while staying safe) |
| Casting | Normal, MagicAccuracy (+ job values) | MagicBurst (nukers, where missing), ConserveMP, SIRD (interrupt-down, for tanks) |

Every new value starts empty; an empty mode set falls back to its base set (existing routing), so nobody's gear
changes until they fill the set.

### 2b. Player-made values (custom modes)

- **Where:** the app's Sets editor (the mode family header, e.g. Engaged) gets an "Add mode" action. The player names
  a value; it is added to that job's cycle for that character.
- **Stored:** `Settings.lua` `jobs.<JOB>.custom_modes = { Engaged = {'StoreTP2'}, Idle = {'Odyssey'} }`, written by
  the existing Settings writer (same rules as `default_modes`: replace one leaf, preserve other bytes, read back).
- **Framework:** `managed_data.modes(job, options)` appends each family's custom values after the built-in ones, and
  the reader adds a destination for each so the Sets editor shows an empty `<base>.<Value>` slot (e.g.
  `engaged.StoreTP2`, `idle.Odyssey`). Routing needs no change.
- **Rules:** names are letters and digits, 1-16 characters, start with a letter; no clash (case-insensitive) with a
  built-in or existing value of that family; at most 8 custom values per family. Only existing families take custom
  values in this round (no new families).
- **Removing** a custom mode takes it out of the cycle but **leaves its set in the Sets file** (never delete player
  data); the editor shows it as "not in any cycle" with a Restore action.
- **Panel:** custom values display and highlight like built-in ones.
- Older framework versions ignore `custom_modes`; the app warns if the installed framework is too old.

## Out of scope this round

- New mode families from players, and per-mode hotkey auto-binding (players bind `gs c ps cycle <Family>` as today).
- Desktop mirror of the panel in the Nexus window.
- Job lines for jobs other than NIN (follow-up slices).

## Plan of work (queue jobs 33-37)

1. **Vesper — mockups only:** 3 panel looks (compact list, two-column, chips for toggles), NIN example with a
   non-default mode and low tools, each with Box on/off, in the existing overlay themes; plus the Addons-page card
   and the Sets editor "Add mode" flow. Pictures go to the Hub; Claude writes the decision file.
2. **Owner picks** (decision file with pictures): panel look, built-in additions in 2a, any changes to 2b rules.
3. **Nova — framework + addon:** `modules/status_panel.lua`, NIN `status_lines`, `custom_modes` in reader/writer
   contract and `managed_data.modes`, the 2a values, `ps panel` commands, settings wire (`core/small_addons.py`,
   `nexus_overlay/small_addons.lua`, addon capability), tests. Framework minor bump.
4. **Vesper — app UI:** Addons-page card and the Sets editor Add/Remove/Restore mode flow, wired to Nova's API.
5. **Claude:** review, merge, install, then the owner's in-game test on Smalls, then Tiny.
