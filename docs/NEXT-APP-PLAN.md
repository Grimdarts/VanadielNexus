# App lane plan: framework reading, swap-and-compare, safe edits (next cycle)

Status: REVIEWED by `/plan-eng-review` on 2026-11-08 (decisions D1–D3 approved by Jason). Implementation
gated on `/plan-design-review` for the visible pieces. Nothing merges to `main` without Jason's word.
Author: Claude. Branch `next/app`, worktree `C:\Users\Jason\Games\VN-app`.
Inputs (approved): `docs/designs/next-cycle-framework-and-compare.md`, `docs/GEARSWAP-FRAMEWORK-CONTRACT.md`.

## 1. What already exists (reuse, don't rebuild)

| Need | Existing code | Use |
|---|---|---|
| Find the file GearSwap loads | `core/gearswap_files.py` (`find_job_file`, `allowed_roots`, `inside_roots`) | Entry discovery and "who wins" report (contract §2) |
| Read any player's Lua | `core/gearswap_reader.py` → `gs_worker.run` → `gs_sandbox.lua` | Unchanged for non-framework files |
| Isolated Lua child process | `gs_worker` (spawn, instruction limit, `_deny_attributes`) | Host a new `managed_read` operation |
| Managed reader/resolver | `staging/gearswap/.../managed_data.lua` (Nova's public copy lands in `gearswap/`) | The one shared reader (contract §7) |
| Set model the UI understands | `gearswap_reader.SetRead` / `Piece` (already has `inherited_from`, `origin_path`, `empty`, `table_id`) / `JobRead` | Adapter target for framework reads |
| Owned-copy matching | `equipment_matching.allocate_requirements` (used by the evaluator, analyzer and guides) | **The one matcher** for swaps, tally and edit eligibility (D1 fix 8) |
| Stat contributions | `equipment_effects.evaluate` + `EvaluationCache` | Engine for the tally; coverage widened per section 6 |
| Analyzer tab | `ui/equipment_analyzer.py`, `ui/equipment_preparation.py` | Rebuilt around staged swaps |
| Writer serialization pattern | `gear_workspace.writer_lock` | Pattern for serializing Nexus writers |

`set_manager.allocate` stays the Sets page's status allocator (attention counts, bag reachability). It is not
used for swaps or the tally.

## 2. Architecture

```
                  ┌──────────── Sets page / Guide upgrades ────────────┐
                  │  grid · provenance badges · swap panel · tally     │
                  └───────┬───────────────────────┬────────────────────┘
                          │ JobRead (+Provenance)  │ SwapSession (staged swaps, pinned copies)
                          ▼                        ▼
  find_job_file ──► framework entry? ──yes──► framework_read.read_profile ──► gs_worker op "managed_read"
        │            (install record,            (versioned response            (bundled managed_data.lua,
        │             else literal binding)       → JobRead + Provenance)         never player code)
        │                 no
        ▼                 ▼
  gearswap_reader.read_job (sandbox, today's path, copy-and-paste only)

  SwapSession ──► equipment_effects.evaluate (pinned copies; verified-zero vs unknown) ──► tally rows

  "Apply to file" ──► framework_writer.plan_edit
                         eligibility → impact (all profile jobs) → span patch → re-resolve candidate
                  ──► preview (player confirms)
                  ──► framework_writer.commit
                         writer lock → exclusive handles (dest + dependencies) → recheck everything
                         → backup → journal → in-place write → readback → clear journal
                  ──► SwapSession.rebase(applied)   (applied swap becomes baseline; others stay staged)
```

**Two shapes considered.**
- *Shape A (chosen):* framework reads adapt into the existing `JobRead`/`SetRead`/`Piece` model, plus a side
  `Provenance` map keyed by (definition ID, slot). Sets page, allocation, attention and copy fixes keep working;
  framework-only features (badges, Apply) read the side map.
- *Shape B:* a separate `FrameworkJob` type next to `JobRead`. Every consumer branches on two types (red flag 6).
- Pick A: one model, the framework difference hidden behind `framework_read`. Omit and not-specified both mean
  "no piece"; empty maps to today's `empty` piece; the side map carries the exact state (contract §8). Tests pin
  the mapping.

**New modules (D3: four, all Qt-free, under `vanadiel_nexus/core/`).**

| Module | Owns | Public surface |
|---|---|---|
| `framework_read.py` | Entry detection, worker call, response validation, adaptation | `detect_entry(path, install_record) -> Binding | None`, `read_profile(binding, windower_dir) -> FrameworkRead` |
| `swap_session.py` | Staged swaps, pinned copies, undo, rebase after apply | `SwapSession.stage/unstage/undo/rebase/effective_slots()` |
| `framework_writer.py` | Eligibility, impact, span patching, transaction, Windows exclusive-handle I/O and journal recovery (private) | `plan_edit(...) -> EditPlan | Refusal`, `commit(plan) -> Result`, `recover_pending()` |
| `framework_install.py` | Install (slice 1: minimal) and update (Phase C), manifest verification, install record | `install(...)`, `update(...)`, `install_record()` |

## 3. Phase A: now, no dependency on Nova

**A1. Small known issues** (`docs/GUIDE-UPGRADES-FEEDBACK-2026-11-07.md`), one commit each, test first: A8 focus on
cyan buttons, A10 Owned replacements selection clears, upgrade badge ignores copies already used in the same
set, `&` in tab labels, Attention tab layout, stale Setup badge, set-name casing.

**A2. Owned replacements: "In the set now" vs "Swapping in".** Both pieces' description text and observed
augments side by side, from data already loaded. Design review first.

**A3. Server-tagged inventory (D1 fix 2).** The addon adds `server` (from `windower.ffxi.get_info().server`) to
its state message; bump `_addon.version`, syntax-check with lupa, copy to Jason's Windower folder; he reloads it
once. The app stores live snapshots per (character, server) and keeps reading old name-only snapshots for
display, marked "server unknown". Edits require a server-tagged snapshot matching the profile's server.
This reload is also the in-game check of the server field (contract §2).

**A4. `swap_session.py`** (pure, tests first). Rules from the design: one physical copy can't fill two slots;
paired slots allocate through `allocate_requirements`; a second swap into a slot replaces the first; undo walks
back in reverse order; removing a swap restores the original; planned (unowned) pieces are allowed, marked
planning-only. **Pinned copies (D1 fix 3):** a staged owned swap stores a snapshot-scoped copy reference
(character, server, snapshot time, bag, item ID, full augments, rank/path). Evaluation passes pinned copies as
bindings so later swaps can't move which copy a slot uses; if the snapshot changes, pins are revalidated and an
unmatched pin becomes "copy no longer found". **Rebase (D1 fix 6):** after a successful apply, the applied swap
becomes the baseline, the other swaps stay staged (revalidated against the re-read), and undo history is reset.

**A5. Stat reading (D2: general reader).** Section 6. Build the parser and its tests against fictional
descriptions now; the four jobs' coverage report follows in Phase C.

**A6. Writer foundation** (no framework files needed): the Windows exclusive-handle I/O and journal inside
`framework_writer.py`, with its tests (section 7).

## 4. Phase B: slice 1 (needs Nova's framework core and `rdm_slice1` fixture)

**B0. Integration checkpoint.** When Nova's core, reader response and fixture land on `next/gearswap`, merge
`next/gearswap` into `next/app` (not `main`) so app tests run against Nova's real files. Needs Jason's OK each
time. Until then B1–B3 are built against a hand-written response fixture matching contract §7, then switched.

**B1. Worker operation `managed_read`.** In `gs_worker`: load the app-bundled `managed_data.lua` (dev: repo
`gearswap/PlayerSystem/core/`; frozen: bundled resource), pass bounded source bytes for every profile file (all
jobs plus `Equipment.lua`, so impact covers every consumer), return the versioned plain-data response. Never load
player files as code. Carry forward the materialization budget and canonical-only serialization.

**B2. Minimal install (D1 fix 7).** `framework_install.install` for slice 1: copy `PlayerSystem/`, create a
disposable profile from examples (or the slice-1 RDM files), write `Profile.lua`, create the entry under the
contract §2 rules, verify against the manifest, and write the install record (app data: profile, relative paths,
installed hashes). Update, migration and the Setup UI stay in Phase C.

**B3. Entry detection and routing.** `read_job` keeps `find_job_file`. The winning file is a framework entry if
it's in the install record with matching bytes, or (read-only) if Nova's entry carries a literal binding the
strict reader can parse. Otherwise today's sandbox. A file that looks like an entry but fails validation reads
through the sandbox and is copy-and-paste only.

**B4. Adapter + provenance.** Response → `JobRead` (a `SetRead` per canonical definition, alias paths attached)
plus `Provenance[(def_id, slot)]` = state (set here / inherited from / omitted / unequip / not specified), origin,
record ID, effective bag/priority, edit targets. Response version mismatch → clear error, copy-and-paste only.

**B5. Sets page.** Framework profiles show provenance badges and the five slot states. No "(empty in file)".

**B6. Swap-and-compare in Equipment analysis** (after design review). Click slot → candidates (owned by default,
Planning mode for unowned) → "Swap in" → repeat → running tally of every stat gained, lost and unknown; undo.

**B7. Guide entry point.** Open the same comparison from a Guide upgrades recommendation, prefilled.

**B8. Writer.** `plan_edit` checks eligibility in contract order (install record → `Profile.lua` → validation now →
path/redirection on write and backup paths → server-tagged owned copy, pinned, effective descriptor, bag only when
it disambiguates → impact), patches original bytes at AST spans, re-resolves the candidate, and returns an
`EditPlan` (every affected canonical/alias path in every job) or a `Refusal` with a plain reason and the
copy-and-paste text. **`commit` (D1 fix 1):**
1. take the Nexus writer lock;
2. open the destination with share-read only (blocks outside writes, renames and deletes) and every dependency
   file the preview used with share-read only;
3. recheck the binding, the pinned copy against the current server-tagged snapshot, and all dependency bytes;
4. copy the verified preimage to `.backups/` (redirection-checked);
5. write a journal entry (destination, preimage hash, backup path, new-bytes hash) in app data;
6. truncate and write the new bytes through the held handle, flush;
7. read back bytes and re-resolve; must equal the previewed candidate;
8. release handles, clear the journal, rebase the session.
On failure: restore the backup only if the destination still holds this transaction's bytes; otherwise keep the
other edit and report the backup. `recover_pending()` runs at startup for a journal entry left by a crash:
destination equals the new-bytes hash → the write finished, clear the journal; equals the preimage hash → nothing
was written, clear; anything else (a partial write, or someone edited it after the crash) → don't guess: show the
player both versions and offer "Restore backup" or "Keep current file". If exclusive handles can't be opened
(file in use), refuse with copy-and-paste. One file per apply. Slice 1 target: replace one slot with an existing record ref, or a bare name
when only one owned copy can match.

**B9. Slice 1 check.** Jason: two swaps with a running tally on a real RDM set in a disposable profile; apply one
with preview; the file re-resolves to what the app showed; the other swap stays staged; loads in game.

## 5. Phase C: Phase 2 app items (ranked in the design)

| Rank | Item | Notes |
|---|---|---|
| Must | Stat coverage for RUN/SCH/RDM/BLU gear | Section 6 parser over real gear; committed coverage report |
| Must | Equipment analysis redesign (Jason's answers 1–5) | Builds on B6 |
| Must | Install/update in Setup + packaging | Full `framework_install`: Setup UI, update with prior tree kept until readback, added/changed/missing files, trusted manifest hash in app code; `.spec` bundles `gearswap/PlayerSystem` + `gearswap/examples` only |
| Should | Guide upgrades rework, feedback items 1–12 | Separate design review |
| Should | "Where would I use this piece?" | Reuses `SwapSession` per set |
| Later | Formatting pass (item 13) | With Jason |

## 6. Stat reading (D2: general reader)

Today `equipment_effects` interprets only hash-pinned descriptions of ~14 items under 8 rules, which is why the
analyzer shows "no supported contributions".

- **Published stat families:** attributes, HP/MP, Acc/Att/R.Acc/R.Att/M.Acc/MAB/M.Dmg, DEF/Evasion/M.Eva/MDB,
  DT/PDT/MDT/BDT, Haste, Fast Cast, Cure Potency/received, Enmity, combat and magic skills, Refresh/Regen,
  Store TP, Dual Wield, Double/Triple Attack, Crit, Weapon Skill Damage, Conserve MP, Spell interruption. The list
  is a doc checked in with the parser.
- **Scope rules (D1 fix 5):** recipient prefixes (Pet:, Avatar:, Wyvern:, Automaton:, Luopan:) and conditions
  (Latent effect, Set:, Aftermath, Unity Ranking, day/weather, "while…", "when…", "vs.") carry to the end of their
  block, following the existing interpreter's recipient handling. Ambiguous blocks become unknown. Conditional
  effects go to a separate list, never into totals.
- **Exclusive ownership:** each description span is consumed by exactly one rule. The hash-pinned rules run first
  and claim their spans; the general parser reads only unclaimed spans. No line is counted twice.
- **Verified zero vs unknown (D1 fix 4):** an item whose every line was consumed has a verified 0 for stats it
  doesn't mention. An item with unknown lines has "unknown" for those stats, never 0. `comparable_rows` returns a
  delta when one side is a verified 0 and "unknown" when either side is unknown.
- No caps, no damage simulation this cycle.

## 7. Tests

Coverage diagram (proposed paths; ★ ratings come after build):

```
CODE PATHS                                            USER FLOWS
framework_read                                        Open a framework profile on Sets
 ├ detect: install record match / literal / neither    ├ badges + five slot states shown
 ├ worker: ok / version mismatch / parse error          └ broken file → copy-and-paste message
 └ adapter: set here/inherited/omit/empty/not-specified Stage swaps
swap_session                                           ├ two swaps, tally updates, undo in reverse
 ├ stage / replace slot / unstage / undo                ├ same copy into two slots refused
 ├ paired slots, pinned copy, pin lost on new snapshot  ├ planned piece marked planning-only
 └ rebase after apply                                   └ apply one, other stays staged
stat parser                                           Apply
 ├ flat, percent, recipient, conditional, Set:          ├ preview lists every affected set in every job
 ├ ambiguous block → unknown; span claimed once         ├ refusal shows reason + copy-and-paste text
 └ verified-zero vs unknown deltas                      └ file in use → refused, nothing written
framework_writer                                      Install (minimal)
 ├ eligibility refusals (each contract condition)       ├ entry created only when it would win
 ├ impact across jobs, shared record, inherited base    └ install record written, manifest verified
 ├ span patch: BOM, CRLF, comments, unrelated bytes
 ├ commit: lock, exclusive handles, recheck mismatch,
 │   outside writer blocked, readback mismatch,
 │   restore only own bytes, crash journal recovery
 └ unsupported framework version → refused
```

| Test file | Asserts | Value |
|---|---|---|
| `tests/core/test_swap_session.py` | Design rules; pinned copy survives a later ring swap; pin lost on snapshot change; rebase keeps the other swap | protects=user's chosen copy and staged work; fails_when=allocator reshuffles or apply clears session |
| `tests/core/test_framework_read.py` | Detection branches; adapter maps all five states; version mismatch refuses | protects=correct framework view; fails_when=omit/empty/not-specified collapse |
| `tests/core/test_stat_lines.py` | Fictional descriptions with hand-checked totals; recipient/conditional scope; span claimed once; verified-zero vs unknown | protects=no false totals; fails_when=scope leaks or double count |
| `tests/core/test_framework_writer.py` | Every contract eligibility refusal; impact across jobs; byte-for-byte round trip; recheck mismatch; an outside process can't write or rename the held file; readback mismatch restores only own bytes; journal recovery | protects=player files never corrupted or clobbered; fails_when=lock order or restore rule regresses |
| `tests/core/test_framework_install.py` | Entry skip rules (shadowed, incumbent, conflict); exclusive create; install record; manifest check | protects=never overwrite a player's entry; fails_when=same-name check only |
| `tests/test_addon_server.py` (Lua harness) | State message includes numeric server | protects=server-bound evidence; fails_when=field missing |
| extend `tests/ui/test_sets_page.py`, `test_equipment_analyzer.py` | Badges, swap panel, tally, refusal messages | protects=visible behaviour |
| extend `tests/core/test_equipment_analysis.py` | `comparable_rows` verified-zero/unknown | protects=gained/lost stats shown |

Regression to keep: every existing Sets/analyzer test passes unchanged for non-framework Lua (today's sandbox path
is untouched). Shared fixtures come from `gearswap/tests/fixtures/` (read-only); fictional gear only; never `data/`.
Full suite with `--basetemp` in Claude's scratch dir, exact pass/skip counts.

## 8. Failure modes

| Path | Realistic failure | Handling | User sees |
|---|---|---|---|
| managed_read | Nova changes response shape | Version check, test against her fixture at B0 | Clear "framework version not supported" |
| Detection | Player renames entry | Not in install record → sandbox read | Copy-and-paste only, plain message |
| Swap tally | Snapshot refresh moves copies | Pin revalidation | "Copy no longer found" on that swap |
| Stat parser | New description wording | Unclaimed line → unknown | Listed as unknown, not counted |
| Commit | Editor has the file open for writing | Exclusive open fails → refuse | "Close the file and try again" + copy text |
| Commit | Crash mid-write | Journal + backup, startup recovery | On next launch: finished/unchanged cleared silently; otherwise "Restore backup / Keep current file" |
| Commit | Network drive ignores share modes | Writes only under the configured Windower root; exclusive-open test at install, refuse if it isn't honoured | Copy-and-paste |
| Inventory | Old name-only snapshot | Edits require server-tagged snapshot | "Refresh inventory in game" |

No failure mode is silent and untested.

## 9. Not in scope

Saving/reopening drafts and inventory drift (next cycle); two-file edits; settings/hotkey editors; caps and
damage simulation; layout feedback items unless Jason pulls them in; retiring `Mote_Nexus_Hook.lua`; archiving
`docs/t7-joint/`; jobs beyond RUN/SCH/RDM/BLU.

## 10. Dependencies on Nova

1. Versioned worker response, edit targets and strict validators (contract §7).
2. Optional: a literal binding in the entry file for read-only detection of non-installed entries (B3).
3. `rdm_slice1` fixture and the RDM slice-1 framework files (contract §9).
4. Status-file notes when the response shape or fixtures change.

## 11. Parallelization

| Step | Modules touched | Depends on |
|---|---|---|
| A1 small fixes | `ui/pages/`, `ui/` | — |
| A3 server-tagged inventory | addon, `ui/context.py`, `core/equipment_analysis.py` | — |
| A4 swap session | `core/swap_session.py` | — |
| A5 stat reader | `core/equipment_effects.py` (+ new parser) | — |
| A6 writer foundation | `core/framework_writer.py` | — |
| B1–B5 read path | `core/gs_worker.py`, `core/framework_read.py`, `core/framework_install.py`, `ui/pages/sets.py` | B0 |
| B6–B7 swap UI | `ui/equipment_analyzer.py`, `ui/pages/guides.py` | A4, A5, design review |
| B8 writer | `core/framework_writer.py` | A3, A4, A6, B1–B4 |

Sequential implementation in this one worktree (single agent, and B steps share the Sets page and analyzer).
A-steps are independent and can go in any order; B waits for Nova.

## Implementation Tasks

Synthesized from this review's findings. Checkbox as you ship.

- [ ] **T1 (P1, human: ~1d / CC: ~1h)** — writer — exclusive-handle commit with recheck after locking, journal and startup recovery
  - Surfaced by: Outside voice #1 (D1)
  - Files: `vanadiel_nexus/core/framework_writer.py`, `tests/core/test_framework_writer.py`
  - Verify: pytest; outside-process write/rename test blocked; journal recovery test
- [ ] **T2 (P1, human: ~1d / CC: ~45min)** — inventory — server-tagged snapshots end to end
  - Surfaced by: Outside voice #2 (D1); `ui/context.py:84` keys snapshots by name only
  - Files: `vanadiel_nexus/resources/VanadielNexus.lua`, `vanadiel_nexus/ui/context.py`, `vanadiel_nexus/core/equipment_analysis.py`, tests
  - Verify: pytest + Jason reloads the addon and confirms the server ID
- [ ] **T3 (P1, human: ~1d / CC: ~45min)** — swap session — pinned copies and rebase after apply
  - Surfaced by: Outside voice #3 and #6 (D1); `equipment_analysis.py:102` allocation is ephemeral
  - Files: `vanadiel_nexus/core/swap_session.py`, `tests/core/test_swap_session.py`
  - Verify: pytest
- [ ] **T4 (P1, human: ~2d / CC: ~2h)** — stats — general reader with scope rules, span ownership, verified-zero
  - Surfaced by: D2; Outside voice #4 and #5; `equipment_analysis.py:114` drops one-sided stats
  - Files: `vanadiel_nexus/core/equipment_effects.py`, new parser module inside it or beside it, `core/equipment_analysis.py`, tests
  - Verify: pytest with hand-checked fictional totals
- [ ] **T5 (P1, human: ~1d / CC: ~45min)** — install — minimal install with install record for slice 1
  - Surfaced by: Scope challenge (D1 fix 7): contract §5.1 needs provenance before the slice-1 edit
  - Files: `vanadiel_nexus/core/framework_install.py`, `tests/core/test_framework_install.py`
  - Verify: pytest
- [ ] **T6 (P2, human: ~2h / CC: ~10min)** — matching — route swaps and tally through `allocate_requirements` only
  - Surfaced by: Code quality (D1 fix 8): two allocators exist
  - Files: `vanadiel_nexus/core/swap_session.py`
  - Verify: pytest (same copy shown and evaluated)

## Decision ledger

### D1: Apply the eight review fixes
Finding: Outside voice #1–#6 (Codex, all verified in code) plus Claude's scope finding (install before slice-1
edit) and code-quality finding (two allocators).
Plan baseline: draft of 2026-11-08 (atomic POSIX replace after recheck; name-keyed inventory; unpinned swaps;
no verified-zero; no scope rules; no post-apply rule; install in Phase C; allocator unspecified).
Runtime evidence: `ui/context.py:84`, `equipment_analysis.py:102`, `equipment_analysis.py:114`; probe 2026-11-08
(POSIX rename works while share-delete hold is in place, so the hold alone can't stop an outside rename).
State: approved
Actual answer: "Apply all 8 (Recommended)" (Jason, 2026-11-08)
Accepted scope: sections 3 (A3, A4, A6), 4 (B2, B8), 6 and tasks T1–T6 as written above.

### D2: Stat reading approach
State: approved
Actual answer: "General reader (Recommended)" (Jason, 2026-11-08)
Accepted scope: section 6.

### D3: Module layout
State: approved
Actual answer: "4 modules (Recommended)" (Jason, 2026-11-08)
Accepted scope: section 2 module table (safe-save code private to `framework_writer.py`).

Approval readiness: PASS (D1, D2, D3; answers 2026-11-08).

## Completion summary

- Step 0: Scope Challenge — scope accepted as-is (install moved earlier, no feature cut; 4-module layout)
- Reality rows: not run as a separate tool; premises checked against code (3 confirmed, 0 false)
- Architecture Review: 3 issues found (commit ordering, install sequencing, server identity)
- Code Quality Review: 1 issue found (two allocators)
- Test Review: diagram produced, 4 gaps identified (pinning, rebase, verified-zero, journal recovery)
- Performance Review: 0 issues found (managed reads cached by file mtimes like today's reader; evaluation already cached)
- NOT in scope: written
- What already exists: written
- TODOS.md updates: 0 items proposed (repo has no TODOS.md; deferrals live in section 9)
- Failure modes: 0 critical gaps flagged
- Unresolved decisions: 0 in this review
- Outside voice: codex (gpt-6-astra), completed, 6 findings, all accepted
- Parallelization: 1 lane, sequential
- Lake Score: 3/3

## GSTACK REVIEW REPORT

| Review | Trigger | Why | Runs | Status | Findings |
|--------|---------|-----|------|--------|----------|
| CEO Review | `/plan-ceo-review` | Scope & strategy | 0 | — | — |
| Outside Review | codex via `/plan-eng-review` | Independent 2nd opinion | 1 | completed | 6 findings, all accepted |
| Eng Review | `/plan-eng-review` | Architecture & tests (required) | 1 | issues_open (all mapped to tasks) | 8 issues, 0 critical gaps |
| Design Review | `/plan-design-review` | UI/UX gaps | 0 | — | — |
| DX Review | `/plan-devex-review` | Developer experience gaps | 0 | — | — |

- **OUTSIDE COVERAGE:** codex (openai, gpt-6-astra), plan-review phase, completed, 6 findings (5 High, 1 Medium), all verified and accepted under D1.
- **VERDICT:** Eng review complete with all findings mapped to tasks; design review required before building the swap panel, tally and Owned replacements UI.

NO UNRESOLVED DECISIONS
