# Running list: what is not built yet

Cleaned up 2026-12-27, after 2.12.0 was released. This list only holds open ideas and work. The 2.12 test list with every
result is `docs/archive/TEST-CHECKLIST-2.12.md`; older history is in the other running lists in `docs/archive/`.
Numbers never change (S = suggestion, P = page review, I = small note).

Finish building first, then test everything in one session, one check at a time. When something ships or passes its
test, take its row off this list. Before calling a row open, check the code and `git log`.

## Next update

No date set. Work starts on `next/2.13`, cut from the 2.12.0 release.

| # | What | Notes |
|---|---|---|
| S79 | Player's guide refresh: text and every screenshot (`docs/USER-GUIDE.md`, `docs/guide/`, README) for 2.12 | Owner 2026-12-22. The app itself doesn't need it |
| S82 | Bag readout: Inventory first, then the order of the game's View House menu; more layout options | Owner 2026-12-26 |
| S83 | Layout page: more refinement | Owner 2026-12-26, "that's not for now" |
| S67 | Nexus overlay settings review: the design talk with the owner, card by card | The audit and the broken settings were done in 2.12 |
| S84 | Small stutters in a full party with everything on, cause unknown | Seen once, 2026-12-26, nothing major. If it returns, repeat the fight with a few overlays off |
| S85 | Released in 2.12.0 without being confirmed in game: the high lotter's name on loot pop-ups, a Rare item you already own, custom modes (G2), docking on every edge (C27-C33), exports (C6) and some debuff timers (C18-C20) | Owner watches for these in normal play; the archived checklist has the full rows |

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
