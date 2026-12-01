# Running live-test list (next update)

Started 2026-11-29. Jason's plan: **finish building first, then test everything in one session**, one check at a
time. Claude adds every new sheet here as work lands. While we test, Jason's ideas go in "Suggestions"; fixes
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
| 1 | `LIVE-CHECKS-HOTKEYS-PAGE.md` | New Hotkeys page (H1-H6), Apply, never losing changes | Not started |
| 2 | `LIVE-CHECKS-LC46-PAGE-NAMES.md` | G13 page names, Controls on/off button, "Controls start on" | Not started |
| 3 | `LIVE-CHECKS-1.2.2-HOTKEYS.md` | Leftover framework hotkey, teleport-ring and G13 overlay checks (skip what #1 covers) | Partly done |
| 4 | `LIVE-CHECKS-2026-11-29-BATCH2-SETS.md` | Auto-Build empty sets, New set… checkboxes, mouse wheel | Not started |
| 5 | `LIVE-CHECKS-2026-11-29-BATCH3-RUN-AM3.md` | RUN Epeolatry AM3 and BLU Tizona AM3 sets, framework 1.2.7, now part of 1.2.10 (section E) | Not started |
| 6 | `LIVE-CHECKS-HOTKEYS-PAGE.md` section H | Review fixes: Enter as a key, Change key on the keyboard, outside edits, close/update questions; H7-H11 two-bind lines, binds inside an `if`, Change key beside an unbind, the backup archive, H12 My actions kept without a key, H13 Turn off beside a comment block, and H17-H25 lines changed after Move (also before a rescan), three moves on one key, two moves on one key at Apply, Change key after Move, read-only file, a Move following a shifted line, first Job files draw speed, H26-H28 identical lines and Keep here on two moves, H29-H31 a pasted copy before Apply, Keep here order on a three-move stack, two edits in one file keep the original backup, H32 four moves with two key changes cancelled in any order, H33 a file changed during Apply's backup is left alone, H25 Job files list now fills in after the first rows | Not started |
| 7 | `README.md`, `docs/USER-GUIDE.md`, `RELEASE-NOTES-DRAFT-next.md` | Read the player docs and release-notes draft (no game needed) | Not started |
| 8 | `LIVE-CHECKS-2026-11-29-BATCH5-SMN.md` | SMN idle sets per avatar, Ifrit pact accuracy, Engaged Perpetuation switch (framework 1.2.10) | Not started |
| 9 | `LIVE-CHECKS-2026-11-29-BATCH6-SMN.md` | SMN Air, Fire and Light Spirit idle sets (framework 1.2.11) | Not started |
| 11 | `LIVE-CHECKS-2026-11-30-BATCH8-SMN-HYBRID.md` | Burning Strike and Flaming Crush stay on Hybrid gear at any pet TP (framework 1.2.12) | Not started |
| 10 | (no sheet; compare with `Archive\Screenshots\Sidebar-Icons-2026-11-30\sidebar-mock-5.png`) | Sidebar icons match the approved mockup, light up on hover and selection, compact mode (narrow the window below 1100 px) | Not started |

Nova batches 4, 5 and 6 added no new gear-guide rows (no exact guide matches), so there is nothing new to tick in Auto-Build.

## Suggestions for the next update

| # | From check | Idea | Size |
|---|---|---|---|

## Fixes found during the session

| # | From check | What went wrong | Fix now / later |
|---|---|---|---|
