# Framework 1.2.26 Progress — Batch 5 (Final Batch: Batch 4 Leftovers + THF/NIN/DNC/RNG/COR/BST/PUP)

Started from `vesper/next` after fast-forward merge of `next/app` (`c91cbc2`).
Approved items from `VESPER-20261208-02` and resolved choices from `NOVA-20261209-01`:
- Batch 4 leftovers: PLD #10, SAM #20, MNK #26
- Batch 5: THF #27-#29; NIN #30-#31; DNC #32-#34 (+ `closed_position` reader fix); RNG #35-#37; COR #38-#41; BST #66-#68; PUP #69-#72
Declined (do not build): #5, #15, #16, #51.

## 0. Batch 4 Leftovers — PLD #10, SAM #20, MNK #26
- [x] #10 (PLD): Low-HP fallback shield for every early Duban stage with HP drain (`duban_fallback_hp` % of max HP, default `0` = off) (`5a88428`)
- [x] #20 (SAM): Wire up `Proc` mode to lay `precast.WS.Proc` over regular WS gear when filled (regular WS gear when empty) (`5a88428`)
- [x] #26 (MNK): Track confirmed melee hit streaks during Impetus; gate `WS.Impetus` on Victory Smite / Ascetic's Fury (6 hits normal, 9 hits in WS Accuracy mode) (`5a88428`)

## 1. THF #27-#29 (`jobs/THF.lua`)
- [x] #27: Layer `WS.Critical` on SA/TA and `WS.AttackCapped` over every physical WS (including named WSs) (`1314636`)
- [x] #28: Add `precast.FC.Utsusemi` and `midcast.Utsusemi` destinations and routing (`1314636`)
- [x] #29: Expose `sata_feint` (off) for `TH = SATA` and add manual `Ambush` (`Off`/`On`) mode for `engaged.Ambush` (`1314636`)

## 2. NIN #30-#31 (`jobs/NIN.lua`)
- [x] #30: Optional shadow cancel on `Utsusemi: Ni` when 1–2 shadows remain (`ni_cancel`, off) via `routing.buff_cancel` (`98b9577`)
- [x] #31: Declare and apply `precast.WS.Proc` over regular WS gear when `Proc = On` (same rule as SAM #20) (`98b9577`)

## 3. DNC #32-#34 + `closed_position` reader fix (`jobs/DNC.lua`)
- [x] #32: Cancel Saber Dance on Waltz and Fan Dance on Samba (`stance_cancel`, off) via `routing.buff_cancel` (`8f9f7c3`)
- [x] #33: Arm `WS.Skillchain` after Wild/Building Flourish (next eligible WS while active) + `Waltz.Safe` at <=50% self-HP (`8f9f7c3`)
- [x] #34: Block Curing Waltz on a confirmed 100% HP target (`waltz_full_hp_guard`, off) via `precast_intercept` (`8f9f7c3`)
- [x] Bugfix: Expose DNC `closed_position` in `live_job_settings` / `wording.lua` with reader test (`8f9f7c3`)

## 4. RNG #35-#37 & COR #38-#41 (shared True Shot helper)
- [x] #35 (RNG) & #38 (COR): Shared True Shot sweet-spot distance helper with configurable band (`true_shot`, off; distance band setting) (`5a7c7ca`)
- [x] #36 (RNG): Layer `WS.Critical` on Jishnu's Radiance, Evisceration, and Rampage when Ranged=Crit or Armageddon AM3 active (`5a7c7ca`)
- [x] #37 (RNG): Shadowbind 42-second `Timers` bar (`shadowbind_timer`, off) (`5a7c7ca`)
- [x] #39 (COR): Roll gear mode (`Normal`/`Duration`/`Recast`, default `Normal`; Recast on opening roll only) + WS `HighBuff`/`PDL` modes (`5a7c7ca`)
- [x] #40 (COR): Add `Auto` (default) to Flurry mode so `Flurry0` forces 0-Flurry gear (`5a7c7ca`)
- [x] #41 (COR): Light Shot 60-second sleep `Timers` bar on landed shot (`light_shot_timer`, off) (`5a7c7ca`)

## 5. BST #66-#68 (`jobs/BST.lua`)
- [x] #66: Declare `utility.FallbackShield` (`single_fallback_shield`, off) + `WS.Mekira` elemental day overlay (shared day helper) (`ca8075a`)
- [x] #67: Expose `jug_item_id` (0) and `jug_prefer_hq` (off) to resolve carried jug broth (and HQ match) on Call Beast / Bestial Loyalty (`ca8075a`)
- [x] #68: Fall back from Bestial Loyalty to Call Beast when Loyalty is on cooldown (`loyalty_call_beast_fallback`, off) via `precast_intercept` (`ca8075a`)

## 6. PUP #69-#72 (`jobs/PUP.lua`)
- [x] #69: Role-aware `idle.Pet.Engaged` (`Ranged`/`Magic`/`Nuke`) + proactive `PetWSGear = Auto` at `pet_ws_tp` (respecting Inhibitor/Speedloader) (`1b52247`)
- [x] #70: Observed Strobe/Flashbulb enmity windows (`PetEnmityGear = Observe`, `strobe_seconds`/`flashbulb_seconds`, Fire/Light Maneuver) (`1b52247`)
- [x] #71: Auto-equip configured Automaton Oil (`oil_item_id`, 0) on Repair/Maintenance precast and restore prior ammo (`1b52247`)
- [x] #72: Manual `ps maneuver` command (gated by off-by-default setting) reading `0x063` maneuver timers to refresh shortest active maneuver (`1b52247`)

## Contract, Version Bump & Final Checks
- [x] Add `1.2.26 additions (approved in VESPER-20261208-02 and NOVA-20261209-01)` to `docs/GEARSWAP-FRAMEWORK-CONTRACT.md`
- [x] Bump `manifest.lua` to `1.2.26` with updated SHA-256 hashes, update `vanadiel_nexus/core/framework_install.py`, update version-pinned tests
- [x] Full pytest suites passing (`gearswap/tests`: 490 passed, 0 failed; `tests`: 3000 passed, 1 skipped, 1 expected failure `test_framework_setting_names_have_dialog_labels`)
- [x] Write `docs/LIVE-CHECKS-1.2.26-BATCH-5.md` and `RETURN-TO-CLAUDE` handoff, retain in Hindsight
