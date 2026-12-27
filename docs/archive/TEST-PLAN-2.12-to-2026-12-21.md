> Archived 2026-12-21. Current: `docs/TEST-CHECKLIST-2.12.md` and `docs/LIVE-TEST-RUNNING-LIST.md`.

# 2.12 test plan: combat parser, G13 polish, debuff timers, JSE neck and earring, edge docking, overlay polish, longer skillchains

**When:** after 2.11 is released and its fixes are merged into 2.12. Claude walks you through it one step at a time;
tick each box or say what's wrong. Problems go in the "Found" list at the bottom. Agents fix them in one round, then a
short retest.

Built by Nova, Vesper and Claude on 12-18 and 12-19, merged by Claude into `next/2.12` (2.11.0 merged in on 12-19).
Offline: 4,012 tests passed, 1 skipped (the usual native-Windows one). Nothing here has been tried in game yet.

## Before the session (Claude)

1. ~~Merge 2.11's release and fixes into `next/2.12`, run the full suite.~~ Done 12-19.
2. ~~Build the 2.12 test app in `%USERPROFILE%\Games\VN-next`, with a fresh copy of the desktop app's data.~~ Done 12-19.
3. **Close the desktop Nexus first** when testing: both apps use the same ports.

Versions in this update: addon **1.20.11** (1.20.10 before the 12-20 fix round), GearSwap framework **1.3.3** (1.3.2's G13 work plus 2.11's Hotkeys addon actions).

## Part A: app pages (about 30 min, game not needed)

**Combat Parser**
- [x] A1 Sidebar: **Combat Parser** sits below Skillchain Calculator, with a chart icon
- [x] A2 The page opens cleanly with no fight data: waiting state, no errors. Buttons: Start, Pause, Reset, Export, Send to Party / LS
- [x] A3 Addons & Plugins → **Combat Parser** card: pick which character parses (each character or Auto), board on/off
  (**off** by default), size Small / Medium / Detailed, look (5 looks + Same as Player bar + 3 materials), Show box
  behind, rows 5 / 8 / 12 / 18. The live preview follows each change
- [x] A4 Same card, **Edge docking**: off by default; edge (default right), tab (arrow / label / live, default live),
  slide (smooth / instant), "Open after a fight" (off)

**G13 Controls → In-Game Overlay**
- [x] A5 New: "Action colour marker" (Top stripe / Left stripe), "Show box behind G13 overlay" (on). Preview shows the
  two-row header and 7 action colours, and follows both settings
- [x] A6 **Edge docking** section: off by default; edge (default bottom), tab, slide

**Enemy bar**
- [x] A7 Addons & Plugins → Enemy Target Bar card: new "Show debuff timers on enemy bar", on

**JSE & PREMA**
- [x] A8 JSE Armor & Accessories: a **Necklace** and an **Earring** card above the armor table, with a character picker
- [x] A9 Pick a job where Smalls or Tiny owns the JSE neck: tier, bag and icon show. Click it: rank / cap, RP to next
  rank and to cap, Heroism Crystal and Aggregate counts, what the next tier takes. (Rank and RP need a fresh `//vn scan`
  with the new addon; until then RP shows "unknown")
- [x] A10 Earring card: tier, bag, augment lines in Windower's order (or "unknown")
- [x] A11 Switch Smalls ↔ Tiny: nothing from one shows on the other. A job with nothing owned says "Not owned" and how
  to get the Normal one
- [x] A12 Click a JSE armor row: right panel switches to the guide; click a card: back to the accessory panel

**Overlay polish (12-19)**
- [x] A13 Enemy Target Bar, G13 overlay and Combat Parser cards: untick "Show box behind": See-through greys out and
  hovering says why. Tick it again: See-through comes back at the same value (S65)
- [x] A14 Enemy Target Bar card: new **HP bar length** slider (60-160%, default 100%); the preview's HP bar follows it (S64)
- [x] A15 Combat Parser card: look **Same as Player bar**: Theme shows "Follows Player bar" and is greyed; the preview
  uses the Player bar's colours. Pick another look: your own theme comes back
  - 2026-12-20: greyed Theme and own theme coming back pass; all looks, themes and fonts look right. "Uses the Player
    bar's colours" can't be judged in the app because the Player bar's own preview doesn't redraw (S67), so it moves
    to C36 in game
- [x] A16 Combat Parser card: the Font choice is there (it reaches the game in C37)

**Item icons for gear never equipped (S54)**
- [x] A17 JSE & PREMA: a neck or earring Smalls has never equipped now shows its real icon, not the slot badge. A
  file `data\item-icons\<id>.bmp` appears; reopen Nexus and the icon is still there

**Skillchain Calculator (S55-S57)**
- [x] A18 Party of 3. Steps 5, **Longest first**: 5-step routes come first. **Exactly 5 steps**: every route has 5
- [x] A19 **Everyone takes part**: every route uses all 3. Steps 2 with 3 members: it explains why there's nothing
  - 2026-12-20: message is small text; owner wants help tips to stay small, so no change
- [x] A20 A route where one player does steps 1, 3 and 5 shows "Name ×3" and their step cards are marked; two
  weaponskills in a row by one player says "needs TP for each"
- [x] A21 Edit a member, **Most steps** 1: "Max 1 step" in the list, and they appear at most once per route. Blank =
  no limit. 6 members, Exactly 6 steps, Everyone takes part: answers quickly, no freeze
  - 2026-12-20: limit works (a once-only member gets no repeat card, which made it easy to check). 6 members, 6 weapon
    types, Exactly 6, Everyone: about 10 s, same as the 3-member searches; no crash. Speed goes with T4. Owner decided: the 6-step cap stays (everyone needs TP; longer chains aren't realistic)

**Find in chat (S51)**
- [x] A22 Addons & Plugins → In-game tools: **Find results to show** (3-20, default 8), under "Find items in chat"

**Addons & Plugins, Windower tab (S60)**
- [x] A23 Three columns: Name, Loaded, What it does. Under the table: ● loaded by Nexus, ○ starts with the game, and
  "Manual //lua changes aren't visible"
- [x] A24 Click an addon: the right panel opens (Overview / Settings (XML)); each character on one row with its box
  and status; Startup, Settings (Edit), Updates, Folder (Open). Esc closes it
- [x] A25 Settings (XML): change a value, save: a backup appears beside `settings.xml`
  - 2026-12-20: GearInfo, Smalls, Bards > Joachim > Gjallarhorn ticked: only that value changed, backup
    `Someonesmall_settings.xml.20261220-072219.bak` made. Side note: the save writes LF line endings where the file had
    CRLF; Windower reads both, so no fix unless it ever matters
- [x] A26 Click a plugin: Load / Unload instead of character boxes; the XML tab is greyed

**Hotkeys and G13 actions (S58, S63)**
- [x] A27 Hotkeys → Add action: Modes, Locks & Weapons, Protections & Reactions and Scholar Arts are there, plus each
  addon's actions. It explains that Typed Text only works on the G13
- [x] A28 Add an addon action (e.g. HomePoints) whose addon is off for that character: it says "Needs HomePoints" and
  asks to turn it on. Yes ticks that character's box on Addons; No still adds the action, box stays off
- [x] A29 Same on G13 → Assign Action. A second action for an addon that's already on doesn't ask again

**G13 Controls, the picked key's details (S59 option 1)**
- [x] A30 Under the keys: the picked key's card (its command, scope chain) and Quick Edit; the right side's first tab
  is Assign Action with a taller list. No M2/M3 mini grids
- [x] A31 A weapon skill shows its skillchain properties and what it closes; a spell shows MP / cast / recast; a
  key with no known cost shows no cost line
- [x] A32 An addon key with the addon off: "Needs Homepoints · off on Smalls" and **Turn on**; after Turn on, the
  box on Addons is ticked
- [x] A33 "Also on" chips: a G-key chip jumps to that bank and key; a keyboard chip opens Hotkeys
- [x] A34 Quick Edit: label and target, scope pills, Copy / Paste, Swap, Disable, Clear, then Revert staged
  - 2026-12-20: changes on 3 keys, then Revert staged put all back. Copy / Paste / Swap / Disable / Clear not tried by
    hand (owner: pass); left to the automated tests
- [x] A35 Does the card feel useful, or is something missing? (Your call from the mockup: "we may need to add
  additional information")
  - 2026-12-20: owner likes it as it is (cost, recast, skillchain lines, "Also on" chips). Polish idea logged as T5

## Part B: install (about 10 min)

- [x] B1 Setup → Install the Nexus addon (1.20.10; 1.20.11 after the fix round). In each client: `//lua reload vanadielnexus`
- [x] B2 Settings → GearSwap framework → Update to 1.3.3 (old one is backed up automatically). In each client: `//gs reload`
- [x] B3 In each client: `//vn scan` (needed for JSE rank and RP)

## Part C: in game with Smalls and Tiny (about 1½ hours)

2026-12-20 morning: owner ran Omen with a friend on Smalls only, watching the parser the whole run. Board and app page
updated live, numbers looked right by eye ("beyond my wildest dreams"). Counts as a first pass on C2 and C3; the
checks below still need their own look. Docking tab look logged as T6. Addon 1.20.10 confirmed in Windower (08:12);
framework 1.3.3 recorded for both characters.

**Combat parser** (pick Smalls as the parser)
- [ ] C1 Only Smalls parses; Tiny shows nothing and has no slowdown. Switch the parser to Tiny in the app: it moves
- [ ] C2 Turn the board on: it shows on Smalls only. `//vn parse start`, fight: board and app page update about once a
  second; app chart draws
- [ ] C3 Compare against the game log for one fight: swings, weapon skills, spells, damage taken look right
- [ ] C4 Stop fighting ~10 seconds: the clock freezes; next attack resumes it. Manual Pause stays paused through hits;
  Reset clears everything
- [ ] C5 Pets and Trusts: damage goes to the owner. (Trust damage in a party with another player may be left out when
  the game doesn't say who owns it: note what you see)
- [ ] C6 Export: all 4 formats paste correctly (Discord, FFXI line ≤ 120 characters, CSV, JSON)
- [ ] C7 Send to Party: one summary line in /p. Click again right away: "wait a moment". Try /l and /l2 if you're in a
  linkshell. Starting, pausing, zoning, switching the parser never post anything
- [ ] C8 Board sizes Small / Medium / Detailed; only Detailed splits the bars by source. Flip looks and Box off in a
  bright zone: readable
- [ ] C9 Board hides on Clean Screen, in menus (if "hide in menus" is on) and in `//vn layout`; comes back after
- [ ] C10 Drag the board; move it in `//vn layout` ("Combat Parser" frame), Cancel once, then Save. Reload: it stays.
  Each character keeps its own spot
- [ ] C11 Zone mid-parse: it pauses, no errors

**G13 overlay**
- [ ] C12 Header: name, job and modes on top, bank pills underneath; nothing cut off at 70% and 150% size, Keycaps and Flat
- [ ] C13 Keys coloured by action type (weapon skill, spells all cyan, job ability, pet, item, addon, mode); none grey
  unless empty
- [ ] C14 Top stripe ↔ Left stripe switches live. Box off: keys float on the game, readable on snow
- [ ] C15 **Recasts** on: a spell and a job ability on cooldown count down on their keys and clear when ready; match
  the game's recast. Weapon skills, items and empty keys show none. Switch banks mid-cooldown: no timer on the wrong key
- [ ] C16 Both characters: each overlay shows its own recasts

**Enemy bar debuff timers**
- [ ] C17 Land Dia, then Dia II: the timer replaces, ~2:00. Recast: refreshes. A resist leaves the timer alone
- [ ] C18 Sleep, then wake it with damage: clears. A debuff wearing off on its own clears; mob dies: row clears.
  Switch targets and back: time left is right
- [ ] C19 Bind, Gravity, Helix, or anything after Saboteur: icon with **no number** (on purpose)
- [ ] C20 Timer lengths are the game's base durations (no gear/merits). Write down any that are clearly off
- [ ] C21 Checkbox off in the app: numbers go away, icons stay. Back on: numbers return

**JSE neck and earring**
- [ ] C22 Compare a neck's rank and RP in game with the app after `//vn scan`
- [ ] C23 If you have an uncapped neck: trade one Heroism Crystal at Oboro, scan again: RP left drops by 10 (or the
  rank goes up cleanly)

**Edge docking** (turn it on for both in the app first)
- [ ] C24 Parser tab on the right edge of Smalls only, showing live DPS; G13 tab at the bottom showing bank and job
- [ ] C25 Click each tab: slides out in a quarter second; click the tuck handle: slides back. Try Instant
- [ ] C26 `//vn dock parser` and `//vn dock g13` from chat, then from a G13 key
- [ ] C27 Try each edge. Drag a tab along its edge and toward the corners: stays clear of corners; two tabs on one edge
  don't overlap
- [ ] C28 Tab styles arrow and label; Box off: the tab keeps its soft pill on bright snow
- [ ] C29 Clicking a tab never moves your character
- [ ] C30 Smalls docked, Tiny open: relog both, each keeps its own state and tab spot
- [ ] C31 While docked: G13 keys and recast timers stay hidden until opened. Enemy bar unaffected
- [ ] C32 "Open after a fight" on: board opens ~3 s after a fight, tucks on the next pull; pull again within 3 s: stays tucked
- [ ] C33 Docking off again: both overlays return to their normal spots

**Overlay polish and find (12-19)**
- [ ] C35 Enemy bar HP length at 60%, 100% and 160% in each look (Original Nexus bar, Framed with Box on and off,
  the classic looks, Same as Player bar): the bar shortens and stretches; the name line, debuff icons and timers
  stay neat; Framed's name line still sits clear of the line under it
- [ ] C36 Parser board on **Same as Player bar**: it draws in the Player bar's theme. Change the Player bar's theme:
  the board follows
- [ ] C37 Parser board font Georgia: the board redraws in Georgia. Back to the app default: the look's own font returns
- [ ] C38 Find results 15, then `//vn find` something common (e.g. `//vn find ore`): up to 15 lines, then "N more"
- [ ] C39 G13 overlay at **70%**: the header shows the job, the bank pills and the page name in full (S62)
- [ ] C40 Overlay state on request: the private partner-addon check in the Hub notes (skip if not set up)
- [ ] C41 Untick an addon's box for Smalls: it unloads in game and the chip goes; tick it: it loads and shows ● (S60)
- [ ] C42 `//lua unload fastfollow` by hand: Nexus doesn't pretend to see it. **Re-apply boxes**: it loads again and shows ●
- [ ] C43 A Hotkeys mode key (from A27) and a HomePoints key (from A28) both work in game

**Multibox feel**
- [ ] C34 Both characters in a busy fight with everything on: no stutter. Then everything docked: no stutter

## Found (fix round)

| # | Step | What's wrong | Who fixes | Fixed |
|---|---|---|---|---|
| T1 | A4 | Suggestion (owner): the card's live preview should show docking too: draw the tab on the chosen edge, in the chosen tab style, and click it to slide the board out and back (smooth/instant), so docking settings can be tried without the game. Same for the G13 overlay card (A6). Previews are QPainter widgets in `ui/addon_bar.py` (`ParserBoardPreview`, `G13Preview`), so one shared dock wrapper could do both. Owner: next update, not 2.12 (logged as S66 in the running list) | Next update | Moved |
| T2 | A12 | Suggestion (owner): JSE armor table rows have no item icons, while the Necklace and Earring cards do. Add each piece's icon to its row (same icon source and `data\item-icons` cache as S54). Small-medium. Owner: in 2.12 (fix round after the session) | Claude || Nova `c49b717` (merged `2d7c78a`) |
| T3 | A18 | Bug: running a Skillchain search (3 players, 6 steps) flashes two small windows that open and close at once, both Shortest and Longest first. Find what spawns them (worker process or console in the frozen exe?) and stop it | Claude || Nova `c49b717` (merged `2d7c78a`) |
| T4 | A18 | Bug: Longest first with 3 players and 6 steps took 10-15 s, Shortest first a few seconds, with nothing on screen saying it's working, so it looks broken. Show a "Calculating…" state (keep the window responsive: search off the UI thread if it isn't already) and look at the speed. Owner loves the route layout itself ("super clean") | Claude || Nova `c49b717` (merged `2d7c78a`) |
| T5 | A35 | Suggestion (owner): a keyboard "Also on" chip opens Hotkeys on the right modifier page but doesn't point at the binding. Make it go to the exact key: pick the modifier (e.g. Win), pick the key (0), select its row in My Actions, and flash/highlight it briefly so the eye lands on it. Small-medium. Owner: in 2.12 (fix round after the session) | Claude || Vesper `c2a5170` (merged) |
| T6 | C24-C28 | Dock tab (screenshots 12-20): (a) the tab's arrow, and sometimes its status dot too ("□ □ 2.3k"), show as empty boxes in Segoe UI / Georgia looks (glyphs the font lacks; Courier-style look draws ▶ fine) - draw the arrow as a shape or use a glyph every look's font has; (b) the tab is too big, and stays full size beside the board once it slides out - shrink it to a slim tuck handle on the board's edge (or hide it) while open | Claude || Vesper `c2a5170` (merged) |
| T7 | C7 | Send to Party line read "Nexus parse \| 1.94513e+06 damage \| 2417.0 DPS \| 804.8s": `%.6g` gives scientific notation (`parser.lua:489`, `core/parser_exports.py:32`), and its DPS uses active seconds (804.8 s -> 2,417) while the board and app use the fight clock (14:10 -> 2,287/s), so the numbers disagree. Use readable numbers (1.95M, 2,287/s, 14:10), the same DPS as the board, and the top players if they fit in 120 characters | Claude || Nova `c49b717` (merged `2d7c78a`) |
| T8 | C1-C2 | Question: after the Omen run, the board showed Party (4) without Someonesmall (four other members), though Smalls was the collector and other 0-damage members were listed. Check whether a Reset drops the collector until they act, or whether Smalls had left the party. Owner: Smalls was in the party the whole time and reappeared after about a second, so the roster briefly drops the collector (likely right after Reset/new fight). Small; fix if cheap | Claude || Nova `c49b717` (merged `2d7c78a`) |
| T9 | C4 | Suggestion (owner): a **Reset** button on the in-game parser board, so the parse can be cleared from the game without going back to Nexus (the board already takes clicks for docking). Owner: in 2.12 | Claude || Vesper `c2a5170` (merged) |
| T10 | (owner, in game) | Party bars overlay on the game's party list is misaligned (screenshot 12-20): names cut short ("Someone...", another member's), HP/MP numbers overlap each other, and the green TP numbers sit between rows instead of on their member's row, so the overlay's row height doesn't match the game's party rows. Check row spacing against the game's party window (UI scale / resolution) and the look/size in use. Owner: in 2.12. Retest in game: names and numbers on the game list (Vesper's render still shows long names clipped beside the bars) | Vesper | Vesper `c2a5170` (merged) |
| T11 | (owner, older bug) | Enemy bar's quiet level check still showed in chat. Cause: BattleMod reprints check replies (170-178, 249) from its own packet handler and ignores that Nexus blocked the packet. Fix: Nexus hides that one reprinted line within 2 s of its own check; a player's own /check stays visible | Claude | `553adc9` |
| T12 | (owner, older bug) | Clicks on Nexus overlays still reach the game. A tester fixed it on their own PC and thinks it's the 4K monitor / upscaling. Found so far: a partner addon's click calibration for both characters is ~1:1 (scale 0.999-1.008, offset a few px), so clicks are not landing in the wrong place; Nexus does block the press and release on its boxes. Owner 12-20: a click on any overlay opens the game menu as if nothing were there; dragging turns the camera; every addon does it; another tester's Claude found a fix for his own PC (details unknown). So the game reads the mouse past Windower's block. Lead: FFXI config has Hardware Mouse Cursor ON (registry 0021=1) with menu resolution 1920x1080 (0037/0038) on a 3840x2160 window. Test: Hardware Mouse Cursor off in the FFXI config, relaunch, click/drag an overlay. Game's camera-turn behaviour stays as is. **Solved 2026-12-21: ReShade 6.8.0 on the owner's PC was the cause, not Nexus.** With ReShade off, clicks and drags on overlays stay out of the game. Hardware mouse, 4K scaling and TargetLines were ruled out by test. ReShade 6.9.1 not tested | Claude | Not a Nexus bug |

## Release (after the retest)

Claude merges into main, builds, runs the full suite, and shows you the release notes. Release only on your word.
