# Live checks: framework 1.2.32 teleport order and cooldowns (2026-12-11)

What changed: when a teleport is on cooldown, Ctrl+W (and the Dim. Ring keys) now say how long is left and
try the next one instead of timing out after 30 seconds.

- **Ctrl+W:** Warp Ring, then Warp Cudgel, then an Instant Warp scroll. Each comes out of Satchel/Sack/Case
  if that's where it is.
- **Dim. Rings:** the one you pressed first, then the other two (Holla, Dem, Mea). All three get you to
  Reisenjima.
- A fallback prints one line in the normal colour, for example
  `Warp Ring is on cooldown (ready in 2h 05m), so using Warp Cudgel.`
- When nothing is ready, one line names every wait: `No teleport ready: ...`.

**Setup:** test build with framework 1.2.32 (update it from the app), `//gs reload`. If you have no key for a
Dim. Ring, type `//gs c ps ring Dim. Ring (Holla)` instead.

What Someonesmall has (scan of 2026-12-11): Warp Ring and all three Dim. Rings in the Satchel. No Warp Cudgel
and no Instant Warp, so check 2 needs one Instant Warp scroll (any vendor, or the AH) or skips that half.

| # | Do this | You should see | Result |
|---|---|---|---|
| 1 | Use a Dim. Ring (Holla) to reach La Theine. Then press the Holla key (or type the command) again | `Dim. Ring (Holla) is on cooldown (ready in …), so using Dim. Ring (Dem).` The Dem ring comes out of the Satchel, goes on, you warp to Konschtat, and it goes back into the Satchel afterwards | |
| 2 | After a Warp Ring warp (ring now on cooldown), press Ctrl+W in town. First with no Instant Warp anywhere, then with one in the Satchel | Without the scroll: one line, `No teleport ready: Warp Ring is on cooldown (ready in …).`, and nothing is equipped. With the scroll: `Warp Ring is on cooldown (ready in …), so using Instant Warp.` The scroll comes out of the Satchel and is read | |
| 3 | With a fallback on its way (check 1 or 2), press the same key again before it fires | `<item that was chosen> cancelled.` Your normal ring comes back | |
| 4 | *(If Someonetiny runs the Nexus framework)* Ctrl+W on Someonetiny, who has two Warp Cudgels and no Warp Ring | `No Warp Ring, so using Warp Cudgel.` The Cudgel goes in the main hand and you warp; your weapon comes back afterwards, even with Weapon Lock (Win+W) on. If the game equips the copy that isn't ready, you get `Warp Cudgel is on cooldown (ready in …).` at once, not a 30-second wait | |
