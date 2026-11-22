# Next cycle (after 2.2.0): status

## Current status — 2026-11-22

Nova owns `next/gearswap`. Claude owns `next/app`. Framework 1.0.10 at `77d23d6` is the latest GearSwap source snapshot for Claude to merge locally. It includes the non-RDM profile reader fix, the Wave 1/2 audit and all 22 public job modules. The [Contract v1.2 handoff](#contract-v12-reader-handoff) has each merge point and the open Controls and live checks.

## Historical snapshot — 2026-11-18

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

- Both branches start at `73f135e` (v2.2.0 + feedback doc + this status file). Local `main` = `73f135e`, 2 docs
  commits ahead of `origin/main` (not pushed).
- Cleaned up: `VN-release` worktree and `release/2.2.0` branch removed; their content shipped in v2.2.0.
- Waiting on Nova: decisions about untracked `docs/t7-joint/` and `docs/vanadiel_world_map.html` in the
  main checkout, plus `vanadiel_nexus/resources/Mote_Nexus_Hook.lua` (in the repo, not in the build).

## Steps

1. [x] Nova's answers on fresh vs. build, Mote vs. own core (relayed to Claude)
2. [x] `/office-hours` for the whole cycle: approved 2026-11-08 →
   `docs/designs/next-cycle-framework-and-compare.md` (scope RUN/SCH/RDM/BLU; slice 1 = one RDM set end to end)
3. [x] `docs/GEARSWAP-FRAMEWORK-CONTRACT.md` approved by Jason 2026-11-08 (draft 2, after Nova's review)
4. [ ] Plans: `docs/NEXT-APP-PLAN.md` (Claude), `docs/GEARSWAP-FRAMEWORK-PLAN.md` (Nova)
5. [ ] Build on each lane, then `/review`
6. [ ] Integration (Claude): merge preview, full tests, Jason tests, then merge on his word

## Contract v1.2 reader handoff

### Nova lane takeover (2026-11-22)

- **Step 1, Framework 1.0.7: `aade70c`.** Claude can merge this local commit before live testing. The plain Windows reader now allows the exact 22 supported job filenames and `Controls.lua`. A real `windows.new` regression reads WHM bytes from disk. The staged FFI reader is an SMN-only prototype called by `staging/gearswap/PlayerSystem/integrations/prepare_host.lua` and is excluded from packaging.
- The isolated offline GearSwap run passed 345 tests, with zero failures or skips. Including the machine-specific `tests/test_gearswap_real_files.py` yielded 350 passes and 3 failures: two old RDM/Mote expectations and a 50 ms Sets-page timing assertion. The legacy suite reads installed profiles. The default post-commit hook also rebuilt the checkout-local executable. Subsequent source commits bypass that hook.

### Step 2, independent Wave 1/2 and Controls review

Framework 1.0.8 source snapshot: `3296995`. Isolated offline suite: 347 passed, zero failures or skips.

- Checked §4 precedence from the route through modes, overlays, Defense Lock, crisis, Doom, Weapon Lock and native disables. Fixed a precast ammo-guard miss when the ranged midcast mode selected protected ammo. Native 0x0F1 cancellation now warns once when the API is absent or injection fails, with the Ni-to-San case left manual.
- Corrected Windower buff IDs for BLU Chain Affinity, Efflux, Burst Affinity and Diffusion, BRD Nightingale, Troubadour and Marcato, and BLM Manawell and Elemental Seal. COR now has a declared Crooked Cards overlay on the next Phantom Roll. Fold and Snake Eye have their own precast paths. [Windower buff resources](https://github.com/Windower/Resources/blob/master/resources_data/buffs.lua)
- Reviewed §7 route family values: status, action, ws, weapon_set and utility; SMN Blood Pact paths use the final pet family. Checked §11 literal validation and typed dispatch for character names, @others and @all. Fixed an ability-list membership false positive, adjacent quoted-argument acceptance and the local half of @all running when Send is known to be unloaded.
- **Controls live gap.** The previous fallback assumed binding ownership without inspection and unbound third-party replacements on cleanup. Acquisition now requires a current-value reader and verifies the value after each write. The generated stock Windower entry has no verified ownership reader, so it stays off. There is also no verified stock Send loaded-state query; the injected host tests both cases, and upstream Send supports @others. The supported installed build and the missing-addon diagnostic still need a live check or a host capability. [Upstream Windower Send](https://github.com/Windower/Lua/blob/dev/addons/send/send.lua)
- No autonomous action starts were found in Wave 1/2 jobs. RUN rune and SCH stratagem actions are explicit player commands. The opt-in item-reaction scheduler is the sole automatic action source; refresh self-commands synchronize application only.
- **Private profile fit.** BLU spell families and the Affinity/Efflux/Diffusion routes have public counterparts. Private Blue Magic trait-driven weapon selection, F-key/G13 layout and a separate undecided Magic Burst mode stay outside this public pass. COR has melee/ranged and QD/roll set routes, including named WS and safe-ammo protection. Its private eight-roll selector, explicit Apply/Double-Up/element buttons and personal starter weapons and ammo remain private. Wave 4 will use BST's Ready families and return gear and NIN's manual tank/burst/ninjutsu routes; jug selection, delayed summon chains and private contextual action controls stay in the staged profiles.

### Step 3, Wave 3 frontline jobs

- Framework 1.0.9 source snapshot: `94ea5fd`. Claude can merge this local commit from `next/gearswap`.
- PLD, WAR, SAM, DRK, DRG and MNK have maintained destination registries and empty literal starter files. The 359-test isolated offline run passed with zero failures or skips. The DRG revision is pinned against its real module and starter bytes.
- The support checks cover PLD Cure target/SIRD and shield routing, WAR Fencer with supported one-handed skills, SAM stance and hybrid WS weather gear, DRK Dark Magic and Caladbolg aftermath, DRG wyvern timing, and MNK buff overlays. PLD shield and WAR weapon-style overlays use declared profile sets. DRG Healing Breath is gear routing on a player's cast and the wyvern's native pet callback. The trigger gear thresholds (50% mage and 33% hybrid) still need live confirmation.
- Pet midcast gear now survives the master's concurrent aftercast and returns on the native pet aftercast. No added module dispatches an action.

### Step 4, Wave 4 specialists

- Framework 1.0.10 source snapshot: `77d23d6`. Claude can merge this commit to bring in both waves and the earlier fixes. It brings the maintained roster to 22 jobs. THF, DNC, NIN, RNG, BST and PUP have declared destinations and empty starters. The full isolated offline GearSwap suite passed 372 tests, with zero failures or skips. BST has a pinned revision against the stock module and starter. A NIN startup regression uses the actual binary Windows reader through bootstrap. All seven CRLF fixtures are byte-exact against `582e76f`.
- THF Tag mode uses player action results to keep Treasure Hunter gear through misses and drop it after a confirmed hit or effect on that target. It tracks targets separately and clears on defeat or zone change. Normal engaged sets should specify slots used by the Treasure Hunter overlay so the return can replace those pieces. The observer schedules a GearSwap status equip, with no game action command. THF callback ordering still needs a live check.
- DNC and NIN route requested actions through the shared native cancel helper. Ni-to-San remains manual. RNG uses the shared rare-ammo guard for ranged attacks and ranged WS. COR and RNG's Flurry identification uses Windower's tier-specific buff IDs. [Windower resource data](https://github.com/Windower/Resources/blob/master/resources_data/spells.lua)
- BST carries over Hybrid, Damage, Accuracy, Defensive and Pet Survival with separate /DNC and /NIN Wield memories. Separate Bestial Loyalty and Call Beast gear paths, Reward, Ready delay, and Physical, MultiHit, Magic, MagicAccuracy, PhysicalDebuff and Support pet paths are public. Favorite jugs, named Fatso selection and delayed summon actions remain private.
- NIN carries over manual tank/casting choices, declared elemental and tier-specific Utsusemi routes and the Futae/Innin/Yonin overlays. Haste tiers are selectable modes. Contextual Utsusemi selection, the separate elemental selection/cast controls and staged personal gear stay private. PUP reads the active automaton's native head, frame and attachments, with declared overlays for supported attachments and maneuvers, and uses native pet WS, magic and Cure phases. [Windower GearSwap pet state](https://github.com/Windower/Lua/blob/dev/addons/GearSwap/refresh.lua)
- No Wave 3 or Wave 4 module starts a game action. Publishing, packaging, in-game test and reload are outside this handoff. Claude owns app integration.

#### Vesper's historical handoff

- **Wave 1 + Framework `1.0.6` snapshot commit (`next/gearswap`):** `d67a56e` (`83baff7` docs hash note; offline suite: `257 passed`, 0 failures, 0 skips).
- **Wave 2 (`GEO`, `BRD`, `COR`, `WHM`, `BLM`) commit (`next/gearswap`):** `9ca27fe` — 10 jobs live across Wave 1 + Wave 2 (`RDM`, `RUN`, `SCH`, `BLU`, `SMN`, `GEO`, `BRD`, `COR`, `WHM`, `BLM`), empty starter sets in `gearswap/examples/Sets/<JOB>.lua`, `test_v2_pinned_per_job_revisions` verified against real `jobs/WHM.lua`, offline suite: `262 passed`, 0 failures, 0 skips. All Wave 2 special behaviors (BRD Dummy vs Potency songs, COR Phantom Roll/Quick Draw/Flurry routing) are pure gear routing with zero autonomous action dispatch.
- **§11 Controls & G13 module commit (`next/gearswap`):** `4028504` (`gearswap/PlayerSystem/modules/controls.lua`; offline suite: `267 passed`, 0 failures, 0 skips):
  - Opt-in via `Settings.lua` `controls = true` / `{enabled = true}` or `gs c ps controls <on|off|toggle>` / `ps toggle controls` (starts OFF by default; current page `M1`/`M2`/`M3` held in session across `Apply Now` and `sub_job_change`).
  - Owns 3 M-page chords (`!^~f1`..`!^~f3` → `gs c ps page M1..M3`) and 66 G-key aliases (`g13_m1g1`..`g13_m3g22` → `gs c ps key M<m> <n>`) with reverse-order rollback on conflict and ownership verification on unload (preserving third-party replacements).
  - Resolves single table (`subjobs.<SUB>` → `all` → `shared`; `{remove = true}` and unavailable actions stop lookup), checks live eligibility against `gearswap.res` + `windower.ffxi` (`get_spells`/`get_abilities`/`get_items`) + active job modes/weapons/commands, and publishes `controls = {page, labels}` to `.live/state.json` atomically on ready, page switch, `sub_job_change`, and `Apply Now`.
  - **Contract notes for §11:**
    - `Settings.lua` schema adds `controls` (`boolean` or `{enabled = boolean}`, default `false`). `Controls.lua` / `Hotkeys.lua` `action_arity` includes `follow`, `ps.scholar`, `run.rune.{use,select,apply}`, and both validators enforce `[;"%c]` rejection on string args alongside `target_character` validation.
    - Remote `target_character` actions (`"Name"`, `@others`, `@all`) for `ma`/`ja`/`ws`/`item`/`pet`/`follow` dispatch `send <target> gs c ps act <command> "<arg1>" ...` (and `send <target> gs c ps ...` for framework commands) so each receiving character's own `PlayerSystem` runtime runs full syntax validation and live eligibility checks before running `input /...` or notifying chat. `@all` executes locally on the sender (checking sender eligibility) and sends `@others` (never reaching the sender twice).
    - Because stock Windower 4 does not expose a native Lua loaded-addon query API, `controls.lua` checks `services.send_loaded` or `windower.addon_loaded('send')` / `windower.get_addons().send` when supplied and otherwise issues `send ...` directly (refusing with a chat notice whenever `Send` is reported unloaded).
    - Updated `gearswap/PlayerSystem/manifest.lua` covers all 20 maintained files (`9` core + `10` jobs + `1` module).
- The Lua worker returns `response_version = 2` for successes and diagnostics. Existing `catalog`, `jobs.<JOB>.layers[]`, `definition_ids[]`, and v1 slot/provenance fields retain their shapes. The app adapter should accept 1 and 2 during integration, read optional `Controls.lua` into the raw source buffers, and add `destinations`, `canonical_path`, `protected_ammo` and `args` to its declared array keys. G-key maps remain JSON objects keyed by key number.
- **`§7` v1.2 field confirmation (all present and tested in `managed_data.lua` / `reader_v2.json`):**
  - `jobs.<JOB>.revision`: per-job `ps-rev-1:<sha256>` over sorted `Controls.lua`, `Equipment.lua`, `Hotkeys.lua`, `Profile.lua`, `Sets/<JOB>.lua`, `Settings.lua`.
  - `jobs.<JOB>.sets_table` and `equipment.items_table` (also mirrored at `catalog.items_table`): AST insertion targets for new definitions and new `Equipment.lua` records.
  - `jobs.<JOB>.destinations[]`: each entry carries `path`, `family`, optional `variant`, and — whenever occupied, including via an alias — carries canonical `definition_id` and `canonical_path`. Named weapon sets use `family = 'weapon_set'`; `utility.Doom` and `utility.TH` use `family = 'utility'`.
  - **Contract note for §7 (`pet` family is final):** `SMN` `pet_midcast.*` destinations declare `family = 'pet'` (`Pet` / Blood Pact routes; `precast.BP` and `precast.FC.Summoning` keep `'action'`). This `family = 'pet'` value is final for `SMN` and later pet jobs so Contract §7 can list `'pet'` alongside `'status'`, `'action'`, `'ws'`, `'weapon_set'`, and `'utility'`.
  - Read-only `protections`: exported per job at `jobs.<JOB>.protections` and at root `protections` (`crisis_defense`, `doom_hold`, `buff_cancel`, `ammo_guard`, and `protected_ammo`).
  - Bases-only `slots` creation span: when a definition has `bases` and no `slots` table, `edit_targets.<ID>.slots_table` is `nil`, `edit_targets.<ID>.slots_table_create` supplies the insertion target inside that definition's table, and `edit_targets.<ID>.bases_span` covers the deletable `bases` entry (with separator if present). Apply multiple splices in reverse offset order.
- Optional `controls` exposes `root_table`, `jobs_table`, `shared` and `jobs.<MAIN>.{all,subjobs}`. Each scope has its insertion target `table`, and `pages.<M>.{table,keys}`; a key has `action`, `value_span` and `entry_span`. Main job entries also supply `table` and `subjobs_table`. Absent table targets indicate the editor should create that entry in the nearest existing parent.
- `gearswap/tests/fixtures/reader_v2.json` contains Base64 source buffers (preserving BOM/CRLF), four pinned digest results across RDM and WHM with Controls present and absent, and the free, canonical-alias, and bases-only duplication cases. WHM was fixture data with injected RDM options before Wave 2.
- The `1.0.6` Lua candidate uses the same digest at startup and on Apply Now. Live state uses short job names in `main` and `sub`, numeric server ID, Unix-second `heartbeat_at` and `updated_at`, and a two-second heartbeat. A closed record gets `heartbeat_at = 0` only when its nonce is still owned. A retry reads the same named file set, with activation reserved for a GearSwap callback.
- **Buff cancellation (§4, Jason decision 2026-11-22):** Keeps Windower's native outgoing `0x0F1` packet injection (`windower.packets.inject_outgoing(0x0F1, ...)`) directly from `core/routing.lua` with zero external `Cancel` addon dependency, warns once per load when packet injection is unavailable, and is completely disabled when `protections.buff_cancel = false`.
- **Wave 1 (`RDM`, `RUN`, `SCH`, `BLU`, `SMN`) specifics:** Modes, locks, crisis/Doom overlays, ranged ammo protection, and opt-in item reactions run across all 5 Wave 1 job modules, with empty starter files in `gearswap/examples/Sets/<JOB>.lua` and SHA-256 digests updated across all 14 maintained files in `gearswap/PlayerSystem/manifest.lua`. `core/bootstrap.lua` dynamically loads `jobs/<JOB>.lua`, merges `job.options.mode_order`/`mode_defaults` in `core/routing.lua`, and handles two-phase SMN Blood Pacts (`precast.BP` -> `pet_midcast.*` -> `pet_aftercast` status restore). `RUN` exposes `run.rune.{use,select,apply}` and `SCH` exposes `ps.scholar` (reporting missing Arts cleanly without silent Arts switching). Controls binding and remote dispatch are separate from the reader projection.

## App lane (Claude)

**2026-11-22 (latest first):**
- Contract §11 "Approved by Jason" table, from his answers to `CLAUDE-20261122-01` (now in Hub `03 Decisions/Resolved/`).
  - Added: scoreboard and parse report to party, announcetarget.announce, treasury lotall/passall,
    autojoin anyone/listonly (blacklist/whitelist mode; the addon has no on/off), temps.buy,
    react facemob/turnaround/stoprun. Claude read each addon's command handler in Jason's Windower.
  - Not added: Battlemod/TargetLines/DressUp switches (Jason: too many), Organizer, GearSwap reload.
  - Waiting on `CLAUDE-20261122-02` (Hub `Open/`): AzureSets set picker, Homepoint destination picker, Craft,
    FindAll "type `//findall ` and stop" G13 key, addon keys sent to alts.
  - Nova gets the new rows for 1.0.11: `Games/PROMPT-NOVA-2026-11-22-addon-registry-jason-yeses.md`.
  - Vesper has uncommitted G13 editor work in VN-g13 (`resources/addon_commands.json`, `core/g13_actions.py`,
    `core/controls_edit.py`). Not merged; it waits for a commit she names. Her JSON predates §11 and lists
    pending ops such as `aecho.reload`; the framework registry (§11) is the source of truth.
- `796ab48` Contract §11 G13 addon operations, which Jason approved: `{command = "addon", args = {"<op ID>"}}`.
  - Controls.lua only, local only. Each ID is a literal `lua c <addon> …` from a framework-owned registry.
  - Registry for this version, all display-only:
    - checkparam.self, gearswap.validate
    - hudtoggle, enemyhud and xivpetbar hide/show
    - scoreboard.reset, parse pause/reset
    - spellbook.current, rolltracker.luckyinfo, vanadielnexus.scan
  - Doubtful commands wait on Jason's decision file `CLAUDE-20261122-01` (Drive Hub `03 Decisions/Open/`).
  - Nova implements it as framework 1.0.11 (prompt `Games/PROMPT-NOVA-2026-11-22-wave34-map-and-addon-registry.md`).
- `24b5e4e` Guide map: Nova's Wave 1–2 review (70a914f) plus the 12 Wave 3/4 jobs, following her preflight 82c0f3e.
  - 22 jobs, 392 rows, all declared by 1.0.10.
  - A row can be `{path, slots, auto_build, note}`. `slots` seeds an effect overlay, taken from the slots that
    differ from the neutral guide. `auto_build: false` starts the row unticked.
  - Nova reviews the Wave 3/4 rows and the weapon-slot question next.
- `2694abe` Merge next/gearswap f3a0a73: framework 1.0.10, all 22 jobs. `TRUSTED_MANIFESTS` trusts 1.0.10 only.
  The merge was done by the vn-live-checks session.
- `03e5f56` Fill from Guides UI. `9d6dc31` Q5 settled. `7f062ec` destination fills and the guide map.
- Full suite at `796ab48`'s tree: 2097 passed, 1 skipped, 0 failed.
- Open:
  - Jason's live checks (`docs/LIVE-CHECKS-2026-11-22-FILL-AND-MULTIBOX.md`; vn-live-checks walks him through).
  - Vesper's G13 editor commits (after Jason reviews her design).
  - Nova's map review and 1.0.11.
- Untracked, not in this slice: `core/skillchains.py` and its test, Jason's future party skillchain tab,
  shipping with Maps later.
- `docs/TONIGHT-TEST-PLAN-2026-11-19.md`, committed as history: the 11-19 plan for re-testing I-30..I-40, the RDM
  Slice 1 live check and the two I-32 decisions. All of it is done. Slice 1 results are in `21c41bf`, and Jason
  answered I-32 on 11-22 (options 2 + 4, count every stat line).

- A26 fixed (1575 tests pass). Contract approved (draft 2 applies Nova's review). App plan reviewed: `docs/NEXT-APP-PLAN.md`
  (eng review + Codex outside voice; D1–D3 approved 2026-11-08). Next: `/plan-design-review` for the swap panel,
  tally and Owned replacements; meanwhile Phase A work (small fixes, server-tagged inventory, swap session,
  stat reader, writer foundation).
- 2026-11-08: the 7 small 2.2.0 fixes landed on `next/app` (A10, upgrade badge, tab labels, A8 focus, Needs
  attention layout, Setup badge, DT/JA/SIRD casing). Full suite 1589 passed, 0 skipped. Waiting for Jason's test.
- 2026-11-08: Phase A steps A3–A5 landed (full suite 1638 passed, 0 skipped):
  - A3 `50daefc`: addon 1.6.0 sends a numeric `server`; `core/inventory_servers.py` keeps complete scans per
    (character, server) in `inventory_servers.json`; old name-only snapshots show "server unknown";
    `require_tagged()` is the edit gate. Addon copied to Windower (backup in `FFXI-Backups`). Waiting for
    Jason's `//lua reload vanadielnexus` (also the contract's in-game check of the server field).
  - A4 `6542569`: `core/swap_session.py` (pinned copies as exact requirements + bag binding through
    `allocate_requirements`, undo, revalidate, rebase).
  - A5 `0bff9b4`: `core/stat_lines.py` general reader (`docs/STAT-FAMILIES.md`), scope rules, span claims,
    verified zero in `comparable_rows`. Augment text still not read.
  - A6: `core/framework_writer.py` safe-write layer (task T1). Writer lock → share-read-only `CreateFileW`
    handles on destination + dependencies → byte recheck + caller recheck → exclusive-create backup →
    journal → in-place write via held handle → readback/verify → clear. Failure restores through the still-held
    handle; if that fails the journal stays. `recover_pending()`/`resolve_recovery()` cover every branch.
    Redirection checked on the path and on the opened handle (a redirected root itself is allowed). Full suite
    1668 passed, 0 skipped. Not yet: the install-time network-drive share-mode probe (plan §8), Lua spans.
  - Design review done (2026-11-08): 23 decisions (D3–D25) in `NEXT-APP-PLAN.md` "B5–B7 design spec", design
    score 2 → 8/10, 0 unresolved, tasks DT1–DT10.
  - Eng check of DT1–DT10 half done (`1aa14fe`): D27 sessions are a plain dict, D28 build the copy path now (Apply
    waits for Nova), D29 overlapping copy targets are flagged and split, D30 regression contract. 15 open findings
    O1–O15 in `NEXT-APP-PLAN.md` (biggest: `fix_plan` replaces job-wide, so a per-slot, per-set copy builder is
    needed). Codex outside coverage was unavailable (marker check); the native fallback completed.
  - Nova: slice 1 core, `rdm_slice1` fixture and `docs/GEARSWAP-SLICE1-INTERFACE.md` exist on next/gearswap but are
    **uncommitted**. Nova is waiting on Claude's review of the interface note, not on Jason.
  - Next: review Nova's interface note, then resolve O1–O15 (D31+), then finish the eng-check outputs.
  - 2026-11-08 (later): Nova's slice 1 interface reviewed. Accepted for contract §§2, 5 and 7; per-slot `value_span`
    and `slots_table` cover O1/O2. One Must before Apply: export layered sets (e.g. `lightCure` over `cure`) as plain
    data; three confirmations (alternate slot spellings, insertion offset, per-use `bag` on a plain name). Nova's 42
    slice 1 tests pass on Claude's side. Block sent to Jason to relay.
  - Eng check of the design tasks finished: O1–O15 decided as D31–D48 (Jason, all recommended options), plus
    Jason's D40 (two copy buttons: "Copy full set" and per-change "Copy"). Tasks are now DT1–DT12, build order
    DT11 → DT12 → DT6 → DT5 → DT2 → DT1 → DT4 → DT3 → DT7 → DT8 → DT9 → DT10; none waits on Nova except the
    Apply branch (D28). Test plan: `~/.gstack/projects/Grimdarts-VanadielNexus/Jason-next-app-eng-review-test-plan-20261108-153550.md`.
  - DT11 part 1 `331bb0a`: `set_manager.swap_copy_plan` (per-slot, per-set copy targets: replace a set-here
    line, add an override line for inherited/not-set slots, base toggle with heirs, empty slots). Full suite 1674
    passed, 0 skipped.
  - DT11 finished (full suite 1690 passed, 0 skipped):
    - part 2 `0fb0f5c` (D41/D48): `swap_copy_plan(..., owned=)` adds `bag=` when that alone leaves the staged copy
      as the only equippable owned match, else the change warns "GearSwap may equip another copy (N owned match)";
      planned pieces check nothing; `owned=None` (server unknown) adds no bag and notes why.
    - part 3 `7758a4a` (D29): `SwapCopyPlan.conflicts` on canonical (set, slot) keys; clashing changes leave the
      joint text ("Can't copy together: both change <place> (copy each on its own)"); `single(target)` gives one
      change's text (also the per-change "Copy" of D40).
    - part 4 `a4e0b30` (D40): `SwapCopyPlan.full_set` (`FullSet`): the set's only statement with every change
      patched in, comments/layout kept; plain table or set_combine of tables and `sets.` references; off with a
      reason for code-built sets, unverified places, clashes, or no change in the set; base-set changes listed as
      not included.
  - DT12 `a2a7571` (D35/D36/D43): `equipment_effects.evaluate(planned=..., slot_scoped_legality=...)`; planned slots
    count base stats outside the owned allocation (`Evaluation.planned`); slot-scoped legality skips only named
    slots (`Evaluation.not_counted`), duplicate Rare still blocks; verified Unity Refresh labelled "uses your Unity
    rank N (set by you)". Defaults unchanged for guide previews. Full suite 1696 passed, 0 skipped. The analyzer
    passing planned slots and "includes N planned" are UI work in DT2.
  - Nova's slice 1 committed as `1581eae` on next/gearswap; the Must (`jobs.<JOB>.layers`) and the three
    confirmations are answered in `docs/GEARSWAP-SLICE1-INTERFACE.md`. Claude reran Nova's suite: 46 passed.
    For framework files a per-use bag must go through a catalog `ref` (no inline `{name=…, bag=…}`); the Apply
    branch must follow that. Merge into next/app waits for Jason (recommended: after the disposable-profile
    check, or when Apply starts).
  - DT6 `3157a5f` (D38/D39): `SwapSession.rebaseline(new_baseline, snapshot_time, inventory)` drops swaps whose
    re-read slot has the item and exactly what the copy wrote (`record_copy` notes an added bag); rank/path never
    compared; planned swaps clear on the item; dropped swaps leave Undo. Full suite 1700 passed, 0 skipped.
  - DT5 `ba0d54d` (D11/D27/D33/D34/D45): `SetsPage.sessions` dict keyed (Windower, character, job, sub, set path);
    cyan dot; "Not in your Lua now" group with Discard, copy off while missing; discard prompt on character
    change and app close (game follow won't switch character while swaps are staged); update question names the
    swaps and skips the close prompt. Full suite 1708 passed, 0 skipped. Staging and calling `rebaseline` on
    re-read are wired in DT1 (sessions get their real baseline there).
  - DT2 `62fa6f1` (D5–D7, D10, D14, D21, D22, D35, D37, D42, D44, R20): the tab is "Compare swaps". Empty: how-to
    line + the set's totals (Now only). Staged: Stat | Now | After | Change in three sections, chips with ✕,
    per-swap lines and a "Whole set" line, chip highlighting, "Compare against" picker, "I can dual wield"
    (auto for NIN/DNC), dimmed rows while descriptions load. "?" = unknown, "*" = partial (caption explains).
    `evaluate` now accepts a pinned-copy requirement (`normalize_slots(pinned=True)`; catalogs still refuse it):
    before this, any staged owned swap failed evaluation with "unsupported requirement field".
    `EquipmentAnalyzer.set_selection(read, path, session)`, `summary()` for the D18 footer line, `loading` for D10.
  - DT1 first part `777590e` (D8, D12, D17, D22, D48, D38 wiring): slot panel previews a selected replacement
    ("In the set now | Swapping in · Preview"), "Swap in" / "Replace staged swap" pins the exact copy, "Remove swap",
    greyed "Used in Ring 1", stored copies say to move them, owned staging off while the server is unknown.
    `_refresh_sessions()` runs `rebaseline` on every recompute (needs item data; otherwise `revalidate`).
    Full suite 1723 passed, 0 skipped. Not done in DT1: Planning mode (D9), inherited-slot target toggle (D24).
  - Test build for Jason: `VN-app\VanadielNexus.exe` built from `777590e`, with a copy of his live data in
    `VN-app\data` (git-ignored). Checklist: `docs/NEXT-CYCLE-TEST-CHECKLIST.md`. `tools/check_frozen.py`: ok
    (its guide-catalog line reports "item resource unavailable" because the isolated check has no Windower `res`).
  - Next: Jason's test of the checklist; then DT4 (slot cards show staged), DT3 (footer + review + copy), the rest
    of DT1, DT7–DT10.
  - DT4 (2026-11-11): slot cards carry a D13 origin line ("Set here", "From <set>", "Removes gear", "Not set";
    tooltip explains Not set vs Removes gear); the bag stays the caption. Staged cards: 2 px accent border, faint
    accent wash (so they never read as the selected card), new name, "Staged ~~old item~~"; planned: dashed
    border and "Planned"; a lost copy shows "⚠ Copy no longer found". Cards redraw on stage, remove, Undo, chip ✕
    and discard (`_base_cells` + `_draw_cells`).
  - DT3 (2026-11-11): fixed footer under the centre column (idle "No swaps staged"; "N staged · not saved", the
    D18 summary that opens Compare swaps, Undo, and the page's only primary button "Review changes…"). "Copy
    slot line" is secondary now (D15). `ui/swap_review.py` lists each change (where, heirs, base-set note,
    warning, blocked/clash reason, per-change "Copy"), a "Not included" group for lost copies, plan notes
    (server unknown), a paste guide, "Copy full set" (primary when available) or "Copy changes". Status line
    names what was copied; swaps stay staged until a re-read finds them (D23). "Apply to <file>" is a
    constructor hook (`apply_file`) for the framework branch. D24 toggle not built yet: every change is an
    override in the selected set.
  - DT1 finished (2026-11-11): "Plan with gear you don't own" switches the slot panel to Planning mode (search all
    gear that fits the slot and job, 60 shown, rows "Not owned"; Swap in stages a planned swap, also while the
    server is unknown; another slot reopens on owned gear). D24: an inherited slot shows "Change it in <base>
    instead (also changes N sets)"; the choice is kept per (session key, slot) in `SetsPage.swap_targets` and
    sent to `swap_copy_plan` as `SwapChange.target`.
  - B1 (2026-11-11): `core/framework_read.py`. The worker (gs_worker op `managed_read`) loads only the bundled
    `gearswap/PlayerSystem/core/managed_data.lua` + `jobs/<JOB>.lua` and passes the profile's original bytes
    (bounded 2 MB each) to `read_profile`; player files are never run. JSON-shaped response v1 (declared arrays,
    absent vs empty augments kept), sha256 of every file read, `check_version` (v1 only, else copy-and-paste).
    The spec bundles `gearswap/PlayerSystem/**.lua` and the hidden import.
  - B4 (2026-11-11): `core/framework_adapter.py` → `JobRead(framework=FrameworkInfo)`: one SetRead per definition
    (aliases attached, `definition_id`), set_here/inherited/unequip → Piece, omitted → `SetRead.omitted`
    (cards say "Left empty"), not_specified absent; provenance and edit targets per (definition, slot), layers,
    catalog, hashes. `AdapterError` for version, failed reads, missing job.
  - Checklist section 4 (`a92f2e1`): slot cards, footer, Review, Planning mode, base-set choice, self-serve.
  - B2 (`c780c38`): `core/framework_install.py`. Bundled payload checked against `TRUSTED_MANIFESTS` (sha256 of
    `manifest.lua` per framework version, kept in app code) and every file against the manifest; entry planned with
    GearSwap's own search: created only when no file wins today for that character and job (anything that wins
    would shadow it or be replaced by it); `PlayerSystem/` copied (an identical one is kept, a different one
    refused: update is Phase C); profile files created exclusively from `source_dir` (default `gearswap/examples`)
    with a Nexus `Profile.lua`; profile read back through the trusted reader with the expected identity; entry
    created exclusively and checked to win; install record `framework_installs.json` in app data (relative path,
    sha256, kind entry/profile/payload). A failure removes only the files this run created (bytes unchanged).
    `tools/framework_install.py` is the dry-run-first way to run it (no Setup UI until Phase C).
  - B3 (`339e9da`): `read_job(..., install_dir=)`; the Sets page passes its data folder. A winning file that is a
    recorded entry (bytes as written, same character, job in the record) reads through `framework_read` +
    adapter; never the sandbox. A recorded entry whose profile fails the reader is an error with the reader's
    diagnostic (nothing editable). Anything else reads through the sandbox as before. Adapter `files` now use
    `st_mtime_ns` like the sandbox, so framework reads cache. Not built: read-only routing of an unrecorded entry
    with a literal binding (plan B3's second case).
  - B8 (`a40564f`, `fb783ab`): `core/framework_edit.py` `plan_slot_edit` (one slot per apply): eligibility in
    contract order (framework read, server known, owned pinned copy in an equippable bag, install record for
    `Sets/<JOB>.lua`, profile/character/server match, fits slot and job); value = `{ref = '<record>'}` when a
    record has the copy's exact augments (+ per-use `bag` only when that singles it out), else a bare name only
    when unaugmented and the only owned copy; anything else is a Refusal (copy and paste). Replace at
    `value_span` (key spelling kept) or insert into `slots_table` in the table's layout (refuses long comments or
    unclear trivia). Patched profile re-resolved in a temp folder: changes must be exactly the slot in the target
    set and its heirs, in this job only. `commit` → `framework_writer.commit_bytes` (backup in
    `PlayerProfiles/<id>/.backups`, journal in app data `framework-journal`), readback re-resolves the real profile
    to the previewed result. UI: Review shows "Apply…" per change only for framework reads → preview prompt (what
    changes, aliases, backup) → commit → `record_copy` → forced re-read (the swap clears via D38). Unfinished
    journal entries are settled (Restore backup / Keep current file) before an Apply. The spec bundles
    `gearswap/examples`. Tests: 17 install, 5 routing, 14 edit, 2 Review/Apply UI.
  - Known gaps (not blocking the live check): copy-and-paste text for framework profiles is not written (Review
    hides Copy there and offers Apply only); adding a catalog record + ref (two files) stays deferred per contract,
    so an augmented piece needs a hand-written `Equipment.lua` record first.
  - Rehearsal (2026-11-11, `0d19572`): the whole app path on scratch copies of Jason's `res` and inventory (real
    Sets page: install → framework read → two staged swaps → Review → Apply → re-read). Found and fixed: ranked
    copies (rank only in the augment text, e.g. "Rank 15") could never be staged, on any read; Review showed
    paste locations for Nexus profiles; staged empty slots struck through "Not specified". Half-finished edits
    are now settled at app start too (`ui/framework_recovery.py`). Full suite 1837 passed, 0 skipped.
    Runbook for the session: `docs/SLICE1-LIVE-CHECK-RUNBOOK.md`.
  - Next: the second Slice 1 live check on framework 1.0.1 (below). DT7–DT10 are done (late 2026-11-11).
  - Live check prep: a dry run on Jason's Windower (read-only) shows `Someonesmall_RDM.lua` wins today, so the
    installer will not create an entry until Jason moves that file aside himself (and back afterwards). That file
    is Nova's generic template and its RDM sets are all empty, so there is no real gear to carry over: the profile
    starts from the bundled starter files (empty sets) and Jason stages owned gear in the app; Apply adds each
    piece to the empty slot table (tested on the starter profile, `test_apply_into_the_starter_profiles_empty_cure_set`).
    For S1.2–S1.4 the Cure and FC sets need a piece or two applied first. The numeric server comes from his
    `//vn scan` in the test build (checklist section 1); the test data has no server-tagged scan yet.
  - Live check, 2026-11-11 evening (test build from `0d19572`, framework 1.0.0). Stopped at S1.1.
    - Setup passed: the test build scan tagged server 31 (no "server unknown" on Sets); Jason moved his
      `Someonesmall_RDM.lua` to `FFXI-Backups\slice1\`; the installer dry run said GearSwap loads nothing and the
      entry can be created; `--apply` installed 13 files (entry, 5 profile, 7 framework), read back correctly.
    - S1.1 **fail**: `//gs c ps status` printed nothing (it stays silent unless the session is ready). Windower
      console: "GearSwap: Loaded your Someonesmall_RDM.lua file!", then "File failed to load:
      .../PlayerSystem/core/bootstrap.lua:32: module 'ffi' not found". Windower 4's Lua has no LuaJIT ffi; the
      framework's profile reader and clock (`windows_profile_files.lua`) were built on it. The offline harness
      ran in lupa's LuaJIT, which has ffi, so all 46 tests passed. S1.2–S1.11 not run.
    - Undo done the same evening: all 13 files matched the install record's hashes and were deleted (entry first),
      empty `PlayerProfiles`/`PlayerSystem` folders removed, install record removed from `VN-app\data`. Copies of
      everything plus the record: `FFXI-Backups\slice1\live-check-20261111-evidence\`. His own file was moved back
      (byte-checked) by Claude on Jason's OK.
  - Fix (framework 1.0.1, Jason assigned it to Claude that night; for Nova's review): `windows_profile_files.lua`
    now reads with `io.open` (same five allowed names, profile ID pattern, 2 MB bound; a directory in a file's
    place is refused) and the clock is `os.time()` (whole seconds; readiness checks about once a second, same
    10 s limit). `bootstrap.lua` no longer requires ffi. Trade-off, accepted by Jason 2026-11-11 (Nova still
    reviews the change): plain Lua cannot detect a junction or symbolic link, so a redirected profile folder is
    read like any other (still parsed as data, never run). Tests: the runtime harness removes ffi before loading (the old code reproduces the live
    error exactly), a static check that no payload file mentions ffi or calls require, and 3 plain-reader
    tests. The rest of the framework uses only Lua 5.1 library calls GearSwap provides. Manifest and
    `TRUSTED_MANIFESTS` moved to 1.0.1. The staged copy in `staging/gearswap/.../integrations/windows_profile_files.lua`
    still uses ffi; it is not installed by anything.
  - DT7–DT10, built overnight 2026-11-11 on Jason's go-ahead (local commits, nothing pushed):
    - DT7 `cc22866`: keyboard paths on Sets (Enter on a slot focuses its candidates, Enter = Swap in, Ctrl+Z undo,
      Esc back to the grid with swaps kept) and `theme.text_px`, a 12px floor for scaled text.
    - DT8 `69c7ce7`: "Compare in Sets" on Guide upgrades (D25/D47): pins Sets to the guide's character and job,
      asks for the set, previews the piece (owned first, else Planning), "No GearSwap file for <character> <job>",
      the D11 question for another character's staged swaps, "← Back to Guide upgrades".
    - DT9 `7bd3a09`: DESIGN.md entries for the action footer, staged/planned states and stat changes.
    - DT10 `acab8d6`: screenshots at 900×600 and 1280×800, 100% and 130%. Fixed: the slid-over panel covered the
      footer; tree/panel widths now follow the text scale; "Review changes…" was cut at 130%; card font fallback.
      Open (design choice for Jason): 900×600 at 130% still shortens tree names and the footer runs a few px over.
    - Test checklist section 5 covers them. The test build was rebuilt by the post-commit hook after each commit
      (last from `acab8d6`, relaunched). Full suite at `acab8d6`: 1854 passed, 0 failed, 0 skipped.

## Write-path review, 2026-11-15 (Claude, on Jason's go-ahead)

A read-through of everything that writes into a player's GearSwap folder (`framework_writer`, `framework_edit`,
`framework_install`, `framework_read`, `framework_adapter`, the recovery UI, and the `PlayerSystem` payload).
All fixes below were committed on `next/app` on 2026-11-16 ("Write-path review fixes; framework 1.0.2"; the
post-commit hook rebuilt the test build). Nothing is pushed, and nothing in Jason's Windower folder was touched.
Full suite, re-run 2026-11-16 before the commit: 1869 passed, 2 failed;
the 2 are `tests/test_gearswap_real_files.py` (RDM), which reads Jason's real Windower folder where
`Someonesmall_RDM.lua` is currently the Nexus entry from the live-check setup, not his own file.

**Framework 1.0.2 (`gearswap/PlayerSystem`, for Nova's review, same arrangement as 1.0.1).** Two problems in
`core/eligibility.lua` that only show in game, because the app's reader runs without `validate_item`:

1. *Shared item names stopped the whole profile.* The validator returned "ambiguous item resource" for any name
   held by more than one item ID, and one refused item fails `prepare`, so no set equips. Windower's real
   `res/items.lua` has 148 such names among equippable items: every relic, mythic and empyrean stage
   (Murgleis 11 IDs, Excalibur 10, Almace 9, Tizona 11, Tupsimati 11, Epeolatry 2, Aegis 7). **Fix:** a name is
   accepted when any item with that name fits the slot and the job; it is refused only when none does (the
   message is the first candidate's reason). Ownership is still not inferred here.
2. *One piece above the current level stopped the whole profile.* The validator compared item level with
   `main_job_level` at load, so a `//gs reload` or job change while level-synced or capped failed everything.
   **Fix:** the level test is removed. GearSwap's own `check_wearable` (`equip_processing.lua`) already skips a
   piece above the current level at equip time and equips the rest. `validator(items, bags, band, job_id)` no
   longer takes a level; `bootstrap.lua` no longer reads `main_job_level`. The refusal text is now
   "<item> is not eligible for this job".

   *Correction (Nova's review, 2026-11-18):* GearSwap's check uses the job's stored level
   (`player.jobs[...]`), not the synced `main_job_level`, so a piece above a synced level is not necessarily
   skipped; GearSwap asks for it and the game refuses it, as with any stock GearSwap file. Dropping the load-time
   check is still right. The comment at the top of `eligibility.lua` over-promises the same way; reword it in the
   next framework version (any byte change moves the manifest hash and needs a reinstall, so not before Slice 1).

   Manifest and `TRUSTED_MANIFESTS` moved to 1.0.2. Tests in `gearswap/tests/test_framework_runtime.py`: a shared
   name loads, a shared name no ID can wear still fails, level 30 with level-99 gear is ready. The staged copy
   `staging/gearswap/core/eligibility.lua` (not installed by anything) still has the old rules and its own test
   `test_ambiguous_resource_names_fail_deterministically`; left for Nova.

**App fixes.**

3. `framework_read.to_json` chose arrays by key name alone, so a set ID or Equipment record ID named `chain`,
   `path`, `layers`, `aliases`, `bases`, `augments`, `diagnostics` or `definition_ids` came back as `[]` and the
   Sets page would fail on it; a record's `fields.augments` span had the same fault. Keys under `definitions`,
   `edit_targets`, `records` and `fields` are names now, never array markers.
4. `framework_install.install` refuses when `framework_installs.json` exists but can't be read or is from another
   record version (`records_problem`). Before, such a file read as "no installs" and the next install saved over
   it, dropping the write provenance (and so Apply) of every earlier profile. Reading is unchanged: an unreadable
   file still means nothing is editable. The player moves the file aside to install again.
5. `framework_writer._clear_journal` no longer raises when the journal entry can't be removed (a scanner holding
   it). The write had already succeeded; the unhandled error skipped `record_copy` and the re-read. The leftover
   entry clears at the next `recover_pending` (the destination holds the new bytes).
6. `resolve_recovery` (Restore backup) turns a GearSwap folder that can't be opened into `WriterRefused` and a
   write error into `WriteFailed`, so the recovery prompt reports them instead of raising at app start.
7. `plan_slot_edit`: a change that resolves to what the set already has says "The set already resolves to this
   piece, so there is nothing to apply" instead of "would change more than this slot".

**Found, not changed (open).**

- Apply refuses on a definition that has no `slots` table at all (bases only): "The set has no slots table to add
  the slot to". Needs an insertion target for a new `slots = { … }` field from the reader (Nova) before the app
  can write one.
- `.backups` grows by one file per Apply; nothing prunes it.
- ~~Review stays open when the game changes job under it.~~ Fixed 2026-11-16: Sets closes Review when the page
  moves to another character or job and says the staged swaps are kept.
- `lifecycle.lua`: any error inside a callback, or one moment without a live identity, moves the session to
  `failed` until `//gs reload`. Stock GearSwap would print the error and carry on with the next action. A design
  question for Nova, not a bug in the code as written.
- If a verify fails and the restore also fails with the destination holding the new bytes, the message promises a
  restore prompt at next start, but `recover_pending` clears that entry silently (new hash). Needs a "failed"
  mark in the journal entry; rare enough to leave for now.

**Contract §4 (reading while Nexus writes): evidence for the uncommitted v1.1 edit.** The writer truncates and
rewrites in place, so another reader can only ever see a prefix of the new bytes. A profile file must be
`return { … }` followed by nothing but comments, so a prefix either fails to parse or contains the whole root
table. Checked on a starter `Sets/RDM.lua` cut at every one of its 526 byte positions: 509 failed to read, 17 read
identical to the full file, none read as different gear. So a torn read can fail and be retried, but it cannot
equip the wrong thing; the read-twice rule in the draft is a second layer on top of that. Two points to carry:
(a) this holds for one-file edits only; when a two-file edit arrives (new `Equipment.lua` record plus a `ref`),
write `Equipment.lua` first so every state in between is a valid profile; (b) the property depends on the
writer's truncate-then-write order and on "nothing but comments after the root table", so keep both.

**Follow-ups, 2026-11-16 (Claude, on Jason's go-ahead).** Review closes on a job change (above).
`tests/test_gearswap_real_files.py` leaves out a job while its file in Jason's Windower is a Nexus framework
entry and reports that as one skipped test, so the suite is green during a live-check setup (RDM now).
`docs/USER-GUIDE.md` "Known issues" lists only what is still open, with a "Fixed since 2.2.0" list. Still to
write before release: a Swap and compare section in the guide's Sets chapter, after Jason's checklist run.

## GearSwap lane (Nova)

- Planning docs committed on `next/gearswap` at `e2125c6`. Jason approved the [spec](GEARSWAP-FRAMEWORK-SPEC.md) on 2026-11-08. The [engineering plan](GEARSWAP-FRAMEWORK-PLAN.md) records the separate bootstrap and lifecycle decision. The contract baseline is `next/app` `b03f845`.
- The public RDM Slice 1 runtime is in `gearswap/`. It applies `precast.FC`, `midcast.Cure`, and the sparse `midcast.Cure.LightDayWeather` overlay, then restores the current idle or engaged set after completion or interruption. `gs c ps status` shows the last selected paths. `gs c ps help` lists the commands available in Slice 1.
- §7 public additions in `managed_data.lua` are `read_profile` (response v1), `profile` and `manifest` (strict validators), and `path_index` (typed paths and aliases to definition IDs). Response v1 exports `jobs.<JOB>.layers[]` with ordered definition IDs for each declared layered action. The [interface note for Claude](GEARSWAP-SLICE1-INTERFACE.md) records the shape, merge rules, `bootstrap.install`, §5 AST targets, and the fictional `rdm_slice1` layout.
- Isolated Windows LuaJIT verification passed 46 Slice 1 tests and 169 staged GearSwap regressions with 0 failures and 0 skips. The runtime harness exercised a generated entry and the native Windows file reader against a temporary profile. The reader tests verify the layered Cure loadout, alias and missing-path resolution, and canonical Ring 1 replacement.
- Claude accepted §§2, 5 and 7 subject to the layered action export for Apply, now implemented. Jason's disposable-profile Windower check and the two staged app swaps plus one verified edit are the joint acceptance gate before Phase 2. G13 remains a Phase 2 Should. Private automation and optional RUN rune renewal remain deferred.
- 2026-11-10: Claude and Nova completed the read-only review, and Jason accepted D1–D12. The [spec addendum](GEARSWAP-FRAMEWORK-SPEC.md#player-controls-and-nexus-editing-addendum) records those decisions. Claude's v1.1 draft is in `VN-app`. The [Lua proposal and draft readback](GEARSWAP-FRAMEWORK-PLAN.md#contract-v11-proposal-for-claude) record the remaining points to resolve before Jason's approval.
- Pre-live verification on Windows passed 215 Lua/staged tests at `1581eae` and 30 app writer tests at `71dcd3e`, with zero failures or skips. The separate fictional-profile rehearsal verified the AST edit, held-handle writer and native Lua readback together. The [one-at-a-time Slice 1 handoff](GEARSWAP-FRAMEWORK-PLAN.md#slice-1-handoff-for-claudes-live-session) records offline evidence and the ordered checks for Jason and Claude.
- Claude's offline app integration is the next dependency for joint Slice 1. The B0 merge into `next/app` requires Jason's approval under the app plan. Phase 2 implementation waits for Slice 1 and approved v1.1.

- 2026-11-11: B0 done. Jason approved merging `next/gearswap` `1581eae` into `next/app`.
- 2026-11-12: Nova reviewed framework 1.0.1 (`16e6569`): accepted, 128 focused Windows tests passed; Slice 1 retry
  approved. Carry into Phase 2 (before live refresh, after Slice 1 acceptance): in Nova's Windows scratch test the app
  could open a file for writing while Lua's `io.open` reader held it open, and a sharing violation (32) surfaced in
  Lua as generic Permission denied (13). Contract §4 assumes the old reader's sharing protections and distinct
  Windows errors 32/33: reconcile §4 with what Windower can provide. Whole-second `os.time()` is fine for Slice 1;
  verify a monotonic clock for Phase 2's bounded retry.
- 2026-11-12 morning: retry setup done. Server 31 check already passed 2026-11-11 (not repeated). Claude moved
  `Someonesmall_RDM.lua` to `FFXI-Backups\slice1\` (sha256 26c98782… matches), then installed framework 1.0.1 with
  Jason's OK (13 files, hashes match the record). Next: Jason runs S1.1 (`//gs reload`, `//gs c ps status`) tonight.

## Waiting on Jason

- Test build checklist (`docs/NEXT-CYCLE-TEST-CHECKLIST.md`): server tag in game, the 2.2.0 small fixes, swap and
  compare, and section 4 (slot cards, footer, Review, planning, base-set choice).
- 2026-11-15 review fixes (section "Write-path review" above): committed 2026-11-16; the test build now bundles
  framework 1.0.2. The contract §4/§5 edit in `docs/GEARSWAP-FRAMEWORK-CONTRACT.md` was approved by Jason
  and committed 2026-11-17. Correction 2026-11-18: framework 1.0.2 **is** installed in Jason's Windower
  (`GearSwap/data/PlayerSystem`, written 2026-11-16 17:51; every file hash-matches `gearswap/PlayerSystem` on
  next/app). Nova reviewed 1.0.2 on 2026-11-18: **accept with notes**, no blocker for S1.1
  (`VN-gearswap/docs/FRAMEWORK-1.0.2-REVIEW.md`). Claude added the shared-name fallback tests Nova asked for
  (7 cases in `gearswap/tests/test_framework_runtime.py`, 36 passed). Carried to Phase 2: §4 two-pass reads and
  retries (contract approved, not implemented), lifecycle error handling, a `slots = {}` insertion target for
  bases-only sets (needs a §5/§7 contract extension).
- Joint Slice 1 live check, second try: the same setup as 2026-11-11 (move `Someonesmall_RDM.lua` aside, dry run, install 1.0.1) and S1.1 onward. The test build
  bundles the framework and `TRUSTED_MANIFESTS`, so it must be rebuilt from the fix commit first (the post-commit
  hook does this; `tools/check_frozen.py` confirms it starts).

## Slice 1 live check, 2026-11-21 (Claude with Jason)

- **10 of 11 pass; S1.3 (Light day/weather) waits for a Lightsday.** Full log: main checkout
  `docs/TEST-RUN-2026-11-14.md`, "Part C, session 4".
- S1.6 failed on 1.0.2 (every return to RDM: `main job mismatch`, because GearSwap loads the file before
  `get_player()` reports the new job). Fixed in **framework 1.0.3**, `1a6fb5a` on `next/app` (local, not pushed):
  a job mismatch during startup waits (10 s) instead of failing; `//gs c ps status` explains a stopped session.
  S1.6 passes on 1.0.3.
- 1.0.3 installed in Windower (profile `rdm_live`); the 1.0.2 install and record are in
  `FFXI-Backups\slice1\install-1.0.2-20261121\`. Test build rebuilt from `1a6fb5a` (16:09).
- Phase 2 is unblocked by Slice 1 except S1.3. The gstack pre-commit check now passes: its test map is the
  user policy `C:\Users\Jason\.gstack\projects\Grimdarts-VanadielNexus\pregate.json` (runner `py -3`;
  `python3` is the Store stub and exits 49).
- 2026-11-22: **framework 1.0.4** (`de38959`, local): the "waiting for identity" chat line is gone (Jason approved);
  a wait that runs out still prints its failure. Installed in Windower with the live `rdm_live` files as source
  (unchanged); the 1.0.3 install and record are in `FFXI-Backups\slice1\install-1.0.3-20261122\`. In-game check
  pending: a job change back to RDM should print nothing and reach Ready.
- 2026-11-22 Jason's I-32 answers: options 2 + 4, and count every stat line (details in the main checkout's test log).
