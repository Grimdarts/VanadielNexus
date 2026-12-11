# Live checks: Blunt's Selindrile files (2026-12-11)

**What was wrong:** Blunt (Jason's friend) runs a newer Selindrile library than the public one the 2.8.0
reader was tested on. Two lines in his `libs/Sel-Utility.lua` stopped the app's reader partway through, so
every job showed only the ~19-24 sets read before the stop:

- `lastlocation = 'fff':pack(0,0,0)`: Windower's `pack` string helper, which the reader didn't have.
- `item_owned()` / `item_available()`, called from `Sel-GlobalItems.lua`: they look in `player.inventory`,
  `player.wardrobe4`, `player.safe2` and so on, which the reader's pretend player didn't have.

**Fix:** the reader now has both: `pack` returns an empty string, and every bag is there but empty. Items
picked by "do I own X?" (for example the Reive neck) show the fallback choice, because the reader can't see
his bags.

**Result on his zip** (test folder `C:\Users\Jason\Games\Blunt-Test\Windower4`): every character and job
with a gear file reads with no error. That is 20 jobs across 5 characters:

| Character | Jobs (sets) |
|---|---|
| Bluntx | WAR 131, BLM 1 (see below), RDM 103, DRK 95, DRG 85, SMN 107, BLU 176, COR 85, PUP 116 |
| Bluntsmoked | GEO 107 |
| Littlesmoke | WHM 133, PUP 116 |
| Medicinal | BRD 100, SCH 113 |
| Wildsmoke | WAR 125; MNK 72, THF 44, PLD 65, SAM 39, COR 128 (older full files in `data/common`) |

**One thing for Blunt to fix on his side:** `GearSwap/data/Bluntx_Blm.lua` is an exact copy of
`data/Bluntx/Bluntx_Blm_Gear.lua`. GearSwap looks for `Bluntx_BLM.lua` before the shared `BLM.lua`, so it
loads that copy as his BLM job file. It has no `get_sets`, so it probably breaks BLM in game too, not just in
the app. If he moves that one file out of `data` (or renames it to `.bak`), BLM reads 100 sets.

Jobs with no gear file for that character (Bluntx MNK, for example) show "Cannot find the include file". That
is correct: GearSwap fails the same way in game.

| # | Do this | You should see | Result |
|---|---|---|---|
| 1 | *(Optional, no game; Claude can do it for you)* Close the game first. In the test app, Settings → Windower folder → `C:\Users\Jason\Games\Blunt-Test\Windower4`. Sets page → character **Bluntx** → BLU, then WAR, then COR. **Then set the Windower folder back to `C:\Users\Jason\Games\Windower4`.** | Each job lists its full sets (BLU about 176) with no red error strip | |
| 2 | After the release: Blunt updates the app, opens Sets on his main and switches through his jobs | All his sets show, not just the first ~20 | |
