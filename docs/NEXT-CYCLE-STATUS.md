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

- Planning complete on `next/gearswap` at `73f135e`. [Spec](GEARSWAP-FRAMEWORK-SPEC.md) approved by Jason on 2026-11-08. [Engineering plan](GEARSWAP-FRAMEWORK-PLAN.md) records the separate bootstrap/lifecycle decision. Contract baseline is the approved draft at `next/app` `b03f845`. No contract changes requested.
- Slice 1 is RDM Cure with a declared Light day/weather overlay. Use the same disposable profile for the app's two staged swaps and one verified slot edit. Before Claude wires the consumer, agree the generated entry invocation and publish the exact shared-reader DTO, edit spans and `rdm_slice1` fixture. Those interfaces and fixtures are planned, with no implementation delta yet.
- `gs c ps` is the in-game command prefix. Chat reports mode changes and status on request. Runtime modes restart from `Settings.lua`. G13 stays a Phase 2 Should with a separate opt-in sidecar. Private automation and optional RUN rune renewal are deferred. No app controls editor or live mode feed is required for the slice.
- Staged reader, lifecycle and path baseline in isolated scratch passed 169 tests with 0 failures and 0 skips. Next is Slice 1 implementation, followed by Jason's app and Windower check before Phase 2. Planning docs are uncommitted.

## Waiting on Jason

- Relay Nova's reply to Claude.
