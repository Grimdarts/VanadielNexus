> Archived 2026-12-21. Current: `docs/TEST-CHECKLIST-2.12.md` and `docs/LIVE-TEST-RUNNING-LIST.md`.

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
| S72 | **Start / Pause button on the in-game parser board**, beside Reset. Shows Start when the parser is stopped or paused, Pause otherwise. One click, no "Sure?" step (it loses nothing). Start waits for the first fight, same as the app's button. Uses the `start` / `pause` commands the collector already has | Claude (addon only: `parser_board.lua`, `VanadielNexus.lua`) | Small. Owner asked 2026-12-21. **Built 2026-12-21** (addon 1.20.15), needs the in-game test |
| S73 | **Close to the system tray**: X hides the window and Nexus keeps running, with nothing in the taskbar or Alt+Tab. Click the tray icon, or start Nexus again, to bring it back; right-click for Open / Quit. On by default with a Settings switch, and a one-time note the first time. The game link, overlays, parser and hotkeys all keep working; only screen-refresh timers (sidebar, G13 page) pause while hidden and catch up on open. Unsaved-change questions move to Quit. An update restart, `build.ps1` and Windows shutdown must still really close it. Also check for updates now and then, since it may stay open for days | Claude (app only: `main_window.py`, `__main__.py`, `g13.py`, Settings) | Small-medium. A tester's request, owner wants it in this update (2026-12-21). **Built 2026-12-21**, needs the owner's test |
| S74 | **Themes for the Nexus app itself**, picked in Settings under Appearance, the same way the overlays pick theirs. Today the app has one navy look: `ui/theme.py` holds the colors and about 16 other UI files also have fixed ones, so those move to shared colors first. Overlay previews keep their own colors. Reuse the overlay theme names so the app and overlays can match | Design first (mockups for the owner to pick from), then build | Medium. Owner asked 2026-12-21, not built |

## Test sheets

- `docs/TEST-PLAN-2.12.md`: the 2.12 update (combat parser, G13 polish, debuff timers, JSE neck and earring, edge docking). Run after 2.11 is released.

## Built, waiting on the owner's in-game test

Added 2026-12-21 so the old chats could be closed. Open a new session in `Games\VN-next` and start here. All of it is merged into
`next/2.12` (`293d245`), the test app is rebuilt, and addon 1.20.14 is in Windower. Nothing is pushed or released.

| # | Check | How |
|---|---|---|
| W1 | GearSwap framework 1.4.0 | Test app, Settings: update the framework (it backs up the old one). Then `//lua reload vanadielnexus` and `//gs reload`. Do this before W2 and W3 |
| W2 | Job Status Panel | Turn it on from its Addons card. On NIN: four tool counts, spare toolbags and shadows are right and change while casting. Drag it, reload, it stays put. Lost it: `//gs c ps panel reset` |
| W3 | Custom modes | Sets page, **+ Add mode** under Engaged, cycle to it in game, then Remove and Restore it. Its gear must come back |
| W4 | W2 and W3 on the second character | The panel is on or off per character |
| W5 | Utsusemi tools (addon 1.20.12, 1.20.13) | Pulls ninja tools from Satchel; opens a toolbag when no loose tools are left |
| W6 | Skillchain readout (addon 1.20.12) | Follows the mob you have targeted |
| W7 | Retest of the 2.12 fix round | T2-T11 in `docs/TEST-PLAN-2.12.md`, then carry on with Part C at C4, C6 and C11 |

## Open items carried over from 2.10.0

### Page cleanup and Hotkeys (the owner: plan S40 before new features)

| # | What | Notes |
|---|---|---|
| S40 | Page-by-page deep dive with the owner: formatting, layout, wording | One or two pages per update, Hotkeys first, then World Map. **The owner's notes (started 2026-12-17):** Hub `Projects/Vana'diel Nexus/VN Page Review Notes (S40).md`; Claude numbers them P1, P2, … and copies them here |
| S41 | Next rune hard to find on /RUN (Add action… hides it unless Job says the main job) | This update (owner, 2026-12-18): Vesper build 3 |
| S42 | Everything the G13 list offers is also on Hotkeys | This update (owner, 2026-12-18): Vesper build 3 |
| S43 | Add action… and other text-only buttons don't look pressable | This update (owner, 2026-12-18): Vesper build 3 |
| S48 | G13 controls: subjob actions hidden under "SMN (all subjobs)" scope | This update (owner, 2026-12-18): Vesper build 3 |
| S39 | One wording style for labels across the app | With S40 |

### S40 page review notes, numbered (the owner's first pass + answers, 2026-12-17)

Size: S small, M medium, L large. Owner: Claude = small fixes + orchestration, Vesper = player-facing design and its code (owner 2026-12-17),
Nova = build/code-heavy, Gemini = research. Screenshots: Hub `Page Review Screenshots/`.

| # | Page | What | Size | Owner | When |
|---|---|---|---|---|---|
| P1 | Everywhere | Item/gear popup (`Pop up.png`): stats grouped in sections like Rendezvous Point (Base / Combat / Magic / Utility), not one long run. Inventory uses the same popup | M | Vesper design + build | Built 2026-12-17 (Vesper e4bd818), owner to check |
| P2 | Everywhere | Title case for page and tab names (`G13 Controls`, `Guide Upgrades`) and the other formatting slips; part of S39 | S | Claude | Built 2026-12-17 (Claude), owner to check |
| P3 | Everywhere | Window size and position not kept between launches (kept only while switching tabs) | S | Claude | Built 2026-12-17 (Claude), owner to check |
| P4 | JSE & PREMA / Wishlist | Move the Goals section to Wishlist; rename the page `Wishlist & Goals` | M | Nova | Built 2026-12-17 (Nova d3428d9), owner to check |
| P5 | JSE & PREMA | Track every job's JSE **necklace and earring**: Normal / +1 / +2 and augment rank | M-L | Gemini research (item IDs, how rank is stored), Nova build | After P4 |
| P6 | JSE & PREMA | Gear laid out like the Sets gear grid, with item icons read from the player's own `addons/equipviewer/icons/<id>` (same pattern as HD maps: nothing shipped; fallback when an icon is missing) | M | Vesper design + build | Design ready (Vesper); waits on P5 research |
| P7 | Sets | Order: base set first, then each mode's sets in rotation order. **Bug:** the order sometimes changes by itself | S-M | Claude | Built 2026-12-17 (Claude): base set first, mode sets in rotation order, steady order; owner to check |
| P8 | Sets | Best set from **owned gear only**, with restrictions (Rendezvous Point Deep Optimizer, `Rendezvous Point Tool.png`). Same as S28. Owner is asking his friend for the OK and maybe the code | L | Waits on the friend + NOVA-20261212-01 | Later |
| P9 | Sets | Right-side panel: keep all the information, show it better | M | Vesper | Built 2026-12-17 (Vesper a0b0ef1), owner to check |
| P10 | Sets | Compare Swaps moved up beside the set's gear grid, laid out like Rendezvous Point (`Stats Compare.png`: stat groups in columns) | M | Vesper design + build | Built 2026-12-17 (Vesper a0b0ef1), owner to check |
| P11 | Guide Upgrades | Drop-downs go below the search bar, in the order Character, Job, Type of set, Set | S | Claude | Built 2026-12-17 (Claude), owner to check |
| P12 | Guide Upgrades | Set drop-down names cut off or unclear (`Sets Description.png`) | S | Claude | List widened (Claude) + short names (Nova f610ade), owner to check |
| P13 | Guide Upgrades | Sources show internal research notes (SHA-256, "observed-copy assertion", "Exact-ID public base card"); replace with short, plain descriptions (`Source Description.png`) | M | Nova | Built 2026-12-17 (Nova f610ade), owner to check |
| P14 | Skillchain Calculator | Sequence reads left to right, not top to bottom | S-M | Vesper | This update (owner, 2026-12-18): Vesper build 3 |
| P15 | World Map | Zone-by-zone and map-by-map check | Session | The owner + Claude | Its own session |
| P16 | Addons | Rename the page `Addons & Plugins` | S | Claude | Built 2026-12-17 (Claude), owner to check |
| P17 | Addons | Card per addon (`Addons title bar.jpg`): checkbox left of the name, description underneath, `Reload in game` kept, `Edit settings` button gone; clicking the bar opens the settings below, clicking again closes them; all closed by default; every setting has a one-line description. Windower addons with editable settings get the same card. Takes in S47 | L | Vesper design + build | Built 2026-12-17 (Vesper 45e9a28), owner to check |
| P18 | Addons | An addon that draws an overlay shows a live demo in its open card (`Addon settings example.jpg`), changing as settings change; every overlay gets a size slider; theme and font follow the app or are chosen per addon (takes in the font-choices row) | L | Vesper design + build | Built 2026-12-17 (Vesper 45e9a28), owner to check |
| P19 | Addons | Nexus addons get a tab of their own; the My Addons tab goes | M | Nova | Built 2026-12-17 (Vesper 45e9a28), owner to check |
| P20 | Settings | Settings keeps only app settings. The overlay settings there (target bar, skillchain box, burst glow, sizes, clean screen key) move into their addon's card | M | Nova | Built 2026-12-17 (Vesper 45e9a28), owner to check |
| P21 | Addons / partner addon tab | A multiboxer sees all their alts in a partner addon's tab; needs a filter. Options drafted below for the owner to pick | M | Nova build | Built 2026-12-17 (Nova e532fe7): online only + pins; owner and a multibox tester to check |
| P22 | Layout | Layout only places overlays in game (no other settings), with a separate section for Nexus overlays | M | Vesper | Built 2026-12-17 (Vesper 1ce5686), owner to check |
| P23 | G13 Controls | G13 overlay settings, including size, live in G13 Controls; overlay needs work (with S49, S50) | M | Vesper design + build | Built 2026-12-17 (Vesper 7c498c6) + reaches the game 2026-12-18 (Nova c4fb3da: size, see-through, font; recasts later = S50), owner to check in game |
| P24 | Addons & Plugins | **Must be in this update (owner, 2026-12-17).** Turn **every addon** (Nexus and Windower) on or off per character, so a second character doesn't load everything the first one runs (owner: all addons covered). Same as S45, now required | M | Vesper design + build (a per-character row in each addon card) | Built 2026-12-17 (Vesper 45e9a28, Nova 3886c45 + 4cee115), owner to check in game (two characters) |
| P25 | Enemy bar | Enemy bar gets the Player bar's looks (FFXI, FFXIV, FFXIV-legacy, Framed); a "Box behind" on/off (later for other overlays too); buff/debuff icons match the player's XI-View HD icons (Nexus reads the game's original icon DAT, not XIPivot's). HP only (no enemy TP/MP); timers later (owner, 2026-12-17) | M | Vesper design, then build after Nova batch 3 merges (`PROMPT-VESPER-2026-12-17-enemy-bar-looks.md`) | Owner answered all six questions 2026-12-18; Vesper building (`PROMPT-VESPER-2026-12-18-enemy-bar-build.md`) |
| P26 | Combat parser (new Nexus addon) | One parser that replaces Parse (F.R, v1.64) and Scoreboard (Suji, v1.15): Scoreboard's live party/alliance DPS board plus Parse's per-ability, defense, multi-hit and export detail. Light: only one character parses while multiboxing. Keep both addons' BSD notices (owner, 2026-12-17) | L | Scope from the owner first; then Vesper design (in-game board + app page), Nova engine | Next update (owner, 2026-12-17) |
| P27 | Everywhere gear shows | Real in-game item icons read from the player's own `Windower4/addons/equipviewer/icons/<id>` (about 70,000 files; read one at a time when shown, small cache, nothing shipped, plain slot badge when missing). First on the item popup (its `ITEM` placeholder box is waiting), then the Sets gear grid and Inventory; P6 uses the same loader. Split out of P6 so it doesn't wait on P5 research (owner, 2026-12-18) | S-M | Nova loader (`core/`), Vesper puts it on the pages | This update (owner, 2026-12-18): Nova loader, then Vesper build 3 |

Vesper's designs (2026-12-17): `Games/Archive/Screenshots/Page-Designs-2026-12-17/` (README there lists each picture and her picks; four A/B questions for the owner in `RETURN-TO-CLAUDE-2026-12-17-vesper-page-designs.md`).

Some pages need their own discussion before building (the owner's note); P15 for sure, P8 and P17-P18 likely.

**P21 options (partner addon tab alt filter), for the owner to pick:**
- **A. Online only:** show characters logged in now; a `Show all` switch brings the rest back. Nothing to set up.
- **B. Pinned characters:** tick the characters you care about; the rest fold into one `+12 hidden` row you can open.
- **C. Groups:** name groups (`Main team`, `Mules`, `Crafters`) and pick a group from a drop-down.
- **The owner picked A + B (2026-12-17).** Online only by default, pinned characters on top; C later only if multiboxers ask. Ties in with S45 (overlays per character).

### Addons page redesign (design talk first)

| # | What | Notes |
|---|---|---|
| S47 | Settings for each addon vs settings all addons share | Design talk |
| S44 | Info line: size setting, each reading can split into its own pill | |
| S45 | Choose overlays per character (alts draw nothing nobody watches) | Now P24: in this update (owner, 2026-12-17) |
| S46 | Character pills: mark a main, drag into order | Small-medium |
| S49 | G13 overlay polish (cut-off header) and colors by action type | Design talk with S47 |
| S50 | Recast countdowns on the G13 overlay keycaps | Plan with S49 |
| S51 | Setting for how many `//vn find` results show | Small |
| — | Font choices (8 Windows fonts, one main + per overlay) | Decided 2026-12-13, not built |

### Overlays still to come (`ADDONS-INTO-NEXUS-PLAN.md`, `docs/designs/skillchain-overlay.md`)

| # | What | Notes |
|---|---|---|
| S54 | Item icons for gear the player has never equipped (JSE upgrade targets, guide pieces): the app pulls the icon from the game's own item files, the way EquipViewer's `icon_extractor.lua` does, and caches it in app data | Found 2026-12-18 (F3). Medium; not this update |
| S55 | Skillchain Calculator: show longer chains. Today "Maximum actions" (2-6) exists, but results are shortest first and capped at 12 per result, so 2-step routes fill the list. Add a length choice: "Exactly N steps" / longest first | Owner 2026-12-18 (A9). Small-medium; engine already searches exact lengths. Next update |
| S56 | Skillchain Calculator: "Everyone takes part" switch so only routes where every party member does at least one step are shown | Owner 2026-12-18 (A9). Small-medium; pairs with SC3. Next update |
| S57 | Skillchain Calculator: one player doing several steps (e.g. steps 1, 3 and 6). The engine already allows repeats; make it visible on each route, plus a per-member "most steps" limit | Owner 2026-12-18 (A9). Medium; needs TP/timing wording. Next update |
| S58 | Hotkeys Add action: every G13 group as a Kind (Typed Text / chat prefixes, each addon's actions, the GearSwap Modes / Locks / Protections groups), so Hotkeys truly matches G13 (S42 follow-up) | Owner 2026-12-18 (F8). Medium; Nova. Next update |
| S59 | G13 Controls: fill the empty area under the G-key grid (ideas: the picked key's action details and quick edit, the M-bank's other pages side by side, the live overlay preview) | Owner 2026-12-18 (F9). Design first (Vesper), next update |
| S60 | Addons & Plugins (Windower tab): a right-side details panel like Sets (folder, settings, startup source, type, updates move there); the main list keeps what the addon does plus a Loaded column naming the characters that have it loaded, updating live as addons load and unload | Owner 2026-12-19 (C2). Design first (Vesper); needs the addon to report loaded addons per character (Windower doesn't list them directly, so Nexus checks itself). Not 2.11.0 |
| S61 | G13 overlay: a Box off switch like the other overlays, so the G-keys float with no panel or header box behind them (keys stay readable in bright and dark zones) | Owner 2026-12-19 (C5, F18). Small-medium: app setting + framework overlay. Next update |
| S62 | G13 overlay at 70%: header text cut short (job, M-bank pills, page name). Measure each header word and place the next piece after it instead of fixed widths shrunk by the size | Owner 2026-12-19 (C5, F17). Small; framework 1.2.41. Next update |
| S63 | Hotkeys and G13 addon actions: say which addon an action needs ("needs HomePoints") and offer to tick it for that character when the action is added, so a key never silently does nothing | Owner 2026-12-19 (C5b, F19). Small-medium. Next update |
| S64 | Enemy Target Bar: a length setting for the HP bar on its own (longer or shorter), separate from the overall size | Owner 2026-12-19 (C6-C9, F24). Small-medium: app + addon. Next update |
| S66 | Docking preview: the Combat Parser and G13 overlay cards' live preview shows the dock tab on the chosen edge and style, and clicking it slides the board out and back (smooth / instant), so docking can be tried without the game | Owner 2026-12-20 (2.12 test A4, T1). Medium: one shared dock wrapper for `ParserBoardPreview` and `G13Preview`. Next update, not 2.12 |
| S67 | Nexus overlay settings review, one sitting like the S40 page review: go through every Nexus overlay card's settings (Player bar first) with the owner; he describes each problem, we decide and change. Found 2.12 test A15: some Player bar settings don't change the live preview, and a few other overlays' settings look wrong; not yet known whether the setting or only the preview is at fault | Owner 2026-12-20 (2.12 test A15). Its own session, design talk first. Next update, not 2.12 |
| S68 | Addons & Plugins details panel: a third tab, **Commands**, beside Overview / Settings (XML), listing the addon's in-game `//` commands with a plain description of each, so a player who forgot a command can look it up | Owner 2026-12-20 (2.12 test A24). Medium: commands come from each addon's `_addon.commands` plus its readme/help text, which varies by addon; likely a curated list for common addons with a readme fallback. Next update unless the owner says 2.12 |
| S69 | G13 picked-key card: for a weapon skill, list which of your other bound weapon skills make a skillchain with it (ties the G13 to the Skillchain Calculator) | Owner 2026-12-20 (2.12 test A35, Claude's idea). Small-medium. Next update |
| S70 | G13 picked-key card: "Can I use it?" note when the current job or level can't use the spell / weapon skill yet | Owner 2026-12-20 (2.12 test A35, Claude's idea). Small-medium. Next update. (A "Test fire" button was offered too; owner left it out) |
| S71 | A size / scale slider on every Nexus overlay (the parser board has none today), so players can fit each one to their screen | Owner 2026-12-20 (2.12 in-game test). Fold into the S67 overlay settings review. Next update |
| S65 | Overlays: grey out See-through while Box is off (it only fades the box), with a hint saying why | Owner 2026-12-19 (C8, F23). Small. Next update |
| S53 | Overlay announce on request: another addon can ask which Nexus overlays are showing and the addon announces again (today it announces only on load, setting change and unload) | **Update after 2.11.0, on its own** (owner, 2026-12-18). Small; release it bundled in a normal patch with other fixes, generic note. Plan in the Hub (Next Update Review / design talks) |
| SC3 | Skillchains party from the page: owned weapons, skill levels, Close with covers everyone | Slice 3 |
| SC4 | Plans in game: Use in game, plan strip, Off plan | Slice 4 |
| S35 | Share a skillchain plan with the party + vote | Slice 6, needs friends running Nexus |
| SC8 | Swap: Skillchains/EnemyHUD off for good after a few sessions | Slice 8 |
| S17 | Debuff timers (Phase 5): three looks decided | Biggest field test |
| S37 | Chain log: what each player used and the damage | Later |
| O11 | Multibox stutter/memory check with burst glows | A multibox tester checks it |

### Gear, sets and framework

| # | What | Notes |
|---|---|---|
| S52 | No personal name in the pinned framework Lua comments | Next framework version |
| I10 | Move old hand-typed `rema_weapons` / `jse_by_job` records to an archive file | Owner: after the update; still in `ffxi_database.json` on 2026-12-17 |

### Maps and world

| # | What | Notes |
|---|---|---|
| S24 | Warp points in the zone you're in | Medium-large (data) |
| S25 | Your character's marker on the zone map, moving live | Large |

### Ideas, not yet decided

| # | What | Notes |
|---|---|---|
| — | Change the game's own key assignments from Hotkeys | Today the Game keys are a read-only list of FFXI's defaults. Writing them needs research first: where the client stores them, and whether an edit made while the game is closed survives (`docs/HOTKEYS-FFXI-KEY-ASSIGNMENTS.md`). Rebinding a key through Nexus already works and warns when it overrides a game key |
| I32 | Close warning | Owner: doesn't hold a release |

### Done before 2.10.0 (taken off this list 2026-12-17, the owner caught them)

S3 Kiting wording (1.2.22), S7 field items from Satchel (M4-M5), S13 framework coverage (Batch 5 final, 1.2.26),
S19 typed AzureSets macros (1.2.33), S31 ring and earring sides (Smalls' 9 job files 2026-12-12; trade-offs in
CLAUDE-20261212-01, resolved), S38/I36 FFXI keys on Hotkeys, I6 crystal in its own process, I18 macro table
editor (1.2.28), I19 status lines in normal colour (1.2.27).

### Rendezvous Point ideas (wait on decision NOVA-20261212-01)

| # | What |
|---|---|
| S27 | Gear Guide set gaps and upgrade priorities (start with RDM casting sets) |
| S28 | Best set I can build with my gear |
| S29 | What can I get in this zone or event? |
| S30 | Materials and RP still needed (start with JSE) |
