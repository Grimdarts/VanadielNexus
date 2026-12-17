# Live Checks — Framework 1.2.25 (Batch 4: Melee Jobs)

Framework version: **1.2.25** (WAR #14; PLD #7-#9; RUN #11-#13; DRK #17; SAM #18-#19; DRG #21-#24; MNK #25).
Skipped pending `NOVA-20261209-01`: PLD #10 (Duban fallback), SAM #20 (Proc WS), MNK #26 (Impetus hit count).

The owner plays RDM and SCH most, so these are mostly **play time** checks on a quick job change. Checks 1–2 are quick Mog House / town checks; checks 3–10 need a target or combat.

1. **WAR #14 — Berserk / Defender one-press swap (Mog House / town, quick job change to WAR):**
   - In Vana'diel Nexus → GearSwap Settings → **WAR**, turn on **Cancel Berserk when using Defender and vice versa** (`stance_cancel`) and save/apply. *(Starts off; main job WAR only — job feature settings are scoped to main job, not `/WAR`.)*
   - Use **Berserk**, then immediately press **Defender**.
   - **Pass:** Berserk cancels cleanly and Defender activates in one press. Pressing **Berserk** again cancels Defender and activates Berserk.
   - **Result 2026-12-09: Pass (one direction).** WAR50 in Jeuno, Settings.lua `WAR = {features = {war = {stance_cancel = true}}}`. Berserk, then Defender: `Berserk effect wears off`, Defender on, one press. Reverse not run: Berserk's 5-minute recast outlasts Defender's 3 minutes; `routing.lua` uses the same loop over both stances, so the reverse follows. Note: the game itself also swaps the two, so this can't tell the framework's cancel from the game's. WAR load also printed `utility.Kiting has no declared set.` (new WAR, no Kiting set; look at with I17).

2. **RUN #12 — Cycle rune elements without casting (Mog House / town, quick job change to RUN):**
   - Run `//gs c ps rune cycle` twice (or press a hotkey bound to `run.rune.cycle`).
   - **Pass:** Chat prints `Selected rune: Ignis.` then `Selected rune: Gelus.` with no ability cast. Pressing `//gs c ps rune apply` then casts Gelus.
   - **Result 2026-12-09: Pass.** RUN in Jeuno: two `ps rune cycle` printed `Selected rune: Ignis.` then `Selected rune: Gelus.` with nothing used; `ps rune apply` used Gelus (`Gelus -> Someonesmall`). The lines print in red (I19); the owner asked for each rune's resist element and ailments, in its element colour (S15).

3. **DRG #24 — Second press cancels Spirit Bond (town / field, DRG with wyvern):**
   - In Nexus → GearSwap Settings → **DRG**, turn on **Cancel active Spirit Bond on second press** (`spirit_bond_cancel`) and apply. *(Starts off.)*
   - Summon wyvern, press **Spirit Bond** once (buff applies), then press **Spirit Bond** a second time.
   - **Pass:** Spirit Bond drops off and does **not** reapply.

4. **DRG #22 — Block Dismiss on a hurt wyvern (field, DRG):**
   - In Nexus → GearSwap Settings → **DRG**, turn on **Block Dismiss when your wyvern is below 100% HP** (`dismiss_guard`) and apply. *(Starts off.)*
   - Let your wyvern take a hit (< 100% HP), then press **Dismiss**.
   - **Pass:** Dismiss is cancelled and chat prints `Dismiss blocked: wyvern is at <N>% HP (must be 100%).`. Once wyvern is healed to 100%, Dismiss works normally.

5. **MNK #25 — Boost 3s grace hold + optional Warcry warning (town / field, MNK):**
   - Put Ask Sash (or any test waist) in `idle.Boost` / `engaged.Boost`. Press **Boost** (`boost_grace = 3` is on by default).
   - **Pass:** Waist stays on immediately after Boost before the buff icon arrives; if Boost does not land, it drops back to normal idle waist after ~3 seconds.
   - *(Optional)* Turn on **Warn when Boost and Warcry conflict** (`boost_warcry_guard`, starts off), use Warcry then Boost, and confirm a chat warning appears without cancelling either JA.

6. **PLD #7 & #9 — Blue Magic enmity and Rampart SIRD skip (combat, PLD/BLU):**
   - In **Casting = Normal**, cast **Jettatura** or **Blank Gaze** with `midcast.Enmity` filled. **Pass:** `midcast.Enmity` equips.
   - Switch to **Casting = SIRD** (`//gs c ps mode casting SIRD`). In Nexus → **PLD**, turn on **Skip SIRD gear while Rampart is active** (`rampart_sird_merits`, starts off) and apply.
   - Use **Rampart** and cast **Phalanx**. **Pass:** Base `midcast.Phalanx` equips without `midcast.SIRD` or `midcast.Phalanx.SIRD`.

7. **PLD #8 — CureCheat Latch Max-HP hold (field, PLD):**
   - Fill `idle.MaxHP` / `engaged.MaxHP`, switch to `//gs c ps mode curecheat Latch`, and cast **Cure IV** on yourself (uninterrupted).
   - **Pass:** `MaxHP` gear stays on for `latch_seconds` (default 8s) after the Cure lands, then automatically drops back to normal idle/engaged gear.

8. **RUN #11 & #13 — Vivacious Pulse ailment hood & Rayke/Gambit Timers (combat, RUN):**
   - *(Requires Timers addon loaded.)* In Nexus → **RUN**, turn on **Rayke and Gambit countdown bars** (`rayke_gambit_timers`, starts off) and apply.
   - Use **Rayke** or **Gambit** on a mob. **Pass:** A `Rayke [<Mob>]` or `Gambit [<Mob>]` countdown bar appears and clears early when the mob dies.
   - While afflicted by **Curse, Plague, Disease, or Petrify**, use **Vivacious Pulse** with `precast.JA['Vivacious Pulse'].Status` filled. **Pass:** The status hood equips.

9. **DRK #17 — Drain III / Aspir II auto-downgrade (combat, DRK):**
   - In Nexus → **DRK**, turn on **Cast a lower Drain or Aspir tier when the requested tier is on cooldown** (`drain_aspir_downgrade`, starts off) and apply.
   - Cast **Drain III** (goes on recast), then press **Drain III** again while Drain II is ready.
   - **Pass:** Drain III is cancelled and **Drain II** casts on the same target. Repeat with **Aspir II** → **Aspir**.

10. **SAM #18 & #19 — Meikyo feet hold, low-TP cancel, and `WS = AttackCapped` (combat, SAM):**
    - Fill `utility.Meikyo` (e.g. Sakonji Sune-ate) and `precast.WS.AttackCapped` (or `precast.WS['Tachi: Fudo'].AttackCapped`).
    - Use **Meikyo Shisui**. **Pass:** `utility.Meikyo` feet stay equipped across engaged/WS swaps while Meikyo is up.
    - *(Optional)* Turn on **Cancel Meikyo Shisui after a weapon skill when TP drops below 1000** (`meikyo_cancel_low_tp`, starts off); fire a WS that leaves TP < 1000 and confirm Meikyo cancels.
    - Switch to `//gs c ps mode ws AttackCapped` and fire a WS. **Pass:** `AttackCapped` gear layers over your base WS set.
