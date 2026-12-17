# Framework Batches 4 and 5 preflight

Read-only map for the approved items in VESPER-20261208-02, checked against `next/app` at `3d6a583` (framework 1.2.23). Paths below are relative to `gearswap/PlayerSystem/`. “Already there” can mean a declared destination or draft setting. The reader exposes only fields in `core/managed_data.lua:710` (`live_job_settings`). An existing draft default is identified where it differs from the planned opt-in.

The shared integration points are `core/bootstrap.lua:393` (action routes), `:461` (owned events), `:528` (precast interception), `:588` (midcast hook), and `:595` (aftercast). Use the existing `core/routing.lua:519` self-buff cancel path for action-bound cancels. `core/tier1.lua:510` sends macro book/set commands for job changes. These batches have no macro-page changes. The owner's open choices are in **NOVA-20261209-01**.

## Batch 4 · 1.2.25

### #7 PLD · Enmity gear for Blue Magic

- **Already there.** `jobs/PLD.lua:12,18,118` has Casting Normal/SIRD, `midcast.Enmity` and the current family-based route.
- **Missing / where it plugs in.** Default gear route in `action_paths` for Jettatura, Blank Gaze, Geist Wall, Sheep Song and Soporific. Keep the SIRD overlay in SIRD mode. Reuse 1.2.23's base-plus-variant approach. No setting or command.

### #8 PLD · Keep Max HP after a self-Cure

- **Already there.** `jobs/PLD.lua:9,22,26,28,147` has CureCheat Latch, the self-Cure overlay and idle/engaged MaxHP. `core/managed_data.lua:626` has `max_hp_floor=0` and `latch_seconds=8`.
- **Missing / where it plugs in.** Arm the existing duration only after an uninterrupted self-Cure in Latch. Use `aftercast` and `status_paths` or `status_overlays` with a bounded expiry and profile/job reset. Gear-only within the chosen Latch mode. The per-action bookkeeping in `jobs/RDM.lua:378,391` is a 1.2.23 pattern.

### #9 PLD · Suppress SIRD during Rampart

- **Already there.** `jobs/PLD.lua:73,118,123,146,155` has generic and Phalanx SIRD routes and a Rampart overlay. `core/managed_data.lua:626` has draft `rampart_sird_merits=false`.
- **Missing / where it plugs in.** Expose the opt-in for players who have the required merits. Use the same predicate in `action_paths` and `action_overlays` to skip both SIRD layers while Rampart is active. Gear-only, off by the existing draft default.

### #10 PLD · Early Duban shield fallback at low HP

- **Already there.** `jobs/PLD.lua:13,31,82,151` has Duban mode, Duban and FallbackShield destinations and status overlays. Draft `duban_fallback_hp=0` is at `core/managed_data.lua:626`.
- **Missing / where it plugs in.** Expose the HP floor (0 off) and add a gear-only fallback in `status_overlays` with stage-aware equipped shield identity and normal lock precedence. The guide records duplicate Duban display names at `docs/GEAR-GUIDE-T7-PLD.md:90` (repo root).
- **Unclear.** Confirm which early stages should trigger it and whether the floor is HP percent. **NOVA-20261209-01 Q1**.

### #11 RUN · Vivacious Pulse status gear

- **Already there.** `jobs/RUN.lua:65,250` declares and equips `precast.JA.Vivacious Pulse.Status` for a shorter ailment list.
- **Missing / where it plugs in.** Extend the existing `action_overlays` predicate to Curse, Plague, Disease and Petrify. Gear-only, on by default, with no new set or setting.

### #12 RUN · Cycle rune selection

- **Already there.** `jobs/RUN.lua:3,5,29,107,115` has selected-rune state, rune names and use/select/apply handlers. `core/bootstrap.lua:876` hands verbs to the job after shared handling.
- **Missing / where it plugs in.** Add a selection-only `gs c ps rune cycle` path and distinct bind action or explicit routing for the existing one-argument rune action so it reaches the selector. Keep `apply` as the cast step. Declare Ignis-to-Tenebrae order and wrap on each keypress. Selection is enabled without a send opt-in. Flag any auto-apply or periodic cycling as reserved AutoRuneMode.

### #13 RUN · Rayke and Gambit timers

- **Already there.** Rayke/Gambit JA sets are at `jobs/RUN.lua:88`. Draft `rayke_gambit_timers=false` is at `core/managed_data.lua:628`.
- **Missing / where it plugs in.** Expose the off-by-default Timers setting, use `aftercast` and the 1.2.23 RDM guarded Timers call (`jobs/RDM.lua:391–408`), and use owned action messages (`core/bootstrap.lua:473`) to clear the matching target's timers on defeat. Identify targets by ID. Verify in-game durations and any equipped-duration bonuses before choosing constants.

### #14 WAR · Swap Berserk and Defender

- **Already there.** Defender/Berserk JA destinations at `jobs/WAR.lua:13,61`; draft `stance_cancel=false` at `core/managed_data.lua:629`.
- **Missing / where it plugs in.** Expose the opt-in and extend `core/routing.lua:519` (`buff_cancel`) following RUN's ward branch at `:523`. Cancel only the opposite active stance on the player's matching JA. No new set or command. Automatic stance switching remains reserved.

### #17 DRK · Downrank Drain or Aspir on recast

- **Already there.** Drain/Aspir and accuracy destinations at `jobs/DRK.lua:67–80`, routed by family at `:109`.
- **Missing / where it plugs in.** New default-off setting. In `precast_intercept`, following `jobs/RDM.lua:367`, cancel the requested unavailable top-tier spell and send one known, ready lower tier to the same target. `core/tier2.lua:516–532` already looks up spell resources/recasts for NIN. Keep it bounded to the original request and account for any recast filtering before precast (`core/bootstrap.lua:571`).

### #18 SAM · Keep Meikyo feet and optionally cancel below 1,000 TP

- **Already there.** `jobs/SAM.lua:23,64,127` has the Meikyo WS and JA sets and the WS overlay. Draft `meikyo_hold=false` at `core/managed_data.lua:631`.
- **Missing / where it plugs in.** Declare `utility.Meikyo` and use action/status overlays for the boot hold (gear-only, optional per decision). Separate default-off post-WS cancel. Use `aftercast` with fresh post-WS TP and reuse the existing self-buff cancellation mechanism. No WS or JA is issued by the framework.

### #19 SAM · Attack-capped weaponskill gear

- **Already there.** `jobs/SAM.lua:4–8,81` has the WS axis and generic/named WS routing.
- **Missing / where it plugs in.** Add `WS=AttackCapped`, the base WS overlay and named variants where they are needed. Use `action_paths` / mode overlay composition with the 1.2.23 base-plus-overlay pattern. Gear-only, selected manually, with Normal still the default.

### #20 SAM · Low-damage Proc WS gear

- **Already there.** `jobs/SAM.lua:8,81` has Proc Off/On and named WS routing. Draft `proc_weapon_ids` at `core/managed_data.lua:631` is a separate potential input.
- **Missing / where it plugs in.** Declare `precast.WS.Proc` and give it precedence in WS precast while Proc is On. Gear-only, off by the existing Proc default.
- **Unclear.** The decision allows a low-damage set or suppressing high-damage swaps. Confirm behavior if the Proc set is empty. **NOVA-20261209-01 Q2**.

### #21 DRG · Healing Breath trigger helmet and thresholds

- **Already there.** `jobs/DRG.lua:12,78,104` has `midcast.HB_Trigger`, hardcoded 50% / 33% thresholds and an FC trigger path. Draft `breath_hpp` has 50/33 and 65/45 at `core/managed_data.lua:632,661`.
- **Missing / where it plugs in.** Route the existing helmet in player midcast for the requested trigger spell. Use the higher band when the configured trigger set can actually be used. Gear-only, on by default. `jobs/RDM.lua:378` shows the 1.2.23 player midcast hook if per-cast state is needed. Casting to heal automatically remains outside scope.

### #22 DRG · Guard Dismiss on a hurt wyvern

- **Already there.** `jobs/DRG.lua:85,102,120` has pet action lifecycle, generic JA routing and valid-wyvern checks. Draft `dismiss_guard=true` at `core/managed_data.lua:632` currently has no live consumer.
- **Missing / where it plugs in.** Expose the guard and resolve the draft default to off before adding the cancel. In `precast_intercept` use current valid wyvern HP, cancel Dismiss below 100% and notify. Follow the 1.2.23 WHM guard (`jobs/WHM.lua:129`). No new gear.

### #23 DRG · Stardiver day helm

- **Already there.** `jobs/DRG.lua:29,45,90` has Stardiver and its DayBonus destination and receives the day.
- **Missing / where it plugs in.** Overlay DayBonus after the named WS on Earth, Light and Dark days, using `action_paths` or `action_overlays` with day context. Gear-only, on by default. Share a day-match helper with #66 where practical.

### #24 DRG · Second Spirit Bond press cancels it

- **Already there.** JA routing at `jobs/DRG.lua:102`; existing phase-scoped buff cancellation at `core/routing.lua:519–545`.
- **Missing / where it plugs in.** New default-off setting and self-buff cancel only on a requested Spirit Bond with the buff active. Check interception order so the second press cancels the existing buff without reapplying it. No set or standalone command.

### #25 MNK · Hold Boost waist through buff delay

- **Already there.** `jobs/MNK.lua:14–20,107–118` has Boost precast, idle and engaged overlays. Draft `boost_grace=3` and `boost_warcry_guard=false` are at `core/managed_data.lua:633`.
- **Missing / where it plugs in.** Track the requested Boost and keep the gear overlay through the status handoff for the configured three seconds, clearing it on failure/expiry. Gear-only, on by default. Add the optional warning from the decision with the existing flag off by default. Only warn on the conflicting action. Do not cancel Warcry or maintain Boost in the background.

### #26 MNK · Impetus WS body after a hit streak

- **Already there.** `jobs/MNK.lua:65,67,75–86` has the broad Impetus WS route. `core/managed_data.lua:633` has draft hit thresholds of 6 and 9.
- **Missing / where it plugs in.** Observe confirmed own melee hits and misses during the buff via the owned action event (`core/bootstrap.lua:467,496`), reset on the buff/session boundary, and gate the existing WS overlay to Victory Smite / Ascetic's Fury. Gear-only, with projected hit settings.
- **Unclear.** Confirm when the draft 9-hit threshold should apply instead of 6. **NOVA-20261209-01 Q3**.

## Batch 5 · 1.2.26

### #27 THF · Critical WS gear on SA/TA and AttackCapped on named WS

- **Already there.** `jobs/THF.lua:8,17–18,30,60–79` has AttackCapped mode, Critical and AttackCapped destinations, Rudra's Storm, and SA/TA routing.
- **Missing / where it plugs in.** Use `action_paths` or `action_overlays` to layer the existing gear after the named WS and retain the SA/TA-specific sets. Reuse 1.2.23-style sparse overlay layering. Gear-only.
- **Unclear.** Confirm which named WSs beyond Rudra's Storm should get AttackCapped. **NOVA-20261209-01 Q4**.

### #28 THF · Utsusemi Fast Cast and SIRD midcast

- **Already there.** `jobs/THF.lua:69–92` uses generic FC and an enemy-target Enmity fallback. NIN has Utsusemi destination and phase examples at `jobs/NIN.lua:77–81,145–158`.
- **Missing / where it plugs in.** New THF `precast.FC.Utsusemi` and `midcast.Utsusemi` destinations. Route them through `action_paths` with generic FC fallback. Gear-only, on when filled.

### #29 THF · Feint in TH SATA and manual Ambush

- **Already there.** `jobs/THF.lua:11,14,55,110` has SATA, Ambush gear, TH and Feint awareness. Draft `sata_feint=false` at `core/managed_data.lua:634`; SATA selection at `core/tier1.lua:265`.
- **Missing / where it plugs in.** Expose optional Feint inclusion in `tier1.th`; add a manual Ambush Off/On mode used by `status_overlays` while engaged. Both gear-only. Keep the existing draft Feint default and default Ambush to Off until selected. No positional auto-toggle.

### #30 NIN · Cancel one or two shadows on Ni

- **Already there.** `jobs/NIN.lua:77–81,156` routes Ni and Ichi; `core/managed_data.lua:636` has draft `ni_cancel=false`. Shared Ichi guard/cancel at `core/tier2.lua:438` and `core/routing.lua:4,519–545`.
- **Missing / where it plugs in.** Expose the opt-in and add a Ni case in the existing midcast buff-cancel path for exactly one or two confirmed shadows. Preserve Ichi and stronger-shadow behavior. No gear or sends beyond the requested buff cancel.

### #31 NIN · Low-damage Proc WS

- **Already there.** `jobs/NIN.lua:9,127` has Proc Off/On and the WS route. `core/tier2.lua:516,527` uses Proc for the elemental Ni wheel.
- **Missing / where it plugs in.** Declare and apply `precast.WS.Proc` in the named/generic WS route. Gear-only with the current Proc default Off. Share the precedence pattern with SAM #20 while keeping Ni wheel behavior.

### #32 DNC · Cancel conflicting dance stance

- **Already there.** `jobs/DNC.lua:89–95` distinguishes Waltz and Samba; draft `stance_cancel=false` at `core/managed_data.lua:635`. Spectral Jig already has a self-buff cancel in `core/routing.lua:519–545`.
- **Missing / where it plugs in.** Expose the default-off setting and cancel Saber Dance on Waltz and Fan Dance on Samba in the requested JA path. Verify GearSwap reaches the hook with the native stance restriction. No retry loop or new gear.

### #33 DNC · Flourish WS gear and low-HP Waltz gear

- **Already there.** `jobs/DNC.lua:26,29,31,62,72–95` has Wild/Building Flourish routing and both overlay destinations.
- **Missing / where it plugs in.** Track a successful Wild/Building Flourish for the next eligible WS and apply Skillchain in `action_overlays`. Use current player HP to layer Waltz.Safe after the target set. Gear-only, default on when filled. The 1.2.23 RDM per-cast state pattern can be reused if needed.
- **Unclear.** The low-HP cutoff and whether to use a closing-window check or just the next eligible WS need a choice. **NOVA-20261209-01 Q5**.

### #34 DNC · Block Curing Waltz on a full-HP target

- **Already there.** `jobs/DNC.lua:89–93` distinguishes self and other Waltz targets. Draft `waltz_full_hp_guard=false` at `core/managed_data.lua:635`.
- **Missing / where it plugs in.** Expose the off-by-default setting and use `precast_intercept` like `jobs/WHM.lua:129`. Match Curing Waltz tiers only and cancel only at confirmed 100% HP for the actual target. No change for missing/unknown HP, Healing Waltz or party-wide Waltz.
- **Found by Nova: fix in Batch 5**. The reader omits DNC's existing `closed_position` setting from the GearSwap settings dialog. In 1.2.22, `core/managed_data.lua:707` (`live_job_settings`) leaves it out and `:737` filters it. In 1.2.23 and 1.2.24 the corresponding lines are `:710` and `:740`. In 1.2.25 they are `:711` and `:745`. Add `closed_position` to the DNC projection and verify the reader emits the field. The app already labels it **Use Closed Position gear**.

### #35 RNG · True Shot distance gear

- **Already there.** `jobs/RNG.lua:23,146` has `midcast.RA.TrueShot` and ranged overlays. Draft `true_shot=false` at `core/managed_data.lua:637`.
- **Missing / where it plugs in.** Expose the opt-in gear-only toggle and share a bow/gun/crossbow distance check with COR #38. Run it in ranged midcast `action_overlays`. Reuse the 1.2.23 distance calculation in `core/tier1.lua:82,388`, after checking the correct True Shot distance convention and weapon bands. Shooting or repositioning automatically is reserved.

### #36 RNG · Critical WS overlay

- **Already there.** `jobs/RNG.lua:10,37,89,157` has Ranged Crit, WS.Critical, WS routing and an Armageddon AM3 predicate for ranged attacks.
- **Missing / where it plugs in.** Apply existing gear in WS precast for Jishnu's Radiance, Evisceration and Rampage under Ranged Crit or Armageddon AM3. Reuse the AM3 predicate and the 1.2.23 overlay approach. Gear-only, no added setting.

### #37 RNG · Shadowbind countdown

- **Already there.** `jobs/RNG.lua:69,89` has Shadowbind and JA routing; draft `shadowbind_timer=false` at `core/managed_data.lua:637`.
- **Missing / where it plugs in.** Expose the default-off setting and add a 42-second Timers bar after the requested JA completes. Reuse the 1.2.23 `jobs/RDM.lua:391–408` guarded Timers call. No action retry or new gear.

### #38 COR · True Shot distance gear

- **Already there.** `jobs/COR.lua:61,236–248` has `midcast.RA.TrueShot` and Triple Shot overlays. Draft `true_shot=false` at `core/managed_data.lua:638`.
- **Missing / where it plugs in.** Expose the opt-in gear-only setting and call the same midshot range check as RNG #35 after the base ranged gear selection. Reuse `core/tier1.lua:82,388` for distance. No shooting or movement automation.

### #39 COR · Roll Duration/Recast and HighBuff/PDL WS modes

- **Already there.** `jobs/COR.lua:28,58–59,65–67,178–187` has the sparse roll and WS sets plus existing RollMode weapon policy. `core/tier2.lua:179–204` owns temporary roll weapon handling.
- **Missing / where it plugs in.** Add a distinct roll gear axis and WS choices for HighBuff/PDL. Apply in `action_paths` or `action_overlays` with the named WS and roll layers. Gear-only modes with existing weapon policy retained.
- **Unclear.** Confirm the roll gear default and whether Recast should apply to Double-Up as well as the opening roll. **NOVA-20261209-01 Q6**.

### #40 COR · Auto Flurry and forced Flurry0

- **Already there.** COR's mode/default and preshot branch are at `jobs/COR.lua:34–36,140–148`; RNG already implements Auto at `jobs/RNG.lua:11,89–98`.
- **Missing / where it plugs in.** Add default Auto, move buff detection to that mode, and keep Flurry0 on base no-Flurry gear. Gear-only in `action_paths`. Saved explicit Flurry0 becomes a forced choice as approved.

### #41 COR · Light Shot sleep countdown

- **Already there.** `jobs/COR.lua:6,195,236` has the Light Shot route. Draft `light_shot_timer=false` at `core/managed_data.lua:638`.
- **Missing / where it plugs in.** Expose the default-off setting and start a 60-second bar only on a landed Light Shot. Use the 1.2.23 RDM guarded Timers call, with target/result confirmation via owned action/action-message events (`core/bootstrap.lua:467–477`) when aftercast alone cannot prove it landed.

### #66 BST · Single-wield shield and Mekira day overlay

- **Already there.** `jobs/BST.lua:39,164,203` has WS.Mekira, DW detection and status overlays. Draft `single_fallback_shield=false` at `core/managed_data.lua:652–653).
- **Missing / where it plugs in.** Declare `utility.FallbackShield`; layer it in status overlays with existing slot/weapon locks and DW checks. Expose the existing off-by-default gear toggle. Apply Mekira through the WS action overlay on matching elemental days with #23's day pattern. Gear-only Mekira is on when filled.

### #67 BST · Select jug broth and prefer HQ

- **Already there.** `jobs/BST.lua:12,29–30,181–185` has JugMode Equipped/Selected and Jug overlays. Draft `jug_item_id=0` and `jug_prefer_hq=false` at `core/managed_data.lua:652`.
- **Missing / where it plugs in.** Expose the fields, resolve the selected jug ID and its HQ match from item resources and carried inventory, then supply ammo in the requested JA precast. Check the resource-to-name/owned-count pattern in `core/tier2.lua:447–470`. Gear-only, inactive at ID 0 and with HQ preference off until selected. No bag moves or automatic pet summon.

### #68 BST · Bestial Loyalty to Call Beast fallback

- **Already there.** `jobs/BST.lua:29–30,126,135,184` has both requested JAs and their jug route. `core/tier2.lua:566–578` reads ability recasts.
- **Missing / where it plugs in.** New default-off setting. In `precast_intercept` following 1.2.23 RDM Phalanx (`jobs/RDM.lua:367`), replace one requested Loyalty with Call Beast if Loyalty is cooling down and Call Beast is ready. Let replacement precast select jug gear. Flag automatic pet recasting as reserved.

### #69 PUP · Pet WS gear and head/frame idle roles

- **Already there.** `jobs/PUP.lua:10,16–22,126–129,166–183` has PetWSGear Auto, idle/engaged WS gear, role destinations and head/frame/attachment handling. Draft `pet_ws_tp=1000` at `core/managed_data.lua:654`.
- **Missing / where it plugs in.** Wire the gear-only role routes in `status_paths` and the existing Auto mode in status overlays. Add pet TP/action observation and a status refresh only when the condition changes. Respect Inhibitor/Speedloader hold behavior and clear state on pet replacement or loss. Never send an automaton WS or upkeep command.

### #70 PUP · Observed Strobe/Flashbulb windows

- **Already there.** `jobs/PUP.lua:9,17,22,76–77,128,166` has Observe mode, the idle/engaged Enmity destinations and attachment and maneuver checks. Draft `strobe_seconds=23` and `flashbulb_seconds=38` at `core/managed_data.lua:654`.
- **Missing / where it plugs in.** Track observed actions from the current automaton in the owned action event and use a bounded next-eligibility gear window via status overlays. Reset on pet/zone loss and check Fire/Light Maneuver. Gear-only in manually selected Observe mode. No proactive Provoke, Flashbulb or maneuver commands.

### #71 PUP · Equip configured oil on Repair or Maintenance

- **Already there.** `jobs/PUP.lua:28–29,186–190` has both Oil overlays. Draft `oil_item_id=0` at `core/managed_data.lua:654`. `core/tier2.lua:192–204,447–470` shows temporary gear tracking and inventory-backed ammo lookup.
- **Missing / where it plugs in.** Expose the ID, resolve safe owned oil and equip in requested JA precast; capture prior ammo and restore through completion/interruption with lock rules. Gear-only, inactive at 0. No automatic Repair/Maintenance or fetching.

### #72 PUP · Refresh shortest active Maneuver by key

- **Already there.** `jobs/PUP.lua:62,129,149,179–182` has the Maneuver set and buff names. `core/bootstrap.lua:464,876` has owned incoming packet handling and a job command path.
- **Missing / where it plugs in.** Add an opt-in, default-off zero-argument `ps maneuver` action and 0x063 timer observation for the current character. Reuse 1.2.23 `ps.unpack` for whitelist/dispatch structure and RUN `apply` for one manual JA. Refuse unknown/no active timers or an unsafe fourth Maneuver. Never schedule recurring refreshes (AutoManeuver is reserved).
