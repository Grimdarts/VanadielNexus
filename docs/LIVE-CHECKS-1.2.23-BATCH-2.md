# Live Checks — Framework 1.2.23 (Batch 2: All-Jobs + RDM, SCH, BLM, WHM)

Install/update the framework to **1.2.23** from Vana'diel Nexus (**Settings -> GearSwap Framework -> Update**), then `//gs reload` in game.

Steps **1–5** can be checked in a single RDM/SCH session. Steps **6–10** are saved for **play time** on BLM, WHM, and melee/other jobs.

---

## RDM & SCH (check in session)

1. **RDM — Quick Magic precast (#42)**
   - Ensure `precast.FC.QuickMagic` has at least one Quick Magic piece in your RDM sets.
   - Cast `Raise`, `Paralyna`, `Erase`, or `Dispel` (with `Burst = Off`): verify Quick Magic precast swaps in.
   - Turn `Burst = On` and cast `Fire V` (or `Dispel`): verify Quick Magic does **not** swap in.
   - **Result 2026-12-09: Pass.** RDM/WHM in Jeuno with the new `precast.FC.QuickMagic` (Impatiens). Burst Off: Paralyna and Erase put Impatiens on in precast. Burst On (`Magic Burst gear turned on.`): Paralyna precast kept Sapience Orb, no Impatiens. Paralyna stood in for Fire V/Dispel, which need a target in town; the Burst rule covers every spell.

2. **RDM — Self-cast `Phalanx II` -> `Phalanx` (#43)** *(setting starts **off**)*
   - In Nexus (**Sets → GearSwap settings… → RDM**), turn on **Turn self-cast Phalanx II into Phalanx** and save.
   - Cast `Phalanx II` on `<me>`: verify it cancels and casts `Phalanx` on `<me>` instead.
   - Cast `Phalanx II` on a trust/party member: verify it casts `Phalanx II` normally.
   - **Result 2026-12-09: self half Pass; trust half moved to the field.** Setting ticked in Nexus (Settings.lua `self_phalanx_upgrade = true`), `//gs reload`. `Phalanx II` on `<me>` cast `Phalanx` (chat `Someonesmall Phalanx -> Someonesmall`), midcast wore the new Phalanx set (Befouled Crown, all four Taeon pieces); precast added Siegel Sash (new FC.Enhancing). Trusts can't be called in Jeuno, so Phalanx II on a trust runs with the field checks.
   - **Result 2026-12-09 (trust half): Pass.** RDM/NIN in the field with Apururu (UC): Phalanx II on her cast as `Phalanx II -> Apururu (Phalanx)` (the bracket is the buff name the game gives). Midcast wore enhancing gear (Befouled Crown, Incanter's Torque, Andoa Earring, Viti. Gloves +3, Stikini rings, Ghostfyre, Olympus Sash, Atrophy Tights +2, Leth. Houseaux +2), no self-only Taeon pieces. Check 2 now passes both halves.

3. **RDM — Enfeebling Timers bars (#44)** *(setting starts **off**)*
   - Ensure the Windower `Timers` addon is loaded (`//lua load timers`).
   - In Nexus (**Sets → GearSwap settings… → RDM**), turn on **Enfeebling countdown bars** and save.
   - Cast `Sleep II` or `Gravity II` on a mob (try once with `Saboteur` and/or `Composure` up): verify a `Timers` countdown bar appears with the boosted duration. Unload `Timers` and cast again: verify nothing errors.
   - **Result 2026-12-09: Pass.** RDM/NIN in the field, setting on, Timers loaded. Gravity II: `Gravity II [Sinewy Matam...]` bar from 2:00. With Saboteur: the bar restarted at 4:00 (one bar, not two). Timers unloaded, Gravity II again: no errors. Timers' fixed bar width cuts long mob names and custom bars show a `?` icon (Timers' own drawing). Found on the way: EnemyHUD doesn't count Saboteur and lost the Gravity II icon on recast (S17, later).

4. **SCH — Sublimation over `Idle = Refresh` (#52)**
   - Switch to SCH, activate `Sublimation`, and cycle Idle mode to `Refresh`.
   - Verify your `idle.Sublimation` pieces stay equipped over your `idle.Refresh` set.
   - Cycle Idle mode to `Defensive`: verify `idle.Sublimation` does **not** override your defensive pieces.
   - **Result 2026-12-09: Pass.** SCH in Jeuno, Show Swaps on. `Idle gear: Refresh.` (Bolelabunga + Genmei). Sublimation's `buff_change` put idle.Sublimation over it (Siriti over Bolelabunga, Culminus, Acad. Mortar. +1, Savant's Earring, Peda. Gown/Pants +1). `Idle gear: Defensive.` then wore the defensive set (Nyame Helm and Mail, Twilight Torque, Murky Ring, Nyame legs/feet) with Sublimation still up.

5. **All Jobs (checkable on RDM/NIN) — DW buff-haste fallback (#3), Dark Magic Obi (#1), `overlay.Fotia` (#4), and `ps unpack` (#6)**
   - On RDM/NIN with `DWTier = Auto` and GearInfo/HasteInfo unloaded: engage with no haste (`DWCap`), cast `Haste II` (`DW35`), and add a March (`DW15`).
   - **Result 2026-12-09 (so far):** the owner asked for tier sets so the swaps show; Claude added `engaged.DW.DWCap` (Suppanomimi ear2), `DW35` (Suppanomimi ear1), `DW15` (Sherida ear1) over `engaged.DW` (Eabani, Reiki Yotai, Carmine Cuisses +1). GearInfo unloaded, DWTier Auto, RDM/NIN engaged. Haste up: DW35 (Suppanomimi left, Telos right). Haste wore off: `buff_change` to DWCap (Eabani left, Suppanomimi right). Apururu's Haste: back to DW35. Joachim's Victory March on top: `buff_change` put Sherida Earring in the left ear (DW15), and it stayed on DW15 through re-engages and weapon skills. **DW part: Pass.** Note: Apururu casts Haste (I, 15%), and the framework counts any Haste buff as 30%, so Haste I picks the Haste II tier (small; later). Dark-day Obi and Fotia parts **Skipped**: he owns no Hachirin-no-Obi or Orpheus's Sash and has no `overlay.Fotia`.
   - On Dark day/weather, cast `Drain` or `Aspir`: verify `Hachirin-no-Obi` (or `Orpheus's Sash` up close) equips.
   - If you have `overlay.Fotia` filled, use `Savage Blade` (physical -> Fotia equips) vs `Sanguine Blade` (magical -> Fotia does not equip).
   - *(Setting starts **off**)* In Nexus (**Sets → GearSwap settings… → Shared**), turn on **Enable Unpack hotkeys** and save. Press a hotkey/G13 key bound to `ps unpack <item>` (or run `//gs c ps unpack <item>`): verify it opens one pouch/quiver/toolbag.
   - **Result 2026-12-09: Unpack part Skipped (owner's choice).** Every pouch and toolbag he has is in the Mog Satchel, and he didn't want to use one up or add a new stack to his inventory. The command only sends `/item "<item>" <me>`, so the item has to be in Inventory. DW tiers, Dark-day Obi and Fotia stay on the field list.

---

## Play Time (BLM, WHM, and cross-job)

6. **BLM — `DeathMode` idle & `Single` auto-reset (#45)** *(Play time)*
   - Set `DeathMode = Single`: verify idle stays in `idle.Death` (and does not drop to `idle.LatentRefresh`).
   - Cast `Death`: after it finishes, verify `DeathMode` resets to `Off` and idle returns to normal. Repeat with `DeathMode = Lock`: verify it stays in `idle.Death` after `Death`.

7. **BLM — `Mana Wall` hold (#46)** *(Play time)*
   - Activate `Mana Wall`, then cast `Cure IV`, `Stoneskin`, and `Aquaveil`: verify `buff.Mana Wall` (feet/cape) stays on through precast and midcast.
   - Optionally turn on **Hold Mana Wall gear during WS and abilities** in Nexus (**Sets → GearSwap settings… → BLM**) and use `Myrkr`: verify `buff.Mana Wall` stays on during WS/JA precast too.

8. **BLM — Low-MP `Seidr` body & Quick Magic (#47)** *(Play time)*
   - Set **Seidr body MP threshold (%)** to 50 in Nexus (**Sets → GearSwap settings… → BLM**). Drop below 50% MP and cast a nuke: verify `midcast.Elemental.Seidr` equips.
   - Cast `Raise` or `Dispel` (with `Burst = Off`): verify `precast.FC.QuickMagic` equips if filled.

9. **WHM — `QuickStatusRemoval` (#48), `CureMode = Melee` & `engaged.DW` (#49)** *(Play time)*
   - Cast `Paralyna` (normal -> `precast.FC.QuickStatusRemoval` equips), then cast `Erase` and `Paralyna` with `Divine Caress` up (both skip Quick Magic).
   - Set `CureMode = Melee` while **idle** and cast `Cure IV`: verify your weapons stay locked (no TP wipe). On WHM/NIN engaged, verify `engaged.DW` layers over `engaged`.

10. **WHM — Anti-blink `Paralyna` & `Devotion` HP floor (#50), plus Moonshade buffs (#2)** *(Play time)*
    - *(Settings start **off**)* In Nexus (**Sets → GearSwap settings… → WHM**), turn on **Skip Paralyna gear swaps while paralyzed** and set **Minimum HP (%) to use Devotion** to 50. Verify `Paralyna` does not blink while paralyzed, and `Devotion` cancels below 50% HP.
    - On WAR (`Warcry` or 1H + shield `Fencer`) or SAM (`Sekkanoki`), WS near 2300/1800 TP: verify `overlay.MaxTP` replaces Moonshade Earring.
