> Archived 2026-12-27, when 2.12.0 was released. Rows still unticked were not confirmed in game; see S85 in `docs/LIVE-TEST-RUNNING-LIST.md`.

# 2.12 test checklist

The one list to test from. It replaces `TEST-PLAN-2.12.md` and the "waiting on a test" rows of the running list; both old
versions, with every result so far, are in `docs/archive/`. C numbers are the same as in the old plan. Problems go in
"Found" at the bottom, get fixed in one round, then a short retest.

**Already passed:** app pages A1-A35 and install B1-B3 (2026-12-20). The parser board and app page also looked right
through one full Omen run (first pass on C2 and C3).

**Agent pass 2026-12-26** on `837530a`, off screen, on a copy of the settings and lists: full suite 4,440 passed, 1 skipped, 0 failed; the built exe passes its startup check; I1-I4 and T1-T4 pass. Then Found 4, 5 and 13 were fixed: full suite 4,465 passed, 1 skipped, 0 failed, and the rebuilt exe passes its startup check. The addon is still 1.24.0.

**Agent pass done 2026-12-21** on made-up data, off screen. The owner's app look is done too (12-21); the in-game session is what is left.

## 1. App only, no game needed

An agent runs these first, on a copy with made-up data, and writes the result in the last column. The owner only does the
"Owner" part.

| # | Check | Owner | Agent result |
|---|---|---|---|
| N1 | **System tray:** X hides the window, nothing in the taskbar or Alt+Tab, a one-time note the first time. The tray icon and starting Nexus again both bring it back. Right-click has Open and Quit, and Quit really closes it. With the Settings switch off, X quits. Unsaved changes are asked about on Quit | Try X, the tray icon and Quit once on the real desktop | Pass 12-21 with a stand-in tray: hide, one-time note, reopen, Quit, switch off, unsaved question. Owner 12-21: tray and note work on the real desktop |
| N2 | **JSE armor table:** each row shows its item icon | | Pass 12-21 (seen in the page pictures) |
| N3 | **Skillchain search:** 3 players, 6 steps, Shortest and Longest first: no windows flash, "Calculating…" shows, the app stays usable | Glance: no flashing windows | Pass 12-21 in automated page tests: Calculating shows, the page stays usable, no stray windows at startup. Owner 12-21, real desktop: no flashing windows, 6 steps with 3 people and Longest first came up fast, Calculating showed |
| N4 | **Hotkeys:** on G13 Controls, a keyboard "Also on" chip opens Hotkeys on the right modifier page and highlights that key's row | | Pass 12-21 |
| N5 | **Job Status Panel card** on Addons & Plugins: on/off per character, look, font and size; the preview follows each change | | Pass 12-21 in automated page tests |
| N6 | **Custom modes** on the Sets page: + Add mode under Engaged, give it gear, Remove it, Restore it: the gear comes back | | Pass 12-21 in automated page tests: the gear comes back |
| N7 | **Addon details panel:** edit a setting, Save, then close it with × and with Esc, many times: no crash | | Pass 12-21: 21 of 21 repeat runs clean, on top of 60 of 60 when it was fixed |
| N8 | **Themes:** all nine readable on every page, dialogs and menus included; Nexus looks as it did before | Look through your favorites | Pass 12-21: every page, a menu and two dialogs in all nine. Nexus matches the old version exactly on every page but Settings, which has the new picker. Owner 12-21: themes look good. Two older flaws under Found |
| N9 | **Theme picker:** one click switches at once, text size is kept, the theme is still there after a restart, keyboard works | | Pass 12-21. A switch takes about 4 s after every page has been opened (was 15 s before the fix) |
| N10 | **Windows title bar** follows the theme, light for Parchment and Frost | Glance | The right color is asked for in every theme (test only). The real title bar is the owner's part. Agent 12-25, real window: light for Frost, dark red for Crimson, back to Nexus. Popups differ: Found 5 |
| N11 | **Sync checkbox:** off at first. Ticking it makes the app take the overlays' theme. Then either pick changes both; overlays with their own theme keep it | | Pass 12-21: ticking sends nothing to the game; each pick saves once and sends once; an overlay's own theme is kept |
| N12 | **No back-to-back turns** on the Skillchain Calculator: off at first. On, no player does two steps in a row; toggling clears old results; with one player it says why nothing was found | With 3 players, tick it, Find routes, and see that the names alternate | Pass 12-21: same routes as checking every one by hand, with every sort and filter; fast at 6 steps with 3 players; fits at narrow width and 130% text in Nexus and Parchment. Agent 12-23, real buttons off screen with the game's own weapon data: names alternate in all 53 routes |
| N13 | **Skillchain page remembers:** party, Plan for Sortie and every setting come back after a restart | Add your party, close Nexus fully (tray icon, Quit), reopen | Pass 12-21 in automated page tests. Agent 12-23, real buttons off screen with the game's own weapon data: party, Sortie and settings came back |
| N14 | **Saved parties:** save by name, load, replace, delete. Loading over a party you haven't saved asks first | Save one party and load it back | Pass 12-21 in automated page tests. Agent 12-23, real buttons off screen with the game's own weapon data: saved, loaded with the question, deleted |
| N15 | **Magic Burst, Opens, Closes** filters show only matching routes; an impossible choice says why | Pick an element and an opener, Find routes | Pass 12-21: opener and closer match checking every route by hand. Agent 12-23, real buttons off screen with the game's own weapon data: every route opened, closed and burst as picked; an impossible pick says why |
| N16 | **Rest 2 steps** beside No back-to-back turns: each player waits 2 steps; needs 3 or more players for longer chains | | Pass 12-21: matches checking every route by hand. Agent 12-23, real buttons off screen with the game's own weapon data: every player waits two steps in all 31 routes |
| N17 | **Copy** on a route: one line of 120 characters or less for party chat; long routes shorten names and drop details to fit | Paste one into party chat in game | Pass 12-21 in automated page tests; not pasted in game yet. Agent 12-23, real buttons off screen with the game's own weapon data: copied line matches, longest 120 |
| N18 | **Previews match the settings (S67):** every setting on the Player, Enemy and Party bars, Burst glow, G13 and Parser cards shows in its live preview | Change a few on Player bars | Agent 12-23: a test changes every setting on all the cards and sees each preview change. Agent 12-25, real window: Player bars style, layout and pet bar side, and the Party bars settings, all show in the preview. Size sliders not moved. Agent 12-26, off screen: all ten size sliders move, save and redraw their own preview, and leave the others alone |
| N19 | **Docking preview (S66):** with docking on, the Parser and G13 previews show the tab on the chosen edge; a click slides the board out and back, smooth or instant | Click both tabs once | Agent 12-23, off screen: every edge, smooth and instant, slides out and back on the Parser card; G13 in page tests. Agent 12-25, real window: both tabs slide out, the parser one back in too; Bottom edge and Instant work. Handle gap: Found 4 |
| N20 | **Character order (S46):** right-click a character at the top to mark a main (always first, with a star); drag the others into any order. It never changes which character is showing, and is there after a restart | With both characters on, mark Smalls and restart Nexus | Agent 12-23, off screen: reordered with the keyboard, the active character stayed, and the order was there after a restart; the main and star in page tests. 12-25: still to do in the real window; the character row only shows with the game connected. Agent 12-26, off screen with two made-up characters connected: the main goes first with a star, the active one stays |
| N21 | **G13 key card (S69, S70):** a picked weapon skill lists which of your other bound ones chain with it; a line shows when your job or level can't use the action | Pick two or three weapon skill keys: do the chains look right? | Agent 12-23, off screen: with the game's own weapon data, the chains and who goes first are right; Utsusemi without NIN is flagged. Agent 12-25, real window: Savage Blade and Chant du Cygne chain as they should (staged, then reverted). The job or level line was not seen |
| N22 | **Commands tab (S68)** in the addon details panel: the addon's `//` commands, what each does, and Copy | Open it on two addons you know | Agent 12-23, off screen: opened on every installed addon; 57 list commands, Copy works, the rest say they have none. Agent 12-25, real window: opened on four addons. GearSwap has full descriptions; Homepoints, GearInfo and Omen show only the command name. Copy not clicked. Agent 12-26, off screen: Copy puts the command on the clipboard |
| N23 | **Party icons and buffs (S78)** on the Party bars card: both off at first; the preview follows each switch, the headpiece set (Artifact, Relic, Empyrean), the box and its theme | | Agent 12-23, off screen: both off at first; each set, the box, its theme and the buffs all change the preview. Agent 12-25, real window: icons, the three headpiece sets, the box and buffs all change the preview. Box theme and buff side not tried. Agent 12-26, off screen: every box theme and buff side changes the preview |

## 2. Before the game

- [x] Claude: back up the addon folder and install addon 1.20.15 (12-21)
- [x] Settings: update the GearSwap framework to 1.4.0, owner 12-21 (it backs up the old one)
- [x] Claude: back up and install addon 1.21.0, final test build with every feature in it (12-23, app from `b554120`)
- [x] Claude: back up and install addon 1.22.0, final test build (12-23 afternoon, app from `4c0ec9e`)
- [x] Settings: update the GearSwap framework to 1.4.1 (12-25, backup kept). Stats Overlay and Bag Readout turned on for both characters
- [x] Claude: back up and install addon 1.22.1 with the fixes for Found 6-12, app rebuilt (12-25)
- [x] Claude: back up, then install addon 1.23.0 and the rebuilt app together, app from `c3ea68b` (12-25)
- [x] Claude: back up, then install addon 1.24.0 and the rebuilt app together, app from `322ba96` (12-25). Full suite: 4,440 passed, 1 skipped
- [x] Settings: update the GearSwap framework to 1.4.2, checked in the files 12-26 (sizes for the G13 overlay and Job Status Panel)
- [x] Claude: back up, then install addon 1.24.2, framework 1.4.3 and the rebuilt app, app from `0e1bdfb` (12-26, Found 16-25, 27, 28). Full suite: 4,488 passed, 1 skipped, 1 hit its 30-second limit under load and passed alone
- [x] Reload for 1.24.2 (owner 12-26: no errors)
- [x] Claude: back up, then install addon 1.24.3, framework 1.4.4 and the rebuilt app, app from `5d2714b` (12-26, Found 29-31). Full suite: 4,487 passed, 1 skipped, 4 hit their 30-second limit under load and passed alone. Backup: `vn-before-1.24.3-2026-12-26`
- [x] (owner 12-26) Both characters again for 1.24.3: `//lua reload vanadielnexus`, `//gs reload`
- [x] Claude: back up, then install addon 1.24.4 and the rebuilt app, app from `dade297` (12-26, Found 32). Full suite: 4,494 passed, 1 skipped. Backup: `vn-before-1.24.4-2026-12-26`. The framework stays 1.4.4
- [x] Claude: back up, then install addon 1.24.5 and the rebuilt app, app from `392f029` (12-26, Found 33). Full suite: 4,496 passed, 1 skipped, 1 failed; the failing settings test was corrected and passed on its own. Backup: `vn-before-1.24.5-2026-12-26`. The framework stays 1.4.4
- [x] Both characters again for 1.24.5 (this also brings in 1.24.4): `//lua reload vanadielnexus`
- [x] Claude: back up, then install addon 1.24.6, framework 1.4.5 and the rebuilt app, app from `6ce89a4` (12-26, Found 34-36). Full suite: 4,497 passed, 1 skipped; 1 failed only because the run split a pair of tests, and passes with its file run whole. Backup: `vn-before-1.24.6-2026-12-26`
- [x] Both characters again for 1.24.6: `//lua reload vanadielnexus`, `//gs reload`
- [x] Claude: back up, then install addon 1.24.7, framework 1.4.6 and the rebuilt app, app from `416102b` (12-26, Found 37, 38). Backup: `FFXI-Backups/vn-before-1.24.7-2026-12-26`. Full suite: 4,498 passed, 1 skipped
- [x] Smalls again for 1.24.7: `//lua reload vanadielnexus`, `//gs reload`
- [x] Claude: back up, then install addon 1.24.8, framework 1.4.7 and the rebuilt app, app from `7fd2826` (12-26, Found 37, 38 again). Backup: `FFXI-Backups/vn-before-1.24.8-2026-12-26`. Full suite: 4,509 passed, 1 skipped
- [x] Smalls again for 1.24.8: `//lua reload vanadielnexus`, `//gs reload`
- [x] Claude: back up, then install addon 1.24.9 and the rebuilt app, app from `710ea6d` (12-26, Found 39). Backup: `FFXI-Backups/vn-before-1.24.9-2026-12-26`. Full suite: 4,510 passed, 1 skipped. The framework stays 1.4.7
- [x] Smalls again for 1.24.9: `//lua reload vanadielnexus`
- [x] (owner 12-27: finished testing with Tiny) Tiny, next time on, for 1.24.9 and framework 1.4.7: `//lua reload vanadielnexus`, `//gs reload`
- [x] Both characters: `//lua reload vanadielnexus`, `//gs reload`, `//vn scan` (Nova with the owner 12-26; an error line came up: Found 18)

## The 10 left before the release (12-26, suggested by Claude)

The other open rows below are nice to have and need not hold the release.

1. 1.24.8 and framework 1.4.7 are installed (12-26): a look at the bag dots, the line above Gil and the TH / Kiting boxes (Found 37, 38). **Pass, owner's picture 12-26**
2. `//vn layout` on the character not picked in Nexus: after about 3 seconds chat says to pick it (Found 27)
3. C4: the parser clock stops about 10 seconds after a fight and starts again on the next hit. **Pass, owner 12-26**
4. P6: party casting for an interrupted spell, an ability and a weapon skill. **Pass, owner 12-26**
5. C15: a job ability recast on a G13 key. **Pass, owner 12-26**
6. G8: your own `/check` still prints. **Pass, owner 12-26**
7. L6: names on the loot pop-ups (Found 36), and a Rare item you already own. Waits for normal play (owner 12-26)
8. L8: both characters on, each lots for itself only
9. T5: reload Treasury from its tab. **Pass, owner's picture 12-26**: it unloads and loads again without an error; the new list acting on a drop not seen yet
10. P11 and C34: a busy fight with both characters on; note any stutter

**Owner 12-27:** testing with Tiny is finished (rows not named one by one). The high lotter's name (Found 36) could not be
tried without a group; assumed to work, to be watched in normal play. Release preparation started.

## 3. In game: new features and fixes first

**Short on time? Do these in this order,** then the rest of the list:
1. Both characters: `//lua reload vanadielnexus`, `//gs reload`, `//vn scan`
2. P1, P2, P5: sizes unchanged, new party bars on, pet bar covered
3. L1, L2, L3: the pop-ups show, one click lots, Pass passes
4. I1 to I5: the trusted names list
5. T1 to T4: the Treasury tab, app only
6. Then P3, P4, P6-P11, L4-L8, I6, T5, G1-G22 and section 4

**New party bars and sizes (addon 1.23.0), first**
- [x] P1 (Nova with the owner 12-26: pass by the owner's look) **Nothing changed size** by itself after the update, on both characters
- [ ] P2 (Nova with the owner 12-26: the "PARTY" strip in the picture is Nexus's own header, not the game's title, so no fault there; rows, six members and clicks left) **Turn on the new bars:** Party Bars card, Layout: Stacked. It snaps by itself. Bars line up with the game's rows, solo and with six; the "Party" title is covered; the Target box and "Locked" are untouched; clicks still pick members
- [ ] P3 (Nova with the owner 12-26: names and numbers all visible; MP hard to read, Found 20, fixed and passes; cut-off text unclear) **Text:** nothing cut off, no letters on the bars, long names complete. Real game text may sit a pixel off
- [ ] P4 (Nova with the owner 12-26: Tiny's icon never showed, Found 19) **Headpiece icons** stay after a style switch and when a member joins
- [ ] P5 (Nova with the owner 12-26, Leviathan: covered and cleared, the arrow stayed; the owner finds the box a bit funny looking. Buffs and other pets left) **Pet bar:** fully covered, with several pets and long pet names; buffs and arrows don't move when the pet comes or goes
- [x] P6 (owner 12-26: casting shows beside the name and moves the buffs over; interrupts, abilities and weapon skills work) **Casting** on: spells, an interrupted spell, abilities, weapon skills, trusts. In Wide the box may cover chat Window 2 for a moment
- [x] P7 (owner 12-26: works both ways) **Keep clear of chat Window 2** off: buffs spread further left. On: they stop before it
- [ ] P8 (Nova with the owner 12-26: Wide, snap off, dragged: stays put after a reload. Styles and TP symbols left) **Wide, a few styles and TP symbols,** then snap off: it can be dragged and stays put after a reload
- [ ] P9 (Nova with the owner 12-26: party bars match the game's own party names, a little smaller than chat; the chat font may have been made larger. No verdict) **100% on each overlay** looks as big as the game's chat text. A very large one can still be dragged
- [ ] P10 **Start the game before Nexus:** the overlays keep their sizes and the party bars their look
- [ ] P11 (owner 12-26, full party: a few small stutters, nothing major, cause unknown; another player had four characters on without trouble) Both characters in a busy fight with the new bars, buffs and casting on: no stutter

- [x] G1 (owner 12-26, NIN: off by default; once ticked it shows, counts and shadows are right, and it stays put after a reload) **Job Status Panel** on NIN: four tool counts, spare toolbags and shadows are right and change while casting. Drag it, reload, it stays put. Lost it: `//gs c ps panel reset`
- [ ] G2 **Custom mode:** cycle to the one from N6 in game; its gear goes on. Remove it, then Restore it
- [ ] G3 G1 and G2 on the second character; the panel is on or off per character
- [ ] G4 **Utsusemi:** pulls ninja tools from the Satchel, and opens a toolbag when no loose tools are left
- [x] G5 (owner 12-26: believes it passes; it also shows with nothing targeted, and the owner is fine with that) **Skillchain readout** follows the mob you have targeted
- [ ] G6 **Start / Pause** on the parser board: Start when stopped or paused, Pause otherwise, no "Sure?" step. Start waits for the first fight
- [ ] G7 **Party bars** line up with the game's party list: names and numbers on the right rows, nothing overlapping
- [x] G8 (owner 12-26: level lines still show for enemies such as Vampire Leech, Found 32; fixed in 1.24.4, owner 12-26: no level lines now; own `/check` still prints) **Enemy level check** stays out of chat; your own `/check` still shows
- [ ] G9 With sync on (N11), changing the app's theme changes the overlays in game
- [ ] G10 (Nova 12-26: only green and blue seen, Found 22) (owner 12-26: mode changes and `//vn find` look good; Weapon Set and Kiting left) **Chat colors (S80):** `//vn find ore`: item, place and the rest are three different colors and easy to read. Change a mode, pick a Weapon Set, turn Kiting on and off: the changed part is green, also when a long line wraps
- [x] G11 (owner 12-26, picture: accuracy, attack, both off-hand numbers, evasion and defense all match `/checkparam`, whose own reply still prints; chat quiet. Zoning passes too) **Stats overlay (S76):** turn it on in Addons & Plugins. Accuracy, attack and defense match `/checkparam`; the numbers stay up through GearSwap swaps; nothing extra shows in chat. Your own `/checkparam` still prints
- [ ] G12 **Haste on it:** Haste II, a March, Samurai Roll and Geo-Haste each move the haste and TP numbers sensibly; gear haste and Store TP match what you wear; `~partial` shows only when something is really unknown. Zone with a buff up: it stays
- [ ] G13 **Its look:** all five styles, Cards at your normal size (nothing cut off), the layout editor's changes show in game, a job change brings that job's layout, drag it and reload: it stays put
- [ ] G14 (Nova with the owner 12-26, Row: all 16 counts and gil match, nothing cut off. Moving items, orange and red, hidden bags and dragging left) **Bag readout (S77):** counts and gil match the game and change when items move; orange and red come on at your numbers; a hidden bag is gone; row and column; drag it and reload
- [x] G15 (owner's report 12-26, run with Nova: sizes look good; not in Nova's notes) **Parser board size (S71):** 78, 111 and 167% (the old 70, 100 and 150%) are sharp and Start / Pause and Reset still click
- [ ] G16 **Saved players (S81):** save a geomancer with an Idris: Geo-Haste reads about 40.7%. Also after a reload with the buff already up, and with another geomancer in the alliance
- [ ] G17 `//vn stats on|off|reset` and `//vn bags on|off|reset` work. With both overlays on for both characters, no slowdown
- [ ] G18 **Party job icons (S78):** each member's own job headpiece sits beside the name at a small and a large size, "over the game's list" included. Artifact, Relic and Empyrean each change it; the box follows the theme, takes its own theme, or goes away. A job change updates it
- [ ] G19 **Party buffs (S78):** each party member's buffs show and clear with the real ones; extra ones show as +N; the row stays on screen and covers nothing; no slowdown in a busy fight
- [ ] G20 **Own sizes (S67):** the size sliders for the Info line, Player bars and Party bars change only that overlay. Under 100% the box shrinks with the text
- [ ] G21 **Enemy bar "same as my player bar"** takes the player bar's theme too
- [x] G22 (Nova with the owner 12-26: pass) **Info line pills (S44):** tick Separate on one reading: it becomes its own pill; drag it and reload: it stays put. Untick it: it goes back in the line

**Loot pop-ups (addon 1.24.0)**: tick the card first
- [ ] L1 (owner 12-26: looks like a pass from a short look, with Tiny in the party but in another zone; more in real play) Kill something alone: gil, crystal and item pop up with the right names, icons and amounts, gil only once
- [x] L2 (owner 12-26, in a full party: one click cast one lot) In a party, or with Tiny: a pool item says "Click to cast lots". Click it once: one lot is cast, and the number matches the chat log
- [x] L3 (owner 12-26: Pass only passed) **Pass** on another item: it passes, and nothing is lotted
- [ ] L4 Drag the stack by an item: it moves, nothing is lotted, and it stays put after a reload. Clicks never reach the game behind it
- [ ] L5 (owner 12-26: `//vn loot` brings it back; pointing at it left) Point at a pool item: it stays. Let one run out, then `//vn loot`: it comes back
- [ ] L6 (owner 12-26: no name shown, Found 36; the Rare item in normal play later) Someone else wins: it says who. A Rare item you already own: it says so and casts nothing
- [ ] L7 Gil in a party: the amount is your own share, the same as the chat log
- [ ] L8 Both characters on: each shows and lots for itself only; no slowdown

The Treasury addon passes by itself on anything in its Pass and Drop lists, and lots on its Lot list. For L2, L3 and L5 use an item that is on none of them.

**Trusted names list** (Addons page, In-Game Tools card)
- [x] I1 (agent 12-26, off screen, copy of the real list) Every name from before is there, spelled the same
- [x] I2 (agent 12-26; picking a suggestion fixed, Found 13) Type a name and press Enter: it is added, and the box is ready for the next one
- [x] I3 (agent 12-26) Type another and click Save: same result. A repeat, or a name with a number in it, is refused and says why
- [x] I4 (agent 12-26) Right-click a name, Remove: only that one goes. Restart Nexus: the list is as you left it
- [x] I5 (owner's report 12-26, from earlier tests, both directions; not repeated on 1.24.1) In game, solo, with the checkbox on: an invite from a listed name is accepted (try Tiny)
- [x] I6 (owner's report 12-26, from an earlier test; not repeated on 1.24.1) Remove that name and invite again: it is not accepted

**Treasury tab** (Addons page, or the button on the Loot Pop-ups card). Change nothing you want to keep: these are the real lists
- [x] T1 (agent 12-26, made-up connection; look once with the real game on) The top says Treasury is needed for these lists, that the pop-ups don't need it, and whether it is missing, not loaded or loaded. Right with the game closed and with it on
- [x] T2 (agent 12-26, all lists compared with a copy of the real file) Pass, Lot and Drop are easy to find for Everyone and for each character. AutoDrop on or off is right for each
- [x] T3 (agent 12-26, on a copy) Add an item to **Pass**, review and save, then remove it and save: both stick, and a backup is kept
- [x] T4 (agent 12-26) A made-up name can't be added. (A name in the file that matches no item is marked and can be removed: passed 12-25 in automated page tests; the real lists have none)
- [x] T5 (agent 12-26: the reload goes once to each character; owner's picture 12-26: Treasury unloads and loads again without an error) Reload Treasury from the tab, with a Drop list you are happy with: the game uses the new list

## 4. In game: the rest

**Combat parser** (pick the first character as the parser)
- [ ] C1 Only Smalls parses; Tiny shows nothing and has no slowdown. Switch the parser to Tiny in the app: it moves
- [ ] C2 Turn the board on: it shows on Smalls only. `//vn parse start`, fight: board and app page update about once a second; app chart draws
- [ ] C3 Compare against the game log for one fight: swings, weapon skills, spells, damage taken look right
- [ ] C4 (owner 12-26: the clock works; Pause and Reset not mentioned) Stop fighting ~10 seconds: the clock freezes; next attack resumes it. Manual Pause stays paused through hits; Reset clears everything. Click Reset on the board itself too (it asks "Sure?"): it clears, and your own row is still there
- [ ] C5 Pets and Trusts: damage goes to the owner. (Trust damage in a party with another player may be left out when the game doesn't say who owns it: note what you see)
- [ ] C6 Export: all 4 formats paste correctly (Discord, FFXI line ≤ 120 characters, CSV, JSON)
- [ ] C7 Send to Party: one summary line in /p, with readable numbers (like 1.95M) and the same damage per second as the board. Click again right away: "wait a moment". Try /l and /l2 if you're in a linkshell. Starting, pausing, zoning, switching the parser never post anything
- [ ] C8 Board sizes Small / Medium / Detailed; only Detailed splits the bars by source. Flip looks and Box off in a bright zone: readable
- [ ] C9 Board hides on Clean Screen, in menus (if "hide in menus" is on) and in `//vn layout`; comes back after
- [ ] C10 (owner 12-26: layout mode opens and saves out of combat, loot pop-ups moved; it did not open in a fight, Found 27. Cancel and the parser frame left) Drag the board; move it in `//vn layout` ("Combat Parser" frame), Cancel once, then Save. Reload: it stays. Each character keeps its own spot
- [ ] C11 Zone mid-parse: it pauses, no errors

**G13 overlay**
- [ ] C12 (owner's pictures 12-26 at 77%, NIN and RDM: the header overlaps and cuts names, Found 24; after the fix, RDM at 77% passes by the owner's picture; other sizes and Flat left) Header: name, job and modes on top, bank pills underneath; nothing cut off at 78% and 167% size (the old 70% and 150%), Keycaps and Flat
- [ ] C13 Keys coloured by action type (weapon skill, spells all cyan, job ability, pet, item, addon, mode); none grey unless empty
- [ ] C14 Top stripe ↔ Left stripe switches live. Box off: keys float on the game, readable on snow
- [x] C15 (owner 12-26: works, with a picture of Refresh III counting down; bank switching passes on framework 1.4.4; an ability works too) **Recasts** on: a spell and a job ability on cooldown count down on their keys and clear when ready; match the game's recast. Weapon skills, items and empty keys show none. Switch banks mid-cooldown: no timer on the wrong key
- [ ] C16 Both characters: each overlay shows its own recasts
- [ ] C39 G13 overlay at **70%**: the header shows the job, the bank pills and the page name in full (S62)

**Enemy bar debuff timers**
- [ ] C17 (owner 12-26: the debuff is replaced and its timer refreshes; a resist not mentioned) Land Dia, then Dia II: the timer replaces, ~2:00. Recast: refreshes. A resist leaves the timer alone
- [ ] C18 Sleep, then wake it with damage: clears. A debuff wearing off on its own clears; mob dies: row clears. Switch targets and back: time left is right
- [ ] C19 Bind, Gravity, Helix, or anything after Saboteur: icon with **no number** (on purpose)
- [ ] C20 Timer lengths are the game's base durations (no gear/merits). Write down any that are clearly off
- [ ] C21 Checkbox off in the app: numbers go away, icons stay. Back on: numbers return

**JSE neck and earring**
- [ ] C22 Compare a neck's rank and RP in game with the app after `//vn scan`
- [ ] C23 If you have an uncapped neck: trade one Heroism Crystal at Oboro, scan again: RP left drops by 10 (or the rank goes up cleanly)

**Edge docking** (turn it on for both overlays in the app first)
- [ ] C24 (owner 12-26: pass for the tabs, parser right and G13 left; live DPS and the bottom edge left) Parser tab on the right edge of Smalls only, showing live DPS; G13 tab at the bottom showing bank and job
- [ ] C25 (owner 12-26: pass for the clicks and slides; Instant left) Click each tab: slides out in a quarter second; click the tuck handle: slides back. Try Instant. While open, the tab shrinks to a slim handle, and its arrow is an arrow, not an empty box
- [ ] C26 (owner 12-26: pass from chat; from a G13 key left) `//vn dock parser` and `//vn dock g13` from chat, then from a G13 key
- [ ] C27 Try each edge. Drag a tab along its edge and toward the corners: stays clear of corners; two tabs on one edge don't overlap
- [ ] C28 Tab styles arrow and label; Box off: the tab keeps its soft pill on bright snow
- [x] C29 (owner 12-26: pass; the old click leak was ReShade) Clicking a tab never moves your character
- [ ] C30 Smalls docked, Tiny open: relog both, each keeps its own state and tab spot
- [ ] C31 While docked: G13 keys and recast timers stay hidden until opened. Enemy bar unaffected
- [ ] C32 "Open after a fight" on: board opens ~3 s after a fight, tucks on the next pull; pull again within 3 s: stays tucked
- [ ] C33 Docking off again: both overlays return to their normal spots

**Overlay polish, find and addon loading**
- [ ] C35 Enemy bar HP length at 60%, 100% and 160% in each look (Original Nexus bar, Framed with Box on and off, the classic looks, Same as Player bar): the bar shortens and stretches; the name line, debuff icons and timers stay neat; Framed's name line still sits clear of the line under it
- [ ] C36 Parser board on **Same as Player bar**: it draws in the Player bar's theme. Change the Player bar's theme: the board follows
- [ ] C37 Parser board font Georgia: the board redraws in Georgia. Back to the app default: the look's own font returns
- [ ] C38 Find results 15, then `//vn find` something common (e.g. `//vn find ore`): up to 15 lines, then "N more"
- [ ] C40 Overlay state on request: the private partner-addon check in the private notes (skip if not set up)
- [ ] C41 Untick an addon's box for Smalls: it unloads in game and the chip goes; tick it: it loads and shows ● (S60)
- [ ] C42 `//lua unload fastfollow` by hand: Nexus doesn't pretend to see it. **Re-apply boxes**: it loads again and shows ●
- [ ] C43 A Hotkeys mode key (from A27) and a HomePoints key (from A28) both work in game

**Both characters**
- [ ] C34 Both characters in a busy fight with everything on: no stutter. Then everything docked: no stutter

## Found

| # | Check | What's wrong | Who fixes | Fixed |
|---|---|---|---|---|
| 1 | N8 | Greyed-out menu rows look the same as usable ones, in every theme including Nexus (older than the themes) | Claude | 12-21 |
| 2 | N8 | Setup checklist: the second line of a step's text is cut off, in every theme including Nexus (older than the themes) | Claude | 12-21 |
| 3 | owner | Scrolling the page over a slider, a tab row, or a dropdown you used just before changed it | Claude | 12-21: all 88 on every page checked. Selected ones still scroll (owner), and let go once you scroll elsewhere. Tabs never switch on scroll |
| 4 | N19 | Docking preview, right or left edge, wide window: the open tab handle sits far from the board. The board area fills the full width and the handle lines up with that. Preview only: in game the parser handle sits beside the board (12-25) | Claude | 12-26: the board area hugs the board on all four edges, parser and G13; app rebuilt |
| 5 | N10 | Popups from Settings (framework update question and result) have a brown title bar on the Nexus theme, not the theme color | Claude | 12-26: every popup now asks for the theme color; app rebuilt. Glance at the framework update question |
| 6 | G14 | Bag readout, row: counts, most labels and gil are cut off with "…" | Claude | Fixed in addon 1.22.1. Seen in game 12-26: Row is complete |
| 7 | G11 | Stats overlay: every number is `--` after zoning. Likely cause: gear read before an item had loaded, then never read again | Claude | Fixed in addon 1.22.1. Seen in game 12-26: all numbers back about 9 seconds after zoning |
| 8 | G22 | Info line, strip look: ZONE runs into its timer | Claude | Fixed in addon 1.22.1. Seen in game 12-26: pass |
| 9 | G11 | Stats overlay: `~partial` sits below its box | Claude | Not good enough, seen in game 12-26: with Box off the label floats above the grid. Open again: Found 21 |
| 10 | G7 | Party bars: changing from the game list to Compact panel gave a Lua error on every frame | Claude | Code fixed 12-25 in addon 1.22.1, installed 12-25; not seen in game yet |
| 11 | G22 | Info line in Calibri: the speed arrow is an empty box | Claude | Fixed in addon 1.22.1. Seen in game 12-26: a green arrow |
| 12 | G13 | Stats layout editor (app): removing a stat jumps the grid to its last row, so it looks wiped | Claude | Code fixed 12-25, repeated with real clicks in a test; app rebuilt 12-25. Agent 12-26, off screen: three removals on a 2 by 14 grid, the grid stays put |
| 13 | I2 | Trusted names: picking a suggestion with the arrow keys and Enter adds the name, but leaves it typed in the box. Enter again then says it is already on the list | Claude | 12-26: the box is empty and ready; app rebuilt |
| 14 | G13 | Stats layout editor (app): the page squeezed the grid to about two rows, so stats were hard to place | Claude | 12-26: every row shows, up to 12, then it scrolls; the stat list is taller. Full suite 4,473 passed, 1 skipped; app rebuilt |
| 15 | G11 | Stats overlay: the `/checkparam` replies fill the chat log, again and again. Nexus did not recognise its own request, showed the reply and asked again 5 seconds later; the name and item level lines were never hidden | Claude | Fixed 12-26 in addon 1.24.1. Owner 12-26, in game: the chat is quiet |
| 16 | G14 | Bag readout, column: every wardrobe reads "Mog Wardr…", so you can't tell which is which (owner's picture 12-26) | Claude | Fixed 12-26; owner's picture 12-26, in game: all eight can be told apart (Mog Satchel is cut, Found 38). Wardrobes read Wardrobe 1 to Wardrobe 8 and the column is as wide as its text |
| 17 | G13 | Stats overlay, Cards: the HASTE number is cut off ("~17.…") and so is the "DW NE…" label (owner's picture 12-26) | Claude | Fixed 12-26: cards leave room for values like ~68.75% and for DW Need. Owner's picture 12-26, in game: both show in full |
| 18 | Setup | Every reload prints "Unknown event: buff change". Windower has no such event (it has gain buff and lose buff), so the stats overlay is never told when a buff changes. "Already loaded" addon errors also print on a reload; cause not looked at yet | Claude | Fixed 12-26: it listens to gain buff and lose buff. Owner 12-26, in game: the line is gone on a reload. The "already loaded" lines were not looked at |
| 19 | P4, G18 | Party job icon missing for Tiny. The addon drops a member's job when the game sends it before that member is fully in the party list. Repeated outside the game; that this is what happened to Tiny is likely, not confirmed | Claude | Fixed 12-26, not seen in game yet: a job told early is kept until the member is listed and in sight. Owner 12-26, in game: still missing, more causes found. Cause: Tiny was on `/anon` (Found 30) |
| 20 | P3 | Party bars, Stacked: the MP number is hard to read | Claude | Fixed 12-26: the number is as large as the HP number and the MP bar stops before it. Owner 12-26, in game: easy to read |
| 21 | G11 | Stats overlay: with Box off, `~partial` floats above the grid instead of belonging to it | Claude | Fixed 12-26: it sits right above the cells in use. Owner's picture 12-26, in game, Cards with Box off: pass |
| 22 | G10 | `//vn find`: the item is green, but the place and the rest both look blue. The owner would like the quantity in its own color | Claude | Fixed 12-26: item green, quantity and place each in their own color. Owner's picture 12-26, in game: green, orange and pink, easy to tell apart |
| 23 | G15, G20 | Overlay size sliders: getting back to exactly 100% is very hard. The owner wants to type the percentage where the number shows | Claude | Fixed 12-26: click the number beside any overlay size slider, type a size, press Enter. Owner 12-26: works perfectly |
| 24 | C12, C39 | G13 overlay at 77%, Keycaps, Box off, docked left: the character name covers the end of "Nexus", the M1 pill is cut to "M", and the color dots sit out of line with their labels (owner's picture 12-26). On RDM also: bank names cut to "M…" and "M2 T", modes to "Idle No…" and "TP N…", and the recast number sits outside its box. The owner wants the whole overlay lined up at small sizes | Claude | Fixed 12-26 in framework 1.4.3. Owner's picture 12-26, RDM/NIN at 77%, M1: name, M1-M3, legend dots, modes and footer lined up and inside their boxes. M2 also passes (owner's picture 12-26): names wrap, Refresh III counts down inside its box. How: widths are worked out instead of asked from Windower, keys sit on whole pixels, names wrap before they are cut. Checked in pictures from 54% to 100% and by a test up to 200% |
| 25 | G19, P7 | Party buffs stop far short of chat Window 2 ("+3" with plenty of free room). The addon always keeps 324 pixels from the right edge, wherever Window 2 really ends (owner's picture 12-26) | Claude | Fixed 12-26: on a screen 1900 or wider the limit is 456 pixels from the right edge instead of 324. Owner 12-26, in game: buffs reach further left, and the Window 2 switch works both ways |
| 26 | L4 | Loot pop-ups: one you just got goes away before it can be dragged, and the owner did not find it on the app's Layout page. `//vn layout` in game does place it, and the owner is happy with that | - | 12-26: no change needed (owner) |
| 27 | C10 | `//vn layout` in a fight only printed "Asking the app for your layout"; the same command worked after the fight. Nexus was open both times. Most likely Tiny was the character selected in the app (owner): Nexus drops the request then and says nothing. It should say so | Claude | Fixed 12-26, not seen in game yet: after 3 seconds without a layout, the game says to pick that character in Nexus |
| 28 | G8 | The quiet enemy level check shows in chat again. Battlemod prints the reply itself. Nexus hides that line only if it sees the reply first; after `//lua reload vanadielnexus` Battlemod sees it first. Repeated outside the game. Until it is fixed: `//lua reload battlemod` | Claude | Fixed 12-26: the line is hidden whichever addon sees the reply first. Owner 12-26: looked fixed at first, then lines showed again. The rest of it is Found 32 |
| 29 | P4, G18 | Party helmets go away after an addon reload: each character only shows its own. The game tells a member's job only now and then, and the addon forgot it on a reload, on your own job change and on zoning | Claude | Fixed 12-26 in addon 1.24.3, not seen in game yet: jobs are kept, through a reload in a small file that is only trusted for 2 minutes. The first reload to 1.24.3 has no file yet. Part of what the owner saw was `/anon` on Tiny (Found 30). Owner 12-26, in game: the helmet came back by itself after a reload |
| 30 | G18, G19 | On Smalls' screen Tiny has no helmet and no buffs after Tiny left the Mog House; Refresh on Tiny shows icons for a second, then they vanish. An update without a job wiped both; zone 0 (your own zone) was read as another zone; buffs told before the member is in sight were dropped | Claude | Fixed 12-26 in addon 1.24.3. Owner 12-26, in game: Tiny's buffs show and stay. The helmet was missing because Tiny was on `/anon`, which hides the job from everyone else; with it off the problem is solved. Not a bug: an anonymous member shows a diamond |
| 31 | C15 | G13 overlay: the countdown takes up to a second to come back after a bank switch or when the overlay returns | Claude | Fixed 12-26 in framework 1.4.4. Owner 12-26, in game: pass |
| 32 | G8 | Level lines still show in chat for Vampire Leech and Numbing Blossom (owner's picture 12-26). Battlemod colors each word of a name by itself, so Nexus did not recognise names of two words or more. A second or a late reply also got through | Claude | Fixed 12-26 in addon 1.24.4. Owner 12-26, in game: no level lines |
| 33 | G11, G13, G14 | The stats readout disappears whenever a game menu is open, and engaging an enemy opens one, so it is gone in a fight. `stats_host.lua` always hides the stats, bags and loot pop-ups with a menu open; there is no setting. The owner wants a setting per overlay, so players choose when each one shows | Claude | Code fixed 12-26 in addon 1.24.5. Owner 12-26, in game: the stats stay up in a fight. The switches themselves not tried yet: Stats, Bag Readout and Loot Pop-ups each have "Hide while a game menu is open". Stats and bags stay up to start with; loot pop-ups still hide, so one can't land under a click meant for a menu. The Enemy target bar keeps its own switch, which the parser board follows. The other overlays never hide for menus |
| 34 | G11 | Stats overlay, Cards: the numbers touch the bottom edge of their cards (owner's picture 12-26). The card is slightly too short for the number (`stats_view.lua`, `row_h` 30) | Claude | Code fixed 12-26 in addon 1.24.6: taller cards, number a little higher. Owner's picture 12-26, in game: pass |
| 35 | - | Job Status Panel: the Treasure Hunter chip reads "TH …" instead of its mode (owner's picture 12-26, RDM). The chip width is guessed at 6 pixels a letter, too little for the bold text (`status_panel.lua`; needs a new framework version) | Claude | Code fixed 12-26 in framework 1.4.5: the chip is wider. Owner's picture 12-26, in game: "TH Tag" shows in full. The box itself: Found 37 |
| 36 | L6 | Loot pop-ups show the high lot but not whose it is, and don't say who won: "Name got it" only showed if the pop-up was still up when the item was won, and it usually runs out first (owner 12-26) | Claude | Code fixed 12-26 in addon 1.24.6, installed, not seen in game yet: the high lot has its lotter's name, and a short pop-up says who won even when the first one is gone |
| 37 | - | Job Status Panel: the boxes around "TH Tag" and "Kiting" are too short and sit too high, so the bottom line runs through the text and the top touches the row above (owner's pictures 12-26, Box off). `status_panel.lua`: chip height 16, row 20; needs a new framework version | Claude | 1.4.6 was not enough (owner's picture 12-26): the box still touches the row above and the words sit at its bottom. Fixed 12-26 in framework 1.4.7. Owner's picture 12-26, in game: pass: the box sits clear of the row above and the words are centered in it, placed the way the G13 overlay places its text |
| 38 | G14 | Bag readout, column: "Mog Satchel" is cut to "Mog Satc…", the line above Gil runs through the last bag, and the dots sit too high (owner's picture 12-26) | Claude | Owner's picture 12-26, in game, 1.24.7, Box off: "Mog Satchel" shows in full and nothing runs through the last bag. The dots still sit about 2 pixels high and the line above Gil can't be seen on bright ground. Fixed 12-26 in addon 1.24.8. Owner's picture 12-26, in game: pass: dots beside the middle of the letters, and with Box off the line is stronger with a dark backing |
| 39 | P4 | Party window: a member somewhere else reads "Other zone" instead of the zone's name (owner's picture 12-26; moved up from the ideas below) | Claude | Fixed 12-26 in addon 1.24.9. Owner 12-26, in game: pass: the real zone name. "Other zone" stays only when the game has not said where |

### Ideas from the owner, 12-26 (not promised for 2.12)

- Party bars: show a member's real zone instead of "Other zone", as the game's own list does. Done for 2.12: Found 39.
- Bag readout: Inventory first, then the order of the game's View House menu; more layout options.
- Layout page: more refinement, later ("that's not for now").

## Release

After the retest: merge into main, build, full suite, release notes. Release only on the owner's word.
