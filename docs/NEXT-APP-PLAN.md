# App lane plan: framework reading, swap-and-compare, safe edits (next cycle)

Status: REVIEWED by `/plan-eng-review` on 2026-11-08 (decisions D1–D3 approved by the owner). Implementation
gated on `/plan-design-review` for the visible pieces. Nothing merges to `main` without the owner's word.
Author: Claude. Branch `next/app`, worktree `%USERPROFILE%\Games\VN-app`.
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
its state message; bump `_addon.version`, syntax-check with lupa, copy to the owner's Windower folder; he reloads it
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
`next/gearswap` into `next/app` (not `main`) so app tests run against Nova's real files. Needs the owner's OK each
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

**B5–B7 design spec (`/plan-design-review`, 2026-11-08; each item approved by the owner individually).** Numbered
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
  *Amended 2026-11-22 (I-32, the owner chose options 2 + 4):* no `*` on rows. A number unread text could still change,
  or a 0 where nothing read touches the stat, is shown in a muted colour with a tooltip; one note under the table
  says how many lines couldn't be read. "?" stays for an effect whose amount is unknown (Unity standing). Lines
  that change no counted stat (on-hit effects, weapon damage, enchantments, crafting) go to a fourth, folded
  section, **Not a counted stat**, and never make a total unsure. A line with no number that names one counted
  stat (`Enhances "Fast Cast" effect`) makes only that stat unsure. Details: `docs/STAT-FAMILIES.md`.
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
- **D17 "In the set now" and "Swapping in" sit side by side** (owner's choice over stacked). The slot panel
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

**B9. Slice 1 check.** the owner: two swaps with a running tally on a real RDM set in a disposable profile; apply one
with preview; the file re-resolves to what the app showed; the other swap stays staged; loads in game.

## 5. Phase C: Phase 2 app items (ranked in the design)

| Rank | Item | Notes |
|---|---|---|
| Must | Stat coverage for RUN/SCH/RDM/BLU gear | Section 6 parser over real gear; committed coverage report |
| Must | Equipment analysis redesign (owner's answers 1–5) | Builds on B6 |
| Must | Install/update in Setup + packaging | Full `framework_install`: Setup UI, update with prior tree kept until readback, added/changed/missing files, trusted manifest hash in app code; `.spec` bundles `gearswap/PlayerSystem` + `gearswap/examples` only |
| Should | Guide upgrades rework, feedback items 1–12 | Separate design review |
| Should | "Where would I use this piece?" | Reuses `SwapSession` per set |
| Later | Formatting pass (item 13) | With the owner |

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
damage simulation; layout feedback items unless the owner pulls them in; retiring `Mote_Nexus_Hook.lua`; archiving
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
  - Verify: pytest + the owner reloads the addon and confirms the server ID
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
Actual answer: "Apply all 8 (Recommended)" (owner, 2026-11-08)
Accepted scope: sections 3 (A3, A4, A6), 4 (B2, B8), 6 and tasks T1–T6 as written above.

### D2: Stat reading approach
State: approved
Actual answer: "General reader (Recommended)" (owner, 2026-11-08)
Accepted scope: section 6.

### D3: Module layout
State: approved
Actual answer: "4 modules (Recommended)" (owner, 2026-11-08)
Accepted scope: section 2 module table (safe-save code private to `framework_writer.py`).

Approval readiness: PASS (D1, D2, D3; answers 2026-11-08).

### Eng check of the design tasks (`/plan-eng-review`, 2026-11-08)

Target: the B5–B7 design spec (D3–D25) and tasks DT1–DT10 in this file. Questions are numbered from D27 so they
don't clash with D3–D25.

Scope record: feature answers: none (no cuts proposed); structure: B "Smaller arrangement" (owner, D27,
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
Actual answer: A "Build copy path now" (owner, D28, 2026-11-08)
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
Actual answer: A "Flag and split" (owner, D29, 2026-11-08)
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
Actual answer: A "Preserve core, update 4" (owner, D30, 2026-11-08)
Accepted scope: must stay identical: Lua reading, slot state data, Owned replacements matching, copy text bytes
(`FixPlan.text()` and per-target snippets), "Copy slot line"/"Copy table" labels. Allowed to change: tab label (D5),
analyzer empty/status text (D7), copy button role (D15), candidate click = preview (D12). Tests asserting those four
are updated in the same commit and named in its message.

#### Outside challenge: open findings (all decided 2026-11-08 as R5–R25, D31–D48 below)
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

Resumed 2026-11-08 (new window, skill session `253-1794165989-25f2697f`). "R5" in the scope record was never
written as a record; the open findings take R5 onward (R5 = O1, R6 = O2, …). Nova's slice 1 interface
(reviewed 2026-11-08, uncommitted in `VN-gearswap`) gives per-slot `value_span` and per-set `slots_table` targets,
so the Apply branch can later map onto the same per-slot targets; none of these decisions waits on Nova.

#### R5 (O1): How "Copy changes" builds the text for a staged swap
Finding: O1, CRITICAL, confidence 9, `set_manager.py:655` `def fix_plan(job_read, old_item_id, old_aug_key, new_row,
game)` loops `for s in job_read.sets: for slot, piece in s.pieces.items()` and adds every piece holding the old item;
`sets.py:1295-1296` uses `slot_fix_plan` only `if problem == 'unknown'`, else `fix_plan`. Native fallback reviewer,
verified by Claude.
Plan baseline: D3 "Copy changes" copies the staged swaps of the selected set; D24 inherited slots default to
"Override in this set"; D21 tally counts exactly the staged swaps. No builder named. R3 (D29) approved overlap
"flag and split" keyed on `FixPlan` targets; R4 (D30) freezes `FixPlan.text()` and per-target snippet bytes.
Runtime evidence: `fix_plan` replaces the item in every set and slot of the job (traced to inherited roots and
shared item tables); `slot_fix_plan` (631-652) targets one set's own slot line but `find_line` looks in the selected
set, so an inherited slot has no line there and no "add a line" snippet exists. A Ring 1 swap through a shared
table can emit a target that also changes Ring 2.
Comparison grid:
| Choice | Current | A | B | C |
|---|---|---|---|---|
| R5 swap copy builder | none named; would reuse `fix_plan` (job-wide) | new per-slot builder `swap_copy_plan`: one target per staged swap, keyed (set, slot). Override (D24 default) = a new slot line for the selected set's table; base toggle = the base set's slot line, descendants listed. Never edits shared item tables. Reuses `_replacement`/`fix_snippet`/`find_line` | reuse `fix_plan`; review says "replaces <item> everywhere in <job>" | reuse `slot_fix_plan` for every swap; inherited slots fall back to "Location ambiguous" |
| R3 overlap (D29) | approved: flag and split on `FixPlan` keys | approved value kept, rebuilt on the new (set, slot) keys | approved value kept on `fix_plan` keys | approved value kept on `slot_fix_plan` keys |
| R4 bytes (D30) | approved: existing `FixPlan.text()`/snippets identical | kept: Owned replacements still use `fix_plan` unchanged | kept | kept |
| R6 (O2) empty/unset slots | pending | pending | pending | pending |
| Effort | — | human ~1d / CC ~40min, plus tests | ~0 / ~5min | human ~2h / CC ~15min |
Question D31:
D31 — How should "Copy changes" build the text for a staged swap?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI (DT1–DT10), finding O1.
ELI10: When you stage "Ring 1: Old → New" and press Copy changes, the app has to write Lua you paste in. The only
copy builder that handles real items today (`fix_plan`) swaps that item in every set of the job, not just this set's
Ring 1. So the pasted change wouldn't match what the tally showed you, and could change sets you never touched.
Stakes if we pick wrong: you paste a "Ring 1 in Cure" change that quietly swaps the ring in idle, engaged and every
other set, and the numbers you compared were for something else.
Recommendation: A because the copy text must match exactly the swaps the tally counted; it is new code but reuses
the existing snippet and line-finding helpers, and leaves today's Owned replacements bytes untouched (D30).
Completeness: A=10/10, B=3/10, C=6/10
Pros / cons:
A) New per-slot builder (recommended)
  ✅ Copied text changes only the staged slot in the selected set, matching the tally and the D24 default
  ✅ Inherited slots get an "add this line to <set>" snippet; the base toggle names every inheriting set
  ❌ New builder and tests (human ~1d / CC ~40min); DT1/DT3 estimates go up (O15)
B) Reuse fix_plan, warn
  ✅ No new code; existing Owned replacements behavior and wording stay as they are
  ✅ The review can at least tell you every set the job-wide replacement touches
  ❌ Contradicts D3/D21/D24: copy changes more than you staged, and the tally can't describe it
C) Reuse slot_fix_plan
  ✅ Already per-set and per-slot for slots the set declares itself; small change
  ✅ Keeps shared item tables untouched like A, with less new code
  ❌ Inherited slots (the D24 default case) get "Location ambiguous" and no line to add
Net: a day of builder work buys copy text that matches what you compared; the shortcuts copy the wrong thing or
fail on inherited slots.
Header: Copy builder
Options:
A) New per-slot builder (recommended)
One target per staged swap, keyed (set, slot). Override in this set (D24 default) gives a new slot line for the
selected set; the base toggle gives the base set's line and lists inheriting sets. Never edits shared item tables.
Reuses existing snippet helpers; Owned replacements keep fix_plan unchanged. R3 overlap check moves to these keys.
Human ~1d / CC ~40min plus tests.
B) Reuse fix_plan, warn
Keep the job-wide replacement and say in the review that it replaces the item everywhere in the job. No new code
(~5min), but copied text changes more than the staged swaps and the tally can't match it.
C) Reuse slot_fix_plan
Use the existing per-set builder for every swap. Works for slots the set declares itself; inherited slots (the D24
default) get "Location ambiguous" and no line to add. Human ~2h / CC ~15min.

State: approved
Actual answer: A "New per-slot builder" (owner, D31, 2026-11-08)
Accepted scope: new `set_manager.swap_copy_plan` builds one target per staged swap, keyed (set, slot). Override in
this set (D24 default) gives a new slot line for the selected set's table; the base toggle gives the base set's slot
line and lists every inheriting set. It never edits shared item tables. Reuses `_replacement`/`fix_snippet`/
`find_line`. Owned replacements keep `fix_plan` unchanged (D30 bytes). R3's flag-and-split check (D29) runs on the
new (set, slot) keys. Tests: a Ring 1 swap through a shared table changes only Ring 1 of the selected set; an
inherited slot gives an add-line snippet for the selected set; the base toggle lists descendants; existing
`fix_plan` text unchanged. DT1/DT3 estimates revisited under O15. R6 (O2) stays pending.
History: O1 listed 2026-11-08 (previous window), no decision.

#### R6 (O2): Copying a swap into a "Left empty" or "Not set" slot
Finding: O2, HIGH (INFORMATIONAL), confidence 9, `sets.py:1287-1288` `piece = view.set_read.pieces.get(self.current_slot)
if view else None` / `if piece is None or piece.empty: return`. Native fallback reviewer, verified by Claude.
Plan baseline: D3 review lists "anything excluded … with the reason"; D13 names "Left empty" and "Not set" slots;
no rule for swaps into them. R5 (D31) approved `swap_copy_plan` with an add-line snippet for the selected set.
Runtime evidence: today's copy path returns before building anything for a missing piece (not set) or an empty one.
The sandbox `Piece` has only `empty: bool`, so "Left empty" and "Removes gear" look the same there (O9).
Comparison grid:
| Choice | Current | A | B |
|---|---|---|---|
| R6 empty/unset slots | no copy path (silent return) | `swap_copy_plan` covers them: Not set → R5's add-line snippet in the selected set; empty set here → replace that slot's line; empty inherited → add-line override (D24) | review lists them under excluded: "Can't copy into an empty or unset slot yet; add the line by hand" |
| R5 builder (D31) | approved | kept | kept |
| R3 overlap (D29), R4 bytes (D30) | approved | kept | kept |
| Effort | — | human ~2h / CC ~10min plus tests | human ~30min / CC ~5min |
Question D32:
D32 — Should "Copy changes" work for slots that are empty or not set?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O2.
ELI10: Some slots in a set are deliberately left empty, or never mentioned at all. If you stage a piece into one of
those, today's code just stops, with no text and no message. We either teach the new copy builder to add or replace
that line, or the review tells you plainly it can't and you add it by hand.
Stakes if we pick wrong: a swap you compared silently never reaches your Lua, or you have to type it in by hand.
Recommendation: A because D31's builder already makes the add-a-line snippet, so covering these slots is small and
leaves nothing silently dropped.
Completeness: A=10/10, B=6/10
Pros / cons:
A) Copy into them too (recommended)
  ✅ Every staged swap reaches the copy text, so the tally and the paste always agree
  ✅ Reuses D31's add-line snippet; empty slots set in this set get a normal line replacement
  ❌ A bit more builder code and tests (human ~2h / CC ~10min)
B) List as excluded
  ✅ Smallest change: the review names each one and says to add the line by hand
  ✅ Nothing is silently dropped, because the D3 review already lists exclusions with reasons
  ❌ More hand-editing for you, and the tally counts swaps the copy text leaves out
Net: about ten minutes of builder work versus hand-typing those slots.
Header: Empty slots
Options:
A) Copy into them too (recommended)
swap_copy_plan also handles slots that are not set (add a line to the selected set) and empty slots (replace the
line if this set sets it, or add an override line if it's inherited). Human ~2h / CC ~10min plus tests.
B) List as excluded
The review lists swaps into empty or unset slots under excluded, with "add the line by hand". Human ~30min / CC
~5min. The tally still counts them.

State: approved
Actual answer: A "Copy into them too" (owner, D32, 2026-11-08)
Accepted scope: `swap_copy_plan` (R5) also handles a slot that is not set (add a line to the selected set's table)
and an empty slot (replace its line when this set sets it; add an override line when it is inherited). The Sets
page no longer returns silently for these slots on the swap path. Tests: a swap into a not-set slot gives an
add-line snippet; into an empty slot set here gives a line replacement; into an inherited empty slot gives an
override line. The Owned replacements path (`sets.py:1287-1288`, `fix_plan`) is unchanged (D30).
History: O2 listed 2026-11-08 (previous window), no decision.

#### R7 (O3): What identifies a set's staged-swap session
Finding: O3, HIGH (INFORMATIONAL), confidence 9, `sets.py:701` `key = (self._windower(), character, job, sub)` is
the read key, while the D27 scope record keys sessions "(character, job, set path)". Native fallback reviewer,
verified by Claude.
Plan baseline: D11 swaps kept per set (per character and job) while the app runs; D27 approved a plain dict keyed
(character, job, set path). That key was approved as a structure choice; this reopens only the key's fields
because of new evidence (the read key has two more parts).
Runtime evidence: the Sets page reads per Windower folder, character, job and sub job; a different sub job can give
different set contents (sandbox reads run per sub) and a different Windower folder is a different set of files.
Comparison grid:
| Choice | Current | A | B |
|---|---|---|---|
| R7 session key | (character, job, set path), approved D27 | (Windower folder, character, job, sub job, set path): the read key plus set path | keep (character, job, set path) |
| D27 plain dict, no class | approved | kept | kept |
| R8 sets missing after a re-read | pending | pending | pending |
| Effort | — | human ~15min / CC ~5min plus one test | 0 |
Question D33:
D33 — Should staged swaps be kept separately per sub job and Windower folder?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O3.
ELI10: Each set remembers the swaps you staged. We agreed to label that memory by character, job and set. But the
page actually reads your Lua per sub job and per Windower folder too, and RDM/WHM and RDM/NIN can give different set
contents. With the shorter label, swaps staged under one sub job would show up on a set read for a different one.
Stakes if we pick wrong: a swap staged for RDM/WHM appears on RDM/NIN's version of the set, and its tally and copy
text describe gear that isn't what that read shows.
Recommendation: A because the session should match exactly what was read; it's one tuple and a test.
Completeness: A=10/10, B=6/10
Pros / cons:
A) Match the read key (recommended)
  ✅ Swaps always belong to the exact read they were staged on, so tally and copy text stay correct
  ✅ Switching sub job and back brings your earlier swaps back, nothing lost
  ❌ Swaps staged on RDM/WHM don't follow you to RDM/NIN, even for sets that read the same
B) Keep the shorter key
  ✅ Swaps follow you across sub jobs, which is convenient when sets don't depend on sub
  ✅ No change to the approved D27 wording
  ❌ When sets do depend on sub job, staged swaps sit on the wrong read
Net: a few minutes buys swaps that always match the read; the cost is swaps not carrying over between sub jobs.
Header: Session key
Options:
A) Match the read key (recommended)
Key each set's swaps by Windower folder, character, job, sub job and set path, the same as the page's read key plus
the set. Still a plain dict (D27). Human ~15min / CC ~5min plus a test that switching sub shows separate swaps.
B) Keep the shorter key
Keep (character, job, set path). Swaps follow you across sub jobs and folders, even when the set reads differently.

State: approved
Actual answer: A "Match the read key" (owner, D33, 2026-11-08)
Accepted scope: the per-set session dict (still a plain dict, D27) is keyed (Windower folder, character, job, sub
job, set path), i.e. the page's read key plus the set path. The "unsaved swaps anywhere?" helper and the D11 discard
prompts consider every key. Test: staging under one sub job, switching sub, shows no swaps; switching back restores
them. R8 (sets missing after a re-read) stays pending.
History: D27 (2026-11-08) approved the dict keyed (character, job, set path); O3 listed the gap, no decision.
Reopened only for the key's fields (new evidence: `sets.py:701` read key).

#### R8 (O3, second part): Staged swaps on a set that's missing after a re-read
Finding: O3, HIGH (INFORMATIONAL), confidence 7, `sets.py:701` re-reads replace `self.read` and `view_by_path`; no
rule says what happens to sessions whose set path is no longer in the read. Native fallback reviewer, verified by
Claude (no session code exists yet; this is a plan gap, not observed behavior).
Plan baseline: D11 keeps swaps per set while the app runs; D23 clears swaps the new baseline satisfies. Nothing
covers a set that disappears (renamed, deleted, or the file briefly fails to read while you're mid-edit).
Runtime evidence: unknown for sessions (not built). Today a re-read rebuilds the set tree from the new read.
Comparison grid:
| Choice | Current | A | B |
|---|---|---|---|
| R8 missing set | unspecified | keep the session; footer and tree show "<set> isn't in your Lua now · N staged" with Discard; swaps come back if the set reappears; Copy/Apply disabled for it | drop the session with a one-line notice: "Dropped N staged swaps: <set> is no longer in your Lua" |
| R7 key (D33) | approved | kept | kept |
| Effort | — | human ~2h / CC ~15min plus tests | human ~45min / CC ~5min plus a test |
Question D34:
D34 — What happens to staged swaps when their set disappears on a re-read?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O3 (second part).
ELI10: You stage swaps on a set, then save your Lua. If that set is gone in the new read (you renamed it, deleted it,
or the file is half-edited and doesn't read), the swaps have nowhere to live. We can keep them aside and say so, or
drop them and tell you.
Stakes if we pick wrong: a typo while you're editing wipes every swap you staged, or swaps for a deleted set hang
around and confuse the count.
Recommendation: A because a temporary read failure mid-edit is common and shouldn't throw away your work; Discard
is one click when the set really is gone.
Completeness: A=10/10, B=7/10
Pros / cons:
A) Keep and mark missing (recommended)
  ✅ A half-saved file or a quick rename doesn't wipe your staged swaps; they come back when the set does
  ✅ The footer says exactly why Copy is off and offers Discard
  ❌ More states to build and test (human ~2h / CC ~15min); a renamed set doesn't pick up the old swaps
B) Drop with a notice
  ✅ Simplest: nothing staged ever points at a set that doesn't exist
  ✅ The notice tells you what was dropped, so it isn't silent
  ❌ One bad save while editing loses every swap staged on that set, with no undo
Net: a little more state handling protects staged work from a mid-edit read failure.
Header: Missing set
Options:
A) Keep and mark missing (recommended)
Keep the swaps; the footer and set tree show "<set> isn't in your Lua now · N staged" with Discard, Copy/Apply off for
that set, and the swaps come back if the set reappears. Human ~2h / CC ~15min plus tests.
B) Drop with a notice
Drop that set's swaps and show "Dropped N staged swaps: <set> is no longer in your Lua". Human ~45min / CC ~5min plus
a test.

State: approved
Actual answer: A "Keep and mark missing" (owner, D34, 2026-11-08)
Accepted scope: a session whose set path is missing from the latest read is kept. The footer and set tree show
"<set> isn't in your Lua now · N staged" with Discard; Copy changes/Apply are off for that set; when a later read
has the set again, its swaps return (and D23/R-O6 rebaseline rules apply then). Discard counts as an undoable
action only within that session. The "unsaved swaps anywhere?" helper counts missing-set sessions. Tests: a re-read
without the set keeps its swaps and disables Copy; a re-read with it restores them; Discard removes them.
History: split from O3 (2026-11-08) so the key (R7) and this behavior can be chosen separately.

#### R9 (O4): Tallying a loadout that mixes owned and planned pieces
Finding: O4, HIGH (INFORMATIONAL), confidence 9, `equipment_analyzer.py:186` `self.service.cache.evaluate(..., mode='owned', ...)`;
`equipment_effects.py:344-348` in owned mode a slot with no owned allocation gets `Unresolved(slot, 'Distinct observed
copy unavailable')` and `continue` (no effects). Native fallback reviewer, verified by Claude.
Plan baseline: D9 "Plan with gear you don't own" (Planning mode); D13 planned pieces marked "Planned"; plan line 86
"planned (unowned) pieces are allowed, marked". No rule for how the tally counts them next to owned pieces.
Runtime evidence: `evaluate` takes one `mode` for the whole loadout. Owned mode drops every unowned slot's stats;
planning mode ignores owned copies' real augments (`observed_augments` stays empty).
Comparison grid:
| Choice | Current | A | B | C |
|---|---|---|---|---|
| R9 mixed tally | whole loadout owned; planned slots give no stats | per-slot: `evaluate` takes a set of planned slots; owned slots use the owned allocation and real augments, planned slots use item descriptions without augments (planned augments/rank/path listed as unknown); planned rows and totals say "includes N planned" | if any swap is planned, evaluate the whole loadout in planning mode | planned swaps show "Planned · not counted" and add nothing to totals |
| Effort | — | human ~4h / CC ~20min plus tests (`equipment_effects.evaluate`, analyzer caller) | human ~1h / CC ~5min | human ~1h / CC ~5min |
Question D35:
D35 — How should the tally count a planned piece next to gear you own?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O4.
ELI10: You can stage a piece you don't own yet ("Plan with gear you don't own"). The stat engine today counts a whole
loadout one way: either "owned" (it needs your real copy, so a planned piece adds nothing) or "planning" (it ignores
your real augments on everything). A mixed loadout needs each slot counted its own way.
Stakes if we pick wrong: planning a new body shows +0 for it, or your real augmented gear suddenly loses its augment
stats in the comparison.
Recommendation: A because it's the only option where both your real gear and the planned piece count correctly; it's
a small, contained change to the evaluator.
Completeness: A=10/10, B=5/10, C=6/10
Pros / cons:
A) Count each slot its own way (recommended)
  ✅ Owned pieces keep their real augments; the planned piece counts its listed stats, marked "Planned"
  ✅ Planned augments, rank and path show as unknown, never as if they matched (contract §8)
  ❌ Changes the shared evaluator and needs tests (human ~4h / CC ~20min)
B) Switch everything to planning
  ✅ Tiny change: one mode flag picked from the staged swaps
  ✅ The planned piece's base stats are counted
  ❌ Every owned augmented piece loses its augment stats as soon as one swap is planned
C) Don't count planned pieces
  ✅ Tiny change and always honest: nothing unowned is ever counted
  ✅ Owned gear keeps its real augments
  ❌ Planning with gear you don't own shows nothing useful, which defeats D9
Net: a few hours of evaluator work is the only way both kinds of piece count correctly.
Header: Planned gear
Options:
A) Count each slot its own way (recommended)
evaluate takes the set of planned slots: owned slots use your real copies and augments, planned slots use the
item's description without augments, with planned augments/rank/path listed as unknown. Rows and totals say
"includes N planned". Human ~4h / CC ~20min plus tests.
B) Switch everything to planning
If any staged swap is planned, the whole loadout is evaluated in planning mode, so owned pieces lose their augment
stats. Human ~1h / CC ~5min.
C) Don't count planned pieces
Planned swaps show "Planned · not counted" and add nothing to the totals. Human ~1h / CC ~5min.

State: approved
Actual answer: A "Count each slot its own way" (owner, D35, 2026-11-08)
Accepted scope: `equipment_effects.evaluate` accepts the set of planned slots. Owned slots use the owned allocation
and real augments; planned slots are interpreted from the item description without augments, and their planned
augments/rank/path are listed as unknown, never as matching (contract §8). Planned slots are excluded from the owned
allocation. The analyzer passes the staged planned slots; rows and totals say "includes N planned". Existing
single-mode callers behave exactly as before (default: no planned slots). Tests: mixed loadout keeps an owned
piece's augment stats and counts the planned piece's base stats; planned augments appear as unknown; existing
owned/planning tests unchanged.
History: O4 listed 2026-11-08 (previous window), no decision.

#### R10 (O5, first part): One legality problem blanks the whole tally
Finding: O5, HIGH (INFORMATIONAL), confidence 9, `equipment_effects.py:327-330` `diagnostics = composition_diagnostics(...)`
/ `if diagnostics: ... return Evaluation((), unknown, ...)` (no effects at all); `guide_catalog.py:138-139` adds
`'main/sub: dual wield is unconfirmed'` whenever a one-handed sub weapon has no `dual_wield` context, and
`equipment_analyzer.py:186` passes no `context`. Native fallback reviewer, verified by Claude.
Plan baseline: D6/D14 tally shows gained, lost and unknown; §8 effects the engine can't calculate are listed, never
counted as zero. No rule for legality problems.
Runtime evidence: any diagnostic returns zero contributions for every slot. Diagnostics name their slots
("main/sub: …", "<slot>: …") except "slots: duplicate Rare item". Guide previews call the same `evaluate`.
Comparison grid:
| Choice | Current | A | B |
|---|---|---|---|
| R10 legality scope | whole tally empty | for the swap tally and analyzer only (a parameter; guide previews unchanged): slots named by a diagnostic are "not counted: <reason>", every other slot counts; a diagnostic naming no slot (duplicate Rare) still blocks the whole tally, with the reason shown | keep blocking the whole tally; show the reason in the tally header |
| R11 dual-wield context | pending | pending | pending |
| Effort | — | human ~3h / CC ~15min plus tests | human ~30min / CC ~5min |
Question D36:
D36 — When one part of a loadout is illegal, should the rest of the tally still count?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O5.
ELI10: The stat engine checks whether a loadout is legal before counting it. If any check fails, for example "dual
wield is unconfirmed" for two one-handed weapons, it throws away the whole tally, so every row turns blank. Most
of these problems name the slots involved, so the engine could skip just those slots.
Stakes if we pick wrong: an RDM/NIN engaged set with two swords compares as nothing at all, so swaps elsewhere show no
gain or loss.
Recommendation: A because one questionable weapon pair shouldn't hide the head-to-feet comparison; truly illegal
loadouts (a duplicate Rare) still block.
Completeness: A=9/10, B=5/10
Pros / cons:
A) Skip only those slots (recommended)
  ✅ The rest of the loadout still compares; the skipped slots say exactly why they're not counted
  ✅ Guide previews keep today's behavior because the change is opt-in for the swap tally and analyzer
  ❌ Evaluator change plus tests (human ~3h / CC ~15min); totals exclude the skipped slots
B) Keep blanking, explain
  ✅ Smallest change: the tally header names the problem instead of just going empty
  ✅ Never shows a partial total that might be read as complete
  ❌ Dual-wield sets still compare as nothing until R11 supplies the context
Net: a few hours lets a loadout with one doubtful slot still compare everywhere else.
Header: Legality
Options:
A) Skip only those slots (recommended)
For the swap tally and analyzer (guide previews unchanged), slots named by a legality problem show "not counted:
<reason>" and every other slot counts. A problem naming no slot (duplicate Rare) still blocks the tally with its
reason. Human ~3h / CC ~15min plus tests.
B) Keep blanking, explain
Any legality problem still empties the tally, but its header names the problem. Human ~30min / CC ~5min.

State: approved
Actual answer: A "Skip only those slots" (owner, D36, 2026-11-08)
Accepted scope: `evaluate` gains an opt-in parameter (used by the swap tally and analyzer; guide previews keep
today's whole-loadout block). With it, slots named by a legality diagnostic ("main/sub: …", "<slot>: …") contribute
nothing and are listed "not counted: <reason>"; every other slot counts; a diagnostic naming no slot ("slots:
duplicate Rare item") still blocks the whole tally with its reason shown. Tests: two one-handed weapons without
dual-wield context count every other slot and list main/sub as not counted; duplicate Rare still blocks; guide
preview results unchanged. R11 (dual-wield context) stays pending.
History: O5 listed 2026-11-08 (previous window), no decision. Split: the dual-wield context is R11.

#### R11 (O5, second part): How the tally knows you can dual wield
Finding: O5, HIGH (INFORMATIONAL), confidence 9, `guide_catalog.py:138-139` `elif s == 'one_handed' and (context or
{}).get('dual_wield') is not True: problems.append('main/sub: dual wield is unconfirmed')`; `equipment_analyzer.py:186`
passes no `context`. Native fallback reviewer, verified by Claude.
Plan baseline: none. R10 (D36) now skips main/sub with "not counted" when dual wield is unconfirmed.
Runtime evidence: nothing in the analyzer or Sets page supplies `dual_wield`; the read key has job and sub job
(`sets.py:701`). Dual Wield is a job trait of NIN and DNC (as main or sub job at 99 sub levels); other sources
(other jobs' traits, spells, gear) are not modeled.
Comparison grid:
| Choice | Current | A | B | C |
|---|---|---|---|---|
| R11 dual-wield context | never supplied | on when main or sub job is NIN or DNC; otherwise unconfirmed, with a tally checkbox "I can dual wield" (per session) | the checkbox only, default off | never supplied; main/sub stay "not counted" (R10) |
| R10 (D36) | approved | kept | kept | kept |
| Effort | — | human ~2h / CC ~10min plus tests | human ~1h / CC ~5min | 0 |
Question D37:
D37 — How should the tally know whether you can dual wield?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O5 (second part).
ELI10: Two one-handed weapons only work together if you have Dual Wield. The stat engine needs to be told, and today
nobody tells it, so it treats main/sub as unconfirmed (with D36, those two slots just aren't counted). We can turn it
on for the jobs that surely have it (NIN, DNC as main or sub), give you a checkbox for the rest, or leave it.
Stakes if we pick wrong: your RDM/NIN weapon swaps never show their stats, or the app assumes Dual Wield for a job that
doesn't have it.
Recommendation: A because NIN and DNC are certain and cover the common case, and the checkbox covers everything the
app doesn't model without guessing.
Completeness: A=9/10, B=7/10, C=4/10
Pros / cons:
A) NIN/DNC rule + checkbox (recommended)
  ✅ RDM/NIN and RDM/DNC weapon swaps count automatically, with no extra clicks
  ✅ A checkbox covers other sources (traits, spells, gear) without the app guessing
  ❌ A small job rule to maintain and test (human ~2h / CC ~10min)
B) Checkbox only
  ✅ Never assumes anything; you say when you can dual wield
  ✅ Less code than A
  ❌ Every RDM/NIN comparison needs a click before weapons count
C) Leave unconfirmed
  ✅ No work, and nothing is ever assumed
  ✅ D36 already keeps the rest of the tally working
  ❌ Weapon swaps in dual-wield sets never show their stats
Net: a small job rule plus a checkbox makes weapon swaps count without guessing.
Header: Dual wield
Options:
A) NIN/DNC rule + checkbox (recommended)
Dual wield is on when the main or sub job is NIN or DNC; otherwise it's unconfirmed and a tally checkbox "I can dual
wield" turns it on for that set's session. Human ~2h / CC ~10min plus tests.
B) Checkbox only
A tally checkbox "I can dual wield", default off, for every job. Human ~1h / CC ~5min.
C) Leave unconfirmed
Never supply it; main/sub stay "not counted" under D36. No work.

State: approved
Actual answer: A "NIN/DNC rule + checkbox" (owner, D37, 2026-11-08)
Accepted scope: the swap tally and analyzer pass `context={'dual_wield': True}` when the read's main or sub job is NIN
or DNC. Otherwise dual wield is unconfirmed and a tally checkbox "I can dual wield" (per set session, default off)
supplies it. Tests: RDM/NIN with two one-handed weapons counts main/sub; RDM/WHM lists them not counted until the
checkbox is ticked; the checkbox state stays with its session.
History: split from O5 (2026-11-08).

#### R12 (O6, first part): Updating staged swaps when the set is re-read
Finding: O6, HIGH (INFORMATIONAL), confidence 9, `swap_session.py:180-188` `def rebase(self, applied_slot, ...)`:
`if slot not in self.swaps: raise SwapRefused(...)` … `self._history = []`. Native fallback reviewer, verified by
Claude.
Plan baseline: D23 "on rebase from a re-read, drop swaps the new baseline already satisfies"; DT6 "on rebase from a
re-read …"; D22 Undo steps back through every action. R8 (D34) keeps sessions for missing sets.
Runtime evidence: `rebase` is apply-only: it needs one applied slot that is staged, and it clears all undo history.
The copy path has no applied slot, and re-reads happen on every file save and inventory refresh.
Comparison grid:
| Choice | Current | A | B |
|---|---|---|---|
| R12 re-read update | only `rebase(applied_slot)`; clears undo | new `SwapSession.rebaseline(new_baseline, snapshot_time, inventory)` run on every re-read of that set: replaces the baseline, revalidates pins, drops satisfied swaps (R13), keeps the rest and their undo history; swaps dropped this way are not undoable ("now in your Lua"). `rebase` (apply) unchanged | same `rebaseline`, but it clears undo history like `rebase` |
| R13 satisfied rule | pending | pending | pending |
| Effort | — | human ~3h / CC ~15min plus tests | human ~2h / CC ~10min plus tests |
Question D38:
D38 — When your Lua is re-read, should Undo still work for the swaps that stay staged?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O6 (first part).
ELI10: After you paste copied changes and save, the app re-reads your set. Swaps that are now in your Lua clear by
themselves (D23); the others stay staged. The only existing update method is built for Apply: it needs one applied
slot and wipes Undo. We need a new update that runs on every re-read; the question is whether it keeps your Undo
history for the swaps still staged.
Stakes if we pick wrong: saving your file (or an inventory refresh) silently wipes Undo for swaps you're still
working on.
Recommendation: A because re-reads happen often and on their own; they shouldn't take away Undo for work still in
progress (D22).
Completeness: A=10/10, B=7/10
Pros / cons:
A) Keep Undo (recommended)
  ✅ Saving your Lua or refreshing inventory never costs you Undo for swaps still staged
  ✅ Swaps that cleared because they're in your Lua drop cleanly and aren't undone by mistake
  ❌ History has to skip entries for cleared slots; a bit more code and tests (human ~3h / CC ~15min)
B) Clear Undo on re-read
  ✅ Simpler: same behavior as after an Apply
  ✅ No chance of Undo re-staging something already in your file
  ❌ Every file save or inventory refresh wipes Undo, which contradicts D22
Net: about an hour more keeps Undo working through the re-reads that happen all the time.
Header: Re-read undo
Options:
A) Keep Undo (recommended)
New rebaseline runs on every re-read of the set: new baseline, pins revalidated, satisfied swaps dropped (not
undoable), the rest keep their Undo history. The apply-only rebase stays as is. Human ~3h / CC ~15min plus tests.
B) Clear Undo on re-read
Same rebaseline, but it clears Undo history every time, like Apply. Human ~2h / CC ~10min plus tests.

State: approved
Actual answer: A "Keep Undo" (owner, D38, 2026-11-08). The owner added a separate request with this answer: two copy
buttons, one copying a single change and one copying the full set, so several changes go in at once. That is a new
choice (R14), not part of this answer.
Accepted scope: new `SwapSession.rebaseline(new_baseline, snapshot_time, inventory)` runs on every re-read of that
set: replaces the baseline, revalidates pins, drops satisfied swaps (rule: R13), keeps the remaining swaps and their
undo history; swaps dropped this way are not undoable ("now in your Lua"). The apply-only `rebase` is unchanged.
Tests: a re-read that satisfies one of two swaps drops it and keeps the other with Undo working; Undo never
re-stages a dropped swap; an unstaged slot doesn't raise.
History: O6 listed 2026-11-08 (previous window), no decision. Split: the "satisfied" rule is R13.

#### R13 (O6, second part): When a staged swap counts as "now in your Lua"
Finding: O6, HIGH (INFORMATIONAL), confidence 8, `swap_session.py:45-49` `CopyRef.requirements()` includes `'rank':
self.rank, 'path': self.path`; `set_manager.py:366-372` `_replacement` writes only `name`, `augments`, `priority`
and `bag`. Native fallback reviewer, verified by Claude.
Plan baseline: D23 "each staged swap whose slot now matches the new baseline clears by itself … (same matcher)".
R12 (D38) approved `rebaseline` dropping "satisfied" swaps.
Runtime evidence: the pinned copy carries rank and path, but the copy text can't write them, so the existing pin
matcher would never call a pasted change satisfied. A planned swap has no pin; its snippet writes the name only.
Comparison grid:
| Choice | Current | A | B |
|---|---|---|---|
| R13 satisfied rule | undefined ("same matcher" would never match rank/path) | the new baseline slot has the swap's item ID and exactly the requirements the copy text writes: augments when the snippet writes them, bag when it writes one; rank/path not compared. Planned swap: item ID only | item ID only, for every swap |
| R12 (D38) | approved | kept | kept |
| Effort | — | human ~1h / CC ~10min plus tests | human ~30min / CC ~5min plus a test |
Question D39:
D39 — When does a staged swap count as "now in your Lua" after a re-read?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O6 (second part).
ELI10: After you paste and save, swaps that made it into your Lua should clear by themselves. The app has to decide
what "made it" means. The staged copy knows its rank and path, but the pasted Lua never says those, so matching on
everything would never clear anything. Matching on the item alone could clear a swap when you pasted a different
augment.
Stakes if we pick wrong: pasted swaps never clear (you discard them by hand every time), or a swap clears when the Lua
actually has a different augmented copy.
Recommendation: A because it checks exactly what the copied text wrote, no more and no less.
Completeness: A=10/10, B=6/10
Pros / cons:
A) Match what the copy wrote (recommended)
  ✅ A swap clears exactly when your Lua now says what the copied text said, augments and bag included
  ✅ Rank and path, which Lua can't express, never block clearing
  ❌ Needs the snippet's requirements kept with each swap (human ~1h / CC ~10min)
B) Match the item only
  ✅ Simplest rule, easy to explain
  ✅ Always clears after a paste
  ❌ Clears a swap even if your Lua has a different augmented copy of that item
Net: a little bookkeeping makes clearing match exactly what you pasted.
Header: Satisfied rule
Options:
A) Match what the copy wrote (recommended)
A swap clears when the re-read slot has its item and the same augments/bag the copy text wrote; rank and path aren't
compared. A planned swap clears on the item alone. Human ~1h / CC ~10min plus tests.
B) Match the item only
A swap clears whenever the re-read slot has the same item, whatever its augments or bag. Human ~30min / CC ~5min.

State: approved
Actual answer: A "Match what the copy wrote" (owner, D39, 2026-11-08)
Accepted scope: each staged swap keeps the requirements its copy text writes (augments when written, bag when
written). `rebaseline` (R12) treats a swap as satisfied when the re-read slot has the swap's item ID and exactly those
requirements; rank and path are not compared. A planned swap is satisfied by item ID alone. Tests: a pasted augmented
swap clears; a different augmented copy of the same item doesn't; a pinned copy with rank/path still clears after
its paste; a planned swap clears on item ID.
History: split from O6 (2026-11-08).

#### R14 (owner's request with D38): Copy one change, or the whole set at once
Finding: new request from the owner (2026-11-08, with the D38 answer): "two options when copying into the players files.
A button to copy the [single] item into the lua and a button to copy the full set into the lua", so several changes to
a set go in at once instead of piece by piece. ("deleted item" read as "changed item"; Claude's reading, confirm.)
Plan baseline: D3 "Copy changes" copies every staged swap of the set as one text made of per-place snippets (R5,
D31), each pasted at its own line; D15 one primary button on the page; R4 (D30) keeps existing copy text bytes.
Runtime evidence: `find_line` (`set_manager.py:492`) verifies one source location per change with a lexer; no code
copies a whole set today. Sandbox-read sets can be built by code (variables, conditions, `set_combine`), so a set
isn't always one literal block of text.
Comparison grid:
| Choice | Current | A | B | C |
|---|---|---|---|---|
| R14 copy granularity | one "Copy changes" (all snippets, pasted place by place) | review offers **"Copy full set"** (primary when available): the set's own original text with every staged change patched in, comments and formatting kept, pasted over the whole set; plus **"Copy"** on each change row for one change. Full set is off, with the reason, when the set isn't one literal block or a change's place isn't verified; then "Copy changes" (snippets) is the fallback. Changes made at a base set (D24 toggle) are listed separately, never folded in | per-change "Copy" rows plus today's "Copy changes"; no full set | "Copy full set" only; no per-change copy; "Copy changes" kept as fallback |
| R5/R6 builder (D31, D32) | approved | kept (full set patches the same per-slot targets) | kept | kept |
| R4 bytes (D30) | approved | kept (new buttons; existing copy text unchanged) | kept | kept |
| Effort | — | human ~1d / CC ~45min plus tests | human ~2h / CC ~15min | human ~6h / CC ~35min |
Question D40:
D40 — Add "Copy full set" and a per-change "Copy" to the review?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, your request with D38.
ELI10: You asked for two ways to copy: one change at a time, or the whole set at once so several changes go in with a
single paste. The safe way to do "whole set" is to take your set's own text, patch every staged change into it
(keeping your comments and layout), and let you paste it over the set. That only works when the set is one plain
block of Lua; sets built by code fall back to copying the changes one place at a time.
Stakes if we pick wrong: you keep pasting four lines in four places, or a regenerated set loses your comments or
breaks a set built by code.
Recommendation: A because it's exactly what you asked for, and patching your own text keeps comments and refuses
safely when the set is built by code.
Completeness: A=10/10, B=6/10, C=8/10
Pros / cons:
A) Both buttons (recommended)
  ✅ One paste puts every change to a set in, with your comments and layout kept
  ✅ A per-change Copy is still there when you want just one swap
  ❌ The most work (human ~1d / CC ~45min); full set is off for sets built by code
B) Per-change only
  ✅ Small change: a Copy button on each change row, plus today's all-changes text
  ✅ No whole-set text to get wrong
  ❌ Several changes still mean several pastes in several places
C) Full set only
  ✅ One paste for the whole set, comments kept
  ✅ Simpler review: one copy action
  ❌ No quick way to copy just one change
Net: about a day of work gives you both one-paste set updates and single-change copies.
Header: Copy options
Options:
A) Both buttons (recommended)
Review gets "Copy full set" (your set's text with every staged change patched in, comments kept, pasted over the set)
and a "Copy" on each change. Full set is off with a reason for code-built sets or unverified places; then "Copy
changes" is the fallback. Base-set changes are listed separately. Human ~1d / CC ~45min plus tests.
B) Per-change only
Each change row gets "Copy"; the all-changes "Copy changes" text stays; no full-set copy. Human ~2h / CC ~15min.
C) Full set only
"Copy full set" as above, with "Copy changes" as its fallback; no per-change copy. Human ~6h / CC ~35min.

State: approved
Actual answer: A "Both buttons" (owner, D40, 2026-11-08)
Accepted scope: the D3 review offers "Copy full set" (primary when available): the selected set's own original text
with every staged change patched in by the R5/R6 per-slot targets, comments and formatting kept, to paste over the
whole set; and "Copy" on each change row for one change. "Copy full set" is disabled with its reason when the set
isn't one literal block of text or any change's place isn't verified; "Copy changes" (all snippets) is then the
fallback. Changes targeting a base set (D24 toggle) are listed separately and never folded into the full set. Copy
finish text (D23) names which copy was used. Existing copy text bytes unchanged (D30). Tests: two changes in a
literal set give one patched block with an inline comment kept; a code-built set disables full set with its reason
and offers "Copy changes"; per-change Copy copies one snippet; a base-set change is listed outside the full set.
History: raised by the owner with the D38 answer (2026-11-08).

#### R15 (O7): The tally counts a copy the pasted Lua can't single out
Finding: O7, HIGH (INFORMATIONAL), confidence 8, `swap_session.py:45-49` the pin's `requirements()` carries `rank`,
`path` and `bag_id`; `set_manager.py:364-372` `_replacement` writes `augments`, and `bag` only `if piece.bag` (the
baseline piece already had one). Native fallback reviewer, verified by Claude.
Plan baseline: D8/D13 the tally evaluates the staged (pinned) copy; contract §5.5 "A GearSwap-recognized equippable
bag is written only when it makes the match unambiguous … If GearSwap could still select a different copy, the edit
is copy-and-paste instead" (for Apply). No rule for the copy path.
Runtime evidence: when you own two copies with the same name and augments but different rank, path or bag, the
copy text matches both, so GearSwap may equip the other; the tally shows the pinned copy's stats.
Comparison grid:
| Choice | Current | A | B | C |
|---|---|---|---|---|
| R15 ambiguous copy | tally shows pinned copy; no warning | copy text adds `bag=` when that alone makes the owned match unique (contract §5.5 rule, applied to copy too); if still ambiguous, the swap chip and review row say "GearSwap may equip another copy (N owned match)"; tally keeps the pinned copy | warning only, no bag added | tally evaluates what the copy text can guarantee: an ambiguous slot whose matching copies differ shows "?" for that slot, plus the warning |
| Effort | — | human ~3h / CC ~15min plus tests | human ~1h / CC ~10min | human ~4h / CC ~20min |
Question D41:
D41 — What if the copied Lua can't pick out the exact copy you staged?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O7.
ELI10: If you own two of the same item that differ only in rank, path or which bag they're in, the Lua line we copy
("name + augments") matches both. GearSwap might put on the other one, while the tally showed the one you picked.
Naming the bag fixes it when the copies are in different bags; otherwise we can only warn you.
Stakes if we pick wrong: you paste a swap believing it's your R15 copy, and GearSwap equips the R10 one.
Recommendation: A because adding the bag fixes most cases automatically (the same rule the contract uses for
Apply), and the warning covers the rest without hiding your comparison.
Completeness: A=9/10, B=6/10, C=8/10
Pros / cons:
A) Add bag, else warn (recommended)
  ✅ Copies in different bags get a bag in the copied line, so GearSwap picks the right one
  ✅ Same rule as the contract's Apply path, so copy and apply behave alike
  ❌ When the bag doesn't help, the tally still shows the picked copy (with a warning)
B) Warn only
  ✅ Small change; you're always told when GearSwap could choose differently
  ✅ Copy text stays exactly as today's snippet style
  ❌ You have to add the bag by hand, even when it would have fixed it
C) Tally what's guaranteed
  ✅ The tally never shows stats GearSwap might not equip
  ✅ Includes the warning too
  ❌ Your comparison of the copy you actually picked turns into "?" for that slot
Net: adding the bag when it helps fixes most cases; the rest get a clear warning.
Header: Copy picking
Options:
A) Add bag, else warn (recommended)
Copy text adds bag= when that makes the match unique among your owned copies; otherwise the chip and review row say
"GearSwap may equip another copy (N owned match)". Tally keeps the picked copy. Human ~3h / CC ~15min plus tests.
B) Warn only
No bag added; the chip and review row warn when more than one owned copy matches. Human ~1h / CC ~10min.
C) Tally what's guaranteed
Warn as in B, and when the matching copies differ, that slot shows "?" in the tally instead of the picked copy's
stats. Human ~4h / CC ~20min.

State: approved
Actual answer: A "Add bag, else warn" (owner, D41, 2026-11-08)
Accepted scope: the swap copy builder (R5) adds `bag=` (GearSwap-recognized equippable bag name) when that alone makes
the staged copy the only owned copy matching the copy text (contract §5.5 rule, applied to copy). If more than one
owned copy still matches, the swap chip and review row say "GearSwap may equip another copy (N owned match)"; the
tally keeps evaluating the picked copy. The D39 satisfied rule includes the added bag. Tests: two copies in
different bags get `bag=` in the copy text; two copies in one bag differing by rank warn with the count; a single
owned copy adds no bag and no warning.
History: O7 listed 2026-11-08 (previous window), no decision.

#### R16 (O8, first part): Effects that belong to the whole set, not one slot
Finding: O8, MEDIUM (INFORMATIONAL), confidence 9, `equipment_effects.py:364-366` `effects.append(Effect('refresh',
'master', 'MP per 3-second tick', min(4, max(0, len(set(selected_ids)) - 1)), 'refresh.inyanga.loadout.v1', None, ...))`
is added after the per-slot loop and never gets `slot=` (R2: D21 groups per-swap amounts by `Effect.slot`). Native
fallback reviewer, verified by Claude.
Plan baseline: D21 counted rows expand to per-swap amounts ("Body: Old Robe → New Robe +8"), grouped by
`Effect.slot` (R2 correction). No source for loadout-wide effects.
Runtime evidence: the Inyanga set-bonus Refresh has `slot=''`, so it has no swap to belong to; swapping one Inyanga
piece changes it.
Comparison grid:
| Choice | Current | A | B |
|---|---|---|---|
| R16 whole-set effects | unattributed (slot '') | D21 expansion gets a "Whole set" source: "Whole set · Inyanga set bonus: +1 → +2", listing the swaps that changed membership; selecting any of those chips also highlights it | attribute it to the most recent swap that changed membership |
| R17 Unity counting | pending | pending | pending |
| Effort | — | human ~2h / CC ~10min plus tests | human ~1h / CC ~10min |
Question D42:
D42 — How should the tally show a bonus that comes from the whole set?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O8 (first part).
ELI10: Each counted row in the tally can open to show which swap caused it ("Body: Old → New +8"). Some bonuses come
from wearing several pieces together, like the Inyanga set's Refresh, so no single swap owns them. We can show them
under "Whole set" with the swaps that changed the count, or pin them on the last swap that did.
Stakes if we pick wrong: a Refresh change shows up with no explanation, or gets credited to one swap when two caused
it.
Recommendation: A because it says honestly where the bonus comes from and still points to the swaps involved.
Completeness: A=10/10, B=6/10
Pros / cons:
A) "Whole set" source (recommended)
  ✅ Set bonuses get their own clear line, naming the swaps that changed the piece count
  ✅ Chip highlighting still works for every swap involved
  ❌ One more row type to build and test (human ~2h / CC ~10min)
B) Credit the last swap
  ✅ No new row type; fits the per-swap layout as is
  ✅ Usually right when only one swap touched the set
  ❌ Misleading when two swaps changed the count, and undoing one doesn't explain what's left
Net: a small extra row type keeps set bonuses honest.
Header: Set bonuses
Options:
A) "Whole set" source (recommended)
Counted rows can expand to "Whole set · <bonus>: before → after" with the swaps that changed membership listed;
selecting any of those chips highlights it. Human ~2h / CC ~10min plus tests.
B) Credit the last swap
The set-bonus change is shown under the most recent swap that changed membership. Human ~1h / CC ~10min.

State: approved
Actual answer: A '"Whole set" source' (owner, D42, 2026-11-08)
Accepted scope: D21's per-swap expansion gains a "Whole set" source for effects with no slot (today the Inyanga
set-bonus Refresh): "Whole set · <bonus>: before → after", listing the swaps that changed membership; selecting any of
those chips also highlights it. Tests: swapping one Inyanga piece in shows the whole-set row naming that swap; two
such swaps are both listed; removing one updates the row.
History: O8 listed 2026-11-08 (previous window), no decision. Split: Unity counting is R17.

#### R17 (O8, second part): Whether a verified Unity Refresh is counted
Finding: O8, MEDIUM (INFORMATIONAL), confidence 9, `equipment_effects.py:248-256` for item 28135 `known = verified and
member is True and type(rank) is int and rank > 0` / `value = (2 if rank == 1 else 1) if known else None` appended as
a counted `Effect`. Native fallback reviewer, verified by Claude.
Plan baseline: D6 section (2) "Only under conditions (not counted)" for conditional effects. The analyzer has Unity
scenario controls (`equipment_analyzer.py:33-50`) where you confirm your Unity membership and rank; O10 covers keeping
them.
Runtime evidence: with a verified Unity standing the Refresh is counted; without it the value is unknown ("?").
Comparison grid:
| Choice | Current | A | B |
|---|---|---|---|
| R17 Unity Refresh | counted when you've verified rank; "?" otherwise | keep: counted when verified, the row says "uses your Unity rank N (set by you)"; D6 notes that a fact you confirmed counts, game-state conditions don't | move it to "Only under conditions (not counted)" with "Unity rank N" as its condition |
| R16 (D42) | approved | kept | kept |
| Effort | — | human ~30min / CC ~5min (label + D6 note) | human ~2h / CC ~10min, analyzer tests updated |
Question D43:
D43 — Should a Unity Refresh you've verified count in the tally?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O8 (second part).
ELI10: One item gives Refresh based on your Unity ranking. The analyzer lets you confirm your Unity and rank, and if you
have, it counts the Refresh. The design says conditional effects aren't counted, which looks like a contradiction.
But this one depends on a fact you told the app, not on what's happening in a fight.
Stakes if we pick wrong: your real Refresh is hidden in "not counted", or the rule for what counts gets fuzzy.
Recommendation: A because a fact you confirmed is different from a battle condition; label it clearly and write that
rule into D6.
Completeness: A=9/10, B=8/10
Pros / cons:
A) Count it, label it (recommended)
  ✅ Your confirmed Refresh shows in the totals, as the analyzer does today
  ✅ The row says it comes from the rank you set, so it isn't mistaken for a plain stat
  ❌ D6's rule gets a stated exception: facts you confirmed count
B) Move to "not counted"
  ✅ One simple rule: anything that depends on a condition is never counted
  ✅ Can't be thrown off by a stale Unity rank
  ❌ Your real Refresh disappears from the totals, and analyzer tests change
Net: counting a confirmed fact keeps the totals real; the cost is one stated exception in D6.
Header: Unity Refresh
Options:
A) Count it, label it (recommended)
Keep counting a verified Unity Refresh; its row says "uses your Unity rank N (set by you)". D6 notes that facts you
confirmed count and game-state conditions don't. Human ~30min / CC ~5min.
B) Move to "not counted"
List the Unity Refresh under "Only under conditions (not counted)" with its rank condition; update analyzer tests.
Human ~2h / CC ~10min.

State: approved
Actual answer: A "Count it, label it" (owner, D43, 2026-11-08)
Accepted scope: a verified Unity Refresh stays counted; its row says "uses your Unity rank N (set by you)". D6 gets a
note: facts you confirmed in the app count; game-state conditions are listed under "Only under conditions (not
counted)". Unverified standing stays "?". Tests: verified rank counts with the label; unverified shows "?".
History: split from O8 (2026-11-08).

#### R18 (O9): Slot labels on sandbox reads (factual correction, no question)
Finding: O9, MEDIUM, confidence 9, `gearswap_reader.py:36` `empty: bool = False  # slot set to \`empty\` on purpose`;
`SetRead.pieces` "absent = not set". Native fallback reviewer, verified by Claude.
Correction recorded: in ordinary GearSwap Lua, `slot = empty` unequips, so a sandbox `Piece.empty` is D13's "Removes
gear". "Left empty" (an explicit omit) exists only in Nexus framework files, which D28 (R1) already holds back with
the other framework-only DT4 labels until B1–B4/B8. So on sandbox reads DT4 shows four labels: "Set here", "From
<set>", "Removes gear" (`empty`), "Not set" (absent); DT4's test of "Left empty" moves to the framework branch.
R6 (D32) "empty slot" means this `slot = empty` case. No behavior choice changes.
State: withdrawn as a question (factual correction)

#### R19 (O10): Analyzer controls the "Compare swaps" redesign would drop
Finding: O10, MEDIUM (INFORMATIONAL), confidence 9, `equipment_analyzer.py:33-47` `self.baseline = QComboBox()`
("Compare existing read-only set") and `self.unity = QComboBox()` ("Unity scenario · both selections"), laid out under
captions "Compare existing set" and "Unity scenario · both selections". Native fallback reviewer, verified by Claude.
Plan baseline: D5 renames the tab "Compare swaps"; D6/D7 define its sections and empty state; R4 (D30) lists four
intentional changes and doesn't mention these controls. R17 (D43) counts a Unity Refresh you verified, which needs the
Unity control.
Runtime evidence: today's analyzer compares the selected set against another existing set you pick, under a Unity
assumption you pick; the D5–D7 spec describes only staged-swap comparison.
Comparison grid:
| Choice | Current | A | B |
|---|---|---|---|
| R19 "Compare existing set" | exists; not in the redesign | kept as "Compare against: This set before swaps (default) / <another set>"; Now column = the chosen set, After = this set with staged swaps; added to R4's preserved list | removed; recorded as a fifth intentional change under R4, tests updated in the same commit |
| Unity control | exists; needed by D43 | kept unchanged (D43) | kept unchanged (D43) |
| Effort | — | human ~2h / CC ~10min plus tests | human ~1h / CC ~5min, tests updated |
Question D44:
D44 — Keep "Compare existing set" in the new Compare swaps tab?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O10.
ELI10: Today's analyzer lets you compare your set against another set you already have (say, Cure against your
Healing Magic set). The redesigned tab only describes comparing a set with its staged swaps, so that picker would
quietly disappear. The Unity picker stays either way, because D43 needs it.
Stakes if we pick wrong: a comparison you can make today vanishes without anyone deciding it should.
Recommendation: A because the code already exists, and "compare against another set" fits as the tab's baseline
choice with "before swaps" as the default.
Completeness: A=10/10, B=7/10
Pros / cons:
A) Keep as "Compare against" (recommended)
  ✅ Nothing you can do today is lost; the default stays "this set before swaps"
  ✅ Reuses the existing picker and comparison code
  ❌ One more control on the tab, and tests for the combined case (human ~2h / CC ~10min)
B) Remove it
  ✅ Simpler tab focused on staged swaps
  ✅ You can still compare by staging the other set's pieces
  ❌ Drops an existing comparison; becomes a fifth intentional change under D30
Net: a couple of hours keeps an existing comparison as the tab's baseline choice.
Header: Compare sets
Options:
A) Keep as "Compare against" (recommended)
The tab gets "Compare against: This set before swaps (default) / <another set>"; Now = the chosen set, After = this
set with staged swaps. Added to D30's preserved list. Unity picker unchanged. Human ~2h / CC ~10min plus tests.
B) Remove it
Drop the existing-set picker; record it as a fifth intentional change under D30 and update its tests in the same
commit. Unity picker unchanged. Human ~1h / CC ~5min.

State: approved
Actual answer: A 'Keep as "Compare against"' (owner, D44, 2026-11-08)
Accepted scope: the Compare swaps tab keeps the existing-set picker as "Compare against: This set before swaps
(default) / <another set>": the Now column is the chosen set, After is this set with its staged swaps. The Unity
picker stays unchanged (D43). R4's (D30) preserved list adds both controls. Tests: default compares against the set
before swaps; choosing another set changes the Now column only; existing baseline-picker tests keep passing.
History: O10 listed 2026-11-08 (previous window), no decision.

#### R20 (O11): Staged pieces filtered out of the analyzer's inventory (necessary work, no question)
Finding: O11, MEDIUM, confidence 9, `equipment_analyzer.py:176-178` `wanted_ids = {s['item_id'] for selection in
self.selections.values() for s in selection.slots if s['state'] == 'selected'}` / `self.inventory = tuple(row for row
in self.inventory if row['item_id'] in wanted_ids)`. Native fallback reviewer, verified by Claude.
Recorded as necessary implementation of approved D6/D21 (the tally evaluates the staged swaps) and D35 (owned slots
use your real copies): DT2 builds `wanted_ids` from the evaluated selections including staged pieces, so a
swapped-in owned piece is allocated from your inventory. Test: staging an owned piece not declared in either set
counts its stats, not "Distinct observed copy unavailable". No new approval needed.
State: recorded (common work under D6/D21/D35)

#### R21 (O12, first part): The update prompt and the "Discard staged swaps?" prompt
Finding: O12, MEDIUM (INFORMATIONAL), confidence 9, `main_window.py:276-277` `updater.launch_swap(script)` then
`self.close()`. Native fallback reviewer, verified by Claude.
Plan baseline: D11 closing the app with unsaved swaps asks "3 staged swaps on 2 sets aren't saved. Discard?" (DT5).
Runtime evidence: the swap script is launched before `close()`. With the D11 prompt in `closeEvent`, answering "No"
would cancel the close while the update script is already running to replace the exe.
Comparison grid:
| Choice | Current | A | B |
|---|---|---|---|
| R21 update vs staged swaps | update launches, then close (D11 prompt would come too late) | the update prompt adds "N staged swaps on M sets will be discarded." when any exist; on Yes the app closes without the D11 prompt | before downloading, show the D11 prompt; "No" cancels the update, "Discard" continues |
| R22 build.ps1 force stop | pending | pending | pending |
| Effort | — | human ~1h / CC ~10min plus a test | human ~1h / CC ~10min plus a test |
Question D45:
D45 — How should updating the app handle unsaved staged swaps?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O12 (first part).
ELI10: When you accept an update, the app starts the installer and then closes. With the new "Discard staged swaps?"
question on close, saying "No" would stop the app closing, but the installer would already be running. So the warning
must come before the update starts: either inside the update question, or as its own question first.
Stakes if we pick wrong: the updater fights a half-closed app, or you lose staged swaps without being asked.
Recommendation: A because one question that says everything is simplest and can't get out of order.
Note: options differ in kind, not coverage — no completeness score.
Pros / cons:
A) Say it in the update question (recommended)
  ✅ One dialog: "Update now? … 3 staged swaps on 2 sets will be discarded."
  ✅ No second prompt after you've said yes, so nothing runs out of order
  ❌ The warning is one more line in an already long update message
B) Ask about swaps first
  ✅ The same Discard question you see everywhere else, so it's consistent
  ✅ Saying No cancels the update cleanly
  ❌ Two dialogs in a row when you update with swaps staged
Net: both are safe; A is one dialog, B reuses the familiar question.
Header: Update + swaps
Options:
A) Say it in the update question (recommended)
When swaps are staged, the update question adds "N staged swaps on M sets will be discarded."; Yes updates and closes
without the D11 prompt. Human ~1h / CC ~10min plus a test.
B) Ask about swaps first
Before downloading, the D11 Discard question appears; No cancels the update, Discard continues to the update. Human
~1h / CC ~10min plus a test.

State: approved
Actual answer: A "Say it in the update question" (owner, D45, 2026-11-08)
Accepted scope: when swaps are staged, the update question adds "N staged swaps on M sets will be discarded."; on Yes
the app launches the update and closes without the D11 prompt (the close is marked as update-driven). With no staged
swaps the update question is unchanged. Tests: with staged swaps the update text names the counts and closing skips
the D11 prompt; without them the text is unchanged.
History: O12 listed 2026-11-08 (previous window), no decision. Split: build.ps1 is R22.

#### R22 (O12, second part): `build.ps1` force-stops the app on every app-code commit
Finding: O12, MEDIUM (INFORMATIONAL), confidence 9, `build.ps1:36` `$running | Stop-Process -Force`; the post-commit
hook runs `build.ps1` after commits touching `.py`/`.spec` (CLAUDE.md "Build"). Native fallback reviewer, verified by
Claude.
Plan baseline: D11 staged swaps live only while the app runs; saved drafts were deferred (decided, not reopened).
Runtime evidence: `build.ps1` is a developer tool; players never run it. In the VN-app worktree it restarts the owner's
test exe after every app-code commit, so swaps staged while testing are lost without a prompt.
Comparison grid:
| Choice | Current | A | B |
|---|---|---|---|
| R22 build stop | force stop, swaps lost silently | no change; recorded as a dev-only limit. Claude says before any app-code commit while the owner may be testing staged swaps | `build.ps1` first asks the app to close normally (D11 prompt), waits up to 60 s, then force-stops |
| R21 (D45) | approved | kept | kept |
| Effort | — | 0 (a note) | human ~1h / CC ~10min; manual check only |
Question D46:
D46 — Should a rebuild after a code commit ask before closing your test app?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O12 (second part).
ELI10: When I commit app code, a build script restarts the test app you run from VN-app, and it force-closes it, so
any swaps you'd staged are gone with no warning. Players never run this script. We can leave it and I'll warn you
before such commits, or make the script ask the app to close normally first.
Stakes if we pick wrong: you lose staged swaps mid-test when a build lands, or a background build sits waiting on a
dialog nobody is there to answer.
Recommendation: A because it only affects our test builds, and a polite close would make background builds wait on a
dialog; a heads-up from me before committing covers it.
Note: options differ in kind, not coverage — no completeness score.
Pros / cons:
A) Leave it, warn first (recommended)
  ✅ Builds stay fully automatic, never stuck behind a dialog
  ✅ Players are unaffected either way; only test builds restart
  ❌ Swaps staged while a build lands are still lost if you miss my heads-up
B) Close politely first
  ✅ You get the usual "Discard staged swaps?" question before a rebuild
  ✅ Force-stop still happens after 60 s, so builds can't hang forever
  ❌ Every background build can wait up to a minute when you're away
Net: automatic rebuilds versus a chance to keep swaps staged during a test build.
Header: Build restart
Options:
A) Leave it, warn first (recommended)
No script change; recorded as a dev-only limit. I'll tell you before committing app code while you might be testing
staged swaps.
B) Close politely first
build.ps1 asks the app to close normally (so the Discard question appears), waits up to 60 s, then force-stops.
Human ~1h / CC ~10min, checked by hand.

State: approved
Actual answer: A "Leave it, warn first" (owner, D46, 2026-11-08)
Accepted scope: no change to `build.ps1`. Recorded as a dev-only limit: a rebuild after an app-code commit restarts the
VN-app test exe and drops staged swaps. Claude says so before committing `.py`/`.spec` changes while the owner may be
testing staged swaps. No test.
History: split from O12 (2026-11-08).

#### R23 (O13): "Compare in Sets" when the guide's character or job differs from the Sets page
Finding: O13, MEDIUM (INFORMATIONAL), confidence 8, `guides.py:66-69` guide rows carry `name`, `status`, `slot`,
`requirement`, `detail` (no Lua set path); the Guides page has its own `job_combo` and `character_combo`
(`guides.py:57`). Native fallback reviewer, verified by Claude.
Plan baseline: D25 "Compare in Sets" opens Sets with that set and slot selected and the piece as a Preview; "When the
recommendation doesn't name a single set, the player picks one first." D11 changing character with staged swaps asks
first. R7 (D33) sessions keyed by Windower folder, character, job, sub, set path.
Correction recorded: guide rows never name a Lua set, so the set picker is the normal path, not an edge case (DT8's
"set picker when ambiguous" becomes "set picker"). The open choice is the context rule below.
Runtime evidence: the Sets page keeps its own character/job (pinned or following the game, `sets.py:685-691`).
Comparison grid:
| Choice | Current | A | B |
|---|---|---|---|
| R23 context mismatch | unspecified | "Compare in Sets" switches the Sets page to the guide's character and job (pinned), asks for the set (that job's sets, slot preselected), then shows the Preview. No GearSwap file for that character/job: "No GearSwap file for <character> <job>" and Guides stays open. Guide with no character chosen: uses the Sets page's character. Character change with staged swaps: D11 prompt first | "Compare in Sets" is enabled only when the guide's character and job match the Sets page; otherwise disabled with "Switch Sets to <character> <job> first" |
| Effort | — | human ~3h / CC ~15min plus tests | human ~1h / CC ~10min plus a test |
Question D47:
D47 — What should "Compare in Sets" do when the guide is for a different character or job?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O13.
ELI10: From a gear guide you'll be able to press "Compare in Sets" to try a recommended piece in one of your sets.
The guide and the Sets page each remember their own character and job, so they can disagree (guide on WHM, Sets on
RDM). Either the button switches Sets to match the guide, or it only works when they already match.
Stakes if we pick wrong: the piece lands in the wrong job's set, or the button is greyed out most of the time and you
have to switch pages by hand.
Recommendation: A because the guide already says which character and job you mean; switching for you is one click
instead of three, and staged swaps are still protected by the Discard question.
Completeness: A=10/10, B=7/10
Pros / cons:
A) Switch Sets to match (recommended)
  ✅ One click takes you from the guide to the right character, job and slot
  ✅ Clear message when that character has no GearSwap file for the job
  ❌ More paths to build and test (human ~3h / CC ~15min)
B) Only when they match
  ✅ Simple and predictable: Sets never changes context on its own
  ✅ Less code
  ❌ The button is often disabled, and you switch the Sets page by hand first
Net: a few hours makes the guide button work from any guide.
Header: Guide context
Options:
A) Switch Sets to match (recommended)
The button pins Sets to the guide's character and job, asks which set (slot preselected), then shows the Preview.
No file for that job: a message and Guides stays open. No guide character: uses Sets' character. Staged swaps on a
character change: the D11 question first. Human ~3h / CC ~15min plus tests.
B) Only when they match
The button works only when Guides and Sets show the same character and job; otherwise it's disabled with "Switch Sets
to <character> <job> first". Human ~1h / CC ~10min plus a test.

State: approved
Actual answer: A "Switch Sets to match" (owner, D47, 2026-11-08)
Accepted scope: "Compare in Sets" pins the Sets page to the guide's character and job, asks for the set (that job's
sets, the guide row's slot preselected), then opens it with the piece as a Preview (D25). No GearSwap file for that
character/job: "No GearSwap file for <character> <job>" and Guides stays open. A guide with no character chosen uses
the Sets page's character. A character change with staged swaps shows the D11 question first; cancelling it leaves
both pages as they were. DT8's "set picker when ambiguous" becomes "set picker". Tests: guide on another job switches
Sets and preselects the slot; missing file shows the message; staged swaps on another character prompt first.
History: O13 listed 2026-11-08 (previous window), no decision.

#### R24 (O14): What an unknown server blocks
Finding: O14, LOW (INFORMATIONAL), confidence 8, DT3 "Verify: … server-unknown disables Review with 'Refresh inventory
in game'"; `swap_session.py:27-35` `CopyRef` carries `server`. Native fallback reviewer, verified by Claude.
Plan baseline: DT3 disables "Review changes…" when the server is unknown. A3 tags inventory by server.
Runtime evidence: a pinned copy needs a known server (`CopyRef.server`); planned swaps and the copy text don't. R15
(D41) uses owned copies only to decide whether to add `bag=`.
Comparison grid:
| Choice | Current | A | B |
|---|---|---|---|
| R24 server unknown | DT3: Review disabled | blocks pinning owned copies and "Apply to <file>" only; planned staging, the tally and "Copy full set"/"Copy changes" still work; the review notes "Server unknown: owned copies can't be checked, so no bag is added" | keep DT3: Review disabled until the server is known |
| Effort | — | human ~1h / CC ~10min plus tests | 0 |
Question D48:
D48 — When the server is unknown, should copying changes still work?
Project/branch/task: Vana'diel Nexus, `next/app`, eng check of the swap UI, finding O14.
ELI10: The app needs to know which server you're on to trust its inventory snapshot. Without it, it can't confirm
which copies you own, so it can't pin an owned copy or write to your file. But copying text for you to paste doesn't
depend on that, and neither do planned swaps.
Stakes if we pick wrong: you can't copy anything until you log in and refresh, or an unchecked copy gets written.
Recommendation: A because only the steps that rely on your owned copies need the server; copying text you paste
yourself is still safe.
Completeness: A=9/10, B=6/10
Pros / cons:
A) Block only owned-copy steps (recommended)
  ✅ You can still plan, compare and copy changes before the game is running
  ✅ Apply and owned-copy pinning stay safely blocked until the server is known
  ❌ Copied text can't get the R15/D41 bag fix while the server is unknown
B) Block the whole review
  ✅ Simplest: one rule, nothing happens until the server is known
  ✅ Copied text always gets the bag check
  ❌ Nothing can be copied until you're in game and refresh inventory
Net: a small change lets you keep working offline; the cost is no automatic bag fix until the server is known.
Header: Unknown server
Options:
A) Block only owned-copy steps (recommended)
Unknown server blocks pinning owned copies and Apply; planned staging, the tally and both copy buttons still work,
and the review says no bag could be added. Human ~1h / CC ~10min plus tests.
B) Block the whole review
Keep DT3: "Review changes…" is disabled with "Refresh inventory in game" until the server is known. No extra work.

State: approved
Actual answer: A "Block only owned-copy steps" (owner, D48, 2026-11-08)
Accepted scope: an unknown server blocks pinning owned copies and "Apply to <file>" only. Planned staging, the tally
and both copy buttons ("Copy full set", "Copy changes", per-change "Copy") still work; the review notes "Server
unknown: owned copies can't be checked, so no bag is added" (R15 skipped). DT3's verify line changes from "disables
Review" to "disables Apply and owned staging". Tests: with server unknown, planned staging and Copy work, Apply and
owned staging are disabled with "Refresh inventory in game", and the review shows the bag note.
History: O14 listed 2026-11-08 (previous window), no decision.

#### R25 (O15): DT estimates after these decisions (task-list update, no question)
O15 is handled in the updated Implementation Tasks below: DT1/DT3 grow for the copy builder (D31, D32, D40, D41), and
new tasks cover the evaluator changes (D35, D36, D37), rebaseline (D38, D39), sessions (D33, D34) and the update
prompt (D45).
State: recorded (handled in the task list)

#### Test review (eng check, 2026-11-08)
Framework: pytest + pytest-qt (CLAUDE.md "Test"). Existing tests read: `tests/core/test_set_manager.py:264-551`,
`tests/core/test_swap_session.py:44-216`, `tests/core/test_equipment_effects.py:54-285`,
`tests/ui/test_equipment_analyzer.py:56-130`, `tests/ui/test_sets_page.py:397-832`; no test covers the updater close
path (`tests/ui/test_smoke.py` covers addon updates only). Approved regression contract carried forward: R4 (D30),
extended by D44 (baseline and Unity pickers preserved) and D36 (guide previews unchanged).

```
CODE PATHS                                                    USER FLOWS
[+] core/set_manager.py                                       [+] Copy path
  ├── fix_plan / slot_fix_plan / fix_snippet / find_line        ├── [GAP] [→E2E] stage 2 swaps → Copy full set → paste into tmp
  │   └── [★★★ TESTED] test_set_manager.py:264-551 (D30 bytes)  │         Lua → re-read clears both (D23/D39/D40)
  ├── swap_copy_plan (D31)                                      ├── [GAP] per-change Copy → paste one → other stays staged
  │   ├── [GAP] set-here slot → replace that set's line         └── [GAP] code-built set → full set off, Copy changes works
  │   ├── [GAP] inherited → add-line override in selected set [+] Sessions
  │   ├── [GAP] base toggle → base line, descendants listed     ├── [GAP] stage → switch sub job → back restores (D33)
  │   └── [GAP] shared table never edited (Ring 1 only)         ├── [GAP] half-saved file → set missing → fixed → swaps
  ├── [GAP] not-set / empty-here / empty-inherited (D32)        │         return; Discard removes (D34)
  ├── [GAP] bag= when unique / warn N copies / single (D41)     └── [GAP] update with swaps staged → one prompt (D45)
  ├── [GAP] full-set patch keeps comment; code-built off;     [+] Context
  │         base-set change listed outside (D40)                ├── [GAP] server unknown → copy on, Apply/owned off (D48)
  └── [GAP] overlap split on (set, slot) keys (D29)             ├── [GAP] guide on other job → Sets switches, slot
[+] core/swap_session.py                                        │         preselected; missing file message (D47)
  ├── stage/unstage/undo/pins/revalidate/rebase                 └── Manual (owner, in game): pasted swap equips the
  │   └── [★★★ TESTED] test_swap_session.py:44-216                  intended copy
  ├── [GAP] rebaseline keeps undo, drops satisfied, no raise
  │         on unstaged slot, undo never re-stages (D38)
  └── [GAP] satisfied: augments/bag as written; rank/path
            ignored; planned by item ID (D39)
[+] core/equipment_effects.py evaluate
  ├── owned/planning, Inyanga, Unity, legality block
  │   └── [★★★ TESTED] test_equipment_effects.py:54-285
  ├── [GAP] planned_slots: owned keeps augments, planned base
  │         stats, planned augments unknown (D35)
  ├── [GAP] opt-in legality scope: main/sub not counted, rest
  │         counts; duplicate Rare blocks; guides unchanged (D36)
  └── [GAP] Unity row label (extend :129) (D43)
[+] ui/equipment_analyzer.py
  ├── baseline picker, Unity, snapshot loss
  │   └── [★★ TESTED] test_equipment_analyzer.py:56-130
  ├── [GAP] staged owned piece allocated (R20)
  ├── [GAP] dual wield: NIN/DNC auto, checkbox otherwise (D37)
  ├── [GAP] Whole set row lists swaps (D42)
  └── [GAP] Compare against default/other (extend :56) (D44)
[+] ui/pages/sets.py
  ├── copy slot/table, replacements, focus refresh
  │   └── [★★★ TESTED] test_sets_page.py:397-832
  ├── [GAP] session dict key (D33); missing-set state (D34)
  ├── [GAP] unknown server blocks owned staging + Apply (D48)
  └── [GAP] DT1/DT3/DT4/DT7 widgets (verify lines in tasks)
[+] ui/main_window.py
  └── [GAP] update prompt names staged swaps, no 2nd prompt (D45)
[+] ui/pages/guides.py
  └── [GAP] Compare in Sets context switch (D47)

COVERAGE: 6/33 paths tested (18%)  |  Code paths: 6/26  |  User flows: 0/7 (1 manual)
QUALITY: ★★★:5 ★★:1 ★:0  |  GAPS: 26 (1 E2E-style pytest-qt flow; 0 eval)
Legend: ★★★ behavior + edge + error  |  ★★ happy path  |  [→E2E] = integration test (pytest-qt, tmp Lua file)
```

All 26 gaps are new behavior approved in D31–D48 (or R20); each one's test is in its accepted scope and in the task
list below, so no further test decision is needed. No LLM/prompt changes, so no eval scope. Tests to retire: none
(`test_rebase_*` stays; apply-only `rebase` is unchanged). Test plan artifact:
`%USERPROFILE%\.gstack\projects\Grimdarts-VanadielNexus\the owner-next-app-eng-review-test-plan-20261108-153550.md`.

#### Performance review (eng check)
No issues. `rebaseline` runs per re-read for one set's session (≤16 swaps). The full-set copy patches one set's text
in memory. Staged item IDs add at most 16 IDs to the analyzer's inventory filter (R20 keeps it bounded). The bag check
(D41) scans owned copies of one item. Evaluation stays behind the existing evaluation cache (`equipment_effects.py:385`).

#### Failure modes (eng check)
| Path | Realistic failure | Test / handling | User sees |
|---|---|---|---|
| swap_copy_plan | place not verified (odd path, code-built set) | test; "Location ambiguous: search…" today; full set off with reason | clear message |
| full-set copy | patch shifts offsets with CRLF/BOM | test with CRLF + inline comment | n/a if tested |
| rebaseline | half-saved file fails to read | D34 keeps swaps, test | "<set> isn't in your Lua now" |
| satisfied rule | different augment pasted | D39 test: doesn't clear | swap stays staged |
| evaluate planned | planned augment counted as real | D35 test: unknown | "?" row |
| update | close cancelled after updater launched | D45 test | one prompt |
| guide entry | no file for that job | D47 test | message, Guides stays |
Critical gaps (no test, no handling, silent): 0. Today's silent return for empty/unset slots (`sets.py:1287-1288`)
is closed on the swap path by D32.

Approval readiness: PASS (2026-11-08). Checked: R5/D31, R6/D32, R7/D33, R8/D34, R9/D35, R10/D36, R11/D37, R12/D38,
R13/D39, R14/D40, R15/D41, R16/D42, R17/D43, R19/D44, R21/D45, R22/D46, R23/D47, R24/D48 (each "Actual answer"
above); R1/D28, R3/D29, R4/D30 carried; R18, R20, R25 recorded without a question (factual correction, common work
under D6/D21/D35, task-list update). Pending: none.

## Design Review Implementation Tasks

From the 2026-11-08 design review (decisions D3–D25 in the B5–B7 design spec), updated by the eng check (D31–D48,
O15). Effort assumes features ~30x, tests ~50x. Build order (test first, one commit per task or fix): DT11 → DT12 →
DT6 → DT5 → DT2 → DT1 → DT4 → DT3 → DT7 → DT8 → DT9 → DT10. The "Apply to <file>" branch and framework-only labels
still wait for B1–B4/B8 (D28).

- [x] **DT11 (P1, human: ~1.5d / CC: ~1h)** — copy builder — `set_manager.swap_copy_plan`: one target per staged swap keyed (set, slot); override line (D24 default) or base line with descendants; not-set/empty slots; `bag=` when it makes the owned match unique, else "may equip another copy (N)"; D29 overlap split on the new keys; full-set patch of a literal set's own text
  - Surfaced by: O1/D31, O2/D32, O7/D41, R3/D29, D40
  - Files: `vanadiel_nexus/core/set_manager.py`, `tests/core/test_set_manager.py`
  - Verify: pytest: Ring 1 swap via shared table changes only Ring 1 of the selected set; inherited → add line; three empty/not-set cases; bag cases; full set keeps an inline comment, code-built set refused; existing `fix_plan` tests unchanged (D30)
- [x] **DT12 (P1, human: ~1d / CC: ~45min)** — evaluator — `evaluate` takes planned slots (owned keep real augments, planned base stats, planned augments unknown); opt-in slot-scoped legality (duplicate Rare still blocks; guides unchanged); Unity row label
  - Surfaced by: O4/D35, O5/D36, O8/D43
  - Files: `vanadiel_nexus/core/equipment_effects.py`, `tests/core/test_equipment_effects.py`
  - Verify: pytest: mixed loadout; two one-handed weapons without context count every other slot; guide preview results unchanged
- [x] **DT1 (P1, human: ~1d / CC: ~50min; first part `777590e`, Planning mode (D9) and the D24 base-set toggle 2026-11-11)** — slot panel — candidates, Preview vs "Swap in"/"Replace staged swap", side-by-side "In the set now | Swapping in", no-candidate message, inherited-slot target toggle, "Remove swap"; owned staging off while the server is unknown
  - Surfaced by: D4, D9, D12, D17, D22, D24 (and A2); O14/D48
  - Files: `vanadiel_nexus/ui/pages/sets.py`, `tests/ui/test_sets_page.py`
  - Verify: pytest-qt: selecting a candidate leaves the tally unchanged; Swap in stages; greyed "Used in Ring 1"; server unknown allows planned staging only
- [x] **DT2 (P1, human: ~1.5d / CC: ~1h15min; `62fa6f1`)** — Compare swaps tab — three-section tally, how-to + set totals when empty, dimmed loading, sign-only changes, swap chips with ✕, expandable per-swap rows with a "Whole set" source; staged item IDs in the inventory filter; dual wield from NIN/DNC or "I can dual wield"; "Compare against" picker; Unity picker kept
  - Surfaced by: D5, D6, D7, D10, D14, D21, D22; O8/D42, O11/R20, O5/D37, O10/D44, D43
  - Files: `vanadiel_nexus/ui/equipment_analyzer.py`, `tests/ui/test_equipment_analyzer.py`
  - Verify: pytest-qt with fictional gear: "?" for unknown, conditional rows never in totals, chip ✕ removes one swap; staged owned piece counted; RDM/NIN weapons counted; whole-set row; Compare against default and other set
- [x] **DT3 (P1, human: ~2d / CC: ~1h30min; done 2026-11-11, "Apply to <file>" waits for B1–B4)** — footer + review — fixed footer (idle line, count, summary, Undo, "Review changes…"), review listing changes/affected sets/exclusions, "Apply to <file>" vs "Copy full set" (primary when available) / per-change "Copy" / "Copy changes" fallback, base-set changes listed separately, "may equip another copy" and server-unknown bag notes, disabled reasons, success line naming the copy used, copy paste-guide
  - Surfaced by: D3, D8, D15, D18, D20, D23; D40, O7/D41, O14/D48
  - Files: `vanadiel_nexus/ui/pages/sets.py` (new footer/review widgets), tests
  - Verify: pytest-qt: one primary button on the page; full set copies one patched block; per-change Copy copies one snippet; server unknown disables Apply and owned staging (not Copy) with "Refresh inventory in game"
- [x] **DT4 (P1, human: ~4h / CC: ~20min; done 2026-11-11, "Left empty" waits for framework reads)** — slot cards — origin line in player words, staged/planned/problem channels; sandbox reads show four labels ("Set here", "From <set>", "Removes gear", "Not set"); "Left empty" on framework reads only
  - Surfaced by: D13, D8; O9/R18
  - Files: `vanadiel_nexus/ui/pages/sets.py` (grid cards), `tests/ui/test_sets_page.py`
  - Verify: pytest-qt: each of the four sandbox labels; staged card shows "Staged" and the struck-through baseline
- [x] **DT5 (P1, human: ~1d / CC: ~45min)** — sessions — plain dict keyed (Windower folder, character, job, sub job, set path), cyan tree dot, missing-set state with Discard, discard prompt on character change and app close; update question names staged swaps and skips the second prompt
  - Surfaced by: D11, D27; O3/D33, O3/D34, O12/D45
  - Files: `vanadiel_nexus/ui/pages/sets.py`, `vanadiel_nexus/ui/main_window.py`, tests
  - Verify: pytest-qt: swaps survive switching sets; switching sub job shows separate swaps; a re-read without the set keeps them and disables Copy; closing with staged swaps prompts; update text names the counts
- [x] **DT6 (P1, human: ~4h / CC: ~25min)** — swap session — `rebaseline(new_baseline, snapshot_time, inventory)` on every re-read: drops swaps satisfied by what the copy wrote (augments/bag; rank/path ignored; planned by item ID), keeps the rest with Undo; apply-only `rebase` unchanged
  - Surfaced by: D23; O6/D38, O6/D39
  - Files: `vanadiel_nexus/core/swap_session.py`, `tests/core/test_swap_session.py`
  - Verify: pytest: pasted change clears its swap, others stay with Undo; different augment doesn't clear; Undo never re-stages a dropped swap
- [x] **DT7 (P2, human: ~4h / CC: ~20min; done 2026-11-11)** — keyboard + text — arrow/Enter/Up-Down/Ctrl+Z/Esc paths, focus distinct from selected/staged, 12px floor under text scaling
  - Surfaced by: D19
  - Files: `vanadiel_nexus/ui/pages/sets.py`, `vanadiel_nexus/ui/theme.py`, tests
  - Verify: pytest-qt key-driven swap; label sizes at 90% scale are 12px
- [x] **DT8 (P2, human: ~3h / CC: ~20min; done 2026-11-11)** — Guide entry — "Compare in Sets" pins Sets to the guide's character and job, set picker (slot preselected), opens with a Preview, "No GearSwap file for <character> <job>", D11 prompt on character change, "← Back to Guide upgrades"
  - Surfaced by: D25; O13/D47
  - Files: `vanadiel_nexus/ui/pages/guides.py`, `vanadiel_nexus/ui/pages/sets.py`, tests
  - Verify: pytest-qt: nothing staged on arrival; guide on another job switches Sets; missing file shows the message
- [x] **DT9 (P2, human: ~30min / CC: ~5min; done 2026-11-11)** — DESIGN.md — add "Action footer", "Staged / planned states", "Stat changes" (with the "Whole set" row and the copy buttons)
  - Surfaced by: D16; D40, D42
  - Files: `DESIGN.md`
  - Verify: read-back in the B6 commit
- [x] **DT10 (P1, human: ~1h / CC: ~10min; done 2026-11-11, one open item)** — visual check — screenshots at 900×600 and default size, 100% and 130% text scale
  - Result (owner's BLU file, offscreen with the Windows fonts loaded): footer visible in all four; the panel slides over
    at both sizes (1280×800 is narrow too with the sidebar open). Fixed: the slid-over panel covered the footer
    (Undo, Review changes…); tree and panel widths now grow with the text scale (names and panel lines were cut at
    130%); "Review changes…" was sized from the regular font and cut at 130%; slot cards had no font fallback.
  - Open: 900×600 at 130% is still too tight. The tree shortens set names ("Idl…ard") and the footer runs a few px
    past the edge. Needs a design choice (e.g. a narrower tree mode or shorter footer words), not a width tweak.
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

## Eng Check Completion Summary (design tasks DT1–DT12, 2026-11-08)

- Step 0: Scope Challenge — scope accepted as-is (D27 smaller arrangement; no feature cut)
- Reality rows: premises checked against code; O1–O15 each verified by Claude (0 false, O9 corrected, O2/R2 earlier)
- Architecture Review: 2 issues found (R1 build order, R3 overlapping copy targets)
- Code Quality Review: 0 issues found (R2 withdrawn as a factual correction)
- Test Review: diagram produced, 26 gaps identified (all new approved behavior; tests in each accepted scope); R4
  regression contract carried and extended (D44, D36)
- Performance Review: 0 issues found
- NOT in scope: unchanged (section 9); the Apply branch and framework-only labels still wait for B1–B4/B8 (D28); Nova's
  layered-set export is Nova's work (slice 1 review)
- What already exists: written (section 1; reuse of `_replacement`/`fix_snippet`/`find_line`, `SwapSession`,
  `evaluate`, the analyzer's pickers)
- TODOS.md updates: 0 items proposed (repo has no TODOS.md; deferrals live in section 9)
- Failure modes: 0 critical gaps flagged
- Unresolved decisions: 0 in this review
- Outside voice: codex, unavailable (output failed the marker check); native Claude fallback completed, 15 findings,
  all decided (D31–D48, with R18/R20/R25 recorded without a question)
- Parallelization: 3 core lanes possible (DT11 `core/set_manager`, DT12 `core/equipment_effects`, DT6
  `core/swap_session`), then UI tasks sequential (all share `ui/pages/sets.py`); building sequentially in one window
- Lake Score: 17/17 (every completeness-scored answer picked the 10/10 or highest option; D45, D46 scored by kind)
- The owner's addition: D40 two copy buttons ("Copy full set" and per-change "Copy"), raised with the D38 answer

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
| Outside Review | codex via `/plan-eng-review` (×2); codex design voice via `/plan-design-review` | Independent 2nd opinion | 3 | eng 1: completed; design: unavailable; eng 2 (design tasks): unavailable (marker check failed) | eng 1: 6 findings, all accepted; design: 9 findings used as input only; eng 2: native fallback 15 findings, all decided |
| Eng Review | `/plan-eng-review` | Architecture & tests (required) | 2 | issues_open (all mapped to tasks) | 28 issues, 0 critical gaps (this run: 2 architecture, 26 test gaps) |
| Design Review | `/plan-design-review` | UI/UX gaps | 1 | clean | score: 2/10 → 8/10, 23 decisions |
| DX Review | `/plan-devex-review` | Developer experience gaps | 0 | — | — |

- **OUTSIDE COVERAGE:** eng phase 1 (plan, `b03f845`): codex (openai, gpt-6-astra), completed, 6 findings, all accepted under D1. Design phase: codex unavailable (no readable severity tags); native Claude subagent completed (9 findings). Eng phase 2 (design tasks DT1–DT10, `a12ec18`): codex ran but its output failed the marker check, so outside coverage is unavailable; the native Claude fallback completed (15 findings O1–O15, decided as D31–D48; a native fallback does not count as outside coverage).
- **CROSS-MODEL:** design phase only (see Design Review Completion Summary); eng phase 2 has no completed external review to compare.
- **VERDICT:** Design review CLEAR (8/10). Eng review: every finding decided and mapped to tasks DT1–DT12 (issues_open = mapped work, 0 unresolved, 0 critical gaps); ready to implement, starting with DT11 test first.

NO UNRESOLVED DECISIONS

