# Live checks: framework 1.2.5, RUN Epeolatry AM3 (2026-11-29)

Merged into next/app 2026-11-29 (`10529ab` Auto-Build map fix, `e8079bf` framework 1.2.5). Test with
`VN-app\VanadielNexus.exe`. BLU Tizona AM3 (1.2.6) is held back until these pass, so RUN is tested alone.

Before you start: Settings → GearSwap framework should offer **Update available: 1.2.4 to 1.2.5**. Update, then
`//gs reload` on RUN. The new sets save to the live profile (backups go to the profile's `.backups` folder).

## R. New sets on the Sets page

| # | Do | Expect | OK? |
|---|---|---|---|
| R1 | RUN, Sets page, **New set…**, filter `Epeolatry` | Rows for Epeolatry AM3 plus `.Accuracy`, `.AccuracyLite`, `.AccuracyMid`, `.AccuracyFull`, `.CappedHaste` | |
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

## Issues found

| # | What | Fix |
|---|---|---|
