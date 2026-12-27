# Tonight's test, 2026-12-18 (Friday): S40 update

Goal: test everything, fix what we find, release tonight. Claude walks you through it one step at a time; tick each box
or say what's wrong. Problems go in the "Found" list at the bottom. Agents fix them in one round, then a short retest.

Test app: `%USERPROFILE%\Games\VN-app\VanadielNexus.exe` (its own `VN-app\data`). **Close the desktop Nexus first**:
both apps use the same ports.

Versions in this update: addon **1.18.20**, GearSwap framework **1.2.40**.

## Part A: app pages (about 45 min, game not needed)

- [x] A1 Window size and position are kept after closing and reopening (P3). Passed; see F1, F2
- [x] A2 Page and tab names in title case (P2). Passed for now, under review as pages get used: The owner flags any odd name while testing that page
- [x] A3 Item popup: stats in a 2×2 grid, **real item icon** in the corner; plain badge only when there's no icon (P1, P27). Passed after F3 (owner: "looks amazing"); F2 divider memory re-checked, passes
- [x] A4 Inventory: same popup, icons (P27). Passed
- [x] A5 Sets: base set first, then each mode in rotation order; the order stays put (P7). Gear grid shows icons (P27). Passed
- [x] A6 Sets right side: tabbed panel (P9); Compare Swaps in 4 columns beside the gear grid (P10). Passed
- [x] A7 Wishlist & Goals: Goals moved here (P4). Passed
- [x] A8 Guide Upgrades: drop-downs under search in order Character, Job, Type, Set; names readable; plain source descriptions (P11-P13). Passed
- [x] A9 Skillchain Calculator reads left to right (P14). Passed; ideas S55-S57 on the running list (next update)
- [x] A10 Addons & Plugins: name, cards with checkbox, description, click to open settings, live demo for overlays, Nexus addons tab, per-character row (P16-P20, P24). Passed (owner: "exactly what I was looking for"); see F4, F5
- [x] A11 Enemy Target Bar card: Look list (5 looks + Same as Player bar), "Show box behind enemy bar", "Enemy bar health always red". Passed (live demo follows every option)
- [~] A12 Partner addon tab: online characters only by default, pins on top (P21). Moved: the tab only shows while that addon is loaded, and the many-alts case is a multibox tester's, who checks it after release. Owner just glances in Part C that Smalls and Tiny show
- [x] A13 Settings has only app settings now (P20). Passed
- [x] A14 Layout only places overlays, with a Nexus Overlays section (P22). Passed; divider kept (F2); owner likes the "(off)" marks
- [x] A15 G13 Controls: overlay settings + live preview (P23); subjob actions show under "SMN (all subjobs)" (S48); next rune easy to find on RUN (S41). Passed after F6; G13 divider kept (F2)
- [x] A16 Hotkeys: every action the G13 list offers can be added (S42), including addon commands (Parse reset, Treasury lot all, Home Point warp...). Passed; see F7
- [x] A17 "Add action…" and other text buttons look like buttons (S43). Passed; see F8-F11

## Part B: install (about 10 min)

- [x] B1 Setup → Install the Nexus addon (1.18.20). Installed 20:28, file says 1.18.20 (see F12). In each client: `//lua reload vanadielnexus`
- [x] B2 Settings → GearSwap framework → Update to 1.2.40 (installed, PlayerSystem says 1.2.40) (old one is backed up automatically). In each client: `//gs reload`

## Part C: in game with Smalls and Tiny (about 1 hour)

**Addons per character (P24, the must-have)**
- [x] C1 (retest after F15: pass 12-19, pill on Smalls, Tiny's box loaded/unloaded Parse on Tiny only, no buttons, no messages) Turn a running Windower addon off for Tiny: Tiny unloads it, Smalls keeps it. Back on: loads once. Pass 12-18: Player Bars and Enemy Target Bar unticked for Tiny in each addon's settings; both gone on Tiny, no message (owner prefers it silent). See F13
- [x] C2 (retest after F15: pass 12-19) Leave it alone for a minute: no repeated load/unload messages. Pass 12-19: Parse ticked for Tiny loaded on Tiny only; unticked, it unloaded on Tiny; nothing on Smalls. Owner asked for a Loaded column and a details panel: S60 (F14)
- [x] C3 Relog Tiny: the saved choice comes back. Pass 12-19 (Parse back on Tiny only)

**G13 overlay**
- [x] C4 G13 on for Smalls, off for Tiny: Tiny's overlay is gone, stays gone after a job change or `//gs reload`; back on restores it. Pass 12-19
- [x] C5 (pass 12-19 apart from F17, F18; owner: both next update) Size 70% and back, see-through both ends, a different font and back to the app default: overlay redraws in place
  (the recast countdown switch does nothing yet, that's a later job)

**Hotkeys addon commands**
- [x] C5b (pass 12-19 once HomePoints was ticked for Tiny: Ctrl+K and Ctrl+O warp; see F19, F20) Put an addon command on a Hotkey (e.g. Parse reset or Treasury pass all), Apply, `//gs reload`, press it: the addon does it

**Enemy bar**
- [x] C6 (pass 12-19: green→gold→red, sharp icons; owner likes the HP fall-off) Before changing anything: target a mob. Same as before (panel, box, green→gold→red) but with sharp XI-View icons
- [x] C7 (pass 12-19 after F25, F26) Flip through every look, including the 3 materials. Matches the Player bar
- [x] C8 (pass 12-19) Box off: stays off in every look; readable in a dark zone and a bright one
- [x] C9 (pass 12-19) Always red on: solid red on a healthy mob; off again: colour shift returns
- [ ] C10 (moved to a multibox tester after release, during endgame play: Tiny can't reach a mob that lives long enough) Multibox feel: no stutter with buffs and debuffs up

## Found (fix round)

| # | Step | What's wrong | Who fixes | Fixed |
|---|---|---|---|---|
| F1 | A1 | About 20 tiny windows flash open and shut while the app starts. 54 buttons and labels were shown before they had a parent (Addons cards' Reload button, Guide Upgrades Fill button, Hotkeys hint) | Claude | Yes (show only after placing; startup and every page: 0 stray windows) |
| F2 | A1 | What P3 really meant: the Hotkeys divider between the action list and the keyboard resets on every start. The owner: every divider in every window must remember | Claude | Yes (`widgets.Splitter.remember`: Hotkeys, G13 Controls, Layout, Wishlist, Goals, JSE & PREMA; Sets already had its own; a test fails any new divider without memory) |
| F3 | A3 | JSE and newer Sets gear (Malignance, Nyame, +3/+4) show no icon: EquipViewer's PNG pack predates them; it extracts the ones it sees in game as `<id>.bmp`, which the app ignored | Claude | Yes (BMPs read too; 10 of 10 sampled now have icons). Gear never seen in game still has none: S54 |
| F4 | A10 | Addon card descriptions from a README showed markdown link code (XIVPetBar: `([Windower 4](https://...))`) and stopped mid-sentence where the README wrapped | Claude | Yes (links keep their words, ** and ` dropped, reads the whole paragraph); not committed yet |
| F5 | A10 | Owner sees two addons called Player Bars. Built from his settings the page has one Player Bars card (Nexus) plus xivbar and XIVPetBar (Windower), which Player Bars replaces | - | Not a bug: it was Party Bars and Player Bars (owner) |
| F6 | A15 | Next rune hard to find: it sat alone under GearSwap Controls > Job Specials, and runes show in three places. Owner looks under Job Abilities > Runes & Wards | Claude | Yes: Next rune moved beside Use Selected Rune in Runes (RUN); Runes & Wards now starts with Use Selected Rune, Next rune and Select <rune> (owner: keep the "<rune> Rune (RUN)" use-now entries); not committed yet |
| F7 | A16 | Add action had "Rune (use / select)" next to "Use selected rune": different things (one rune of your choice vs whatever is picked), but it read the same and its list held "Use selected rune" again | Claude | Yes: renamed "Use or select a specific rune", duplicate dropped from its list; not committed yet |
| F8 | A17 | Hotkeys Add action "Kind" list still lacks some of what G13 offers (e.g. Typed Text chat prefixes, the per-addon groups) | Next update | S58 |
| F9 | A17 | G13 Controls: large empty area under the G-key grid; what should fill it? | Next update (design) | S59 |
| F10 | A17 | Sets: Needs Attention / Compare Swaps tabs. Owner: Compare Swaps first and always showing, Needs Attention under the gear grid, title case | Claude | Yes: no tabs; "Compare Swaps" heading; Needs Attention under the grid; "Counted Changes" etc. in title case; not committed yet |
| F11 | A17 | Compare Swaps stat list only 8 rows tall with empty space below | Claude | Yes: the stat list fills to the bottom of the page; not committed yet |
| F12 | B1 | Setup's addon step gave no version numbers before installing | Claude | Yes: "Version X is installed; this app installs Y." / "Installed (Y)."; not committed yet |
| F13 | C1 | The per-character choice is the character boxes at the bottom of each addon's settings, not the character pill at the top of the page; no chat message on/off | - | Not a bug: owner fine with it and prefers no message |
| F14 | C2 | Can't see who has an addon loaded without opening each one. Owner: right-side details panel like Sets, a live Loaded column with character names | Next update+ (design) | S60 |
| F15 | C1-C2 retest | Two controls fight. The Load / Unload / Reload buttons act at once on the character picked in the top pill and ignore the boxes; each box loads or unloads at once on its own character and is saved. The Nexus addon only remembers what it loaded itself, so after a button (or a typed //lua) its memory is wrong: Tiny ticked but Parse not loaded, and the next click on Tiny's box gave a 'parse not found' before it worked | Claude | Yes (owner: boxes only): Load/Unload gone for addons (kept for plugins, which have no boxes); Reload goes to every online character whose box is ticked; addon 1.18.21 remembers the app's own load/unload |
| F16 | C1-C2 retest | Editable Windower Addons (open settings) squeezed into a 320 px strip above the addon table, so open settings hide behind the table | Claude | Yes: a remembered divider between the editable addons and the table; drag it to give either more room |
| F17 | C5 | G13 overlay at 70%: header text cut short ("RDM/...", "M...", the page name in the M1 pill). The header uses fixed widths that are shrunk with the size, but small fonts don't shrink as much as the boxes | Next update | S62 |
| F18 | C5 | G13 overlay has no Box off like the other overlays; owner wants the keys floating with no panel behind | Next update | S61 |
| F19 | C5b | An addon action on a Hotkey (Home Point warp, Face Mob, Parse reset) does nothing, silently, when that addon isn't loaded on the character; Windower can't tell GearSwap what's loaded | Next update | S63 |
| F20 | C5b | Windower addon character boxes all start ticked, even for an addon that doesn't start with the game and isn't loaded on anyone | Claude | Yes: with no saved choice a box shows the addon's startup state (off unless it starts with the game) |
| F21 | C6-C9 | Enemy bar "Overlay size" and Shared Defaults "Default overlay text size" are the same setting; moving one moved the other's slider but its % stayed at the old number | Claude | Yes: the % follows the slider |
| F22 | C6-C9 | Fonts reach only the live previews, not the game: the enemy bar font, the Shared Defaults font, and the Skillchain box, Info line, Player Bars and Party font choices are never sent to the game (only the G13 font is) | Claude | Yes (owner: make them work in 2.11.0): new OVERLAY_FONTS message, addon 1.18.22 draws each overlay in its font; Shared Defaults font is the "Follow app default". Owner checked in game 12-19: fonts work |
| F23 | C8 | See-through changes nothing with Box off: it only fades the box behind the bar, so with no box there is nothing to fade. Could grey it out while Box is off | Next update | S65 |
| F24 | C6-C9 | Owner wants the enemy HP bar's length adjustable on its own (longer or shorter) | Next update | S64 |
| F25 | C7 | Enemy bar on "Same as Player bar": the theme list still let you pick (e.g. Carved Runestone) and the preview showed it, but the game uses the Player bar's theme | Claude | Yes: theme list locked to "Follows Player bar", preview shows the Player bar's colours |
| F26 | C7 | "Current panel" and "Framed" read like the same thing; only Framed offers the 3 materials | Claude | Yes (owner): "Current panel" renamed "Original Nexus bar"; Bar style hint says the materials need Framed. Merging the two: next update if wanted |
| F27 | C7 | Framed enemy bar: the default Segoe UI text sits a little low, over the line (Box off) | Claude | Yes: with Box off the top row rides 3 px higher and Framed's line 2 px lower; addon 1.18.23 |

**Quick re-checks 12-19 (owner): all pass.** The partner addon tab shows Smalls and Tiny; Sets (F10/F11) "looks amazing";
G13 Runes & Wards leads with Use Selected Rune / Next rune (F6); Hotkeys "Use or select a specific rune" (F7).
Left before release: F27 name line in game after addon 1.18.23.

## Release (after the retest)

Claude merges into main, builds, runs the full suite, and shows you the release notes. Release only on your word.

**Released 2026-12-19 on the owner's word:** v2.11.0 (commit 66bc814, addon 1.18.23, framework 1.2.40). Main was
fast-forwarded to next/app 4244fb3 (full suite 3928 passed, 1 skipped; GitHub Tests passed). Notes on the GitHub
Release, archived as `docs/archive/RELEASE-NOTES-2.11.0.md`. After release: a multibox tester runs A12 and C10.
