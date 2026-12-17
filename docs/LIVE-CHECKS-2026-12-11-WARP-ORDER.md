# Live checks: framework 1.2.32 teleport order and cooldowns (2026-12-11), 1.2.34-1.2.35 Warp spells (2026-12-12)

What changed: when a teleport is on cooldown, Ctrl+W (and the Dim. Ring keys) now say how long is left and
try the next one instead of timing out after 30 seconds.

- **Ctrl+W:** Warp Ring, then Warp Cudgel, then an Instant Warp scroll. Each comes out of Satchel/Sack/Case
  if that's where it is.
- **Dim. Rings:** the one you pressed first, then the other two (Holla, Dem, Mea). All three get you to
  Reisenjima.
- A fallback prints one line in the normal colour, for example
  `Warp Ring is on cooldown (ready in 2h 05m), so using Warp Cudgel.`
- When nothing is ready, one line names every wait: `No teleport ready: ...`.

**Setup:** test build with framework 1.2.34 (rows 5-9 are new in 1.2.34; Warp and Warp II only on BLM main or /BLM, so on other jobs a targeted party member changes nothing) (update it from the app), `//gs reload`. If you have no key for a
Dim. Ring, type `//gs c ps ring Dim. Ring (Holla)` instead.

What Smalls has (scan of 2026-12-11): Warp Ring and all three Dim. Rings in the Satchel. No Warp Cudgel
and no Instant Warp, so check 2 needs one Instant Warp scroll (any vendor, or the AH) or skips that half.

| # | Do this | You should see | Result |
|---|---|---|---|
| 1 | Use a Dim. Ring (Holla) to reach La Theine. Then press the Holla key (or type the command) again | `Dim. Ring (Holla) is on cooldown (ready in …), so using Dim. Ring (Dem).` The Dem ring comes out of the Satchel, goes on, you warp to Konschtat, and it goes back into the Satchel afterwards | **Pass** (2026-12-13 part 5): The owner cycled through all the Dim. Rings and each one worked |
| 2 | After a Warp Ring warp (ring now on cooldown), press Ctrl+W in town. First with no Instant Warp anywhere, then with one in the Satchel | Without the scroll: one line, `No teleport ready: Warp Ring is on cooldown (ready in …).`, and nothing is equipped. With the scroll: `Warp Ring is on cooldown (ready in …), so using Instant Warp.` The scroll comes out of the Satchel and is read | **Fail** (2026-12-13): `Instant Warp has no charges left` with a scroll in the bags (I37). Fixed in 1.2.36. **Pass on 1.2.36** (2026-12-13 part 5, Smalls RDM/NIN): ring, then Cudgel, then the scroll with about 15 seconds left on the Cudgel. The no-scroll half was not re-run on 1.2.36 |
| 3 | With a fallback on its way (check 1 or 2), press the same key again before it fires | `<item that was chosen> cancelled.` Your normal ring comes back | **Pass** (2026-12-13), with the Warp Cudgel as the fallback |
| 4 | *(If Tiny runs the Nexus framework)* Ctrl+W on Tiny, who has two Warp Cudgels and no Warp Ring | `No Warp Ring, so using Warp Cudgel.` The Cudgel goes in the main hand and you warp; your weapon comes back afterwards, even with Weapon Lock (Win+W) on. If the game equips the copy that isn't ready, you get `Warp Cudgel is on cooldown (ready in …).` at once, not a 30-second wait | **Pass** (2026-12-13 part 5, Tiny) |
| 5 | *(1.2.34)* On **BLM** (main job), in town, enough MP, Warp off recast: press Ctrl+W | `Casting Warp (BLM).` You cast Warp on yourself; no ring or item comes out | **Skipped** (2026-12-13, the owner): same code as /BLM, which passed (checks 6 and 10) |
| 6 | *(1.2.34)* On a job with **/BLM** (subjob level 17 or more): press Ctrl+W | `Casting Warp (/BLM).` and you cast Warp |  **Pass** (2026-12-12, RDM/BLM): Warp cast on Smalls. The owner: it went off before he could move, so 1.2.35 adds a 3-second wait (checks 10-11) |
| 7 | *(1.2.34)* As BLM or /BLM with **under 100 MP** (spend it, or take off MP gear), press Ctrl+W. Then press Ctrl+W again before the ring fires, to cancel | `Warp needs 100 MP (you have …), so using Warp Ring.` and the Warp Ring path starts as in checks 1-2 (or the next ready item); the second press cancels it. (Warp's recast is short, so being on recast is hard to catch; Silence gives its own reason the same way) | **First half pass** (2026-12-12, /BLM 42 MP): `Warp needs 100 MP (you have 42), so using Warp Ring.` Cancel not caught: the ring warped Smalls (re-check) **Cancel pass** (2026-12-13): ring cancelled, message shown |
| 8 | *(1.2.34, needs Tiny in your party)* As BLM (level 40+) or /BLM (sub 40+), target **Tiny** and press Ctrl+W | `Casting Warp II on Someonetiny.` You cast Warp II on Tiny and he warps; you stay where you are |  **Pass** (2026-12-12, RDM/BLM, Tiny in party): Ctrl+W cast Warp II and Tiny warped away. The owner: add a second-press cancel for the Warp spells too |
| 9 | *(1.2.34)* Target Tiny with **under 150 MP** (or right after check 8 while Warp II is still on recast) and press Ctrl+W. Then target nobody (Esc) and press Ctrl+W | First: `Warp II not cast on Someonetiny: Warp II needs 150 MP (you have …). Nothing else used, so you stay put.` Nothing is equipped or used. Second: the normal order (Warp on you, or your ring) | **Part 1 pass** (2026-12-12, 32 MP, Tiny in party): `Warp II not cast on Someonetiny: Warp II needs 150 MP (you have 32). Nothing else used, so you stay put.` First try failed only because Tiny was not in the party yet (then it used the self-Warp path, as designed) |
| 10 | *(1.2.35)* As /BLM with 100+ MP, nothing targeted: press Ctrl+W, then again within 3 seconds. Then press it once and wait | Press 1: `Casting Warp (/BLM) in 3 seconds (press Ctrl+W again to cancel).` Press 2: `Warp cancelled.`, nothing cast. Single press: Warp is cast after about 3 seconds | **Pass** (2026-12-13) |
| 11 | *(1.2.35)* Target Tiny (in the party), 150+ MP: Ctrl+W, then again within 3 seconds. Then once more and wait | Party chat: `Warping Someonetiny in 3 seconds!`, then `Warp cancelled.`, and nothing cast. The single press casts Warp II on Tiny after about 3 seconds | **Pass** (2026-12-13) |
| 12 | *(1.2.35, I34)* Right after a Warp Ring warp (ring on its 10-minute cooldown), Ctrl+W on a job without BLM (or under 100 MP) | `Warp Ring is on cooldown (ready in …), so using Warp Cudgel.` (no `Enchantment timed out.`). Press Ctrl+W again within a few seconds: `Warp Cudgel cancelled.`, weapon back | **Pass** (2026-12-13): cooldown times shown and counting down, Cudgel used, second press cancelled it |
| 13 | *(1.2.35)* App: Settings → GearSwap settings → Shared: set **Wait before casting Warp or Warp II with Ctrl+W** to 5, save, `//gs reload`, Ctrl+W (Warp on you), cancel with a second press. Then set it back to 3 | Chat says `in 5 seconds`, and the cast waits 5 seconds. 0 would cast at once | **Pass** (2026-12-13) |
