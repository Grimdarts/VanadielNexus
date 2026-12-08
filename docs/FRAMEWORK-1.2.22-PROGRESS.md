# Framework 1.2.22 Progress — Batch 1 Bug Fixes

Started from `vesper/next` after fast-forward merge of `next/app` (`0b80b16`).

## Core (`modules/hotkeys.lua`, `modules/controls.lua`, `core/routing.lua`)
- [x] S1: Warn once per session on unsupported shared hotkeys (e.g., `Win+C` on SCH) instead of on every load (`modules/hotkeys.lua`) (`6152a9a`)
- [x] S3: Match `Win+K` missing-Kiting-set wording to `Win+C` across `routing.supports_command` and `modules/controls.lua` (`<JOB> has no Kiting set, so movement-speed gear cannot be turned on. Add a Kiting set (Utility > Kiting) in Vana'diel Nexus.`) (`6152a9a`)

## RDM (`jobs/RDM.lua`)
- [x] 1.2.21 mode-over-base consistency for `midcast.Enfeebling` variants (`RDM.lua:234-251`) (`ce0d10a`)
- [x] Route `midcast.StatusRemoval` on `-na` spells and `Erase` with fallback (`RDM.lua:68`) (`ce0d10a`)

## BLM (`jobs/BLM.lua`)
- [x] 1.2.21 mode-over-base consistency for `midcast.Elemental.Spaekona` (`BLM.lua:194`) and `idle.{Refresh,Death,ManaWall}` (`BLM.lua:229-235`) (`8a86531`)
- [x] Route `midcast.StatusRemoval` on `-na` spells and `Erase` with fallback (`BLM.lua:50`) (`8a86531`)

## WHM (`jobs/WHM.lua`)
- [x] 1.2.21 mode-over-base consistency for `idle.Refresh` (`WHM.lua:234-236`) (`d1856ab`)

## BLU (`jobs/BLU.lua`)
- [x] 1.2.21 mode-over-base consistency for `midcast.BlueMagic.Physical.Accuracy` and `midcast.BlueMagic.Magical.Accuracy` (`BLU.lua:232-235, 250-252`) (`711e9c1`)

## GEO (`jobs/GEO.lua`)
- [x] Fix inverted Luopan HP check (`hpp > pet_hpp_floor`) for `utility.PetHP` (`GEO.lua:221`) (`23c7d46`)
- [x] Add `'Refresh'` to `mode_order.Idle` so `idle.Pet.Refresh` is reachable (`GEO.lua:14`) (`23c7d46`)

## BRD (`jobs/BRD.lua`)
- [x] Route `midcast.StatusRemoval` on `-na` spells and `Erase` with fallback (`BRD.lua:28`) (`2a6a6be`)

## SMN (`jobs/SMN.lua`)
- [x] Add `'Recovery'` to `mode_order.Idle` to match declared `idle.Recovery` (`SMN.lua:48`) (`99353ba`)

## RUN (`jobs/RUN.lua`)
- [x] Add `'Defensive'` to `mode_order.Engaged` to match declared `engaged.Defensive` (`RUN.lua:36`) (`27951eb`)
- [x] Wire declared `precast.FC.HP` (`RUN.lua:43`) (`27951eb`)

## DRG (`jobs/DRG.lua`)
- [x] Add `'Steady Wing'` to `M.pet_action` so precast gear holds until the wyvern acts (`DRG.lua:85-88`) (`7129ba4`)

## DRK (`jobs/DRK.lua`)
- [x] Exclude `midcast.Nether Void` overlay on `Dread Spikes` (`DRK.lua:113-116`) (`d26ae58`)
- [x] Wire declared `engaged.Hasso` and `engaged.Seigan` into `status_overlays` (`DRK.lua:24-25`) (`d26ae58`)

## SAM (`jobs/SAM.lua`)
- [x] Align ranged precast overlay to declared `precast.RA.Flurry0` (`SAM.lua:16, 130`) (`5458df5`)

## NIN (`jobs/NIN.lua`)
- [x] Add and wire `precast.RA` alongside `midcast.RA` (`NIN.lua:190-192`) (`c184f7b`)

## WAR (`jobs/WAR.lua`)
- [x] Wire declared `engaged.Fencer`, `engaged.TwoHanded`, and `engaged.DualWield` (`WAR.lua:31-33`) (`bf98086`)

## DNC (`jobs/DNC.lua`)
- [x] Wire declared `utility.ClosedPosition` (`DNC.lua:16`) (`c31c19c`)

## RNG (`jobs/RNG.lua`)
- [x] Wire declared `precast.RA.Velocity` (`RNG.lua:20`) (`1a27e13`)

## COR (`jobs/COR.lua`)
- [x] Wire declared `precast.JA.Fold.DoubleBust` on 2+ Bust stacks (`COR.lua:51`) (`0dbdf0e`)

## BST (`jobs/BST.lua`)
- [x] Wire declared `engaged.KillerDW` when dual-wielding with Killer Instinct active (`BST.lua:43`) (`b7feae0`)

## PUP (`jobs/PUP.lua`)
- [x] Wire declared `Activate`/`Deus Ex Automata` `.Overload` and `Repair`/`Maintenance` `.Oil` JA overlays (`PUP.lua:26-29`) (`adc6ad3`)

## Version Bump & Final Checks
- [x] Bump `1.2.21` -> `1.2.22` in `manifest.lua`, `framework_install.py`, and version-pinned tests; run full `gearswap/tests` (430 passed) and `tests` (2988 passed, 1 skipped, 4 xfailed) suites (`6a6fb8d`)

## Found while fixing
- *(none yet)*
