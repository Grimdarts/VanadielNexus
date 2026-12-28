# Packaged GearSwap framework contract (v1.4)

Status: **v1.4, agreed 2026-11-26** in the Step 1 Q&A (owner and Vesper's answers to Claude's Q1–Q4; Nova builds the framework side as Public Framework **1.2.0**). Sections marked *(v1.4)* are new; see "Decisions for v1.4" at the end. v1.3 was **FINAL, approved by the owner on 2026-11-26** (decision `CLAUDE-20261126-01`, D1–D10, resolved; v1.3's D1–D10 are separate from v1.1's D1–D12). It adds the
Tier 1 Universal Core from Vesper's 22-job comparison. Sections marked *(v1.3)* are new. The approved proposal
`docs/GEARSWAP-CONTRACT-V1.3-PROPOSAL.md` §2–§6 is part of this contract by reference: paths, `features`
keys, feature rules, file placement and app changes. v1.2 was **APPROVED by the owner on 2026-11-22**, with
Nova's review notes folded in. v1.2 implements the
approved direction in `docs/ALL-JOBS-GEARSWAP-SYSTEM-PLAN.md` (Vesper, 2026-11-22); where it narrows that
plan, this document wins. Sections marked *(v1.2)* are new. v1.1 was approved on 2026-11-10 (`8b60773`),
v1.0 on 2026-11-08. Any change needs the owner's OK.
v1.0 drafted by Claude on 2026-11-08 from the approved design `docs/designs/next-cycle-framework-and-compare.md`.
Draft 2 applied Nova's review of draft 1. v1.1 draft (Claude, 2026-11-10) applies the joint review of the
player controls and Nexus editing addendum (`VN-gearswap/docs/GEARSWAP-FRAMEWORK-SPEC.md`), the owner's decisions
D1–D12 (all defaults accepted), Nova's two added requirements, and Nova's review of the v1.1 draft. Changes
are listed at the end.

This contract is the boundary between the two lanes. Nova builds everything inside `gearswap/`. Claude builds
the app side (`vanadiel_nexus/`, `tests/`), the Python edit writer and the packaging, and owns this document.
Neither lane depends on anything the other builds unless it's written here.

**Relationship to v1.** `docs/GEARSWAP-DATA-CONTRACT.md` (data contract v1) stays in force for:
- the text grammar and limits
- the equipment catalog and job-set record formats
- slot values (`"Name"`, `{ref=…}`, `{empty=true}`, `{omit=true}`)
- inheritance and aliases
- settings and hotkey merge rules
- binding and readiness, including the bounded identity retry and cleanup rules

This document adds what v1 deferred: the public runtime, packaging, versions, write access, the edit
transaction and the app's read interface. Where the two disagree, this document wins for the public
framework. v1's Mote lifecycle and SMN alias sections apply only to the owner's private SMN adapter.

## Framework 1.4.0 addendum — Job Status Panel and custom modes

The approved 2026-12-20 status-panel spec adds optional payload features `status_panel` and
`custom_modes`. The reader stays on response v2 and the profile stays on schema 1.

- `jobs.<JOB>.custom_modes` maps existing mode families to ordered arrays of names. Each array holds up to eight
  active custom values. Names start with an ASCII letter, contain only ASCII letters and digits, and are 1–16
  characters long. The framework and app check for case-insensitive clashes in the family. Built-ins keep their
  original positions and custom choices follow them. `default_modes` can select an active custom value.
- The reader returns `custom_modes`, `removed_custom_modes` and `custom_mode_destinations` per job. The latter
  contains `{family, value, state, path, definition_id?}` rows with state `custom` or `removed`. A missing
  definition ID is an empty slot. The same metadata is available as
  `JobRead.framework.custom_mode_destinations`, with the complete cycle choices in `JobRead.framework.mode_order`.
- Mode sets use `engaged.<Value>`, `idle.<Value>`, `precast.WS.<Value>` and `midcast.<Value>` for Engaged,
  Idle, WS and Casting. WS and Casting prefer the more specific action variant when one has gear. Other families
  use `utility.<Family>.<Value>` as a gear layer while the custom choice is active. Empty variants fall back to
  the normal route. Custom choices have the same display and highlighting rules as built-ins.
- The Settings writer exposes `plan_add_custom_mode`, `plan_remove_custom_mode`, and `plan_restore_custom_mode`
  in `core.settings_edit`. Pass `(profile, job, family, name)` plus the usual Settings planner keywords, including
  the installed manifest's feature set. Commit the resulting plan via `commit_settings_edit`. Mutations splice
  the affected Settings arrays and use the normal snapshot, preview, journal and readback checks. Removing moves
  the name to `jobs.<JOB>.removed_custom_modes`, clears its saved default if selected, and preserves the Sets
  file. Restore appends it to the active cycle. Installed versions missing `custom_modes` in
  `framework_read.installed_features(windower_dir)` need an update before writing these keys.
- The bridge advertises `status_panel_protocol: 1`. It sends `panel,on,theme,size,see,box,job_lines` and
  `panelfont,font` inside `SMALL_ADDONS` to capable clients. The panel uses settings `status_panel`,
  `status_panel_theme`, `status_panel_size`, `status_panel_see_through`, `status_panel_box`,
  `status_panel_job_lines` and `status_panel_font`. Use the G13 font list. The panel defaults off,
  while Box and Show job lines default on. The character override key is `nexus.status_panel`.
- GearSwap provides `gs c ps panel [on|off|toggle|reset]`. The command saves a local per-character preference
  and drag position in the profile's `.live` folder. When queried on load, an explicit app character choice
  takes precedence over the local preference, which in turn takes precedence over the shared default.
  A running panel provides `nexus.status_panel` to the addon's in-game Layout. Both Layout and Clean Screen
  hide it. NIN uses the optional `job.status_lines(ctx)` hook with `settings`, `buffs` and a throttled
  `count_inventory(collector)` helper, and returns ordered `{label, value, tone}` rows.

## 1. Repository layout (owner: Nova, except where noted)

| Path | Contents |
|---|---|
| `gearswap/PlayerSystem/` | A **fresh** public tree. Not a move of `staging/` |
| `gearswap/PlayerSystem/core/` | `managed_data.lua` reused as the shared public reader/resolver. Lifecycle, ownership, eligibility and checked Windows file reads selectively adapted from staging. Dispatch on native callbacks |
| `gearswap/PlayerSystem/jobs/` | Maintained job logic: `RUN.lua`, `SCH.lua`, `RDM.lua`, `BLU.lua` this cycle. *(v1.2)* All 22 jobs in the four waves of §14 |
| `gearswap/PlayerSystem/modules/` | Optional, off-by-default modules. The controls/G13 module (§11) is Phase 2 Should. The LCD applet lives in the app, not here (§12) |
| `gearswap/PlayerSystem/manifest.lua` | Framework manifest (section 3) |
| `gearswap/examples/` | Starter profile files (section 9) |
| `gearswap/tests/fixtures/` | Shared fixture profiles. Both lanes' tests read them; only Nova edits them |
| `gearswap/tests/` | Nova's Lua and Python tests for the framework |
| `staging/gearswap/` | Kept intact, with its SMN adapter and its existing consumers (`tests/core/test_gearswap_lifecycle.py`, `tests/core/test_gearswap_profile_files.py`, `tests/test_gearswap_smn_integration.py`). The staged SMN host remains an offline integration proof. Not packaged |

Packaging (owner: Claude): `VanadielNexus.spec` bundles only `gearswap/PlayerSystem/` and `gearswap/examples/`.
Nothing under `gearswap/tests/` or `staging/` ships.

## 2. Installed layout in the player's GearSwap folder

Paths are relative to `Windower/addons/GearSwap/data/`. This keeps v1's names.

| Path | Owner | Install / update rule |
|---|---|---|
| `PlayerSystem/**` | Maintained | Replaced on update under section 6 |
| `PlayerProfiles/<profile>/Profile.lua` | Player | Created once by Nexus; never overwritten |
| `PlayerProfiles/<profile>/Equipment.lua`, `Sets/<JOB>.lua`, `Settings.lua`, `Hotkeys.lua` | Player | Created once from examples; never overwritten |
| `PlayerProfiles/<profile>/Controls.lua` | Player | Optional. Created only when the player enables the controls module (§11); never overwritten by install or update |
| `PlayerProfiles/<profile>/.live/state.json` | Maintained runtime | Written only by the running framework (§10). Never written by Nexus; never backed up or migrated |
| `<Character>_<JOB>.lua` (job entry) | Player, generated | Created only under the entry rules below. Never overwritten, renamed or deleted |

**Entry rules.**
- Before creating an entry, use GearSwap's directory-first discovery order to report the current and the
  proposed automatic winner for that character and job.
- Skip creation if the proposed entry would be shadowed, would replace the effective incumbent, or conflicts
  with an existing character/job entry. The player resolves conflicts explicitly. Nexus never renames or
  deletes a player's file.
- Create eligible entries exclusively (fail if the file appeared meanwhile), then verify the resulting winner.
- **Known limit:** automatic entry names contain no server ID, so one GearSwap installation can't auto-select
  separate generated entries for the same character name and job on different worlds.

**Entry binding.** The generated entry binds `profile_id`, `character`, a positive integer server ID and `job`
to the maintained bootstrap at the exact GearSwap data path. Before publishing readiness, the bootstrap:
- validates the literal `Profile.lua` (strict validator, section 7)
- requires its `profile_id` to match the folder and the entry
- requires the job in its `jobs` list
- requires character, server and main job to match the live identity

v1's bounded retry and cleanup rules apply. The documented server field (`windower.ffxi.get_info().server`)
still needs an in-game check on the supported Windower runtime; it is part of the owner's slice 1 in-game check.

**Profile.lua** (`kind = "profile"`, `schema = 1`): `profile_id`, `character`, `server` (positive integer),
`created_by = "nexus"`, `framework_version` it was created with, `jobs` (list).
This file identifies the profile. It **does not** grant write access on its own (section 5).

## 3. Versions and manifest

There are two independent version numbers:

- **Framework version** (semantic, e.g. `1.0.0`): the release of maintained code, in `PlayerSystem/manifest.lua`.
- **Data schema version** (integer `schema` in each data file): the format of player data. It changes only
  when the data format changes. A framework release lists which schema versions it reads.

`manifest.lua` is a literal table, read with a strict validator (section 7):
- `schema = 1`, `kind = "framework_manifest"`
- `framework_version`
- `reads_schema = {1}`
- `files` = map of relative path → SHA-256 of each maintained payload file
- *(v1.3)* `features` = the Tier 1 feature IDs this framework runs. The app offers a Tier 1 toggle,
  destination or command only when the installed manifest declares that ID (same gate as `addon_operations`)
- *(v1.4)* Framework **1.2.0** declares 44 IDs in `features`:
  - the 12 v1.1.0 IDs (`elemental_belt`, `kiting`, `lockstyle`, `lugra`, `macros`, `moonshade`, `no_swap_gear`,
    `received`, `sleep_wakeup`, `th`, `town_idle`, `transport_lock`);
  - 10 shared IDs: `aftermath`, `ammo_tp_guard`, `ammo_warning`, `cp`, `dw_receiver`, `enchantment`,
    `required_gear`, `skillchain_observer`, `utsu_guard`, `weakness`;
  - 22 lowercase job IDs, `blm` … `whm`. A job ID gates that job's own record (`jobs.PLD.features.pld`), its
    `jobs.<JOB>.default_modes` and any job-only route the app offers.

  A `settings_schema` row (§7) names its gating ID in `feature`; without one, the ID is the leaf's top-level
  key. Done at integration Step 4 (2026-11-26): the app merged Nova's `d139d72` payload, ships
  `'1.2.0': '77e8eeea…7b23'` in `TRUSTED_MANIFESTS` and moved 1.1.0's hash (`137c0ea…`) into `PRIOR_MANIFESTS`.

The manifest is not trusted on its own. The app verifies it against trusted package metadata it ships
(outside the manifest itself) for that framework version. The app uses the verified manifest to detect the
installed version, detect hand edits to maintained code and verify an install by reading the files back.

## 4. Public runtime (owner: Nova)

- Use native GearSwap callbacks for action and state handling, including `self_command` and
  `sub_job_change` where needed. No Mote-Include, no Mote globals or sidecars.
- Handle interruptions in `aftercast` and ranged actions in the normal action callbacks.
- Use owned Windower events or timers only where needed for readiness, teardown or scoped state handling.
- Set paths keep Mote names (`idle`, `engaged`, `precast.FC`, `midcast.Cure`, `precast.WS["Savage Blade"]` …),
  so copied advice still maps onto them.
- **Gear selection** chooses from declared paths in a documented order. Inputs: action, target, buffs,
  day/weather, subjob and profile modes. It never invents or picks gear from inventory at runtime. Every gear
  choice is explainable as "these paths, in this order". Examples this cycle: RDM day/weather pieces and RUN's
  Embolden cape become declared overlays; SCH Arts/stratagem routing and BLU spell-family routing with Chain
  Affinity or Efflux overlays use the same model.
- Omitted slots contribute no equip request. Explicit empty requests unequip.
- Player-triggered commands (for example SCH's Arts/stratagem commands) stay separate from gear selection.
  Legacy action chains, announcements and addon calls are classified separately before being carried forward.
- Resolved definitions are read-only at runtime (v1). Temporary combinations are working copies.
- Required data errors stop initialization with the file, set and slot named (v1). No fallback to example
  gear or another profile.
- Personal content is not in public defaults: character names, the owner's gear file, legacy augment libraries,
  The owner's private G13 aliases and Logitech M-buttons, HUD, F-key binds, macro books, lockstyle, addon
  integrations. Optional modules are off by default, and each one cleans up only the binds and resources it
  owns. (The public controls module in §11 is a separate, opt-in replacement, not the owner's private content.)

### Route order (v1.1)

For one equip event the framework builds the request in this order:

1. **Base:** the action base path (`precast.*`, `midcast.*`, `precast.WS[...]`) or, out of action, the status
   base (`idle`, `engaged`).
2. **Mode variant:** if a mode selects a variant of that family and the variant path is declared
   (`midcast.Enfeebling.Accuracy`, `engaged.Accuracy`, `idle.Defensive`, `precast.WS["X"].Accuracy` …), the
   variant **replaces** the base. A variant is a complete set; sparseness comes from static `bases`
   inheritance, not runtime layering. An undeclared variant falls back to the base. WS mode is independent of
   Engaged mode.
3. **Overlays:** qualifying declared overlays (target, buffs, day/weather, subjob), later wins per slot.
4. **Locks and player disables:** applied per slot as filters (below).

Modes no longer apply last. (This changes the order in spec line 23; the owner decision D3.)

### Slot precedence and locks (v1.1)

Highest first, per slot:

| # | Rule | Slots |
|---|---|---|
| 1 | The player's own native `gs disable` / `enable`. The framework never calls native disable/enable for its locks, and honors native disables (GearSwap queues an equip to a disabled slot until enable) | Any the player disabled |
| 1a | *(v1.3)* **No-swap hold:** an item from `features.no_swap_gear.items` that is currently worn keeps its slot until it's unequipped or you zone. The framework never equips these items itself | The slot holding the item |
| 2 | **Weapon Lock:** automatic swaps never write these slots. A deliberate Weapon Set selection writes them for that swap and leaves the lock on | `main`, `sub`, `range`; `ammo` only when the selected Weapon Set specifies ammo (D4) |
| 2a | *(v1.2)* **Doom hold:** while Doom is active, `utility.Doom` wins in the slots it specifies | Slots `utility.Doom` specifies, excluding Weapon Lock slots |
| 2b′ | *(v1.3)* **Sleep wake-up:** while asleep and every guard passes (not charmed, HP ≥ floor, no damage-over-time, no Doom), `utility.SleepWakeUp` wins in the slots it specifies. Stoneskin is cancelled first (0x0F1). Off by default (D1) | Slots it specifies, excluding Weapon Lock and Doom-hold slots |
| 2b | *(v1.2)* **Crisis defense:** while terror, petrification, sleep or stun is active, the crisis set wins in the slots it specifies | Slots the crisis set specifies, excluding Weapon Lock and Doom-hold slots |
| 3 | **Defense Lock:** the selected defensive set is applied after the route and wins only in the slots it specifies (D5). Fast Cast and other action gear still apply in slots it leaves unspecified | Slots the defensive set specifies, excluding Weapon Lock slots |
| 3a | *(v1.3)* **Received sets:** during a party member's cast on you (or an AoE cast in range), the matching `utility.*Received` / `utility.Sheltered`. Only out of your own action; Defense Lock wins (D6) | Slots it specifies, excluding all rows above |
| 4 | Action route (steps 1–3 above). *(v1.3)* Overlay order in step 3: elemental belt → `overlay.MaxTP` → `overlay.Lugra` → `utility.TH` | Any not blocked above |
| 5 | Status route, re-equipped after the action and whenever a mode or lock changes out of action. *(v1.3)* `idle.Town` replaces `idle` like a mode variant; `utility.Kiting` is the last status overlay (idle only unless `kiting.engaged`, D7) | Any not blocked above |

Rows 1a, 2b′ and 3a are new in v1.3. Like 2a/2b they come from live state, so Apply Now keeps them.

Rows 2a and 2b are new in v1.2 (see "Built-in protections" below). Like the other locks they are filters in
the framework's own apply step and never call native `disable`.

Locks are filters inside the framework's own apply step. Weapon Sets are declared paths (`weapons.<Name>`)
and appear in `destinations[]` (§7).

- **Restore with a Weapon Set selected.** With Weapon Lock off, action sets may swap weapons. On status
  restore the selected Weapon Set supplies the slots it specifies, above ordinary status gear and subject to
  Defense Lock and native disables.
- **Deliberate Weapon Set change.** It bypasses the framework's Weapon Lock for that one request, leaves the
  lock on, and still honors native disables.
- Omitted slots contribute no request; explicit empty requests unequip.
- **Refresh safety.** A refresh (§10) that would remove the selected Weapon Set, or a set an enabled lock
  needs, is rejected; the active revision and session selections stay.

### Session state (v1.1)

Modes, locks, the selected Weapon Set, the controls page and *(v1.2)* the item-reactions switch live in the
**session**, not in the prepared candidate. A refresh (§10) swaps only the candidate and keeps session state. A load, `gs reload` or main-job
change starts from defaults (unchanged from v1.0).

### Reading files while Nexus writes (v1.1)

On Windower 4, the Lua reader uses bounded binary reads of the declared profile inputs. Its handles can
coexist with in-place writers, so bytes can change during a read. The app writer’s native handle,
verification, and recovery requirements in §5 still apply.

**Startup and reload.** Read all declared inputs twice, reopening each file for the second pass. Compare
the two complete sets of buffers byte for byte before preparing the candidate. If any input differs,
discard both passes and retry the full pair on a later callback within the same preparation deadline.
Prepare the candidate directly from the second set of buffers after a match. Matching passes detect
changes observed between reads. A partial write that pauses across both passes can still produce
matching bytes.

**Live refresh.** Compute the revision digest from the complete buffers used to prepare the candidate.
Reject a mismatch as specified in §10.

**I/O failures and retry.** Preserve the profile-relative file, failing operation, and Lua error code
and message. An `EACCES` (`13`) from open or read can mean transient contention or persistent access denial.
Treat it as eligible for bounded retry without assigning a native Windows cause. Keep missing required
inputs, other I/O failures, and invalid profile data distinct. A failed read must never become an empty
input.

On an eligible failure, close the handles, discard the attempt’s buffers, and retry on a later callback.
All retries share one deadline of about two seconds from the start of preparation, including retries for
differing startup or reload reads. Use a verified monotonic elapsed-time source. On the verified Windows
LuaCore build, `os.clock()` can supply that clock with checks for invalid or backward samples. If the
deadline expires or the clock becomes unavailable, end the attempt and report the affected file and last
failure. Startup or reload fails with that diagnostic. Live refresh rejects the request and retains the
active candidate and session state.

### Built-in protections (v1.2)

These are standard in every public job. Each is on by default and each has its own switch in `Settings.lua`
(`protections.<name> = false` turns it off). They only change gear, cancel the player's own buffs at the
player's own action, or stop a ranged attack; none of them starts an action. Each says once in chat when it
can't work (missing set, missing addon) and then stays quiet until the next load.

| Name | Trigger (native callback) | Behaviour |
|---|---|---|
| `crisis_defense` | `buff_change` gain/loss of terror, petrification, sleep, stun | While any of the four is active, the **crisis set** applies at row 2b: the selected Defense Lock set if one is selected, otherwise `engaged.Defensive` when engaged or `idle.Defensive` otherwise. If none of those is declared, the protection does nothing and prints one chat line per load (Q6). When the last of the four clears, the normal status route is re-equipped once |
| `doom_hold` | `buff_change` gain/loss of doom | While Doom is active, the declared `utility.Doom` set applies at row 2a and holds its slots against every route. No `utility.Doom` declared → nothing happens. It equips gear only; using Holy Water is an item reaction (below) |
| `buff_cancel` | `precast` / `midcast` of the player's own action | Cancels Sneak when the player uses Spectral Jig (and, when `buff_cancel.monomi = true`, before Monomi: Ichi). On Utsusemi: Ichi with Copy Image active, cancels Copy Image at the midcast check so Ichi can land. It cancels natively from Lua with an outgoing 0x0F1 packet (`windower.packets.inject_outgoing`); no external addon is needed; if packet injection is unavailable it does nothing and warns once per load
(amended 2026-11-22, the owner). Ni→San stays manual until it is verified live (owner's 2026-11-22 NIN decision) |
| `ammo_guard` | `precast` of `RA` and ranged WS | `Settings.lua` `protected_ammo` lists ammo names (starter list: Hauksbok Arrow, Hauksbok Bullet, Animikii Bullet). Protected ammo **never** fires on an RA or a ranged WS (Q4). The framework never equips it for either; if it is already in the ammo slot, or the resolved set would equip it, the RA or ranged WS is cancelled (`cancel_spell`) and chat says why. No set or mode overrides this; the player removes a name from `protected_ammo` to allow it |

Rows 2a/2b follow the other lock rules: native disables still win, Weapon Lock slots are never written, the
status restore after an action includes them while their debuff is active, and an Apply Now refresh (§10)
keeps them because they come from live buffs, not the candidate. Gear can change while asleep, stunned,
terrified or petrified: those debuffs stop the character's actions, not equipment changes (Q5, confirmed by
The owner 2026-11-22), so crisis defense works in all four states and no live check is needed for it.

### Item reactions (v1.2; opt-in)

Self-debuff item reactions are the one public feature that starts an action for the player, so they are
**off** and the player turns them on each session.

- Switch: `gs c ps toggle reactions` (or the matching Nexus button, sent over the existing `GS|` relay).
  The switch is **session state** (§4 "Session state"): it starts **off** on every load, login, `gs reload`
  and main-job change, and an Apply Now refresh (§10) keeps it as it is. The saved per-reaction settings stay.
- A reaction yields to any observable player-initiated action: a `precast` the reaction didn't start, or a
  player action command (`gs c …`, a controls key). Either drops a waiting reaction.
- Reactions and order: Doom → Holy Water first, then Paralysis → Remedy, Silence → Echo Drops, Blindness →
  Eye Drops, Poison → Antidote (owner, 2026-11-18). One item at a time; recheck the debuff and the item count
  before each use. An unavailable item moves down the list; the next check starts from the top.
- Only between actions (`not midaction()`). A player action drops any waiting reaction; a reaction that has
  already started finishes normally. Turning reactions off clears anything waiting.
- A failed use gets one retry after a short pause, then is reported once and paused until its debuff clears
  and comes back or the player toggles reactions off and on. Holy Water keeps going while Doom stays after a
  *completed* use; only failed uses count toward the retry limit.
- **Paralysis exception:** when the game confirms Paralysis blocked this specific Remedy attempt, that is a
  temporary block, not a failure; Remedy stays eligible on a paced recheck. This needs evidence tying the
  Paralysis result to the attempt; until that is verified live, a block counts as an ordinary failure.
- Excluded from public `PlayerSystem`: buff upkeep timers, rune loops, auto-attack/auto-WS and any other
  loop that plays the character. Those stay in the private repository.

### Emergency HP Recovery (v1.4.8)

Opt-in, off by default, approved 2026-12-28. Nexus saves one switch and one HP threshold
(1–100%, default 40%) per eligible main job in `Settings.lua` under
`jobs.<JOB>.features.emergency_hp_ws`. Apply activates saved changes without a reload.
The app offers the controls when the installed manifest declares `emergency_hp_ws`.

- Sanguine Blade requires 300 Sword skill. WAR, RDM, PLD, DRK, BLU and RUN qualify as main or
  support jobs. THF, BST, BRD, RNG, SAM, NIN, DRG, COR and DNC reach 300 Sword skill at level 99
  and need one of those six support jobs. Windower must report weapon skill 47 for the equipped
  sword and current job combination.
  [Sanguine Blade](https://ffxi.gamerescape.com/wiki/Sanguine_Blade) · [Sword skill caps](https://ffxi.gamerescape.com/wiki/Sword_Skill#Job_Ratings)
- On DRK, the same setting can use Catastrophe when Windower reports weapon skill 105. Apocalypse,
  Bec de Faucon in Dynamis, and a charged Crisis Scythe grant the skill. Catastrophe restores HP
  based on the damage it deals. Both skills can damage undead but recover no HP from them.
  Windower's target data does not reliably identify undead, so the setting explains that limit.
  [Catastrophe weapons](https://ffxi.gamerescape.com/wiki/Catastrophe) ·
  [Catastrophe HP recovery](https://www.ffxiah.com/forum/topic/57318/prime-ws-information-testing-discussion/27/) ·
  [Windower target fields](https://github.com/Windower/Lua/wiki/FFXI-Functions#windowerffxiget_mob_by_idid)
- While enabled and engaged, check up to twice per second. Require positive HP at or below the
  threshold, at least 1,000 TP, and a living monster in melee range, including its model size.
  Blocking ailments and actions in progress suppress the check. Observable player actions and
  queued item reactions take priority. After a send, wait at least three seconds and recheck all
  conditions before trying again.
- Both skills use normal precast and respect Weapon Lock. The reaction only uses the skill
  available with the player's current weapon.

### Tier 1 Universal Core (v1.3)

Framework **1.0.16** first fixes the six routing bugs Vesper found (D8). Framework **1.1.0** adds Tier 1.
Data `schema` stays 1 and `response_version` stays 2 (additive only).

- **Paths** (`Sets/<JOB>.lua`, all optional): `idle.Town`, `utility.Kiting`, `utility.SleepWakeUp`,
  `utility.PhalanxReceived`, `utility.RefreshReceived`, `utility.CursnaReceived`, `utility.CureReceived`,
  `utility.Sheltered`, `utility.TH` (THF's current TH paths become its aliases), and the new **`overlay`**
  family: `overlay.Hachirin`, `overlay.Orpheus`, `overlay.MaxTP`, `overlay.Lugra`.
- **`Settings.lua` `features` block:** flags and numbers for each feature, per-job `lockstyle`/`macros`
  numbers, `no_swap_gear.items` and `moonshade.tp_bonus`. **`Profile.lua` gains nothing.**
- **Session toggle:** `gs c ps toggle kiting`. It starts off on every load, like reactions. TH is a profile
  mode for any job that declares `utility.TH`.
- **Opt-in, default off:** sleep wake-up (D1), observe-only `0x015` movement detection (D2), lockstyle and
  subjob macro switching (D3; these move out of v1.2's "personal content" list as empty-by-default public
  options), and TransportLock (D4; it cancels the first Warp/Escape/Retrace/Teleport/Recall cast, same shape
  as `ammo_guard`).
- **Packets are observe-only.** Tier 1 reads the `action` (0x028), 0x076 and outgoing 0x015 events and
  never blocks, modifies or re-injects a packet. 0x0F1 buff cancel stays the only injected packet.
- **Vesper's fixes (approved with D1–D9):**
  - Helix never gets `overlay.Hachirin`.
  - Orpheus uses edge-to-edge distance (minus both model sizes; Nova confirms live).
  - Received sets also fire for AoE (`-ra`, Curaga, Cura) or Accession casts within 10′ of the target.
  - `overlay.MaxTP`'s earring goes into whichever ear held Moonshade, and is skipped if it's already in the
    other ear.
- **Still excluded:** AutoWS, AutoStun, AutoNuke, AutoDefense, AutoAcceptRaise, AutoSave/High Jump,
  `0x015` position freeze, MoveCastWindow, disarm auto-rearm, Auto-Presto and the warp/XP ring sequencer.

### Framework 1.2.0 public scope (v1.4)

Nova's `VN-gearswap/docs/GEARSWAP-1.2.0-PUBLIC-PLAN.md` is the route, mode and settings list for 1.2.0 and is part
of this contract by reference, with the answers below. Data `schema` stays 1 and `response_version` stays 2
(additive only). New records are typed, closed and optional; a profile without them reads exactly as before.

- **Weapon and variant routes (Q2).** 1.2.0 adds `DRK` `Weapon = {Scythe, Greatsword}`, `SAM`
  `Weapon = {Masamune, Dojikiri}`, `RNG` `precast.RA.Gastraphetes.{Flurry0, Flurry1, Flurry2}`, `BLM`
  `midcast.Elemental.Comet.MagicBurst`, and `NIN` `precast.WS.Blade: Jin` and `precast.WS.Blade: Ku`, so the
  T7 guide groups that vary by weapon or stance map to their own destination (`guide_destinations.json`, Step 3).
- **Dispelga and Weapon Lock.** `FC/MC.Dispelga` equips Daybreak automatically whenever Weapon Lock is **off**
  (`shared.features.required_gear.allow_weapon_swap = true`, the default). With Weapon Lock **on**, the cast is
  stopped with a chat warning instead. The same rule covers the other required-item routes (Impact cloak, BRD
  Marsyas/Loughnashade). With `allow_weapon_swap = false` the route never swaps a weapon.
- **COR `RollMode`** defaults to `Adaptive`: `cor.roll_tp_ceiling = 300`, idle only, and the temporary weapon
  is restored on message `429` or after `roll_restore_timeout`. `PreserveTP` never swaps; `AllowSwap` swaps
  regardless of TP but still respects explicit slot locks.
- **G13 overlay (Q1).** `modules/g13_overlay.lua` shows the keypad only while Controls is enabled. The mode
  default stays `always`, and `Alt+F12` still cycles it once Controls is on.
- **Stale jobs in `Settings.lua`.** A `jobs.<JOB>` entry for a job that is not in `Profile.lua`'s `jobs` is
  skipped (not validated, not applied) instead of failing startup, and the reader lists it in
  `stale_settings_jobs` (§7). The app tells the player plainly and never writes to such an entry.
- **New commands.** `gs c ps enchant <item>` (one bounded use of an item in the closed
  `enchantment.allowed_items` list) and the per-job mode axes (`gs c ps mode <Mode> [<Value>]`). The command
  arity table gains `['ps.enchant'] = {1,1}` and the one-shot job commands `ps.step`, `ps.rune`, `ps.qd`,
  `ps.ready`, `ps.pact` and `ps.ninjutsu`, each `{1,1}` (§11).

### Framework 1.2.23 additions (approved in VESPER-20261208-02)

Batch 2 (all-jobs + RDM, SCH, BLM, WHM). Data `schema` stays 1 and `response_version` stays 2 (additive only).

- **New destinations:**
  - All jobs: `overlay.Fotia` (sparse overlay laid onto physical weapon skills).
  - `WHM`: `engaged.DW`, `engaged.DW.Accuracy`, `engaged.DW.Defensive`.
- **New shared feature & command:**
  - `shared.features.unpack.enabled` (bool, default `false`): enables manual hotkey/G13 command `gs c ps unpack <item>` (`ps.unpack`, arity `{1,1}`) to open one ammo pouch, quiver, or toolbag.
- **New live per-job settings (projected in `settings_schema`):**
  - `RDM`: `rdm.quick_magic` (bool, default `true`), `rdm.self_phalanx_upgrade` (bool, default `false`), `rdm.enfeeble_timers` (bool, default `false`).
  - `BLM`: `blm.seidr_mpp` (int 0–100, default `0`), `blm.quick_magic` (bool, default `true`), `blm.mana_wall_hold` (bool, default `false`).
  - `WHM`: `whm.paralyna_no_swap` (bool, default `false`), `whm.devotion_min_hpp` (int 0–100, default `0`).
- **Behavior extensions (no new modes):**
  - All jobs: `elemental_belt` extended to Blue Magic nukes, Dark Magic (`Drain`/`Aspir`/`Absorb-*`), Divine Magic (`Banish`/`Holy`), and RUN `Lunge`/`Swipe`; `moonshade` `MaxTP` counts `Warcry`, `Fencer`, and `Sekkanoki`; `DWTier = Auto` falls back to estimating Dual Wield from active Haste, March, Embrava, and Mighty Guard when neither GearInfo nor HasteInfo is running.
  - `RDM`: `precast.FC.QuickMagic` on utility spells (never on Magic Bursts); optional self-cast `Phalanx II` → `Phalanx`; optional `Timers` addon countdown bars for Sleep, Bind, Break, and Gravity.
  - `SCH`: `idle.Sublimation` lays over `Idle = Refresh` as well as `Idle = Normal` (never `Defensive`).
  - `BLM`: `DeathMode = Single | Lock` uses `idle.Death` while idle and `Single` auto-resets to `Off` after Death completes; `buff.Mana Wall` held across precast, Cure, Stoneskin, Aquaveil, and Enhancing (and WS/JA when `mana_wall_hold` is on); low-MP `midcast.Elemental.Seidr` and optional `precast.FC.QuickMagic`.
  - `WHM`: `precast.FC.QuickStatusRemoval` on `-na` spells (skipped on `Erase` and while `Divine Caress` is active); `CureMode = Melee` holds weapons while idle; optional anti-blink `Paralyna` while paralyzed and minimum-HP `Devotion` guard.

### Framework 1.2.24 additions (approved in VESPER-20261208-02)

Batch 3 (review fix #0 + BLU, BRD, GEO, SMN). Data `schema` stays 1 and `response_version` stays 2 (additive only).

- **New destinations:**
  - `BLU`: `midcast.BlueMagic.Stun.Accuracy`, `engaged.DW`.
  - `GEO`: `engaged.DW`.
- **New mode:**
  - `BRD`: `SIRD` (`Off`, `On`) laying `midcast.SIRD` over songs.
- **New command:**
  - `SMN`: `gs c ps siphon` (`ps.siphon`, arity `{0,0}`), manual hotkey/G13 shortcut gated by `smn.siphon_command` (default `false`) that summons the spirit matching current weather/day element, uses `Elemental Siphon`, and releases it.
- **New live per-job settings (projected in `settings_schema`):**
  - `BLU`: `blu.replace_stoneskin` (bool, default `false`), `blu.crowd_control_timers` (bool, default `false`), `blu.spellset_macros` (map of spellset -> `{book, set}`, default `{}`).
  - `BRD`: `brd.auto_pianissimo` (bool, default `false`), `brd.song_timers` (bool, default `false`).
  - `GEO`: `geo.blaze_hold` (bool, default `false`), `geo.entrust_self_guard` (bool, default `true`), `geo.active_luopan_notice` (bool, default `true`), `geo.pet_max_distance` (int, default `50`).
  - `SMN`: `smn.lag_retry` (bool, default `false`), `smn.avatar_macros` (map of avatar -> `{book, set}`, default `{}`), `smn.siphon_command` (bool, default `false`).
- **Behavior extensions:**
  - Core: `tier1.lua` caches `lookup_item` rows (hits and misses) by lowercase name per load so Fencer TP-cap checks do not rescan `res.items` on every weapon skill; `tier1.lua` exposes `request_macro` to reuse the existing `/macro book` -> `/macro set` path for `spellset_macros` and `avatar_macros`.
  - `BLU`: wires `FastRecast` (`Feather Tickle`, `Reaving Wind`, `Osmosis`), secondary Physical (`INT`, `MND`, `CHR`, `HP`) and Magical (`MND`, `CHR`, `VIT`, `DEX`) stat sets, `Stun.Accuracy`, and `engaged.DW` alongside `DWTier`; optional midcast Stoneskin cancel on `Diamondhide` / `Magic Barrier`; optional `Timers` addon countdown bars for `Dream Flower`, `Soporific`, `Sheep Song`, `Yawn`, and `Entomb`; optional macro book/set switch on Nexus G13 `azuresets.load`.
  - `BRD`: `BattleMode` (`PreserveTP` vs `Normal`) controls whether song-duration `main`/`sub` weapons may swap in while engaged (instruments in `range` still equip); optional `auto_pianissimo` via `precast_intercept` on party-targeted buff songs (skipped if Pianissimo is active, on recast, or amnesic); optional `song_timers` (`Timers` addon) counting base duration (120s buff songs, 30s Lullaby, 120s Elegy, 60s Requiem/Threnody, 180s Nocturne), instrument duration bonus (`Marsyas` +50%, `Gjallarhorn`/`Loughnashade` +40%, `Daurdabla`/`Miracle Cheer` +30%, `Blurred Harp +1` +20%, `Blurred Harp`/`Linos` +10%), `Troubadour` (×2 duration), and `Soul Voice` (`[SV]`) / `Marcato` (`[Marcato]`) bar tags.
  - `GEO`: `idle.Indi` and `idle.Pet.Indi` while `Colure Active` (buff 612) is up; optional `blaze_hold` holding Blaze of Glory hands until the Luopan spawns; `utility.LockedEnfeebles` fallback when `head` is disabled; self-targeted `Entrust` guard (`entrust_self_guard`, default on); active/out-of-range Luopan chat warning (`active_luopan_notice`, `pet_max_distance`); `engaged.DW` for `/NIN` and `/DNC`.
  - `SMN`: `pet_midcast.Physical.AM3` while Nirvana Aftermath Lv.3 (buff 272) is active; `pet_midcast.Rage.AstralFlow` on Astral Flow pacts; optional `lag_retry` re-applying pet midcast gear once 0.5 s later if still pending; optional `avatar_macros` on avatar summon and manual `ps siphon` command.

### Framework 1.2.25 additions (approved in VESPER-20261208-02)

Batch 4 (melee jobs: WAR #14, DRG #21-#24, PLD #7-#9, RUN #11-#13, DRK #17, SAM #18-#19, MNK #25; items #10, #20, and #26 skipped pending `NOVA-20261209-01`). Data `schema` stays 1 and `response_version` stays 2 (additive only).

- **New destinations:**
  - `SAM`: `utility.Meikyo`, `precast.WS.AttackCapped`, and named `AttackCapped` variants (`Tachi: Fudo`, `Tachi: Shoha`, `Tachi: Kasha`, `Tachi: Gekko`, `Tachi: Jinpu`).
- **New mode value:**
  - `SAM`: `WS` adds `AttackCapped` (`Normal`, `Accuracy`, `AttackCapped`; `Normal` remains default), laying `AttackCapped` WS gear over the base WS set (named variant or generic `precast.WS.AttackCapped`).
- **New command:**
  - `RUN`: `gs c ps rune cycle` (`run.rune.cycle`, arity `{0,0}`; also reachable via `ps.rune` with arg `cycle`), stepping selected rune element `Ignis` -> `Gelus` -> `Flabra` -> `Tellus` -> `Sulpor` -> `Unda` -> `Lux` -> `Tenebrae` -> `Ignis` without casting.
- **New live per-job settings (projected in `settings_schema`):**
  - `WAR`: `war.stance_cancel` (bool, default `false`).
  - `PLD`: `pld.latch_seconds` (int, default `8`), `pld.rampart_sird_merits` (bool, default `false`).
  - `RUN`: `run.rayke_gambit_timers` (bool, default `false`).
  - `DRK`: `drk.drain_aspir_downgrade` (bool, default `false`).
  - `SAM`: `sam.meikyo_hold` (bool, default `true`), `sam.meikyo_cancel_low_tp` (bool, default `false`).
  - `DRG`: `drg.dismiss_guard` (bool, default `false`), `drg.spirit_bond_cancel` (bool, default `false`).
  - `MNK`: `mnk.boost_grace` (int, default `3`), `mnk.boost_warcry_guard` (bool, default `false`).
- **Behavior extensions:**
  - Core: `bootstrap.lua` passes `now` in `action_context`, calls optional `job.tick(now)` in `host.tick` (reusing the `host.now()` deadline pattern for short holds), calls `job.reset()` on `zone change`, supports `job.filtered_intercept` in `filtered_action`, and restores gear immediately when `routing.buff_cancel` returns `'cancelled'`.
  - `WAR`: optional `stance_cancel` via `routing.buff_cancel` cancels Berserk (56) on Defender and Defender (57) on Berserk.
  - `PLD`: Blue Magic enmity spells (`Jettatura`, `Blank Gaze`, `Geist Wall`, `Sheep Song`, `Soporific`) equip `midcast.Enmity` in Normal casting mode and layer `midcast.SIRD` in SIRD mode; `CureCheat = Latch` holds `idle.MaxHP` / `engaged.MaxHP` for `latch_seconds` after an uninterrupted self-Cure; optional `rampart_sird_merits` skips both `midcast.SIRD` and `midcast.Phalanx.SIRD` while Rampart (623) is active.
  - `RUN`: `Vivacious Pulse` widens its `Status` hood trigger to include Petrification (7), Disease (8), Curse (9/20), and Plague (31); `ps rune cycle` / `run.rune.cycle` cycles selected rune; optional `rayke_gambit_timers` starts `Timers` countdown bars for `Rayke` (30s base + 5s with Futhark Boots) and `Gambit` (60s base + 10/12/14/16s with Runeist Mitons) and clears them on target defeat (`action message` 6/20).
  - `DRK`: optional `drain_aspir_downgrade` via `precast_intercept` and `filtered_action` cancels on-recast `Drain III` / `Drain II` / `Aspir II` and sends the highest ready lower tier (`Drain II` -> `Drain`, `Aspir`), leaving the cast untouched if no lower tier is ready.
  - `SAM`: `utility.Meikyo` holds Meikyo Shisui feet across idle, engaged, and action swaps while Meikyo Shisui (54) is active (`meikyo_hold`, on); optional `meikyo_cancel_low_tp` cancels buff 54 via `routing.cancel_buff` after an uninterrupted WS when TP < 1000; `WS = AttackCapped` layers PDL gear over base WS sets.
  - `DRG`: `midcast.HB_Trigger` equips on midcast when player HP% is within trigger threshold, raising thresholds from 50%/33% to 65%/45% when `HB_Trigger` is filled; optional `dismiss_guard` blocks `Dismiss` when wyvern HP < 100% with a chat warning; `precast.WS.Stardiver.DayBonus` layers over `Stardiver` on Earth (3), Light (6), and Dark (7) days; optional `spirit_bond_cancel` cancels active Spirit Bond (619) and cancels the JA on second press so it is not reapplied.
  - `MNK`: `boost_grace` holds `idle.Boost` / `engaged.Boost` for `boost_grace` seconds after an uninterrupted Boost until the buff arrives or expires; optional `boost_warcry_guard` prints a chat warning on Boost/Warcry conflicts without cancelling either ability.

### Framework 1.2.26 additions (approved in VESPER-20261208-02 and NOVA-20261209-01)

Batch 5 (final framework batch: Batch 4 leftovers PLD #10, SAM #20, MNK #26; plus THF #27-#29, NIN #30-#31, DNC #32-#34 + `closed_position` reader fix, RNG #35-#37, COR #38-#41, BST #66-#68, PUP #69-#72). Data `schema` stays 1 and `response_version` stays 2 (additive only).

- **New destinations:**
  - `SAM`: `precast.WS.Proc` (sparse).
  - `THF`: `precast.FC.Utsusemi` (sparse), `midcast.Utsusemi` (sparse).
  - `NIN`: `precast.WS.Proc` (sparse).
  - `BST`: `utility.FallbackShield` (sparse).
- **New modes / mode values:**
  - `THF`: `Ambush` (`Off`, `On`; default `Off`) laying `engaged.Ambush` while engaged.
  - `COR`: `RollGear` (`Normal`, `Duration`, `Recast`; default `Normal`), `WS` adds `HighBuff` and `PDL` (`Normal`, `Accuracy`, `HighBuff`, `PDL`), and `Flurry` adds `Auto` as default (`Auto`, `Flurry0`, `Flurry1`, `Flurry2`) so `Flurry0` forces 0-Flurry gear.
- **New command:**
  - `PUP`: `gs c ps maneuver` (`ps.maneuver`, arity `{0,0}`), manual hotkey/G13 command gated by `pup.maneuver_command` (default `false`) that reads cached incoming `0x063` (order 9) maneuver timers on keypress, refuses when timers are missing or 3 maneuvers are already active, and refreshes the shortest active maneuver once (no background loop). Needs app hotkey/G13 catalog support (queued for Nova).
- **New live per-job settings (projected in `settings_schema`):**
  - `PLD`: `pld.duban_fallback_hp` (int 0–100, default `0` = off; % of max HP).
  - `MNK`: `mnk.impetus_hits` (int 0–50, default `6`), `mnk.impetus_accuracy_hits` (int 0–50, default `9`).
  - `THF`: `thf.sata_feint` (bool, default `false`).
  - `NIN`: `nin.ni_cancel` (bool, default `false`).
  - `DNC`: `dnc.stance_cancel` (bool, default `false`), `dnc.waltz_full_hp_guard` (bool, default `false`), `dnc.closed_position` (bool, default `false` — reader schema fix).
  - `RNG`: `rng.true_shot` (bool, default `false`), `rng.true_shot_min` (number 0–30, default `0`), `rng.true_shot_max` (number 0–30, default `0`), `rng.shadowbind_timer` (bool, default `false`).
  - `COR`: `cor.true_shot` (bool, default `false`), `cor.true_shot_min` (number 0–30, default `0`), `cor.true_shot_max` (number 0–30, default `0`), `cor.light_shot_timer` (bool, default `false`).
  - `BST`: `bst.jug_item_id` (int 0–65535, default `0`), `bst.jug_prefer_hq` (bool, default `false`), `bst.single_fallback_shield` (bool, default `false`), `bst.loyalty_call_beast_fallback` (bool, default `false`).
  - `PUP`: `pup.pet_ws_tp` (int 0–3000, default `1000`), `pup.strobe_seconds` (int 1–60, default `23`), `pup.flashbulb_seconds` (int 1–60, default `38`), `pup.oil_item_id` (int 0–65535, default `0`), `pup.maneuver_command` (bool, default `false`).
- **Behavior extensions:**
  - Core: `tier2.equipped_item_id(slot)` exposed on `ctx` for stage-aware item identity; `tier1.true_shot(ctx, job_key)` shared between RNG and COR using weapon `range_type` bands (Gun `3.0–4.3`, Crossbow `4.3–7.5`, Bow `5.9–9.5`) with optional min/max overrides; `bootstrap.lua` passes `ctx` to `job.tick`, observes PLD `duban_fallback_hp` transitions, exposes `send_command` on `ctx`, and allows per-job `incoming_packets` (e.g., `0x063` on PUP).
  - `PLD`: `duban_fallback_hp` swaps to `utility.FallbackShield` at or below `%` max HP when holding HP-draining early Duban stages (`26491` Prime Shield, `26492` Stage 2 Duban), latching without oscillating until HP recovers above threshold; non-draining Stages 3–5 (`26493`–`26495`) stay equipped.
  - `SAM` & `NIN`: `Proc = On` lays `precast.WS.Proc` over regular WS gear when filled, and uses regular WS gear when empty.
  - `MNK`: tracks confirmed melee hits (`action` cat 1, msg 1/67) and resets on misses (msg 15/63) during Impetus (461), gating `precast.WS.Impetus` to `Victory Smite` / `Ascetic's Fury` once hits reach `impetus_hits` (6) or `impetus_accuracy_hits` (9 in `WS = Accuracy`).
  - `THF`: layers `precast.WS.Critical` on SA/TA (below SA/TA-specific sets) and `precast.WS.AttackCapped` over every physical WS; adds Utsusemi FC/midcast routes; optional `sata_feint` includes Feint (343) in `TH = SATA`; manual `Ambush` mode layers `engaged.Ambush`.
  - `NIN`: optional `ni_cancel` cancels 1–2 remaining shadows (`66`/`444`) on `Utsusemi: Ni` midcast via `routing.buff_cancel`, leaving 3+ shadows untouched.
  - `DNC`: optional `stance_cancel` cancels Saber Dance (410) on Waltz and Fan Dance (411) on Samba; `Wild Flourish` (10s window consumed on WS) and `Building Flourish` (375) arm `precast.WS.Skillchain`; `precast.JA.Waltz.Safe` layers at <=50% self-HP; optional `waltz_full_hp_guard` blocks `Curing Waltz` tiers on confirmed 100% HP targets.
  - `RNG` & `COR`: shared `TrueShot` distance overlay; RNG layers `precast.WS.Critical` on `Jishnu's Radiance`/`Evisceration`/`Rampage` in `Ranged = Crit` or Armageddon AM3 and supports 42s `Shadowbind` Timers bar; COR supports `RollGear` (`Recast` on opening roll only), `WS` `HighBuff`/`PDL`, `Flurry = Auto` default, and 60s `Light Shot` Timers bar on landed sleep (`action` cat 6 param 131).
  - `BST`: `utility.FallbackShield` when not dual-wielding (`single_fallback_shield`); `precast.WS.Mekira` on matching elemental days; `jug_item_id` / `jug_prefer_hq` ammo selection on `Bestial Loyalty` / `Call Beast`; optional `loyalty_call_beast_fallback` via `precast_intercept` and `filtered_intercept`.
  - `PUP`: role-aware `idle.Pet.Engaged` (`Ranged`/`Magic`/`Nuke`); proactive `PetWSGear = Auto` at `pet_ws_tp` respecting Inhibitor/Speedloader hold until master WS; observed Strobe (`1945`) / Flashbulb (`1947`) enmity windows gated by Fire/Light Maneuver; `oil_item_id` ammo selection on `Repair`/`Maintenance` with prior-ammo restore; manual `ps maneuver` command (`maneuver_command`).

### Framework 1.2.27 additions (Fix Batch 1: I16, I17, I19, S15)

Live-test fixes from the 2026-12-09 session. Data `schema` stays 1 and `response_version` stays 2 (additive only).

- **I16 — Item hotkeys check field bags:** `modules/controls.lua` `has_inventory_item` counts Mog Satchel, Mog Sack, and Mog Case alongside Inventory and Temporary so `/item` hotkeys (such as `Ctrl+E` for Echo Drops) reach the Nexus addon's field-items feature instead of stopping with an out-of-stock message.
- **I17 — Empty sets count as missing:** `core/routing.lua` and `core/bootstrap.lua` treat a declared set with no non-omitted slots (`slots = {}`) as missing for `ps.toggle kiting`, `ps.toggle cp`, `TH` mode, `Defense` lock/mode, `crisis_defense`, `ctx.has_set`, and status-threshold checks; direct `gs c ps toggle kiting` now runs the same `supports_command` guard as `Win+K`. Passive movement Kiting and received-spell triggers skip undeclared/empty sets quietly instead of printing `utility.Kiting has no declared set.` in red at load.
- **I19 — Status vs. problem chat colours:** `core/bootstrap.lua` passes `inform` (chat colour `207`) to `routing`, `controls`, `hotkeys`, and job modules (`jobs/RUN.lua`, `jobs/SCH.lua`, etc.) so ordinary status messages (`Controls on/off`, `Controls page`, `Addendum ... is already active`, inactive-hotkey notices, mode/weapon announcements) print in colour `207` while errors, refusals, and combat warnings stay in `123` (red).
- **S15 — RUN rune selection lines:** `jobs/RUN.lua` (`ps rune select` and `ps rune cycle`) prints `Selected rune: <Rune> (resists <Element>: <Ailments>).` in the normal status colour (`207`, via `inform`), the same as every other status line:

| Rune | Element | Resists | Ailments |
|---|---|---|---|
| `Ignis` | Fire | Ice | Paralyze, Bind, Frost |
| `Gelus` | Ice | Wind | Silence, Gravity, Choke |
| `Flabra` | Wind | Earth | Slow, Petrify, Rasp |
| `Tellus` | Earth | Thunder | Stun, Shock |
| `Sulpor` | Thunder | Water | Poison, Drown |
| `Unda` | Water | Fire | Amnesia, Addle, Plague, Burn |
| `Lux` | Light | Dark | Sleep, Blind, Curse, Doom, Bio |
| `Tenebrae` | Dark | Light | Charm, Lullaby, Repose, Dia |

### Framework 1.2.31 additions (teleport ring locks)

- `ps ring` with a teleport ring (Warp Ring, Dim. Rings) is a deliberate exit: the Defense Lock and `no_swap_gear` no longer hold its slot; only a GearSwap `disable` does. It still prefers the right ring and now falls back to the left ring when the right one is disabled. Restore puts the worn ring back afterwards (owner, 2026-12-10: Ctrl+W refused with "The right ring slot cannot equip Warp Ring").
- A teleport ring is equipped with the game's own `/equip ring2|ring1 "<name>"`, not GearSwap's equip: live on 2026-12-10 the server ignored GearSwap's equip of Warp Ring and Dim. Ring (Holla) while `/equip` worked.
- A teleport ring found only in Satchel, Sack or Case is moved into the Inventory with `windower.ffxi.move_item` (as the Nexus addon does; `get_item`/`put_item` when `move_item` is missing) (no Itemizer: it clashes with Nexus field items, the owner 2026-12-10), equipped when it lands, and moved back the same way once it is off the finger and in the Inventory again (within 180 s). A full Inventory refuses up front; if it has not arrived in 5 s the attempt ends with a plain message.

### Framework 1.2.32 additions (teleport order and cooldowns)

- Before equipping, `ps ring` reads each copy's enchanted extdata (charges at byte 2, next use time at bytes 5-8) wherever it is: Inventory, Wardrobes, Satchel, Sack or Case. A ready copy you can equip from is used first, then a ready copy from Satchel/Sack/Case.
- If the asked item is on cooldown, has no charges or is not owned, the next one is tried (owner, 2026-12-11). `Warp Ring` → `Warp Cudgel` → `Instant Warp`. A Dim. Ring tries the other two Dim. Rings in Holla, Dem, Mea order (they all reach Reisenjima). When a fallback is used, one line in the normal colour names the reason, e.g. `Warp Ring is on cooldown (ready in 2h 05m), so using Warp Cudgel.` When nothing is ready, one line names every wait: `No teleport ready: …`.
- Warp Cudgel goes in the main hand with `/equip main "Warp Cudgel"`. Only a GearSwap `disable` on main blocks it; Weapon Lock and Weapon Sets yield, and the weapon it replaced comes back afterwards, even under Weapon Lock. Instant Warp has nothing to equip: it is used with `/item` once it is in the Inventory, fetched from Satchel/Sack/Case if needed.
- If the copy the game equipped turns out to be on cooldown (two Warp Cudgels, say), the attempt ends at once with `<item> is on cooldown (ready in …).` instead of timing out after 30 s.
- Pressing the same key again cancels the teleport, whichever item it fell back to. The accepted `ps.ring` arguments are unchanged: Warp Ring and the three Dim. Rings.

### Framework 1.2.30 additions (G13 overlay header)

- The G13 overlay header reads `NEXUS` (brand gold) instead of `NOVA` (owner, 2026-12-09). No other change.

### Framework 1.2.29 additions (RUN rune chat colour)

- `jobs/RUN.lua`: `ps rune select` and `ps rune cycle` now print in the normal status colour (`207`, via `inform`) instead of per-element chat colours; the rune text is unchanged. Data `schema` stays 1 and `response_version` stays 2.

## 5. Write access (app edits)

### Eligibility

The app may write a file only when **all** of these hold:

1. **Install provenance:** the app's own install record shows Nexus created this exact profile and relative
   path. (The record lives in the app's data, not the GearSwap folder. A file header, file name or
   `Profile.lua` alone grants nothing.)
2. **Profile:** a matching `Profile.lua` that passes the strict validator, for the character/server the
   player selected in the app.
3. **Validation now:** the file passes grammar and semantic validation at write time, not from a cached read.
4. **Path:** a data file (`Equipment.lua`, `Sets/<JOB>.lua` or, v1.1, `Controls.lua`) at a checked path
   inside the configured root.
   Redirection (symlinks, junctions, reparse points) is rejected on both the write path and the backup path.
5. **Owned, confirmed copy:** the selected character/server's current inventory snapshot confirms an eligible
   copy, with its full decoded augments, rank and path identity where applicable.
   - The check uses the effective descriptor after per-use `bag`/`priority` overrides.
   - A GearSwap-recognized equippable bag is written only when it makes the match unambiguous.
   - If GearSwap could still select a different copy, the edit is copy-and-paste instead.
   - `priority` controls equip order only; it is not a copy constraint.
   - An empty augment array or a bare name does **not** constrain matching to an unaugmented copy.
   - Planned, unowned or unconfirmed pieces (unknown augment, rank or path) are never written; they stay
     compare-only.
   - **Exception (v1.1, D9):** a verbatim set duplicate (§5 spans) copies existing values unchanged, so it
     is exempt from this check. The preview flags every piece the current snapshot doesn't confirm.
   - Not applicable to `Controls.lua`, which holds no gear.
6. **Impact is known:** see below. Anything that can't be explained is refused and offered as copy-and-paste.

Maintained code is never written. An installed framework version the app doesn't support is ineligible for
direct writes.

### Impact

- Re-resolve before and after across **every profile job** that can consume a shared catalog edit.
- Include affected canonical and alias paths and all transitive descendants, and identify inherited slots
  whose local override also changes descendants.
- Refuse when the consumer list or the impact can't be established.
- Distinguish a never-specified slot, an explicit omission and an explicit unequip, and keep local versus
  inherited origin separate.

### Writable spans this cycle

Each apply changes **one file**. *(v1.2)* Except the two-file transaction below, which changes
`Equipment.lua` and one `Sets/<JOB>.lua` together.

| Edit | Span |
|---|---|
| Replace a slot in one set | The local value of `definitions.<id>.slots.<slot>` |
| Add a slot to one set | A new key inside that definition's existing `slots` table |
| Override an inherited slot | A new key in the destination's `slots` table (the default choice) |
| Change an inherited slot at its base | The base definition's slot value. The preview lists every inheriting set |
| Add an equipment record | A new key inside the existing `items` table |
| Change a shared record | Individual `name`/`augments`/`bag`/`priority` field spans. The preview lists every set in every job that references it |

**Added in v1.1:**

| Edit | Span |
|---|---|
| Duplicate a set to a free destination | A new definition inside `jobs.<JOB>.sets_table` (§7) with a new stable ID and the chosen declared destination path. No `bases`: every slot is flattened from the source's resolved states — set here or inherited → the literal value; unequip → `{empty=true}`; omitted → `{omit=true}`; not specified → no key. Catalog `{ref=…}` values stay refs with their per-use `bag`/`priority` overrides, so the copy shares those records (D8) and the preview says "shares record X" |
| Duplicate onto an occupied destination | A separately previewed **replace** of the destination definition's `slots` table, flattened like a free duplicate. Its ID, `path` and aliases are kept. If the destination has `bases`, the replace also removes its `bases` entry, so the result is exactly the copy and nothing is inherited underneath it; the preview says "stops inheriting from <set>" (D10; this is the one place `bases` is writable, and only to remove it). The preview lists every inheriting set and alias affected |
| Controls (§11) | A key entry inside an existing `Controls.lua` page table, a new key in that table, or a new page/pairing table inside its parent |

Destinations are only paths in `destinations[]` (§7). Free versus occupied is checked against canonical
paths **and** aliases. A cross-job duplicate writes `Sets/<DEST>.lua` only, and is refused when `<DEST>` is
not in `Profile.lua`'s `jobs` or when a piece isn't equippable by that job.

Not writable this cycle: `path` of existing sets, `bases` (except removal in an occupied replace, above), `aliases`, existing set IDs, deleting records or
sets, `Settings.lua` and `Hotkeys.lua` (later, by their own editors under the same rules). ~~Deferred: an edit
that needs a new record **and** a reference to it wired up across two files.~~ *(v1.2: now the two-file
transaction below.)* The app's existing Hotkeys page editor (`core/hotkeys.py`) never writes `Controls.lua`.

*(v1.3, D5)* **`Settings.lua`, narrow writer.** `Settings.lua` becomes an eligible one-file target for
scalar leaf values only: booleans and numbers under `features.*` and `protections.*`, plus inserting a
name into `features.no_swap_gear.items`. No other keys and no new tables, with two exceptions: the v1.3 D10
lockstyle/macro entries below, and the D11 missing-feature inserts.

*(v1.3 D11, decision `CLAUDE-20261126-02`)* **Missing feature settings.** Profiles created before 1.1.0 have
no `features` block. When a switch the app edits has no value in the file:
- **No `shared.features` table:** insert the complete standard block into `shared`. It is the
  `examples/Settings.lua` `features` block with the current effective values, indented like the file.
- **A table exists but a key is missing:** insert only that key, in the documented §3 shape, inside its
  existing table (`features` or one of its record sub-tables).
- Only keys from the §3 schema are added, never `tp_bonus` weapon names or any other key. Edits are at the
  shared level only; per-job `features` overrides stay read-only in the app.
- Same transaction, preview, backup, undo and Apply Now as other edits.

Every §5
eligibility rule except the gear-ownership check (5) applies. Apply Now works unchanged: `Settings.lua` is
already in the `ps-rev-1` digest. `Hotkeys.lua` stays unwritable.

*(v1.3 D10)* **Per-job lockstyle and macros.** The writer may insert, replace or remove exactly this shape
inside `Settings.lua`'s `jobs` table, for a job in `Profile.lua`'s `jobs`:

```lua
jobs = {
  RDM = {
    lockstyle = 12,                                  -- /lockstyleset, 1–200
    macros = { book = 3, set = 1,                    -- book 1–40, set 1–10
               subjobs = { WHM = { book = 3, set = 2 },
                           NIN = { book = 4, set = 1 } } },
  },
}
```

- Integers only, range-checked as commented. Subjob keys must be valid job codes. `macros.subjobs` is
  optional, and a subjob entry needs both `book` and `set`.
- The writer creates `jobs`, `jobs.<JOB>`, `lockstyle`, `macros` or `macros.subjobs` only when missing. It
  never touches any other key under `jobs.<JOB>`. "Clear" removes only `lockstyle` or `macros`.
- `managed_data.lua` validates the same shape and ranges, so a hand-edited file that breaks them fails
  with file, job and key named.
- Runtime behaviour (§4 Tier 1): `/lockstyleset` is issued once `features.lockstyle.delay` s after
  readiness and after a main-job change. The macro book is applied on main or subjob change: the subjob
  entry if present, else the job's `book`/`set`. Nothing happens unless `features.lockstyle.enabled` /
  `features.macros.enabled` is true, or when the job has no entry.
- **In-app setup (required, the owner 2026-11-26).** The app gives each profile job a **Lockstyle & Macros**
  editor:
  - lockstyle number, macro book and set, and a per-subjob book/set list (add/remove rows)
  - the two `features` on/off switches
  - shown only when the installed manifest declares the `lockstyle` / `macros` features
  - each save is a normal one-file `Settings.lua` edit (preview, backup, journal, readback, Apply Now)
  - a player with no entries sees empty fields, not an error

*(v1.4)* **`Settings.lua` writer, extended for 1.2.0.** Same eligibility, splice, preview, backup, journal,
readback and Apply Now as v1.3 D5/D10/D11. The writer's rules come from the reader's `settings_schema` (§7)
instead of an app-side copy; with a 1.1.0 reader (no schema) the v1.3 schema applies unchanged.

| Leaf | The writer may | Value rules |
|---|---|---|
| `bool`, `int`, `num` | replace; insert when missing (D11 rules) | `min`/`max` inclusive when given; numbers finite |
| `enum` | replace; insert when missing | one of `values`, written as a Lua string |
| `string_list` | replace the whole list, or insert only the new entries at `feature_list_tables` when the save adds to the end; insert when missing | plain names of up to 60 characters, no control characters, no duplicates; only `values` entries when the row has `values` (closed) |
| `id_list` | as `string_list` | whole numbers 1–65535, no duplicates; only `values` entries when the row has `values` (closed) |
| `map` | read-only in general; **declared macro maps only** (`blu.spellset_macros`, `smn.avatar_macros`, framework 1.2.28): add, replace or remove `{book, set}` entries | plain names up to 60 characters, no control characters; `book` 1–40, `set` 1–10; gate `macro_maps` plus the job feature (`blu` / `smn`) |

- **Declared macro maps (1.2.28).** Only `blu.spellset_macros` and `smn.avatar_macros` are writable; other `map` leaves (such as `moonshade.tp_bonus`) stay read-only. For these two maps, `settings_edit_targets.<scope>.feature_map_tables.<record>.<map>` exposes `{table = <insertion>, entry_span = <span?>, entries = {<name> = {value_span, entry_span}}}`. Edits write under `jobs.<JOB>.features.<record>.<map>` (creating missing parent tables the same way as other per-job features). Untouched or unrecognized entries are never dropped. Removing a row that is inherited from `shared` writes `<name> = {remove = true}` in the job section; removing a job-only row removes its entry. An app on an older installed framework (manifest without `macro_maps`) does not offer the macro-map editor.

- **Shared leaves** live under `shared.features.<path>`. A requested 1.2.0 record that is missing is inserted
  whole, with its current effective values, inside the existing `features` table. When `shared.features` is
  missing entirely, the D11 standard block is inserted and carries only the 1.2.0 records the save asks for.
- **Per-job leaves** live under `jobs.<JOB>.features.<path>`, for any path in that job's `settings_schema` or a
  shared path the job overrides. The writer replaces a leaf with bytes; else inserts the leaf into its record
  table, the record into the job's `features` table, or a new `features = { … }` entry into the job's table
  (creating `jobs.<JOB>` when missing). Only the requested leaves are written: a per-job record is an override,
  so the reader fills the rest from defaults. Gate: the row's `feature` (for job records, the lowercase job ID).
- **Default modes** live under `jobs.<JOB>.default_modes.<Mode> = '<Value>'`. Set, replace or clear; the value
  must be in that job's `mode_order[<Mode>]`. The writer creates `default_modes` only when missing and never
  touches another mode's entry. Gate: the lowercase job ID. Same-session player selection still wins over a
  saved default until a job or session reset (Nova's plan).
- A clear and an insert in the same one-line table never meet at one offset: the new entry is written where
  the cleared one was (the v1.3 lockstyle/macros rule, applied to `default_modes` too).
- Readback checks every requested value, plus the effective shared features, protections, per-job
  lockstyle/macros, per-job `features` and `default_modes`.
- A job listed in `stale_settings_jobs` is not in `Profile.lua`'s `jobs`, so the writer refuses edits to it.
- **Protections** (`shared.protections.<path>`, any `bool` row of the `protections` schema): replace a written
  leaf only (there is no protections insertion target). No manifest gate. The settings dialog shows every
  declared protection and greys out the ones not written in the file.

*(v1.4)* **New empty set.** One more `Sets/<JOB>.lua` span: a new definition `{ path = <declared path>, slots =
{} }` inside `jobs.<JOB>.sets_table`, at a **free** `destinations[]` path, with a new stable ID (§7 rule). It needs
no owned gear (rule 5 does not apply: nothing is equipped). Same one-file transaction, backup, journal and Apply
Now; the readback must show the new definition at that destination. This lets a player start `idle.Town`,
`utility.Kiting`, `utility.Weakness`, `utility.*Received` and other declared sets with no guide row.

### Two-file transaction (v1.2)

Lets one Apply put an augmented or bag-specific piece into a set without the player hand-editing
`Equipment.lua`. Every eligibility rule above applies to **both** files: install provenance for each path,
the same validated `Profile.lua`, validation now, checked paths, owned confirmed copies, and known impact.
Arbitrary player Lua and Mote files stay read-only with copy-and-paste; this never reaches them.

- **Files:** exactly `Equipment.lua` and one `Sets/<JOB>.lua` of the same Nexus-installed profile. Anything
  else (two job files, `Controls.lua`, `Settings.lua`) is not a two-file transaction.
- **`Equipment.lua` side, additions only (Q1).** Inside a two-file transaction `Equipment.lua` only
  gains new keys in its existing `items` table. Changing an existing shared record stays the one-file
  "change a shared record" edit with its own preview. This is what makes the write order below safe: after
  step 1, every set still resolves exactly as before, so a crash between the two writes leaves a valid profile
  with one unused record.
- **The intermediate state is valid by contract.** `Equipment.lua` (candidate) + `Sets/<JOB>.lua`
  (preimage) is a valid profile. If the runtime's two-pass startup/reload read (§4) or an Apply Now read
  (§10) observes it, the runtime loads it normally: the new records are simply unreferenced. A refresh
  that reads it fails only the digest check (`files differ from the save`), never validation.
- **Reuse before adding.** If an existing record already matches the effective descriptor the set needs, under
  the copy-matching rules of eligibility 5 (bag only when it disambiguates; bare names and empty augment arrays
  don't constrain), the set references it and `Equipment.lua` is not written. The preview says "uses record X"
  and lists every other set, in every job, that references it. The plan's raw `(name, augments, bag)` tuple
  match is replaced by these rules.
- **New record IDs** follow the §7 stable-ID rule against every ID in `Equipment.lua` (generated, unique,
  never reused). The set references it as `{ref = '<id>'}`, with a per-use `bag` only when two owned copies
  would otherwise be ambiguous.
- **`Sets/<JOB>.lua` side:** any of the one-file set spans in the tables above.

**Transaction.** Steps 1–9 of the edit transaction below, with these differences:

1. **Plan:** patch both files in memory and resolve the whole profile with both candidates (every profile
   job, through the shared reader) before preview. If either file has no safe span, the whole edit is
   copy-and-paste.
2. **Preview** lists the new records, the set changes, and every affected set across all jobs.
3. **Lock and hold** both destinations (share-read, deny write/delete) plus every dependency.
4. **Recheck** both destinations' bytes, the binding and the inventory evidence through the held handles.
5. **Backup** both preimages to `.backups/`, with one shared UTC timestamp.
6. **Journal** one entry for the transaction: for each file its path, preimage hash, candidate hash and
   backup path, plus the write order.
7. **Write `Equipment.lua` first** (truncate, write, flush, read back), **then `Sets/<JOB>.lua`** (same).
   Each readback reads the bytes **through that file's held write handle** (seek to 0, read to end) and
   compares them byte for byte with the candidate before the next file is touched. A mismatch is a failure
   before release.
8. **Read back** both (again through the held handles) and re-resolve the whole profile from those bytes; it
   must equal the previewed candidate.
9. **Release** both, clear the journal. Apply Now (§10) treats this as **one save**; the digest already covers
   both files.

**Failure before release:** restore in reverse order, `Sets/<JOB>.lua` first, then `Equipment.lua`, each
through its still-held handle. If either restore can't be verified, the journal entry stays for crash
recovery.

**Crash recovery** classifies each file as *preimage*, *candidate* or *other*:

| `Equipment.lua` | `Sets/<JOB>.lua` | Result |
|---|---|---|
| preimage | preimage | Clear silently (nothing was written) |
| candidate | preimage | Clear the entry (valid: unused records only) and say once "an edit was interrupted; its new records are in Equipment.lua but no set uses them" |
| candidate | candidate | Clear silently (the edit finished) |
| anything else | anything else | Show the player both files' state; offer "Restore both backups" (only when both backups still match their recorded preimages, and both files still hold the bytes shown) or "Keep current files". Never restore one file of the pair alone |

**Undo** ("Restore previous version") restores both backups only when both files still hold this edit's
committed bytes. If `Sets/<JOB>.lua` still holds them but `Equipment.lua` changed since, it restores
`Sets/<JOB>.lua` only and leaves the added records in place (harmless, unreferenced) and says so. Otherwise
it preserves the intervening edit and reports where the backups are.

### Guide seeding (v1.2)

Two app workflows fill framework sets from the T7 Guide catalog (`docs/catalog/gear-guide-t7-candidate.json`,
read through `core/gear_guides.py`) and the selected character/server's inventory snapshot. Both only produce
ordinary edits under this section; there is no runtime gear picker and the Lua data files stay literal.

- **Mapping.** A guide group can fill a destination only through an app-side map from T7 guide groups to
  `destinations[]` paths (§7). The map lives in app data shipped with the app (owner: Claude; Nova reviews the
  path names per job). A destination with no mapped group isn't offered; a group with no destination isn't
  offered.
- **Owned pieces only.** A piece is written only when eligibility 5 confirms an owned copy. Unowned guide
  pieces are never written.
- **Missing pieces, chosen per slot in the preview:**
  1. *Keep current* — no change to that slot.
  2. *Best owned lower tier* — the highest lower T7 tier for the same job and group that the player owns
     (High/BiS → Med → Low → Entry). Shown as "fallback from <tier>".
  3. *Leave unset* — writes **no key** (`not_specified`, Q3), never `{empty=true}` (which unequips)
     or `{omit=true}`. "Also add to Wishlist" adds the guide piece to the app's Wishlist (app data only; no
     GearSwap write).
- **A. "Fill GearSwap Set from Guide…"** One guide set → one chosen destination. Free destination → a new
  definition (the duplicate-to-free span shape, flattened, no `bases`). Occupied destination → the D10
  occupied-replace preview, including "stops inheriting from <set>" when it had `bases`. Uses the two-file
  transaction when it needs new records.
- **B. "Auto-Build Job Sets from My Inventory"** Walks every mapped destination of one job and plans one fill
  per destination, preferring the highest owned tier. It fills free destinations by default (Q2);
  each occupied destination is listed unticked and is replaced only if the player ticks it (each one shows
  the D10 replace preview). Definitions that aren't declared destinations are never touched. The whole plan
  is one two-file transaction (one backup pair, one journal entry, one Apply Now).
- **Cross-job pieces:** refused per slot when the piece isn't equippable by that job or the character's
  level, shown in the preview as "not usable on <JOB>".

### Edit transaction (owner: Claude, Python; Nova reviews the span rules)

This describes the writer that exists (`vanadiel_nexus/core/framework_writer.py`). It writes **in place**
through held handles, protected by a journal. It does not use rename or atomic replace.

1. **Plan:** resolve the file with the shared reader. Patch the original bytes in memory using the parser's
   AST spans and resolve the patched candidate (with every dependency file) before preview. Preserve comments,
   BOM, line endings and all unrelated bytes. If no safe insertion or replacement point can be identified,
   use copy-and-paste.
2. **Preview:** show what changes, every affected set and the slot-level difference. The player confirms.
3. **Lock and hold.** Take the app-wide writer lock so only one Nexus writer runs at a time. Open and hold
   the destination and every dependency with native handles that permit shared reads and deny write and
   delete sharing. Windower 4’s plain-Lua profile reader permits the app’s writer to open and modify the
   destination while the Lua read handle is open. Startup and reload use the consistency check in §4, and
   live refresh verifies the saved revision under §10. The writer currently refuses a native sharing or
   lock violation (`32` or `33`) with “\<file\> is in use by another program.” **New work in v1.1:** retry those
   native errors briefly within a bounded wait before returning that refusal.
4. **Recheck:** through the held handles, recheck the binding, the inventory evidence and the bytes of the
   destination **and every dependency file** used for the preview.
5. **Backup:** copy the verified preimage to `PlayerProfiles/<profile>/.backups/<file>.<UTC timestamp>.lua`.
6. **Journal:** record the transaction (paths, preimage and candidate hashes, backup path) in the app's data.
7. **Write:** truncate and write the candidate in place through the held destination handle, then flush it
   to disk.
8. **Read back:** reread the bytes and re-resolve. They must equal the previewed candidate.
9. **Release:** release the handles and the lock, and clear the journal.

**Failure** before release: restore the preimage through the still-held handle.

**Crash recovery** (a journal entry left by a crash, settled on the next start): if the destination's bytes
match the candidate or the preimage, clear the entry silently. Otherwise show the player the current state
and offer "Restore backup" (only when the backup still matches the recorded preimage) or "Keep current file".
Restoring rechecks that the destination still holds exactly the bytes shown in that prompt and that the
backup is unchanged; if either changed, nothing is restored.

**Undo of a known committed edit** ("Restore previous version", e.g. after Apply Now is rejected, §10):
restores the backup only if the destination still contains that edit's committed bytes. Otherwise the
intervening edit is preserved and the app reports where the backup is.

**Apply Now** (§10) starts only after step 9.

Formatting of inserted text follows the surrounding file: indentation, quote style and separator.

## 6. Install and update (owner: Claude)

- **Install** (Setup → "Install GearSwap framework"):
  - copies `PlayerSystem/`
  - creates a profile from `examples/` for the selected character and writes `Profile.lua`
  - creates entry files under the entry rules in section 2
  - records install provenance (section 5) for each player file it created
  - verifies every installed maintained file against the verified manifest
- **Update:**
  - Verify the installed manifest against trusted package metadata for the installed version.
  - Account for added, changed and missing files under `PlayerSystem/`. Back up local additions and
    modifications to `PlayerSystem.backups/<version>-<timestamp>/` and tell the player.
  - Keep a recoverable prior tree until the replacement passes readback against the new manifest.
  - Player files are byte-identical before and after.
- **Schema migration:** when a release needs a newer data schema, the app writes migration candidates beside
  the originals (`*.migrated.lua`) with a readable diff. The player applies them. No silent rewrite.
- Nothing is installed, updated or migrated without the player starting it.

## 7. App read interface (shared reader)

- The isolated worker (`gs_worker`) loads the trusted, app-bundled shared reader (`managed_data.lua`) for the
  installed framework version. It never loads the reader from the player's folder and never evaluates profile
  source. It does not reimplement the grammar in Python.
- It returns a **versioned plain-data response** (JSON-serializable, never the materialized runtime graph),
  keyed by job and stable definition ID, with:
  - typed path components (string versus integer preserved)
  - declared alias paths and their canonical targets
  - resolved slot states, with unequip encoded as a plain state (the real GearSwap `empty` sentinel stays on
    the GearSwap side)
  - winning provenance: defining set, inheritance chain, record ID, override/omit/empty flags, effective bag
    and priority, slot and catalog source spans
  - file/line/column diagnostics where available
- **Edit targets** come separately from provenance, derived from the AST: the local slot value, the existing
  `slots`/`items` table, and individual catalog field spans.
- **Spans** are 1-based half-open byte offsets into the original bytes. Python slices them as
  `[start - 1 : finish - 1]`.
- Absent versus empty `augments` arrays are preserved.
- Strict validators for the literal `Profile.lua` and `manifest.lua` roots, both `schema = 1`.
- Today's resolver already returns the provenance above; the staged worker exports canonical records only.
  The versioned response, edit targets and the two validators are new work this cycle.
- **v1.1 response (`response_version = 2`).** It keeps everything in the v1 Slice 1 interface unchanged —
  `layers[]`, ordered `definition_ids[]` and the declared JSON collection shapes — and adds:
  - `jobs.<JOB>.revision`: the §10 digest over that job's named inputs (not one digest of everything the
    worker read, which would disagree with the runtime on a multi-job profile).
  - `jobs.<JOB>.sets_table`: the insertion target for a new definition, in the existing AST insertion-target
    shape, plus the stable-ID rule (generated, unique against every ID in the file, never reused).
  - `jobs.<JOB>.destinations[]`: typed paths from the job module's maintained route registry, each with its
    family (status, action, WS, weapon set) and mode variant name where applicable. An occupied entry
    carries the canonical definition ID and path, including when the requested path is an alias. Nexus
    offers only these as duplicate destinations.
  - `controls`: the parsed `Controls.lua` with edit targets for page tables and key entries (§11).
- *(v1.2)* **Additions, still `response_version = 2`** (additive fields only; Nova bumps to 3 if any
  existing field has to change):
  - `equipment.items_table`: the insertion target for a new record in `Equipment.lua`, in the same
    insertion-target shape, with the same stable-ID rule as `sets_table`.
  - `destinations[]` family `utility` for `utility.Doom` (and later utility sets), so seeding and duplication
    can offer it.
  - `destinations[]` family `pet` for SMN `pet_midcast.*` (Blood Pact sets), confirmed by Vesper's reader v2
    handoff 2026-11-22.
  - `protections`: the effective `Settings.lua` switches and `protected_ammo` list (§4), read-only for the
    app this cycle.
  - `slots_table` creation target (Nova): for a definition that has `bases` and **no** `slots` table yet,
    the edit targets carry an insertion span inside that definition's table (same insertion-target shape and
    separator rules), so the writer can insert `slots = { … }` there. A definition that already has a
    `slots` table keeps the existing `slots` target and never gets a creation span.
- *(v1.3)* **Additions, still `response_version = 2`:**
  - `destinations[]` family `overlay`, plus the new `utility` paths.
  - `features`: the effective `Settings.lua` feature values, plus edit targets for the scalar spans the D5
    writer may change.
  - When `features` is absent (framework < 1.1.0), the app hides every Tier 1 control.
  - Guide fills and duplicates into `overlay` / Received / TH destinations write only the slots the guide
    row lists, never a full flatten.
- *(v1.4)* **Additions, still `response_version = 2`** (all optional; a 1.1.0 response without them reads as
  before):
  - `settings_schema`: an array of rows `{path, kind, min?, max?, values?, default, feature?}` for the shared
    `features` and `protections` tables. **`path` starts with its table** (as Nova's `managed_data.lua`
    `describe()` writes it): `{'features','dw_receiver','source'}`, `{'features','town_idle'}`,
    `{'protections','crisis_defense'}`, `{'protections','buff_cancel','monomi'}`. `kind` is `'bool' | 'int' |
    'num' | 'enum' | 'string_list' | 'id_list' | 'map'`. `min`/`max` are inclusive. `values` lists the allowed
    values of an `enum`, or closes a list. `default` is the effective default (a list for list kinds, a map for
    `map`). `feature` is the gating manifest ID (§3): the record's top-level key for `features.*` rows.
    **`protections.*` rows have no `feature`** and are always available. `buff_cancel` (boolean-or-record) is a
    `bool` row plus a `buff_cancel.monomi` row. The rows cover the 1.1.0 keys too.
  - `jobs.<JOB>.settings_schema`: the same rows, with paths inside that job's `Settings.lua` block, so they
    also start with `'features'`: the job's own record (`{'features','cor','roll_tp_ceiling'}`, gate `cor`),
    `{'features','aftermath','weapon_ids'}` (gate `aftermath`) and, for COR/NIN/RNG,
    `{'features','ammo','ranged_id'}` (gate: the job ID). Only job fields with a runtime consumer are listed.
  - The app reads a row's path as (table, path inside the table). A path without a table prefix (early v1.4
    drafts) is read as relative to `features`. Internally the writer keeps paths relative to their table.
  - `jobs.<JOB>.mode_order` (`{<Mode> = {<values>…}}`), `jobs.<JOB>.mode_defaults` (`{<Mode> = <value>}`, the
    framework defaults) and `jobs.<JOB>.default_modes` (the player's saved defaults from `Settings.lua`; empty
    when none).
  - `stale_settings_jobs`: an array of job codes skipped in `Settings.lua` (§4).
  - `destinations[]` rows carry `sparse = true` when the runtime lays that route over another one (overlays,
    Received, TH, `U.CP`, `U.Cover`, `E.Aftermath.*`, `MC.*.SIRD`, ammo routes …). The app writes only listed
    slots there, as v1.3 §7 says; its own fallback list (`framework_edit.SPARSE_UTILITY`) stays for 1.1.0.
  - **Reader skips a hotkey it does not accept (1.2.13).** `read_profile` no longer refuses the whole profile
    over one Hotkeys.lua key (unknown or job-inapplicable command, unsafe argument, bad chord). It drops that key,
    as the game runtime already did, and returns `ok = true` with one `diagnostics[]` row per distinct problem:
    `{severity = 'warning', file, line, column, message}`. A clean read still has empty `diagnostics`. The app
    shows these on the Sets page and still refuses a Hotkeys save that would add a skipped key. Reason: a 1.2.2
    `ps.overlay` key made the 2.3.0 app (reader 1.2.1) refuse Someonesmall's whole profile (2026-12-05).
  - **SMN hybrid pact gear (1.2.12).** Burning Strike uses Hybrid gear.
    Flaming Crush uses Hybrid gear with its existing Flaming Crush overlay.
    Neither pact adds Physical TP Bonus gear at any pet TP. Physical and
    magical pacts keep their existing TP Bonus rules.
  - **SMN named idle spirits (1.2.11).** An idle master in Idle Normal or
    Perpetuation with a valid Air Spirit, Fire Spirit or Light Spirit can add
    the sparse `idle.Spirit.<Spirit>` overlay after `idle.Spirit`. Omitted
    slots fall back to the generic layer and the current idle base. Other
    spirits use the generic layer alone. Releasing the spirit restores the
    selected idle gear.
  - **SMN engaged perpetuation (1.2.10).** The independent
    `EngagedPerpetuation` mode defaults to Off. With it On, an engaged master and
    valid recognized avatar or Air, Fire or Light Spirit start from the selected
    Engaged base and can add sparse `engaged.Perpetuation` layers in this order:
    base overlay, `AvatarEngaged` (avatar fighting), `Weather` (matching effective
    weather at status restore), then the exact named overlay for Carbuncle, Cait
    Sith, Air Spirit, Fire Spirit or Light Spirit. Existing final layers and locks
    keep their priority. Weather is evaluated on eligible restores through the
    existing action timing. The mode adds no separate weather listener.
  - **SMN Ifrit magical accuracy (1.2.9).** Optional sparse
    `pet_midcast.Magical.Ifrit.Accuracy` applies during pet midcast for a valid Ifrit
    using a recognized magical Rage pact in Pact Accuracy mode. It follows the
    applicable Ifrit, Merit and TPBonus overlays, including when the generic Accuracy
    set is absent. Master precast, Conduit Hold and the Hybrid route are unchanged.
  - **SMN named avatar idle destinations (1.2.8).** Ifrit, Shiva, Garuda, Titan,
    Ramuh, Leviathan and Fenrir now appear as optional sparse destinations at
    `idle.Perpetuation.<Avatar>`. The runtime already resolves these paths. It still
    applies pet-engaged, matching day, effective weather, avatar name and active
    Favor layers in that order for an idle master in Normal or Perpetuation mode.
    Spirits continue to use the generic `idle.Spirit` path.
  - **RUN Epeolatry destination retirement (1.2.7).** The bare
    `engaged.Aftermath.Epeolatry` path was listed but never equipped. Existing definitions can
    still be read. To use that gear at level 3, copy the desired slots into
    `engaged.Aftermath.Epeolatry.AM3` or one of its mode variants. If that destination already
    has a set, compare and merge the slots you want to keep. AM1 and AM2 still use their
    generic aftermath paths.
  - **RUN Epeolatry AM3 (1.2.5).** While engaged, a verified main-hand Epeolatry with level 3
    aftermath uses sparse layers in order: normal engaged, generic AM3, Epeolatry AM3, then the
    selected Epeolatry AM3 variant. The shorter layers supply any slots omitted by a later layer.
    The normal aftermath feature gate, weapon eligibility, and weapon-change invalidation apply.
    AM1, AM2, idle and other weapons retain their generic routing. The AM3 mode offers the archived
    AccuracyLite, AccuracyMid, AccuracyFull and CappedHaste choices. CappedHaste is a manual
    selection, as in the archived RUN TP cycle. Default uses the Accuracy variant in Engaged
    Accuracy and the weapon base otherwise. The new paths are declared even when empty.
  - **BLU Tizona AM3 (1.2.6).** Tizona uses the same engaged-only, main-hand AM3 layering and
    fallback rules. Its AM3 mode adds the archived DualWield choice and an optional Auto mode.
    Auto uses a fresh validated Dual Wield report from the configured receiver while BLU can dual
    wield. At 11 or less required Dual Wield it selects CappedHaste. Above 11 it selects DualWield.
    Without a valid report, Auto falls through to the Tizona base and the shorter layers.
    The accuracy and haste/Dual Wield variants are alternatives, as in the archived TP cycle.
  - **Declared shapes.** Every list-kind leaf is returned as a JSON array and every `map` leaf as an object,
    also when empty. The app also normalizes against `settings_schema`, so an empty Lua table never reads as
    the wrong shape.
  - `settings_edit_targets` additions:
    - `shared.features.<path>` spans now also cover `enum` and list leaves (the whole value: the string, or the
      list's table).
    - `jobs.<JOB>.features.<path>`: spans for every per-job leaf, as for shared ones.
    - `{shared,jobs.<JOB>}.features.<record>.<list>`: the whole-value span of a list field.
    - `{shared,jobs.<JOB>}.features_table`: insertion target for the `features` table.
    - `{shared,jobs.<JOB>}.feature_tables.<record>`: insertion target for each record table inside it.
    - `{shared,jobs.<JOB>}.feature_list_tables.<record>.<list>`: insertion target inside a list, for
      `no_swap_gear.items`, `enchantment.allowed_items`, `aftermath.weapon_ids`, `sam.proc_weapon_ids`,
      `run.ignore_sird` and `bst.always_swap_moves`. The legacy `shared.no_swap_items_table` stays (the same
      target as `feature_list_tables.no_swap_gear.items`).
    - `{shared,jobs.<JOB>}.protections.<path>`: spans of the written protection leaves (no insertion target).
    - `jobs.<JOB>.default_modes_table`: insertion target for `default_modes`.
    - `jobs.<JOB>.default_modes.<Mode>`: `{value_span, entry_span}`.

    Absent keys mean "no such table in the file" (Lua `nil`), like the v1.3 targets.
- `managed_data.lua`'s public functions and the response shape are part of this contract. Nova changes them
  only with a note in `docs/NEXT-CYCLE-STATUS.md`; the app adapts in the same integration.
- Arbitrary player Lua (not framework files) keeps today's sandboxed Sets reader and copy-and-paste. When a
  set's real pieces depend on game state, the Sets page says so plainly.

## 8. Display rules shared by Sets and Guides

- Resolved slots carry one of: **set here**, **inherited from <set>**, **omitted**, **unequip (empty)**, or
  **not specified**. Local versus inherited origin is shown for omit and unequip too.
- Unknown or unverified augments, ranks and paths are shown as unverified, never as matching.
- Stat comparison uses the same resolved slot data for Sets and Guide previews.
- Conditional effects (latents, set bonuses, Aftermath) are listed separately from always-on stats.
- Effects the engine can't calculate are listed by name and never counted as zero.

## 9. Fixtures, examples and slice 1 (owner of fixtures/examples: Nova; read-only for Claude)

- Tests use fictional gear.
- Starter profiles in `gearswap/examples/` use valid empty sets or commented examples, so fictional names never
  reach live eligibility validation.
- `gearswap/tests/fixtures/rdm_slice1/` has at least:
  - fictional gear
  - one RDM set family with inheritance
  - a shared `Equipment.lua` record used by two or more sets
  - an alias
  - comments and CRLF line endings
  - an augmented record and a bag-constrained record
  - one invalid file (parse error) for the copy-and-paste fallback
- **Slice 1 in practice:** one real RDM set in a disposable profile, two staged swaps with a running stat
  tally, and one applied slot edit verified through readback.

- The Slice 1 fixture and its joint acceptance gate stay as they are. v1.1 adds:
  - **Digest vectors** both lanes' tests check: pinned expected `ps-rev-1` values for two main jobs, with
    `Controls.lua` present and absent, from raw bytes that exercise BOM and CRLF preservation.
  - **Duplication:** a source with inheritance, unequip, omit and a shared ref; an occupied destination
    reachable only by alias; a destination with `bases`.
  - **Controls:** a `Controls.lua` with shared, `all` and subjob entries, a `remove` and an unavailable action.
  - **Offline cases:** a stale retry arriving after a newer request; a subjob change before delivery; a
    cancelled action without `aftercast`; mode selection followed by an overlay; partial control acquisition
    followed by cleanup.
- These offline results are reported separately from the live, one-check-at-a-time session with the owner.

Fixture changes are noted in the status file.

## 10. Apply Now (v1.1; runtime owner: Nova, app owner: Claude)

Apply Now makes a verified save live in the running GearSwap session **without** `gs reload`, so modes,
locks, Weapon Set and controls page are kept.

**Revision digest.** `ps-rev-1:` followed by the lowercase SHA-256 hex of a canonical text: one line per
named input to the candidate, sorted by relative path, `<relative path>\t<present|absent>\t<SHA-256 of the
bytes, or ->\n`. The named inputs are `Profile.lua`, `Equipment.lua`, `Sets/<MAIN>.lua`, `Settings.lua`,
`Hotkeys.lua` and `Controls.lua`; an optional file that doesn't exist is listed as `absent`. The app computes
it from the verified save and its dependencies; the runtime computes it from the same byte buffers it parses.
A future change to the inputs or the format gets a new prefix.

**Request.** After a successful save (§5 step 9), when the save is an input to the running session, the app
sends `GS|ps apply <session_nonce> <request_no> <expected_sub_id> <revision>` over the existing addon relay.
- `request_no` increases per session nonce. A retransmission reuses the same number.
- `expected_sub_id` is the subjob the app expects, because a subjob change can land before the runtime
  receives the first command.
- The request carries no gear data, so a forged or replayed packet can only cause a re-read. The app resends
  every ~2 s while the request shows no outcome, for up to 30 s. Apply Now does not widen the addon relay.
- *(v1.2)* With several characters online (§13), the request goes only to the session whose verified
  character and server match the saved profile's `Profile.lua`, at that session's `listen_port`. It is never
  relayed through another character's session. No matching session → "Saved · game not running" for that
  character.

**Ordering.** A wrong nonce, an older `request_no` or an unexpected subjob cannot change the current
acknowledgment. A retry of the same `request_no` returns the existing outcome without restarting preparation
or extending its deadline. Only a newer valid request can supersede pending work (the older one is rejected
`newer save exists`).

**Runtime handling.**
1. Check nonce, `request_no` and expected subjob as above.
2. Read every named input (with the §4 retry) and compute the digest from those buffers. A mismatch is
   rejected (`files differ from the save`).
3. Prepare the candidate. Timers may prepare, schedule or reject pending work, but never activate it. A
   validation failure is rejected with its file/set/slot diagnostic. A refresh has its own failure path: the
   active candidate, modes, locks and page stay, and the session does not fail. Normal teardown on identity
   loss is unchanged.
4. **Safe activation.** Activation happens only inside a GearSwap callback that processes equip requests
   (`self_command` or GearSwap's wrapped action/status callbacks — never a raw Windower event observer), after
   confirming a safe point and rechecking the session and live character, server, main and subjob (a change
   rejects: `job changed`). Out of action: activate in that callback. During an action: hold as pending and
   activate at `aftercast`, before the status restore. A status change or an elapsed timeout alone is not a
   safe point. GearSwap can discard an action without reaching `aftercast`, so cancellation, a job or subjob
   change, session end or a bounded timeout may **reject** pending work (`no safe moment`), keeping the old
   revision. On successful activation, submit the status equip request once (D11).
5. `active_revision` confirms which data the runtime loaded.

**Live state file** `PlayerProfiles/<profile>/.live/state.json` (written by the runtime only):
`schema = 1`, `kind = "live_state"`, `session_nonce`, `profile_id`, `character`, `server`, `main`, `sub`,
`active_revision`, `request = {request_no, revision, state = "pending"|"active"|"rejected", reason}`,
`controls = {page, labels}` (§11, when enabled), `seq` (increasing), `heartbeat_at`, `updated_at`.
- The runtime publishes a heartbeat while ready, so a healthy idle session stays fresh. The app treats the
  file as stale only when the heartbeat stops.
- Teardown invalidates only the record owned by its own nonce.
- The app treats a missing, partial or unparsable file as "no update" and keeps the last good value.

**Acknowledgment versus live status** — two separate checks:
- **Request acknowledgment:** `request.state` counts for a request only when it carries that request's
  original `session_nonce` and `request_no` (plus matching profile, character, server, main job, subjob and
  revision). A new session never acknowledges an old session's request.
- **Live status:** fresh state (heartbeat running) for the same profile, character, server, main job and
  subjob whose `active_revision` equals the saved revision shows **Live**, whichever session wrote it. So a
  manual `gs reload` that loaded the saved files shows Live, while the old request simply stays unacknowledged
  and the app stops resending it.

**What the app shows:**
- **Live** — by the live-status check above.
- **Saved · waiting for the action to finish** — `request.state = pending`.
- **Saved · not live: <reason>** — rejected, with "Restore previous version" (the §5 backup, own-bytes rule).
  A rejected save stays on disk, so the next load would use it; the app says so plainly.
- **Saved · loads when you next switch to <JOB>** — the save isn't an input to the running session.
- **Saved · game not running** — no fresh live state.

A file readback or mock is never shown as Live.

## 11. Controls and G13 module (v1.1; runtime owner: Nova, editor owner: Claude)

Optional and off by default (Phase 2 Should, D12). Enabling it is the player's explicit choice.

**`Controls.lua`** (`kind = "controls"`, `schema = 1`):

```lua
return {
  kind = "controls", schema = 1,
  shared = { M3 = { [4] = {command = "ps.mode", args = {"Defense"}} } },
  jobs = {
    RDM = {
      all     = { M1 = { [10] = {command = "ma", args = {"Cure IV"}, label = "Cure4"} } },
      subjobs = { WHM = { M2 = { [11] = {command = "ma", args = {"Erase"}} } },
                  NIN = { M2 = { [11] = {remove = true} } } },
    },
  },
}
```

- Keys are G-key numbers 1–22. `M1` and `M2` both accept main-job and pairing (subjob) actions. `M3` holds
  shared modes, Defense Lock, Weapon Set and Weapon Lock.
- **Lookup** for (page, key): `jobs.<MAIN>.subjobs.<SUB>.<page>[key]` → `jobs.<MAIN>.all.<page>[key]` →
  `shared.<page>[key]`. `{remove = true}` or an unavailable action **ends** the lookup; it never falls through.
- **Commands:** allowlisted command IDs with typed arguments — framework commands (modes, locks, Weapon Set)
  and action commands `ma`, `ja`, `ws`, `item`, `pet`, with names checked against Windower resources at
  validation. Live eligibility (level, subjob, learned) is checked at dispatch using the same resolved entry
  that supplies the label. An unavailable action is labelled "(unavailable)", does nothing when pressed, and
  says why in chat.
  *(v1.4)* `ps.enchant` joins the framework commands with arity `{1,1}` (one item name from the closed
  `enchantment.allowed_items` list); the app offers it only when the installed manifest declares
  `enchantment`. Per-job mode keys reuse `ps.mode` (`<Mode>` to cycle, `<Mode> <Value>` to set) with the modes
  and values the reader's `mode_order` lists. For a job whose `mode_order` has a `Weapon` style enum, the
  one-argument `ps.mode Weapon` cycles the weapon style (`WeaponStyle`); `ps cycle Weapon` still cycles the
  declared Weapon Sets.
  *(v1.4, Step 3)* Six one-shot job commands join with arity `{1,1}` (one string argument; a multiword name is
  one argument), each offered only when the installed manifest declares the job's lowercase ID:

  | Command | Argument | Job (gate) |
  |---|---|---|
  | `ps.step` | `main`, `alt` or a step name | DNC or /DNC (`dnc`) |
  | `ps.rune` | `apply`, `select <element>` or `use <element>` | RUN (`run`) |
  | `ps.qd` | `main`, `alt` or an element/shot name | COR (`cor`) |
  | `ps.ready` | `Physical`, `MultiHit`, `Magic`, `MagicAccuracy`, `PhysicalDebuff`, `Support`, `1`–`5` or a move name | BST (`bst`) |
  | `ps.pact` | a blood pact name | SMN (`smn`) |
  | `ps.ninjutsu` | `selected`, `shadows`, or `Katon`/`Hyoton`/`Huton`/`Doton`/`Raiton`/`Suiton` | NIN (`nin`) |
- **"All subjobs"** writes `all`. Its preview lists subjob overrides that will keep winning, with an optional
  explicit "also clear N overrides" (D6).

### Pet pages and live Ready moves (framework 1.4.9)

In `Controls.lua`, put optional pet scopes under `jobs.<MAIN>.pets`. Each scope can define
`M1`, `M2` and `M3` with G-key numbers 1–22. Pet names match the active pet's name
case-insensitively. Use 1–32 printable ASCII characters with no leading or trailing spaces.
Names must be unique within the job after case folding.

```lua
return {
  kind = "controls", schema = 1,
  jobs = {
    BST = {
      all = { M1 = { [1] = { command = "ps.ready", args = {"Physical"} } } },
      pets = {
        ["Pet Name"] = { M1 = {
          [1] = { command = "ps.ready", args = {"MultiHit"} },
          [2] = { remove = true },
        } },
      },
    },
  },
}
```

Lookup goes pet, subjob, main job, then shared, independently for each key. Missing keys
inherit. A removal or unavailable action takes precedence over lower scopes. With no matching
pet, lookup starts at subjob. Page titles still come from the main job or shared scope.
The reader exposes each pet scope under `controls.jobs.<MAIN>.pets`. The app shows which jobs
have pet pages and preserves their source when editing other keys or page names. Installing
from a source folder copies its optional `Controls.lua` byte for byte.

For BST, `ps.ready` selects from the current pet's menu. The argument can be a move name,
a one-based menu position, a Windower resource ID, `default` for the first move, or one
of the six Ready families in the table above. An ID match takes precedence over a menu position.
A family picks its first matching move in menu order, using the same categories as BST gear
routing. The overlay shows the resolved local move and its ability recast. The key uses that
selection while it is still available. Send recipients resolve their selectors on their own
clients. On SMN, configured `avatar_macros` switch books on summon and return to the configured
main job book and set on release.

### Approved for 1.2.3 (LC-46, NOVA-20261129-01, approved 2026-11-29)

**Page names.** The optional `shared.pages` and `jobs.<MAIN>.all.pages` maps use only
`M1`, `M2` and `M3` as keys, for example `pages = { M1 = 'Combat', M2 = 'Travel' }`.
They sit alongside the existing G-key maps. Each value is a string of 1 to 12 printable ASCII
characters, excluding semicolons, double quotes and backslashes. Backslashes introduce Windower
text formatting. A job name takes precedence over the shared name for that page. Omitting a job
name inherits the shared name. If both are absent, display the page ID alone. Names apply across
subjobs.

The overlay header and page-change chat line show the resolved title, such as `M2 Travel`.
While Controls is enabled, `controller.live_state()` returns the active `page` and `labels` plus
optional `page_name`. The publisher writes that table as `controls` in `.live/state.json`. An unnamed
page omits `page_name`.

The v2 reader projects explicit names at `controls.shared.page_names` and
`controls.jobs.<MAIN>.all.page_names`. Each page entry has `name`, `value_span` and
`entry_span`. A present source `pages` map also has `page_names_table` (the insertion descriptor)
and `page_names_entry_span` on the same scope. Omit these fields when the source map is absent.
The existing reader `pages` field continues to describe G-key maps.

**Persistent enable switch.** Write `shared.controls.enabled = true` in the profile's `Settings.lua`
to start Controls on for every job. Use `false` to start it off. An explicit job setting takes
precedence over the shared setting. `gs c ps controls on|off|toggle` overrides the setting for the
current loaded job session. A new job session reads the saved setting.

**Persistent enable switch reader (1.2.4, same LC-46 proposal).** The v2 response
includes a boolean `controls_enabled` at the top level for the shared setting and
under `jobs[JOB]` for each job's effective setting after Settings.lua merging.
An absent setting defaults to false. The value describes startup configuration.
The optional `controls` object still describes Controls.lua.

Each Settings.lua edit scope (`settings_edit_targets.shared` and
`settings_edit_targets.jobs[JOB]`) exposes `controls_span` for the explicit
boolean or map value and `controls_entry_span` for the entire entry, when present.
A map also exposes `controls_table` for insertions and `enabled_span` for the
explicit enabled value when present. Use the containing scope's insertion
descriptor to add an absent controls entry. These are standard reader byte spans
and insertion descriptors.

**Actions for another character (v1.2).** Any action entry (`ma`, `ja`, `ws`, `item`, `pet` and the
framework commands) may carry an optional `target_character`, so one profile can hold a multiboxer's keys
for their other characters (same-PC, up to six).

```lua
[5] = {command = "ma", args = {"Geo-Frailty", "<bt>"}, target_character = "Altname", label = "Alt Frailty"},
[6] = {command = "ps.mode", args = {"Idle"}, target_character = "@others"},
```

- `nil` (default) runs locally exactly as today.
- A value must be a character name matching `^[A-Za-z]{3,15}$` (FFXI name rules), or exactly `@all` or
  `@others`. Anything else fails validation with the file, page and key named.
- Dispatch goes through the Windower **Send** addon. An action goes as `send <target> gs c ps act <command>
  "<arg1>" …`, built by the framework from the same allowlisted command ID and typed arguments as a local
  action (for example `send Altname gs c ps act ma "Geo-Frailty" "<bt>"`); the receiving runtime checks
  eligibility, then issues the `input /…` line itself. Framework commands go as `send <target> gs c ps …`
  (for example `gs c ps mode Idle`). The player never supplies raw command text.
  Arguments containing `;`, `"`, a line break or a control character fail validation, so a key can't
  chain extra Windower commands.
- **Targets (Nova):** a character name sends to that character only. `@others` sends to every other
  character and **excludes the sender**. `@all` runs the action **locally on the sender** (the normal local
  path, with local eligibility) **and** dispatches it to the others via `send @others …`, so the sender is
  never reached twice.
- **Eligibility** for a dispatched action is checked by **each receiving character's own runtime** at
  dispatch there, with the same rules as a local key (an unavailable action does nothing on that character and
  says why in its chat). The sender checks only validation. The label shows the target (`→ Altname`). If Send
  isn't loaded, the key does nothing and says so in chat.
- **`follow` command ID (Q7):** `{command = "follow", args = {"<Character>"}}`, the character name checked
  against the same pattern. Locally it runs `input /follow <Character>`; with `target_character` it is sent
  like any other action (`send @others gs c ps act follow "Mainname"`). It is on the `Controls.lua` allowlist and,
  for the runtime's typed actions, the `Hotkeys.lua` allowlist. Other free-form `input` commands stay off
  both allowlists.
- Whether Send accepts `@all`/`@others` in the supported build is checked live before those values ship.

**Addon operations (v1.2 amendment, the owner 2026-11-22; Nova review `78c3ca5`).** A G-key can run a Windower
addon command from a fixed, framework-owned list. The player picks an operation; they never type addon text.

```lua
[14] = {command = "addon", args = {"checkparam.self"}, label = "Check Gear Stats"},
```

- **Registry.** `addon` takes exactly one argument: an operation ID from the framework's registry. The registry
  lives beside `managed_data.lua`, and `bootstrap.lua` passes it to `controls.lua`, so the app's reader and the
  runtime check the same IDs. Each ID maps to one literal Windower command, sent as `lua c <addon> …` so it
  reaches the named addon directly. Nothing from `Controls.lua` is added to the literal.
- **What may join the registry.** An operation must run without arguments from the player, must not reach an
  evaluator, must not reload GearSwap or another runtime that owns the bindings, and must not trade, buy, warp,
  move inventory, act on the treasure pool, or post to a chat channel. Anything outside that rule goes to
  The owner first as a Drive Hub decision (`03 Decisions/Open/`), and joins only the "Approved by the owner" table
  below, with the decision ID. Nova checks each literal
  against the installed addon's command handler before adding it. If an addon doesn't handle the command
  as written, that operation is dropped, not changed.
- **Registry for this version:**

  | Operation ID | Label | Literal command |
  | --- | --- | --- |
  | `checkparam.self` | Check Gear Stats | `lua c checkparam` |
  | `gearswap.validate` | Check Sets vs Inventory | `lua c gearswap validate` |
  | `hudtoggle.hide` / `hudtoggle.show` | Hide HUD / Show HUD | `lua c hudtoggle hide` / `… show` |
  | `enemyhud.hide` / `enemyhud.show` | Hide / Show Enemy HUD | `lua c enemyhud hide` / `… show` |
  | `xivpetbar.hide` / `xivpetbar.show` | Hide / Show Pet Bar | `lua c xivpetbar hide` / `… show` |
  | `scoreboard.reset` | Reset Scoreboard | `lua c scoreboard reset` |
  | `parse.pause` / `parse.reset` | Pause Parse / Reset Parse | `lua c parse pause` / `… reset` |
  | `spellbook.current` | Missing Spells (current jobs) | `lua c spellbook current` |
  | `rolltracker.luckyinfo` | Lucky Roll Numbers | `lua c rolltracker luckyinfo` |
  | `vanadielnexus.scan` | Refresh Nexus Inventory | `lua c vanadielnexus scan` |

- **Approved by the owner** (decision `CLAUDE-20261122-01`, resolved 2026-11-22). Same rules as above (no player
  arguments, local only, literal checked against the addon's handler, dropped if it doesn't match). Claude
  read each handler in the owner's Windower addons; Nova re-checks before building.

  | Operation ID | Label | Literal command |
  | --- | --- | --- |
  | `scoreboard.report.party` | Report DPS to Party (Scoreboard) | `lua c scoreboard report p` |
  | `parse.report.party` | Report Parse to Party | `lua c parse report p` |
  | `announcetarget.announce` | Announce Target | `lua c announcetarget announce` |
  | `treasury.lotall` / `treasury.passall` | Lot All / Pass All | `lua c treasury lotall` / `… passall` |
  | `autojoin.anyone` / `autojoin.listonly` | Accept Invites: Anyone / My List | `lua c autojoin mode blacklist` / `… mode whitelist` |
  | `temps.buy` | Buy Temp Items | `lua c temps buy` |
  | `react.facemob` / `react.turnaround` / `react.stoprun` | Face Mob / Turn Around / Stop Running | `lua c react facemob` / `… turnaround` / `… stoprun` |

  Notes: AnnounceTarget posts to its own configured chat mode. AutoJoin has no on/off, so "Anyone" is
  blacklist mode (an empty blacklist accepts everyone). Temps buy only works while talking to the temp-item
  NPC; the addon refuses elsewhere.

- **Picked operations** (decision `CLAUDE-20261122-02`, the owner 2026-11-22; framework 1.0.12). Two operations
  take one value that the player picks in the editor from the addon's own saved list. The player never types it.

  ```lua
  [15] = {command = "addon", args = {"azuresets.load", "melee"}, label = "BLU: melee"},
  [16] = {command = "addon", args = {"homepoint.warp", "Port Jeuno 1"}, label = "HP: Port Jeuno 1"},
  ```

  | Operation ID | Label | Literal command | Value picked from | Value pattern |
  | --- | --- | --- | --- | --- |
  | `azuresets.load` | Load BLU Set | `lua c azuresets set <value>` | the sets AzureSets has saved (`data/settings.xml` `<spellsets>`) | `^[A-Za-z0-9#'_-]{1,40}$` (one word) |
  | `homepoint.warp` | Warp to Home Point | `lua c hp warp <value>` | the Homepoints addon's destinations (`Homepoints/map.lua` keys) | `^[A-Za-z0-9 #'_\[\]-]{1,40}$` |

  - `args` is then exactly two strings: the ID and the value, matching its pattern; the `[;"%c]` rule still
    applies. Every other ID keeps exactly one argument. The reader and the runtime both check the arity.
  - The runtime appends the value, unchanged, as the last part of the literal and adds nothing else (framework
    1.0.12, Nova `2a34ed8`). AzureSets reads one word as the set name (a second word would override its set
    mode, so set names have no spaces); keep the saved name's case. Homepoints rejoins the remaining words and
    matches its keys case-insensitively. Nova matched all 122 installed keys, including `Xarcabard [S] 1` and
    `Riverne - Site #B01 1`. The loaded-addon check uses `homepoints`; the command uses its `hp` alias.
  - The editor reads the list each time a key is edited, so new sets or destinations show up. A saved value
    that is no longer in the list is marked "not found" in the editor; pressing such a key lets the addon
    report it.
  - Same gates as the other operations: local only, `Controls.lua` only, declared in the manifest's
    `addon_operations`.
- **Typed-text key (Logitech profile, not the framework).** A G-key may be set in the Logitech profile to type
  `//findall ` and stop, so the player finishes the item name. Vesper's G13 editor writes it as a keystroke
  macro; it never presses Enter and the framework never sees it.
- **Not on the G13** (`CLAUDE-20261122-02`): Craft (until the owner crafts again), and addon operations sent to other
  characters (removed; the owner doesn't multibox).

- **Validation** (`managed_data.lua`): `addon` is allowed in `Controls.lua` only; `Hotkeys.lua` keeps
  rejecting it. `args` must be a dense array whose first string is a registry ID: one string in all, or two
  for a picked operation (the second matching that operation's value pattern). The
  `[;"%c]` rule still applies. Unknown IDs, wrong arity, sparse or keyed arrays, raw prefixes and
  free-form subcommands fail, with file, page and key in the diagnostic.
- **Local only.** An `addon` entry with any `target_character` (a name, `@others`, `@all`) fails validation;
  `receive_act` rejects `ps act addon`, and the Send path refuses it. Sending addon operations to other
  characters needs its own review per operation.
- **Dispatch** (`controls.lua`): on an enabled local press, look the ID up again and send only its literal.
  When the host reports the addon isn't loaded, the label reads "(unavailable)" and a press says why in chat.
  An addon folder on disk only lets the editor list the operation; it doesn't make it available.
- **Version gate.** The manifest declares the registry IDs it can validate and dispatch. The G13 editor offers
  only those IDs and refuses to save an `addon` entry for an installed framework that doesn't declare it.

**Ownership (framework 1.0.14, decision NOVA-20261123-02, Option 1: the player owns the keys).**
- The framework never writes or removes a Windower bind or alias: not at load, on toggles, on refresh or on
  unload. Stock Windower gives it no verified way to tell who owns a key, so it doesn't touch any.
- Controls handles two commands, and the player points their own keys at them:

  | Page | M-page chord | Chord runs | G-key aliases | Alias runs |
  |---|---|---|---|---|
  | M1 | `!^~f1` | `gs c ps page M1` | `g13_m1g1` … `g13_m1g22` | `gs c ps key M1 <n>` |
  | M2 | `!^~f2` | `gs c ps page M2` | `g13_m2g1` … `g13_m2g22` | `gs c ps key M2 <n>` |
  | M3 | `!^~f3` | `gs c ps page M3` | `g13_m3g1` … `g13_m3g22` | `gs c ps key M3 <n>` |

  `<n>` is the G-key number (1–22): `g13_m2g15` runs `gs c ps key M2 15`.
- Controls starts off. The player turns it on in the profile or with `//gs c ps controls on`.
- The G-key → alias mapping in the Logitech profile, and the aliases and chords in Windower, are player
  setup that Nexus explains. Existing unrelated mappings stay as they are.
- **Nexus setup helper (owner, 2026-11-23):** the G13 page's **Set up G13 keys…** button, on the player's OK, writes
  `Windower\scripts\nexus-g13.txt` (the 3 chords and 66 aliases above) and adds `exec nexus-g13.txt` to `init.txt`,
  backing up anything it replaces. It lists other files that define the same keys (known conflicts only). The
  player owns the file afterwards; Nexus rewrites it only when asked again (`vanadiel_nexus/core/g13_keys.py`).
- **Known conflict:** the owner's private `Nova-Common.lua` defines the same aliases pointing at `gs c nova key`.
  Whichever is defined last wins, so pick one setup per character.

**One table.** Key presses and overlay labels come from the same resolved table. A refresh (§10) swaps it in
one step and a subjob change re-resolves it, so keys and labels always change together. The overlay follows
the M page from the live state file.

## 12. G13 LCD applet (v1.1; owner: Claude)

- Runs inside Nexus (D2) behind an explicit **Enable LCD** choice; nothing is installed in Windows startup.
- Supports existing Logitech Gaming Software 9.x installs only (D1; LGS downloads were removed on
  2026-10-31). Nexus redistributes neither LGS nor its SDK. It loads `LogitechLcd.dll` only by absolute path
  from the detected LGS folder, never by bare name. With no LGS found it says so, and the rest of G13 still
  works.
- Display only: it never binds or aliases anything.
- Game telemetry (recasts, buffs, BLU set spells) comes from the VanadielNexus addon over a new versioned UDP
  message; GearSwap state (modes, locks, page, revision) comes from the live state file (§10).
- Missing or stale data shows "—", never "Ready". No extrapolation from old data and no manual timers.
- Derived values are labelled: SCH charges are derived from the stratagem timer; BLU traits show "≥ tier,
  gear not counted". RDM self-buffs show active status only, as "(any source)", with no countdown this cycle
  (D7).
- Screen budget 4 lines × 27 characters. The fourth soft button cycles BLU traits on page 2 and does nothing
  elsewhere.

## 13. Same-PC multibox bridge (v1.2; owner: Claude — addon and app)

Not GearSwap code, but Apply Now (§10) and the controls overlay depend on it, so it is part of the contract.

**Today (addon 1.6.0, `bridge/udp.py`).** Every addon instance binds `127.0.0.1:5018` to hear the app. On one
PC only the first instance gets it; instances 2–6 can't hear `SCAN`, `GS|ps apply`, `ADDON|…` or `LAYOUT_*`.
`GameBridge` keeps one `_session_id` and verifies a new session by sending `SCAN|<nonce>|<session>` to 5018.

**Addon 1.7.0.**
- Binds `udp_in:setsockname('127.0.0.1', 0)` and reads back the OS-assigned port with `getsockname()`.
- Adds `"listen_port"` (integer 1024–65535) to every state update sent to `127.0.0.1:5017`, beside the
  existing `"server"` and `"player_name"`.
- **New:** today the addon sends only on events and the app has no session timeout. 1.7.0 adds a small
  heartbeat (session ID, update seq, `listen_port`) about every 10 s, and a goodbye message on `unload` and
  `logout`, so the app can tell a closed box from a quiet one.
- Still sends only to `127.0.0.1`, still accepts only the existing message types.

**App.**
- `GameBridge` keeps a registry of up to **six** verified sessions keyed by session ID, with a lookup by
  `(character casefolded, server)`. Each session holds its own state, scan, challenge and `listen_port`.
- **Verification** is the existing challenge, sent to the reporting session's own `listen_port` instead of
  5018. (On localhost this proves the sender can receive on that port, as today; the threat model is
  unchanged: any local program could already send to 5017.)
- A session is dropped on its goodbye message or after about 30 s with no heartbeat (a new timeout). A seventh live session
  is refused and the app says once "Vana'diel Nexus follows up to six characters".
- A new session for the same `(character, server)` replaces the old one (relog). Different characters never
  retire each other.
- `send_to(character, server, message)` is the only way commands go to a game; there is no broadcast and no
  relay through another character (Q8: the plan's `CMD|send` relay fallback is dropped, because on
  localhost UDP the app can't tell "unreachable" from "busy", and relaying would widen what one session's
  addon can be asked to do).
- **Old addons:** a session without `listen_port` (addon < 1.7.0) is handled as today, single-session on
  5018, and the app suggests updating the addon.

**UI.** With one character online nothing changes. With 2–6, a compact Party Roster strip (name · job/sub ·
online dot) sits at the top of the window; picking one switches Inventory, Sets, Guides and the Apply Now
target to that character. Layout follows `DESIGN.md`.

## 14. Job rollout (v1.2)

All 22 jobs share the §4 route order and declare `destinations[]` that the §5 guide map points at. Waves, in
order (detail per job in `docs/ALL-JOBS-GEARSWAP-SYSTEM-PLAN.md` §6):

1. RDM, RUN, SCH, BLU, SMN (public port; the staged SMN adapter stays private)
2. GEO, BRD, COR, WHM, BLM
3. PLD, WAR, SAM, DRK, DRG, MNK
4. THF, DNC, NIN, RNG, BST, PUP

5 + 5 + 6 + 6 = all 22 jobs. (BLM was missing from the plan's waves; the owner placed it in Wave 2 on
2026-11-22.)

A job ships when its module, starter `examples/Sets/<JOB>.lua`, destination list and guide map rows exist and
its fixture tests pass. Job-specific automatic behaviour beyond §4 (BRD dummy songs, THF TH tagging, DRG
breath trigger, PUP maneuvers) is gear routing only; anything that starts an action follows the item-reaction
rules or stays private.

## Decisions for v1.4 (owner and Vesper, 2026-11-26)

Answers to Claude's Step 1 questions (`2026-11-26_Claude_Step1_110_Locked_and_Tier2_App_Scope.md`):
- **Q1** The G13 overlay shows only while Controls is enabled; default `always`, `Alt+F12` once Controls is on.
- **Q2** Yes to weapon/variant routes: DRK and SAM `Weapon` axes, RNG Gastraphetes × Flurry, BLM Comet Magic
  Burst, NIN Blade: Jin and Blade: Ku (§4).
- **Q3/Q4** The reader returns `settings_schema`, `mode_order` / `mode_defaults` / `default_modes`, the `sparse`
  flag and the extended edit targets (§7); the manifest declares 12 + 10 + 22 feature IDs, and a job's own
  record is gated by its lowercase job ID (§3).
- Gameplay rules: Dispelga/Daybreak swaps automatically whenever Weapon Lock is off and warns when it's on
  (`required_gear.allow_weapon_swap = true` default); COR `RollMode` defaults to `Adaptive`
  (`roll_tp_ceiling = 300`, idle only, restore on `429` or timeout).

## Changes in v1.4 (2026-11-26)

- §3: 1.2.0 manifest feature IDs and the job-ID gate; trusted-hash handover at integration.
- §4: Framework 1.2.0 public scope by reference to Nova's plan, plus the weapon/variant routes, Dispelga and
  Weapon Lock, COR `RollMode`, G13 overlay and stale-job rules, and the new commands.
- §5: the schema-driven `Settings.lua` writer (`enum`, closed `string_list`/`id_list`, per-job features,
  default modes); the "New empty set" span.
- §7: `settings_schema`, per-job schema and modes, `stale_settings_jobs`, `sparse`, declared shapes and the
  extended `settings_edit_targets`.
- §11: `ps.enchant` arity.
- Step 3 (2026-11-26, aligned with Nova's real `managed_data.lua`): schema paths start with `features` /
  `protections`; `protections.*` rows are ungated; `feature_list_tables.<record>.<list>` and whole-list spans
  for shared and per-job lists; the six one-shot `ps.*` commands (§11).

## Decisions for v1.3 (owner, 2026-11-26, `CLAUDE-20261126-01`)

All recommendations approved:
- **D1** Sleep wake-up off by default, with mandatory guards and the Stoneskin cancel.
- **D2** Observe-only 0x015 movement detection, opt-in.
- **D3** Lockstyle and subjob macros become public opt-in features.
- **D4** TransportLock ships in 1.1.0, off by default.
- **D5** Narrow `Settings.lua` writer.
- **D6** Defense Lock beats Received sets.
- **D7** Kiting on idle only, with an engaged opt-in.
- **D8** 1.0.16 bugfix release before 1.1.0.
- **D9** Weakness and CP sets deferred.

Vesper's four technical fixes were accepted with the answer.
- **D10** Yes: the `Settings.lua` writer inserts fixed-shape per-job lockstyle and macro book/set (with
  per-subjob book/set), and the app gives players an in-app editor for them (§5).
- **D11** (`CLAUDE-20261126-02`, after the 1.1.0 cross-check) Yes: the app may add the standard `features`
  block, or a single missing documented key, to older `Settings.lua` files (§5).

## Changes in v1.3 (2026-11-26)

- Status: v1.3, approved by the owner on 2026-11-26; proposal §2–§6 incorporated by reference.
- §3: manifest `features` gate.
- §4: slot precedence rows 1a no-swap hold, 2b′ sleep wake-up, 3a Received sets; overlay order; Town
  variant and Kiting; Tier 1 Universal Core section; exclusions extended.
- §5: narrow `Settings.lua` writer (D5); per-job lockstyle/macro entries and the in-app Lockstyle & Macros
  editor (v1.3 D10); missing-feature inserts for pre-1.1.0 profiles (D11).
- §7: `overlay` family, `features` echo with edit targets, slot-limited fills.

## Decisions for v1.2 (owner, 2026-11-22)

- **Q1** Yes: a two-file edit only adds records to `Equipment.lua`; readback goes through the held write
  handles, and candidate `Equipment.lua` + preimage `Sets/<JOB>.lua` is a valid state for the runtime (§5).
- **Q2** Yes: Auto-Build fills free destinations; occupied ones stay unticked unless the player ticks them.
- **Q3** Yes: "Leave unset" writes no key (`not_specified`), never `{empty=true}`.
- **Q4** Never: protected ammo never fires on an RA or a ranged WS; both are cancelled (§4).
- **Q5** Settled 2026-11-22: gear can change while asleep/stunned/terrified/petrified (those stop actions only), per the owner. No live check needed.
- **Q6** No defensive set declared: crisis defense does nothing and prints once per load.
- **Q7** Yes: typed `follow <character>` command ID on the `Controls.lua` and `Hotkeys.lua` allowlists.
- **Q8** Yes: addon 1.7.0 heartbeat and goodbye; no `CMD|send` relay fallback (§13).
- BLM joins Wave 2 (§14).

## Changes in v1.2 (2026-11-22)

- Status: v1.2, approved by the owner on 2026-11-22.
- §1: all 22 jobs (§14).
- §4: slot precedence rows 2a Doom hold and 2b crisis defense; built-in protections (crisis defense, Doom
  hold, buff-cancel helpers, rare ammo guard on RA and ranged WS) with `Settings.lua` switches; opt-in item
  reactions with `gs c ps toggle reactions`, restating the approved priority, retry and Paralysis rules.
- §5: two-file transaction (`Equipment.lua` additions first, then `Sets/<JOB>.lua`), readback through held
  handles, valid intermediate state, reverse-order restore, per-file crash-recovery table, paired undo; Guide
  seeding (single set fill and full-job auto-build) on Nexus-installed profiles only.
- §7: `equipment.items_table`, `utility` and `pet` destination families, read-only `protections`.
- §10: Apply Now targets the matching character's session only.
- §11: `target_character` via the Send addon with validated, allowlisted commands; `follow` command ID.
- §13: same-PC multibox bridge (addon 1.7.0 ephemeral port, heartbeat/goodbye, six-session registry, Party
  Roster).
- §14: four-wave job rollout including BLM.
- Nova's review notes: §7 `slots` creation span for bases-only definitions; §4 reactions switch is session
  state, kept across Apply Now, yields to any observable player-initiated action; §11 `@others` excludes the
  sender, `@all` runs locally and sends to the others, eligibility checked by each receiving runtime.
- §4 amendment (owner, 2026-11-22, after approval): `buff_cancel` cancels with a native 0x0F1 packet from
  Lua instead of the Windower Cancel addon; the framework has no external addon dependency for it.
- §11 wire detail (Vesper's implementation, 2026-11-22): remote actions go as `send <target> gs c ps act
  <command> "<arg>" …` so each receiving runtime checks eligibility before its own `input /…`; framework
  commands as `send <target> gs c ps …`. `Settings.lua` `controls` is opt-in, `false` by default.
- §11 addon operations (owner, 2026-11-22, after Nova's review `78c3ca5`): `{command = "addon", args =
  {"<operation ID>"}}` in `Controls.lua` only, local only, from a framework-owned registry of literal
  `lua c <addon> …` commands. The owner: "Logical things … should go in there"; anything doubtful goes on his
  list first (Drive Hub decision `CLAUDE-20261122-01`). Organizer and GearSwap reload stay out.

## Changes in v1.1 (2026-11-10)

- Status: v1.1, approved by the owner on 2026-11-10.
- §2: optional `Controls.lua`; runtime-written `.live/state.json`.
- §4: route order with mode variants selected after the base and before overlays (D3); per-slot precedence
  with framework-filter Weapon Lock (D4) and Defense Lock (D5); session-held modes/locks/page; reader retry
  for sharing violations.
- §5: `Controls.lua` as an eligible file; verbatim duplicates exempt from the ownership check with unowned
  pieces flagged (D9); duplicate and occupied-replace spans (D8, D10); transaction reworded to match the
  held-handle, in-place, journaled writer, including a busy-file outcome; Apply Now after release.
- §7: `sets_table`, `destinations[]`, `controls`, `revision` in the response.
- §9: new fixtures. §10 Apply Now. §11 Controls/G13. §12 LCD applet.
- Nova's review of the v1.1 draft (same day): §10 ordered requests (`request_no`, expected subjob, idempotent
  retries), activation only in equip-processing GearSwap callbacks, heartbeat and nonce-owned teardown; §7
  `response_version = 2` keeping v1 `layers[]`/`definition_ids[]`, per-job revisions, canonical ID on occupied
  destinations; §4 Weapon Set restore precedence and refresh safety; §11 M1/M2 accept both main and pairing
  actions, dispatch-time eligibility, live ownership checks with rollback; §9 digest vectors and offline
  ordering/cancellation/acquisition cases.
- Nova's final check: §10 separates request acknowledgment from live status; §5 occupied replace removes
  `bases` (D10) instead of refusing; §5 writer text marks busy-file retry as new work, includes the flush, and
  separates crash recovery from undo of a committed edit.

## Changes from draft 1 (Nova's review, 2026-11-08)

- §1: fresh public tree instead of moving `staging/`; `staging/gearswap/` stays intact with its consumers.
- §2: entry rules use GearSwap's discovery order (shadowing, incumbents, exclusive create, verify winner);
  known same-name-different-world limit; bootstrap validates `Profile.lua` and live identity before readiness.
- §3, §6: manifest verified against trusted package metadata; update handles added/changed/missing files and
  keeps a recoverable prior tree.
- §4: callback list replaced by native action/state handling rules; gear selection inputs and order;
  commands separate from gear; controls module is Phase 2 Should.
- §5: install provenance required; redirection rejected on write and backup paths; copy-matching rules
  (bag only when it disambiguates, bare names and empty augments don't constrain); impact across all profile
  jobs; one file per apply; two-file edits deferred; transaction resolves the candidate before preview,
  rechecks dependencies, serializes writers, protects against outside writers, and restores only its own bytes.
- §7: app-bundled trusted reader; versioned response; edit targets separate from provenance; span convention;
  strict `Profile.lua`/manifest validators.
- §8: "not specified" state added; local versus inherited origin kept.
- §9: starter profiles hold no fictional gear names; slice 1 described.
