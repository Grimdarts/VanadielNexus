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
| 1 | Sets → an RDM set with a piece written in it (e.g. a ring in a midcast set) → click the slot | **Remove from set…** under Open job file. Clicking it offers **Leave the slot alone** and **Take the piece off** | |
| 2 | Choose **Leave the slot alone** → read the preview → Yes | Preview: `<set> · <slot>: <piece> → Not set`, plus any sets that build on it. After Yes the slot shows empty/Not set, and `Sets/RDM.lua` has lost just that one line (Open job file). `//gs reload`, cast into the set: that slot keeps what you had on | |
| 3 | A slot the set gets from the set it builds on (cell says "From …") → Remove from set… → **Leave the slot alone** | Preview: `<piece> → Left empty`. After Yes the cell says Left empty, and the base set still has its piece | |
| 4 | Another slot → **Take the piece off** → Yes. `//gs reload`, use the set in game | Preview `→ Unequip`. In game that slot comes off while the set is worn | |
| 5 | Stage a swap on a slot, then remove that same slot | The status line says the staged swap was dropped; nothing else is staged for that slot | |
| 6 | Put a piece back with Swap in → Review → Apply | Works as before: the removed slot is filled again | |
