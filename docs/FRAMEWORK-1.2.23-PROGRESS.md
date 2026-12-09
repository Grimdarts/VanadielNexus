# Framework 1.2.23 Progress — Batch 2 (All-Jobs + RDM/SCH/BLM/WHM)

Started from `vesper/next` after fast-forward merge of `next/app` (`9606e2a`).
Approved items from `VESPER-20261208-02` (Batch 2: All jobs #1-#4, #6; RDM #42-#44; BLM #45-#47; WHM #48-#50; SCH #52).

## 1. RDM (`jobs/RDM.lua`)
- [x] #42: Quick Magic precast (`precast.FC.QuickMagic`) on non-timed utility spells (Raise, -na, Dispel), never on Magic Bursts (setting) (`d4087a8`)
- [x] #43: Self-cast `Phalanx II` becomes `Phalanx` (action setting, off by default) (`d4087a8`)
- [x] #44: Enfeebling duration bars through the `Timers` addon (Sleep, Bind, Break, Gravity, counting Saboteur and Composure) (action setting, off by default) (`d4087a8`)

## 2. SCH (`jobs/SCH.lua`)
- [x] #52: `idle.Sublimation` lays over `Idle = Refresh` as well as `Normal`, never over `Defensive` (`SCH.lua:324`) (`9b4c0c6`)

## 3. All Jobs (`core/`, `modules/`)
- [x] #1: Smart weather/distance belt (`Hachirin-no-Obi` vs `Orpheus's Sash`) extended to Blue Magic nukes, Drain/Aspir/Absorb, Banish/Holy, and RUN Lunge/Swipe (`b332e78`)
- [x] #2: `Warcry`, `Fencer`, and `Sekkanoki` count toward the Moonshade TP cap (`MaxTP` set) (`b332e78`)
- [x] #3: Built-in buff-haste fallback for `DWTier = Auto` when neither GearInfo nor HasteInfo is running (Haste, March, Embrava, Mighty Guard) (`b332e78`)
- [x] #4: `overlay.Fotia` sparse set laid onto physical weapon skills (`b332e78`)
- [x] #6: `ps unpack <item>` opens one ammo pouch, quiver, or toolbag when pressed (hotkey/G13 only, setting, off by default) (`b332e78`)

## 4. BLM (`jobs/BLM.lua`)
- [x] #45: Finish `DeathMode`: idle uses `idle.Death` while `DeathMode` is `Single` or `Lock`, and `Single` resets to `Off` after Death (`ffc05e5`)
- [x] #46: `buff.Mana Wall` held across precast, Cure, Stoneskin, Aquaveil, and Enhancing, plus optional `mana_wall_hold` setting (`ffc05e5`)
- [x] #47: Low-MP `Seidr` body threshold (like SCH and GEO) and optional Quick Magic on non-burst utility casts (`ffc05e5`)

## 5. WHM (`jobs/WHM.lua`)
- [x] #48: Quick Magic (`precast.FC.QuickStatusRemoval`) on `-na` spells, skipped on `Erase` and while `Divine Caress` is up (`58defb7`)
- [x] #49: `CureMode = Melee` keeps weapons locked while idle, plus new `engaged.DW` set (`58defb7`)
- [x] #50: Anti-blink `Paralyna` setting (no gear swap while paralyzed) and minimum-HP `Devotion` guard setting (`58defb7`)

## Contract, Version Bump & Final Checks
- [x] Add `1.2.23 additions (approved in VESPER-20261208-02)` to `docs/GEARSWAP-FRAMEWORK-CONTRACT.md`
- [x] Bump `manifest.lua` to `1.2.23` with updated SHA-256 hashes, update `vanadiel_nexus/core/framework_install.py` (`TRUSTED_MANIFESTS` / `PRIOR_MANIFESTS`), update version-pinned tests
- [x] Full pytest suites passing (`gearswap/tests`: 446 passed; `tests`: 2992 passed, 1 skipped, 0 failed)
- [x] Write `docs/LIVE-CHECKS-1.2.23-BATCH-2.md` and `RETURN-TO-CLAUDE` handoff, retain in Hindsight
