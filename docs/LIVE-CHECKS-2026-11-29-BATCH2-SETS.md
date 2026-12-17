# Live checks: Nova batch 2 on the Sets page (2026-11-29)

Merged into next/app 2026-11-29 (`511ce0f`..`a7e3833`). Test with `VN-app\VanadielNexus.exe`.

These save to the live profile. Every save keeps a backup in the profile's `.backups` folder. Pick a job you don't
mind gaining an empty Town or Kiting set, or skip E1/E2 until you have a test profile. Don't use BLM/WAR/THF.

## E. Auto-Build empty sets (guide-less Town, Kiting, Received)

| # | Do | Expect | OK? |
|---|---|---|---|
| E1 | Sets page, a job without a Town or Kiting set, **Auto-Build Job Sets from My Inventory** | Extra rows with Guide set **Create empty set**, unticked, note "Add gear on the Sets page" | Passed 2026-12-07 |
| E2 | Tick one empty row and one normal guide row, Review | Preview shows `New empty set <name>` and the guide set with its piece count; Save writes both | Skipped 2026-12-07 (quick version: nothing saved) |
| E3 | Open the new empty set | It exists with no gear. `//gs reload` in game gives no error | Skipped 2026-12-07 (quick version: nothing saved) |
| E4 | SAM or DRK: look for the Dojikiri / Greatsword armor rows | They start unticked; ticking one fills armor and ammo only, weapons stay as they were | Skipped 2026-12-07 (quick version: nothing saved) |

## F. New set… with checkboxes (LC-36)

| # | Do | Expect | OK? |
|---|---|---|---|
| F1 | Text size 130%, narrow window, **New set…** | Filter box, then Select all / Clear all, then the list; nothing cut off | Passed 2026-12-07 |
| F2 | Type a filter, **Select all**, then **Clear all** | Clear all unticks everything, even rows the filter hides; button reads **Review…** and is greyed | Passed 2026-12-07 |
| F3 | Tick three rows, Review, create | All three appear on the Sets page after it reloads | Skipped 2026-12-07 (quick version: nothing saved) |

## G. Mouse wheel over fields (LC-40)

| # | Do | Expect | OK? |
|---|---|---|---|
| G1 | Sets page scrollable, wheel over **Compare against** or the Unity standing dropdown without clicking it | The page scrolls; the dropdown keeps its value | FAILED 2026-12-07 (I1): with Compare swaps open, the wheel changed Compare against and Unity standing. Retest PASSED 2026-12-07 |
| G2 | Click into the dropdown, then wheel | Now the wheel changes the value | Passed 2026-12-07 |
| G3 | Same in the GearSwap settings dialog (number boxes) | Same behaviour | Passed 2026-12-07 |

## Issues found

| # | What | Fix |
|---|---|---|
| I1 | G1: Qt gave a dropdown focus on a real wheel turn (default WheelFocus) before the app rule ran, so the wheel changed it. The GearSwap settings dialog already set StrongFocus, which is why G3 passed | Fixed 2026-12-07: every dropdown and number box takes focus only from a click or Tab (`keys.tame_field`); tests added. Retest G1: passed |
| I2 | The owner (screenshot): the Compare against list filled the whole screen; with many sets you could not see them all | Fixed 2026-12-07: dropdown lists show 16 rows, then scroll (theme `combobox-popup: 0` + `keys.POPUP_ROWS`), app-wide. Retest: passed 2026-12-07 |
