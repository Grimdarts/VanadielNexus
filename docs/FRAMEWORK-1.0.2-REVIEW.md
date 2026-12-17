**Verdict: accept with notes.** No blocker found in framework 1.0.2 for the owner and Claude to resume Slice 1 at S1.1. Removing load-time level validation and accepting a shared name when one resource ID satisfies both slot and job are appropriate for this runtime. Offline review does not establish live acceptance. Phase 2 remains gated on the separate Slice 1 result.

# Framework 1.0.2 review — Nova, 2026-11-18

Review target: `VN-app`, branch `next/app`, commit `bb4362f72db52175a10852acd0584f21f59c2f7e`, read at HEAD `e429f794aedc762765caff223ea00da331825b32`. Contract reference: approved v1.1 at `e429f79`. Paths and line numbers below are relative to **VN-app** unless marked otherwise. The report is saved in **VN-gearswap**; its older runtime at `1581eae` is not the 1.0.2 source under review.

Read-only scope: examined the eligibility/bootstrap change, manifest trust, runtime routes and resolver, new tests, installed GearSwap selection code, write-path notes and contract §§4/5. No app code, installed files, build, install, reload or live actions changed. VN-app already had a local change in `docs/NEXT-CYCLE-STATUS.md`; it was left alone. Independently hashed all seven installed `GearSwap/data/PlayerSystem` files against all seven app payload files: seven matches, zero differences, no extra installed files.

## Findings, ordered for the Slice 1 check

### 1. Medium — committed tests miss the shared-name fallback branch; implementation passed independent probes

Evidence: `gearswap/tests/test_framework_runtime.py:418`, `:426`, `:436`; `gearswap/PlayerSystem/core/eligibility.lua:50`–`:56`.

The positive shared-name test appends duplicates of `Swiftspell Hood`, whose original fixture row already permits RDM/head. It therefore succeeds at the first candidate and does not exercise the loop that accepts a later eligible ID. The negative test verifies that two wrong-job candidates fail. The low-level test verifies readiness only, with `equip` replaced by a recorder (`test_framework_runtime.py:47`); it does not test GearSwap's level filter or low-level callbacks.

Add permanent packaged tests for: first candidate wrong job/later candidate valid; first candidate wrong slot/later valid; all candidates wrong slot; and a split match where one ID has the right slot and another has the right job but neither has both. Also preserve bag validation after fallback and cover alternate/log-name indexing and processed resource Sets. Extend the low-level test through precast, conditional midcast and aftercast restore. These are test recommendations, not a demonstrated runtime defect or a reason to stop S1.1.

Independent scratch tests exercised those branches, numeric masks and processed Sets, log-name collision, bag acceptance/refusal after fallback, and low-level callback/layer/restore behavior. All passed. Two additional tests ran the installed GearSwap `unpack_equip_list` against fictional inventory and confirmed its actual level-selection behavior. Nothing was added to the repository test suite.

### 2. Low — correct level-check removal; narrow the explanation of what GearSwap skips

Evidence: `gearswap/PlayerSystem/core/eligibility.lua:1`–`:5`; `core/bootstrap.lua:41`–`:79`, `:106`–`:115`; `core/managed_data.lua:388`–`:391`. Installed source: `%USERPROFILE%/Games/Windower4/addons/GearSwap/equip_processing.lua:36`–`:46`, `:138`–`:140`, `:196`–`:201`.

Dropping the check is safe for the framework's own current operations:

- Preparation parses, resolves and validates job/slot eligibility; it neither equips nor derives routes or item effects from the player's level.
- Action paths merge resolved equipment into one transient descriptor map, later paths winning per slot. Every nonempty result goes through `env.equip` at bootstrap line 74. The framework never sends its own equipment packets or bypasses GearSwap's item selection.
- Aftercast and status restore use that same function. Restore means requesting configured status gear, not restoring a saved physical-equipment snapshot. No load-time level assumption is needed.

The comment and write-path explanation should not promise that every piece above the **synced `main_job_level`** is skipped. This GearSwap build checks `player.jobs[res.jobs[player.main_job_id].ens]`, not `player.main_job_level`. With a stored RDM level of 99 and `main_job_level=30`, a level-99 fictional item was selected by the actual installed selection function. With stored RDM level 30 it was skipped and an unrelated level-1 body item still selected. That supports delegating to native behavior, while qualifying the rationale. These were offline source probes, not observations of level sync in game.

There is no automatic fallback to an earlier layer when GearSwap cannot equip the later layer's piece. The merged map contains the later choice, and GearSwap handles that request. This is the existing layering model, not a new promise that all intended slots will change. `ps status` reports selected paths, not confirmed physical equipment.

### 3. Informational — shared-name acceptance is sound resource validation, not exact-copy selection

Evidence: `gearswap/PlayerSystem/core/eligibility.lua:12`–`:26`, `:36`–`:61`; installed `equip_processing.lua:60`–`:63`, `:121`–`:169`; contract `docs/GEARSWAP-FRAMEWORK-CONTRACT.md:215`–`:229` (owned-copy rules).

The implementation tests slot and job on the **same resource row** before accepting it. It cannot combine one ID's slot with another ID's job to invent eligibility. If no row satisfies both, it refuses. Bag metadata remains checked after a fallback succeeds. A name used as both short and log name for one row does not create an extra distinct candidate.

Acceptance cannot make an intrinsically wrong-job or wrong-slot copy selectable through the framework. GearSwap selects actual inventory IDs and checks wearability and the actual ID's slot list. However, a bare shared name does not choose the intended relic/mythic/empyrean stage, highest stage, augment copy or bag. Several eligible matching copies can still select according to GearSwap's existing traversal or retain a matching currently equipped copy. Acceptance can also occur when the only resource ID that fits is unowned, or is outside a requested bag. Resource validation intentionally does not establish ownership or exact-copy eligibility; the descriptor must be satisfiable by actual inventory for a swap to happen.

Keep the app's §5 owned-copy gate unchanged: if a descriptor cannot distinguish the desired owned copy, offer copy-and-paste rather than claiming a precise direct write. Do not reuse this existential resource check as proof of exact-copy safety. Even native selection has its own limitations: its nonwearable-item branch at `equip_processing.lua:196`–`:201` can clear a same-name request before a later inventory copy is considered. The framework's acceptance is therefore not a guarantee that some owned matching ID will equip in every inventory order. This is delegated stock behavior, not a new framework selection algorithm.

When all candidates fail, the returned reason belongs to the first row visited by `pairs`; with mixed failure causes, do not promise a stable representative diagnostic across differently ordered resource tables. The refusal result itself is correct.

### 4. Medium follow-up, not a 1.0.2/Slice 1 blocker — §4/§5 matches the 11-12 findings, but is not implemented by this patch

Evidence: contract `docs/GEARSWAP-FRAMEWORK-CONTRACT.md:169`–`:197`, `:280`–`:286`; implementation `gearswap/PlayerSystem/core/windows_profile_files.lua:9`–`:12`, `:26`–`:42`; `core/bootstrap.lua:41`–`:52`.

**Yes, approved v1.1 matches the 2026-11-12 findings.** It correctly distinguishes Lua's generic EACCES/errno **13** from native Win32 sharing/lock errors **32/33**. It does not claim Lua can identify the underlying Windows cause. It preserves the file, operation, code and message; makes 13 retry-eligible without confusing missing/invalid inputs; discards failed buffers; and uses one bounded monotonic preparation deadline with later-callback retries.

It also correctly states that a plain Lua read handle permits the app's held writer and concurrent in-place modification. Startup/reload takes two fresh complete read passes, then prepares from the matching second-pass buffers; live refresh checks the digest of the exact candidate buffers. The stated limitation is essential: a writer paused with the same partial bytes across both passes can evade the comparison. §5 retains native writer protections and confines native 32/33 retry to actual writer-side contention.

Those are follow-up requirements, not capabilities supplied by 1.0.2. The current reader still uses `os.time`, performs one read pass, drops structured I/O codes and uses `handle:read(limit+1) or ''`. The startup bootstrap prepares synchronously without the new retry state. The contract is aligned; implementation is deferred. Before Phase 2/live refresh, implement and test that full requirement set rather than treating the new eligibility tests as I/O coverage.

The 11-12 file-sharing and clock experiments were not rerun here. I checked their original session evidence and rehashed today's installed LuaCore.dll: `9557186CB6E49414EEA71B25A936D02D01CBDA8832BCDC43333B9527122CB13B`, matching the original probe record. This review does not add a new live clock or sharing test.

### 5. Low — leave the staged validator and its tests unchanged as historical prototype evidence

Evidence: `staging/gearswap/PlayerSystem/core/eligibility.lua:5`, `:29`, `:36`; `tests/core/test_gearswap_lifecycle.py:224`–`:257`; `staging/gearswap/README.md:3`–`:16`. The requested shorthand `staging/gearswap/core/eligibility.lua` actually lives below `PlayerSystem/` in both worktrees.

**Decision: leave them as they are.** The staged T3/T4 SMN proof is explicitly inactive and unbundled. Its five-argument validator and tests accurately record that prototype's old policy. Changing only its ambiguous-name test would falsify the prototype's behavior; changing its implementation creates an unrelated migration and expands this read-only review. The packaged reader/installer use `gearswap/PlayerSystem`, not this staged tree. This review and the refreshed lane status explicitly distinguish the two policies. If the prototype is revived, update implementation, host calls, level tests and name tests together before promoting it. No staged files were changed or deleted.

## Open design questions — nonblocking

**Lifecycle: change later, in a focused follow-up.** `gearswap/PlayerSystem/core/lifecycle.lua:23`–`:46` destroys the candidate and releases observers after any callback error or temporarily incomplete identity. Keep immediate invalidation for a definite character/server/main-job mismatch and for unload/logout/job changes. For a temporarily missing identity, suspend all equips/commands and revalidate on later callbacks within a bound; never continue against an unknown identity. Distinguish that from a callback exception. A callback error should be reported and should clear or repair action tracking; continue only when session invariants are known intact, otherwise fail explicitly. Blindly copying stock “print and continue” could strand `candidate.in_action=true` or resume partly mutated state. Add zoning/identity-loss/recovery and callback-error-during-action tests. Keep current behavior for the Slice 1 check; if it trips, capture the diagnostic and stop that check for investigation.

**Bases-only sets: yes, the reader can return an insertion target.** `gearswap/PlayerSystem/core/managed_data.lua:707`–`:712`, `:736` currently exports only an existing slots-table target; `vanadiel_nexus/core/framework_edit.py:292`–`:295` deliberately refuses its absence. Export a distinct definition-table insertion target with original-byte AST spans, plus explicit absence of a local `slots` field. The app can then insert one field, `slots = { slot = value }`, preserving `bases` and unrelated bytes, rather than pretending a slots table already exists. Re-read/revalidate the target and resolve the complete patched profile through the normal preview/write/readback transaction. Cover inline/multiline definitions, comments, separator styles, CRLF/BOM/UTF-8 offsets and inherited-descendant impact. Contract §5's current span table at lines 247–248 specifically names an **existing** slots table; explicitly extend that wording and the §7 DTO before shipping this addition. It is not implemented in this review.

## Verification and limits

Native Windows source tests, Python `%USERPROFILE%/AppData/Local/Python/pythoncore-3.14-64/python.exe`, LuaJIT through `lupa.luajit21`. Separate root: `%USERPROFILE%/AppData/Local/Temp/nova-fw102-review-20261118-01`. `TEMP`/`TMP` pointed at its `temp` child, `VN_DATA_DIR` at `data`, bytecode/cacheprovider disabled. Pytest faulthandler was disabled for the known Windows LuaJIT tracing issue.

| Run | Result |
|---|---|
| Packaged framework tests plus staged lifecycle and app install/edit/writer regressions | **171 passed, 0 failed, 0 skipped**, 4.87 s |
| Additional scratch probes in `test_review_probes.py` | **12 passed, 0 failed, 0 skipped**, 0.76 s |
| Installed payload comparison | **7 files match, 0 differing/missing, 0 extra** |

Main pytest command, executed from VN-app with the isolated environment above:

```powershell
& '%USERPROFILE%/AppData/Local/Python/pythoncore-3.14-64/python.exe' -X utf8 -m pytest -p no:cacheprovider -p no:faulthandler -q -rs gearswap/tests tests/core/test_gearswap_lifecycle.py tests/core/test_framework_install.py tests/core/test_framework_edit.py tests/core/test_framework_writer.py --basetemp '%USERPROFILE%/AppData/Local/Temp/nova-fw102-review-20261118-01/pytest-suite'
```

The second run used the same flags with `test_review_probes.py` and its own `pytest-probes` basetemp. It loads the reviewed Lua modules and actual installed GearSwap selection function into a fictional host; no game state is consulted or changed. The full application suite, frozen executable and in-game Slice 1 were not run. Manifest/trusted-manifest validation is included in the install tests. No tests failed or skipped in either run.

## Documentation handoff

Updated only the three already-dirty documentation files in VN-gearswap plus this new report. Their exact pre-review bytes were copied and hash-verified under `nova-fw102-review-20261118-01/pre-review-docs/` with `SHA256.json`. The plan/spec now point to approved v1.1 and completed B0, label the original proposals as history and retain Slice 1 as the remaining gate. Status has a current summary above the intact historical notes. This checkout's runtime remains the older `1581eae`; no merge or synchronization was performed.

Nothing is staged or committed. **Commit only on the owner's OK.** Ready for the owner to pass to Claude; the next live step remains S1.1 with Claude, one observed check at a time.
