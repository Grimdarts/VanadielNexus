# Current successor — post-release T7 second pass (2026-11-18)

The post-release DRG, PUP and DNC correctness pass is recorded in [T7 second-pass closeout](GEAR-GUIDE-T7-SECOND-PASS-CLOSEOUT.md). It adds bounded variants for those three jobs, plus RUN Pflug and SMN Healing Ruby II, and reconciles the all-job issue register. The private candidate now holds 522 effective recommendations across 22 jobs and 234 included coverage rows. The published v2 bundle stays at 512 effective recommendations. Remaining variant, source and live limitations are listed in the report and its readback packet.

## Prior content retained below

# Current successor - integrated staged2.2.0 RC and phone checklist ready (2026-11-05)

The owner authorized release integration/RC plus missing-test update in the moved FFXI Drive checklist. Nova alone integrated release tip2607749 delta into the dirty current checkout (HEAD8f91ca1 unchanged; no Git ref/index/branch/commit operations). One guide-test conflict retained both additions and the legacy fixture. WorldMap source retained, but navigation/modules/data excluded from RC; obsolete Mote hook retained/source-only. No installed files/player data/Lua activation/settings changes.

Final focused1002/0/0 (144.02s (0:02:24)); full1571/0/0 (162.41s (0:02:42)); staged frozen/archive checks passed, ten pages, guide512sets/539revisions/27retired, spawned fixture0.27s. RC:%USERPROFILE%\Games\VanadielNexus\.t7-release-integration-checks\dist\VanadielNexus.exe;SHA256 979e3a8d435f5fc275b3e3297e059d9156559c7d7c16a57d6c184189aaa466dd. Candidate/production hashes unchanged.483pre-edit backups; initial fixture-rename failure and resolution retained in report. See RELEASE-2.2.0-INTEGRATION-RC.md and catalog/release-2.2.0-integration-readback.json.

Same Drive checklist ID1oJH-Xlki_H5_iztOxPVJoEMCwZwHPYVe in Nova AI Operations Hub/Projects/FFXI updated/read back;12new unchecked tests A16–A27, old results retained, A11–A13 map deferred, GUIDE-RETIRE maps toA17–A19. Isolated Launch-RC-Testing.ps1 and three fictional old targets prepared, not launched. Offline testing can begin; installed addon1.5.0 vs RC1.5.1 means live checks still require an explicitly authorized backed-up swap. All job limits and currentBG source boundary remain open. No automatic release, installation or extra slice. Next is the owner's manual testing/findings; full checklist has been updated per this request.

## Prior content retained byte-for-byte below

# Current successor - repository production bundle replaced; release integration next (2026-11-05)

The owner started the saved production-replacement slice in this chat. Nova alone published the verified-only v2 projection:512sets/539historical verified revisions/1331sources/27retired/512effective selectable recommendations; eight unresolved originals excluded from public recommendations and retained unchanged in the full520sets/547revisions candidate. All retained gear/contexts/sources/coverage/amendments/history identical; only public delivery metadata changes. CandidateSHA256 d0b3af52d96f01ae2fe721ac9ef83d8150045a93c61d6f8a7c1c17a395b61f1a unchanged. ProductionSHA256 fa24c857b90cf6cf1db6a03b26fb99d2da9ec605e84d31219c76054945a586f1. Preceding v1 b57b6bb3...4300 preserved exactly in catalog/gear-guide-production-v1-2026-11-05.json.

No app/loader/validator/spec/authoring-tool change needed. Nine new real production-loader/page regressions; six historical test files explicitly use archived v1 or successor hashes. Targeted34/0/0; focused828/0/0 (72.84s (0:01:12)); full1545/0/0 (166.76s (0:02:46)); native isolated fictional resources/workspace, no inventory seeding.470backups; readback and exact provenance in GEAR-GUIDE-T7-PRODUCTION-REPLACEMENT.md and catalog/gear-guide-t7-production-replacement{,-readback}.json. Resources863/hands55v19 unchanged; candidate history untouched.

DRG/PUP/DNC/ALL22/additionalRUN/all declared limits remain pending after2.2.0; currentBG refresh source-limited; human/frozen/live/caps/HP/ownership acceptance open. No installed files/player data/Lua/settings changes, commit/push, integration/branch switch/merge, build or release. WorldMap excluded. Next: separate owner-started release/2.2.0 integration/full tests/staged RC rebuild in current chat; then separate full pre-release checklist. Standalone next instructions are GEAR-GUIDE-T7-NEXT-JOB-PROMPT.md. STOP; no automatic chain.

## Prior content retained byte-for-byte below

# Current successor - RUN correctness audit complete; production replacement next (2026-11-05)

The owner chose correctness/conflict checking of existing RUN guide sets. Nova alone checked all 20 compositions, all 20 current FFXIAH grids/320 cells/competing macro values and 43 public cards: no gear/slot/augment defect or source-grid drift found within the declared contexts. Candidate delivery_status was stale about runtime retirement/SMN stop scope; corrected current status now precedes verbatim history. All other candidate fields are unchanged. BG current guide refresh remains source-limited (403; Chrome and reset/built-in browser disabled); historical BG781614 is retained, not presented as a fresh read.

Candidate520sets/547revisions/1331sources,27retired/512effective/eight unresolved; resources863/hands55v19 unchanged. CandidateSHA256 d0b3af52d96f01ae2fe721ac9ef83d8150045a93c61d6f8a7c1c17a395b61f1a (metadata-only successor); productionSHA256 b57b6bb34bc0e969140610fa623efe00fbaef3379c23ab00d9a29db7b6be4300 unchanged. Literal7/0/0; final focused-native811/0/0 (69.59s (0:01:09)); final full-native1536/0/0 (158.52s (0:02:38)). See GEAR-GUIDE-T7-SECOND-PASS-RUN-AUDIT.md and catalog/gear-guide-t7-run-second-pass-{audit,readback}.json. 466 backups; one hash-chain test extended through run-status-correction.json, no gear/app/production/player changes. Intermediate810/1/0 stale-hash run and interrupted full rerun retained; final checks pass.

RUN audit slice is complete within this scope; additional RUN variants, DRG/PUP/DNC/ALL22 and every other declared limit remain pending after2.2.0, not resolved/waived/N/A. HP chain, currentBG refresh and human/frozen/live acceptance remain open. Next phase: production replacement, then separate release/2.2.0 integration/full tests/RC rebuild, then full pre-release checklist. Each is started by the owner; World Map excluded. Standalone current-chat successor is GEAR-GUIDE-T7-NEXT-JOB-PROMPT.md. STOP; no automatic chain or production replacement in this slice.

## Prior content retained byte-for-byte below

# Current successor - scope narrowed to RUN, work handed to Nova (2026-11-05 evening)

The owner decided: finish the RUN second-pass slice (he plays RUN) and mark DRG, PUP, DNC and the ALL22 list as pending until after the release, then move to the next phase so testing can start sooner. Nova takes over from the RUN slice to save Claude usage for testing and the release push. This replaces the unconfirmed DRG/RUN/PUP/DNC stop line in the section below. Order: (1) RUN second pass, (2) production replacement with the verified candidate, (3) integration with release/2.2.0, full tests and RC rebuild, (4) full pre-release test checklist, folding in docs/PRE-RELEASE-CHECKLIST-PENDING.md. World Map is excluded. Recorded in GEAR-GUIDE-T7-SECOND-PASS.md; the next prompt is docs/GEAR-GUIDE-T7-NEXT-JOB-PROMPT.md. No code or data changed in this update.

## Prior content retained byte-for-byte below

# Current successor - gear-guide runtime retirement implemented (2026-11-05)

Claude alone, started by the owner in chat ("start the next T7 slice"); Nova/Vesper unassigned. Code and tests only; no catalog data change. Implements GEAR-GUIDE-T7-RUNTIME-RETIREMENT-DESIGN.md: retirements() derives the 27-entry map from authoring_amendments and fails closed; validate_catalog attaches it as the non-persisted _retirements key; revision_tree lists only effective heads (25 sets now show one revision, no pills); resolve_reference order unavailable_source / conflicting_revision / retired / current, with effective_revision_id for the head; saved targets on retired revisions show the amber banner, " · outdated", "Review update…" straight to the head, Edit disabled, and changed-requirement slots as "Outdated requirement". Six deviations, each explained in GEAR-GUIDE-T7-RUNTIME-RETIREMENT.md: the authoring tool's serialize() keeps _retirements out of saved candidates (tools/prepare_guide_catalog.py, outside the design's file list); the one-effective rule is scoped to sets with retirements; 2-tuple resolve_reference; personal overrides stay graded; banner also while browsing; duplicate batch IDs rejected. /code-review medium: 6 fixed, 4 recorded as follow-ups (amendment-history immutability, core guard in prepare_target, per-batch reason map, unreachable cycle check). Tests written first (RED confirmed). Focused-native 811/0/0 in 72.79s; full-native 1536/0/0 in 165.62s (pre-review 808 and 1533). Candidate ca787650...1926 and production b57b6bb3...4300 unchanged; resources 863, hands 55/v19; readback in .t7-retirement-checks/readback.json. Manual cases GUIDE-RETIRE-1..3 are in docs/PRE-RELEASE-CHECKLIST-PENDING.md, untested. Not committed/pushed/built/released.

Remaining before the owner's testing, excluding the World Map (deferred past this release by the owner): second pass on DRG, RUN, PUP and DNC (Claude recommends that as the stop line, with the open-ended ALL22 list kept as documented limitations; the owner has not yet confirmed); production replacement with the verified candidate; integration of the T7 work with release/2.2.0, full tests and RC rebuild; the full pre-release test checklist.

## Prior content retained byte-for-byte below

# Current successor - BRD effective-successor audit and runtime-retirement design (2026-11-05)

Claude alone, started by the owner in chat ("start the next T7 job slice"); Nova/Vesper unassigned. Evidence and design only. All 11 BRD retired encodings (brd-augment-parts-2026-11-04) have exactly one effective v2 successor, not itself retired, with identical gear and only requirement strings changed. Their decoded parts match the cited sources literally: BG Community Bard Guide still at rev781483, BG Intarabus's Cape still at rev568487 (read via ordinary /ffxi/ pages reporting those revision ids; oldid permalinks not opened), FFXIAH node355 unchanged (Last Modified 2022-05-10 17:30:58), and the public extdata.lua templates (sha 70694398..., read not executed). Classification 11 confirmed / 0 defect / 0 drift / 0 source-limited, so no correction and no candidate save. Independent fictional literal audit test 31/0/0 (one earlier 30/1 run was my own test-design error on the unchanged Savage Blade Linos; log kept). Design: GEAR-GUIDE-T7-RUNTIME-RETIREMENT-DESIGN.md covers all 27 retired records (25 sets). Key finding: with no default_revision_id anywhere, the app currently opens the retired v1 first for all 25 sets and never offers an update to saved targets on retired revisions. The design hides retired revisions from the picker, flags saved targets as outdated with a one-step review to the effective head, does not grade changed-requirement slots, fails closed on malformed amendments, and lists 14 tests plus a pre-release manual check. Implementation is the next, separately authorized slice. Candidate ca787650...1926 and production b57b6bb3...4300 unchanged; resources 863, hands 55/v19. Focused-native 709/0/0 in 55.43s; full-native 1505/0/0 in 162.65s; readback in catalog/gear-guide-t7-brd-successor-readback.json. See GEAR-GUIDE-T7-BRD-SUCCESSOR-AUDIT.md and catalog/gear-guide-t7-brd-successor-audit.json. Not committed/pushed/built/released.

## Prior content retained byte-for-byte below

# Current successor - production duplicate-copy fix applied (2026-11-05)

Claude alone, Owner-authorized in chat ("1. Yes fix."). Narrow production data edit, not the T8 replacement: 11 missing second copies added to 10 BST sets in vanadiel_nexus/resources/gear_guides.json (264975, 302857, 371161, 333993, 264979 x2, 378247, 333131, 339931, 339932, 365917). ProductionSHA256 54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85 -> b57b6bb34bc0e969140610fa623efe00fbaef3379c23ab00d9a29db7b6be4300; other 366 sets byte-identical; no schema/code change. Candidate unchanged at ca787650965d61046e91323bd1e1c991d9245f4b2d7d340935159afc9f511926. New test file (4); two tests repointed from the old production hash to the successor packet. Focused-native 709/0/0 in 59.98s; full-native 1505/0/0 in 166.06s; readback 53/53. See GEAR-GUIDE-T7-PRODUCTION-DUPLICATE-FIX.md and catalog/gear-guide-t7-production-duplicate-fix{,-readback}.json.

The owner's decisions: (2) BRD next, finish all jobs; (3) no outdated info that causes confusion - BRD designs runtime retirement, implementation follows as its own slice; (4) after T7, replace production with the complete gap-free sets; (5) after T7, deliver a full pre-release test checklist. Not committed/pushed/built/released.

## Prior content retained byte-for-byte below

# Current successor - BST/PUP scope-source fallbacks corrected (2026-11-05)

Claude alone, at the owner's request to fix the other27 findings. Four null-URL scope sources were misattributed to BG mechanics pages; each now has an append-only successor and source amendment: BST community-guide -> BG Community Beastmaster Guide rev745000; PUP node-inventory and stage-conflicts -> FFXIAH node 426; PUP automaton-actions -> BG String Theory rev689269. BST bg-ready and PUP bg-maneuver were confirmed. Engaged-accuracy now also cites NIN AM3 378247. Provenance-only successors: nexus:pup:overdrive-sharpshot v2 and nexus:bst:engaged-accuracy v3, with gear unchanged. The production duplicate-copy defects remain recorded-only: fixing them is a production replacement plus a v1 quantity/schema decision. See GEAR-GUIDE-T7-SCOPE-FALLBACK-CORRECTION.md and catalog/gear-guide-t7-scope-fallback-{correction,readback}.json.

Candidate520sets/547revisions/1331sources; 539stored flags include27 retired (11BRD/15BST/1PUP); 512effective/eight unresolved. 231included/zero recorded gaps/zeroN/A all22jobs is not full T1/job coverage. Resources863/hands55v19/fingerprint unchanged. CandidateSHA256 ca787650965d61046e91323bd1e1c991d9245f4b2d7d340935159afc9f511926 (prior 9e721bbd8a8488ac7ca15f71363700a763ba09721b643277b7c9f00ecab18bf3). ProductionSHA256 54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85 unchanged. Presave40/0/0; focused-native 687/0/0 in 64.86s; full-native 1501/0/0 in 160.50s. 23 tests got count/retired/hash-chain/scoping updates; one new regression file; no app/validator/tool change. 413 pre-edit backups. Next inventory priority: BRD effective-successor audit and runtime-retirement design. No production/deployment/game/Lua/inventory/settings action.

STOP after this correction and the standalone successor prompt. No automatic chain.

## Prior handoff retained byte-for-byte below

# Current successor - BST other27 node-linked scopes audited (2026-11-05)

Claude alone in the same existing checkout; the prior Hasso session had stopped; Nova/Vesper unassigned. Fresh ordinary public GETs of node 227 (Date Last Modified 2026-06-25 20:01:27; no revision id or Last-Modified header; 48 links equal to the earlier capture and production) and all 27 deferred item sets: 432 cells / 338 selected / 94 omissions, 0 macro conflicts, exact resources pass. 22 confirmed. 5 label/attribution defects in protected production records only: single copies where the grid selects two (378247 Chirich +1, 333131 Stikini +1, 339931/339932 Kumbhakarna main+sub, 365917 Levia. Ring). These are recorded as evidence amendments; production is unchanged. 0 drift, 0 source-limited. Candidate source bst:t7:scope-node-inventory was misattributed (bgwiki/BG Ready) and overcounted WS sets (eleven vs 8 linked); fixed by one append-only successor source plus source amendment. No revision, gear or coverage change. Engaged-accuracy two-Chirich claim is confirmed by both AM3 grids. See GEAR-GUIDE-T7-BST-OTHER27-AUDIT.md and catalog/gear-guide-t7-bst-other27-{audit,readback}.json.

Candidate520sets/545revisions/1326sources; 537stored flags include11BRD+14BST superseded; 512effective/eight unresolved. 231included/zero recorded gaps/zeroN/A all22jobs is not full T1/job coverage. SMN20/17 unchanged. Resources863/hands55v19/fingerprint unchanged. CandidateSHA256 9e721bbd8a8488ac7ca15f71363700a763ba09721b643277b7c9f00ecab18bf3 (prior 353a82ca85334eebedad99c44f6cb575c836336ddba2fd2ac7ad2142f004c658). ProductionSHA256 54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85 unchanged. Presave39/0/0; focused-native 683/0/0 in 63.22s; full-native 1497/0/0 in 164.49s. 12 guide tests got count/hash-chain updates; one new regression file; no app/validator/tool change. 409 pre-edit backups. Out-of-scope null-URL scope fallbacks remain on BST community-guide/bg-ready and four PUP scope sources. BRD runtime retirement, SMN variants and all22jobs/BST limits remain open. No production/deployment/game/Lua/inventory/settings action.

STOP after this slice and the standalone successor prompt. No automatic chain.

## Prior handoff retained byte-for-byte below

# Current successor - SMN99/SAM49 Hasso counterparts authored (2026-11-05)

Claude alone, in the same existing checkout; Nova finished and stopped; Vesper unassigned. In the desktop built-in browser, ordinary article reads of BG Hasso rev752340, Attack_Speed rev757807, Samurai rev696531 and Category:Blood_Pact rev745754, plus FFXIclopedia Hasso rev1542307, resolved the boundary the prior context packet left open. The BG history page served a Cloudflare challenge that was not interacted with. With the official 2006/2007 notices and the node380 statement "Subjobs are either /sam(Hasso 10%JA Haste) or /war", they support three separately attributed /SAM identities: nexus:smn:engaged-sam-balanced/-sam-dt/-sam-accuracy. Their 16 slots are identical to the unchanged /WAR counterparts. The context has Hasso active and Seigan inactive, credits job-ability haste as a separate category with no numeric total, and states the 50% magic casting/recast caution. It claims no Blood Pact timing, Ward/Favor, /WAR trait or SAM-main-only effect. Three new Hasso Engaged rows were added; /WAR sets, revisions, rows and saved targets are unchanged. See GEAR-GUIDE-T7-SECOND-PASS-SMN-HASSO.md and catalog/gear-guide-t7-smn-hasso-{evidence,definitions,readback}.json.

Candidate520sets/545revisions/1325sources; 537stored flags include11BRD+14BST superseded; 512effective/eight unresolved. 231included/zero recorded gaps/zeroN/A all22jobs is not full T1/job coverage. SMN20compositions/17rows. Resources863/hands55v19/fingerprint unchanged. CandidateSHA256 353a82ca85334eebedad99c44f6cb575c836336ddba2fd2ac7ad2142f004c658 (prior cf3868c2677c185982f98ddb8176c0badab34a507d43d3905759beda2f417162). ProductionSHA256 54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85 unchanged. Presave29/0/0; focused-native677/0/0 in55.56s; full-native 1491/0/0 in161.57s. 19 guide tests got aggregate-count/hash-chain updates and there is one new regression file; no app/validator/tool change. 404 pre-edit backups. The BST exact-label correction remains resolved. Other27 BST source scopes, BRD runtime retirement, all other SMN pact/Ward/WS/ability variants and DRG/RUN/PUP/DNC/BST/all22jobs limits remain open. No production/deployment/game/Lua/inventory/settings action.

STOP after this slice and the standalone successor prompt. No automatic chain.

## Prior handoff retained byte-for-byte below

# Current successor - SMN /SAM Hasso evidence reconciled; composition source-limited (2026-11-05)

Nova alone completed the bounded new-local-session SMN99/SAM49 Mpaca/Khonsu Hasso evidence slice. Official historical notes confirm access/two-handed/Seigan/recast boundaries; fresh node/grids/cards preserve the prior48 selected/omitted cells. BG current mechanics reads returned403. Explicit evidence/context successor only: no /SAM composition, candidate save, /WAR widening, retirement or N/A. See GEAR-GUIDE-T7-SECOND-PASS-SMN-SAM.md and catalog/gear-guide-t7-smn-sam-{context,readback}.json. /SAM composition and category/timing reconciliation remain source-limited; no complete numeric haste matrix attempted.

Candidate517sets/542revisions/1320sources,534stored flags including11BRD+14BST superseded,509effective/eight unresolved;228included/zero recorded gaps/zeroN/A all22jobs is not full T1/job coverage. Resources863/hands55v19/fingerprint/production unchanged. Fresh literal23/focused671/full1485; all0failed/0skipped. No application/validator/test changes.400pre-edit backups. BST exact-label correction remains resolved; all other inventory issues and BRD runtime retirement remain open. No production/deployment/game/Lua/inventory/settings action.

STOP after this slice and the standalone successor prompt. Next, only if requested: recover current original Hasso/category/recipient/timing evidence for this same SMN99/SAM49 staff context; decide whether separately attributed counterparts can be supported. Do not silently widen /WAR identities. No automatic chain.

## Prior handoff retained byte-for-byte below

# Current successor — BST exact earring labels corrected; next SMN/SAM new session (2026-11-05)

The owner authorized the correction and next T7 slice in a new session. One provenance-only version3 successor corrects BST engaged-balanced labels to source Dedition27544 ear1 / Sherida26084 ear2, retained Nexus Sherida26084 ear1 / Dedition27544 ear2. Telos is27545 and absent. No gear/requirements/coverage/resource/hand changes; all historical records and source captures retained. See GEAR-GUIDE-T7-BST-EAR-LABEL-CORRECTION.md and catalog/gear-guide-t7-bst-ear-label-{correction,readback}.json. The prior SMN deferred observation is resolved only as this label correction.

Candidate517sets/542revisions/1320sources;534storedflags include11BRD+14BST superseded;509effective/eight unresolved.228included rows/zero gaps/zeroN/A all22jobs not complete T1/job coverage. Resources863/hands55v19/fingerprint/production unchanged. Fresh presave25; nativefocused671; serialfullnative1485; all0failed/0skipped.396pre-edit backups. Original DNC/BST/SMN closeouts and diagnostic history remain historical. All other inventory obligations and BRD runtime retirement remain open.

Next: bounded SMN99/SAM49 Hasso master-staff context, in the user-requested NEW LOCAL session in the same checkout. The new-session request supersedes older current-chat launch wording; no worktree/extra agent or concurrent integration. Parent completes writes before dispatch. No successor work happened in this correction; no production/deployment/game/Lua/inventory/settings action.

## Prior handoff retained byte-for-byte below

# Current successor — bounded SMN common master-engaged slice complete (2026-11-05)

Nova alone; three complete SMN99/WAR49 Mpaca/Khonsu low-buff avatar-alive compositions and three dedicated Engaged Balanced/DT/Accuracy rows appended. Source401863 twelve cells retained for Balanced; DT/Accuracy are attributed Nexus substitutions, all three fill source omitted staff/grip/ammo and retain intentional empty range. Other contexts and original SMN limits remain open. See GEAR-GUIDE-T7-SECOND-PASS-SMN-ENGAGED.md and catalog/gear-guide-t7-smn-engaged-{evidence,definitions,review,readback}.json. Historical inventory SMN-SP-025 is resolved only within this scope, not rewritten.

Candidate517sets/541revisions/1319sources;533 stored flags include11BRDwithdrawals and13BSTprovenance superseded;509effective/eight unresolved. Coverage228included/zero recorded gaps/zeroN/A across all22jobs is not full T1/job coverage. Resources863 (+four exact Taliah), hands55v19 unchanged; fingerprint and production protected hash unchanged. Presave24; focusednative668; fullnative1482; zero failures/skips. 390 pre-edit backups; independent readback packet carries exact checks/hashes. Prior DNC/BST closeouts and diagnostic history remain distinct.

All remaining inventory issues, BRD runtime retirement, other27 BST source scopes and DRG/RUN/PUP/DNC/BST/SMN declared variants remain open. No automatic saved-target retargeting. STOP after this slice and exact standalone current-chat successor prompt for bounded SMN /SAM Hasso master-staff evidence reconciliation. No next slice begun, extra agent/worktree or deployment/game/Lua/inventory/settings action.

Separate deferred attribution observation: historical BST prose labels27544 Sherida, while actual resource and captured SMN401865 identify27544 Dedition. No BST correction/research here; retained records unchanged. Review packet preserves the exact bounded evidence.

## Prior handoff retained byte-for-byte below

# Current successor — BST provenance integration complete (2026-11-05)

Nova alone; 21 corrected exact-grid sources/amendments and13 provenance-only revision successors appended. Selected gear/requirements, conceptual sets/defaults/coverage unchanged. Pet-accuracy source hand reversal and engaged-balanced ear-side attribution corrected; historical records retained. See GEAR-GUIDE-T7-BST-PROVENANCE.md and catalog/gear-guide-t7-bst-provenance-integration.json plus independent provenance-readback packet.

Current candidate514sets/538revisions/1292sources;530stored flags include11BRDwithdrawals and13BSTprovenance superseded revisions;506effective/eight unresolved. Coverage225included/zero recorded gaps/zero N/A does not certify T1/job completeness. Resources859/hands55v19/fingerprint/production unchanged. Presave17; focused660; fullnative1474; all0failed/0skipped. Diagnostics retained; validators unchanged. 386 pre-edit byte backups. Original reports/packets and prior handoff bytes retained.

Other27 BST source scopes and all declared variants remain open. SMN common master-engaged Balanced/DT/Accuracy obligation remains explicitly unclaimed and absent from matrix rows; exact current-chat successor prompt prepares only that bounded reconciliation. All22jobs inventory, DNC closeout/history, DRG/RUN/PUP limits and BRD runtime retirement remain explicit. No next slice started. STOP after BST provenance and prompt; no automatic chain, production/deployment, T8/T9, game/Lua/inventory/settings action.

## Prior handoff retained byte-for-byte below

# Current successor — T7 second pass, first bounded BST evidence slice (2026-11-05)

Nova alone; the owner confirmed no other writer. DNC independent readback completed (55 checks); original DNC report/packets retained. All-22-job inventory delivered in GEAR-GUIDE-T7-SECOND-PASS-INVENTORY.md and its JSON packet. First bounded BST evidence slice delivered in GEAR-GUIDE-T7-SECOND-PASS-BST.md plus bst-second-pass-slots/review packets. Candidate is byte-identical: 514 sets / 525 revisions / 1271 sources; 506 effective versus 517 stored flags; 225 included / zero matrix gaps; 859 resources / 55 hands v19. all22jobs and DNC remain in delivery_status.

BST: 21 source-grid successors (336 cells, 275 selections, 61 omissions), explicit amendments and 19 Nexus comparisons. One repeated Kaidate sub macro is not two shields; Refresh has two distinct Stikini rings. Candidate source/provenance propagation is still pending, including pet-accuracy's false no-source-hands rationale and engaged-balanced's swapped ear positions. The next prompt continues that BST slice here; it does not automatically start another job. Inventory also flags SMN's unclaimed common master-engaged obligations outside dedicated matrix rows. Zero recorded gaps is not complete T1/job coverage.

Fresh checks: BST literal11 / DNC literal5 / new evidence26 / focused635 / full native1449, all zero failed/skipped. See catalog/gear-guide-t7-second-pass-readback.json for protected-byte/history/resource/HTML readback and hashes. No candidate save, new gear or production/code deployment. BRD retirement, other source limits and all declared variants remain open. STOP after inventory and first bounded evidence slice; exact current-chat continuation is GEAR-GUIDE-T7-NEXT-JOB-PROMPT.md. No agents/worktree, new chat/window, T8/T9, commit/push/build/install/release/migration/game/Lua activation, inventory load or settings change.

## Prior handoff retained byte-for-byte below

# Gear Guide T7 continuation handoff

## Current state — DNC bounded initial milestone (last initial pass), 2026-11-05

Claude handled DNC directly (owner-assigned; no other agent writing). Vesper
unassigned; no extra agents/worktree. Next slices start in the current chat; no
new chat, session or window. Read GEAR-GUIDE-T7-DNC.md and all four
catalog/gear-guide-t7-dnc-* packets. 15 complete Nexus compositions span all nine
actual DNC rows on the fixed Terpsichore 20584 / Twashtar 20587 dagger pair with
explicit native Dual Wield. This is not full job, weapon, subjob, haste-tier, WS,
Waltz-variant or buff coverage, or production acceptance.

- Final verified DNC baseline:514sets/525historicalrevisions/1271sources;506effective recommendations versus517storedverified flags including11withdrawnBRD;8unresolved originals. Coverage225rows/225included/0gaps across all22jobs/zeroN/A: every initial job pass is attempted (bounded, not complete). Resources859 (31 DNC items appended, 828 prior unchanged);hands55/hands.2026-11-05.v19 (53 prior AST-identical; Terpsichore20584 and Twashtar20587 one_handed appended). Fingerprint0c9d2cdb0e9f8b6ae7b029e3d9482d248e53aad4dd7e831e42bf057321c4cc78; productionSHA25654b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85. DNCpresave5 (first run and again before the single save),focused609,fullnative1423,all0failed/0skipped; independent readback script and dnc-readback packet NOT yet produced (usage limit) — an outstanding DNC gate to finish first. These are historicalDNC results,not second-pass results; refresh actual baseline. No DNC augment requirement was authored (sources give only unmagnituded or aggregate cape notes); the presave tests gate that decision.
- Sources: FFXIAH node 373 (last modified 2022-10-17; 58 item sets fetched as
  equipbox slot grids and re-verified, 928 cells), BG Community Dancer Guide
  774984 (27 grids), BG All Jobs Gear Sets/Dancer 772443 (lead only), 20
  mechanics/weapon pages and 31 exact public item pages. No Cloudflare/bot check
  completed or bypassed.
- Waltz potency versus potency received and self versus other recipients,
  Step/Flourish/Samba/Jig activation versus sustained effects, Finishing Move and
  TP costs, WS access and useful /WHM49 MP are explicit. Every selection is a
  base copy; no augment requirement authored.
- 379 pre-edit byte backups and logs under .t7-dnc-checks/. Byte-identical: both
  DRG artifact sets, all THF, BST and PUP records/packets, DNC-START, World Map,
  the second-pass plan and unrelated canonical bytes. Dirty branch
  codex/sets-copy-fixes-review, HEAD 8f91ca164bd6737a4ad87185656eb96fcc1d45d4.

Initial queue: empty (0 gaps). Every initial pass has been attempted, each bounded.
The successor is the second pass across ALL 22 jobs for ANY job issues; not
started. GEAR-GUIDE-T7-SECOND-PASS-START.md and GEAR-GUIDE-T7-NEXT-JOB-PROMPT.md
are launch only. BRD, DRG, RUN, BST, PUP and DNC declared issues are deferred, not
resolved or waived. BST node 227 item sets were recorded without the equipbox slot
grid. Runtime retirement unimplemented. No T8/T9, production replacement,
commit/push/build/install/release/migration/game/Lua activation, inventory
loading, extra agent/worktree/concurrent integration/switch/reset/stash/clean.
Windower/player Lua read-only. **STOP AFTER DNC AND THE COPYABLE PROMPT.**

## Historical PUP state — preserved below

# Gear Guide T7 continuation handoff

## Current state — PUP bounded initial milestone, 2026-11-05

Claude handled PUP directly (owner-assigned; no other agent writing). Vesper
unassigned; no extra agents/worktree. Next slices start in the current chat; no
new chat, session or window. Read GEAR-GUIDE-T7-PUP.md and all four
catalog/gear-guide-t7-pup-* packets. 16 complete Nexus compositions span all ten
actual PUP rows on eight fixed hand-to-hand weapon/animator pairs (Kenkonken with
Animator P +1 or Neo Animator for master/hybrid; Ohtas, Xiucoatl, Gnafron's
Adargas, Sakpata's Fists, Denouements for automaton roles). This is not full
job, head, frame, attachment, Overdrive, tier or buff coverage, or production
acceptance.

- Final verified PUP baseline:499sets/510historicalrevisions/1127sources;491effective recommendations versus502storedverified flags including11withdrawnBRD;8unresolved originals. Coverage225rows/216included/9gaps across1job(DNC9)/zeroN/A. Resources828 (26 PUP items appended, 802 prior unchanged);hands53/hands.2026-11-05.v18 (48 prior AST-identical; Kenkonken20511, Xiucoatl21526, Ohtas20535, Gnafron's Adargas20542 and Denouements20516 hand_to_hand appended). Fingerprint0c9d2cdb0e9f8b6ae7b029e3d9482d248e53aad4dd7e831e42bf057321c4cc78; productionSHA25654b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85. PUPpresave8 (first run and again before the single save),focused586,fullnative1400,all0failed/0skipped;40 independent readback checks. These are historicalPUP results,notDNC results; refresh actual baseline. Diagnostics preserved: initial focused 570passed/16failed (all one line of the new PUP test, which expected "never added to master" while the context says "neither is ever added to master totals") — corrected in the task's own test only; validator, candidate and prior tests not weakened.
- Sources: FFXIAH node 426 (last modified 2022-11-26; 71 item sets fetched, 21
  recorded as equipbox slot grids and re-verified), BG All Jobs Gear
  Sets/Puppetmaster 772450, BG String Theory 689269, 22 mechanics/weapon pages
  and 26 exact public item pages. No Cloudflare/bot check completed or bypassed.
- Master, automaton and generic pet-labeled lines are kept distinct. Hand-to-hand
  main has an empty sub, and the batch gate requires a reviewed main
  classification. Maneuver gear counts at JA use; automaton WS and spells can't be
  intercepted. Useful /WHM49 MP is explicit.
- 372 pre-edit byte backups and logs under .t7-pup-checks/. Byte-identical: both
  DRG artifact sets, all THF and BST records/packets, PUP-START, World Map and
  unrelated canonical bytes. Dirty branch codex/sets-copy-fixes-review, HEAD
  8f91ca164bd6737a4ad87185656eb96fcc1d45d4.

Remaining initial queue: DNC 9, zero Nexus recommendations. DNC is next and is
the last initial pass. GEAR-GUIDE-T7-DNC-START.md and GEAR-GUIDE-T7-NEXT-JOB-PROMPT.md
are launch only; no DNC research/authoring here. Finish the initial pass FIRST,
then the second pass across ALL 22 jobs for ANY job issues; not started. BRD, DRG,
BST and PUP declared issues are deferred, not resolved or waived. Second-pass
observation: the BST node 227 item sets were recorded without the equipbox slot
grid. Runtime retirement unimplemented. No T8/T9, production replacement,
commit/push/build/install/release/migration/game/Lua activation, inventory
loading, extra agent/worktree/concurrent integration/switch/reset/stash/clean.
Windower/player Lua read-only. **STOP AFTER PUP AND THE COPYABLE PROMPT.**

## Historical BST state — preserved below

# Gear Guide T7 continuation handoff

## Current state — BST bounded initial milestone, 2026-11-05

Claude handled BST directly (owner-assigned; Nova idle, not concurrent). Vesper
unassigned; no extra agents/worktree. Instruction change (owner): next slices start
in the current chat; no new chat, session or window. Read GEAR-GUIDE-T7-BST.md and
all four catalog/gear-guide-t7-bst-* packets. 14 complete Nexus compositions span
all eleven actual BST rows on fixed weapon pairs (Spalirisos/Ikenga master,
Aymur/Telopanos pet, Spalirisos/Telopanos pet accuracy, Spalirisos/Diamond Aspis
/WHM refresh); not full job/weapon/pet/jug/Ready/tier/buff or production acceptance.

- Final verified BST baseline:483sets/494historicalrevisions/1045sources;475effective recommendations versus486storedverified flags including11withdrawnBRD;8unresolved originals. Coverage225rows/206included/19gaps across2jobs(PUP10,DNC9)/zeroN/A. Resources802 (36 BST items appended, 766 prior unchanged);hands48/hands.2026-11-05.v17 (43 prior AST-identical; Spalirisos21730, Ikenga's Axe21723, Aymur20793, Telopanos Axe21738 one_handed and Diamond Aspis26488 shield appended). Fingerprint0c9d2cdb0e9f8b6ae7b029e3d9482d248e53aad4dd7e831e42bf057321c4cc78; productionSHA25654b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85. BSTpresave11,focused563,fullnative1377,all0failed/0skipped;34 independent readback checks. These are historicalBST results,notPUP results; refresh actual baseline. Diagnostics preserved: first presave 10passed/1failed (own test assumed exact-set augment matching; requirements_match is subset) and initial focused 562passed/1failed (new BST test phrase) — both corrected in the task's own tests only; validator, candidate and prior tests not weakened.
- Sources: FFXIAH node 227 (last modified 2026-06-25) and its 48 item sets (21
  recorded), BG All Jobs Gear Sets/Beastmaster 772439, ten mechanics pages and 36
  exact public item pages. No Cloudflare/bot check completed or bypassed.
- Master and pet recipients distinct; Aymur/Telopanos/Spalirisos main-hand-only
  pet effects respected; Ready recast at command use; useful /WHM49 MP explicit.
- 365 pre-edit byte backups and logs under .t7-bst-checks/. Both DRG artifact sets,
  all THF packets, World Map and unrelated canonical bytes intact. Dirty branch
  codex/sets-copy-fixes-review, HEAD 8f91ca164bd6737a4ad87185656eb96fcc1d45d4.

Remaining initial queue: PUP 10, DNC 9. PUP next, zero Nexus recommendations.
GEAR-GUIDE-T7-PUP-START.md and GEAR-GUIDE-T7-NEXT-JOB-PROMPT.md are launch only; no
PUP research/authoring here. Finish initial passes FIRST, then second pass ALL 22
jobs for ANY job issues; not started. BRD, DRG and BST declared issues deferred,
not resolved/waived; runtime retirement unimplemented. No T8/T9, production
replacement, commit/push/build/install/release/migration/game/Lua activation,
inventory loading, extra agent/worktree/concurrent integration/switch/reset/stash/
clean. Windower/player Lua read-only. **STOP AFTER BST AND THE COPYABLE PROMPT.**

## Historical DRG state — preserved below

# Gear Guide T7 continuation handoff

## Current state — DRG bounded initial milestone, 2026-11-05

Claude handled DRG directly (owner assigned it while Nova was paused for its
usage reset; Nova did not run concurrently). Vesper unassigned; no extra
agents/worktree. Read GEAR-GUIDE-T7-DRG-AUTHORING.md and all four
catalog/gear-guide-t7-drg-authoring-* packets. 15 complete Nexus compositions span
all eight actual DRG rows in bounded Shining One/Utu Grip contexts; not full
job/weapon/tier/action/buff/wyvern/encounter or production acceptance.

- Candidate 469 sets / 480 historical revisions / 967 sources; 461 effective
  recommendations versus 472 stored verified including 11 withdrawn BRD;
  8 unresolved originals preserved.
- Coverage 225 rows / 195 included / 30 gaps across 3 jobs / zero N/A; only the 8
  DRG rows changed. Resources 766 (27 appended, all 739 prior unchanged);
  hands 43 / v16 unchanged — Shining One 21883 two_handed and Utu Grip 22212 grip
  were already reviewed.
- Fingerprint 0c9d2cdb0e9f8b6ae7b029e3d9482d248e53aad4dd7e831e42bf057321c4cc78;
  production SHA256 54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85.
  Four upstream resource hashes and public decoder unchanged.
- Unblocked by BG-Wiki access: rendered Community Dragoon Guide wgRevisionId 780419
  (80 grids; 19 scoped grids + 4 contextual scopes), 14 mechanics pages with
  revision ids, 27 exact public item pages. index.php oldid permanent link hit a
  Cloudflare bot check; not completed or bypassed.
- Wyvern presence, WS unlocks (Shining One grants Impulse Drive; Stardiver needs
  Martial Mastery + merit), jump/JA/summon/breath timing, wyvern HP-gear tick rule
  and useful WHM49 MP explicit. No caps, HP-preserving chain, current BiS,
  ownership/bags or live certificate.
- Presave 15/0 failed/0 skipped; focused 542/0/0 in 38.90s; full native
  1356/0/0 in 136.61s; 30 independent readback checks. Initial focused
  538/4 failed (delivery_status token all22jobs) fixed by deterministic re-save;
  no test or validator weakened. 359 pre-edit byte backups and logs preserved
  under .t7-drgc-checks/.
- 2026-11-04 DRG checkpoint (GEAR-GUIDE-T7-DRG.md + four gear-guide-t7-drg-*
  packets), all THF packets, World Map and unrelated canonical bytes intact.
  Dirty branch codex/sets-copy-fixes-review, HEAD
  8f91ca164bd6737a4ad87185656eb96fcc1d45d4 retained.

Remaining initial queue: BST 11, PUP 10, DNC 9. BST next unattempted initial job,
zero Nexus recommendations. GEAR-GUIDE-T7-BST-START.md (refreshed) and exact
standalone GEAR-GUIDE-T7-NEXT-JOB-PROMPT.md are launch only; no BST
research/authoring/chat here. Finish initial passes FIRST, then second pass ALL 22
jobs for ANY job issues; not started. BRD and all declared issues (including DRG's
declared limits) deferred, not resolved/waived; runtime retirement unimplemented.
No T8/T9, production replacement, commit/push/build/install/release/migration/
game/Lua activation, inventory loading, extra agent/worktree/concurrent
integration/switch/reset/stash/clean. Windower/player Lua read-only.
**STOP AFTER DRG AND THE COPYABLE PROMPT.**

## Historical THF state — preserved below

# Gear Guide T7 continuation handoff

## Current state — THF bounded initial milestone, 2026-11-05

Nova handled THF directly; Vesper unassigned; no extra agents/worktree.
Read GEAR-GUIDE-T7-THF.md and all four catalog/gear-guide-t7-thf-* packets.
15 complete Nexus compositions span eight actual rows in bounded Tauret/baseGleti
contexts; not fulljob/tier/action/buff/recipient/encounter or production acceptance.

- Candidate454sets/465historicalrevisions/902sources;446effective recommendations
  versus457storedverified including11withdrawnBRD;8unresolved originals preserved.
- Coverage225rows/187included/38gaps4jobs/zeroN/A;only8THFrows changed.
  Resources739,all722prior unchanged;hands43/v16,onlyGleti21567 appended,
  all42priorhandrecords AST-identical. ExactTauret21565 main/baseGleti21567 sub.
- Fingerprint0c9d2cdb0e9f8b6ae7b029e3d9482d248e53aad4dd7e831e42bf057321c4cc78;
  productionSHA25654b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85.
  Fourupstreamresourcehashes/publicdecoder unchanged.
- Original/renderedBG781560,ninescopedgrids/fourcontextualoptions,originalnode393,
  SA752259/TH771461 permanents,originalTA/Rudra/CureIII and18exactpubliccards read.
  TApermanent retrieval invalidURL refused;originalTA read,not retried/workaround.
  Sourceoptions/omissions/+4/rank/GletiR20DMG conflict distinct from Nexus.
- ActualnativeDWIII/earned550JPgift/haste,SA/TA activation versus hit-time gear,
  position/recipient,usable/effectiveTP,THapplication/procs and usefulWHM49MP
  explicit. No caps,HPpreservingchain,currentBiS,ownership/bags/live certificate.
- Presave12/0failed/0skipped in0.82s;focused520/0failed/0skipped in36.32s;
  fullnative1334/0failed/0skipped in128.62s;29independentreadbackchecks.
  Initialfocused519/1failure/0skip(staleaggregatejobcount) corrected. Initial
  readback jobname/numericAPI mismatch corrected. Sandboxedfull1332/2fail/0skip
  (junction/loopbackUDP);unchanged nativeplatformcases2/0fail/0skip,thenfullpass.
  Firstnativefull1333/1failure/0skip in131.10s (transientWindowsreplace);
  unchangedrecoverycases7/0fail/0skip in0.17s,thenfinalfullpass.
  No validator/runtimebehavior weakened;logs and352pre-edit bytebackups preserved.
- All439prior sets450revisions864sources,batches/amendments,RUNfirstsave/lateBG,
  allMNKpackets,WorldMap and unrelatedcanonicalbytes intact. Dirtybranch
  codex/sets-copy-fixes-review,HEAD8f91ca164bd6737a4ad87185656eb96fcc1d45d4 retained.

Remaininginitialqueue:BST11,DRG8,PUP10,DNC9. BST next unattemptedinitialjob,
zero Nexusrecommendations. GEAR-GUIDE-T7-BST-START.md and exactstandalone
GEAR-GUIDE-T7-NEXT-JOB-PROMPT.md are launchonly;noBSTresearch/authoring/chat here.
Finishinitialpasses FIRST,then secondpass ALL22jobs for ANYjobissues;notstarted.
BRD/DRG/allissuesdeferred,notresolved/waived;DRG0recommendations8gaps;
runtimeretirementunimplemented. No T8/T9,productionreplacement,commit/push/build/
install/release/migration/game/Luaactivation,inventoryloading,extraagent/worktree/
concurrentintegration/switch/reset/stash/clean. Windower/playerLua read-only.
No skillmaintenance/resetredemption/settingschange/usagepurchase.
**STOP AFTER THF AND THE COPYABLE PROMPT.**

## Historical MNK state — preserved below

# Gear Guide T7 continuation handoff

## Current state — MNK bounded initial milestone, 2026-11-05

Nova handled MNK directly; Vesper unassigned; no extra agents/worktree.
Read GEAR-GUIDE-T7-MNK.md and all four catalog/gear-guide-t7-mnk-* packets.
17 complete Nexus compositions span seven actual rows in bounded contexts;
not complete gameplay/action/tier/buff/recipient coverage or production readiness.

- Candidate439sets/450historicalrevisions/864sources;431effective recommendations
  versus442storedverified including11withdrawnBRD;8unresolved originals preserved.
- Coverage225rows/179included/46gaps across5jobs/zeroN/A. Only7MNK rows changed.
  Resources722;hands42/v15 byte-identical. ExactGodhands20515 fixed;empty sub/range.
- Fingerprint0c9d2cdb0e9f8b6ae7b029e3d9482d248e53aad4dd7e831e42bf057321c4cc78;
  productionSHA25654b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85.
  Fourupstreamresourcehashes/publicdecoder unchanged.
- Original/renderedBG781551,7scopedgrids,fourmechanics permanents,CureIII and
  11exactpubliccards read. BGweb403 recovered in ordinaryChrome. Source+4/rank/
  randomaugments,duplicateTornadoUP labels and ChakraPathA annotation remain
  observations. Nexus+3/basegear substitutions separately attributed.
- UsefulMP MNK99/WHM49 learnedCureIII,2Stikini copies;neutral/Impetus/Footwork,
  activation versus sustained feet/body,actualWSaccess,usable/effectiveTP,SB I/II,
  current/maxHP/MP explicit. No cap/HPpreservingchain/currentBiS/live certificate.
- Presave10/0failed/0skipped in0.83s;focused494/0failed/0skipped in33.04s;
  fullnative1308/0failed/0skipped in135.80s;28independentreadbackchecks.
  Initialfocused473passed21failed/0skipped in31.99s retained:stale aggregate
  joblists and newtest empty-sub diagnostic assumption corrected;no runtimechange.
  Existing structural hand diagnostics check selected-sub combinations;authoring/
  readback independently require exact reviewed main classification even empty-sub.
- All422prior sets433revisions839sources,batches/amendments,WARpackets,
  RUNfirstsave/lateBG,WorldMap and unrelated canonicalbytes intact.345pre-edit
  bytebackups and freshMNK-local realfile isolation/logs/readback preserved.
  Branchcodex/sets-copy-fixes-review,HEAD8f91ca164bd6737a4ad87185656eb96fcc1d45d4.

Remaining initial gaps:THF8,BST11,DRG8,PUP10,DNC9. Actualqueue selects THF,
zero recommendations,as next unattemptedinitialjob. GEAR-GUIDE-T7-THF-START.md
and GEAR-GUIDE-T7-NEXT-JOB-PROMPT.md are launch documents only;no THFresearch,
authoring or followingchat created here. Finish remaininginitialpasses FIRST,
then secondpass ALL22jobs for ANYjob issues. Notstarted. BRD/DRG/allissues
deferred,notresolved/waived;DRG0recommendations8gaps;runtimeretirement unimplemented.

Noownership/bags,caps,currentBiS,HPpreservation,human/frozen/live gates cleared.
No switch/reset/stash/clean/worktree/concurrentintegration/extraagent/commit/push/
build/install/release/productionreplacement/migration/gamecommand/Luaactivation/
T8/T9. Windower/playerLua read-only;no source/playerLuaexecution/inventoryloading.
The owner redeems reset himself;no settingschange/usagepurchase.
**STOP AFTER MNK AND THE COPYABLE PROMPT.**

## Historical WAR state — preserved below

# Gear Guide T7 continuation handoff

## Current state — WAR bounded initial milestone, 2026-11-05

Nova handled WAR directly; Vesper unassigned; no extra agents. Read
`GEAR-GUIDE-T7-WAR.md` and all four `catalog/gear-guide-t7-war-*` packets.
25 complete Nexus compositions span seven actual priorities in declared contexts.
This is not complete job/tier/action coverage or production readiness.

- Candidate **422 sets / 433 historical revisions / 839 sources**; **414 effective
  recommendations**, versus425 stored verified flags including11 withdrawnBRD;
  eight unresolved originals preserved.
- Coverage **225 rows / 172 included / 53 gaps across6jobs / zeroN/A**.
  Only7WAR rows changed. Resources712; hands42/v15; onlyChango20843 and
  BlurredShield27644 appended, all40prior hand records AST-identical.
- Fingerprint `0c9d2cdb0e9f8b6ae7b029e3d9482d248e53aad4dd7e831e42bf057321c4cc78`.
  ProductionSHA256 `54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85`.
  Four upstream resource hashes and public native decoder bytes unchanged.
- BG781333 original/rendered permanentlink and11scoped grids; Fencer774904,
  Retaliation752293,Defender752292 rendered; originalParthenon and18exact public
  cards read. BGweb403 recovered in ordinaryChrome. ThreeFFXIAHset leads rendered
  empty thisturn,not reconstructed. Source placeholders/options/conflicts separate.
- ExactChango/Utu orNaegling/shield; actual Fencer/twohand/subjobtraits distinct.
  UsefulMP WAR99/DRK49 recovery/casting, not LastResort50. ActualWS grants/unlocks,
  usable/effectiveTP,MP,recast,target,current/maxHP explicit. Retaliation sustain
  receivesdamage and cannot proc shieldblocked attacks; Defender/Provoke activation
  distinct from sustained effects. No cap or HP-preserving chain certified.
- Presave **10 passed / 0 failed / 0 skipped in 0.86s**; focused **467 passed / 0 failed / 0 skipped in 29.76s**; full isolated native **1,281 passed / 0 failed / 0 skipped in 122.15s**. **27 independent readback checks passed**.
  Actualresource wholecandidate append-only preparation/save passed; exact
  whitespace/readback metadata is in the WARreadback packet.338byte backups and
  freshWAR-local realfile isolation/presave/logs under `.t7-war-checks/`.
- All397prior sets408revisions805sources, batches/amendments, allprior packets,
  RUN firstsave/lateBG history and WorldMap preserved. Existing dirtybranch
  `codex/sets-copy-fixes-review`, HEAD `8f91ca164bd6737a4ad87185656eb96fcc1d45d4`.

Remaining initial gaps: MNK7,THF8,BST11,DRG8,PUP10,DNC9. Actualqueue selects
**MNK**, zero Nexus recommendations, as the next unattempted initialjob.
`GEAR-GUIDE-T7-MNK-START.md` and `GEAR-GUIDE-T7-NEXT-JOB-PROMPT.md` are launch
documents only; no MNKresearch/authoring or followingchat created here.

Finish remaininginitialpasses FIRST,then secondpass across **ALL22jobs** for
issues with **ANYjob**. Notstarted. BRD11withdrawn encodings/successors/amendments
preserved; runtime retirement unimplemented. DRG0recommendations8gaps; every
declaredissue deferred,notresolved/waived. Noownership/bags,caps,currentBiS,
HPpreservation,human/frozen/live acceptance. Noextraagent,worktree,reset/stash/
clean/switch,concurrentintegration,productionreplacement,commit/push/build/install/
release/migration/gamecommand/Luaactivation/T8/T9. Windower/playerLua read-only;
no Luaexecution/inventoryloading. The owner redeems reset himself; no settingschange
or usagepurchase. **STOP AFTER WAR AND THE COPYABLE PROMPT.**

## Historical DRK state — preserved below

## Current state — DRK bounded candidate milestone, 2026-11-04

Nova completed the authorized bounded DRK initial pass directly; Vesper remained
unassigned. Read `GEAR-GUIDE-T7-DRK.md` and all four `catalog/gear-guide-t7-drk-*`
packets. **38 complete Nexus compositions span eight actual DRK priorities** in
declared contexts. Not complete job/tier/action coverage or production acceptance.

- Candidate397sets/408historicalrevisions/805sources;389effective recommendations
  versus400storedflags including11withdrawnBRD. Eight unresolved originals intact.
- Coverage225rows/165included/60gaps across7jobs/zeroN/A. Only8DRK rows changed.
  Resources699;hands40/v14; onlyAnguta20890 andMontante+1 21689 appended, all38prior
  records ASTidentical. Fourupstreamhashes/fingerprint and publicdecoder unchanged.
- Productionv1 SHA25654b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85.
  Fingerprint0c9d2cdb0e9f8b6ae7b029e3d9482d248e53aad4dd7e831e42bf057321c4cc78.
- OriginalBG and renderedPermanentlink770942(00:12,1July2026,Brahmsz),13grids,
  originalnode52/discussion223 and35independentpubliccards read. Webreader403
  recovered in ordinaryChrome. UnfinishedAbsorb,mixedEntropy cape/legs wording,
  FCweapon/waist omissions,Nihtaugment and Dreadgearlabels remain observations.
- FixedAnguta/Utu orMontante+1/Utu across idle/engaged/casting, fourWS and named
  JA overlays. ActualWS/gift/merit/trait/buff/target/MP/TP/recast and current/maxHP
  conditions explicit. Ratri castingDTincrease,DrainHPboostexpiry and Dreadcasting
  versus receivedmelee distinct; noHPpreserving chain,cap or survival certified.
- Presave10/0fail/0skip in1.35s;focused433/0fail/0skip in39.66s;
  fullnative1247/0fail/0skip in175.28s;26independentreadbackchecks passed.
  Actualresource wholecandidate preparation/save passed. Final whitespace results
  are recorded in the readbackpacket.330bytebackups plus tasklocal realfile
  isolation/presave/logs/readback under `.t7-drk-checks/`.
- All359prior sets370revisions754sources, batches/amendments, priorjobpackets,
  RUN firstsave/lateBG records, WorldMap and unrelatedcanonicalbytes preserved.
  Existingbranchcodex/sets-copy-fixes-review andHEAD8f91ca164bd6737a4ad87185656eb96fcc1d45d4.

Remaininggaps:BST,DNC,DRG,MNK,PUP,THF,WAR. WAR has no candidate sets and is selected
from the actualqueue for the NEXT initial pass; no WARresearch/authoring started.
`GEAR-GUIDE-T7-WAR-START.md` is its freshkickoff. Standalone launchprompt is
`GEAR-GUIDE-T7-NEXT-JOB-PROMPT.md`; deliver its exacttext in the finalresponse.
Do not create thatchat or automatically chain jobs in this DRKsession.

Finishremaininginitialpasses FIRST;then secondpass acrossALL22jobs to clear
issues withANYjob. Secondpass notstarted. BRD11withdrawnencodings/successors/
amendments preserved;runtime retirement unimplemented. DRG0recommendations8gaps;
all declaredissues deferred,notresolved/waived. Noownership/bags,HPpreservation,
caps/currentBiS,human/frozen/live gates cleared. Noextraagent,worktree,reset/stash/
clean/switch,concurrentintegration,productionreplacement,commit/push/build/install/
release/migration/gamecommand/Luaactivation/T8/T9. Windower/playerLua read-only;
no playerLuaexecution/inventoryloading. Noresetredemption/settings/usagepurchase.
**STOP AFTER DRK AND THE COPYABLE PROMPT.**

## Historical DRK kickoff and PLD baseline — preserved below


## Latest continuation decision — DRK in a new chat, then a copyable prompt

After PLD, the owner requested the next job in a new session and, when finished, a
prompt he can copy in the morning to launch the following job. DRK is selected
for the next bounded initial pass. Read `docs/GEAR-GUIDE-T7-DRK-START.md`.
This supersedes PLD's stop boundary for DRK only. Nova directly; Vesper unassigned;
existing checkout, no worktree/concurrent integration. Stop after DRK and delivery
of a next-job kickoff plus `docs/GEAR-GUIDE-T7-NEXT-JOB-PROMPT.md` and the exact
copyable prompt in the final answer. Do not automatically launch another job.
If DRK is incomplete/source-limited, the successor prompt must continue DRK and
state the unresolved work. The owner plans to use his banked reset himself; no reset
redemption, setting change or usage purchase is authorized here.

The all22job second pass remains later, after remaining initial passes. Preserve
BRD/DRG/all other declared issues as deferred, not resolved/waived. No production,
commit/push/build/install/release/migration/game/Lua orT8/T9 gate is waived.
The verified PLD baseline below remains the starting state, not a DRK result.


## Current state — PLD bounded candidate milestone, 2026-11-04

The owner authorized the bounded PLD pass after RUN in this new chat. Nova handled
PLD directly; Vesper remained unassigned. **27 complete Nexus compositions span
ten actual PLD priorities in declared contexts. Stop after PLD.** Read
`docs/GEAR-GUIDE-T7-PLD.md` and all four `docs/catalog/gear-guide-t7-pld-*` packets.

- Candidate **359 sets /370 historical revisions /754 sources;351 effective
  recommendations** versus362 stored flags including11withdrawnBRD encodings.
  Eight unresolved originals unchanged. Coverage225 /157included /68gaps across
  eight jobs /zeroN/A. Only ten PLD dispositions changed.
- Separate town/exposed MP recovery, three engaged targets, Savage/Atonement,
  JA/Flash, initiation/SIRD, self/received/resistant Phalanx, self/other/activeMajesty
  cures and EnlightII/Reprisal/Crusade overlays. All27 have16slot states and fixed
  exactNaegling21621/Priwen28648. No HP-preserving chain, lowHP cure trigger, cap,
  blockrate, stage/aftermath transfer or runtime lock certified.
- Original node482,12grids,46independentpubliccards; ordinaryChrome worked.
  Rendered BG Permanentlink780215 (00:35,4October2026,Alimere) read. Two Duban
  stages, wrong-ear Chev, liveFC+4/stale+3 and cure-label/model issues preserved.
- Resources670; hands38/v13, onlyPriwen28648 appended, all37prior records
  AST-identical. Four upstream resource hashes/fingerprint and decoder unchanged.
  Production v1 SHA25654b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85.
- Final validation: presave7 twice; focused443 in34.13s; fullnative1201 in149.45s;
  all0failed/0skipped.25independent readback checks and diff/newfile whitespace pass.
- All332earlier sets343revisions694sources, batches/amendments and RUN first-save/
  late-source history preserved.323pre-edit canonical byte backups, scripts,
  isolation/presave/test logs/readback under `.t7-pld-checks/`.
- Existing branchcodex/sets-copy-fixes-review and HEAD8f91ca164bd6737a4ad87185656eb96fcc1d45d4
  preserved, including WorldMap and all preexisting work/scratch. No extra agent,
  worktree, reset/stash/switch, commit/push/build/install/release, production
  replacement, migration, game command or Lua activation. Windower/playerLua
  read-only; no playerLua executed or inventory loaded.

**Sequence remains: finish remaining initial passes, then a second pass across
ALL22jobs to address issues with ANY job.** See `GEAR-GUIDE-T7-SECOND-PASS.md`.
That second pass has not begun. All declared issues remain explicit and deferred,
not waived/resolved. DRG remains0recommendations/8gaps; BRD11withdrawn encodings,
successors/amendments preserved; runtime retirement unimplemented. Initial
bounded milestones never certify complete job coverage or production acceptance.

No ownership/bags, HPpreservation, caps/totals/currentBiS, human/frozen/live gates
cleared. **STOP AFTER PLD.** No next job orT8/T9 started.

## Historical kickoff and RUN baseline — preserved below


## Latest continuation decision — PLD in a new chat; all-job second pass later

After RUN the owner requested a new chat for the next job and instructed: after the
initial job passes are finished, do a second pass to clear up issues with **any
of the jobs**. Begin bounded **PLD** using `docs/GEAR-GUIDE-T7-PLD-START.md`, then
stop after PLD. This supersedes RUN's stop boundary for PLD only. Nova directly;
Vesper unassigned; existing checkout, no worktree or concurrent integration.

The later review covers **all 22 jobs**, expanding the earlier BRD/DRG-only
follow-up framing. See `docs/GEAR-GUIDE-T7-SECOND-PASS.md`. Finish remaining
initial passes first; the second pass has not started. BRD/DRG issues remain
unresolved and deferred, not waived. DRG still has zero recommendations/eight
gaps. Initial bounded milestones are not claims of complete job coverage.
All production, T8/T9 and human/frozen/live gates remain in place.

## Current state — RUN bounded candidate milestone, 2026-11-04

The owner requested the next T7 job after COR. RUN is next in the adjustable queue.
Nova handled this job directly; Vesper remained unassigned. **20 Nexus-authored,
composition-verified RUN recommendations span nine actual coverage rows in
declared contexts. Stop after RUN.** Read `docs/GEAR-GUIDE-T7-RUN.md` and all four
`docs/catalog/gear-guide-t7-run-*` packets. No subsequent job or T8/T9 started.

- Candidate **332 sets / 343 historical revisions / 694 sources; 324 effective
  recommendations**. Generic 335 stored verified flags include eleven withdrawn
  BRD encodings. Eight unresolved originals and all previous 312 sets / 323
  revisions / 629 sources, successors, amendments and batches remain unchanged.
- Coverage **225 rows / 147 included / 78 gaps across nine jobs / zero N/A**.
  Only nine RUN dispositions changed. Included is bounded context coverage,
  not every tier, action, rune, recipient, encounter or weapon stage.
- Separate DT and native MP recovery idle; balanced/DT/accuracy engaged;
  unlocked Dimidiation versus base Lionheart Resolution; enmity JA versus Flash;
  initiation versus SIRD completion; Temper skill, self Phalanx, Refresh and
  Crusade; Vallation/Valiance, Gambit/Rayke and Tenebrae Vivacious Pulse contexts.
  Exact unaugmented Aettir/Refined Grip or Utu; no Epeolatry, Oboro augment,
  rank, aftermath, HP-preserving chain or automatic defensive lock credited.
- Original node397 and 20 selected final-grid observations; 43 independently
  read public cards. Wrong-ear Erilaz, repeated macro alternatives, final Gurebu
  versus earlier two-Stikini ring2, Herculean/Nyame header and source model totals
  remain observations. No numeric caps or current-BiS result adopted.
- **Ordinary Chrome recovered after the owner confirmed settings ON and Nova reset
  the cua session.** Original BG guide and rendered Permanent link **781614**
  read successfully. The late 65th source append preserves all first-save RUN
  revisions and their historical access-state statements; observation and
  definition packets explicitly supersede that earlier access limitation.
- Detached resources **626**, preserving all 586 prior records/descriptions.
  Hands **37 / hands.2026-11-04.v12**: prior 34 AST-identical; only independently
  reviewed Aettir20761, RefinedGrip21417 and baseLionheart21694 appended.
  Four upstream hashes/fingerprint and public decoder unchanged. Production v1
  SHA256 remains `54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85`.
- Presave **7 passed / 0 failed / 0 skipped in 1.07s**, repeated before late BG
  save **7 passed in 0.84s**. Focused **406 passed / 0 failed / 0 skipped in
  29.69s**. Full isolated native **1,164 passed / 0 failed / 0 skipped in
  140.75s (2:20)**. After semantic-neutral duplicate test-list cleanup, affected
  cases **72 passed / 0 failed / 0 skipped in 5.76s**. **25 independent readback
  checks** and final whitespace/diff checks passed. Initial focused 93 passed /
  1 stale global job-count failure corrected; no assertion or validator weakened.
- 315 canonical byte backups, hashes, original status/HEAD, authoring scripts,
  fresh real-file isolated launcher, presave and readback under `.t7-run-checks/`.
  Existing branch `codex/sets-copy-fixes-review`, HEAD
  `8f91ca164bd6737a4ad87185656eb96fcc1d45d4`, World Map, all tracked/untracked work
  and scratch preserved. No worktree, concurrent integration or extra agent.

**Deferred plan remains the owner's: finish remaining initial job passes first,
then return to BRD/DRG issues.** Neither issue is resolved or waived. DRG remains
incomplete: zero recommendations, all eight rows gaps. Preserve eleven withdrawn
BRD records/successors/amendments. Runtime retirement remains unimplemented;
this partial candidate must not replace production.

Offline validation does not establish ownership/bags, HP/MP preservation, live
switching, numeric caps/totals, current BiS, complete job coverage or human/frozen/
live acceptance. No commit/push/build/install/release, production replacement,
migration, game command or Lua activation. Windower/player Lua remained read-only.
**Stop after RUN.** A later next-job request can select PLD from the queue.

## Historical COR baseline — preserved below

## Current state — COR bounded candidate milestone, 2026-11-04

The owner requested the next job in a new session after BLU; the COR start handoff
bounded that authorization to COR only. Nova handled it directly; Vesper stayed
unassigned. **29 Nexus-authored, composition-verified COR recommendations span
eleven actual coverage rows in declared contexts. Stop after COR.** No next job
or T8/T9 is authorized. Read `docs/GEAR-GUIDE-T7-COR.md` and all four
`docs/catalog/gear-guide-t7-cor-*` packets before any continuation.

- Candidate **312 sets / 323 historical revisions / 629 sources; 304 effective
  recommendations**. Generic 315 stored verified flags include eleven withdrawn
  BRD encodings. Eight unresolved originals, all prior 283 sets / 294 revisions /
  570 sources, successors, amendments and batches remain unchanged.
- Coverage **225 rows / 138 included / 87 gaps across 10 jobs / zero N/A**.
  Only eleven COR rows changed. Included means the declared bounded contexts;
  all tiers, weapon stages/aftermaths, rolls and utility are not certified.
- COR separates DT and useful COR/WHM MP idle; three engaged targets; normal /
  accuracy / active-Triple-Shot completion; physical and magical/hybrid ranged
  and melee WS; initial roll / Double-Up and four JA snapshots; damage / elemental
  window / Light sleep / Dark dispel / TP Quick Draw; three actual Flurry preshot
  states. Exact base Fomalhaut 21485 / Chrono 21296, Naegling / Tauret / Nusku and
  COR99/NIN49 usable DW or /WAR49-/WHM49 shield contexts remain explicit.
- Original node326 and 19 grids read in ordinary Chrome; 8 BG rendered Permanent
  links verified; 31 exact public cards read. Historical357016 access recovered.
  Reversed Savage weapons, right-ear QD error, cape labels, unspecified Earp,
  QD/TS recast and elemental-bonus conflicts retained. No private-server evidence.
- Detached resources **586**, preserving 560 prior records/descriptions.
  Hands **34 / hands.2026-11-04.v11**: prior 33 AST-identical, only reviewed
  Tauret21565 appended. Four upstream resource hashes/fingerprint and public
  decoder bytes unchanged. Production v1 SHA256 remains
  `54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85`.
- Presave **10 passed / 0 failed / 0 skipped in 0.98s**; focused **374 passed /
  0 failed / 0 skipped in 23.50s**; actual-resource whole-candidate append-only
  preparation/save and **26 independent readback checks passed**.
  Full isolated native: **1,132 passed / 0 failed / 0 skipped in 128.09s (2:08)**.
  Final diff and new-file whitespace checks passed. First sandboxed full run had
  1,130 passes / 2 junction/loopback failures; both unchanged cases passed natively
  before the clean full rerun. No assertion was weakened.
- Backups of 309 canonical files, hashes, branch/HEAD/status, independent literal
  copy checks/marker, authoring and count scripts, launcher and readback are in
  `.t7-cor-checks/`. Tests use fresh COR-local TEMP/TMP/VN_DATA_DIR/basetemp,
  fictional discovery and disabled inventory seeding. Existing branch
  `codex/sets-copy-fixes-review`, HEAD
  `8f91ca164bd6737a4ad87185656eb96fcc1d45d4`, World Map and all previous work/scratch
  remain preserved. No worktree or concurrent integration.

**Deferred plan remains the owner's: finish remaining initial job passes first,
then return to BRD/DRG issues.** Neither issue is resolved or waived. DRG remains
incomplete with zero recommendations and all eight rows gaps. Preserve eleven
withdrawn BRD records, corrected successors and amendment histories. Runtime
retirement remains unimplemented; partial candidate must not replace production.

Offline checks do not establish ownership/bags/ammo readiness, live switching,
current BiS, numeric caps/totals, complete job coverage or human/frozen/live
acceptance. No commit/push, build/install/release, production replacement, real
migration, game command or Lua activation. Windower/player Lua remained read-only.
No extra agent/Vesper setup or architecture interview. **Stop after COR.**

## Historical BLU baseline — preserved below

## Current state — BLU bounded candidate milestone, 2026-11-04

The fresh BLU kickoff authorized only this bounded job after SMN. Nova handled
BLU directly; Vesper remained unassigned. **17 Nexus-authored composition-verified
targets cover eleven actual BLU rows in declared contexts.** Read
[BLU report](GEAR-GUIDE-T7-BLU.md) and four `docs/catalog/gear-guide-t7-blu-*`
packets. This does not certify all spells/traits/tiers or job completion.
**Stop after BLU; no subsequent job or T8/T9 was started or authorized here.**

The owner's deferred plan remains: finish the remaining initial job passes, then
return to BRD and DRG issues. Deferral is not resolution or waiver. **DRG remains
incomplete, zero recommendations and eight gaps.** All eleven withdrawn BRD
encodings, corrected successors and amendment history remain unchanged; runtime
retirement is unimplemented and the partial candidate must not replace production.

- Candidate **283 sets /294 historical revisions /570 sources;275 effective
  recommendations**. Generic286 stored verified flags include the eleven withdrawn
  BRD encodings; eight unresolved originals and all prior266 sets/277 revisions/
  508 sources, source amendments and batches preserved.
- Coverage **225 /127 included /98 gaps across11 jobs /zero N/A**. Only eleven
  BLU row dispositions changed. Physical/magical/hybrid WS, ordinary/CA+Efflux
  Sinker, free/burst Spectral Floe, spell accuracy versus self skill, Magic Fruit,
  general versus blue precast and separate idle/engaged purposes stay scoped.
- Every target declares all16 slots and requires explicit usable Dual Wield from
  actually learned/set **Delta Thrust + Barbed Crescent**, plus its named ordinary
  action or engaged Erratic Flutter. No gifts/ML/mastered Zahak model or other
  spell/trait/buff stats imported as equipment; actual target/recipient/TP/MP,
  affinity/Efflux/burst/haste/access conditions explicit. Fixed base Naegling/
  Sakpata/Maxentius/Bunzi, no Tizona/Thibron/prime stage/aftermath inferred.
- **Ordinary Chrome worked**, recovering historical idle leads250766/385968 and
  BG reader403. Rendered Permanent links verified BG772441, Rosmerta568490 and
  traits751925.16 original grid observations/four guide observations preserve
  competing magic legs/cure necks, repeated Reaving ring2, wrong-ear JSE and
  reversed standard TP main/sub, sparse slots and source maximum/rank unknowns.
- **42 independent public cards /39 new selected IDs**. Detached resources**560**,
  all prior521 identities/descriptions preserved. Hands**33 /hands.2026-11-04.v10**:
  only exact Bunzi22041 appended; prior32 AST-identical. Fingerprint/four upstream
  resource hashes/public decoder hash unchanged. No inferred hand types.
- Presave independent literal fictional-copy **9 passed /0 failed /0 skipped in
  0.98s** before actual-resource prepare/save. Focused **326 passed /0 failed /
  0 skipped in23.13s**; full isolated native **1084 passed /0 failed /0 skipped
  in126.12s**. **25 independent readback checks** and **git diff --check passed**.
  Draft foot IDs corrected and ineligible Moonlight ring rejected before save;
  eligible Gelatinous+1 used. No invalid BLU revision saved, no validator relaxed.
  Earlier tests change only global counts/authored-job lists, independently audited.

Production v1 SHA256 unchanged:
`54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85`.
Resource fingerprint unchanged:
`0c9d2cdb0e9f8b6ae7b029e3d9482d248e53aad4dd7e831e42bf057321c4cc78`.
Branch `codex/sets-copy-fixes-review` /HEAD**8f91ca164bd6737a4ad87185656eb96fcc1d45d4**
preserved, including existing World Map and all tracked/untracked work/scratch.
302 pre-edit byte backups/hash manifest and fresh real-file isolated launcher,
authoring and readback under `.t7-blu-checks/`. No concurrent integration/worktree.

Unclaimed: every progression tier/spell/trait/haste bracket, Tizona/Almace/Sequence/
Thibron/prime stages/aftermaths, further WS, White Wind/current-maxHP and received
potency, Diffusion/UL/UW/Azure Lore/Convergence, dedicated TP-drain/Unbridled/learning/
breath/tanking/subtle-blow/movement/subjob utility. No caps, totals, ownership,
bags, live switching, current BiS or human/frozen/live acceptance. No architecture
interview, extra agent/Vesper setup, commit/push/build/install/release, production
replacement, real migration, game command or Lua activation. Windower/player Lua
read-only. **Stop after BLU.** Earlier checkpoints below are historical.

---

## Historical continuation instruction — BLU next, BRD/DRG deferred

After SMN, the owner requested the next job in a new session and said to return to
BRD and DRG issues **after finishing all initial job passes**. The next queue job
is **BLU**. Read `docs/GEAR-GUIDE-T7-BLU-START.md`: it authorizes only the bounded
BLU batch in the existing checkout, then stop. Nova handles it directly; Vesper
remains unassigned. This supersedes the SMN stop below for BLU only.

BRD/DRG issues are deferred, not resolved or waived. Preserve eleven withdrawn
BRD encodings and their successors; runtime retirement is still unimplemented.
DRG still has zero recommendations and eight gaps. Keep both follow-ups visible
until the initial remaining-job passes are finished. Existing production,
deployment, T8/T9 and human/frozen/live gates remain unchanged.

## Previous state — SMN bounded candidate milestone, 2026-11-04

The fresh SMN kickoff authorized this job after the DRG checkpoint. Nova handled
SMN directly; Vesper remained unassigned. **14 Nexus-authored composition-verified
SMN targets cover eleven actual rows in declared bounded contexts.** Read
[SMN report](GEAR-GUIDE-T7-SMN.md) and its four `docs/catalog/gear-guide-t7-smn-*`
packets. This is not every SMN action/tier or complete gameplay coverage.
**DRG remains incomplete: zero recommendations, all eight DRG rows still gaps.**

- Candidate **266 sets /277 historical revisions /508 sources;258 effective
  recommendations**. Generic269 stored flags include eleven withdrawn BRD
  encodings; all successors, eight unresolved originals, prior252 sets/263
  revisions/453 sources and amendments/batches preserved. Runtime retirement
  remains unimplemented; the partial candidate must not replace production.
- Coverage **225 /116 included /109 gaps across12 jobs /zero N/A**. Only eleven
  SMN dispositions changed, within the reported ordinary-avatar/base checkpoints.
  Full engaged/master melee, special-ability/burst/aftermath operation, healing/
  enfeebling Wards and all variants remain unclaimed. No source access error is N/A.
- Physical multihit/single/accuracy, magical/accuracy, Flaming Crush, skill Ward,
  recast with Favor versus summoning precast, master DT/MP idle, perpetuation,
  pet durability and one master Retribution. All16 slots explicit; Seraphicaller
  retained even in precast/WS; right-ear Beckoner base only. Actual avatar/pact/
  spell/WS access, pet TP/merits, Favor state and Baayami Su3/500JP prerequisites
  explicit. Master and pet effects remain distinct; no net MP/recast/caps invented.
- **Ordinary Chrome works in this SMN session**, recovering BG reader403 and
  some FFXIAH reader failures. Normal routes and rendered Permanent links confirm
  BG772456/Heretical636075/Campestres568479. No security bypass; prior DRG browser
  limitation is historical. Node380/17 grids/four guide observations retain source
  omissions, competing physical hands/feet, illegal Nirvana/Opashoro sub pair,
  generic augment unknowns and old-versus-new prose. Manual observations, not HTML.
- **34 independent public cards**, including32 new selected IDs. Resources**521**,
  prior489 identities/descriptions preserved; fingerprint/four upstream hashes
  unchanged. Hands**32 /hands.2026-11-04.v9**: append exact Espiritus21149,
  Gridarvor21174, Vox19058; prior29 AST-identical. No name-inferred hand types.
- Final independent literal fictional-copy presave **7 passed /0 failed /0 skipped
  in1.11s**; actual-resource prepare/save passed. Final focused **293 passed /
  0 failed /0 skipped in17.65s**; full isolated native **1051 passed /0 failed /
  0 skipped in131.01s**. **22 independent readback checks** and `git diff --check`
  passed. Draft ineligible glove rejected before save; test-only helper API error
  corrected before final checks. Existing-job tests update only global counts/lists.

Production v1 SHA256 remains
`54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85`.
Branch `codex/sets-copy-fixes-review` /HEAD**8f91ca164bd6737a4ad87185656eb96fcc1d45d4**
preserved.295 byte backups/hash manifest, fresh isolated real-file launcher and
independent readback: `.t7-smn-checks/`. All earlier scratch/work retained.
No commit/push/build/install/release/production replacement, migration/game/Lua
activation, extra-agent setup, worktree or concurrent integration. Windower/player
Lua read-only. Offline checks are not ownership/current-BiS/human/frozen/live acceptance.
**Stop after SMN. No other job or T8/T9 is authorized by this batch.**

---

## Previous state — DRG evidence checkpoint, 2026-11-04

**DRG authoring is incomplete: zero new recommendations; all eight DRG rows remain
gaps.** Read [the DRG report](GEAR-GUIDE-T7-DRG.md) and its four `docs/catalog/gear-guide-t7-drg-*`
packets. Nova handled this directly; Vesper remained unassigned. The fresh DRG-only
authorization superseded the old NIN stop boundary for DRG only. No other job/T8/T9 started.

Candidate unchanged: **252 sets /263 revisions /453 sources;244 effective recommendations**.
Generic255 stored flags still include eleven withdrawn BRD encodings; all successors,
eight unresolved originals, amendments and historical records remain byte-identical.
Coverage **225 /105 included /120 gaps across13 jobs /zero N/A**. Resources489,
hand registry29 /hands.2026-11-04.v8 unchanged. Production v1 hash unchanged.

Original node182, four Ryu jump grids, four2026 niche grids and September2026
Sigurd discussion read through the web reader. Nine table observations include two
conflicting Arke402152 responses; no upstream ordering/currency established.
Spirit/Soul enmity correction preserved. No source numeric caps/ranks/cape summaries
promoted.27 local DRG item leads are explicitly resource-only, not independently
public-card verified. Empty definitions packet reconciles every actual DRG row.

BG returned403. Ordinary Chrome retry reports local browser use disabled in Work
settings; native minimized-window/activation fallback also failed. No BG revision
or Permanent link read is claimed and no security verification bypass occurred.
Access request presented while independent work continued; no answer received at
checkpoint writing. No unsupported DRG composition, hand record or augment saved.

Fresh focused **194 passed /0 failed /0 skipped in8.35s**; full isolated native
**1025 passed /0 failed /0 skipped in120.08s** on the actual checkout. Whole
actual-resource preparation,17 independent resource/history/protected-input
readback checks and `git diff --check` passed. Offline preservation validation
is not DRG recommendation, human/frozen/live or current-BiS acceptance.

Actual preserved HEAD is **8f91ca164bd6737a4ad87185656eb96fcc1d45d4**, already
advanced by the existing World Map commit beyond the kickoff's historical5657f209.
Branch unchanged. Backups of277 files/hashes and fresh real-file test/readback
workflow: `.t7-drg-checks/`. No preexisting source/test/tool/catalog edits; only
this handoff and evidence status updated, with new DRG documentation artifacts.
All scratch retained. No commit/push/build/install/release/production replacement,
migration/game/Lua activation or concurrent integration. Windower read-only.

**Stop at DRG.** Continue only its incomplete evidence/authoring work once original
source access is available; no another job/T8/T9 authorization. Runtime retirement
remains unimplemented and the partial candidate must not replace production.

---

## Previous state — NIN milestone, 2026-11-04

The fresh NIN kickoff authorized this bounded batch after SAM. Nova handled NIN
directly; Vesper remained unassigned. **NIN now has30 separately attributed,
composition-verified Nexus recommendations across its eleven actual coverage
rows in bounded contexts.** Read [the NIN report](GEAR-GUIDE-T7-NIN.md) and its
observations/definitions/item/readback packets. Earlier reports remain historical.

- Candidate **252 sets /263 historical revisions /453 sources**. **244 effective
  recommendations**: WHM23/SCH28/BLM22/RDM38/GEO17/BRD28/RNG30/SAM28/NIN30.
  Generic255 stored verified flags still includes eleven withdrawn BRD initial
  encodings. Eight unresolved originals and runtime-retirement limitation remain.
  Do not publish this partial candidate to production.
- Coverage **225 /105 included /120 gaps across13 remaining jobs /zero N/A**.
  Only eleven NIN dispositions changed. All prior222 sets/233 revisions/396
  sources, both amendment trails and every earlier authoring batch unchanged.
- **489 resources**, retaining all456 earlier records/descriptions; all489 match
  actual installed public resources. Four upstream hashes/fingerprint unchanged.
  Hand registry **29 /hands.2026-11-04.v8**; prior26 AST-identical. Exact Heishi20977,
  Gokotai21922 and Kunimitsu21925 appended after independent public Katana/ID/type/
  slot/job checks. Explicit usable native Dual Wield required beyond job strings.
- Eight engaged snapshots distinguish Balanced/DT/Accuracy with supported versus
  low-support DW gear, plus Innin/Yonin positional/elapsed-time contexts. Six
  physical WS cover Ten/overflow/night/Shun/Jin/Ku; four hybrid Chi/To/Teki/accuracy;
  six ninjutsu potency/accuracy/enfeebling/burst/Futae; three Utsusemi/utility;
  three DT/MP recovery/night-movement idle. Every16 slots explicit. Right-ear
  Hattori, actual spell/WS/tools/JP/ability/time access, two Stikini copies and
  weapon-swap TP/aftermath loss remain explicit. No caps or gameplay guarantees.
- Original retired node35 read,2020 gear/2021 retirement retained. BG772448 direct
  reader/PHP route failed but normal Chrome article succeeded and Permanent link
  confirmed772448. It now contains ninjutsu/TP beyond the kickoff's narrower WS
  summary. Blanket Hitaki-exclusion note conflicts with displayed Savage/Aeolian
  Hitaki offhands; both retained. Model ML30/TP/merit/buff/rank/cape assumptions
  are not Nexus facts. Finans780098 (October1,2026) independently supports casting/
  ninjutsu/utility/TP, with its own ML50/max-augment/SamRollXI/cap assumptions.
- Six guide/model observations and16 selected original grids preserve source
  omissions, alternatives, generic cape unknowns and conflict.35 independent
  public cards include33 new IDs plus Reiki/Stikini. No explicit current idle/
  Refresh guide grid in inspected sources; those assemblies are independently
  Nexus-authored from public base defense/recovery effects. Source provenance
  gap stays visible. No raw HTML/full DOM capture or player Lua/inventory used.
- Before save,13 independent literal fictional-copy tests passed (0 failures/
  skips,0.85s). Separate20/10 stats, combined/repeated parts and native punctuation
  checked. Exact cape rolls separately authored; no arbitrary source cape totals.
  NyameB has no invented rank for WS; base defense/MAB remains base. Initial draft
  SAM-only ammo/earring rejected before save and corrected to eligible NIN items.

Focused final **211 passed /0 failed /0 skipped in10.82s**. Full isolated native
**989 passed /0 failed /0 skipped in124.52s (2:04)**. Whole actual-resource
preparation, independent history/resource/protected-input readback and
`git diff --check` passed. First focused run210 passed/one stale represented-job
count failed; that count alone corrected. Prior evidence assertions retained;
older test updates affect only global counts/job lists. Only documentation and
readback metadata followed full validation; no candidate/core/UI/test/tool edits.

Backups/hash manifest, real-file launcher and fictional fixtures:
`.t7-nin-checks/`. Fresh NIN-local TEMP/TMP/VN_DATA_DIR/basetemp; installed discovery
redirected to fictional resources and inventory seeding disabled. Explicit native
Python3.14, no player data. All earlier scratch/tracked/untracked work preserved.
Branch/HEAD unchanged codex/sets-copy-fixes-review /5657f209. Production v1 SHA256:
54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85.

No extra-agent/Vesper task, architecture interview, reset/stash/clean, branch
switch/worktree, commit/push, build/install/release, production replacement,
migration, game command or Lua activation. Windower/player files stay read-only.
T8/T9 and human/frozen/live gates remain. NIN every tier/haste/debuff/weapon,
Hitaki/prime/mythic/relic/empyrean/aftermath, remaining WS/ranged/enmity/utility
and complete live transitions remain unclaimed, not N/A. **Stop after NIN;
no next job has been started or implicitly authorized.**

---

## Previous state — SAM milestone, 2026-11-04

The fresh SAM kickoff authorized the next bounded batch after RNG, superseding
its older stop boundary for SAM only. Nova handled it directly; Vesper remained
unassigned. **SAM now has28 composition-verified Nexus recommendations across its
eight tracked priorities in bounded declared contexts.** Read
[the SAM report](GEAR-GUIDE-T7-SAM.md), its observations/definitions/item/readback
packets and both unchanged amendment trails before using this partial candidate.

- Candidate **222 sets /233 historical revisions /396 sources**. **214 effective
  recommendations**: WHM23/SCH28/BLM22/RDM38/GEO17/BRD28/RNG30/SAM28. Eight original
  unresolved revisions and eleven withdrawn BRD initial encodings remain intact.
  Generic225 stored verified flags includes withdrawn records; runtime retirement
  remains unimplemented. Do not publish this partial catalog to production.
- Coverage **225 /94 included /131 gaps across14 remaining jobs /zero N/A**.
  Only eight SAM dispositions changed. Every prior194 sets/205 revisions/345 sources,
  both amendment trails and prior authoring batches remain unchanged.
- **456 detached resources**, all matching actual installed resources. Prior437
  records/descriptions and upstream hashes/fingerprint unchanged. Hand registry
  **26 /hands.2026-11-04.v7**; previous22 AST-identical. Exact Masamune21956,
  Dojikiri21025, Shining One21883 and Utu22212 appended after public ID/type checks.
- SAM has6 engaged Balanced/DT/Accuracy snapshots for exact Masamune/Dojikiri;
  12 physical WS including Fudo accuracy/overflow and Sekkanoki/Sengikori/Meikyo/
  Hagakure contexts;4 hybrid Jinpu/Koki/Goten/Sengikori;4 Leg Sweep/Ageha/Meditate/
  Third Eye utility; DT Idle and useful SAM/WHM Refresh Idle. Every16 slots explicit.
  Hasso/Seigan mutually exclusive; actual buffs, WS unlocks, TP/MP and ability state
  are prerequisites. No cap/haste/x-hit/landing/damage/current-BiS claim.
- Original BG748054 succeeded in Chrome after reader403; October2025 WIP remains
  explicit.29 grids and27 independently read public item cards preserved as manual
  transcriptions/paraphrases, never raw HTML/full DOM captures. Node125 historical
  prose differs from its independently changing embedded grids.365423 has conflicting
  hand cells;337750/353089/353090 are empty. PDT365416 title/selected armor conflict
  and Regen319759 ordered duplicate/conflicting cells remain unresolved. Regen is
  not Refresh. MDT/Enmity leads researched, not promoted to capped tanking claims.
- Recent403330 explicitly links old Masamune19406 DMG97, not21956. The2026 grip
  discussion remains conditional on attack/PDL/buffs, and the July Ampulla experiment
  was abandoned. Contemporary utility examples remain separate from damage WS.
  Nexus Ageha replaces Hoxne variable Mastery Rank and Murky pet-macc with declared
  Dignitary/second Stikini choices; no master macc inferred from pet lines.
- Before save,7 independent literal fictional-copy augment checks passed with zero
  failures/skips in0.96s. Separate20/10 stat parts, native combined strings and
  punctuation retained; resin PDT is `Phys. dmg. taken-10%`. Nyame B has no invented
  rank. Two Stikini copies and right-ear Kasuga placement explicit. No player data.

Focused: **187 passed /0 failed /0 skipped in9.30s**. Full isolated native:
**965 passed /0 failed /0 skipped in121.84s (2:01)**. Whole actual-resource
preparation, independent history/resource/protected-input readback and
`git diff --check` passed. Only documentation followed the full run; no catalog,
core/UI/test/tool changes followed. First focused run184 passed/3 stale count-or-job
list assertions failed; those expectations alone corrected without weakening evidence.

Backups/hash manifest and real-file launcher: `.t7-sam-checks/`. Fresh SAM-local
TEMP/TMP/VN_DATA_DIR/basetemp, fictional discovery and disabled inventory seeding.
All earlier scratch/tracked/untracked work preserved. Branch/HEAD unchanged
codex/sets-copy-fixes-review /5657f209. Production v1 SHA256 unchanged:
54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85.

No extra agent/Vesper, reset/stash/clean/branch switch/worktree, commit/push,
build/install/release, production replacement, migration, game command or Lua
activation. Windower/player files read-only. T8/T9 and human/frozen/live gates
remain. SAM prime/mythic/relic/bow/all tiers, capped attack/PDL/aftermath/Samurai
Roll/x-hit, broad enmity/casting/utility and live transitions remain unclaimed,
not N/A. **Stop after SAM; no next job has been started or implicitly authorized.**

---

## Previous state — RNG milestone, 2026-11-04

The owner approved BRD and authorized the next bounded RNG batch in this chat. That
superseded the older stop-at-BRD instruction for RNG only. Nova handled RNG
directly; Vesper remained unassigned. **RNG now has30 composition-verified Nexus
recommendations across its ten tracked priorities**, in bounded exact base REMA
ranged/ability/Flurry/aftermath, sword/shield and MP-subjob recovery contexts.
Read [the RNG report](GEAR-GUIDE-T7-RNG.md), its observations/definitions/item
packet, and the unchanged BRD augment-amendment trail before using the candidate.

- Candidate: **194 sets /205 historical revisions /345 sources**. **186 effective
  current compositions** (WHM23/SCH28/BLM22/RDM38/GEO17/BRD28/RNG30). Eight original
  unresolved revisions remain unchanged. Generic service summary counts **197
  stored verified flags**, including the eleven withdrawn initial BRD encodings.
  Runtime retirement behavior remains unimplemented; this partial candidate must
  not be published to the production picker.
- Coverage: **225 rows /86 included /139 gaps across15 remaining jobs /zero N/A**.
  Only ten RNG dispositions changed. All prior164 sets/175 revisions/278 sources,
  both amendment trails and prior authoring batches remain unchanged.
- **437 detached resources**, preserving all380 prior records/descriptions.
  All437 match actual installed resources. Upstream hashes/fingerprint unchanged.
  Hand registry **22 /hands.2026-11-04.v6**: prior19 AST-identical, exact Perun+1
  20805/Malevolence20595/Nusku26421 appended after public type/slot/skill checks.
- Source BG689561 was successfully read in ordinary Chrome; footer October4,2023,
  currency unknown. All35 original grids preserve omissions, max-augment preamble,
  partial accuracy/Double Shot/True Shot overlays and source cape conflicts. The
  melee TP/Misc headings are empty; Nexus assemblies are separately attributed.
  Browser records are manual transcriptions/paraphrases, not raw HTML/DOM captures.
  All57 new selected resource IDs had independent public base-card reads.
- Six preshot states distinguish absent Flurry/I/II and exact Fomalhaut versus
  Gastraphetes. Physical/magical/hybrid WS, active Double Shot/Barrage and exact
  mythic versus empyrean aftermath are separate. No buff, rank, timing, numeric
  cap, hit rate, projectile count, x-hit build or full effect coverage certified.
- All selected ranged ammo is expendable and family-compatible by independent
  batch review; skill26 alone cannot distinguish bullet/gun from bolt/crossbow.
  No general ammo-safety evaluator or runtime guard was implemented. Supply from
  a different weapon, Dispense cooldowns, TP-loss/aftermath and rare stat ammo
  remain explicit. Melee/idle ammo is deliberately empty; Velocity Shot off for
  melee. Su3 and right-ear access are explicit where applicable.
- Strict fictional-copy tests ran **before save**. Taeon Snapshot10 is two
  decoded5 parts from separate Leaf/Dusk rolls, unlike the one-part Belenus cape
  Snapshot10. Capes preserve separate stat20/10, combined stat strings and native
  punctuation. Nyame B and other paths have no invented rank. No player data/Lua
  was used to check augments.

Focused final suite: **173 passed /0 failed /0 skipped in7.83s**. Full isolated
native suite: **951 passed /0 failed /0 skipped in121.95s (2:01)**. Whole actual-resource
preparation, independent history/resource/protected-input readback and
`git diff --check` passed. No core/UI/test/tool changes followed the full run.
The first focused run had171 passes/two old coverage-list assertions needing RNG;
only those test expectations were corrected. No prior evidence assertion weakened.

Backups/hash manifest and real-file launcher: `.t7-rng-checks/`. Full tests use
fresh task-local TEMP/TMP/VN_DATA_DIR/basetemp, redirected fictional discovery and
disabled inventory seeding. Existing scratch and every earlier tracked/untracked
artifact remain preserved. Branch/HEAD remains codex/sets-copy-fixes-review /
5657f209. Production v1 SHA-256 unchanged:
54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85.

No subagent/Vesper task, reset/stash/clean/branch switch/worktree, commit/push,
build/install/release, production replacement, migration, game command or Lua
activation. Windower/player files read-only. T8/T9 and human/frozen/live gates
remain. Unclaimed RNG variants include every tier, prime/Su5/throwing, ranked
weapons/True Shot, dual wield/Kraken, Evisceration/Aeolian, broader utility and
complete live weapon/TP/MP/ammo transitions. These are bounds, not N/A dispositions.
**Stop after RNG; no next job has been started or implicitly authorized.**

---

## Previous state — BRD milestone, 2026-11-04

The owner requested the next T7 batch in this fresh session. Nova handled BRD directly;
Vesper remained unassigned. **BRD has 28 effective composition-verified Nexus
recommendations across its nine tracked priorities**, in bounded Kali/shield
song, exact instrument/access, MP-subjob recovery and BRD/WAR99/49 sword/shield
contexts. Read [the BRD report](GEAR-GUIDE-T7-BRD.md) and its augment-amendment
packet before using or continuing this candidate.

- Candidate: **164 sets /175 revisions /278 sources**. Effective current
  compositions: **156** (WHM23, SCH28, BLM22, RDM38, GEO17, BRD28).
  **Eight original unresolved revisions** remain unchanged.
- BRD has **39 immutable revision records**, not 39 different recommendations:
  28 initial records plus 11 corrected version-order2 successors. Eleven initial
  strict augment encodings used presentation totals/punctuation and are withdrawn
  from effective recommendations. All initial records remain intact and linked
  in `authoring_amendments`; use the explicit successors. The generic service
  summary counts **167 stored verified flags**, including those eleven withdrawn
  initial records; it does not interpret retirement metadata at runtime. This
  partial candidate must not be published to the production picker.
- Coverage: **225 rows /76 included /149 gaps across 16 remaining jobs /zero
  N/A**. Only nine BRD dispositions changed; every non-BRD coverage row survives.
- All pre-BRD **136 sets /136 revisions /218 sources**, all earlier amendments
  and authoring batches remain unchanged. Additional batch hashes also preserve
  all 164 revision records and 277 sources present before augment corrections.
- **380 resource records**, preserving all previous343 descriptions/records.
  All380 match actual installed resources. Four upstream hashes and resource
  fingerprint remain unchanged. Hand registry **19 entries /hands.2026-11-04.v5**:
  only exact Kali20599 appended; prior18 entries remain AST-identical.
- Ten ordered original macro transcriptions, hashed guide observations, 37 public
  base-card checks, exact BG stage/access locators, definitions, eleven correction
  mappings and independent readback are in `docs/catalog/gear-guide-t7-brd-*`.
  Browser records are manual transcriptions/paraphrases, **not raw HTML/full DOM
  captures**. Reader failure responses are retained separately.
- BG Community Bard Guide revision781483 was successfully read in ordinary
  Chrome; observed footer October30,2026. Briko355 remains historical2022.
  Reader403/table failures were resolved through ordinary Chrome without settings
  changes. Briko image-only swaps were not claimed read; independent BG text and
  exact cards support the song-family recommendations. Currency stays unknown.
- Exact level99 horn/harp IDs prevent stage confusion. Capacity, potency, dummy
  maintenance and instrument-locked Honor March are separate. Mousai including
  NQ requires Su3/500 BRD JP; Blurred Harp+1 requires Su2/100 BRD JP. Missing
  local HQ identities use explicit public NQ checkpoints without HQ effects.
- FC/TP/WS Linos and cape copies have separate exact augment-part requirements;
  Nyame Path B has no inferred rank. Decoded punctuation and separate stat20+10
  parts were checked by read-only public Windower library inspection, never Lua
  execution/player inspection. Tests verify legitimate fictional copies match
  successors while summary totals do not. Sibyl Scarf citizenship Refresh is
  excluded; no TP-safe ammo/instrument transition or effective cap is certified.

Final focused suite: **136 passed /0 failed /0 skipped in5.31s**. Final full
isolated native Windows suite: **931 passed /0 failed /0 skipped in120.91s
(2:00)**. Whole actual-resource preparation, immutable-history/resource/production
readback and `git diff --check` passed. No core/UI/test/tool implementation change
followed the final run. See the BRD report for the first test-only count correction
and earlier 929-pass run before the augment amendments; these are history, not
final-candidate results.

Pre-edit backups/hash manifest: `.t7-brd-checks/baseline/`. The task-local real-file
launcher `.t7-brd-checks/isolated-checks.py` redirects discovery to fictional
Windower and disables inventory seeding. Use fresh task-local TEMP/TMP/VN_DATA_DIR
and pytest basetemp for every new run. Existing scratch and tracked/untracked
work remain preserved. Branch/HEAD: codex/sets-copy-fixes-review /5657f209.
Production v1 SHA-256 remains
54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85.

No Vesper/subagent task, branch switch/reset/stash/worktree, commit/push,
build/install/release, production replacement, migration, game command or Lua
activation. Windower/player files read-only. T8/T9 and human/frozen/live gates
remain later. Unclaimed BRD variants include prime/Aria, Miracle Cheer,
mythic/dual-wield/dagger WS, every tier, string-radius thresholds and auxiliary
healing/enhancing niches. These are explicit bounds, not N/A dispositions.
**Stop at BRD; no next job has been started or implicitly authorized.**

---

## Previous state — GEO milestone, 2026-11-04

The owner authorized Nova to continue GEO directly after the Vesper extraction trial.
**GEO now has 17 Nexus-authored, composition-verified base-item recommendations
across its eight tracked priorities**, in bounded non-Idris caster/club-shield
contexts. Read [the GEO report](GEAR-GUIDE-T7-GEO.md) before continuing.

- Candidate: **136 sets / 136 revisions / 218 sources**; **128 verified Nexus
  compositions** (WHM 23, SCH 28, BLM 22, RDM 38, GEO 17) and **eight unchanged
  unresolved originals**. **2,022 selected slots + 128 intentional empty slots**.
- Coverage: **225 rows / 67 included / 158 gaps across 17 remaining jobs / zero
  N/A**. Only the eight GEO dispositions changed; other coverage rows survive.
- All prior **119 sets / 119 revisions / 188 sources** preserved identically.
  Sixth authoring batch records their canonical hashes. No amendment removed.
- **343 detached resource records**, preserving all prior 327 descriptions and
  records. All 343 match actual resources; fingerprint and four upstream hashes
  unchanged. Hand registry remains **18 entries / hands.2026-11-04.v4**, byte-identical.
- GEO definitions, 13 ordered table observations, 16 public base-card checks,
  ten hashed parsed reader responses and independent readback are in
  docs/catalog/gear-guide-t7-geo-*.json. These are not raw live HTML captures.
- Contexts distinguish master recovery from pet durability, Indi/self/Entrust
  from Geo creation, and ordinary versus threatened precast. No capped skill,
  duration, FC/MB/DT, damage, landing rate or perpetual luopan sustain claim.
- Guide node 112 is historical/WIP (2019 rewrite/2022 footer); its linked tables
  have their own reader snapshots. Currency remains unknown. BG Compendium 403;
  no successful BG read. Ordinary browser disabled in Work settings. No N/A.
- Homiliary excluded as GEO-ineligible. No unconditional Fi Follet FC10 claim.
  Base Solstice/Lifestream selected without invented paths/augments. Source
  Sucellus/Idris and Idris/Solstice pairings, partial slots and comments remain
  observations, not inherited Nexus effects.
- Vesper's prior drafts/extraction remain unchanged. Its literal trial passed;
  source access/token savings remain unproven. No next Vesper task is released.

Focused checks **114 passed / 0 failed / 0 skipped in 4.33 s**. Actual-resource
whole-candidate preparation and independent readback passed. Full isolated native
suite: **892 passed / 0 failed / 0 skipped in 114.00 s (1:54)**. No app/core/UI/test/
tool source changed after that run. Source tests use the same isolated real-file
launcher documented later, with fresh task-local TEMP/TMP/VN_DATA_DIR/basetemp.

Pre-edit backups: .t7-geo-checks/baseline/; portable manifest/readback in the GEO
readback JSON. Branch/HEAD remains codex/sets-copy-fixes-review / 5657f20.
Production v1 hash remains
54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85.
No core/UI/tool/numeric implementation change, commit/push, build/install/release,
real-data migration, game command or Lua activation. Windower/player Lua read-only.
T8/T9, frozen/live/full-app human acceptance and separate gates remain later.
Continue T7 on a remaining job with this state; do not install the partial catalog
or reopen accepted architecture decisions. Older milestone counts below are history.

---

## Previous state — RDM milestone, 2026-11-04

The owner explicitly requested RDM after BLM. **RDM now has 38 composition-verified
Nexus recommendations covering 18 tracked priorities in bounded caster,
sword/shield and RDM/NIN 99/49 sword/club contexts.** Read the portable
[RDM report](GEAR-GUIDE-T7-RDM.md) for sources, prerequisites and unclaimed scope.

- Candidate: **119 sets / 119 revisions / 188 sources**. **111 verified Nexus
  compositions** (23 WHM + 28 SCH + 22 BLM + 38 RDM), plus **8 preserved unresolved
  originals**. **1,767 selected slots + 111 intentional empty range states**.
- Coverage: **225 rows / 59 included / 166 gaps across 18 remaining jobs /
  0 N/A**. All 11 prior RDM obligations are included; seven new explicit rows
  add Healing, Cursna, Free nuke, Magic burst, Stoneskin, Aquaveil and SIRD.
- RDM definitions, 33 initial hashed table observations, three append-only
  ordered-macro corrections, 42 hashed new public item-card observations and
  a portable baseline/readback manifest are in `docs/catalog/gear-guide-t7-rdm-*`.
- Resource packet: **327 records**. All 285 prior records/descriptions and four
  upstream file hashes remain unchanged; all 327 records/descriptions match
  actual-resource readback. Source fingerprint remains
  `0c9d2cdb0e9f8b6ae7b029e3d9482d248e53aad4dd7e831e42bf057321c4cc78`.
- Hand evidence: **18 records / hands.2026-11-04.v4**. Only Naegling **21621**,
  Pukulatmuj +1 **20614** and Sakpata's Sword **21637** appended, with exact
  public Sword classification/local skill 3 and slot-mask checks. All 15 older
  records are AST-identical. No heuristic, trait inference or GUI scan added.
- Fifth authoring batch hashes preserve all previous **81 sets, 81 revisions,
  107 sources**. All earlier record hashes still match. Candidate publication
  used existing whole-candidate preparation/save with actual resources/history.
- Validation: **89 focused tests passed / 0 failed / 0 skipped in 2.05 s**;
  **867 full isolated native Windows tests passed / 0 failed / 0 skipped in
  82.66 s (1:22)**. Actual-resource candidate preparation and independent resource/
  production readback passed. No source/test implementation changed afterward.

Important evidence: node 425 labels October 24, 2026; latest discussion pages
24/25 were read. Turtle 402064 remains a mix-and-match options observation.
Seraph 399008's **club Daybreak main / sword Crocea sub** macro conflict is
preserved; Nexus uses **Naegling sword main / Daybreak offhand**, without Crocea
or Thibron effects. The independent test found repeated macro slots: 404156's
two ammo choices, 404364's two waist choices and 375670's duplicate identical
legs. Three appended corrected observations preserve every ordered macro line;
`source_observation_amendments` links new source identities and affected revisions.
All 119 revisions and all 185 source records present before the amendments remain
unchanged. Nexus Pemphredo/Grunfeld/Shedir selections remain deliberate choices;
neither conflicting source is resolved through last-write-wins authorship.

Public cards briefly returned 429; sequential paced reads then succeeded for
all 42 new cards. BG WS pages returned 403; no BG RDM read is claimed. No browser
control was used. No source access gap became N/A or a higher-rank assumption.

Keep self/other Composure duration, self Gishdubar versus other Embla Refresh,
self Phalanx received versus other-target Phalanx II, Saboteur midcast hands and
MND/INT cape requirements distinct. JP gifts and /SCH Addendum: White Cursna
access remain explicit. Dual-wield recommendations require usable RDM/NIN99/49
Dual Wield and declared haste contexts; shield defense does not transfer to them.
No caps, skill/stat totals, damage, proc/landing rates, duration, ownership or live
readiness are certified. The report lists unclaimed weapons/subjobs/tiers/niches.

Original branch/HEAD remains `codex/sets-copy-fixes-review` / `5657f20`.
Prior tracked/untracked work survives. Pre-edit byte backups/hashes for changed
existing artifacts were made under `.t7-rdm-checks/baseline/`; task research,
public-card cache and isolated test scratch remain under `.t7-rdm-checks/`.
Production v1 SHA-256 remains
`54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85`.
No app/UI/numeric-rule/tool behavior change; only the three hand-evidence entries
changed core source. No subagent/worktree, commit, push, real-data migration,
Wishlist dual-write, build, install/replacement, release, game command or Lua
activation. Windower/player Lua stayed read-only. T8/T9/frozen/live gates remain.

Continue T7 on a remaining job after the owner selects/requests the next batch.
No successor is mandated. Do not install the partial all-job candidate or reopen
accepted architecture/visual decisions. Keep every historical record and source
amendment; use the existing service and isolated launcher documented below.

---

## Previous state — BLM milestone, 2026-11-04

The owner requested the next T7 job after SCH on November 4. That supersedes the
prior stop-for-the-night instruction below. No fixed successor was specified;
BLM was selected as the next caster job. **BLM now has 22 composition-verified
Nexus recommendations across 15 tracked priorities in explicit caster/niche
staff contexts.** Read the [BLM evidence report](GEAR-GUIDE-T7-BLM.md).

- Candidate: **81 sets / 81 revisions / 107 sources**; 73 verified Nexus
  compositions (23 WHM + 28 SCH + 22 BLM) and 8 preserved unresolved originals.
  **1,197 selected slots + 73 intentional empty range states**.
- Coverage: **218 rows / 41 included / 177 gaps across 19 remaining jobs /
  0 N/A**. BLM retains its seven prior obligations; eight explicit rows add
  Mana Wall, Death MP staging, engaged Balanced/DT/Accuracy, physical WS,
  Myrkr and Occult Acumen. These are context obligations, not new Lua modes.
- Definitions, 13 hashed source observations and 33 hashed exact-ID public card
  observations are in `docs/catalog/gear-guide-t7-blm-*.json`.
  The resource packet has **285 detached records**. All 252 prior records and
  descriptions are unchanged; all 285 match actual-resource readback.
- Fourth authoring batch retains canonical hashes of **all previous 59 sets,
  59 revisions and 57 sources**. Every historical record and prior batch remains.
  The existing authoring save API validated actual resources and immutable
  history before publication. Pre-batch byte copies remain under
  `.t7-blm-checks/baseline/`; a portable hash manifest is in `docs/catalog/`.
- Source fingerprint remains
  `0c9d2cdb0e9f8b6ae7b029e3d9482d248e53aad4dd7e831e42bf057321c4cc78`.
  All four upstream file hashes match the prior packet; hand registry remains
  15 exact IDs / `hands.2026-11-03.v3`. No app/core/UI/tool implementation changed.
- Validation: **59 focused tests passed / 0 failed / 0 skipped in 2.63 s**;
  **837 full isolated native Windows tests passed / 0 failed / 0 skipped in
  84.66 s (1:24)**. Actual-resource whole-candidate preparation, prior-record
  hashes and `git diff --check` passed. Existing LF/CRLF notices only.

BG returned 403 and local/in-app browser access was disabled by Work settings;
**no BLM BG read or recovery is claimed**. Exact FFXIAH tables/item cards were
readable through direct public HTTP. Historical node 297 (modified March 1,
2021), current linked tables, 2025 MP discussion and 2026 OA/Myrkr examples are
distinct evidence. Live 351869's later gear is not a 2021 source snapshot.
Nexus uses reviewed Mpaca/Khonsu and declares substitutions under its own name.

Keep Mana Wall's Wicce +3 feet/base Taranus separate from ordinary idle/casting.
Spaekona +3 elemental MP-conversion selections must not silently apply to Death.
Death's three phases are composition checkpoints only: **actual max/current MP
continuity remains unverified and can truncate MP**. Myrkr access, retained TP,
cape MP80+FC10 on one copy, each Merlinic OA11 and each Amalric MP80 remain
explicit. Source 1000TP/MP-return figures do not transfer to the substituted
staff/grip. No full-effects, cap, damage, every-tier, ownership or live claim.

Original checkout remains `codex/sets-copy-fixes-review`, HEAD `5657f20`;
all prior tracked/untracked work survives. Production v1 SHA-256 remains
`54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85`.
No subagent/worktree, commit, push, migration, Wishlist dual-write, build,
install/replacement, release, game command or Lua activation occurred.
Windower/player Lua were read-only. T8/T9/full-app/frozen/live gates remain.

Continue T7 on the remaining **19 jobs**. There is no mandated successor;
RDM is a concrete caster follow-on with existing idle leads, or choose another
remaining queue job. Do not install this partial all-job candidate or restart
the accepted architecture review. Reproduce validation with the isolated
launcher below and fresh test directories.

Housekeeping: automatic approval review blocked temporary test-directory cleanup;
no deletion ran. `.t7-blm-checks/` and the launcher's fictional `.t6-checks/`
fixture remain. Shared Hindsight retain accepted `codex-t7-blm-2026-11-04`.

---

## Previous state — SCH milestone and stop for the night, 2026-11-03

**Stop here for the night. The owner authorized finishing after SCH. Do not start
another job or T8/T9 in this continuation.** SCH's declared priorities now have
composition-verified Nexus recommendations in the explicit support/casting and
niche staff contexts documented in [the SCH report](GEAR-GUIDE-T7-SCH.md).
WHM's earlier milestone remains covered. The all-job catalog remains incomplete.

### Current deliverable and exact counts

- Existing checkout/branch/HEAD remain `codex/sets-copy-fixes-review` / `5657f20`.
  All previous tracked/untracked work and `.codex-remote-attachments` survive.
- Candidate now has **59 sets / 59 revisions / 57 sources**: **28 new SCH**
  and **23 WHM** verified Nexus compositions plus **8 preserved unresolved**
  source revisions. **867 selected slots + 51 intentional empty range states**.
- Coverage: **210 rows / 26 included** (16 SCH + 10 WHM) / **184 gaps** for
  the remaining 20 jobs / **0 N/A**. SCH's eleven prior rows are included; five
  explicit rows add Sublimation and engaged Balanced/DT/Accuracy/physical WS.
  These refine accepted obligations, not new Lua modes.
- All 28 SCH targets declare 16 canonical states. Exact requirements and rationale:
  `docs/catalog/gear-guide-t7-sch-definitions.json`; original sparse observations:
  `docs/catalog/gear-guide-t7-sch-observations.json` (16 hashed observations).
- Public resource packet: **252 detached records**, same source fingerprint
  `0c9d2cdb0e9f8b6ae7b029e3d9482d248e53aad4dd7e831e42bf057321c4cc78`.
  Hand registry remains **15 IDs / hands.2026-11-03.v3**; no app/core/UI/tool
  implementation changed in SCH work.
- Third authoring batch preserves canonical hashes of **all previous 31 sets,
  31 revisions and 52 sources**. Earlier batch hash maps and every historical
  immutable record remain unchanged; whole-candidate publication used the
  existing `tools/prepare_guide_catalog.py` API against actual resources.

### Source findings and limits to preserve

BG Scholar revision **781558** is browser-readable; exact permanent link and
October 30, 2026 footer checked. Its older 2022/2023 equipment notes prevent
treating that footer as blanket currency. FFXIAH page 74 and Helix-linked page 81
were readable historical 2019 discussions; no current-best certification.

The Alternative FC **Hvergelmir 22064 / Chanter's Shield 27635** conflict remains
a hashed observation and fails the existing diagnostic. Nexus FC uses separately
attributed Mpaca/Khonsu; it never repairs the author record. Live **378846** still
selects **Peda. Bracers +4 / 24027**; BG Intermediate and the chosen Nexus minimum
use **+3 / 23551**. No April snapshot was recovered or equated with live content.

Composition verification includes exact identities, eligibility, hand legality,
copy quantities and declared minimum augments/path/ranks. It does not calculate
full effects, caps, damage, durations, hit rates, Sublimation charge/capacity,
ownership or live readiness. Arts, stratagem, weather and Sublimation contexts
remain explicit; supported effects stay bounded to T1. Every published tier,
weapon/subjob and optional spell/WS niche is not covered. The SCH report names
unclaimed alternatives rather than suggesting universal job completeness.

### Final exact-source validation

- Focused core/authoring/source-routing/UI: **120 passed / 0 failed / 0 skipped
  in 5.93 s**.
- Full isolated native Windows suite: **822 passed / 0 failed / 0 skipped
  in 97.38 s (1:37)**. No app/core/UI/test/tool source changed afterward.
- Actual-resource candidate preparation: passed, **59 revisions / 51 verified /
  8 unresolved / 210 coverage rows / 184 open priorities**.
- Prior-record hash checks: passed for all baseline sets/revisions/sources.
- Final SCH evidence-only recheck after correcting the Aquaveil observation's
  occupied-slot count from six to five: **13 passed / 0 failed / 0 skipped in
  0.23 s**. Observation hash regenerated; no catalog revision changed.
- `git diff --check`: passed; existing LF/CRLF notices are warnings.
- Production v1 SHA-256 unchanged:
  `54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85`.

Reproduce with the file-based isolated launcher/command below, using new
TEMP/TMP/VN_DATA_DIR and pytest basetemp directories. Native Windows permissions
are needed for the existing junction/UDP/atomic-replace tests. The launcher
disables installed-player inventory seeding and redirects installed Windower
auto-discovery to fictional fixtures. Tests never evaluated player Lua.

Only SCH authoring data, docs and catalog-dependent tests changed this batch.
No worktree/subagent, commit, push, migration, Wishlist dual-write, build,
installation/executable replacement, release, game command or Lua activation.
Windower/player Lua remain read-only. No new performance or frozen claim.
T8/T9/full-app/frozen/live acceptance and every separate approval gate remain.

Hindsight recall corroborated the prior WHM/uncommitted/gate context. The final
SCH result and stop-after-SCH instruction are retained in the shared `shared`
bank as `codex-t7-sch-2026-11-03-01a1a460`. Repository artifacts remain canonical.
A scoped recall read back that document and confirmed the 28-composition,
59-revision milestone and stop-after-SCH boundary. Task-created `.t6-checks`
and `.t7-sch-checks` were removed after validation sessions exited and workspace
parent/nested-reparse checks passed; no prior working files were removed.

---

## Previous state — WHM milestone, 2026-11-03

**WHM's ten tracked required priorities have verified recommendations in the
declared contexts. T7's all-job catalog is still incomplete.** Read
[the WHM report](GEAR-GUIDE-T7-WHM.md) for exact scope, sources, prerequisites,
tradeoffs and unresolved numeric/live boundaries. Do not read the historical
first-batch counts below as current progress.

The existing checkout remains `codex/sets-copy-fixes-review`, HEAD `5657f20`.
All earlier tracked/untracked work and `.codex-remote-attachments` are preserved.
No subagent, worktree, commit, push, build, install, migration, release, game
command or player-Lua change occurred. Windower was read-only. Production v1's
SHA-256 remains
`54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85`.

### Delivered authoring state

- Candidate: **31 conceptual sets / 31 revisions / 52 source records**. The
  original 8 unresolved source revisions remain byte-equivalent at record level;
  23 new verified WHM revisions are explicitly `nexus_recommendation`.
- Equipment: **447 selected slots + 23 intentional empty range states** across
  the candidate. Each WHM recommendation declares all 16 canonical slots; partial
  author grids remain sparse observations in their own evidence files.
- Coverage: **205 records: 10 included WHM priorities, 195 gaps for the other 21
  jobs, 0 N/A dispositions**. WHM's niche engaged Balanced/DT/Accuracy and physical
  WS obligations were made explicit and covered, not waived. The 23 compositions
  cover backline support plus single-wield Maxentius/Genmei and declared WHM/NIN
  99/49 Maxentius/Daybreak club contexts. No every-weapon/subjob/tier claim.
- Hand evidence: **15 exact reviewed IDs**, registry revision
  `hands.2026-11-03.v3`. New Beneficus, Bolelabunga, Ammurapi, level-75 Yagrush
  and Maxentius records carry exact public locators and resource classifications.
  Unknown items, changed classifications and unconfirmed dual wield fail closed.
- Public resource packet: **192 detached item records**, original descriptions,
  unchanged resource hashes and scoped decoder-label evidence. No player data.
- The source fingerprint remains
  `0c9d2cdb0e9f8b6ae7b029e3d9482d248e53aad4dd7e831e42bf057321c4cc78`.

### New/updated files

- `docs/GEAR-GUIDE-T7-WHM.md`: primary portable evidence/coverage report.
- `docs/catalog/gear-guide-t7-candidate.json`: appended authoring candidate,
  validated through the existing service; not installed as production.
- `docs/catalog/gear-guide-t7-whm-observations.json`: 13 support-table observations,
  including the conflicting -na head cells, plus 15 support recommendation definitions.
- `docs/catalog/gear-guide-t7-whm-melee-evidence.json`: eight-slot accuracy-swap
  reference and 8 explicitly completed niche melee/WS recommendations.
- `docs/catalog/gear-guide-t7-resource-evidence.json`: extended public subset.
- `core/guide_catalog.py`: BG's exact `/index.php?title=...&oldid=...` permanent-link
  form is supported. Only one nonblank title and positive numeric oldid are
  admitted for that route; extra actions, repeated/missing IDs and invalid values
  reject. Existing source-host restrictions remain.
- `core/equipment_hands.py`: five appended immutable evidence records; no new
  name/skill heuristics or GUI-side source scans.
- `tests/core/test_guide_whm_batch.py`, updated `test_guide_authoring.py` and
  `tests/ui/test_guide_revisions.py`: exact compositions/requirements, source
  conflicts, prior-record hashes, single/dual-wield context, copy counts, BG
  permalink validation and exact query/fragment routing.
- Plan/T1 coverage/T7 first-batch evidence now link to the successor status.

### Evidence and important limits

Browser access resolved the named FFXIAH and BG reads that the research tool
could not fetch. Principal BG guide revision is **781508**, footer October 30,
2026. Published source tables and source caps remain distinct from Nexus choices.
New full compositions have their own namespaced identities, explicit context and
rationale; they never claim that an author supplied omitted slots or resolved
alternatives. Original 373999 and all other historical revisions remain unchanged.

Required Vanya B15/D15, Telchine duration10, cape FC/DA/DW/WSD minimums, Gazu R15
and each Nyame B15 piece were checked against exact public item/augment references.
Potential Fanatic augments are not base effects. Ebers earring right-ear scope,
two Ephedra/Stikini/Chirich copies, exact Yagrush stage, Solace versus Curaga,
Divine Caress timing, source conflicts and explicit dual-wield assumptions remain.
No maximum Unity, Fucho boundary, assumed Moonshade or higher-rank Nyame effects.

Verification here establishes the stated recommendation composition/prerequisites,
not ownership, live readiness or full numeric completeness. Existing unsupported
effects remain uncalculated. No new damage, cure, Regen, skill, cap, duration or
hit-rate rules were enabled. No weapon lock/TP-preservation or automatic Lua-mode
behavior was implemented. Conditional equipment applicability remains visible.

### Final exact-source validation

- Focused core/authoring/source-routing set: **129 passed, 0 failed, 0 skipped in
  5.03 s**.
- Full isolated native suite: **809 passed, 0 failed, 0 skipped in 93.66 s
  (1:33)**. No app/core/test/tool source changed after that run.
- Whole actual-resource candidate preparation passed: 31 revisions, 23 verified /
  8 unresolved, 205 coverage records / 195 open priorities. This is structural
  validation in addition to the documented evidence review, not a replacement for it.
- `git diff --check` passed; existing LF/CRLF notices remain warnings only.
- No new performance claim or frozen artifact. Prior source-page fixture results
  remain bounded to that fixture; broad workload/full-app/frozen/live gates remain T9.

Diagnostics retained: the first full native attempt had **808 passed, 1 failed in
85.20 s**, a Windows access-denied atomic replacement of fictional settings during
the existing Guide pill-wrapping test. Its fresh native file-level recheck passed
**3 tests in 0.26 s**; the unchanged full-source rerun produced the final 809-pass
result. No persistence code/test was weakened; the OS-level contention cause was
not established. An early authoring validation rejected an ineligible earring ID
before any outputs changed; the exact Meili/Malignance/Kishar IDs were then resolved
and independently asserted in tests. That malformed proposal never published.

Reproduce using the same interpreter and isolated launcher documented below,
with **new** TEMP/TMP/VN_DATA_DIR and pytest basetemp directories each time.
Native Windows execution is needed for junction/UDP cases. Current command form:

```powershell
$testRoot = Join-Path (Get-Location) ('.isolated-t7-whm-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $testRoot | Out-Null
$env:TEMP = $testRoot
$env:TMP = $testRoot
$env:VN_DATA_DIR = Join-Path $testRoot 'fictional-data'
& '%USERPROFILE%/AppData/Local/Python/pythoncore-3.14-64/python.exe' -X utf8 `
  '%USERPROFILE%/.codex/visualizations/2026/11/03/01a1a3bd-153e-7b42-9b45-cbd2d66f7702/t6-isolated-checks.py' `
  -q -rs --basetemp (Join-Path $testRoot 'pytest')
```

This pass's `.t6-checks` and `.t7-whm-checks` task-created scratch trees were
removed only after processes exited and their workspace parents/reparse-point
status were checked. All research tabs were temporary read-only browser tabs.

### Shared memory and continuation

The owner supplied corrected AGENTS instructions requiring Hindsight recall/retain.
Recall succeeded against the configured `shared` bank and corroborated the existing
T1–T6/uncommitted/visual-gate context. No secrets were printed or stored. Repository
documents/source remain canonical; shared memory does not expand authorization.
The final milestone summary was retained after validation as document
`codex-t7-whm-2026-11-03-01a1a418`; a scoped Hindsight recall read it back and
confirmed the 23-composition/ten-priority milestone and remaining approval gates.

Continue T7 on the remaining **21 jobs**. SCH is a useful next candidate because
its modern BG guide and earlier idle/healing pilots provide concrete leads, while
its illegal staff/shield source observation must stay quarantined. Reuse browser
access for research-tool failures; never turn them into N/A dispositions. Preserve
every prior immutable record and validate the whole updated candidate before save.
Keep one catalog service and Purpose → Set → Version workflow. Do not install the
partial candidate or migrate legacy/player targets. T8/T9 and all existing
commit/build/install/release/Lua-activation gates remain separate.

---

## Historical first-batch handoff (preserved below)

Date: 2026-11-03. Existing checkout `%USERPROFILE%/Games/VanadielNexus`.
Branch `codex/sets-copy-fixes-review`, HEAD `5657f20`.

**T7 remains incomplete.** Eight unresolved, sparse source revisions are prepared
for continued authoring; no job is complete, and no production v2 catalog has
been delivered. The owner's accepted T1 obligations, T4/T6 visual starting points
and later section-by-section live refinements remain settled. Do not restart
Office Hours, reopen architecture, or use this partial batch to waive coverage.

## Preserved state and authorization

All pre-existing T2–T6 tracked/untracked work and `.codex-remote-attachments`
were preserved. No worktree or subagent was used. All work remains uncommitted.
No player persistence or actual inventory was loaded for fictional validation.
Windower resource files were read only; no player Lua was evaluated or changed.

No real-data migration, Wishlist dual-writing, commit, push, build, executable
replacement, installation, release, game command or staged GearSwap activation
was performed. The installed post-commit hook can rebuild/replace/relaunch Nexus;
do not invoke it without the separate applicable authorizations.

Production `vanadiel_nexus/resources/gear_guides.json` remains v1 and unchanged.
SHA-256:
`54b99040d197605a39a34876ad69ea65cf90902f5950771b7d4e6ffa35543f85`.
The candidate below is intentionally outside bundled resources and is not loaded
by the normal app. No legacy ID or saved target was reassigned.

## T7 additions

1. `core/item_res.py` retains `skill` and `shield_size` as optional immutable Item
   fields. Both the existing cached reader and bounded worker populate them.
2. `core/equipment_hands.py` holds ten reviewed exact-ID hand records with source
   URLs/locators, date and evidence revision. ID/name/category/slot/skill/shield
   fields must match. Other items and changed classifications remain unknown.
3. `core/equipment_effects.py` adds an optional immutable hand map to SourceSnapshot.
   The existing cancellable worker builds it alongside the normalized name index.
   Evaluation uses it when no explicit map was passed. No GUI-thread resource scan
   or new persistent index was introduced. Explicit test maps still take precedence.
4. `core/gear_guides.py` uses the same reviewed hand evidence for v2 preparation.
   The single existing catalog service and v1 behavior remain. Incompatible staff/
   shield and unconfirmed dual-wield combinations continue to fail closed.
5. `ui/equipment_analyzer.py` includes exact hand evidence/type/URL/locator in the
   existing contribution trace. No new panel or layout was added.
6. `tools/prepare_guide_catalog.py` performs read-only whole-candidate preparation
   by default. Explicit authoring output uses full validation, immutable-history
   preservation, unique temp, flush/fsync and atomic replace. Failure preserves the
   previous artifact. Production-bundle and Windower output paths reject. This is
   sequential authoring tooling, not a concurrent-writer persistence service or a
   replacement for WorkspaceStore.
7. `tests/core/test_guide_authoring.py` adds 14 portable cases (including parameter
   instances) covering hand evidence, resource/worker integration, v2 loader,
   exact source observations/copies/omissions, failed preparation/replacement,
   immutable history across fingerprints and restricted output destinations.

T7 does not broaden numeric rules or certify race/Superior level, ammo safety,
effective caps, job traits, arbitrary weapon types, augments or gameplay suitability.
Dual Wield is not inferred from job/subjob strings. Existing conservative result
uncertainty, allocation, character isolation and source-generation guards remain.

## Authoring packet

Read [T7 evidence](GEAR-GUIDE-T7-EVIDENCE.md) first. It contains precise public
locators, scoped findings, source errors and the 22-job continuation queue.

- `docs/catalog/gear-guide-t7-observations.json`: eight structured public table
  observations with canonical SHA-256, sparse slot names, explicit sourced
  requirements and open questions. No private research/captures or player data.
- `docs/catalog/gear-guide-t7-resource-evidence.json`: detached public resource
  fields and resource hashes, enabling portable offline tests. Local upstream
  commit is unknown; hash identity is not a latest-version claim.
- `docs/catalog/gear-guide-t7-candidate.json`: v2 candidate with 8 conceptual
  sets, 8 dated immutable unresolved revisions and **102 occupied slot records**.
  Jobs represented: COR, DNC, GEO, MNK, PUP, SAM, SCH, WHM. This is **2 of the
  existing eight jobs plus 6 of the fourteen new jobs at observation level only**.
  It is not a completed refresh of those jobs. No default revision is assigned.
- Coverage ledger: **201 open priority records across 22 jobs**, including all 44
  common idle obligations. **0 included priorities, 0 N/A dispositions, 0 verified
  revisions, 0 complete jobs.** The expanded row count is an authoring checklist,
  not a promised count of controls or sufficient context-specific versions.

All eight revisions remain unresolved because exact augment/path prerequisites,
source conflicts, scope or context still need checks. Structural validation passes;
that must never be reported as composition/recommendation verification. Tracking
can preserve an unresolved snapshot if explicitly chosen; it does not certify it.

Notable current findings: WHM range omission; two DNC Moonlight copies; COR's two
Stikini copies and explicit Rawhide Trousers Path D; SCH live +4 hands; SAM PDT
title/selected-armor conflict; SAM Regen conflicting source cells; PUP 352991 is
pet nuking, correcting a discovery grouping; RDM Refresh requires explicit +2
augments and neighboring defensive tables include options. See evidence document
before promoting any of these to recommendations.

## Validation on final app/core/test/tool source

- Focused authoring/core/effect/worker/analyzer checks: **103 passed, 0 failed,
  0 skipped in 3.04 s**.
- Final full isolated native Windows suite: **791 passed, 0 failed, 0 skipped in
  91.94 s (1:31)**. No app/core/test/tool changes followed this run.
- Whole actual-resource candidate preparation passed with 8 unresolved revisions,
  201 open priorities and the exact T1/T5 fingerprint below.
- `git diff --check` passed; existing LF/CRLF messages are warnings only.

Diagnostic history: the first focused run had 102 passes and one test-only regex
expectation failure. Deleting all revision records hit the earlier structural
validator before the intended history-retention oracle. The test now deletes one
historical revision while retaining its set's replacement, specifically exercising
history protection. No production code changed for that correction.
The first full sandbox run had **789 passed, 2 failed in 103.20 s**: existing
Windows junction and real loopback UDP cases. Rerunning the same source natively,
as required by T6's handoff, produced the final 791-pass result above. No test was
skipped, removed or weakened to obtain that result.

Interpreter:
`%USERPROFILE%/AppData/Local/Python/pythoncore-3.14-64/python.exe`.
Reusable file-based isolated launcher:
`%USERPROFILE%/.codex/visualizations/2026/11/03/01a1a3bd-153e-7b42-9b45-cbd2d66f7702/t6-isolated-checks.py`.
It prevents AppContext auto-discovery/seed writes from reaching installed player
data, using an inert fictional fallback. It must be a real file for Windows
multiprocessing. Native permissions are needed for the existing junction/UDP
checks. Run from the checkout:

```powershell
$testRoot = Join-Path (Get-Location) ('.isolated-t7-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $testRoot | Out-Null
$env:TEMP = $testRoot
$env:TMP = $testRoot
$env:VN_DATA_DIR = Join-Path $testRoot 'fictional-data'
& '%USERPROFILE%/AppData/Local/Python/pythoncore-3.14-64/python.exe' `
  '%USERPROFILE%/.codex/visualizations/2026/11/03/01a1a3bd-153e-7b42-9b45-cbd2d66f7702/t6-isolated-checks.py' `
  -q -rs --basetemp (Join-Path $testRoot 'pytest')
```

The launcher also creates `.t6-checks/fictional-windower` under cwd. This turn's
`.t6-checks` and `.t7-checks` scratch directories were removed after processes
exited; only task-created paths were removed after verifying their workspace
parents and checking for reparse points. Future runs should likewise remove only
their own scratch paths, preserving every original tracked/untracked artifact.

Read-only actual-resource candidate validation:

```powershell
& '%USERPROFILE%/AppData/Local/Python/pythoncore-3.14-64/python.exe' `
  tools/prepare_guide_catalog.py docs/catalog/gear-guide-t7-candidate.json `
  --windower %USERPROFILE%/Games/Windower4
```

New source observations must produce new immutable revision/source identities.
Use the preparation tool for later candidate saves; do not directly overwrite
existing revisions. Do not mechanically convert v1 ambiguous slot eligibility
or personal requirement overrides into curated data.

## Source-page performance

The existing read-only `tools/profile_equipment_ui.py` ran against the exact
source after the hand integration. Actual source Sets widgets; fictional WHM
inventory and loadout; no AppContext/Database/Settings/player Lua. Same small
fixture and limits as T6; no new broad-workload or human acceptance claim.

| Measurement | Observed / accepted target |
|---|---|
| Preparation and first publication | 0.7720 s / 3 s |
| Maximum GUI event-loop gap | 34.93 ms over 79 samples / 100 ms |
| Warm card publication | 2.935 ms p95, 200 samples / 100 ms after dwell |
| Analyzer recalculation, cache misses | 7.512 ms p95, 200 samples / 50 ms |
| Sampled preparation RSS increase | 26.43 MiB / 96 MiB |
| Ten settled RSS batches | 9.16 MiB in every batch / 64 MiB |

15,527 items and 23,456 descriptions; fingerprint unchanged:
`0c9d2cdb0e9f8b6ae7b029e3d9482d248e53aad4dd7e831e42bf057321c4cc78`.
Known Refresh remains 6 MP/tick, incomplete. These timings are one local run,
not a statistically established change from T6. Preparation/worker hand maps
remain off the GUI thread; no cold publication scan was reintroduced.

Report and existing render outputs:
`%USERPROFILE%/.codex/visualizations/2026/11/04/01a1a418-2a74-79e2-ba2b-965f24c4ec84/t7-source-ui/`.
Profiler retains its existing `t6-*` image basenames. Do not interpret those as
installed-app screenshots or the completion of the owner's visual walkthrough.

## Next work

Continue **T7**, not T8/T9 by default. Follow the 22-job evidence queue; resolve
source reads through supported public originals/browser access as available,
reconcile exact prerequisites and context, and prepare genuinely usable sourced
compositions or explicitly attributed Nexus recommendations. Access errors are
not N/A dispositions or permission to invent gear. None of the known candidate
gaps is resolved by increasing the structural test count.

Expand reviewed hand evidence only after exact-ID resource/public checks. Keep
source options, partial loadouts, intentional empties and omissions distinct.
Validate the whole updated candidate and immutable history before delivery.
Do not replace production v1 with this unresolved packet. No reauthorization
interview is needed to continue accepted T7 research/implementation.

T8 draft editing/output and T9 broader full-app/all-rule/large-inventory/frozen
verification remain later. T6 human card/keyboard/focus/layout and game coexistence
acceptance remains outstanding. Commit/build/install/release and any real migration
retain their separate gates; no frozen artifact was produced or validated here.
