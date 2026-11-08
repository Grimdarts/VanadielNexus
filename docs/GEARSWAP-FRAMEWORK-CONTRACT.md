# Packaged GearSwap framework contract (v1.0)

Status: APPROVED by Jason on 2026-11-08. Any change needs Jason's OK.
Drafted by Claude on 2026-11-08 from the approved design `docs/designs/next-cycle-framework-and-compare.md`.
Draft 2 applies Nova's review of draft 1 (changes listed at the end).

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
| `gearswap/PlayerSystem/modules/` | Optional, off-by-default modules. The controls/G13 module is Phase 2 Should |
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
  G13 aliases and Logitech M-buttons, HUD, F-key binds, macro books, lockstyle, addon integrations.
  Optional modules are off by default, and each one cleans up only the binds and resources it owns.

## 5. Write access (app edits)

### Eligibility

The app may write a file only when **all** of these hold:

1. **Install provenance:** the app's own install record shows Nexus created this exact profile and relative
   path. (The record lives in the app's data, not the GearSwap folder. A file header, file name or
   `Profile.lua` alone grants nothing.)
2. **Profile:** a matching `Profile.lua` that passes the strict validator, for the character/server the
   player selected in the app.
3. **Validation now:** the file passes grammar and semantic validation at write time, not from a cached read.
4. **Path:** a data file (`Equipment.lua` or `Sets/<JOB>.lua`) at a checked path inside the configured root.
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

Not writable this cycle: `path`, `bases`, `aliases`, set IDs, deleting records or sets, settings and hotkeys
(later, by their own editors under the same rules). Deferred: an edit that needs a new record **and** a
reference to it wired up across two files.

### Edit transaction (owner: Claude, Python; Nova reviews the span rules)

1. **Plan:** resolve the file with the shared reader. Patch the original bytes in memory using the parser's
   AST spans and resolve the patched candidate (with every dependency file) before preview. Preserve comments,
   BOM, line endings and all unrelated bytes. If no safe insertion or replacement point can be identified,
   use copy-and-paste.
2. **Preview:** show what changes, every affected set and the slot-level difference. The player confirms.
3. **Backup:** copy the verified preimage to `PlayerProfiles/<profile>/.backups/<file>.<UTC timestamp>.lua`.
4. **Recheck:** recheck the binding, the inventory evidence and the bytes of the destination **and every
   dependency file** used for the preview.
5. **Commit:** Nexus writers are serialized (one at a time across the app). The commit must preserve the
   verified preconditions: a byte check followed by an atomic replace is not enough on its own, because an
   external writer can land in between. The writer holds the destination and dependencies against outside
   writes from recheck through replace (on Windows, handles that deny write sharing). If that protection
   can't be established, refuse.
6. **Read back:** reread the bytes and re-resolve. They must equal the previewed candidate.
7. **Failure:** restore the backup only if the destination still contains this transaction's bytes.
   Otherwise preserve the intervening edit and report where the backup is.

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

Fixture changes are noted in the status file.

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
