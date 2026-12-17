# Live Checks — Framework 1.2.24 (Batch 3: Review Fix #0 + BLU/BRD/GEO/SMN)

Update the framework to **1.2.24** in Vana'diel Nexus first, then run the checks below.
Checks 1–2 can be done right away from RDM/WAR and Nexus. Checks 3–10 are **play time** when you next play BLU, BRD, GEO, or SMN.

## Quick Checks (RDM/WAR + Nexus)

1. **Update & Settings check (Nexus)**
   - Update the installed framework to `1.2.24` from the Nexus Framework Setup page.
   - Open Settings for BLU, BRD, GEO, and SMN and confirm the new 1.2.24 settings appear with their defaults (`replace_stoneskin`, `crowd_control_timers`, `spellset_macros`, `auto_pianissimo`, `song_timers`, `blaze_hold`, `entrust_self_guard` on, `active_luopan_notice` on, `pet_max_distance` 50, `lag_retry`, `avatar_macros`, `siphon_command`).
   - **Result 2026-12-09: Pass, with I18.** Update part covered (1.2.26 installed). The owner set up the framework for all 22 jobs first (profile backup `FFXI-Backups\someonesmall-profile-before-all-jobs-2026-12-09`; the 11 existing set files and Settings.lua unchanged). Every default matches `managed_data.lua`: BLU Replace Stoneskin and sleep/petrify timers off; BRD song bars, Miracle Cheer, Pianissimo, Troubadour off, Nightingale on; GEO Blaze hold off, Luopan HP 73, distance 50, Block Entrust on yourself on, Luopan notice on, Seidr 0; SMN Zodiac, Siphon shortcut, lag retry off, Enticer 2350/749, hold 3 s. No rows for BLU spellset macros or SMN avatar macros (map settings hidden: I18).
2. **Fencer MaxTP cache check (`#0`, RDM/WAR)**
   - On `RDM/WAR` with a 1H weapon + shield and `overlay.MaxTP` filled, use two weapon skills in a row at ≥ 2550 TP (e.g., `Savage Blade`).
   - Confirm `MaxTP` swaps out `Moonshade Earring` on both weapon skills with no chat errors or hitching.
   - **Result 2026-12-09: Pass.** RDM/WAR in the field, Naegling + Genmei Shield locked. Savage Blade at ~2700 TP: Regal Earring (MaxTP), not Moonshade. At ~2400 TP: Moonshade (below the line, right). At 2827 TP: Regal Earring again. No errors, no hitching.

## Play Time Checks (BLU, BRD, GEO, SMN)

3. **BLU sets & DW (`#53`)**
   - Cast `Feather Tickle` or `Osmosis` and confirm `FastRecast` layers over `MagicAccuracy`.
   - Switch `Casting` to `Accuracy` and cast `Sudden Lunge` or `Frypan` to verify `Stun.Accuracy` layers over `Stun`.
   - Engage with `/NIN`, `/DNC`, or BLU Dual Wield trait set and confirm `engaged.DW` equips alongside `DWTier`.
4. **BLU Stoneskin cancel & CC Timers (`#54`, `#55`)**
   - In Nexus Settings (BLU), turn **on** `replace_stoneskin` and `crowd_control_timers`, then Apply Now.
   - Cast `Stoneskin` (or have Stoneskin active), then cast `Diamondhide` or `Magic Barrier` and confirm leftover Stoneskin drops midcast so the new barrier lands.
   - Cast `Dream Flower` (or `Sheep Song` / `Entomb`) on a mob and confirm a `Timers` countdown bar appears (with `Timers` loaded; if unloaded, no Lua error).
5. **BLU spellset macro switch (`#56`)**
   - In Nexus Settings (BLU), add a `spellset_macros` entry for one AzureSets spellset (book + set), then Apply Now.
   - Press your G13 key bound to `azuresets.load` for that spellset and confirm the spellset loads and switches to the mapped macro book and set ~1 s later.
6. **BRD SIRD mode & BattleMode weapons (`#57`)**
   - Cycle `SIRD` to `On` and sing a song; confirm `midcast.SIRD` layers over your song set.
   - While engaged with `BattleMode = PreserveTP` (default), sing a song and confirm your `main`/`sub` stay equipped (TP kept) while your instrument (`range`) still equips. Switch `BattleMode` to `Normal`, sing again, and confirm song-duration weapons swap in.
7. **BRD Auto-Pianissimo & Song Timers (`#58`, `#59`)**
   - In Nexus Settings (BRD), turn **on** `auto_pianissimo` and `song_timers`, then Apply Now.
   - Target a party member (not `<me>`) with Pianissimo down and cast a buff song (e.g. `Mage's Ballad III`); confirm it cancels, uses `Pianissimo`, and re-sings on that party member. Repeat while Pianissimo is on recast and confirm the song goes through normally without cancelling.
   - Sing with `Gjallarhorn`/`Marsyas` and `Troubadour` (and optionally `Soul Voice`/`Marcato`) and confirm the `Timers` bar reflects the duration and `[SV]`/`[Marcato]` tags.
8. **GEO Indi idle, Blaze hold, Entrust guard, Luopan notice & DW (`#60`, `#61`, `#62`)**
   - Put up an `Indi-` aura and confirm `idle.Indi` equips (and `idle.Pet.Indi` once a Luopan is out).
   - With `entrust_self_guard` on (default), use `Entrust` and try casting `Indi-Haste` on `<me>`; confirm it cancels with one plain chat warning. Cast a `Geo-` spell while a Luopan is already active and confirm the chat warning prints.
   - Turn **on** `blaze_hold` in Nexus Settings (GEO), use `Blaze of Glory`, and confirm your Blaze of Glory hands stay held until the Luopan spawns. Engage on `/NIN` or `/DNC` to verify `engaged.DW`.
9. **SMN Nirvana AM3, Astral Flow & Lag Retry (`#63`, `#64`)**
   - With Nirvana Aftermath Lv.3 up, use a physical Blood Pact: Rage and confirm `Physical > AM3` layers on `pet_midcast`; use an Astral Flow pact (e.g. `Inferno`) and confirm `Rage > AstralFlow` layers.
   - In Nexus Settings (SMN), turn **on** `lag_retry`, Apply Now, and use a Blood Pact; confirm `pet_midcast` gear stays cleanly applied without errors.
10. **SMN Avatar macros & manual `ps siphon` (`#65`)**
    - In Nexus Settings (SMN), add an `avatar_macros` entry (e.g. `Ifrit`) and turn **on** `siphon_command`, then Apply Now.
    - Summon that avatar and confirm `/macro book` + `/macro set` switches.
    - Run `gs c ps siphon` (or press a hotkey/G13 key bound to `ps.siphon`) and confirm it summons the spirit matching current weather/day element, uses `Elemental Siphon`, and releases it.
