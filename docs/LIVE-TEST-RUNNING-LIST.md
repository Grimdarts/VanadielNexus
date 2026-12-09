# Running live-test list (next update, after 2.5.0)

Started 2026-12-08, the day 2.5.0 went out. The 2.5.0 list, with every result and fix, is in
`docs/archive/LIVE-TEST-RUNNING-LIST-2.5.0.md`.

Jason's plan: **finish building first, then test everything in one session**, one check at a time. Sheets cover
what players do; rare edge cases are left to the automated tests (Jason, 2026-11-30). Claude adds every new sheet
here as work lands. While we test, Jason's ideas go in "Suggestions"; fixes come after the session. Small ones can
join this update, bigger ones go to the next.

## Before the session

1. Close the desktop app. Only one Vana'diel Nexus can run at a time, because both use the same ports.
2. Refresh the test app's data from your real data, so the test sees your current wishlist and sets. Claude backs
   up `VN-app\data` first, then copies `VanadielNexus\data` over it.
3. Start `C:\Users\Jason\Games\VN-app\VanadielNexus.exe`, update the GearSwap framework from the app to the
   newest version, then `//gs reload` in game.
4. Set up in game for each sheet (from Nova's pre-test check, 2026-12-08):
   - **Row 1 (Guides/Wishlist):** RDM on Someonesmall after a fresh `//vn scan`, with the Lethargy Fuseau +2.
   - **Row 2 (loading screen):** close the test app fully between starts. The last check leaves **Text size**
     at 130%, which row 3 uses.
   - **Row 3 (JSE & PREMA):** an unequipped RDM piece and room in another bag for the move-and-rescan check.
     The remove check clears a weapon's notes, so use throwaway notes or write yours down first.
   - **Row 4 (moves):** 3 Echo Drops in Satchel and 5 in Case; a few cheap items near a zone line; 4 unequipped
     gear pieces and a cheap non-gear item in the Safe, 4 free Wardrobe slots, one free Inventory slot. Scan
     in the Mog House before leaving it.
   - **Row 5 (field items):** after the moves, Echo Drops as two small stacks in Satchel only, one free
     Inventory slot, a way to get Silenced, Holy Water plus a matching status for the gear check. Both Field
     items boxes on, Itemizer AutoItems off and Itemizer unloaded (`//lua list`).

## Test order

Everything being built for this update, in the order we test it. A row is ready to test once its work is merged
into `next/app` and its sheet exists. We don't test anything until all building is done (Jason, 2026-12-08).

| # | What | Who | Where it stands | Sheet (in `VN-app\docs\`) |
|---|---|---|---|---|
| 1 | S10 Upgrade (have +2), S9 Wishlist Missing for hand-added items, I1 sidebar at 130%, I2 one arrow, I3 greyed subjob boxes | Claude | **Tested 2026-12-09: all 7 pass.** New small note I5 (Wishlist "Any copy") | `LIVE-CHECKS-2026-12-08-GUIDES-WISHLIST-SCREEN-FIXES.md` |
| 2 | S12 crystal loading screen (Option A v4): floats while the app starts, fades out, never sticks on top of the game | Vesper | **Tested 2026-12-09: 4 pass, check 1 fails** (crystal sits still: I6). Jason: fix after the session by running the crystal in its own process; also check the faint effects once it moves | `LIVE-CHECKS-2026-12-08-LOADING-SCREEN.md` |
| 3 | S11 JSE & PREMA page reads from the game: every job's AF/Relic/Empyrean with the real tier and bag from the scan; Weapons tab shows weapons you own plus **Add weapon** (your answer to CLAUDE-20261208-01) | Claude | **Tested 2026-12-09: all 10 pass.** Found I7 (columns at 130%), I8 (summary Next), I9 (panel text cut), I10 (test data in the live tracker), S14 (upgrade stages, next update) | `LIVE-CHECKS-2026-12-08-S11-JSE-FROM-GAME.md` |
| 4 | Inventory moves from the app (S6, M1-M3): tick items, **Move to…**, the anywhere list runs in the field, the Mog House list only lights up in the Mog House, Stop, short report. Includes Satchel → Case with stack merge, a full bag, zoning mid-move, and Safe → Wardrobe in the Mog House | Nova | **Tested 2026-12-09: 5 pass, check 2 skipped** (no field bag near full; Jason left it to the automated tests). Found I11 (freshness line), I12 (no count: whole stacks only), I13 (two stacks in one bag can't be ticked), I14 (zoned move ends Skipped) | `LIVE-CHECKS-2026-12-08-MOVES-APP.md` (replaces the archived M1 sheet; no typed commands) |
| 5 | Field items (S7, M4-M5): `/item "Echo Drops" <me>` pulls from Satchel/Sack/Case, leftovers go back, Itemizer notice | Nova | Built and merged (`1c04e4a`..`ac521e1`, addon 1.9.0; Claude's fix `a75f353` keeps the Itemizer backup beside its settings.xml). Addon 1.9.0 installed in Windower 2026-12-08 (1.8.2 backup `FFXI-Backups/addon-vn-before-1.9.0-2026-12-08`) | `LIVE-CHECKS-2026-12-08-FIELD-ITEMS.md` |
| 6 | Framework batch 1: S1 (SCH Win+C line once, not every load) and S3 (Win+K says what to do) | Vesper | Built and merged as framework **1.2.22** (merge `51daf64`; S1 warn once per session, S3 Kiting wording, mode sets laid over their base on RDM/BLM/WHM/BLU, StatusRemoval sets, 20 job items). Claude added a test that your RDM, which has no base Enfeebling set, picks the same gear as 1.2.21. Update the framework from the app at "Before the session" step 3 | `LIVE-CHECKS-1.2.22-BATCH-1.md` (checks 1-4 now; 5-10 move to "Checks saved for play time") |
| 7 | S13 framework coverage, job by job: 1.2.23 = all-jobs items + RDM/BLM/WHM/SCH (prompt `PROMPT-VESPER-2026-12-08-framework-1.2.23-batch-2.md`); then 1.2.24 BLU/BRD/GEO/SMN, 1.2.25 melee, 1.2.26 ranged/pet jobs. Batch 1 = row 6 | Vesper | **1.2.23 built and merged** (merge `3f8a1e5`, 2026-12-09; Claude's review found no blockers). Two new RDM settings start off (Phalanx II → Phalanx, Timers bars), so the sheet turns them on in Nexus first. **1.2.24 built and merged** (merge `de1215c`, 2026-12-09: BLU/BRD/GEO/SMN plus the Fencer lookup cache; no blockers). **1.2.25 built and merged** (merge `12a8a6b` + labels `fe54335`: WAR/PLD/RUN/DRK/SAM/DRG/MNK; PLD #10, SAM #20 and MNK #26 move to 1.2.26 with your answers to NOVA-20261209-01). **1.2.26 built and merged: framework coverage complete** (merge `b11074e` + labels `170dab7`: THF/NIN/DNC/RNG/COR/BST/PUP, PLD #10, SAM #20, MNK #26, DNC Closed Position now in Nexus). All 68 approved items are built; #5, #15, #16 and #51 were declined; the automation loops wait for your PlayerAuto Lua | `LIVE-CHECKS-1.2.23-BATCH-2.md` (checks 1-5 now; 6-10 to play time); `LIVE-CHECKS-1.2.24-BATCH-3.md` (checks 1-2 now; 3-10 to play time); `LIVE-CHECKS-1.2.25-BATCH-4.md` (checks 1-2 now, a quick change to WAR and RUN in town; 3-10 to play time); `LIVE-CHECKS-1.2.26-BATCH-5.md` (checks 1-2 now, quick job changes in town; 3-10 to play time) |
| 8 | New GearSwap shortcuts in the app: Unpack, Elemental Siphon, Next rune and Refresh Maneuver on **Hotkeys → Add action…** and **G13 → GearSwap Controls**, plus plain names for every framework setting | Nova, Claude | Built and merged (`a1d9017`, `c4a36c0`, merge `b06f336`; Claude's `bb7e5ce` and `8cb8c32`). Next rune shows on RUN main only: the framework can't run rune commands on /RUN yet (Nova's finding, still true in 1.2.26) | `LIVE-CHECKS-2026-12-09-SHORTCUTS-HOTKEYS-G13.md` (checks 1-4 now, in town; 5-6 to play time) |

Windower already has addon 1.8.0 from Nova's M1, installed 2026-12-08. It works with the released app too, and
1.7.0 is backed up in `FFXI-Backups\vn-addon-1.7.0-before-M1-2026-12-08`.

## Checks saved for play time (carried over from 2.5.0)

Jason tests these when he plays the job; same framework code as the jobs already passed.

| Sheet | Left to check |
|---|---|
| `LIVE-CHECKS-2026-12-06-WEAPON-SETS.md` | D1-D5 (Weapon Sets on other jobs, needs job changes) |
| `LIVE-CHECKS-2026-12-06-PLAIN-CHAT-AND-WEAPONS.md` | A4 (needs THF/WAR) |
| `LIVE-CHECKS-HOTKEYS-ESSENTIALS.md` | 6, 8, 10 (need a job change or a job-file edit) |
| `LIVE-CHECKS-1.2.2-HOTKEYS.md` | Leftover framework hotkey, teleport-ring and G13 overlay checks |
| `LIVE-CHECKS-1.2.22-BATCH-1.md` | 5-10 (BLM, WHM/BRD, BLU, GEO, SMN/RUN, melee/ranged/pet jobs) |
| `LIVE-CHECKS-1.2.26-BATCH-5.md` | 3-10 (ranged and pet jobs: see the sheet) |
| `LIVE-CHECKS-2026-12-09-SHORTCUTS-HOTKEYS-G13.md` | 5-6 (Refresh Maneuver on PUP, Elemental Siphon on SMN: both need a pet) |
| `LIVE-CHECKS-1.2.25-BATCH-4.md` | 3-10 (DRG Spirit Bond and Dismiss, MNK Boost, PLD, RUN Pulse and Timers, DRK Drain/Aspir, SAM Meikyo and AttackCapped) |
| `LIVE-CHECKS-1.2.24-BATCH-3.md` | 3-10 (BLU sets, Stoneskin, Timers, macros; BRD SIRD, BattleMode, Pianissimo, song Timers; GEO; SMN AM3, Astral Flow, lag retry, avatar macros, `ps siphon`) |
| `LIVE-CHECKS-1.2.23-BATCH-2.md` | 6-10 (BLM DeathMode, Mana Wall, Seidr/Quick Magic; WHM Quick Magic, Melee hold, DW, Paralyna, Devotion; Moonshade buffs) |
| `LIVE-CHECKS-2026-11-29-BATCH3-RUN-AM3.md` | RUN Epeolatry and BLU Tizona Aftermath 3 sets |
| `LIVE-CHECKS-2026-11-29-BATCH5-SMN.md`, `...BATCH6-SMN.md`, `LIVE-CHECKS-2026-11-30-BATCH8-SMN-HYBRID.md` | SMN avatar and spirit idle sets, Ifrit pact accuracy, Perpetuation switch, hybrid pacts |

## Who is working on what (updated 2026-12-08 afternoon)

| Agent | Work |
|---|---|
| Vesper | S12 loading screen and the S13 22-job audit **done and merged** (`9d28f83`). Next: S13 batches after your decision VESPER-20261208-02, with S1 and S3 in the first batch. Later: the look of the live skillchain display (on hold for a design talk) |
| Nova | Inventory moves M1-M5 **done and merged** (`1932f23`, `ac521e1`). Next: pre-test check (cross-check S9-S11/I1-I3, read sheets 1-5 against the build, 2.6.0 release-notes draft), prompt `PROMPT-NOVA-2026-12-08-pre-test-check.md` |
| Claude | S11 JSE armour and weapons (built), merging everyone's work into `next/app`, keeping this list, and your test session |
| Jason | Decision VESPER-20261208-02 (framework coverage), CLAUDE-20261208-01 (JSE weapons), checks saved for play time |

## Suggestions for the next update

Open items carried over from 2.5.0, plus new ones.

| # | From check | Idea | Size |
|---|---|---|---|
| S1 | 0 (1.2.13 fix, 2026-12-05) | On SCH the chat log warns about two all-jobs keys every time: Win+C (CP mode, SCH has no CP feature or CP set) and Win+F8 (no Weapon Sets declared). Working as designed, but noisy. Maybe make keys like these job-only, or warn once per session instead of on every load | Small. 2026-12-06: Win+F8 gone (every job with sets has Weapon Sets now); the Win+C line is plain English |
| S3 | 0b A3 (2026-12-06, screenshot) | The Win+K line on RDM ends `Kiting set is missing.` while the Win+C line says what to do. Match it: `RDM has no Kiting set, so movement-speed gear cannot be turned on. Add a Kiting set (Utility > Kiting) in Vana'diel Nexus.` (`controls.supports_hotkey`, plus `routing.supports_command` if it has its own wording) | Small; batch with the next framework fix this session |
| S6 | Jason's request (2026-12-07) | **Move items between bags from the app (Jason: next update).** Inventory page gets "Move to…" (and later drag-and-drop): pick items, pick a destination bag, the app sends one move over the bridge and the VanadielNexus addon tries Windower’s direct bag transfer. The Inventory fallback applies if Windower lacks the direct move call. Pace moves like Itemizer (about 0.5 s each) and confirm each item arrived before sending the next; stop and report if one fails. Before moving, check and say in plain words: Mog House needed for Safe/Storage/Locker (Satchel, Sack, Case and Wardrobes work anywhere), a free Inventory slot for the fallback, room in the target bag, equipped or bazaar items can't move. Start with picked moves the player watches happen, no "organize everything" button (Jason doesn't use `//gs org`). Built into Nexus so players don't need Organizer/Itemizer for this. **Design for the phone app later:** keep moves as a saved queue ("planned moves") that can be made while offline and run with one button when the player is back in game, re-checking each item first because bags may have changed | Medium-large; plan agreed 2026-12-07: `docs/INVENTORY-MOVES-PLAN.md` (slices M1-M3) |
| S7 | Jason's request (2026-12-07) | **Use items straight from Satchel/Sack/Case in the field.** Today this is Itemizer's AutoItems (installed, setting on, but **not** in `init.txt`: it only loads when the RDM JSE scripts run, so it usually isn't active). When the player types `/item "Echo Drops" <me>` and the item isn't in inventory, it pulls one from a bag, then uses it. Build the same into the Nexus addon so it's always on: fetch from Satchel/Sack/Case (and Wardrobes for equipment) and use it. Rings (Warp Ring, Dim. Rings) stay with the framework's Win+W / Win+Q, Nexus never touches them. Optional extra: put leftovers back in their bag afterwards so inventory stays clear. Setting to turn it off, and don't run it alongside Itemizer (or both will grab the item) | Medium; `docs/INVENTORY-MOVES-PLAN.md` slices M4-M5 |
| S9 | 13, S8 (2026-12-08) | Wishlist Have column: items added by hand show "In your bags" or nothing; only guide items can say Missing. Show Missing for hand-added items too, so the column reads the same everywhere | Small. **Built 2026-12-08** (sheet 1) |
| S10 | 13, S8 (2026-12-08) | Guide upgrades says a flat Missing for Leth. Fuseau +3 when Jason owns +2. Say "Upgrade (have +2)" when a lower tier of the same piece is owned | Small. **Built 2026-12-08** (sheet 1; Wishlist says it too) |
| S11 | 13, JSE page (2026-12-08) | JSE & PREMA page is hand-entered records (`ffxi_database.json` jse_by_job / rema_weapons), never read from the game; Jason's RDM rows said +3 for pieces that are +2 (early test data). Jason: load every job's AF/Relic/Empyrean automatically and read the real tier from the inventory scan. Weapons: auto-loading would flood WAR etc.; open question how (e.g. show only weapons you own at any stage, plus Add weapon for plans) | Medium. **Built 2026-12-08** (test row 3). Plan `docs/S11-JSE-FROM-GAME-PLAN.md`; weapons per your answer to CLAUDE-20261208-01 (owned + Add weapon) |
| S12 | Jason's request (2026-12-08) | **Loading screen: the app icon's crystal floating and slowly spinning while the app starts.** A small borderless, see-through window in the middle of the screen with the blue crystal from the app icon (`assets/icon-512.png`), drifting up and down and turning slowly with a soft glow and sparkles, then fading out when the main window is ready. The exe is a single PyInstaller file, so Windows unpacks it for a second or two before any of our code can draw: start with the animated crystal from the moment Qt starts (covers most of the wait); a still crystal picture during the unpack (PyInstaller's own splash) only if the gap bothers Jason. Art is our own (public repo). Mock-up first, then Jason picks | Small-medium. Claude's rough mock-ups 2026-12-08; **Jason handed the design to Vesper** (prompt `PROMPT-VESPER-2026-12-08-crystal-loading-screen.md` in the Hub review folder): options first, Jason picks, then she builds |
| S13 | Jason's request (2026-12-08) | **Framework covers every job as well as the best community job files.** Vesper's research (Hub `Projects/Vana'diel Nexus/Lua Research/`: 372 Lua files from 12 public repos compared job by job, baseline framework 1.0.15, 2026-11-26) found what other frameworks do that ours didn't. Much of it is in the framework now (Kiting, Town, Obi/Orpheus, Moonshade, Spaekona, Astral Conduit, Dispelga...), but the job-by-job pass asked of Vesper on 2026-12-07 hasn't been done yet. Vesper: (1) update the 22-job gap table against framework 1.2.21 (covered / still missing), (2) put every proposed addition in ONE decision file with a yes/no each, (3) after Jason answers, build them in small job-sized batches (1.2.22, 1.2.23...), each with runtime tests and a short live check Jason runs when he plays that job. Automatic combat bots (AutoWS, AutoStun and the like) stay out | Large; spread over the next updates, a few jobs per batch |
| S14 | Row 3 check 1 (2026-12-09) | **JSE armour knows every upgrade stage.** Jason: Next step is blank for most pieces and some text is wrong (it is the old hand-typed notes, e.g. "Complete (Sortie +3 Unlocked)" on Fuseau +2). Wanted: (1) every stage of every AF/Relic/Empyrean piece, all 22 jobs, with what each stage costs, built from BG-Wiki with sources; (2) start from the base gear, including the pre-reforge chains (RDM: Warlock's, Duelist's, Estoqueur's), and follow the player as they upgrade; (3) Next step and materials filled in automatically from the scanned tier (fixes I8; old notes kept as notes); (4) materials such as Cyan Chip clickable like gear and Inventory items (item details, wiki link) | Large (mostly the data build and checking it). **Jason (2026-12-09): next update, first item** |

## Small notes carried over from 2.5.0

| # | From check | What | Fix |
|---|---|---|---|
| I1 | 11 D1 | At 130% the sidebar clips "VANA'DIEL NEXU" and "Skillchain Calculat" | **Built 2026-12-08**: sidebar widens to fit at large text (sheet 1) |
| I2 | 11 D1 | Fill from Guides ▾ and Weapon Sets ▾ show two arrows (our ▾ plus Qt's menu arrow) | **Built 2026-12-08**: one arrow (sheet 1) |
| I3 | 11 A2 | New Weapon Set: subjob boxes look clickable while "Every subjob it fits" is picked; grey them until "Only on:" | **Built 2026-12-08**: they were already off; now they look it (sheet 1) |
| I4 | 12 check 4 | RDM Flurry II/Haste II on others gets no Telchine: Telchine Cap/Braconi live only in base `midcast.Enhancing`; `Enhancing.Others` replaces it and there is no `Enhancing.Duration` set to layer. Set content, not framework. Option: add an Enhancing.Duration set (Telchine) so every duration buff, self or others, gets it | **Done 2026-12-08** (Jason said yes): `midcastEnhancingDuration` added to Someonesmall's `Sets/RDM.lua` (head Telchine Cap, legs Telchine Braconi). Backups: profile `.backups/RDM.20261208T230201Z.lua` and `FFXI-Backups/rdm-enhancing-duration-2026-12-08`. Reader: 0 warnings. Check in play: Flurry II / Haste II on a party member shows Telchine in the midcast swap |
| I5 | Row 1 check 2 (2026-12-09) | Wishlist **How to get it** for an item added from Guide upgrades says "Any copy": that is the guide's Needs text, not how to get the item. Show the real source (or leave it blank when there is none) | Small; after the session |
| I6 | Row 2 check 1 (2026-12-09) | **Bug:** the loading crystal sits still and only turns a little just before it fades. Cause: its animation runs on the same thread that builds the main window, and `__main__.py` lets it draw only twice (after AppContext and after MainWindow). Measured (offscreen, source): imports 1.1 s, MainWindow 4.1 s (Inventory 0.64, Guides 0.76, G13 0.84 s; the rest under 0.2 s each), plus the exe's unpack before Qt | After the session: let the crystal draw between pages and during the slow pages' first loads; look at moving the heavy first loads until after the window shows (also faster startup). Re-run row 2 after |
| I7 | Row 3 checks 1 and 6 (2026-12-09) | **Columns cut off at 130%.** JSE armor: Job, Set and Slot showed "R...", "Empy...", "Han..." on first open, but were full after visiting GEO and coming back (widths depend on what was shown first). Wishlist: Job "R...", Have "Upgrade (have...", Slot "Neck (All Jo...", Source and Zone cut, with room to spare at the right | Small-medium; after the session: size these columns to their text at any text size, on both pages |
| I8 | Row 3 check 1 (2026-12-09) | **JSE armor summary cards name the piece you have as "Next":** "RDM Empyrean 0 / 5 at +3 · Next: Lethargy Chappel +2" (owned +2); AF and Relic say "Next: Atrophy/Vitiation Chapeau +3" while the goal is +4. Next should be the next upgrade (e.g. Lethargy Chappel +3) | Small; after the session |
| I9 | Row 3 check 5 (2026-12-09) | **JSE Upgrade guide panel at 130%:** "No materials listed yet. Add them and th..." is cut off instead of wrapping | Small; after the session: wrap the line |
| I10 | Row 3 check 8 (2026-12-09) | **Test data in Jason's live tracker.** Live `VanadielNexus\data\ffxi_database.json` (and its two backups) hold test records: all nine `rema_weapons` notes (Ukonvasara and Death Penalty say complete but aren't owned; Chango, Burtgang, Laphria are test goals; the four owned weapons come from the scan anyway) and the old `jse_by_job` notes (the RDM ones too: Jason typed notes only on the Wishlist) | **Jason (2026-12-09): after this update.** Back up, move `rema_weapons` and `jse_by_job` to an archive file (keep Wishlist, settings, scans), unless Jason prefers a full fresh start. Then move all of `VN-app\data` to Review Before Deleting (index row) and copy the cleaned live data in |
| I11 | Row 4 setup (2026-12-09, screenshot) | **Inventory says "updated from the game 38 days ago" right after a scan.** Working as designed: with **All characters** picked it shows the oldest scan (Someonesmall today; Aynon 31 days, Terabithia and Smallwench 38). Reads like the scan didn't work. Say which is old, e.g. "Someonesmall updated just now · Terabithia, Smallwench 38 days ago" | Small; after the session |
| I12 | Row 4 setup (2026-12-09, screenshot) | **Move to… always moves the whole stack.** No way to pick how many (Jason wanted 3 of his 9 Echo Drops in Satchel moved to Case). The addon's move job and Windower's get_item/put_item already take a count; only the app has no box for it | Small-medium; after the session (Jason decides: this update or next) |
| I13 | Row 4 setup (2026-12-09, screenshot) | **Two stacks of the same item in one bag can't be ticked.** Inventory held Echo Drops 12 and 3: neither row had a tick box, only the Satchel stack. Cause: `MoveCopyModel` only offers a tick box when one copy of that item is in the bag, and plain stackables all share the same copy key. The hover text "Separate the copies first" means nothing for consumables. For stackables, let the player tick any stack (the addon can pick a stack of that size), or tick the item in that bag and move all its stacks | Small-medium; after the session |
| I14 | Row 4 check 3 (2026-12-09, screenshot) | **A move cut off by zoning ends as Skipped, so Run won't retry it.** Field Boots showed `Skipped · Wait for your bags to finish loading.` and stayed in Satchel; to finish it the player has to plan it again. When the item is still where it started, put the row back to Ready instead | Small; after the session |
