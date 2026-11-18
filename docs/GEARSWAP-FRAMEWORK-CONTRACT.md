# Packaged GearSwap framework contract (v1.1)

Status: **v1.1 APPROVED by Jason on 2026-11-10** (occupied-destination replace removes `bases`, option A).
v1.0 was approved on 2026-11-08. Any change needs Jason's OK.
v1.0 drafted by Claude on 2026-11-08 from the approved design `docs/designs/next-cycle-framework-and-compare.md`.
Draft 2 applied Nova's review of draft 1. v1.1 draft (Claude, 2026-11-10) applies the joint review of the
player controls and Nexus editing addendum (`VN-gearswap/docs/GEARSWAP-FRAMEWORK-SPEC.md`), Jason's decisions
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
framework. v1's Mote lifecycle and SMN alias sections apply only to Jason's private SMN adapter.

## 1. Repository layout (owner: Nova, except where noted)

| Path | Contents |
|---|---|
| `gearswap/PlayerSystem/` | A **fresh** public tree. Not a move of `staging/` |
| `gearswap/PlayerSystem/core/` | `managed_data.lua` reused as the shared public reader/resolver. Lifecycle, ownership, eligibility and checked Windows file reads selectively adapted from staging. Dispatch on native callbacks |
| `gearswap/PlayerSystem/jobs/` | Maintained job logic: `RUN.lua`, `SCH.lua`, `RDM.lua`, `BLU.lua` this cycle |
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
still needs an in-game check on the supported Windower runtime; it is part of Jason's slice 1 in-game check.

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
- Personal content is not in public defaults: character names, Jason's gear file, legacy augment libraries,
  Jason's private G13 aliases and Logitech M-buttons, HUD, F-key binds, macro books, lockstyle, addon
  integrations. Optional modules are off by default, and each one cleans up only the binds and resources it
  owns. (The public controls module in §11 is a separate, opt-in replacement, not Jason's private content.)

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

Modes no longer apply last. (This changes the order in spec line 23; Jason decision D3.)

### Slot precedence and locks (v1.1)

Highest first, per slot:

| # | Rule | Slots |
|---|---|---|
| 1 | The player's own native `gs disable` / `enable`. The framework never calls native disable/enable for its locks, and honors native disables (GearSwap queues an equip to a disabled slot until enable) | Any the player disabled |
| 2 | **Weapon Lock:** automatic swaps never write these slots. A deliberate Weapon Set selection writes them for that swap and leaves the lock on | `main`, `sub`, `range`; `ammo` only when the selected Weapon Set specifies ammo (D4) |
| 3 | **Defense Lock:** the selected defensive set is applied after the route and wins only in the slots it specifies (D5). Fast Cast and other action gear still apply in slots it leaves unspecified | Slots the defensive set specifies, excluding Weapon Lock slots |
| 4 | Action route (steps 1–3 above) | Any not blocked above |
| 5 | Status route, re-equipped after the action and whenever a mode or lock changes out of action | Any not blocked above |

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

Modes, locks, the selected Weapon Set and the controls page live in the **session**, not in the prepared
candidate. A refresh (§10) swaps only the candidate and keeps session state. A load, `gs reload` or main-job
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

Each apply changes **one file**.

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
sets, `Settings.lua` and `Hotkeys.lua` (later, by their own editors under the same rules). Deferred: an edit
that needs a new record **and** a reference to it wired up across two files. The app's existing Hotkeys page
editor (`core/hotkeys.py`) never writes `Controls.lua`.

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
- These offline results are reported separately from the live, one-check-at-a-time session with Jason.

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
- **"All subjobs"** writes `all`. Its preview lists subjob overrides that will keep winning, with an optional
  explicit "also clear N overrides" (D6).

**Ownership.**
- **Preflight:** before enabling, Nexus scans Windower scripts and addons for other definers of
  `g13_m{1-3}g{1-22}` or `^!~f1-3` (Jason's private `Nova-Common.lua` and the SMN bridge's alias rewriting
  count) and asks the player to resolve them. The scan finds known conflicts; it doesn't prove ownership.
- **Acquisition and cleanup:** the module verifies current alias and chord ownership when it acquires them
  and again at cleanup. A partial acquisition is rolled back. If ownership can't be established, the module
  stays off and core gear handling keeps working.
- While enabled, the module binds the 66 aliases to `gs c ps key <M> <n>` and the three M-page chords once
  per opt-in ownership lifecycle; on unload it removes only what it set.
- The G-key → alias mapping in the Logitech profile is a player prerequisite that Nexus explains.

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

## Changes in v1.1 (2026-11-10)

- Status: v1.1, approved by Jason on 2026-11-10.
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
