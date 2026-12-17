# S14 upgrade data

Run `py -3 tools/build_jse_upgrades.py` from the repository root to build
the app resource and the offline Windower item fixture. Pass a different
Windower folder as the first argument if needed. The builder reads
`res/items.lua` and checks the reforged selectors against the armour catalog.

The editable facts are in `stages-<JOB>.json`. In `result` and `needs`, use
a reforged tier or a Windower item name. For same-name variants, supply
`tier` or `name` together with `races`, the Windower race mask. Record the
actual BG-Wiki stage page in `page`, as a path relative to `/ffxi/`. Record
the recipe in `how`, `where`, `materials` (objects with `name` and `need`),
`costs`, and `condition`. When a field still needs source confirmation,
mark the stage `check: true` and put the gap in `note`.

The December 10, 2026 extraction used the 22 Artifact, Relic and Empyrean
stage pages opened from the owner's Chrome session. Page text for review is
saved outside the repository in
`%USERPROFILE%\Games\Archive\S14-bgwiki-pages`. The app resource and
source records contain item names, quantities and paraphrased player steps.

The two Omen trades for Artifact +3 use a single stage. The note identifies
the second trade's materials. Old Relic +2 shares an item ID across its
unaugmented and augmented forms. Both recipes are recorded, and the
condition tells the player which one applies. The scan ID alone cannot
choose between them.
