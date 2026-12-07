# Live checks: New Weapon Set… and the Sets toolbar at 130% (S4, S5, 2026-12-07)

**Before you start:** start the rebuilt test exe (`C:\Users\Jason\Games\VN-app\VanadielNexus.exe`), framework
1.2.19 or later in Windower, `//vn scan` in game so the app knows your weapons. Claude backs up Someonesmall's
profile first (`FFXI-Backups\profile-before-s4-weapon-sets-<date>`). Use RDM: it already has five Weapon Sets.
No framework change in this slice.

## A. New Weapon Set (RDM)

| # | Do | Expect | OK? |
|---|---|---|---|
| A1 | Sets page, RDM. Look at the toolbar | A **Weapon Sets ▾** button after New set… | |
| A2 | Weapon Sets ▾ → New Weapon Set… | A window "New Weapon Set · RDM": Name, Main hand, Off-hand, Ranged, Dual wield line, Subjobs. Next is greyed until there is a name and a main hand | |
| A3 | Open the Main hand list | Only weapons you own that RDM can use. Anything in a Mog Safe or other bag GearSwap can't reach is greyed with "move it to a wardrobe" | |
| A4 | Type `Magic` as the name | The line under the name says there is already a Weapon Set called Magic; Next stays greyed | |
| A5 | Type `Default` | Says Default is the step that unlocks your weapons | |
| A6 | Name `Club`, Main hand **Maxentius** (or any club you own), Off-hand **Genmei Shield** | Dual wield: `No: the off-hand is a shield, so Win+F8 offers this set on every subjob.` | |
| A7 | Change the off-hand to a sword or dagger you own | Dual wield line changes to `Yes: this set dual wields, so Win+Shift+F8 offers it on /NIN, /DNC or a job with Dual Wield.` Put the shield back | |
| A8 | Next | A confirm window listing main hand, off-hand and the dual wield line, "A backup of Sets/RDM.lua is kept…", button **Create** | |
| A9 | Create | Status line: `Made Weapon Set Club in Sets/RDM.lua.` plus "Sent to the game (Apply Now)" if you're on RDM. The new set is selected in the Weapons group | |
| A10 | In game on RDM/WHM: Win+F8 through the list | Club now shows in the cycle: `Weapon Set: Club (Maxentius + Genmei Shield), locked on.` | |

## B. Subjob limit

| # | Do | Expect | OK? |
|---|---|---|---|
| B1 | New Weapon Set… name `ClubWHM`, a club + shield, Subjobs **Only on:** tick **WHM** | Next is greyed until a subjob is ticked; the dual wield line ends "only on /WHM" | |
| B2 | Create, then hover ClubWHM in the list | `Weapon Set: Only on /WHM.` and a badge `only on /whm` | |
| B3 | In game RDM/WHM: Win+F8 | ClubWHM is offered. On RDM/NIN it is not | |

## C. Rename and Delete

| # | Do | Expect | OK? |
|---|---|---|---|
| C1 | Weapon Sets ▾ with nothing selected | Rename and Delete say "(select one first)" and are greyed | |
| C2 | Right-click **Club** in the list → Rename Weapon Set Club… → `Maxentius` → Next → Rename | Status: `Renamed Weapon Set Club to Maxentius in Sets/RDM.lua.`; the list shows Maxentius with the same weapons | |
| C3 | Right-click ClubWHM → Delete Weapon Set ClubWHM… | Confirm says the weapons stay in your inventory and only the set goes; **Delete** removes it from the list | |
| C4 | In game Win+F8 | Maxentius in the list, ClubWHM gone | |
| C5 | Delete Maxentius too (to leave RDM as it was) | Gone. RDM back to its five sets | |

## D. Toolbar at 130% (S5)

| # | Do | Expect | OK? |
|---|---|---|---|
| D1 | Settings: text size 130%. Sets page, make the window narrow (about half the screen) | The toolbar buttons wrap onto a second (or third) line. No button text is cut off ("Reload fi", "om Gui" and so on are gone) | |
| D2 | Widen the window again | Buttons come back up beside the job boxes | |

## Issues found

| # | What | Fix |
|---|---|---|
