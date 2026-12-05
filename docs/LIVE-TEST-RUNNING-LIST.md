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
| 1 | `LIVE-CHECKS-HOTKEYS-ESSENTIALS.md` | Hotkeys page, what a player does: set keys, search, Revert, Apply, job-only keys, Job files speed, Move, Turn off, closing with changes (11 checks, about 20 minutes) | In progress 2026-12-05: 1 passed after fixes F1-F3; 2 passed on SCH (Haste on Ctrl+Shift+H); 3, 4, 5 passed; 6 saved for later (needs a job change); 7 passed; 8 and 10 saved for later (change a job file + reload); 9, 11 passed. Left: 6, 8, 10 |
| 2 | `LIVE-CHECKS-LC46-PAGE-NAMES.md` | G13 page names, Controls on/off button, "Controls start on" | In progress 2026-12-05 (on SCH): A1-A5 passed (Controls.lua checked: shared M2 "Travel", SCH M2 "Routes"); A6, A7 passed |
| 3 | `LIVE-CHECKS-1.2.2-HOTKEYS.md` | Leftover framework hotkey, teleport-ring and G13 overlay checks (skip anything about the Hotkeys page itself) | Partly done |
| 4 | `LIVE-CHECKS-2026-11-29-BATCH2-SETS.md` | Auto-Build empty sets, New set… checkboxes, mouse wheel | Not started |
| 5 | `LIVE-CHECKS-2026-11-29-BATCH3-RUN-AM3.md` | RUN Epeolatry AM3 and BLU Tizona AM3 sets, framework 1.2.7, now part of 1.2.10 (section E) | Not started |
| 6 | `README.md`, `docs/USER-GUIDE.md`, `RELEASE-NOTES-DRAFT-next.md` | Read the player docs and release-notes draft (no game needed) | Not started |
| 7 | `LIVE-CHECKS-2026-11-29-BATCH5-SMN.md` | SMN idle sets per avatar, Ifrit pact accuracy, Engaged Perpetuation switch (framework 1.2.10) | Not started |
| 8 | `LIVE-CHECKS-2026-11-29-BATCH6-SMN.md` | SMN Air, Fire and Light Spirit idle sets (framework 1.2.11) | Not started |
| 9 | `LIVE-CHECKS-2026-11-30-BATCH8-SMN-HYBRID.md` | Burning Strike and Flaming Crush stay on Hybrid gear at any pet TP (framework 1.2.12) | Not started |
| 10 | (no sheet; compare with `Archive\Screenshots\Sidebar-Icons-2026-11-30\sidebar-mock-5.png`) | Sidebar icons match the approved mockup, light up on hover and selection, compact mode (narrow the window below 1100 px) | Not started |

Nova batches 4, 5 and 6 added no new gear-guide rows (no exact guide matches), so there is nothing new to tick in Auto-Build.

## Suggestions for the next update

| # | From check | Idea | Size |
|---|---|---|---|
| S1 | 0 (1.2.13 fix, 2026-12-05) | On SCH the chat log warns about two all-jobs keys every time: Win+C (CP mode, SCH has no CP feature or CP set) and Win+F8 (no Weapon Sets declared). Working as designed, but noisy. Maybe make keys like these job-only, or warn once per session instead of on every load | Small |

## Fixes found during the session

| # | From check | What went wrong | Fix now / later |
|---|---|---|---|
| F1 | 1.1 | 96% keyboard didn't match the RK F99: F-keys had gaps, Home sat beside 6, the top-right row was Del/Ins/PgUp/PgDn. Now Esc F1-F12 PrtSc Del (over Bksp), then Home (over Num) Ins PgUp PgDn; arrows and numpad bottom row line up | Fixed now (uncommitted) |
| F2 | 1.1 | Numpad + and Ent were one row high on the 96% and full-size boards; they're two rows tall now | Fixed now (uncommitted) |
| F4 | 2.B1 | Game froze twice (pol.exe "stopped responding", 3:00 and 3:02 PM) right after turning G13 Controls on / switching to M2 on SCH. Framework harness with the real Controls.lua does not hang; isolating in game next | Investigating, blocks release |
| F5 | 2.B1 | During the 3:02 freeze the test app saved Someonesmall's inventory as 53 items (was 1234). Test copy only; .bak kept. The app must not replace a full inventory with a partial one | Fix before release |
| F3 | 1.1 | Legend under the keyboard (Your hotkeys / Used by game or Windower / Conflict) looked like buttons that did nothing; now plain colour squares with text | Fixed now (uncommitted) |
