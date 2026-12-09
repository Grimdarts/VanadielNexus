# Framework 1.2.24 Progress — Batch 3 (Review Fix + BLU/BRD/GEO/SMN)

Started from `vesper/next` after fast-forward merge of `next/app` (`3d6a583`).
Approved items from `VESPER-20261208-02` (Batch 3: BLU #53-#56; BRD #57-#59; GEO #60-#62; SMN #63-#65) plus 1.2.23 review fix #0.

## 0. Review Fix (`core/tier1.lua`)
- [x] #0: Cache `lookup_item` rows by lowercase name (including misses) inside `M.new` so `state.max_tp` does not scan `res.items` twice per weapon skill (`d5b7d52`)

## 1. BLU (`jobs/BLU.lua`)
- [x] #53: Wire `FastRecast` (Feather Tickle, Reaving Wind, Osmosis), secondary Physical/Magical stat sets, new `Stun.Accuracy` set, and `engaged.DW` alongside `DWTier` (`caee652`)
- [x] #54: Drop leftover Stoneskin during own `Diamondhide` or `Magic Barrier` cast via `routing.buff_cancel` (`replace_stoneskin`, off) (`caee652`)
- [x] #55: `Timers` addon countdown bars for Dream Flower, Soporific, Sheep Song, Yawn, and Entomb (`crowd_control_timers`, off) (`caee652`)
- [x] #56: Switch macro book/set when loading a spellset via `spellset_macros` using existing `/macro book` path (off unless mapped) (`caee652`)

## 2. BRD (`jobs/BRD.lua`)
- [x] #57: `SIRD` mode laying `midcast.SIRD` over songs, and `BattleMode` (`PreserveTP` vs `Normal`) deciding whether song-duration weapons may swap in while engaged (`e570470`)
- [x] #58: Auto-Pianissimo via `precast_intercept` when casting a buff song on a party member while Pianissimo is down (new setting, off; skip if on recast or amnesic) (`e570470`)
- [x] #59: Song `Timers` addon countdown bars counting Troubadour, Soul Voice, Marcato, and instrument duration bonus (`song_timers`, off) (`e570470`)

## 3. GEO (`jobs/GEO.lua`)
- [x] #60: `idle.Indi`, `idle.Pet.Indi`, Bagua Mitaines hold until Blaze of Glory Luopan appears (`blaze_hold`), and `LockedEnfeebles` fallback when a locked head blocks cloak swap (`85c2a47`)
- [x] #61: Cancel self-targeted `Entrust` (`entrust_self_guard`, on) with one plain chat line, and warn when Luopan is already out or farther than `pet_max_distance` (`active_luopan_notice`) (`85c2a47`)
- [x] #62: Base `engaged.DW` set for `/NIN` and `/DNC` (`85c2a47`)

## 4. SMN (`jobs/SMN.lua`)
- [x] #63: Layer `Physical > AM3` on physical pacts while Nirvana Aftermath Lv.3 is up, and `Rage > AstralFlow` on Astral Flow pacts (`9ee3d90`)
- [x] #64: Re-apply pet midcast set once ~0.5 s later when `lag_retry` is on and the pact is still pending (off) (`9ee3d90`)
- [x] #65: `avatar_macros` macro page switching on avatar summon (off), and manual `ps siphon` command to summon matching spirit, use Elemental Siphon, and release it (off) (`9ee3d90`)

## Contract, Version Bump & Final Checks
- [x] Add `1.2.24 additions (approved in VESPER-20261208-02)` to `docs/GEARSWAP-FRAMEWORK-CONTRACT.md`
- [x] Bump `manifest.lua` to `1.2.24` with updated SHA-256 hashes, update `vanadiel_nexus/core/framework_install.py` (`TRUSTED_MANIFESTS` / `PRIOR_MANIFESTS`), update version-pinned tests
- [x] Full pytest suites passing (`gearswap/tests`: 458 passed; `tests`: 2992 passed, 1 skipped, 0 failed)
- [x] Write `docs/LIVE-CHECKS-1.2.24-BATCH-3.md` and `RETURN-TO-CLAUDE` handoff, retain in Hindsight
