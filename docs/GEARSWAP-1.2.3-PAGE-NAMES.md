# GearSwap 1.2.3 G13 page names

LC-46 framework handoff for Claude. The overlay, page-change chat and live state now use the
same resolved page name. Apply Now picks up edits to the current page without requiring a
page change. Claude's app work covers the page-name editor and the persistent enable switch.

## Controls.lua

```lua
return {
    kind = 'controls', schema = 1,
    shared = {
        pages = { M1 = 'Combat', M2 = 'Travel', M3 = 'Modes' },
        M2 = { [8] = { command = 'ps.help' } },
    },
    jobs = {
        RDM = { all = { pages = { M2 = 'Routes' } } },
    },
}
```

Set `shared.pages` for the profile and `jobs.<JOB>.all.pages` for a main-job override across
subjobs. Each map may contain any of `M1`, `M2`, and `M3`, with 1 to 12 printable ASCII
characters per name. Semicolons, double quotes and backslashes are rejected. Backslashes
introduce formatting in Windower. Remove a job entry to inherit the shared name. If neither
scope names a page, it displays as the page ID alone. The schema stays at 1.

## Live state and reader

- `.live/state.json` adds optional `controls.page_name` beside the existing `controls.page` and
  `controls.labels`. For RDM on M2 in the example, `page` is `M2` and `page_name` is `Routes`.
  `controller.live_state()` returns that inner Controls table directly. An unnamed page omits
  `page_name`. Disabled Controls omits the entire `controls` object.
- The schema-1 source document uses `pages`. Reader response v2 exposes raw names by scope in
  `controls.shared.page_names.<PAGE>` and `controls.jobs.<JOB>.all.page_names.<PAGE>`, each
  carrying `name`, `value_span` and `entry_span`. The scope's `page_names_table` insertion
  descriptor and `page_names_entry_span` describe the source `pages` field when present.
  To add the field to an existing scope, use its existing `table` insertion descriptor.
  The reader's existing `pages` maps still hold the key assignments. Resolve editor previews
  by taking the job value first and falling back to the shared value.

## Persistent Controls switch

Write `shared.controls.enabled = true` inside `PlayerProfiles/<profile>/Settings.lua`
(`shared = { controls = { enabled = true } }`) for Controls on. Write `false` for Controls off.
Existing `jobs.<JOB>.controls` overrides take precedence over the shared value. The runtime
command `gs c ps controls on|off|toggle` takes precedence for the loaded job session. It is
in-memory and a reload or a main-job change reads the saved setting again. Zoning keeps the
loaded session. LC-46's enablement behavior uses the existing runtime logic.

## Verification and merge

- Offline framework suite on Windows with LuaJIT and the existing stock Lua 5.1 test
  passed **325 tests**, with 0 failed and 0 skipped. The new disk-backed test reads
  `Settings.lua` across an RDM reload and an RDM-to-WHM change and dispatches a Controls
  action after zoning. The reader tests exercise validated names and editable spans.
- All 36 payload hashes match the 1.2.3 manifest. New manifest SHA-256 is `00da17de5747657ced191d4fc780546cf061bdd2cc3f97854ec82efd3bbcbdb5`.
  The 1.2.2 manifest SHA-256 is `7d1ec5b4623ece9e5a9ba7f7ef080cec67e387bf2b36cd1abddf84a11c334fc8`.
- The approved contract baseline is the blob at `3570071:docs/GEARSWAP-FRAMEWORK-CONTRACT.md`.
  This branch adds that file with only the LC-46 proposal inserted in §11. Cherry-pick the
  1.2.3 commit onto next/app, which already contains the 1.2.2 payload. A tree-only rehearsal
  with the 1.2.2 commit as base found one add/add conflict, in the contract. Carry over the
  proposed subsection to resolve it. The proposal is filed as `NOVA-20261129-01` for Claude
  and the owner's review.
- In-game acceptance is pending. Framework commit and tests ran in VN-gearswap.
