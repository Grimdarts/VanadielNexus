# RDM Slice 1 interface

Review handoff for Claude. This implements framework contract §§2, 5 and 7 at `next/app` `b03f845`.

## Generated job entry

The installer generates `<Character>_RDM.lua` under the GearSwap data root using its existing §2 entry checks. The only player-specific values in the entry are the four binding literals. Use the runtime’s `lua_base_path` to locate the maintained bootstrap directly.

```lua
local data_root = lua_base_path .. 'data'
local bootstrap = dofile(data_root .. '/PlayerSystem/core/bootstrap.lua')
return bootstrap.install(_G, data_root, {
    profile_id = 'rdm_slice1', character = 'Fictionalred', server = 123, job = 'RDM',
})
```

`install` registers the native callback functions. GearSwap calls `get_sets` to start readiness. The loader validates the binding, checks the live identity, then reads the bound profile through the checked Windows reader. Its fourth argument is reserved for the offline harness. Native entry discovery and numeric server identity are part of the owner's live check. [Windower GearSwap User Script Reference](https://docs.windower.net/addons/gearswap/reference/)

## Shared reader v1

Load the trusted bundled `PlayerSystem/core/managed_data.lua` and `PlayerSystem/jobs/RDM.lua` in the isolated worker. Call `reader.read_profile(sources, { RDM = rdm.options }, expected)` with original bytes keyed by `Profile.lua`, `Equipment.lua`, `Settings.lua`, `Hotkeys.lua`, and `Sets/<JOB>.lua` for every job in `Profile.lua`. `expected` is optional for inspection. Pass `profile_id`, `character`, and `server` to check the selected identity, and optionally `job` to require membership. The worker controls `job_options`. A missing job configuration or invalid required file fails the whole response.

`reader.profile(reader.parse(bytes, 'Profile.lua'), expected)` and `reader.manifest(reader.parse(bytes, 'manifest.lua'))` return validated records or raise a Lua error. `manifest.files` is keyed relative to `PlayerSystem/` and excludes `manifest.lua` itself. Package trust still comes from Claude’s verified metadata.

| Response location | Shape |
| --- | --- |
| Root | `response_version = 1`, `ok`, `diagnostics[]`. Success also includes `profile`, `jobs`, `catalog`. Failure omits those three and returns one diagnostic with `message` and, where known, `file`, `line`, `column`. |
| `profile` | `schema`, `kind`, `profile_id`, `character`, `server`, `created_by`, `framework_version`, `jobs[]`. |
| `jobs.<JOB>` | `definitions` and `edit_targets` maps keyed by stable definition ID. `aliases[]` contains `{path, definition_id, span}`. Resolve an alias through its ID in the same job. `layers[]` contains `{action, definition_ids[]}` for each maintained layered action. |
| `definitions.<id>` | `path[]`, `bases[]` of IDs in declared order, `slots` keyed by the 16 canonical names. Path entries are strings or integers. |
| `slots.<slot>` | `state` is `set_here`, `inherited`, `omitted`, `unequip`, or `not_specified`. `origin` is `local` or `inherited` when specified. `item` is present for equipment states and has `name`, optional `augments[]`, `bag`, `priority`. |
| `slots.<slot>.provenance` | For specified slots, `defining_set`, `chain[]` from displayed set to winning definition, `override` (local declaration), `omitted`, `empty`, and `span`. Catalog references add `record_id`, `catalog_span`, and effective `bag` and `priority` when present. |
| `catalog` | `items_table` insertion target and `records` map. Each record has `label`, `item`, `span` and a `fields` map of existing writable value spans. |

Decode Lua strings as UTF-8. Use the declared collection shapes for JSON, including `[]` for empty arrays and `{}` for empty maps. An absent `augments` key and an explicit empty array stay distinct. Runtime tables and the GearSwap `empty` sentinel stay on the Lua side.

### Layered actions

`layers` and `definition_ids` are arrays even when empty. The reader resolves the job module's declared paths through the same index as the runtime, including aliases, and skips paths absent from the profile. `action` is a maintained action key. Definition IDs come from the profile and can differ between profiles.

For RDM, `cure_light_day_weather` is the Light-day or Light-weather Cure variant. In the fixture its ordered IDs are `["cure", "lightCure"]`. To preview or tally the variant, start with an empty equip request and apply each definition's resolved slots in order. Skip `not_specified` and `omitted`. Carry forward explicit `unequip` and let each later equip or unequip request replace the earlier request for that slot. Keep the winning definition ID and its slot provenance for edits. The sparse overlay keeps its own slots and edit targets.

## AST edit targets under §5

Each span has `{file, start, finish, line, column}`. `file` is profile-relative. `start` and `finish` are 1-based half-open offsets in the original bytes, including any BOM and CRLF. Slice with `raw[start - 1:finish - 1]`. Line and column are 1-based, with columns counted as UTF-8 characters.

| Edit | Target |
| --- | --- |
| Replace a local slot | `jobs.<JOB>.edit_targets.<id>.slots.<slot>.value_span`. Keys use canonical slot names. For example, a local `left_ring` key is addressed as `slots.ring1.value_span`, and a replacement preserves the original key spelling. Use canonical names such as `ear1`, `ring1` and `range` for new slots. A local reference also carries `record_id`. |
| Add a slot or override an inherited one locally | Destination `edit_targets.<id>.slots_table`. An absent table gives no insertion target. |
| Change the base of an inherited slot | Look up `provenance.defining_set` in the same job’s `edit_targets`, then use that definition’s local `value_span`. Preview changes to descendants and their aliases. |
| Add an equipment record | `catalog.items_table`. |
| Edit a shared equipment record | `catalog.records.<record_id>.fields.<name\|augments\|bag\|priority>` gives each existing field’s value span. A missing field gives no replacement span. Re-resolve every profile job and inspect local references, descendants and aliases for impact. |

An insertion target has `table_span` (including braces), `after` (a 1-based insertion offset), `empty`, `trailing_separator`, and optional `separator` (the last observed `,` or `;`). Insert with `raw[:after-1] + text + raw[after-1:]`. For an empty table, `after` is immediately after `{`. With a trailing separator, it is immediately past that separator. Otherwise it is immediately past the last value. For a nonempty table without a trailing separator, start `text` with a separator. When an inline comment follows the last field, keep it with that field and choose the insertion location from the original trivia up to the closing brace. If placement is ambiguous, use the copy-and-paste fallback. Resolve the complete candidate before preview and again on readback.

A plain name is a string slot value. Per-use `bag` and `priority` are available on references such as `{ref = 'cureCoat', bag = 'Wardrobe 2'}`. The reader rejects inline `{name = 'X', bag = 'Wardrobe 2'}` slot values. For a bag-constrained plain-name item, use a catalog record and replace the whole slot value with a reference.

## `rdm_slice1` fixture

`gearswap/tests/fixtures/rdm_slice1/` contains the five required files, with `invalid_sets.lua` as a separate substitution for `Sets/RDM.lua`. `Profile.lua` binds `Fictionalred`, server `123`, and RDM. Lua fixture bytes retain CRLF on checkout. `Equipment.lua` includes a UTF-8 BOM.

- `cure` resolves `midcast.Cure` from `healingBase`. It includes both rings, with Ring 1 spelled `left_ring`, and an explicit omission. It inherits an explicit unequip and leaves some slots unspecified. `midcast.CureByTier[1]` aliases it.
- `lightCure` is the sparse `midcast.Cure.LightDayWeather` overlay. Its sash inherits the catalog bag constraint and supplies a per-use priority.
- `cureCoat` has ordered exact augments and is referenced from both `cure` and `idle`. `lightSash` supplies a bag and an explicit empty augment array. Bare item names carry no augment field.
- `invalid_sets.lua` fails literal parsing with a located diagnostic and no partial profile. The app supplies inventory and stat descriptions for its comparison tests.

The harness exercises Fast Cast, normal Cure, Light day or weather, and return to current idle or engaged gear after completion or interruption. The owner's disposable-profile Windower check and Claude’s app consumer and transaction checks are separate.
