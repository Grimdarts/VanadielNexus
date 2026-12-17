# Live Checks — Framework 1.2.26 (Batch 5, Final Batch)

Covers Batch 4 leftovers (PLD #10, SAM #20, MNK #26) and Batch 5 (THF #27–#29, NIN #30–#31, DNC #32–#34 + `closed_position`, RNG #35–#37, COR #38–#41, BST #66–#68, PUP #69–#72).
Checks 1–2 can be run with a quick job change in town; checks 3–10 are for normal play time.

## Quick Checks (Town / Quick Job Change)

1. **DNC `closed_position` + `stance_cancel` + `waltz_full_hp_guard` (quick job change to DNC):**
   - In Nexus **Settings → GearSwap → DNC**, confirm **Closed Position** (`closed_position`), **Stance cancel** (`stance_cancel`), and **Full-HP Waltz guard** (`waltz_full_hp_guard`) all appear and default to **Off**.
   - Turn on `waltz_full_hp_guard`, save, and reload in game. At 100% HP, press **Curing Waltz III** on `<me>`: confirm it is blocked with a chat notice and costs no TP. Turn `waltz_full_hp_guard` back off if not wanted.
   - **Result 2026-12-09: settings part Pass; Waltz guard part deferred.** DNC tab shows all three, off: Drop Saber Dance for a Waltz / Fan Dance for a Samba, Use Closed Position gear, Block Curing Waltz on a target at full HP. The owner's DNC is 50 with no gear and he'd rather not swap now: the full-HP Waltz guard runs when he levels Someonetiny's DNC.

2. **COR `Flurry = Auto` & `RollGear` + `THF` `Ambush` mode (quick job change to COR / THF):**
   - On COR, run `gs c ps status`: confirm `Flurry` defaults to **Auto** and `RollGear` defaults to **Normal**. Cycle `Flurry` to `Flurry0` and confirm a ranged precast stays on 0-Flurry gear even with Flurry active.
   - On THF, run `gs c ps mode ambush On`: confirm `Ambush gear turned on.` prints and `engaged.Ambush` layers when engaged (off by default).
   - **Result 2026-12-09: Deferred.** the owner's COR and THF have little or no gear and he'd rather not swap now; runs when he plays them.

## Play-Time Checks

3. **PLD #10 — Low-HP Duban fallback shield:**
   - *(Only if using Prime Shield Stage 1 or Duban Stage 2)* In Nexus **Settings → PLD**, set `duban_fallback_hp` to e.g. `30` (default `0` = off) and fill `utility.FallbackShield` (e.g. Priwen).
   - Let HP drop to `<= 30%` while holding Stage 1/2 Duban: confirm it swaps to `FallbackShield` without oscillating, and restores Duban once healed above `30%`. *(Stages 3–5 Duban stay equipped regardless.)*

4. **SAM #20 & NIN #31 — `Proc` WS overlay:**
   - Leave `precast.WS.Proc` empty and turn `Proc = On`: confirm normal WS gear equips.
   - Fill one low-damage slot in `precast.WS.Proc` and keep `Proc = On`: confirm that slot overlays your regular WS set, and stops when `Proc = Off`.

5. **MNK #26 — Impetus hit streak gating `WS.Impetus`:**
   - With `Impetus` active and `precast.WS.Impetus` filled, use **Victory Smite** before 6 melee hits: confirm `WS.Impetus` does not equip.
   - Land 6+ consecutive melee hits and use **Victory Smite** (or **Ascetic's Fury**): confirm `WS.Impetus` equips. Switch to `WS = Accuracy` and confirm it waits for 9 hits. Confirm a miss resets the count.

6. **THF #27–#29 — `WS.Critical` / `WS.AttackCapped`, Utsusemi FC/SIRD, and `sata_feint`:**
   - With `Sneak Attack` active, use a physical WS: confirm `WS.Critical` layers underneath `WS['Sneak Attack']`. Switch to `WS = AttackCapped`: confirm `WS.AttackCapped` layers on physical WSs and skips `Aeolian Edge`.
   - On `THF/NIN`, cast `Utsusemi: Ni`: confirm `precast.FC.Utsusemi` and `midcast.Utsusemi` equip.
   - In Nexus **Settings → THF**, enable `sata_feint` (default off): with `TH = SATA` and `Feint` active, confirm TH gear equips.

7. **NIN #30 & DNC #32–#33 — Shadow/dance cancels and Flourish Skillchain / `Waltz.Safe`:**
   - In Nexus **Settings → NIN**, enable `ni_cancel` (default off): cast `Utsusemi: Ni` with 1–2 shadows left and confirm the leftover shadow cancels midcast (and does NOT cancel with 3+ shadows).
   - In Nexus **Settings → DNC**, enable `stance_cancel` (default off): press a Waltz under Saber Dance (or Samba under Fan Dance) and confirm the conflicting dance cancels cleanly.
   - On DNC, use **Wild Flourish** or **Building Flourish** and follow with a WS: confirm `precast.WS.Skillchain` layers. At `<= 50%` self-HP, use a Waltz and confirm `precast.JA.Waltz.Safe` layers.

8. **RNG #35–#37 & COR #38–#41 — Shared True Shot, Crit WS, RollGear, and Timers:**
   - In Nexus **Settings → RNG** (or **COR**), enable `true_shot` (default off) and shoot inside your weapon's sweet spot (or set `true_shot_min`/`true_shot_max`): confirm `midcast.RA.TrueShot` equips inside the band and drops outside it.
   - On RNG, test `Jishnu's Radiance` in `Ranged = Crit` (or Armageddon AM3) for `WS.Critical`; enable `shadowbind_timer` (default off) and confirm a 42s `Timers` bar on `Shadowbind`.
   - On COR, test `RollGear = Recast` on opening roll (applies) vs `Double-Up` (does not apply), and `WS = HighBuff` / `PDL`. Enable `light_shot_timer` (default off) and confirm a 60s `Timers` bar starts only when `Light Shot` lands.

9. **BST #66–#68 — FallbackShield, Mekira day helm, jug broth ID, and Loyalty fallback:**
   - In Nexus **Settings → BST**, enable `single_fallback_shield` (default off) and fill `utility.FallbackShield`: confirm it equips on `/WAR` and stays off on `/NIN`. Use a matching WS on its elemental day (`Decimation` on Firesday/Watersday/Lightsday) and confirm `WS.Mekira` layers.
   - Set `jug_item_id` (and optionally `jug_prefer_hq`) with `JugMode = Selected`: confirm `Bestial Loyalty` equips the HQ broth when carried and `Call Beast` equips the NQ broth.
   - Enable `loyalty_call_beast_fallback` (default off): press `Bestial Loyalty` while on cooldown with `Call Beast` ready and confirm it falls back to `Call Beast`.

10. **PUP #69–#72 — Role idle, `PetWSGear = Auto`, Strobe/Flashbulb, Oil, and `ps maneuver`:**
    - Deploy a Sharpshot/Stormwaker/Spiritreaver automaton and engage it while idle: confirm `idle.Pet.Engaged.<Role>` equips. Set `PetWSGear = Auto` and confirm `PetWSGear` equips at `>= 1000` pet TP (or after a master WS when `Inhibitor`/`Speedloader` is attached).
    - Set `PetEnmityGear = Observe` with Fire Maneuver + Strobe: after the automaton uses Provoke, confirm `PetEnmityGear` equips after `strobe_seconds` (default 23s).
    - Set `oil_item_id` (e.g. `19185` for `Automat. Oil +3`) and press `Repair` or `Maintenance`: confirm the oil equips in precast and your animator restores afterward.
    - Enable `maneuver_command` (default off) in Nexus **Settings → PUP**, have 1–2 maneuvers active, and run `gs c ps maneuver`: confirm it refreshes the shortest active maneuver once (and refuses if 3 maneuvers are already active).
