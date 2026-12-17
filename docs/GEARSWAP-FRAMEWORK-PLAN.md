# Packaged GearSwap framework engineering plan

Reviewed target [GearSwap framework specification](GEARSWAP-FRAMEWORK-SPEC.md), approved 2026-11-08 with the later player-controls addendum. Use the approved framework contract v1.1 from `%USERPROFILE%/Games/VN-app/docs/GEARSWAP-FRAMEWORK-CONTRACT.md` at `e429f79`, particularly §§2–5 and §§7–11. The app lane owns the contract, installer, packaging, isolated Python worker integration, writer and merge preview. This plan covers the Lua lane, its shared fixtures, and the handoff points.

The opening sections record the original Slice 1 and Phase 2 plan. The [joint engineering review brief](#joint-engineering-review-brief) covers the follow-up player decisions approved on 2026-11-10 and their now-approved v1.1 contract changes.

**Current status, 2026-11-18.** B0 merged `next/gearswap` `1581eae` into `next/app` at `2588c0e` on 2026-11-11. The app worktree is now at `e429f79`; its approved contract v1.1 includes the §4/§5 I/O wording committed 2026-11-17. Framework 1.0.2 is `bb4362f` and is installed in Windower (installed files independently compared during this review). This lane remains at `1581eae`; it has not imported the app-side runtime fixes. Joint Slice 1 live acceptance, S1.1 onward with the owner and Claude, remains open and still gates Phase 2. [Framework 1.0.2 review](FRAMEWORK-1.0.2-REVIEW.md) records the verdict, coverage and follow-ups. These documentation updates are uncommitted; commit only on the owner's OK.

## Scope and binding decisions

- **Slice 1** proves one RDM Cure family from native callbacks through the shared reader, two staged comparisons and one eligible applied slot edit. The owner's app and Windower checks gate the move to Phase 2.
- **Phase 2 Must** adds complete native RUN, SCH, RDM and BLU routes. **Should** adds opt-in controls. **Later** holds macro books, lockstyle and GearInfo. Contract v1.1 now defines the follow-up behavior; Phase 2 implementation still waits for joint Slice 1 acceptance.
- The owner approved separate bootstrap and lifecycle files during the engineering review. The alternative combined these two files to save one file. The selected split keeps the identity retry and cleanup logic independent of Windower and reusable across all four jobs. Both shapes have the same player behavior and app interface. The estimated Slice 1 footprint is 19 files, including fixtures and tests. There are no new services or dependencies.
- The implementation sequence is core and RDM → contract fixture and app readback → joint disposable test → Phase 2. Claude may build the app in parallel against the agreed shared interface and fixture. Within the Lua lane, widen the jobs against the proven core. Keep the existing worktrees. Claude is the current app integration contact; the owner can assign work across agents directly.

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
| The owner, disposable profile on supported Windower | Numeric server value and entry winner, native load/reload/switch, actual Cure casts and recovery, two app swaps and one edit; Phase 2 repeats acceptance for each job and enabled controls separately. | Host mismatch, stale gear, wrong bag copy, runtime/app divergence or loss of prior entry. | Separate live gate. Record observed actions, swap/readback and any unresolved runtime limitation. |

Use the same test runner for new Lua-lane coverage with `gearswap/tests/` as the test target and a fresh Nova-only `--basetemp`. Retain existing staged tests. Claude runs app integration and the full suite with exact counts. A failure during the real trial stops expansion. Return through the approved manual entry rollback, or use the writer's §5 conditional backup restoration for an app edit. Nova's plan does not schedule a live install.

## Phase 2 — job and control sequencing

| Job | Routes and modes to implement after the slice gate | Checks before handoff |
|---|---|---|
| RUN | Declared enmity precast or midcast where applicable, plus Embolden as a buff overlay. Provide Tank/Damage and spell interruption modes, and ordinary idle, engaged and WS routes. Proposed command IDs `run.rune.use`, `run.rune.select`, `run.rune.apply` map to `gs c ps rune use <element>`, `select <element>`, and `apply`. Normalize and validate the eight elements. With none selected, `apply` explains how to select one. | Confirm named rune and selected rune each request exactly one action. Selection alone updates the mode. Keep auto-renew private and deferred. |
| SCH | Route spell/Arts/Addendum and active stratagem overlays. Keep Regen Duration/Potency and magic burst controls. `gs c ps scholar <shortcut>` dispatches one action for `light`, `dark`, `cost`, `speed`, `aoe`, `power`, `duration`, `accuracy`, `enmity`, `skillchain` or `addendum` according to current Arts. | Validate supported Arts/action and applicable recast or charge data before dispatch. Provide a clear reason for inapplicable shortcuts. Never silently switch Arts as part of a stratagem request. |
| RDM | Widen from Cure to both enspell tiers, enhancing families, other-target Composure, enfeebling skill/potency/accuracy/duration, resistant and burst casting, and ordinary melee/WS routes. Keep `Settings.lua` defaults for mode selection. | Test both tiers with explicit action identities. Match a specific family before generic enhancing. Use the selected accuracy override intentionally and preserve separate enfeebling and casting state. |
| BLU | Preserve physical STR/DEX/VIT/AGI and accuracy families, magical Damage/Accuracy and specialized elemental/utility routes. Use declared Chain Affinity and Efflux overlays for qualifying actions, in that order, and audit Burst Affinity, Diffusion and matching day/weather. | Review spell list spellings and overlaps against trusted game resources. Test both active physical buffs together. A later sparse overlay must preserve unrelated elemental, mode or buff slots. |

For each job, record the route map and collision precedence beside the job logic, including supported values and defaults. The documented defaults are Normal for general gear modes, RDM Enfeebling Potency, SCH Regen Duration, BLU magical Damage and an unset RUN rune. Optional toggles start off. Compare the observed legacy route behavior to the approved outcomes before adding a family. Treat command-triggered sequences, announcements and addon calls as separate carry-forward decisions. The slice does not require those behaviors.

**Should controls.** Add a profile opt-in with no default binds, a separate optional G13 mapping sidecar, and shared `Hotkeys.lua` entries with job overrides. The sidecar should use literal validated command records. Keep the existing Logitech M-button switching path for the private setup. M1 and M2 combine main-job and applicable subjob actions. M3 holds common mode, item and utility controls. The follow-up brief covers layout, HUD, editing, locks and the physical LCD. Keep a single owner for each acquired control and refuse an unsafe bind when native ownership cannot be established. With the module absent or disabled, core swaps and chat commands work as usual.

## Code quality and performance review

- Share the reader and lifecycle behavior by selectively adapting the staged code. Keep one owner for the public session, job rules in the job file, and serialized app data separate from native state. Do not extract shared job rules from look-alike routes until two actual jobs need the same behavior. The fresh public copies add code in this cycle because the staged SMN path and tests remain intact.
- Resolve once per load or explicit reload. The action path uses ready-generation state, one ordered path list and a slot-level transient result. It performs no disk read, full inventory scan, set graph traversal or broad event polling. Limit each result to the 16 canonical slots. Keep schema-1 resource bounds and the 100,000 copied-value/table budget. Report measured startup and callback time only from an implementation run.
- Check profile-path containment and file errors at load, validate user and live identity separately, and keep AST write targets separate from displayed origin. Missing optional gear is a missing request. Invalid required profile data is a visible setup failure. Protect cleanup and the write path against partial failure and intervening changes at their respective ownership boundaries.

## Implementation tasks and boundaries

1. **Nova, Slice 1 foundation.** Port the public reader, strict validators, lifecycle, native bootstrap and checked reader/eligibility. Publish the agreed DTO and fictional fixture contract before Claude binds the app consumer. Build the RDM Cure routes and examples. Estimate 2–3 focused implementation sessions, then re-estimate after the first public host run.
2. **Nova and Claude, Slice 1 integration.** Verify native harness and app worker against the same fixture. Claude owns comparison and writer. Prepare the disposable walkthrough and hand off to the owner for live acceptance. Nova reviews span rules and observes readback. One coordinated integration checkpoint, with no additional worktree.
3. **Nova, Phase 2 Must.** Widen RDM and add RUN, SCH and BLU using the established job boundary. Run the table-driven route suite and give Claude set coverage and fixture changes for integration. Estimate one implementation pass and one verification pass per job. The owner checks each job on the supported runtime.
4. **Nova, Phase 2 Should.** After separate controls decisions, implement and verify the optional controls if time permits. Keep controls independently removable so Must acceptance can proceed. Claude is the current contact for app integration, full-suite verification and release packaging; the owner can assign that work directly.

**Outside the original implementation plan.** Public action-starting automation, private rune renewal, personal control maps, macro books, lockstyle and GearInfo, other jobs, the private SMN adapter, edits to the Python app and app tests, and live installation. Existing release and commit gates apply. The follow-up brief includes public G13 layout review.

## Decision ledger

- **D1 accepted** — the owner confirmed separate bootstrap and lifecycle files after comparing the smaller combined arrangement. Feature scope stayed as approved.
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

## Joint engineering review brief

Claude and Nova completed the read-only review on 2026-11-10. The owner accepted D1–D12. The original review brief is retained below. The [spec addendum](GEARSWAP-FRAMEWORK-SPEC.md#player-controls-and-nexus-editing-addendum) is the player-behavior baseline. The approved contract v1.1 at `next/app` `e429f79` now governs. The brief and proposal below retain the 2026-11-10 review history; they are not pending approval requests. Claude owns the app, writer, installer, packaging and integration. Nova owns the Lua runtime, controls and shared fixtures. The approved contract assigns Nexus applet work to Claude and game telemetry to Nova; these are working contacts the owner can change. The owner approves changes to the contract and separately accepts live behavior.

Start from the local worktrees. In `VN-gearswap`, read the working-copy spec, this brief, lane status and [Slice 1 interface](GEARSWAP-SLICE1-INTERFACE.md). In `VN-app`, read the current framework contract, app plan and relevant implementation. Recheck both worktree heads and status. The spec and brief are local working-copy changes.

For LCD evidence, read `ffxi_smn_g13_applet.py` and `addons/g13_smn_bridge/g13_smn_bridge.lua` under `%USERPROFILE%/Games/Windower4` without changing the installation. Check the vendor's legacy download notice and the installed runtime before assuming players can obtain the LCD prerequisites. [Logitech LCD support](https://support.logi.com/hc/en-in/articles/360023399013-LCD-screen-and-game-specific-applets)

| Review area | Questions to resolve and evidence to return |
|---|---|
| G13 bindings and layout | Define the literal layout schema, action IDs, shared defaults and job/subjob overrides. Specify the impact preview for **All subjobs**, including pre-existing overrides and temporarily unavailable actions. Trace what owns bindings and labels and how both switch to the same revision without losing another addon's bindings. |
| Modes and locks | Specify a slot-level precedence table covering Defense Lock, Weapon Lock, deliberate Weapon Set changes and automatic Idle, Engaged, Casting and Weapon Skill routing. Resolve which weapon slots the lock covers and how common Magic Accuracy interacts with job-specific routes and modes. |
| LCD, telemetry and installation | Inspect the existing SMN applet and bridge as evidence. The applet loads Logitech LCD libraries and the bridge also rewrites G13 aliases. Keep display telemetry separate from bind ownership. Verify supported runtime detection, SDK redistribution, optional installation and cleanup, and behavior without the runtime or with stale telemetry. Confirm source and freshness per LCD field, including SCH charges, RDM buff expiry and BLU spell-derived traits and gifts. Check fit against the existing renderer, identify unavailable fields and specify the separate physical-device checks. |
| Gear set creation | Specify the supported destinations, collision behavior and one-file write boundary. Verify what independence means for catalog references, exact augmented or bag-specific items, inherited values, explicit empty and omitted slots. Show any case that requires a second file or a revised contract. |
| Apply Now | Trace save and readback, activation request, safe point and runtime acknowledgment. Bind it to the exact saved revision and the intended session, profile, character, server, main job and subjob. Cover an in-flight action, job change, late confirmation, conflicting edits and a saved revision that fails activation. Preserve live modes, locks and page selection across a successful refresh unless the review identifies a player-facing decision. Reconcile the approved §5 transaction text with the current app plan's Windows journaled in-place write before extending it. |

### Proposed verification order

1. Review design and feasibility first. Identify a supported Logitech installation and a plausible, read-only feed for each display value. Keep source review, offline simulation and physical-device observations distinct.
2. After contract approval, use a disposable profile for one G13 edit and one gear-set edit across the app and Lua. Exercise wrong-session and stale-revision acknowledgments, cast completion or interruption, editor impact and write recovery. A mock or file readback does not establish live activation.
3. Verify the physical key map, independent LCD navigation, BLU trait cycling and the four jobs' display data on the G13 with the owner's separate authorization. Use the existing RDM Cure Slice 1 acceptance gate separately.

### Claude's review deliverable

Return findings ordered by impact, with file and line evidence and concrete player-visible consequences. For each proposed change, name the contract section, give proposed wording or interface shape, assign an owner, and describe how it fails safely and how it will be verified. Flag priority, scope or behavior decisions that need the owner. Separate blockers from refinements and distinguish source evidence from untested runtime assumptions. Return the review in chat so the owner and Nova can reconcile it before any contract edits or implementation.

## Contract v1.1 proposal for Claude

Historical proposal, 2026-11-10: The owner accepted D1–D12. These requests have since been incorporated into approved contract v1.1. Read `next/app` `e429f79` for final wording, especially the later §4 Lua errno-13 retry rule, §5 native 32/33 handling and §10 ordered apply protocol. The table below preserves the original proposal and must not override that contract. The separate Slice 1 gate still governs implementation.

| Sections | Proposed requirement | Owner |
|---|---|---|
| §§4, 7 | Add a versioned public live-state record carrying the session nonce, profile ID, character, numeric server, main and subjob IDs, and active, pending and last-rejected revisions. Publish complete records with a sequence or equivalent freshness marker. The app correlates only against the intended current session and revision. | Claude owns the UI and wire schema. Nova owns Lua publication. |
| §§4, 5, 7 | Send `gs c ps apply <nonce> <revision>` after successful save and readback. The revision identifies the exact dependency bytes validated at commit, including the saved file. Define one versioned, deterministic encoding with sorted relative input names, length-delimited fields and explicit absence for optional inputs. Hash the same byte buffers Lua parses. Publish pending before waiting for a safe point. Recheck generation and full live identity before activation. | Claude and Nova agree on a shared digest fixture and acknowledgment semantics. |
| §§4, 7 | Prepare a candidate without changing live state. Keep action tracking, mode choices, locks and the in-game M page in the session. Activate in a GearSwap callback when safe or at aftercast before status restore. Refresh current status gear once with the active lock rules. Reject an invalid candidate, digest mismatch or request without a safe point and keep the prior active revision. Invalidate pending work when the session or identity changes and follow the normal lifecycle for the old session. Test cancelled actions that never call aftercast. An active revision acknowledges loaded data and the status equip request where applicable. GearSwap and the game determine which pieces actually equip. | Nova |
| §§4, 5 | Retry Windows sharing and lock violations (32 and 33) on later callbacks under one roughly two-second deadline for the prepare attempt. Keep the handle protections and distinguish contention from a missing file or malformed profile. A busy startup may fail after its bound with a useful diagnostic. A busy refresh retains the active candidate on failure. | Nova owns Lua retry. Claude owns handling a busy destination or dependency on the app side. |
| §5 | Serialize writers and hold checked destination and dependency handles from recheck through commit and verification. Back up the preimage, journal the transaction, write and flush in place through the held destination handle, and verify bytes and resolved data before releasing the handles. Restore through the held handle on failure. Keep the journal when restoration cannot be verified. Recovery checks the current bytes again before any requested restore. | Claude |
| §§4, 7, 8 | Select the mode variant after the action base and before overlays. Resolve per-slot precedence as native disable, Weapon Lock, Defense Lock, action route, then status route. A deliberate Weapon Set change can bypass the framework's Weapon Lock for that request and leaves the lock enabled. Apply D4 ammo coverage and D5 sparse Defense Lock. Keep all equip requests subject to native disable. | Nova |
| §§5, 7, 8 | Export `jobs.<JOB>.sets_table` as an AST insertion target for the definitions map and `destinations[]` as typed paths from the maintained route registry, with occupancy and stable definition ID where present. Flatten a duplicate without bases. Preserve the winning slot expression and its explicit per-use overrides, catalog refs, unequip and omit. Leave unspecified slots absent. Allocate a stable ID for a new destination. On replacement keep the destination ID and aliases and separately preview changes to any inheriting sets. Keep the single-file transaction and flag unowned pieces in a verbatim copy. | Nova owns the export and shared fixture. Claude owns preview and write. |
| §§2, 4, 5, 7 | Add optional literal `Controls.lua` as a managed file kind. Resolve subjob → all subjobs → shared per key. An explicit unassignment or unavailable action ends lookup. Retain existing pairing overrides unless the user explicitly clears them. Run the bind-conflict check before acquiring the 66 dispatch aliases. Use one resolved table for dispatch and labels and switch it as a unit. | Nova owns dispatch, ownership and overlay. Claude owns editor and transaction. |
| §§1–3, 6, 7 | Host the opt-in LCD applet in Nexus for existing LGS 9.x installs. Load the installed DLL by absolute path and redistribute no Logitech files. Keep display telemetry separate from aliases. LCD pages remain independent of M banks. RDM buff telemetry reports active status this cycle. | Claude owns the applet and packaging. Nova owns game telemetry. |

With v1.1 approved, the remaining gate is Slice 1 live acceptance. After it passes, implement reader retry and session state, then route and lock precedence. Gear Apply Now and duplication can proceed in parallel after their interfaces are agreed. Controls/G13, then LCD, follow as optional work with separate physical acceptance.

### Readback of Claude's v1.1 draft

Historical draft readback, 2026-11-10. The approved contract now resolves these points: §10 has ordered request numbers, safe callback activation and heartbeat; §5 allows previewed removal of destination bases and distinguishes recovery from undo; §11 allows main-job and pairing actions on both M1 and M2. The original review requests follow for history.

1. **§10 request ordering and freshness.** A delayed retry of A can arrive after B is pending. A wrong-nonce request should have no effect on the current session's public state. Define how the runtime distinguishes replays from a newly requested revision, and how the app correlates an outcome to the right session and request. If the app expires live state after roughly ten seconds, define a heartbeat or equivalent liveness signal so an idle GearSwap session stays visible.
2. **§5 D10 replacement.** The draft limits replacement to the destination's slots and refuses destinations with bases. D10 approved a separately previewed replacement of an occupied destination. To support inherited destinations, allow the specifically previewed removal of their bases during replacement while preserving ID, path and aliases and listing dependent sets. If the narrower rule is intended, present it as a scope decision for the owner.
3. **§5 writer behavior.** The current writer refuses a busy handle immediately and flushes the in-place write. Mark app-side retry as new work. Crash recovery offers an explicit restore from a verified backup and rechecks that the destination still matches the bytes shown in the recovery prompt. That differs from the own-bytes guard for restoring a known committed edit. State the two rules separately.
4. **§11 G13 pages.** The spec allows main-job and subjob actions on both M1 and M2. Describe the defaults without restricting either page to a single job role.

## Slice 1 handoff for Claude's live session

**Before the session (updated 2026-11-18).** B0 and the app-side integration are complete on `next/app`; B0 is no longer awaiting approval. Framework 1.0.2 is installed. The owner and Claude resume at S1.1 using the current disposable-profile setup and record each observation. Verify the exact test-build identity, intended entry winner and recorded rollback before the check; do not repeat an old 1.0.1 installation instruction. The older offline evidence below remains dated evidence, not current live acceptance. The app worktree's current status and checklist are the session references.

**Offline evidence.** On Windows Python 3.14.6 with isolated `TEMP`, `TMP`, `VN_DATA_DIR` and pytest basetemp, `next/gearswap` `1581eae` passed 46 public framework tests plus 169 staged regressions. `next/app` `71dcd3e` passed 30 writer tests. Both runs had zero failures and zero skips. A separate scratch rehearsal used the real Lua AST span to change only the fictional Cure Ring 1 through the real app writer, then read back through the native Windows Lua reader. Ring 2, ordered Cure layers, omit and unequip states, unchanged dependency bytes, the backup and journal cleanup all matched. This rehearsal exercised the components directly.

Claude should give the owner only the next check and wait for the observation before advancing. Record pass, fail or blocked and the observed behavior per check. On a failure, stop at that check, preserve the evidence and use the prepared rollback if needed.

| Check | Action and pass evidence |
|---|---|
| S1.1 | Load the disposable RDM profile. Confirm the winning entry, matched character, numeric server and main job, then confirm `gs c ps status` reports ready. |
| S1.2 | Cast a normal Cure outside Light day/weather. Observe Fast Cast when configured, the declared base Cure set during the cast and the current Idle or Engaged set on completion. |
| S1.3 | Cast a Cure during Light day or Light weather. Observe the declared Light overlay on the base Cure set and status gear on completion. Mark blocked if the condition is unavailable. |
| S1.4 | Interrupt a Cure that reached its cast phase. Observe restoration of the current status set. |
| S1.5 | Reload the disposable entry. Verify clean readiness and the intended entry still wins. |
| S1.6 | Switch away and back. Verify the framework leaves the prior job cleanly and becomes ready again on RDM. |
| S1.7 | Open the same profile in Nexus. Confirm the declared base and overlay paths and matching resolved gear. |
| S1.8 | Stage the first eligible owned swap using an exact augmented copy. Confirm the selected copy and tally. |
| S1.9 | Stage the second eligible owned swap. Confirm the combined tally and separate conditional and unknown lines. |
| S1.10 | Undo the last staged swap and confirm the first remains with the correct tally. Restage the second as a comparison before applying. |
| S1.11 | Apply one eligible slot edit through the app to the disposable profile. Confirm the preview, verified byte and slot readback, and that the other staged swap remains a comparison. This is Slice 1's disk transaction. The in-session refresh is a follow-up. |

Record Slice 1 acceptance separately from follow-up gear and optional G13/LCD acceptance.

## GSTACK REVIEW REPORT

| Review | Trigger | Why | Runs | Status | Findings |
|---|---|---|---:|---|---|
| Eng Review | `/plan-eng-review` | Scope, architecture, code quality, tests and performance | 1 | Local plan saved | Separate lifecycle approved. Reader DTO, native host and cross-lane acceptance checks are explicit implementation work. |
| Outside Review | `/spec` and `/plan-eng-review` | Independent quality and engineering challenge | 0 | Unavailable in this run | Reviewed locally in the current Codex session. |

**OUTSIDE COVERAGE:** The Codex outside-review route requires a separate host, and the Claude Plan-agent fallback is unavailable here. The spec and engineering plan were reviewed locally. Shared gstack logging and auxiliary artifacts are outside the authorized paths.

**VERDICT:** Engineering review recorded. Slice 1 is specified for implementation, with a joint fixture checkpoint and separate live acceptance before expansion.

The original report covers Slice 1. Follow-up review decisions and live handoff are recorded above.
