# Packaged GearSwap framework engineering plan

Reviewed target [GearSwap framework specification](GEARSWAP-FRAMEWORK-SPEC.md), approved 2026-11-08. Worktree `next/gearswap` at `73f135e`. Use the approved framework contract from `next/app` at `b03f845`, particularly §§2–5 and §§7–9. The app lane owns the contract, installer, packaging, isolated Python worker integration, writer and merge preview. This plan covers the Lua lane, its shared fixtures, and the handoff points.

## Scope and binding decisions

- **Slice 1** proves one RDM Cure family from native callbacks through the shared reader, two staged comparisons and one eligible applied slot edit. Jason's app and Windower checks gate the move to Phase 2.
- **Phase 2 Must** adds complete native RUN, SCH, RDM and BLU routes. **Should** adds opt-in controls. **Later** holds macro books, lockstyle and GearInfo. No contract amendments are requested.
- Jason approved separate bootstrap and lifecycle files during the engineering review. The alternative combined these two files to save one file. The selected split keeps the identity retry and cleanup logic independent of Windower and reusable across all four jobs. Both shapes have the same player behavior and app interface. The estimated Slice 1 footprint is 19 files, including fixtures and tests. There are no new services or dependencies.
- The implementation sequence is core and RDM → contract fixture and app readback → joint disposable test → Phase 2. Claude may build the app in parallel against the agreed shared interface and fixture. Within the Lua lane, widen the jobs against the proven core. Keep the existing worktrees and Claude's sole integration role.

## What already exists

| Evidence | Reuse or boundary |
|---|---|
| `staging/gearswap/PlayerSystem/core/managed_data.lua` at `parse`, `catalog`, `resolve`, `settings`, `hotkeys`, `prepare` | Carry forward the bounded Lua 5.1 reader, typed paths, aliases, inherited provenance, settings validation and copy limits. Extend the fresh public copy with the approved validators and plain-data export. |
| `staging/gearswap/PlayerSystem/core/lifecycle.lua` at `new` and `validate_binding` | Reuse generation invalidation, bounded retries and reverse cleanup. Adapt the staged SMN-only binding and legacy enter/attach phases to the native bootstrap. |
| `staging/gearswap/PlayerSystem/integrations/windows_profile_files.lua` and `core/eligibility.lua` | Adapt checked file reads and item eligibility. The Windows harness establishes path and resource handling offline. Target-runtime ABI and service behavior need in-game verification. |
| `staging/gearswap/managed_worker.py` at `run` | Existing Lupa proof sends canonical records from trusted Lua. The versioned response, alias list and edit targets still need implementation. |
| `staging/gearswap/PlayerSystem/integrations/mote_smn.lua` and `staging/gearswap/check_smn_integration.py` | Existing SMN host proof remains staged. Use its tested lifecycle and ownership invariants as reference. |

## Slice 1 — architecture and files

| Files under `gearswap/` | Responsibility |
|---|---|
| `PlayerSystem/core/bootstrap.lua` | A single maintained entry surface accepting the generated entry's explicit profile ID, character, positive numeric server ID and main job. Wire native callbacks and Windower services. Agree the exact bootstrap invocation with Claude before freezing the generated entry template. |
| `PlayerSystem/core/lifecycle.lua` | Own readiness state, the generation token and cleanup. Check identity and prepare before publishing a candidate. Release resources once, including on a partial failure. |
| `PlayerSystem/core/managed_data.lua`, `windows_profile_files.lua`, `eligibility.lua` | Own literal data and the app projection, checked read-only Windows I/O, and resource-backed item validation respectively. |
| `PlayerSystem/jobs/RDM.lua` and `PlayerSystem/manifest.lua` | RDM supplies the first action routes and registry. The literal manifest lists supported schemas and payload hashes. Claude owns trusted package metadata and verifies the packaged and installed files. |
| `examples/Equipment.lua`, `Settings.lua`, `Hotkeys.lua`, `Sets/RDM.lua` | Schema-1 starter with familiar set paths, empty sets and commented examples. Claude generates the bound `Profile.lua` and job entry at install time. |
| `tests/fixtures/rdm_slice1/{Profile.lua,Equipment.lua,Settings.lua,Hotkeys.lua,Sets/RDM.lua,invalid_sets.lua}` | Shared fictional fixture. Include CRLF, comments, one inherited Cure family, a canonical and alias path, a catalog record referenced by at least two definitions, an augmented record, a bag-constrained record and separate malformed input. Keep malformed input outside the valid profile's required-file lookup. |
| `tests/test_framework_runtime.py`, `tests/test_framework_reader.py` | Isolated LuaJIT host and contract checks using the public module and the public fixture. Keep assertions focused on callback output, bytes and observable behavior. |

```text
Native job entry -> bootstrap -> lifecycle: identity -> checked profile reads
                                 |                   -> trusted reader -> candidate
                                 | unavailable -> bounded retry or clean failure
                                 | mismatch / bad data -> no published candidate
                                 v
                         ready generation -> native callbacks -> RDM path rules
                            |                                  -> equip once per phase
                            + unload / logout / job switch -> invalidate, then release

App worker -> trusted bundled copy of the same reader -> versioned plain data
           -> Sets / Guide comparison -> two staged swaps -> preview one edit
           -> Python writer -> validate / protect / replace / read back
```

### Runtime trace and failure handling

1. A generated entry calls the maintained bootstrap at the checked data root. Validate folder and binding fields, and require `Profile.lua` to agree and permit the job. Compare live name, numeric server and main job. While identity is incomplete, retry at 0.5-second intervals up to 10 seconds with only the readiness observer attached. A definite mismatch stops immediately. Build the candidate locally and publish once after all required files validate. Reload starts a fresh generation from `Settings.lua`.
2. `get_sets` starts that lifecycle. `precast`, `midcast`, `aftercast`, `status_change`, `buff_change`, `sub_job_change`, `self_command` and `file_unload` dispatch from the native host. Equipment callbacks do nothing before readiness. For RDM use `precast.FC`, `midcast.Cure`, a sparse `midcast.Cure.LightDayWeather` overlay, then `idle` or `engaged` according to current status. Apply the overlay once when either verified context is Light. An absent overlay, unavailable context or non-Cure action produces no Cure-specific overlay. Use canonical action identity rather than a localized display label. Normal completion and interruption both restore the current status set. The native action callbacks also carry ranged actions as Phase 2 routes are added. [Windower GearSwap User Script Reference](https://docs.windower.net/addons/gearswap/reference/)
3. Route action, target, buffs, day/weather, subjob and modes in the approved order. Later paths win per slot. Keep source definitions read-only and preserve the native `empty` sentinel in transient equipment. An omitted slot in a resolved definition contributes no equip request from that path. A resolved explicit empty contributes an unequip request. Namespace containers are only path lookups. Only a declared definition or alias contributes gear. Unknown contexts use the applicable declared base and skip the conditional route. Record the applied paths in order for diagnostics.
4. Route `gs c ps status` and `gs c ps help` through the maintained registry. Reserve `gs c ps cycle <mode>` and `gs c ps set <mode> <value>` for supported mode changes. They report changes in chat. Reject malformed or inapplicable commands without changing state. Typed input and configured bindings resolve to the same validated command IDs. Foreign namespaces remain available to their owners. No startup, action callback or state event issues a gameplay command.
5. Invalidate callbacks before teardown. Unload, logout, changed main job, lost identity or a failed setup must leave the previous generation unable to equip, publish or run a command. Check active generation again after external steps. Retire readiness work after activation and release every resource acquired by the generation, continuing if a disposer fails. A subjob change updates route context for the same valid main job, with a status refresh when safe. Test that state events do not displace an in-flight action's gear.

### Shared read and write boundary

- The shared reader accepts original bytes under the schema-1 grammar, limits and validation rules. Publish no partial result after a required-file failure. The Lua runtime gets materialized equipment with the native sentinel. The app gets a versioned JSON-safe projection keyed by job and stable definition ID, including typed paths, aliases and canonical targets, five display states with origin, and winning provenance. A neutral offline marker may be used internally to resolve explicit empty. The marker and the alias graph stay out of the DTO. Preserve an absent `augments` field separately from an empty ordered array. Empty collections retain their documented list/map shape in serialization.
- Keep edit targets separate from winning provenance. Report local values and insertion tables from the AST, and catalog field spans where applicable. Use original-byte, 1-based half-open offsets. Inherited sources, aliases and shared consumers remain visible without claiming a local editable span. Anchor the shared response shape and manifest/`Profile.lua` validators to §§2, 3 and 7. Record exact export names, DTO version, fixture changes and examples in the Nova status section before Claude wires production consumers.
- Use the trusted bundled reader in the app worker. Never execute player data. The writer remains in Python. It preflights the complete patched candidate before preview, checks all affected definitions and dependencies, and follows §5 for eligibility, protection, replace, readback and conditional rollback. Install provenance and exact inventory identity are app gates. Stage two changes in memory, then apply one local slot edit. Other supported writer branches get their own app checks.
- The disposable real profile must be created through the eligible app flow for the write demo. Check GearSwap's automatic entry winner and leave existing entries intact. If the real test would conflict with an incumbent, use a separately authorized disposable test environment and record the observed winner. The private walkthrough needs two eligible owned replacements, including a confirmed augmented copy, and a case showing conditional and unsupported lines. Inventory evidence selects those pieces at test time.

## Test review and release gates

Baseline measured in this worktree using `py -3 -m pytest -q -rs -p no:cacheprovider` with a Nova-only `--basetemp`, `TEMP`, `TMP` and `VN_DATA_DIR`. `test_managed_gearswap.py`, `test_gearswap_lifecycle.py` and `test_gearswap_profile_files.py` produced **169 passed, 0 failed, 0 skipped**. The staged code is the baseline. The public framework tests below are planned.

```text
CODE PATH                                           PLAYER FLOW
Reader -> parse/resolve -> canonical data            [E2E] Open the real Cure set in Nexus
  staged: grammar, aliases, bounds, provenance         -> stage two swaps / inspect tally / undo
  gap: public DTO, strict roots, original byte spans     -> preview one edit / apply / reload / read back
Bootstrap -> wait / mismatch / ready / teardown     [LIVE] Load RDM -> normal Cure -> Light overlay
  staged: identity, stale timer, checked reads           -> interrupted Cure -> idle or engaged
  gap: native host, action traces, malformed load        -> reload -> change jobs -> return to RDM
Phase 2 job modules -> explicit route/command       [LIVE] Four jobs load, reload, switch and display sets
  gap: each family, mode and edge at the host seam       -> optional controls enable and clean up
```

| Layer and owner | Protects | Rejects | Coverage limit |
|---|---|---|---|
| Nova reader, `test_framework_reader.py` | Exact DTO shape, alias target, all slot states with origin, augment field presence and byte spans through BOM, CRLF and multibyte comments. Strict Profile and manifest roots. | Serializing aliases as a graph, integer/string path collision, inherited slot sold as local, off-by-one patch target, executable or malformed data accepted, over-limit result published. | Fictional sources prove the shared reader only. |
| Nova runtime, `test_framework_runtime.py` | Pending, ready, failed and stopped states; one readiness publication; current generation only; checked file reads and eligibility. | Immediate swap before identity, timeout beyond the bound, mismatched job/server, reparse escape, partial setup leaking resources or stale teardown clearing a newer session. | A stubbed native host does not prove Windower ABI, live identity or discovery. |
| Nova runtime, same test file | Cure traces for normal, either Light condition, both, missing overlay, non-Cure, and interruption; sentinel and source isolation; status and subjob refresh. | Duplicate overlays, midcast gear on the wrong action, stale aftercast, omitted slot unequipped, source gear mutated or gameplay command emitted by a reaction. | Fixture proves chosen paths and equip requests. Live GearSwap matching remains separate. |
| Nova Phase 2, table-driven Lua host tests | RUN rune selection and enmity/Embolden, SCH Light/Dark/no-Arts dispatch, both RDM enspell tiers, BLU overlap and Chain Affinity/Efflux precedence, and settings reset on reload. | Hidden action dispatch, wrong stratagem, unmatched family, mode overriding an unrelated route, overlapping overlays erasing unrelated slots. | Game resources and current job eligibility get spot-checked in game. |
| Nova Should, ownership tests | Public default installs no controls. On opt-in, reloading and job changes preserve unrelated binds, aliases, HUD and weapon state. | Unsafe ownership probe, duplicate binds or teardown removing a third-party replacement. | Simulated control ledger does not prove native queued command behavior. |
| Claude app, shared fictional fixture | Same reader output, two staged swaps and undo, exact physical copy allocation, conditional and unknown stat display, affected-set preview and one verified edit. | Different copy substituted, shared consumer lost, wrong byte touched, stale dependency overwritten, malformed or ambiguous file auto-written, rollback clobbering a later edit. | App tests do not prove GearSwap selected the same in-game copy. |
| Jason, disposable profile on supported Windower | Numeric server value and entry winner, native load/reload/switch, actual Cure casts and recovery, two app swaps and one edit; Phase 2 repeats acceptance for each job and enabled controls separately. | Host mismatch, stale gear, wrong bag copy, runtime/app divergence or loss of prior entry. | Separate live gate. Record observed actions, swap/readback and any unresolved runtime limitation. |

Use the same test runner for new Lua-lane coverage with `gearswap/tests/` as the test target and a fresh Nova-only `--basetemp`. Retain existing staged tests. Claude runs app integration and the full suite with exact counts. A failure during the real trial stops expansion. Return through the approved manual entry rollback, or use the writer's §5 conditional backup restoration for an app edit. Nova's plan does not schedule a live install.

## Phase 2 — job and control sequencing

| Job | Routes and modes to implement after the slice gate | Checks before handoff |
|---|---|---|
| RUN | Declared enmity precast or midcast where applicable, plus Embolden as a buff overlay. Provide Tank/Damage and spell interruption modes, and ordinary idle, engaged and WS routes. Proposed command IDs `run.rune.use`, `run.rune.select`, `run.rune.apply` map to `gs c ps rune use <element>`, `select <element>`, and `apply`. Normalize and validate the eight elements. With none selected, `apply` explains how to select one. | Confirm named rune and selected rune each request exactly one action. Selection alone updates the mode. Keep auto-renew private and deferred. |
| SCH | Route spell/Arts/Addendum and active stratagem overlays. Keep Regen Duration/Potency and magic burst controls. `gs c ps scholar <shortcut>` dispatches one action for `light`, `dark`, `cost`, `speed`, `aoe`, `power`, `duration`, `accuracy`, `enmity`, `skillchain` or `addendum` according to current Arts. | Validate supported Arts/action and applicable recast or charge data before dispatch. Provide a clear reason for inapplicable shortcuts. Never silently switch Arts as part of a stratagem request. |
| RDM | Widen from Cure to both enspell tiers, enhancing families, other-target Composure, enfeebling skill/potency/accuracy/duration, resistant and burst casting, and ordinary melee/WS routes. Keep `Settings.lua` defaults for mode selection. | Test both tiers with explicit action identities. Match a specific family before generic enhancing. Use the selected accuracy override intentionally and preserve separate enfeebling and casting state. |
| BLU | Preserve physical STR/DEX/VIT/AGI and accuracy families, magical Damage/Accuracy and specialized elemental/utility routes. Use declared Chain Affinity and Efflux overlays for qualifying actions, in that order, and audit Burst Affinity, Diffusion and matching day/weather. | Review spell list spellings and overlaps against trusted game resources. Test both active physical buffs together. A later sparse overlay must preserve unrelated elemental, mode or buff slots. |

For each job, record the route map and collision precedence beside the job logic, including supported values and defaults. The documented defaults are Normal for general gear modes, RDM Enfeebling Potency, SCH Regen Duration, BLU magical Damage and an unset RUN rune. Optional toggles start off. Compare the observed legacy route behavior to the approved outcomes before adding a family. Treat command-triggered sequences, announcements and addon calls as separate carry-forward decisions. The slice does not require those behaviors.

**Should controls.** Add a profile opt-in with no default binds, a separate optional G13 mapping sidecar, and shared `Hotkeys.lua` entries with job overrides. The sidecar should use literal validated command records. Keep the existing Logitech M-button switching path for the private setup. M1 and M2 select job-specific actions. M3 holds common mode, item and utility controls. Review specific assignments, layout and HUD, weapon lock and defense interactions with Jason before that module is implemented. Keep a single owner for each acquired control and refuse an unsafe bind when native ownership cannot be established. With the module absent or disabled, core swaps and chat commands work as usual.

## Code quality and performance review

- Share the reader and lifecycle behavior by selectively adapting the staged code. Keep one owner for the public session, job rules in the job file, and serialized app data separate from native state. Do not extract shared job rules from look-alike routes until two actual jobs need the same behavior. The fresh public copies add code in this cycle because the staged SMN path and tests remain intact.
- Resolve once per load or explicit reload. The action path uses ready-generation state, one ordered path list and a slot-level transient result. It performs no disk read, full inventory scan, set graph traversal or broad event polling. Limit each result to the 16 canonical slots. Keep schema-1 resource bounds and the 100,000 copied-value/table budget. Report measured startup and callback time only from an implementation run.
- Check profile-path containment and file errors at load, validate user and live identity separately, and keep AST write targets separate from displayed origin. Missing optional gear is a missing request. Invalid required profile data is a visible setup failure. Protect cleanup and the write path against partial failure and intervening changes at their respective ownership boundaries.

## Implementation tasks and boundaries

1. **Nova, Slice 1 foundation.** Port the public reader, strict validators, lifecycle, native bootstrap and checked reader/eligibility. Publish the agreed DTO and fictional fixture contract before Claude binds the app consumer. Build the RDM Cure routes and examples. Estimate 2–3 focused implementation sessions, then re-estimate after the first public host run.
2. **Nova and Claude, Slice 1 integration.** Verify native harness and app worker against the same fixture. Claude owns comparison and writer. Prepare the disposable walkthrough and hand off to Jason for live acceptance. Nova reviews span rules and observes readback. One coordinated integration checkpoint, with no additional worktree.
3. **Nova, Phase 2 Must.** Widen RDM and add RUN, SCH and BLU using the established job boundary. Run the table-driven route suite and give Claude set coverage and fixture changes for integration. Estimate one implementation pass and one verification pass per job. Jason checks each job on the supported runtime.
4. **Nova, Phase 2 Should.** After separate controls decisions, implement and verify the optional controls if time permits. Keep controls independently removable so Must acceptance can proceed. Claude alone runs the merge preview, full suite and release packaging under Jason's gates.

**Outside this plan.** Public action-starting automation, private rune renewal, personal control maps and detailed G13 layout, macro books, lockstyle and GearInfo, other jobs, the private SMN adapter, edits to the Python app and app tests, and live installation. Existing release and commit gates apply.

## Decision ledger

- **D1 accepted** — Jason confirmed separate bootstrap and lifecycle files after comparing the smaller combined arrangement. Feature scope stayed as approved.
- RDM Cure was delegated to Nova and accepted as part of the approved spec. The fixture uses a sparse Light day/weather overlay and leaves physical gear selection for the private test.
- The plan uses the already approved behavior for acceptance coverage. Detailed optional controls are a separate design gate. Native identity, ABI, entry discovery and live behavior are verification gates.

### Scope evidence

REALITY: premise-table pass Approved scope and priority are in the spec. Target-runtime assumptions are explicit live gates. docs/GEARSWAP-FRAMEWORK-SPEC.md:11

REALITY: already-done pass Local baseline has staged reader and SMN proof. The public tree is new. staging/gearswap/README.md:1

REALITY: surface-check pass Native callbacks checked against the upstream reference. `gs c ps` is a proposed implementation surface. docs/GEARSWAP-FRAMEWORK-PLAN.md:49

REALITY: binding-decisions pass Separate lifecycle approved and feature scope accepted. docs/GEARSWAP-FRAMEWORK-PLAN.md:5

REALITY: numbers pass Slice file count is estimated. The baseline test count is measured. docs/GEARSWAP-FRAMEWORK-PLAN.md:66

REALITY: deferred-asks pass Private automation, detailed G13 decisions and Later integrations have explicit boundaries. docs/GEARSWAP-FRAMEWORK-SPEC.md:25

REALITY: pr-count pass One coordinated integration checkpoint under Claude. The plan schedules no additional worktree or PR. docs/GEARSWAP-FRAMEWORK-PLAN.md:111

REALITY: prior-art pass Adopt native callback semantics and adapt the staged reader. Keep the staged adapter separate. docs/GEARSWAP-FRAMEWORK-PLAN.md:12

REALITY: contract-assumptions pass Bootstrap invocation and DTO shape are handoff checkpoints. The contract controls compatibility. docs/GEARSWAP-FRAMEWORK-PLAN.md:57

REALITY: dependency-fallback pass Nova can run the Lua fixture and callback tests ahead of the app. Phase 2 waits for the joint acceptance. docs/GEARSWAP-FRAMEWORK-PLAN.md:111

REALITY: obligation-tiers pass Must, Should and Later are carried forward with the separate controls gate. docs/GEARSWAP-FRAMEWORK-SPEC.md:25

## GSTACK REVIEW REPORT

| Review | Trigger | Why | Runs | Status | Findings |
|---|---|---|---:|---|---|
| Eng Review | `/plan-eng-review` | Scope, architecture, code quality, tests and performance | 1 | Local plan saved | Separate lifecycle approved. Reader DTO, native host and cross-lane acceptance checks are explicit implementation work. |
| Outside Review | `/spec` and `/plan-eng-review` | Independent quality and engineering challenge | 0 | Unavailable in this run | Reviewed locally in the current Codex session. |

**OUTSIDE COVERAGE:** The Codex outside-review route requires a separate host, and the Claude Plan-agent fallback is unavailable here. The spec and engineering plan were reviewed locally. Shared gstack logging and auxiliary artifacts are outside the authorized paths.

**VERDICT:** Engineering review recorded. Slice 1 is specified for implementation, with a joint fixture checkpoint and separate live acceptance before expansion.

NO UNRESOLVED DECISIONS
