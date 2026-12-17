# T7 guide bundle update (2026-11-23)

The owner in chat: publish the 10 new T7 guide sets in this release. Claude published them on `next/app`.

**The shipped guide bundle now has 522 recommendations (was 512).** The ten new sets come from the T7 second pass:

- DNC: Curing Waltz (self), Engaged (Fencer), Engaged (low haste)
- DRG: Ancient Circle, Angon, Healing Breath trigger
- PUP: Howling Fist, Overdrive (Valoredge)
- RUN: Pflug
- SMN: Healing Ruby II

## How

The same verified-only projection as the 2026-11-05 publication (`GEAR-GUIDE-T7-PRODUCTION-REPLACEMENT.md`):
`vanadiel_nexus/resources/gear_guides.json` = `catalog/gear-guide-t7-candidate.json` minus its eight unresolved
originals, with every other field identical except the delivery note. That note keeps the previous production note
and the candidate note word for word. Same JSON format (2-space indent, LF, UTF-8).

- Validated against the owner's real Windower item data with the production validator: 522 sets, 549 revisions
  (27 retired), 1353 sources, 234 coverage rows.
- New SHA256 `185436494d6c9493793fef4c12e5454fc845f690fdbaf4eca30940f1f8f1eeb7` (9,384,393 bytes).
- The 2.2.0 bundle is kept as `catalog/gear-guide-production-2.2.0-2026-11-05.json` (SHA256 `fa24c857…`) and
  backed up in `FFXI-Backups\vn-gear-guides-2026-11-23\`.
- Ledger: `catalog/gear-guide-t7-production-update-2026-11-23.json`.

## Saved guide targets

Every set, revision and source in the 2.2.0 bundle is unchanged, and a test checks it. Players' saved targets point at
revisions that still exist with the same content, so nothing needs migrating. The new sets only appear as new choices.

## Tests

`tests/core/test_guide_production_v2.py` checks the current bundle against the current candidate and this ledger,
and still checks the 2.2.0 publication through its snapshot. Counts pinned to 512 became 522 in the loader, release
integration and Guides page tests.
