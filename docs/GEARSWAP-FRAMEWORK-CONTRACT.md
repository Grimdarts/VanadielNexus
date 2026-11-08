# Packaged GearSwap framework contract (draft 1)

Status: DRAFT for Nova's review, then Jason's approval. Once approved, any change needs Jason's OK.
Drafted by Claude on 2026-11-08 from the approved design `docs/designs/next-cycle-framework-and-compare.md`.

This contract is the boundary between the two lanes. Nova builds everything inside `gearswap/`. Claude builds
the app side (`vanadiel_nexus/`, `tests/`) and the packaging. Neither lane depends on anything the other
builds unless it's written here.

**Relationship to v1.** `docs/GEARSWAP-DATA-CONTRACT.md` (data contract v1) stays in force for:
- the text grammar and limits
- the equipment catalog and job-set record formats
- slot values (`"Name"`, `{ref=…}`, `{empty=true}`, `{omit=true}`)
- inheritance and aliases
- settings and hotkey merge rules
- binding and readiness

This document adds what v1 deferred: the public runtime, packaging, versions, write access, the edit
transaction and the app's read interface. Where the two disagree, this document wins for the public
framework. v1's Mote lifecycle and SMN alias sections apply only to Jason's private SMN adapter.

## 1. Repository layout (owner: Nova, except where noted)

| Path | Contents |
|---|---|
| `gearswap/PlayerSystem/core/` | Maintained runtime: data reader/resolver (`managed_data.lua`, moved from `staging/`), lifecycle, ownership, eligibility, dispatch on native callbacks |
| `gearswap/PlayerSystem/jobs/` | Maintained job logic: `RUN.lua`, `SCH.lua`, `RDM.lua`, `BLU.lua` this cycle |
| `gearswap/PlayerSystem/modules/` | Optional, off-by-default modules (controls/G13/HUD this cycle) |
| `gearswap/PlayerSystem/manifest.lua` | Framework manifest (section 3) |
| `gearswap/examples/` | Starter profile files copied into a new profile (fictional gear only) |
| `gearswap/tests/fixtures/` | Shared fixture profiles. Both lanes' tests read them; only Nova edits them |
| `gearswap/tests/` | Nova's Lua and Python tests for the framework |
| `staging/gearswap/` | Frozen. Nova moves what carries forward into `gearswap/`; the rest stays as history until a later cleanup |

Packaging (owner: Claude): `VanadielNexus.spec` bundles `gearswap/PlayerSystem/` and `gearswap/examples/` as
app resources. Nothing under `gearswap/tests/` ships.

## 2. Installed layout in the player's GearSwap folder

Paths are relative to `Windower/addons/GearSwap/data/`. This keeps v1's names.

| Path | Owner | Install / update rule |
|---|---|---|
| `PlayerSystem/**` | Maintained | Replaced as a whole on update. Hand changes are detected with manifest hashes and backed up before replacing (section 6) |
| `PlayerProfiles/<profile>/Profile.lua` | Player | Created once by Nexus; never overwritten |
| `PlayerProfiles/<profile>/Equipment.lua`, `Sets/<JOB>.lua`, `Settings.lua`, `Hotkeys.lua` | Player | Created once from examples; never overwritten |
| `<Character>_<JOB>.lua` (job entry) | Player, generated | Created only if no file with that name exists. Never overwritten or deleted |

**Entry files.** An entry file is a few lines:
- the binding (profile, character, numeric server ID, job)
- a call into `PlayerSystem`

It follows v1's binding and readiness rules. If the player already has an entry for that character and job
(for example their old Lua), Nexus doesn't touch it. It reports the conflict, and the player decides whether
to rename their old file. Nexus never renames or deletes a player's file on its own.

**Profile.lua** (new, `kind = "profile"`, `schema = 1`):
- `profile_id`
- `character`
- `server` (numeric)
- `created_by = "nexus"`
- `framework_version` it was created with
- `jobs` (list)

This file identifies the profile. It **does not** grant write access on its own (section 5).

## 3. Versions and manifest

There are two independent version numbers:

- **Framework version** (semantic, e.g. `1.0.0`): the release of maintained code. It's in
  `PlayerSystem/manifest.lua`.
- **Data schema version** (integer `schema` in each data file): the format of player data. It changes only
  when the data format changes. A framework release lists which schema versions it reads.

`manifest.lua` is a literal table, readable by the restricted reader:
- `kind = "framework_manifest"`
- `framework_version`
- `reads_schema = {1}`
- `files` = map of relative path → SHA-256 of the shipped bytes

The app uses it to:
- detect the installed version
- detect hand edits to maintained code
- verify an install by reading the files back

## 4. Public runtime (owner: Nova)

- Native GearSwap callbacks only: `get_sets`, `precast`, `midcast`, `aftercast`, `status_change`,
  `pet_midcast`, `pet_aftercast`, `buff_change`, `file_unload`, and pet/ranged/interrupted paths as each job
  needs. No Mote-Include, no Mote globals or sidecars.
- Set paths keep Mote names (`idle`, `engaged`, `precast.FC`, `midcast.Cure`, `precast.WS["Savage Blade"]` …),
  so copied advice still maps onto them.
- Gear comes only from resolved data definitions. Job logic **chooses among declared paths** and may combine
  them (for example `engaged` + a defense overlay). It never invents or picks gear from inventory at runtime.
  Every gear choice must be explainable as "these paths, in this order".
- Resolved definitions are read-only at runtime (v1). Temporary combinations are working copies.
- Required data errors stop initialization with the file, set and slot named (v1). No fallback to example
  gear or another profile.
- Personal content is not in public defaults:
  - character names
  - Jason's gear file
  - legacy augment libraries
  - G13 aliases and Logitech M-buttons
  - HUD
  - F-key binds
  - macro books
  - lockstyle
  - addon integrations

  Optional modules are off by default, and each one cleans up only the binds and resources it owns.

## 5. Write access (app edits)

The app may write a file only when **all** of these hold:

1. It is a data file (`Equipment.lua` or `Sets/<JOB>.lua`) under `PlayerProfiles/<profile>/`, inside the
   configured root, after resolving symlinks and redirects (no traversal).
2. The profile's `Profile.lua` exists and its character and server match the character the player selected
   in the app.
3. The file parses and validates under the v1 grammar now, at write time, not from a cached read.
4. The edit is **explainable**: the app can name the exact target span and list every resolved set whose
   gear changes. Anything it can't explain is refused and offered as copy-and-paste.
5. The written piece is an **owned, confirmed copy** from the current inventory snapshot:
   - Name and augments come from resources and the decoded inventory, verbatim.
   - Planned, unowned or unconfirmed pieces (unknown augment, rank or path) are never written; they stay
     compare-only.
   - A requested augment isn't proof of which copy will be equipped. GearSwap's matcher can fall back on
     Rare items, so the app writes the bag constraint when two copies could match.

A file header, a file name or `Profile.lua` alone grants nothing. Maintained code is never written.

### Writable spans this cycle

| Edit | Span |
|---|---|
| Replace a slot in one set | The value of `definitions.<id>.slots.<slot>` |
| Add a slot to one set | A new key inside that definition's existing `slots` table |
| Override an inherited slot | A new key in the destination's `slots` table (the default choice) |
| Change an inherited slot at its base | The base definition's slot value. The preview lists every inheriting set |
| Add an equipment record | A new key inside `items` |
| Change a shared record | The record's `name`/`augments`/`bag`/`priority` values. The preview lists every set that references it |

Not writable this cycle: `path`, `bases`, `aliases`, set IDs, deleting records or sets, settings and hotkeys
(those are writable later by their own editors under the same rules).

### Edit transaction (owner: Claude, Python)

1. **Plan:** resolve the file with the shared resolver; compute the target span and the set-level before/after.
2. **Preview:** show what changes, every affected set and the slot-level difference. The player confirms.
3. **Backup:** copy the original file to `PlayerProfiles/<profile>/.backups/<file>.<UTC timestamp>.lua`.
4. **Recheck:** reread the file; if its bytes differ from the planned bytes (a concurrent edit), refuse.
5. **Write:** patch only the planned span; write to a temp file in the same folder and replace atomically.
6. **Read back:** re-resolve the written file with the shared resolver. It must equal the previewed result,
   and every byte outside the patched span must be unchanged. On any failure, restore the backup and report.

Formatting of inserted text follows the surrounding file: indentation, quote style and separator.

## 6. Install and update (owner: Claude)

- **Install** (Setup → "Install GearSwap framework"):
  - copies `PlayerSystem/`
  - creates a profile from `examples/` for the selected character
  - writes `Profile.lua` and entry files under the rules in section 2
  - verifies every installed file against the manifest hashes
- **Update:** compare installed maintained files to the *installed* manifest:
  - If a hash differs (a hand edit), back up that file to `PlayerSystem.backups/<version>-<timestamp>/` and
    tell the player.
  - Then replace `PlayerSystem/` and verify it.
  - Player files are byte-identical before and after.
- **Schema migration:** when a release needs a newer data schema, the app writes migration candidates beside
  the originals (`*.migrated.lua`) with a readable diff. The player applies them. No silent rewrite.
- Nothing is installed, updated or migrated without the player starting it.

## 7. App read interface (shared reader)

- The app reads framework data files with `PlayerSystem/core/managed_data.lua` through lupa, in the existing
  isolated worker (`gs_worker`). It does not reimplement the grammar in Python.
- The worker returns plain data (JSON-serializable), never the materialized runtime graph. It returns:
  - canonical definitions
  - aliases
  - resolved slots
  - provenance (defining set, inheritance chain, record ID, source span, override flag, bag/priority)
  - parse errors with file/line/column
- `managed_data.lua`'s public functions and their result shapes are part of this contract. Nova changes them
  only with a note in `docs/NEXT-CYCLE-STATUS.md`; the app adapts in the same integration.
- Arbitrary player Lua (not framework files) keeps today's sandboxed Sets reader and copy-and-paste. When a
  set's real pieces depend on game state, the Sets page says so plainly.

## 8. Display rules shared by Sets and Guides

- Resolved slots carry one of: **set here**, **inherited from <set>**, **omitted**, **unequip (empty)**.
- Unknown or unverified augments, ranks and paths are shown as unverified, never as matching.
- Stat comparison uses the same resolved slot data for Sets and Guide previews.
- Conditional effects (latents, set bonuses, Aftermath) are listed separately from always-on stats.
- Effects the engine can't calculate are listed by name and never counted as zero.

## 9. Fixtures (owner: Nova; read-only for Claude)

Slice 1 needs at least `gearswap/tests/fixtures/rdm_slice1/`:
- fictional gear
- one RDM set family with inheritance
- a shared `Equipment.lua` record used by two or more sets
- an alias
- comments and CRLF line endings
- an augmented record and a bag-constrained record
- one invalid file (parse error) for the copy-and-paste fallback

Fixture changes are noted in the status file.

## Open for Nova's review

1. Do the entry file name and binding shape (section 2) fit GearSwap's discovery precedence as you
   inventoried it?
2. Are the `managed_data.lua` result fields in section 7 what the resolver already returns, or what's missing?
3. Any runtime callback or job behavior that can't stay "choose among declared paths" (section 4) for
   RUN/SCH/RDM/BLU?
4. Is moving `staging/gearswap/PlayerSystem` to `gearswap/PlayerSystem` right, or do you want a fresh tree
   that imports only selected files?
