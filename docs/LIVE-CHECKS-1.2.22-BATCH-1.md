# Live Checks — Framework 1.2.22 (Batch 1 Bug Fixes)

Run after updating the GearSwap framework to **1.2.22** from Vana'diel Nexus and running `//gs reload`.

## RDM (First)

1. **S3 `Win+K` Kiting line:** Load RDM without a `Utility > Kiting` set and with `Win+K` (`@%k` -> `ps toggle kiting`) in `Hotkeys.lua`.
   - **Pass:** Chat prints `RDM has no Kiting set, so movement-speed gear cannot be turned on. Add a Kiting set (Utility > Kiting) in Vana'diel Nexus.`
   - **Result 2026-12-09: Fail (I17).** Chat said `Kiting on.` Someonesmall's `Sets/RDM.lua` declares `utilityKiting` with `slots = {}`; `routing.lua` only checks that the set is declared, so an empty set counts as a Kiting set and Kiting turns on with no gear to wear.
2. **Enfeebling mode-over-base:** Set `Enfeebling` mode to `Duration` (or `Immunobreak` / `Skill`) with a sparse variant set and cast `Paralyze II` / `Distract`.
   - **Pass:** The variant slots swap in while unfilled slots fall back to your base `midcast.Enfeebling` set instead of fast-cast gear.
   - **Moved 2026-12-09:** the owner is in Jeuno, so this runs on his next trip to the field (after rows 7-8). Before it, his RDM sets were refreshed (`RDM-SETS-REFRESH-2026-12-09.md`), so a base `midcast.Enfeebling` set now exists. `Enfeebling gear: Duration.` and Show Swaps are already set.
   - **Result 2026-12-09: Pass.** RDM/NIN in the field, Show Swaps on. First cast showed the base set (Stikini +1 / Stikini): Enfeebling mode had gone back to its default, Potency, after the day's job changes. After `//gs c ps mode enfeebling Duration` (`Enfeebling gear: Duration.`), Paralyze II midcast wore Kishar Ring (left) and Stikini Ring +1 (right) from the Duration set; every other slot matched the base Enfeebling set (Viti. Chapeau +3, Dls. Torque +2, Regal/Malignance, Lethargy Sayon +2, Leth. Ganth. +2, Ghostfyre, Luminary Sash, Leth. Fuseau +2, Vitiation Boots +3).
3. **`midcast.StatusRemoval` on `-na` / `Erase`:** With a `midcast.StatusRemoval` set filled, cast `Paralyna` and `Erase` (if sub `/WHM` or `/SCH` + Light Arts/Addendum: White).
   - **Pass:** Both equip `midcast.StatusRemoval` without layering `Enhancing.Duration` onto `Erase`.
   - **Result 2026-12-09: Pass.** RDM/WHM in Jeuno, Show Swaps on. Paralyna and Erase on self both put on the new StatusRemoval set in midcast (Vanya Hood, Beatific Earring, Sirona's Ring, Atrophy Tights +2; Viti. Tabard +3 stayed on from fast cast). No Telchine on either. Precast also put on Impatiens (the new Quick Magic set).

## SCH (First)

4. **S1 `Win+C` warns once per session:** Change to SCH (no CP set/feature) with shared `Win+C` (`@%c` -> `ps toggle cp`) in `Hotkeys.lua`, then run `//gs reload` (or change away and back to SCH).
   - **Pass:** The `Hotkey Win+C (turn Capacity Point gear on or off) is off on SCH: ...` line appears on the first load only and stays silent on `//gs reload`.
   - **Result 2026-12-09: Skipped** (owner). Someonesmall's `Sets/SCH.lua` has a filled CP set (Mecisto. Mantle), so Win+C works on his SCH and the line never shows; setting it up means deleting that set for the test. Covered by `test_s1_unsupported_shared_hotkey_warns_once_per_session`.

## Other Jobs (Saved for Play Time)

5. **BLM *(play time)*:** Switch `Idle` to `Refresh`/`Death`/`ManaWall` (sparse sets fill remaining slots from `idle`); cast Fire VI in `Spaekona` mode (sparse `Spaekona` lays over `midcast.Elemental`); cast `Paralyna`/`Erase` if `midcast.StatusRemoval` is set.
6. **WHM & BRD *(play time)*:** On WHM, switch `Idle` to `Refresh` and confirm unfilled slots keep base `idle` gear. On BRD, cast `Paralyna`/`Erase` with `midcast.StatusRemoval` filled and confirm it equips (falling back when empty).
7. **BLU *(play time)*:** Switch `Casting` to `Accuracy` and cast a physical spell (`Thrashing Assault`) and a dark/elemental nuke (`Tenebral Crush` / `Spectral Floe`); confirm `Physical.Accuracy` / `Magical.Accuracy` lays over the stat/element base set.
8. **GEO *(play time)*:** Summon a Luopan with `Luopan` set to `HoldHP` — confirm `utility.PetHP` (`Bagua Galero`) stays on above 73% pet HP and drops at 73% or below; switch `Idle` to `Refresh` and confirm `idle.Pet.Refresh` equips.
9. **SMN & RUN *(play time)*:** Confirm `//gs c ps mode idle Recovery` works on SMN, and on RUN confirm `//gs c ps mode engaged Defensive` works and `precast.FC.HP` lays over `precast.FC`.
10. **Melee, Ranged & Pet Jobs *(play time)*:**
    - **DRG:** `Steady Wing` holds precast gear through `aftercast` until the wyvern finishes `pet_aftercast`.
    - **DRK:** `Dread Spikes` with `Nether Void` active does **not** equip `midcast.Nether Void`; engaged with `/SAM` `Hasso` or `Seigan` overlays `engaged.Hasso` / `engaged.Seigan`.
    - **WAR / BST / DNC:** Engaged WAR overlays `engaged.TwoHanded`, `engaged.Fencer`, or `engaged.DualWield` matching weapon/offhand; engaged BST `/NIN` or `/DNC` with `Killer Instinct` adds `engaged.KillerDW`; engaged DNC with `dnc.closed_position = true` in `Settings.lua` adds `utility.ClosedPosition`.
    - **SAM / NIN / RNG / COR / PUP:** Ranged attacks use `precast.RA.Flurry0` (SAM), `precast.RA` (NIN), and `precast.RA.Velocity` with Velocity Shot up (RNG); COR `Fold` with 2 Busts overlays `precast.JA.Fold.DoubleBust`; PUP overlays `.Overload` on `Activate`/`Deus Ex Automata` and `.Oil` on `Repair`/`Maintenance`.
