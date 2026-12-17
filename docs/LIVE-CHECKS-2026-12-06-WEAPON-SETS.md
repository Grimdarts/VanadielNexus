# Live checks: Weapon Sets rework, F6 and F7 (framework 1.2.18, 2026-12-06)

**Before you start:** Claude installed framework **1.2.18** in Windower. `//gs reload` in game. Someonesmall's set
files now have the agreed Weapon Sets (backup: `FFXI-Backups\profile-before-weapon-sets-rework-2026-12-06`). Sets
that look wrong or are missing: note them under "Issues found", and we change them after the session.

Chat lines to look for:

- Picking a set: `Weapon Set: Magic (Nibiru Cudgel + Ammurapi Shield), locked on. Weapon Lock or the Default step unlocks it.`
- Default: `Weapon Set: Default (your sets choose your weapons).`
- Freeze: `Weapons locked: your sets will not change the weapons you are holding until you press Weapon Lock again.`

## A. Default, auto-lock and Weapon Lock (RDM/WHM or RDM/SCH)

| # | Do | Expect | OK? |
|---|---|---|---|
| A1 | Win+F8 four times | Enspell > Magic > Naegling > Default, each with its line. The DW sets are not offered (no dual wield on this subjob) |Passed 2026-12-06 |
| A2 | Win+F8 to Magic, then engage and cast a Cure | Cudgel + Ammurapi stay on through the fight and the cast (the engaged set's Naegling does not go on) |Passed 2026-12-06 (lock held). The owner noted no weapon swap on Default when buffing: expected, only RDM's engaged sets name a weapon; idle and midcast sets have none |
| A3 | Win+F8 to Default | Default line; your engaged set's Naegling + Genmei Shield go on |Passed 2026-12-06 |
| A4 | Win+F8 to Magic, then Win+W | Default line (the second press removes the lock); Naegling + Genmei go on if engaged |Passed 2026-12-06 |
| A5 | Put the Cudgel on by hand, Win+W, engage | Freeze line; the Cudgel stays |Passed 2026-12-06 |
| A6 | Win+W again | Default line; your sets choose weapons again |Passed 2026-12-06 |
| A7 | G13 "Next Weapon Set" key (if mapped) | Same as Win+F8 | Skipped 2026-12-06 (key not mapped) |

## B. F6: RDM/NIN (the fight from 2026-12-06)

| # | Do | Expect | OK? |
|---|---|---|---|
| B1 | RDM/NIN, `//gs reload`, Cudgel + Ammurapi on, Win+W, engage, F9 to Accuracy | Cudgel stays (frozen) | Passed 2026-12-06 |
| B2 | Win+W again mid-fight | Naegling + Genmei Shield go on, with your engaged Accuracy body, hands and so on; the DW Accuracy neck and earring on top |Passed 2026-12-06 |
| B3 | `//gs c ps status` while engaged | Paths read `engaged.Accuracy -> engaged.DW.Accuracy` |Passed 2026-12-06 (screenshot: `Last applied paths were engaged.Accuracy -> engaged.DW.Accuracy`) |
| B4 | Win+F8 a few times | Now also offers EnspellDW and NaeglingDW | Passed 2026-12-06 (see I2) |
| B5 | Pick NaeglingDW, then change subjob to WHM (or SCH) | Chat: `Weapon Set NaeglingDW dual wields, and /WHM cannot dual wield (use /NIN or /DNC). Weapon Set: Default ...` |Passed 2026-12-06 (screenshot shows the line) |

## C. F7: CP mantle (SCH)

| # | Do | Expect | OK? |
|---|---|---|---|
| C1 | SCH in town, Win+C (CP on) | Mecistopins Mantle goes on | Passed 2026-12-06 |
| C2 | Win+C (CP off) | The mantle comes off and Lugh's Cape (your idle back) goes on; your town body and legs stay |Passed 2026-12-06 |
| C3 | Same two steps outside town | Same result |Passed 2026-12-06 |
| C4 | CP off, put the mantle on by hand, then engage or cast | The mantle stays on (it's on your no-swap list) |Passed 2026-12-06 |

## D. Other jobs (quick look; Win+F8 through the list once)

| # | Job/sub | Expect the cycle to be | OK? |
|---|---|---|---|
| D1 | BLU (with Dual Wield set as blue magic) | Magic > Naegling > Tizona > Default. Without the trait: a line saying none fit | Deferred 2026-12-07: The owner tests when he plays the job |
| D2 | COR/WAR, then COR/NIN | NaeglingSolo > Default; then Lanun > Naegling > NaeglingSolo > Default | Deferred 2026-12-07: The owner tests when he plays the job |
| D3 | BST/WAR, then BST/NIN | Arktoi > Default; then Arktoi > DualWield > Default | Deferred 2026-12-07: The owner tests when he plays the job |
| D4 | THF | Daggers > Naegling. Taming Sari and Izhiikoh are in your **Mog Safe 2**, so move them to a wardrobe first | Deferred 2026-12-07: The owner tests when he plays the job |
| D5 | WAR/SAM, then WAR/NIN | Naegling > Default; then Naegling > NaeglingDW > Default | Deferred 2026-12-07: The owner tests when he plays the job |

## E. App

| # | Do | Expect | OK? |
|---|---|---|---|
| E1 | Sets page, RDM, Weapons group | NaeglingDW and EnspellDW show `· dual wield`; the others show no badge. Hovering a Weapon Set says which subjobs it fits |Badges passed 2026-12-06; hover and group failed (I3, I4) |
| E2 | Hotkeys page: hover Win+F8 and Win+W | The text describes Default, locking on and the shared lock |Passed 2026-12-06 (row text under Switch weapons and Lock your weapons) |

## F. Retest after the fixes (framework 1.2.19)

**Before you start:** Claude installs **1.2.19**; `//gs reload` in game. Backup of the profile before these edits:
`FFXI-Backups\profile-before-live-test-0c-fixes-2026-12-06`. Restart the app from source for F6 (the exe is older).

| # | Do | Expect | OK? |
|---|---|---|---|
| F1 | RDM, Default, not engaged: cast a Cure, then a buff (Refresh or Haste) at 0 TP | Daybreak + Ammurapi Shield go on for the cast |Passed 2026-12-06 |
| F2 | Same, idle | Your idle set puts on Daybreak + Genmei Shield | Passed 2026-12-07 |
| F3 | Engage (Naegling goes on), build some TP, cast a Cure or buff | Naegling + Genmei stay; your TP is kept; the rest of the Cure set goes on | Passed 2026-12-07 |
| F4 | RDM/NIN: Win+F8 through the list | Enspell > Magic > Naegling > Default (no DW sets) | Passed 2026-12-07 |
| F5 | RDM/NIN: Win+Shift+F8 through the list; then /WHM and Win+Shift+F8 | EnspellDW > NaeglingDW > Default; on /WHM a line saying /WHM cannot dual wield | Passed 2026-12-07 |
| F6 | App Sets page, RDM | A **Weapons (5)** group; hovering NaeglingDW says `Weapon Set: Dual wield (/NIN, /DNC, or a job with Dual Wield).` | Passed 2026-12-07 (screenshot) |
| F7 | App Hotkeys page | "Switch dual-wield weapons" shows on Win+Shift+F8; Splitters (the bar between the list and the keyboard) are wider and easy to drag | Passed 2026-12-07 (screenshot; splitter "much easier to click") |

## Issues found

| # | What | Fix |
|---|---|---|
| I1 | The owner (A2): on Default, every situation should put on the best weapon and off-hand for it (buffing, cures, enfeebling, nuking, idle), unless a picked Weapon Set has them locked. Today only RDM's engaged sets name weapons | Fixed 2026-12-06 (uncommitted), framework **1.2.19**: while engaged, precast and midcast sets never change main, sub or range (RA sets excepted; RDM's buff_weapon_tp_ceiling still applies). Someonesmall's RDM idle, Fast Cast and spell sets now name the guide weapons he owns: Daybreak + Genmei Shield (idle, FC, SIRD) or Daybreak + Ammurapi Shield (the rest). Other jobs not done yet. Retest: F1-F3 |
| I2 | The owner (B4): doesn't like single-wield and DW sets mixed in one Win+F8 list | Fixed 2026-12-06 (uncommitted), framework **1.2.19**: `ps cycle weapondw` and G13 "Next DW Weapon Set" (`ps weapon nextdw`); Win+Shift+F8 added to Someonesmall's Hotkeys.lua; Hotkeys page action "Switch dual-wield weapons". Retest: F4-F5 |
| I3 | E1: hovering a Weapon Set shows only `sets.weapons.NaeglingDW`, not which subjobs it fits | Fixed 2026-12-06 (uncommitted, app): the tree keeps each row's tooltip in a role. Retest: F6 |
| I4 | E1: Weapon Sets sit in an "Other (7)" group mixed with midcast.SIRD and midcast.Cursna; there is no Weapons group | Fixed 2026-12-06 (uncommitted, app): `framework_group` returns Weapons for `weapons.<Name>`. Retest: F6 |
