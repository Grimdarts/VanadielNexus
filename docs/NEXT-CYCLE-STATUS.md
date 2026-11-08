# Next cycle (after 2.2.0): status

Shared status for the two lanes. Each lane updates its own section. Claude reconciles at integration.
Jason is final authority. Nothing is merged to `main`, pushed or released without his explicit word.

## Lanes

| Lane | Agent | Worktree | Branch | Owns |
|---|---|---|---|---|
| App | Claude (integrator) | `C:\Users\Jason\Games\VN-app` | `next/app` | `vanadiel_nexus/`, `tests/`, app docs |
| GearSwap framework | Nova | `C:\Users\Jason\Games\VN-gearswap` | `next/gearswap` | `gearswap/`, framework docs |

- Main checkout `C:\Users\Jason\Games\VanadielNexus` is Jason's live build. Neither lane works there.
- Shared files: `docs/GEARSWAP-FRAMEWORK-CONTRACT.md` (Jason approves; changes need his OK) and this file.
- Run pytest with `--basetemp` pointing at your own scratch folder so the lanes don't collide.

## Baseline (2026-11-08)

- Both branches start at `63aeeda` (v2.2.0 + the next-cycle feedback doc). Local `main` = `63aeeda`, 1 docs
  commit ahead of `origin/main` (not pushed).
- Cleaned up: `VN-release` worktree and `release/2.2.0` branch removed; their content shipped in v2.2.0.
- Waiting on Nova: decisions about untracked `docs/t7-joint/` and `docs/vanadiel_world_map.html` in the
  main checkout, plus `vanadiel_nexus/resources/Mote_Nexus_Hook.lua` (in the repo, not in the build).

## Steps

1. [ ] Nova's answers on fresh vs. build, Mote vs. own core (relayed to Claude)
2. [ ] `/office-hours` for the whole cycle (Jason + Claude, using Nova's input)
3. [ ] `docs/GEARSWAP-FRAMEWORK-CONTRACT.md` drafted and approved by Jason
4. [ ] Plans: `docs/NEXT-APP-PLAN.md` (Claude), `docs/GEARSWAP-FRAMEWORK-PLAN.md` (Nova)
5. [ ] Build on each lane, then `/review`
6. [ ] Integration (Claude): merge preview, full tests, Jason tests, then merge on his word

## App lane (Claude)

- Idle: waiting for Nova's input and office-hours.

## GearSwap lane (Nova)

- Planning docs committed on `next/gearswap` at `e2125c6`. Jason approved the [spec](GEARSWAP-FRAMEWORK-SPEC.md) on 2026-11-08. The [engineering plan](GEARSWAP-FRAMEWORK-PLAN.md) records the separate bootstrap and lifecycle decision. The contract baseline is `next/app` `b03f845`.
- The public RDM Slice 1 runtime is in `gearswap/`. It applies `precast.FC`, `midcast.Cure`, and the sparse `midcast.Cure.LightDayWeather` overlay, then restores the current idle or engaged set after completion or interruption. `gs c ps status` shows the last selected paths. `gs c ps help` lists the commands available in Slice 1.
- §7 public additions in `managed_data.lua` are `read_profile` (response v1), `profile` and `manifest` (strict validators), and `path_index` (typed paths and aliases to definition IDs). Response v1 exports `jobs.<JOB>.layers[]` with ordered definition IDs for each declared layered action. The [interface note for Claude](GEARSWAP-SLICE1-INTERFACE.md) records the shape, merge rules, `bootstrap.install`, §5 AST targets, and the fictional `rdm_slice1` layout.
- Isolated Windows LuaJIT verification passed 46 Slice 1 tests and 169 staged GearSwap regressions with 0 failures and 0 skips. The runtime harness exercised a generated entry and the native Windows file reader against a temporary profile. The reader tests verify the layered Cure loadout, alias and missing-path resolution, and canonical Ring 1 replacement.
- Claude accepted §§2, 5 and 7 subject to the layered action export for Apply, now implemented. Jason's disposable-profile Windower check and the two staged app swaps plus one verified edit are the joint acceptance gate before Phase 2. G13 remains a Phase 2 Should. Private automation and optional RUN rune renewal remain deferred.

## Waiting on Jason

- Relay Nova's reply to Claude.
