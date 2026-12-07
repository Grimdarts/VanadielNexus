# Running live-test list (next update)

Started 2026-11-29. Jason's plan: **finish building first, then test everything in one session**, one check at a
time. Sheets cover what players do; rare edge cases are left to the automated tests (Jason, 2026-11-30). Claude adds every new sheet here as work lands. While we test, Jason's ideas go in "Suggestions"; fixes
come after the session. Small ones can join this update, bigger ones go to the next.

## Before the session

1. Close the desktop app. Only one Vana'diel Nexus can run at a time, because both use the same ports.
2. Refresh the test app's data from your real data, so the test sees your current wishlist and sets. Claude backs
   up `VN-app\data` first, then copies `VanadielNexus\data` over it.
3. Start `C:\Users\Jason\Games\VN-app\VanadielNexus.exe`, update the GearSwap framework from the app to the
   newest version, then `//gs reload` in game.

## Test order

| # | Sheet (in `VN-app\docs\`) | What it covers | Status |
|---|---|---|---|
| 0 | (no sheet) | Framework 1.2.13: a bad hotkey is skipped with a warning instead of the whole profile being refused | PASSED 2026-12-05 (SCH, skipped Win+C and Win+F8 with warnings) |
| 0b | `LIVE-CHECKS-2026-12-06-PLAIN-CHAT-AND-WEAPONS.md` | Framework 1.2.15 (now 1.2.17 with the F4 fix): plain-English chat lines, Weapon Sets on every job, Weapon Lock, G13 Next Weapon Set, guide weapons in sets, Fill from Guide writes weapons except on WS/JA sets; Hotkeys page shows keys over FFXI built-ins (F1-F10) as "overrides FFXI", not conflicts (Vesper) | In progress 2026-12-06: A1, A2, A3, B1, B2 passed (A4 later, needs THF/WAR); B3 saved for D; B4/B5 found F6; paused 2026-12-06 for the Weapon Sets rework, which landed as 0c (B3-B5 and C are retested there); I1 (Win+C skipping) fixed by FFXI Keyboard type Compact 2 |
| 0c | `LIVE-CHECKS-2026-12-06-WEAPON-SETS.md` | Framework 1.2.18: Win+F8 cycles Default and the Weapon Sets that fit your subjob; a picked set is locked on; Default and Win+W unlock; Win+W with no set freezes what you hold; F6 (RDM/NIN weapons) and F7 (CP mantle) fixed; agreed short list of Weapon Sets per job; Sets page "dual wield" badge | In progress 2026-12-06: A1-A6 passed, A7 skipped (G13 key not mapped); B1-B5 passed (F6 fixed in game); C1-C4 passed (F7 fixed in game); D1 later (no job change right now); E1 badges pass, hover and group fail (I3, I4); E2 passed. Left: D1-D5 (job changes). I1-I4 fixed 2026-12-06 in framework 1.2.19 and the app (uncommitted), plus wider splitter handles (Jason); retest section F (F1 passed; paused 2026-12-06, resume at F2), then D1-D5. **2026-12-07: F1-F7 PASSED** (framework 1.2.19, rebuilt test exe). D1-D5 deferred: Jason tests each job when he plays it and reports problems (same framework code as RDM) |
| 1 | `LIVE-CHECKS-HOTKEYS-ESSENTIALS.md` | Hotkeys page, what a player does: set keys, search, Revert, Apply, job-only keys, Job files speed, Move, Turn off, closing with changes (11 checks, about 20 minutes) | In progress 2026-12-05: 1 passed after fixes F1-F3; 2 passed on SCH (Haste on Ctrl+Shift+H); 3, 4, 5 passed; 6 saved for later (needs a job change); 7 passed; 8 and 10 saved for later (change a job file + reload); 9, 11 passed. Left: 6, 8, 10 |
| 2 | `LIVE-CHECKS-LC46-PAGE-NAMES.md` | G13 page names, Controls on/off button, "Controls start on" | In progress 2026-12-05 (on SCH): A1-A5 passed (Controls.lua checked: shared M2 "Travel", SCH M2 "Routes"); A6, A7 passed |
| 3 | `LIVE-CHECKS-1.2.2-HOTKEYS.md` | Leftover framework hotkey, teleport-ring and G13 overlay checks (skip anything about the Hotkeys page itself) | Partly done |
| 4 | `LIVE-CHECKS-2026-11-29-BATCH2-SETS.md` | Auto-Build empty sets, New set… checkboxes, mouse wheel | PASSED 2026-12-07 (quick version, nothing saved): E1, F1, F2, G1-G3; G1 failed then fixed (I1), long dropdowns now scroll (I2). E2-E4, F3 skipped |
| 5 | `LIVE-CHECKS-2026-11-29-BATCH3-RUN-AM3.md` | RUN Epeolatry AM3 and BLU Tizona AM3 sets, framework 1.2.7, now part of 1.2.10 (section E) | Not started |
| 6 | `README.md`, `docs/USER-GUIDE.md`, `RELEASE-NOTES-DRAFT-next.md` | Read the player docs and release-notes draft (no game needed) | PASSED 2026-12-07: Claude brought the 12-05 to 12-07 work into all three; Jason approved |
| 7 | `LIVE-CHECKS-2026-11-29-BATCH5-SMN.md` | SMN idle sets per avatar, Ifrit pact accuracy, Engaged Perpetuation switch (framework 1.2.10) | Not started |
| 8 | `LIVE-CHECKS-2026-11-29-BATCH6-SMN.md` | SMN Air, Fire and Light Spirit idle sets (framework 1.2.11) | Not started |
| 9 | `LIVE-CHECKS-2026-11-30-BATCH8-SMN-HYBRID.md` | Burning Strike and Flaming Crush stay on Hybrid gear at any pet TP (framework 1.2.12) | Not started |
| 10 | (no sheet; compare with `Archive\Screenshots\Sidebar-Icons-2026-11-30\sidebar-mock-5.png`) | Sidebar icons match the approved mockup, light up on hover and selection, compact mode (narrow the window below 1100 px) | PASSED 2026-12-07 (Jason: "look great") |

Nova batches 4, 5 and 6 added no new gear-guide rows (no exact guide matches), so there is nothing new to tick in Auto-Build.

## Suggestions for the next update

| # | From check | Idea | Size |
|---|---|---|---|
| S1 | 0 (1.2.13 fix, 2026-12-05) | On SCH the chat log warns about two all-jobs keys every time: Win+C (CP mode, SCH has no CP feature or CP set) and Win+F8 (no Weapon Sets declared). Working as designed, but noisy. Maybe make keys like these job-only, or warn once per session instead of on every load | Small. 2026-12-06: Win+F8 gone (every job with sets has Weapon Sets now); the Win+C line is plain English |
| S2 | 0b A3 (2026-12-06) | Win+C dropped every other press until Jason set FFXI's Keyboard type to Compact 2: in the other mode a key press opens the chat line, and the framework's keys only fire while chat is closed. Add a line to the User Guide (hotkeys section): use a Compact keyboard type, or keys will seem to skip | Small (docs only). Done 2026-12-07: User Guide Hotkeys section and release notes |
| S3 | 0b A3 (2026-12-06, screenshot) | The Win+K line on RDM ends `Kiting set is missing.` while the Win+C line says what to do. Match it: `RDM has no Kiting set, so movement-speed gear cannot be turned on. Add a Kiting set (Utility > Kiting) in Vana'diel Nexus.` (`controls.supports_hotkey`, plus `routing.supports_command` if it has its own wording) | Small; batch with the next framework fix this session |
| S4 | 6, docs review (2026-12-07) | **New Weapon Set… in the app (Jason: next release, don't forget).** Today players add a Weapon Set by hand-editing `Sets/<JOB>.lua`, too hard for many. Sets page button: type a name, pick main/off-hand/ranged from owned weapons, dual wield worked out from the off-hand, optional subjob limit, Apply writes the definition with a backup (same writer as Fill from Guide), then `//gs reload`. Rename and Delete with it. Framework already accepts any `weapons.<Name>` (no framework change). Then update the guide's Weapon Sets section to point at the button | Medium; first slice of the next update |
| S5 | 4, Batch 2 Sets (2026-12-07, screenshot) | At 130% text size in a narrow window the Sets page toolbar buttons are cut off ("Reload fi", "om Gui", "wap sett", "New set.."). Let the toolbar wrap onto a second line (`widgets.FlowLayout`) or shorten labels, so nothing needs a full-width window | Small; next update (Jason) |

## Fixes found during the session

| # | From check | What went wrong | Fix now / later |
|---|---|---|---|
| F1 | 1.1 | 96% keyboard didn't match the RK F99: F-keys had gaps, Home sat beside 6, the top-right row was Del/Ins/PgUp/PgDn. Now Esc F1-F12 PrtSc Del (over Bksp), then Home (over Num) Ins PgUp PgDn; arrows and numpad bottom row line up | Fixed now (uncommitted) |
| F2 | 1.1 | Numpad + and Ent were one row high on the 96% and full-size boards; they're two rows tall now | Fixed now (uncommitted) |
| F4 | 2.B1 | Game froze three times (pol.exe "stopped interacting with Windows": 12-05 3:00 and 3:02 PM, 12-06 9:00 AM). Jason found the trigger on 2026-12-06: **dragging the G13 overlay window in game**. The overlay's mouse handler moved the text, measured it and saved the layout file on the game's window thread | 1.2.16 (drag applied on the next frame) still froze **on letting go**. Cause: on release the overlay called `windower.create_dir` for `%APPDATA%\VanadielNexus`, which never existed, so the save never worked either. Fix (uncommitted) in framework **1.2.17**, installed: the position is saved in the profile's `.live` folder (already there), and the overlay never creates folders. **Retest PASSED 2026-12-06**: no freeze on letting go |
| F5 | 2.B1 | During the 3:02 freeze the test app saved Someonesmall's inventory as 53 items (was 1234). Test copy only; .bak kept. The app must not replace a full inventory with a partial one | Fixed 2026-12-06 (uncommitted): a finished scan with under half of a 100+ item inventory is ignored until the same count repeats; the test copy had already recovered (1221 items) |
| F6 | 0b B4/B5 | RDM weapons never swap, even unlocked with no Weapon Set picked: the Cudgel stayed through engage and casting although the engaged sets name Naegling + Genmei Shield | Fixed 2026-12-06 (uncommitted) in framework **1.2.18**, installed. Cause: Jason was RDM/**NIN**, and the framework used `engaged.DW` (neck and earring only) *instead of* `engaged`, so no weapons or body gear went on. The DW set is now laid over the engaged set (Jason chose this). Retest: sheet 0c, section B |
| F7 | 0b A3 | CP mantle never comes off: Mecistopins Mantle is on the no-swap list, so after CP mode puts it on, turning CP off leaves it on | Fixed 2026-12-06 (uncommitted) in framework **1.2.18**, installed. Real cause: in town the framework used `idle.Town` (body and legs only) *instead of* `idle`, so nothing set the back slot. Town is now laid over idle. Also: the framework remembers gear CP mode put on and takes it off when CP goes off, and the no-swap list now matches short and long item names (GearSwap reports "Mecisto. Mantle"), so a mantle put on by hand stays. Retest: sheet 0c, section C |
| F3 | 1.1 | Legend under the keyboard (Your hotkeys / Used by game or Windower / Conflict) looked like buttons that did nothing; now plain colour squares with text | Fixed now (uncommitted) |
