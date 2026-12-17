# Live checks: Remove from set (I27, 2026-12-11)

What changed: the Sets page can now take a piece out of a Nexus set. Click a slot, then **Remove from set…**
under **Open job file**. It offers two ways, and only the ones that change something:

- **Leave the slot alone:** the set stops changing that slot, so whatever you're wearing there stays on.
  The app deletes the slot's line. When the set builds on another set that would fill the slot anyway, it
  writes `{omit = true}` instead, and the page shows that slot as "Left empty".
- **Take the piece off:** the set unequips the slot while it's worn (`{empty = true}`, shown as "Unequip").

Same safety steps as Apply for swaps: the preview lists every set that changes (sets that build on this one
too), a backup goes in the profile's `.backups` folder, then `//gs reload` in game. The button doesn't
appear for your own (non-Nexus) Lua or on an empty slot.

**Setup:** test build, Smalls on RDM (Nexus profile), fresh `//vn scan`. Pick pieces you can put back
afterwards with Swap in. Every change has a backup in `.backups`.

| # | Do this | You should see | Result |
|---|---|---|---|
| 1 | Sets → an RDM set with a piece written in it (e.g. a ring in a midcast set) → click the slot | **Remove from set…** under Open job file. Clicking it offers **Leave the slot alone** and **Take the piece off** | **Pass with a bug** (2026-12-12, Cure set Ring 1): the box and its wording are right, but the two choice buttons cut their text off (`e the slot a`, `e the piece`), so they can't be read. Logged as I28, fix after the session. **Re-check 2026-12-12 (part 3): pass**, both buttons read in full |
| 2 | Choose **Leave the slot alone** → read the preview → Yes | Preview: `<set> · <slot>: <piece> → Not set`, plus any sets that build on it. After Yes the slot shows empty/Not set, and `Sets/RDM.lua` has lost just that one line (Open job file). `//gs reload`, cast into the set: that slot keeps what you had on | **Pass** (2026-12-12, screenshots): preview `midcast.Cure · Ring 1: Defending Ring → Not set`; slot shows Not set; Claude compared `Sets/RDM.lua` with the pre-test copy: only `ring1 = 'Defending Ring'` left the cure line, backup `RDM.20261212T151637Z.lua` made. Cure II in game: midcast changes no left ring. Found: **Open job file** opens the short `Someonesmall_RDM.lua` starter file, not `Sets/RDM.lua` where the sets are (I29) |
| 3 | A slot the set gets from the set it builds on (cell says "From …") → Remove from set… → **Leave the slot alone** | Preview: `<piece> → Left empty`. After Yes the cell says Left empty, and the base set still has its piece | **Skipped, can't happen in the owner's files** (2026-12-12): Claude suggested midcast.Cure.LightDayWeather, but the page shows its other slots as Not specified, not From. Checked: no set in any of the owner's profiles uses `bases` (a set building on another), so there is no inherited slot to remove. The `{omit = true}` path stays covered by the automated tests only |
| 4 | Another slot → **Take the piece off** → Yes. `//gs reload`, use the set in game | Preview `→ Unequip`. In game that slot comes off while the set is worn | **Pass** (2026-12-12, screenshots): Cure set Back shows Unequip / Removes gear; file has `back = {empty = true}`; Cure II midcast shows `back empty`, aftercast puts Solemnity Cape back |
| 5 | Stage a swap on a slot, then remove that same slot | The status line says the staged swap was dropped; nothing else is staged for that slot | **Pass** (2026-12-12, screenshots): staged Ear 1 Mendi. → Alabaster, then Leave the slot alone; status `Left alone: Ear 1 in midcast.Cure (Sets/RDM.lua). Its staged swap was dropped.`, bottom back to No swaps staged. (The swap panel's `Location ambiguous · search for sets.midcast.Cure` is the same hint problem as I29) |
| 6 | Put a piece back with Swap in → Review → Apply | Works as before: the removed slot is filled again | **Pass with a bug** (2026-12-12, screenshots): Ear 1, Ring 1 and Back put back with Swap in → Review → Apply, one Apply each. After Ring 1's Apply the swap stayed staged as `Defending Ring → Defending Ring`; a second Apply said `The set already resolves to this piece`; the owner removed the staged swap by hand (I30). Claude compared the file: same pieces as before the test, now written in a different order and Ring 1 as `{ref = 'defendingRing'}` (the Equipment.lua record) instead of the plain name; works the same. The owner wants **Apply all** (S26) |
