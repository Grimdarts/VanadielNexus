# Live checks: plain-English chat lines and Weapon Sets (framework 1.2.15, 2026-12-06)

**Before you start:** update the framework to **1.2.15** from the app (or Claude installs it), then `//gs reload`.
Someonesmall's set files now have Weapon Sets on every job with sets, and some sets carry guide weapons you own
(backup: `FFXI-Backups\profile-before-weapons-2026-12-06`).

## A. Chat lines read like English (any job, RDM is a good one)

| # | Do | Expect | OK? |
|---|---|---|---|
| A1 | F9 (melee gear) | `Melee gear: Accuracy.` or similar, no `Engaged mode is now ...` | PASSED 2026-12-06 |
| A2 | F11 (casting gear) | `Casting gear: Magic Accuracy.` with spaces, not `MagicAccuracy` | PASSED 2026-12-06 |
| A3 | `//gs reload` on SCH (no CP set) | Win+C line reads like `Hotkey Win+C (turn Capacity Point gear on or off) is off on SCH: SCH has no Capacity Point set ...` | PASSED 2026-12-06 on RDM (SCH has a CP set now) |
| A4 | Win+D on a job without a defensive set, or `//gs c ps mode defense idle` on THF | One plain line saying which defensive set is missing | |

## B. Weapon Sets and Weapon Lock (RDM)

| # | Do | Expect | OK? |
|---|---|---|---|
| B1 | Win+F8 | Weapons change and chat says `Weapon Set: Enspell (Demers. Degen +1 + Genmei Shield).` | PASSED 2026-12-06 |
| B2 | Win+F8 twice more | Goes to Magic, then Naegling, each with its line | PASSED 2026-12-06 |
| B3 | G13 "Next Weapon Set" key (if mapped) | Same as Win+F8 (it used to fail with "Unknown Weapon Set next") | |
| B4 | Win+W, then cast a spell and engage | Chat says weapons are locked; your weapons don't change | |
| B5 | Win+W again, then engage with no Weapon Set picked (`//gs reload` first) | Engaging puts on Naegling + Genmei Shield (from the guide) | |

## C. Weapons in sets (no lock)

| # | Do | Expect | OK? |
|---|---|---|---|
| C1 | SCH: cast Stoneskin or Regen | Bolelabunga + Ammurapi Shield go on for the cast | |
| C2 | SMN: summon an avatar (fast cast) | Espiritus + Vox Grip for the summon | |
| C3 | RUN: engage with no Weapon Set picked | Aettir + Utu Grip. For the Epeolatry AM3 sheet, pick the Epeolatry Weapon Set first (Win+F8) | |
| C4 | Any job: weapon skill | Weapons never change right before a weapon skill | |

## D. App

| # | Do | Expect | OK? |
|---|---|---|---|
| D1 | Sets page, Fill from Guide on an idle or casting set where you own the guide weapon | Main/Sub show **Write ...** | |
| D2 | Same on a weapon skill set | Main/Sub show **Not changed (keeps TP)** | |
| D3 | Hotkeys page: look at your F9 and F10 keys (Vesper's change) | Not orange. The row says `F9 overrides FFXI's built-in key: Target Nearest PC (Player)`; the keyboard tooltip says the same | |
| D4 | Give an action F8 | The question still appears, but lists `FFXI built-in key: ... (your key overrides it)` instead of a clash | |

## Issues found

| # | What | Fix |
|---|---|---|
| I1 | A3 on SCH: SCH has a CP set (Mecistopins Mantle), so Win+C works there and the expected warning doesn't apply. Win+C turned CP on; the second Win+C showed nothing. Typing `//gs c ps toggle cp` toggles both ways correctly, so the key press isn't reaching GearSwap. Win+C works when CP is off and does nothing when CP is on; typing the key's own command `//gs c ps hotkey @%c` with CP on turns it off. Framework is fine: Windows/Windower isn't delivering that Win+C press (Windows 11 uses Win+C itself) | FIXED 2026-12-06: not a framework bug. With FFXI Keyboard type set to Compact 2, Win+C turned CP on, off, on (3 of 3) |
| I2 | B4/B5 on RDM: weapons never change, even unlocked with no Weapon Set picked (running list F6). Also the owner's new Weapon Sets design (Default step, auto-lock, subjob sets) | Fixed in framework 1.2.18 (2026-12-06): retest with `LIVE-CHECKS-2026-12-06-WEAPON-SETS.md` (running list 0c) |
