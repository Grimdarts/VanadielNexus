# Live checks: framework 1.2.5 / 1.2.6 / 1.2.7, RUN Epeolatry and BLU Tizona AM3 (2026-11-29)

Merged into next/app 2026-11-29 (`10529ab` Auto-Build map fix, `e8079bf` framework 1.2.5). Test with
`VN-app\VanadielNexus.exe`. BLU Tizona AM3 (1.2.6, `f672007`) was merged the same evening, because all live
checks now run at the end of the build round.

Before you start: update the GearSwap framework from the app to the newest version (1.2.6 or later), then
`//gs reload` on RUN. The new sets save to the live profile (backups go to the profile's `.backups` folder).

## R. New sets on the Sets page

| # | Do | Expect | OK? |
|---|---|---|---|
| R1 | RUN, Sets page, **New set…**, filter `Epeolatry` | Rows for Epeolatry AM3 plus `.Accuracy`, `.AccuracyLite`, `.AccuracyMid`, `.AccuracyFull`, `.CappedHaste`. No plain "Epeolatry" aftermath row without AM3 (retired in 1.2.7) | |
| R2 | Create the AM3 base and one variant (e.g. CappedHaste). In the variant, set only a few slots and leave a body slot out | Both save. `//gs reload` gives no error | |
| R3 | Auto-Build on RUN | Still offers the unticked empty Town / Received rows where they are declared, free and unmapped; nothing new for Epeolatry (no guide for it yet) | |

## S. In game (RUN with Epeolatry)

Use pieces that are easy to tell apart in each layer, so you can see which set put on which slot.

| # | Do | Expect | OK? |
|---|---|---|---|
| S1 | Engage with Epeolatry and AM3 up, AM3 mode Default (`//gs c ps mode AM3 Default`) | Normal engaged, then generic AM3 (if you have one), then the Epeolatry AM3 base | |
| S2 | `//gs c ps mode AM3 CappedHaste` | The CappedHaste pieces go on; slots it leaves out come from the Epeolatry AM3 base or the generic AM3 set | |
| S3 | Switch Engaged to Accuracy with AM3 mode Default | The `.Accuracy` variant is used | |
| S4 | Try one of AccuracyLite / Mid / Full | That variant is used | |
| S5 | AM1 or AM2 with Epeolatry | Only the generic aftermath sets, as before (no Epeolatry layer) | |
| S6 | AM3 from Lionheart (or any other weapon) | Generic AM3 only, exactly as before | |
| S7 | Let AM3 wear off while engaged | Back to the normal engaged set | |
| S8 | Defense lock on (PDT/MDT) during AM3 | The defense set still wins | |

## B. BLU with Tizona (framework 1.2.6)

| # | Do | Expect | OK? |
|---|---|---|---|
| B1 | BLU, Sets page, **New set…**, filter `Tizona` | Tizona AM3 plus `.Accuracy`, `.AccuracyLite`, `.AccuracyMid`, `.AccuracyFull`, `.CappedHaste`, `.DualWield` | |
| B2 | Create the base and two variants (CappedHaste, DualWield), each leaving a slot out | Saves; `//gs reload` gives no error | |
| B3 | Engage with Tizona at AM3, AM3 mode Default | Normal engaged, generic AM3, then the Tizona AM3 base | |
| B4 | `//gs c ps mode AM3 DualWield`, then `CappedHaste`, then an accuracy tier | Each variant goes on; left-out slots come from the base | |
| B5 | `//gs c ps mode AM3 Auto` with GearInfo running: low haste (Dual Wield needed above 11), then high haste (11 or less) | DualWield at low haste, CappedHaste at high haste | |
| B6 | Auto, then unload GearInfo or wait until its report goes stale | Only the Tizona base (no variant), no error | |
| B7 | AM3 from Almace (or AM1/AM2 with Tizona) | Generic aftermath only, as before | |
| B8 | Defense lock on during Tizona AM3 | The defense set still wins | |

## E. Framework 1.2.7 (Nova batch 4)

1.2.7 removes the plain `engaged.Aftermath.Epeolatry` choice. Nothing ever equipped it; the old RUN gear was AM3-only. You have no set there, so E2 is optional.

| # | Do | Expect | OK? |
|---|---|---|---|
| E1 | Settings: framework shows "Update available ... to 1.2.7"; update, then `//gs reload` | Updates with a backup, no error in game | |
| E2 | (Optional) In a test RUN Sets file, add a set at `engaged.Aftermath.Epeolatry` by hand, then open RUN on the Sets page | The old set still opens with its gear and can be edited; copying its slots to Epeolatry AM3 makes them equip at AM3 | |
| E3 | BLU, Auto-Build, find the Skill Occultation guide | Still fills Blue Magic → Skill; no separate Occultation fill | |

## Issues found

| # | What | Fix |
|---|---|---|
