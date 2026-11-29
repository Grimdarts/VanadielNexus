# Live checks: Nova batch 2 on the Sets page (2026-11-29)

Merged into next/app 2026-11-29 (`511ce0f`..`a7e3833`). Test with `VN-app\VanadielNexus.exe`.

These save to the live profile. Every save keeps a backup in the profile's `.backups` folder. Pick a job you don't
mind gaining an empty Town or Kiting set, or skip E1/E2 until you have a test profile. Don't use BLM/WAR/THF.

## E. Auto-Build empty sets (guide-less Town, Kiting, Received)

| # | Do | Expect | OK? |
|---|---|---|---|
| E1 | Sets page, a job without a Town or Kiting set, **Auto-Build Job Sets from My Inventory** | Extra rows with Guide set **Create empty set**, unticked, note "Add gear on the Sets page" | |
| E2 | Tick one empty row and one normal guide row, Review | Preview shows `New empty set <name>` and the guide set with its piece count; Save writes both | |
| E3 | Open the new empty set | It exists with no gear. `//gs reload` in game gives no error | |
| E4 | SAM or DRK: look for the Dojikiri / Greatsword armor rows | They start unticked; ticking one fills armor and ammo only, weapons stay as they were | |

## F. New set… with checkboxes (LC-36)

| # | Do | Expect | OK? |
|---|---|---|---|
| F1 | Text size 130%, narrow window, **New set…** | Filter box, then Select all / Clear all, then the list; nothing cut off | |
| F2 | Type a filter, **Select all**, then **Clear all** | Clear all unticks everything, even rows the filter hides; button reads **Review…** and is greyed | |
| F3 | Tick three rows, Review, create | All three appear on the Sets page after it reloads | |

## G. Mouse wheel over fields (LC-40)

| # | Do | Expect | OK? |
|---|---|---|---|
| G1 | Sets page scrollable, wheel over **Compare against** or the Unity standing dropdown without clicking it | The page scrolls; the dropdown keeps its value | |
| G2 | Click into the dropdown, then wheel | Now the wheel changes the value | |
| G3 | Same in the GearSwap settings dialog (number boxes) | Same behaviour | |

## Issues found

| # | What | Fix |
|---|---|---|
