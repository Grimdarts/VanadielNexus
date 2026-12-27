# Running list: what is not built yet

Cleaned up 2026-12-21. **To test 2.12, use `docs/TEST-CHECKLIST-2.12.md`.** This list only holds open ideas and work.
The full version with every finished row is `docs/archive/LIVE-TEST-RUNNING-LIST-2.11-to-2.12.md`; older history is in
`docs/archive/LIVE-TEST-RUNNING-LIST-2.10.0.md`. Numbers never change (S = suggestion, P = page review, I = small note).

Finish building first, then test everything in one session, one check at a time. When something ships or passes its
test, take its row off this list. Before calling a row open, check the code and `git log`.

## Being built for 2.12

| # | What | State |
|---|---|---|
| S74 | Themes for the Nexus app itself, picked in Settings | Color groundwork merged (`c0c51ae`); nine themes, preview cards and the sync checkbox built and merged 12-21 (`c7348a1`), owner's app look passed |
| S75 | Skillchain Calculator: "No back-to-back turns" checkbox, only routes where no player does two steps in a row | Built 12-21 (`ac41dc3`), agent checks passed; the owner's look is N12 in the checklist. The six extra ideas from decision CLAUDE-20261221-02 are built too (`01adf20`), N13-N17 |
| -- | Crash when the addon details panel closes after a Save | Nova, job 43 |

## Next update

| # | What | Notes |
|---|---|---|
| S66 | Docking preview: the Combat Parser and G13 overlay cards' live preview shows the dock tab on the chosen edge and style, and clicking it slides the board out and back (smooth / instant), so docking can be tried without the game | Owner 2026-12-20 (2.12 test A4, T1). Medium: one shared dock wrapper for `ParserBoardPreview` and `G13Preview`. In 2.12, built 12-23, waiting on in-game checks |
| S67 | Nexus overlay settings review, one sitting like the S40 page review: go through every Nexus overlay card's settings (Player bar first) with the owner; he describes each problem, we decide and change. Found 2.12 test A15: some Player bar settings don't change the live preview, and a few other overlays' settings look wrong; not yet known whether the setting or only the preview is at fault | Owner 2026-12-20 (2.12 test A15). Its own session, design talk first. In 2.12 12-23: the audit and broken settings or previews; the design talk stays for later |
| S71 | **Built 12-23 (addon 1.21.0); waiting on the in-game checks G11-G17 since 12-23 (`docs/STATS-AND-BAG-OVERLAYS-SPEC.md`).** A size / scale slider on every Nexus overlay (the parser board has none today), so players can fit each one to their screen | Owner 2026-12-20 (2.12 in-game test). Fold into the S67 overlay settings review. Next update. Asked for again 2026-12-22; S76-S78 depend on it |
| S68 | Addons & Plugins details panel: a third tab, **Commands**, beside Overview / Settings (XML), listing the addon's in-game `//` commands with a plain description of each, so a player who forgot a command can look it up | Owner 2026-12-20 (2.12 test A24). Medium: commands come from each addon's `_addon.commands` plus its readme/help text, which varies by addon; likely a curated list for common addons with a readme fallback. In 2.12, built 12-23, waiting on in-game checks |
| S69 | G13 picked-key card: for a weapon skill, list which of your other bound weapon skills make a skillchain with it (ties the G13 to the Skillchain Calculator) | Owner 2026-12-20 (2.12 test A35, Claude's idea). Small-medium. In 2.12, built 12-23, waiting on in-game checks |
| S70 | G13 picked-key card: "Can I use it?" note when the current job or level can't use the spell / weapon skill yet | Owner 2026-12-20 (2.12 test A35, Claude's idea). Small-medium. In 2.12, built 12-23, waiting on in-game checks (A "Test fire" button was offered too; owner left it out) |
| S76 | **Built 12-23 (addon 1.21.0); waiting on the in-game checks G11-G17 since 12-23 (`docs/STATS-AND-BAG-OVERLAYS-SPEC.md`).** Player stats overlay: haste, dual wield, Store TP, accuracy, attack, evasion, defense and damage taken, plus the stats GearInfo lacks (see Notes). Every stat has its own on/off switch, so the overlay can be tiny or full; grouped colors, a cap color, several layouts, font and size settings | Owner 2026-12-22. Reverses the 12-13 "GearInfo stays out of Nexus, too much upkeep" choice; design talk first, because buff and song math is the upkeep. GearInfo shows: gear / magic / job-ability / total haste, DT, PDT, MDT, BDT, TP per hit, hits to WS, Store TP, accuracy and attack (main, off hand, ranged), evasion, defense, dual wield (and needed), martial arts. Gaps: magic accuracy, magic attack, magic damage, magic burst, fast cast, quick cast, double / triple / quad attack, crit rate and damage, weapon skill damage, subtle blow, magic evasion, enmity, spell interruption, cure potency, snapshot / rapid shot, regen / refresh, pet stats. checkparam's per-job stat lists are a good starting point. Check first: the game's own `/checkparam` reports real accuracy, attack, evasion and defense with buffs included, which could replace most of the math |
| S77 | **Built 12-23 (addon 1.21.0); waiting on the in-game checks G11-G17 since 12-23 (`docs/STATS-AND-BAG-OVERLAYS-SPEC.md`).** Bag space readout: each bag as used/total and free, text only with no box, colored by free space (green, then orange, then red when full), plus gil. Font and size settings, pick which bags show | Owner 2026-12-22, from a video (Hub YouTube Raw Links, "FFXI 9 boss sortie 6 box", 0:25). Our own colors, not a copy |
| S78 | Party overlay: a framed job icon (job headpiece on a colored tile) left of each name, and a row of each member's buffs beside it. Icons only if they scale down with the names; off by default | Owner 2026-12-22, seen in the same video from 0:31 (bottom right). Condition is the owner's: no scaling, no feature. Needs our own icon art for all 22 jobs. The buff row is a separate switch In 2.12, built 12-23, waiting on in-game checks |
| S79 | Player's guide refresh: text and every screenshot (`docs/USER-GUIDE.md`, `docs/guide/`, README) after this update's changes settle | Owner 2026-12-22. Do last, once the look is final |
| S80 | Colors inside chat lines: `//vn find` shows the item in green, the character and bag in a second color, count and scan age in the normal color; mode, Weapon Set, lock, rune, Kiting and Controls page messages show the changed part in green | Owner 2026-12-22. Built 12-22 (addon 1.20.16, framework 1.4.1); waiting on a look in game |
| S81 | Save another player's buff gear (Idris, song and roll gear, or an exact haste %) by name, so the stats overlay shows their buffs correctly every time | Built 12-23 (addon 1.21.0); waiting on the in-game checks G11-G17 |

## Later, no update chosen

**Skillchains** (`docs/designs/skillchain-overlay.md`)

| # | What | Notes |
|---|---|---|
| SC3 | Skillchains party from the page: owned weapons, skill levels, Close with covers everyone | Slice 3 |
| SC4 | Plans in game: Use in game, plan strip, Off plan | Slice 4 |
| S35 | Share a skillchain plan with the party + vote | Slice 6, needs friends running Nexus |
| S37 | Chain log: what each player used and the damage | Later |
| SC8 | Swap: Skillchains/EnemyHUD off for good after a few sessions | Slice 8 |

**Overlays and multiboxing**

| # | What | Notes |
|---|---|---|
| S44 | Info line: each reading can split into its own pill | The size setting is built. In 2.12, built 12-23, waiting on in-game checks |
| S46 | Character pills: mark a main, drag into order | Small-medium In 2.12, built 12-23, waiting on in-game checks |
| O11 | Multibox stutter/memory check with burst glows | A multibox tester checks it |

**Maps**

| # | What | Notes |
|---|---|---|
| S24 | Warp points in the zone you're in | Medium-large (data) |
| S25 | Your character's marker on the zone map, moving live | Large |
| P15 | World Map: zone-by-zone and map-by-map check | Its own session, the owner and Claude |

**Wording and housekeeping**

| # | What | Notes |
|---|---|---|
| S39 | One wording style for labels across the app | Page and tab names are done (P2); the rest as pages get used |
| I10 | Take the old hand-typed `rema_weapons` / `jse_by_job` records out of `ffxi_database.json` | Two `rema_weapons` records left on 2026-12-21, no `jse_by_job` |

## Waiting on something

| # | What | Waiting on |
|---|---|---|
| P8, S28 | Best set I can build with gear I own | A friend's OK, and maybe their code |
| S27 | Gear Guide set gaps and upgrade priorities (start with RDM casting sets) | A design talk (NOVA-20261212-01: kept for later) |
| S29 | What can I get in this zone or event? | Same |
| S30 | Materials and RP still needed (start with JSE) | Same |

## Ideas, not decided

| # | What | Notes |
|---|---|---|
| -- | Change the game's own key assignments from Hotkeys | Needs research first: where the client stores them, and whether an edit made while the game is closed survives (`docs/HOTKEYS-FFXI-KEY-ASSIGNMENTS.md`) |
| I32 | Close warning | Owner: doesn't hold a release |
