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

**B5–B7 design spec (`/plan-design-review`, 2026-11-08; each item approved by Jason individually).** Numbered
D3–D25 as the questions were asked; these are not the eng ledger's D1–D3 below. Tokens are DESIGN.md's. Reuses:
the slot grid cards, the slide-in slot panel (Esc closes), the Needs attention tab, status pills, `SwapSession`,
`equipment_effects.evaluate` and `allocate_requirements`. Not in scope: saved drafts across app restarts
(deferred in the design), mockups (the designer has no image key; check visually with
`tools/screenshot_pages.py` after building), and a live mode feed from the game.

- **D3 Apply lives in a set-level footer with a review step.** A bar fixed under the selected set's workspace
  (outside scrolling content and outside any tab) shows "N staged · not saved", Undo, and the page's single cyan
  button "Review changes…". The review lists every slot change, every affected set in every job and anything
  excluded (planning-only or invalid swaps, with the reason), then ends in **"Apply to <file>"** for an eligible
  Nexus file or **"Copy changes"** for any other Lua. One never silently replaces the other. Copying doesn't mark
  swaps applied. After a write: "Applied 2 changes · 1 still staged", and the tally recalculates against the new
  baseline.
- **D4 Layout: one job per area.** Reading order: (1) the slot grid with staged slots marked, (2) the right slot
  panel for the clicked slot, (3) the tally under the grid, (4) the footer.

  ```
  ┌ toolbar: search · character · job · sub · reload ───────────────────────────────┐
  │ freshness line (character · server · inventory age)                             │
  ├ set tree ┬ slot grid (4×4) ──────────────────┬ slot panel (slides in) ──────────┤
  │          │                                   │ Head · candidates (owned/planning)│
  │          │                                   │ In the set now | Swapping in      │
  │          │                                   │ [Swap in]                         │
  │          ├ tabs: Needs attention | Compare swaps ┤                               │
  │          │ running tally of all staged swaps │                                   │
  ├──────────┴───────────────────────────────────┴───────────────────────────────────┤
  │ footer: 2 staged · not saved      Undo                     [Review changes…]   │
  └─────────────────────────────────────────────────────────────────────────────────┘
  ```
  The slot panel holds the candidates, the A2 "In the set now" / "Swapping in" comparison and "Swap in" (A2 is
  built once, here). The analysis tab under the grid becomes the running tally and comes to the front by itself
  when a swap is staged.
- **D5 The tally tab is named "Compare swaps"** (was "Equipment analysis"); the tabs read
  "Needs attention | Compare swaps".
- **D6 The tally has three sections.** (1) **Counted changes**: table Stat | Now | After | Change for equipment
  contributions. "0" only for a verified zero, "?" for an unknown value; a total that includes an unknown is
  marked partial, never shown as a verified difference. (2) **Only under conditions (not counted)**: each
  conditional effect added, removed or changed, with its condition and source item. (3) **Couldn't read**:
  the exact unread text, its item, and whether it's in the current or the swapped-in set. Sections with nothing
  in them are left out.
- **D7 Empty tally (nothing staged).** One line: "Click a slot, pick a piece and choose Swap in. What you gain
  and lose shows here before anything is saved." Below it, the current set's own totals in the same three
  sections (Now column only). Today's "Partial declaration · supported subset only…" text is removed.
- **D8 Broken swaps carry their fix.** "Copy no longer found" shows on that slot card and on its tally entry
  with "Choose another copy" and "Remove swap"; the app never substitutes a copy. A copy already used by another
  slot stays in the candidate list, greyed, as "Used in Ring 1" (not hidden). An inventory without a server tag
  disables "Review changes…" with "Refresh inventory in game" beside it.
- **D9 No candidates for a slot.** "You don't own anything else for Ring 1." with "Plan with gear you don't own"
  (switches the panel to Planning mode) and "Refresh inventory" when the snapshot is old.
- **D10 Loading keeps the rows.** While descriptions are read, staged swaps and the last tally stay visible,
  dimmed, under "Reading item descriptions…"; "Review changes…" is disabled until it finishes.
- **D11 Staged swaps are kept per set while the app runs.** Each set (per character and job) keeps its own
  `SwapSession`, so looking at another set and coming back loses nothing. The set tree shows a cyan dot on sets
  with staged swaps. The footer and review cover the selected set. Changing character, or closing the app with
  unsaved swaps, asks first: "3 staged swaps on 2 sets aren't saved. Discard?"
- **D12 Selecting previews, "Swap in" stages.** Selecting a candidate fills "Swapping in", labelled "Preview";
  the tally doesn't change. "Swap in" stages it. When the slot already has a staged swap, the panel shows
  "Staged: <item>" on one line and the button reads "Replace staged swap". "In the set now" always shows the
  set's baseline piece.
- **D13 Slot cards: one visual channel per meaning** (applies to B5 "provenance badges and the five slot states").
  The item name stays the largest text. Origin: a 12px `text-muted` line at the card's bottom in player words:
  "Set here", "From <set>", "Left empty" (omitted), "Removes gear" (unequip), "Not set" (not specified), with a
  tooltip explaining the difference between "Left empty" and "Not set". Ownership: gold, as today. Staged: 2px
  `accent` border, the word "Staged", the new item name with the baseline name struck through in `text-muted`
  below. Planning-only: dashed border and "Planned". Problem (D8): `warning` icon plus text. No row of pills.
- **D14 Tally changes use signs, not good/bad colour.** The Change column shows "+5" / "−3" in `text` with
  tabular figures; added or removed effect lines get a "+"/"−" marker. No colour claims better or worse (Enmity
  −6 can be the goal). Gold keeps meaning owned, `danger` keeps meaning errors.
- **D15 One bright button.** The slot panel's "Copy slot line" becomes a secondary button (quick one-slot copy);
  "Review changes…" in the footer is the page's only primary button.
- **D16 DESIGN.md gains three entries** in its Components section, in the same commit that builds B6:
  "Action footer" (D3), "Staged / planned states" (D13) and "Stat changes" (D14).
- **D17 "In the set now" and "Swapping in" sit side by side** (Jason's choice over stacked). The slot panel
  widens to about 560px when the window is wide enough and slides over the grid when it isn't. Two aligned
  columns, each with the item's description lines and its observed augments in `text-muted`.
- **D18 Footer summary line.** The footer adds "2 staged · 6 stats changed · 1 unknown"; clicking it brings the
  Compare swaps tab to the front and scrolls to it. The grid and tally scroll together above the fixed footer, so
  at 900×600 the totals are always summarized even when the tally is below the fold.
- **D19 Keyboard and minimum text.** Arrow keys move between slot cards; Enter opens the slot panel; Up/Down
  move through candidates; Enter is "Swap in" ("Replace staged swap"); Ctrl+Z is Undo; Esc closes the panel and
  keeps staged swaps. The focus ring stays distinct from the selected and staged borders. Scaled text never goes
  below 12px, and descriptions, augments and problem explanations are never hover-only. Every new control has
  an accessible name.
- **D20 Idle footer.** With nothing staged the footer stays in place and shows "No swaps staged" in
  `text-muted`, with no buttons.
- **D21 Tally rows trace to their swaps.** The staged swaps appear as a row of chips above the tally
  ("Body: Old Robe → New Robe"). Each counted row expands to per-swap amounts ("Body: Old Robe → New Robe +8").
  Selecting a chip highlights the rows that swap changed. Works from the keyboard (D19).
- **D22 Remove any one swap.** Each chip has a ✕ that removes just that swap (`SwapSession.unstage`) and
  restores the baseline piece; the slot panel shows "Remove swap" when its slot is staged. Undo (Ctrl+Z) steps
  back through every action, removals included (already how `unstage` records history).
- **D23 Copy finish.** After "Copy changes": "Copied 2 changes. Paste them into <file> in <set path>." The swaps
  stay staged. When the file is saved and the app re-reads it, each staged swap whose slot now matches the new
  baseline clears by itself ("2 swaps now in your Lua"); the rest stay staged. Needs a small `SwapSession`
  addition: on rebase from a re-read, drop swaps the new baseline already satisfies (same matcher).
- **D24 Inherited slots default to "Override in this set".** The slot panel offers a toggle "Change it in
  <base set> instead (also changes N sets)" that switches the edit target to the base definition; the D3 review
  lists every set it touches. Shared definitions show "Shared · used by N set paths" with the list on expand.
  Only targets the writer supports are offered (contract §5 writable spans).
- **D25 Guide entry (B7) opens Sets in place.** "Compare in Sets" switches to the Sets page with that set and slot
  selected and the piece shown as a Preview (D12), not staged. When the recommendation doesn't name a single
  set, the player picks one first. The slot panel header shows "← Back to Guide upgrades".

  Journey storyboard (restates D3–D12):

  | Step | Player does | Player feels | Supported by |
  |---|---|---|---|
  | 1 | Opens a set | "What can I do here?" | D7 how-to line + set totals |
  | 2 | Clicks a slot | Curious | D4 slot panel; D9 when nothing fits |
  | 3 | Browses pieces | Safe to look | D12 preview; A2 side-by-side text |
  | 4 | Swaps in 2+ pieces | In control | D6 three-section tally; D11 cyan dot |
  | 5 | Checks another set and returns | Nothing lost | D11 per-set sessions |
  | 6 | Something breaks | Knows the fix | D8 fix buttons |
  | 7 | Reviews and applies or copies | Confident | D3 review: every change and affected set |
  | 8 | Done | Finished, the rest still staged | D3 "Applied 2 changes · 1 still staged" |

  State table (restates D3 and D6–D10 and the plan §8 refusals; adds nothing new):

  | Feature | Loading | Empty | Error | Success | Partial |
  |---|---|---|---|---|---|
  | Slot panel candidates | — | D9 message + Planning link | copy in use: greyed "Used in Ring 1" (D8) | candidate staged; slot card marked | planned pieces: Planning mode |
  | Compare swaps tally | D10 dimmed rows | D7 how-to + set totals | — | updates per swap | D6 "?" and Couldn't read section |
  | Staged swap | — | — | D8 fix buttons on the swap | — | — |
  | Footer / review | disabled while loading | "No swaps staged", no buttons (D20) | server unknown (D8); file in use, version mismatch: plain reason + copy text (§8) | "Applied 2 changes · 1 still staged" (D3) | planning-only/invalid swaps listed as excluded (D3) |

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
A-steps are independent and can go in any order. B6–B7's copy path (DT1–DT10) starts now on sandbox reads (R1,
D28); B1–B4, B8 and the Apply branch wait for Nova.

## Implementation Tasks

Synthesized from this review's findings. Checkbox as you ship.

- [x] **T1 (P1, human: ~1d / CC: ~1h)** — writer — exclusive-handle commit with recheck after locking, journal and startup recovery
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

### Eng check of the design tasks (`/plan-eng-review`, 2026-11-08)

Target: the B5–B7 design spec (D3–D25) and tasks DT1–DT10 in this file. Questions are numbered from D27 so they
don't clash with D3–D25.

Scope record: feature answers: none (no cuts proposed); structure: B "Smaller arrangement" (Jason, D27,
2026-11-08); accepted scope: DT1–DT10 as written, except per-set sessions are a plain dict on the Sets page keyed
(character, job, set path) with one "unsaved swaps anywhere?" helper, no SessionStore class (2 new classes:
footer, review dialog); pending remedies: R1–R5.

#### R1: Start the B6 copy path before Nova lands
Finding: 1, INFORMATIONAL, confidence 8, §11 "B-steps share the Sets page… B waits for Nova", Claude.
Plan baseline: all of Phase B (B5–B7 included) waits for Nova's core and fixture.
Runtime evidence: today's Sets page already reads any Lua through the sandbox and builds copy plans
(`sets.py:1295` `set_manager.slot_fix_plan` / `fix_plan`); `SwapSession` and `stat_lines` are built (A4, A5).
Comparison grid: R1 order | current: wait for Nova | A: build DT1–DT10 now on sandbox reads (Copy changes only);
the "Apply to <file>" branch of DT3 and the framework-only origin labels of DT4 wait for B1–B4/B8 | B: keep waiting. Other rows (R2–R5) pending.
Question D28: Build the swap UI now, before Nova's framework lands? (see AskUserQuestion text)
Header: Build order
Options:
A) Build copy path now (recommended)
B) Wait for Nova
State: approved
Actual answer: A "Build copy path now" (Jason, D28, 2026-11-08)
Accepted scope: build DT1–DT10 now on sandbox reads with "Copy changes"; the "Apply to <file>" branch of DT3 and the
framework-only origin labels of DT4 wait for B1–B4/B8. §11 updated to match.

#### R2: Per-swap amounts when one item fills two slots (withdrawn: factual correction)
Finding: 2, withdrawn. The first read stopped at `equipment_effects.py:80`; `Effect` also has `slot: str = ''`
(line 82), and `evaluate` sets it per slot (`replace(effect, slot=slot['slot'])`).
Correction recorded: D21's per-swap amounts group `Contribution.trace` by `Effect.slot`; no engine change, no question.
State: withdrawn (no behavior change)

#### R3: Two staged swaps whose copy text changes the same place
Finding: 5, CRITICAL, confidence 7, `set_manager.py:610-655` (`FixPlan` per single replacement; targets keyed by slot
line or `('table', table_id)`), Claude.
Plan baseline: D3 "Copy changes" for all staged swaps of the set; no rule for overlapping targets.
Runtime evidence: `sets.py:1300` picks one target per replacement; a shared item table referenced by Ring 1 and
Ring 2 gives two swaps the same `('table', id)` target, so concatenated snippets would replace it twice.
Comparison grid: R3 overlap | current: unspecified | A: review detects swaps sharing a target, lists them as "Can't
copy together: both change <place>", copies the rest, and offers each conflicting swap on its own | B: no detection,
concatenate | C: refuse "Copy changes" whenever any targets overlap. R1 approved (unchanged); R4–R5 pending.
Question D29: What happens when two staged swaps would edit the same line? (see AskUserQuestion text)
Header: Overlap
Options:
A) Flag and split (recommended)
B) Just concatenate
C) Refuse all
State: approved
Actual answer: A "Flag and split" (Jason, D29, 2026-11-08)
Accepted scope: DT3's review groups each swap's `FixPlan` target by key; swaps sharing a target are listed as "Can't
copy together: both change <place>" and offered one at a time, the rest copy together. Test: two swaps on one shared
`('table', id)` target are split; non-overlapping swaps copy as one text.

#### R4: Regression contract for the Sets page and analyzer
Finding: 6, CRITICAL (IRON RULE), confidence 9, `tests/ui/test_sets_page.py:408`
`assert page.copy_btn.text() == 'Copy slot line'`, Claude.
Plan baseline: §7 "every existing Sets/analyzer test passes unchanged for non-framework Lua".
Runtime evidence: D5 renames the tab, D7 removes the analyzer status text, D15 makes "Copy slot line" secondary,
D12 stops a candidate click from changing anything but the preview.
Comparison grid: R4 contract | current: all existing tests unchanged | A: preserve Lua reading, the five slot
states' data, Owned replacements matching, copy text bytes (`FixPlan.text()` and per-target snippets) and the "Copy
slot line"/"Copy table" labels; intentional changes: tab label, analyzer empty/status text, copy button role,
candidate click = preview; tests asserting those four are updated in the same commit, each named in its message |
B: freeze everything, add new tests only (would contradict D5/D7/D15). R1, R3 approved (unchanged).
Question D30: Which existing behavior must stay exactly the same? (see AskUserQuestion text)
Header: Regression
Options:
A) Preserve core, update 4 (recommended)
B) Freeze all existing tests
State: approved
Actual answer: A "Preserve core, update 4" (Jason, D30, 2026-11-08)
Accepted scope: must stay identical: Lua reading, slot state data, Owned replacements matching, copy text bytes
(`FixPlan.text()` and per-target snippets), "Copy slot line"/"Copy table" labels. Allowed to change: tab label (D5),
analyzer empty/status text (D7), copy button role (D15), candidate click = preview (D12). Tests asserting those four
are updated in the same commit and named in its message.

#### Outside challenge: open findings (paused here 2026-11-08 for a new window; none decided yet)
Codex ran (`gpt-6-astra`) but its output failed the marker check, so outside coverage is **unavailable**. The native
Claude fallback (Plan agent) completed. Claude checked the leads below against the code; each needs its own decision
(next window, from D31). R1, R3 and R4 stay approved, but O1 may change how R3 is built.

- **O1 [Critical]** `set_manager.py:655-699` `fix_plan` replaces an item **everywhere in the job** (every set and slot
  holding it, traced to inherited roots and shared tables). It doesn't mean "this slot in this set". `slot_fix_plan`
  (631-652) runs only for unknown names (`sets.py:1293`). So "Copy changes" (D3), "Override in this set" (D24) and the
  tally (D21) don't match what gets pasted. Needs a per-slot, per-set copy builder before DT3; R3's overlap check
  should be rebuilt on it (a Ring 1 swap can already emit a Ring 2 target).
- **O2 [High]** `sets.py:1287-1288` returns for empty or unset slots, so there's no copy path into "Left empty" or "Not
  set" slots. Either the builder adds an "add slot line" snippet, or D3 lists those swaps as excluded.
- **O3 [High]** The D27 session key `(character, job, set path)` omits the sub job and the Windower folder.
  `sets.py:697` reads by `character, job, sub`. Also covers sets that vanish on a re-read.
- **O4 [High]** `equipment_analyzer.py:186` hard-codes `mode='owned'`, so planned (unowned) swaps from D9/D13 have no
  mixed owned+planned evaluation contract.
- **O5 [High]** `equipment_effects.py:328-330`: any legality diagnostic (e.g. dual-wield context, which the analyzer
  never passes) returns **zero** contributions, so the whole tally can vanish.
- **O6 [High]** D23/DT6: `SwapSession.rebase` refuses an unstaged slot and clears history (`swap_session.py:178-188`).
  The copy path needs a new `rebaseline(new_baseline)` that keeps undo (D22) and runs on every re-read. "Satisfied"
  needs its own definition, because the snippet doesn't write rank or path (`set_manager.py:360-379`).
- **O7 [High]** The tally evaluates a pinned copy (rank, path, bag) that the copied Lua can't single out, so GearSwap
  may equip another copy. Either the review flags "may equip another copy", or the tally evaluates from the snippet's
  own requirements.
- **O8 [Medium]** Loadout-wide effects have no slot: the Inyanga set Refresh (`equipment_effects.py:364`). A verified
  Unity line *is* counted (`:248`), which contradicts D6's "conditions not counted". D21 needs a "whole set" source row.
- **O9 [Medium]** DT4 tests "Removes gear", but the sandbox `Piece` has only `empty: bool` (`gearswap_reader.py:36`).
  Limit it to four labels until B1–B4.
- **O10 [Medium]** The rename drops the analyzer's "Compare existing set" and Unity scenario controls and its bounded
  ranges (`equipment_analyzer.py:33-50`). R4 doesn't list them.
- **O11 [Medium]** The analyzer filters inventory to declared item IDs (`equipment_analyzer.py:176-178`), which would
  hide swapped-in owned pieces. DT2 must include staged item IDs.
- **O12 [Medium]** The D11 close prompt vs the updater (`main_window.py:276-277` launches the swap script, then
  `close()`) and `build.ps1` `Stop-Process -Force`, which drops staged swaps on every app-code commit.
- **O13 [Medium]** DT8: guide rows aren't mapped to Lua set paths (`guides.py:69-70`), so a set picker is the normal
  case. The character/job mismatch rule needs specifying.
- **O14 [Low]** Server unknown should block pinned staging and Apply only, not "Copy changes".
- **O15 [Low]** DT1/DT3 effort is too low once the copy builder (O1) is added. Re-estimate.

## Design Review Implementation Tasks

From the 2026-11-08 design review (decisions D3–D25 in the B5–B7 design spec). Effort assumes features ~30x,
tests ~50x.

- [ ] **DT1 (P1, human: ~1d / CC: ~45min)** — slot panel — candidates, Preview vs "Swap in"/"Replace staged swap", side-by-side "In the set now | Swapping in", no-candidate message, inherited-slot target toggle, "Remove swap"
  - Surfaced by: D4, D9, D12, D17, D22, D24 (and A2)
  - Files: `vanadiel_nexus/ui/pages/sets.py`, `tests/ui/test_sets_page.py`
  - Verify: pytest-qt: selecting a candidate leaves the tally unchanged; Swap in stages; greyed "Used in Ring 1"
- [ ] **DT2 (P1, human: ~1d / CC: ~45min)** — Compare swaps tab — three-section tally, how-to + set totals when empty, dimmed loading, sign-only changes, swap chips with ✕, expandable per-swap rows
  - Surfaced by: D5, D6, D7, D10, D14, D21, D22
  - Files: `vanadiel_nexus/ui/equipment_analyzer.py`, `tests/ui/test_equipment_analyzer.py`
  - Verify: pytest-qt with fictional gear: "?" for unknown, conditional rows never in totals, chip ✕ removes one swap
- [ ] **DT3 (P1, human: ~1d / CC: ~45min)** — footer + review — fixed footer (idle line, count, summary, Undo, "Review changes…"), review listing changes/affected sets/exclusions, "Apply to <file>" vs "Copy changes", disabled reasons, success line, copy paste-guide
  - Surfaced by: D3, D8, D15, D18, D20, D23
  - Files: `vanadiel_nexus/ui/pages/sets.py` (new footer/review widgets), tests
  - Verify: pytest-qt: one primary button on the page; server-unknown disables Review with "Refresh inventory in game"
- [ ] **DT4 (P1, human: ~4h / CC: ~20min)** — slot cards — origin line in player words, staged/planned/problem channels
  - Surfaced by: D13, D8
  - Files: `vanadiel_nexus/ui/pages/sets.py` (grid cards), `tests/ui/test_sets_page.py`
  - Verify: pytest-qt: each of the five origin labels; staged card shows "Staged" and the struck-through baseline
- [ ] **DT5 (P1, human: ~4h / CC: ~20min)** — sessions — one `SwapSession` per (character, job, set), cyan tree dot, discard prompt on character change and app close
  - Surfaced by: D11
  - Files: `vanadiel_nexus/ui/pages/sets.py`, `vanadiel_nexus/ui/main_window.py`, tests
  - Verify: pytest-qt: swaps survive switching sets; closing with staged swaps prompts
- [ ] **DT6 (P2, human: ~2h / CC: ~10min)** — swap session — on rebase from a re-read, drop swaps the new baseline already satisfies
  - Surfaced by: D23
  - Files: `vanadiel_nexus/core/swap_session.py`, `tests/core/test_swap_session.py`
  - Verify: pytest: pasted change clears its swap, others stay
- [ ] **DT7 (P2, human: ~4h / CC: ~20min)** — keyboard + text — arrow/Enter/Up-Down/Ctrl+Z/Esc paths, focus distinct from selected/staged, 12px floor under text scaling
  - Surfaced by: D19
  - Files: `vanadiel_nexus/ui/pages/sets.py`, `vanadiel_nexus/ui/theme.py`, tests
  - Verify: pytest-qt key-driven swap; label sizes at 90% scale are 12px
- [ ] **DT8 (P2, human: ~2h / CC: ~15min)** — Guide entry — "Compare in Sets" opens set and slot with a Preview, set picker when ambiguous, "← Back to Guide upgrades"
  - Surfaced by: D25
  - Files: `vanadiel_nexus/ui/pages/guides.py`, `vanadiel_nexus/ui/pages/sets.py`, tests
  - Verify: pytest-qt: nothing staged on arrival
- [ ] **DT9 (P2, human: ~30min / CC: ~5min)** — DESIGN.md — add "Action footer", "Staged / planned states", "Stat changes"
  - Surfaced by: D16
  - Files: `DESIGN.md`
  - Verify: read-back in the B6 commit
- [ ] **DT10 (P1, human: ~1h / CC: ~10min)** — visual check — screenshots at 900×600 and default size, 100% and 130% text scale
  - Surfaced by: Pass 6 (layout at 130% not yet verified)
  - Files: `tools/screenshot_pages.py` output (not committed)
  - Verify: footer visible, no clipped labels, panel slides over at narrow width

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

## Design Review Completion Summary

```
  +====================================================================+
  |         DESIGN PLAN REVIEW — COMPLETION SUMMARY (2026-11-08)       |
  +====================================================================+
  | System Audit         | DESIGN.md present; UI scope A2, B5, B6, B7  |
  | Step 0               | 3/10 initial; all 7 areas                   |
  | Pass 1  (Info Arch)  | 3/10 → 9/10 after fixes                     |
  | Pass 2  (States)     | 2/10 → 9/10 after fixes                     |
  | Pass 3  (Journey)    | 4/10 → 9/10 after fixes                     |
  | Pass 4  (AI Slop)    | 6/10 → 9/10 after fixes                     |
  | Pass 5  (Design Sys) | 5/10 → 9/10 after fixes                     |
  | Pass 6  (Responsive) | 3/10 → 8/10 after fixes                     |
  | Pass 7  (Decisions)  | 6 resolved, 0 deferred                      |
  +--------------------------------------------------------------------+
  | NOT in scope         | written (3 items, in the B5–B7 spec)        |
  | What already exists  | written (B5–B7 spec header, section 1)      |
  | TODOS.md updates     | 0 items proposed (no TODOS.md; tasks above) |
  | Approved Mockups     | 0 generated (no image key), 0 approved      |
  | Decisions made       | 23 added to plan (D3–D25)                   |
  | Decisions deferred   | 0                                           |
  | Overall design score | 2/10 → 8/10                                 |
  +====================================================================+
```

Pass 6 stays at 8 until DT10 confirms the layout at 900×600 and 130% text scale. Litmus after fixes: brand
clear YES, one anchor YES (slot grid), scannable by headings YES ("Compare swaps"), one job per section YES (D4),
cards earn their place YES (slot cards only), motion YES (existing panel slide only), no decorative shadows YES.
No hard rejections.

### Unresolved Decisions

None.

## GSTACK REVIEW REPORT

| Review | Trigger | Why | Runs | Status | Findings |
|--------|---------|-----|------|--------|----------|
| CEO Review | `/plan-ceo-review` | Scope & strategy | 0 | — | — |
| Outside Review | codex via `/plan-eng-review`; codex design voice via `/plan-design-review` | Independent 2nd opinion | 2 | eng: completed; design: unavailable (output had no readable severity tags) | eng: 6 findings, all accepted; design: 9 findings used as input only |
| Eng Review | `/plan-eng-review` | Architecture & tests (required) | 1 | issues_open (all mapped to tasks) | 8 issues, 0 critical gaps |
| Design Review | `/plan-design-review` | UI/UX gaps | 1 | clean | score: 2/10 → 8/10, 23 decisions |
| DX Review | `/plan-devex-review` | Developer experience gaps | 0 | — | — |

- **OUTSIDE COVERAGE:** eng phase: codex (openai, gpt-6-astra), plan-review, completed, 6 findings (5 High, 1 Medium), all accepted under D1. Design phase: codex ran but its verdict was unverified (no readable severity tags), so it is recorded as missing outside coverage; a native Claude subagent completed an independent design review (9 findings).
- **CROSS-MODEL:** design phase: the native subagent and the codex text agreed on Apply placement, tally certainty, slot-card state channels, preview vs staged, small-window layout and missing states; they differed on loss colour (subagent: plain text; codex: no good/bad colour), resolved by D14.
- **VERDICT:** Design review CLEAR (8/10, 0 unresolved). Eng review findings are all mapped to tasks; eng review predates these UI decisions, so B6 design tasks DT1–DT10 were not eng-reviewed.

NO UNRESOLVED DECISIONS
