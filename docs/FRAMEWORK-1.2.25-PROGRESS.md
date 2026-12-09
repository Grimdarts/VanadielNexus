# Framework 1.2.25 Progress — Batch 4 (Melee Jobs: WAR/DRG/PLD/RUN/DRK/SAM/MNK)

Started from `vesper/next` after fast-forward merge of `next/app` (`104dac1`).
Approved items from `VESPER-20261208-02` (Batch 4: PLD #7-#10; RUN #11-#13; WAR #14; DRK #17; SAM #18-#20; DRG #21-#24; MNK #25-#26).
Declined (do not build): #15 (WAR Mighty Strikes notice), #16 (DRK clear-risky-buffs command).
Skipped (waiting for `NOVA-20261209-01`): #10 (PLD low-HP Duban fallback — Q1), #20 (SAM Proc WS with empty set — Q2), #26 (MNK Impetus hit threshold — Q3).

## 1. WAR #14 & DRG #24 — Buff-Cancel Pair (`core/routing.lua`, `jobs/WAR.lua`, `jobs/DRG.lua`)
- [x] #14 (WAR): Pressing Defender cancels Berserk and vice versa via `routing.buff_cancel` (`stance_cancel`, off) (`1e1c509`)
- [x] #24 (DRG): Pressing Spirit Bond while active cancels it via `routing.buff_cancel` (`spirit_bond_cancel`, off) (`1e1c509`)

## 2. PLD #7-#9 (`jobs/PLD.lua`)
- [x] #7: Blue Magic hate spells (Jettatura, Blank Gaze, Geist Wall, Sheep Song, Soporific) wear `midcast.Enmity` in normal mode and layer SIRD in SIRD mode (`19df57d`)
- [x] #8: Hold Max-HP gear briefly (`latch_seconds`) after an uninterrupted Cure-cheat self-Cure when `CureCheat == 'Latch'` (`19df57d`)
- [x] #9: Skip SIRD gear while Rampart is active when `rampart_sird_merits` is enabled (off by default) (`19df57d`)
- [ ] ~~#10: Skipped — waiting for `NOVA-20261209-01` Q1~~

## 3. RUN #11-#13 (`jobs/RUN.lua`)
- [x] #11: Vivacious Pulse swaps `precast.JA['Vivacious Pulse'].Status` on Curse, Plague, Disease, and Petrify too (`1f58fa6`)
- [x] #12: `ps rune cycle` cycles selected rune element Ignis -> ... -> Tenebrae without casting (`1f58fa6`)
- [x] #13: Rayke & Gambit `Timers` addon countdown bars (`rayke_gambit_timers`, off) with early clear on target defeat (`1f58fa6`)

## 4. DRK #17 (`jobs/DRK.lua`)
- [x] #17: Auto-downgrade Drain III / Aspir II when on cooldown via `precast_intercept` (`drain_aspir_downgrade`, off) (`bd796e2`)

## 5. SAM #18-#19 (`jobs/SAM.lua`)
- [x] #18: Hold `utility.Meikyo` feet while Meikyo Shisui is active (`meikyo_hold`, on), plus optional `< 1000` TP post-WS cancel (`meikyo_cancel_low_tp`, off) (`0b0e8df`)
- [x] #19: `WS = AttackCapped` mode laying `AttackCapped` WS sets over base WS sets (`0b0e8df`)
- [ ] ~~#20: Skipped — waiting for `NOVA-20261209-01` Q2~~

## 6. DRG #21-#23 (`jobs/DRG.lua`)
- [x] #21: Healing Breath trigger helm (`midcast.HB_Trigger`) on midcast + Armet 65%/45% threshold when `HB_Trigger` is filled (`0807179`)
- [x] #22: Block accidental Dismiss when wyvern is below 100% HP (`dismiss_guard`, off) (`0807179`)
- [x] #23: Stardiver day-bonus helm overlay (`Stardiver.DayBonus`) on Earth, Light, and Dark days (`0807179`)

## 7. MNK #25 (`jobs/MNK.lua`)
- [x] #25: Keep Boost Regain gear on during 3s buff-icon delay (`boost_grace`), plus optional Warcry-conflict warning (`boost_warcry_guard`, off) (`08cf55f`)
- [ ] ~~#26: Skipped — waiting for `NOVA-20261209-01` Q3~~

## Contract, Version Bump & Final Checks
- [x] Add `1.2.25 additions (approved in VESPER-20261208-02)` to `docs/GEARSWAP-FRAMEWORK-CONTRACT.md`
- [x] Bump `manifest.lua` to `1.2.25` with updated SHA-256 hashes, update `vanadiel_nexus/core/framework_install.py` (`TRUSTED_MANIFESTS` / `PRIOR_MANIFESTS`), update version-pinned tests
- [x] Full pytest suites passing (`gearswap/tests`: 470 passed; `tests`: 2992 passed, 1 skipped, 0 failed)
- [x] Write `docs/LIVE-CHECKS-1.2.25-BATCH-4.md` and `RETURN-TO-CLAUDE` handoff, retain in Hindsight
