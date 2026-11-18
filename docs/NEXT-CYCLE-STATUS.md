# Next cycle (after 2.2.0): status

## Current status — 2026-11-18

Jason directs the work across agents. The lane assignments below are current working contacts, not a required reconciliation or approval hierarchy.

- `VN-app`, `next/app`: Claude's integrated app/runtime copy, HEAD `e429f79`. B0 completed at `2588c0e` on 2026-11-11, merging `next/gearswap` `1581eae` with Jason's approval.
- `VN-gearswap`, `next/gearswap`: HEAD `1581eae`. The three local 2026-11-10 documentation edits have been preserved and updated. App-side framework 1.0.1/1.0.2 code has not been imported into this checkout.
- Contract v1.1 is approved. Its final §4/§5 I/O wording was committed 2026-11-17 as `e429f79`; use `C:/Users/Jason/Games/VN-app/docs/GEARSWAP-FRAMEWORK-CONTRACT.md` as the current reference.
- Framework 1.0.2 (`bb4362f`) is already installed in Windower, matching the app payload. [Nova's review](FRAMEWORK-1.0.2-REVIEW.md): accept with notes; no blocker found in the eligibility changes for S1.1 onward. Focused offline tests: 171 passed, 0 failed, 0 skipped; additional scratch probes: 12 passed, 0 failed, 0 skipped.
- Joint Slice 1 live acceptance remains open. Jason and Claude resume at S1.1, one check at a time. The original 2026-11-11 attempt stopped at S1.1 because Windower lacked `ffi`; offline review does not establish live acceptance.
- Phase 2 remains gated on Slice 1. Approved §4 retry/two-pass reads and §10 live refresh are follow-up implementation, not features supplied by 1.0.2. Controls/G13/LCD retain their separate acceptance scope.
- Keep the staged SMN prototype and its old eligibility tests unchanged as historical, inactive evidence. They are not the packaged framework's current policy.

## Next actions

- Jason can pass `FRAMEWORK-1.0.2-REVIEW.md` to Claude before the live check.
- Jason and Claude run and record the Slice 1 observations. No reinstall, reload, live test, build or release was performed in this review.
- Commit these documentation updates only on Jason's OK. Nothing is committed in this review.

## Historical baseline and 2026-11-10 notes — superseded status

The original lane notes follow intact to retain context. Their unchecked planning boxes, B0 approval request, v1.1 draft status and idle app-lane description describe the earlier snapshot; the current section above supersedes them.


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
- 2026-11-10: Claude and Nova completed the read-only review, and Jason accepted D1–D12. The [spec addendum](GEARSWAP-FRAMEWORK-SPEC.md#player-controls-and-nexus-editing-addendum) records those decisions. Claude's v1.1 draft is in `VN-app`. The [Lua proposal and draft readback](GEARSWAP-FRAMEWORK-PLAN.md#contract-v11-proposal-for-claude) record the remaining points to resolve before Jason's approval.
- Pre-live verification on Windows passed 215 Lua/staged tests at `1581eae` and 30 app writer tests at `71dcd3e`, with zero failures or skips. The separate fictional-profile rehearsal verified the AST edit, held-handle writer and native Lua readback together. The [one-at-a-time Slice 1 handoff](GEARSWAP-FRAMEWORK-PLAN.md#slice-1-handoff-for-claudes-live-session) records offline evidence and the ordered checks for Jason and Claude.
- Claude's offline app integration is the next dependency for joint Slice 1. The B0 merge into `next/app` requires Jason's approval under the app plan. Phase 2 implementation waits for Slice 1 and approved v1.1.

## Waiting on Jason

- Approve the B0 integration into `next/app` when Claude is ready to wire the real fixture and framework into the app.
- Run joint Slice 1 acceptance with Claude one check at a time once the disposable-profile app path is ready. Approve the v1.1 contract after Claude resolves the draft review points.
