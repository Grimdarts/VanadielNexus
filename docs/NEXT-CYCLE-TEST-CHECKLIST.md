# Next-cycle test build: checklist (2026-11-09)

Tests the `next/app` branch. Nothing here is released, pushed or merged.

## Which program

| To do this | Start this |
|---|---|
| Play normally | The desktop shortcut (your 2.2.0 build in `Games\VanadielNexus`) |
| Test | `C:\Users\Jason\Games\VN-app\VanadielNexus.exe` |

- Run only one of the two at a time. Both talk to the game on the same ports.
- FFXI is the same game either way. There is no test server.
- The test build has its own `data` folder: a copy of your real data taken at 19:35 on 2026-11-09. Anything you
  change in the test build stays there and never reaches your real app.
- When you finish: close the test build and start the desktop one again.

## 1. Server tag (2 minutes, in game)

1. Close the desktop app. Start the test build.
2. In game: `//lua reload vanadielnexus`, then `//vn scan`.
3. Open **Sets**. The line under the toolbar shows your character and inventory age.

- [ ] The line does **not** say "server unknown".

If it still says "server unknown", stop here and tell me. Section 3 depends on it.

## 2. The small fixes from 2.2.0

- [ ] **Sets, Owned replacements.** Click a slot, pick a replacement, go to another page and come back. The same
      replacement is still picked.
- [ ] **Sets, upgrade badge.** An upgrade badge never points to a copy the same set already wears in another
      slot.
- [ ] **Sets, tabs.** The tabs under the grid read "Needs attention" and "Compare swaps", with no stray underline.
- [ ] **Keyboard focus.** Press Tab through a page. Every button shows a visible outline when focused, the cyan
      ones too.
- [ ] **Needs attention.** The list is compact at the top of its tab, not stretched to fill it.
- [ ] **Setup badge.** With addon 1.6.0 installed, the sidebar's Setup badge is gone without restarting the app.
- [ ] **Guides.** Set names show abbreviations in capitals (DT, JA, SIRD).
- [ ] **Wishlist (A26).** Pick one suggestion, then pick a different one. The slot changes to the new item's slot.

## 3. Swap and compare (new)

Use any job with a GearSwap file. RUN or RDM is a good choice.

1. Open **Sets**, pick a set, open the **Compare swaps** tab.
   - [ ] It shows a one-line how-to and the set's own totals in a **Now** column.
2. Click a slot that has an owned replacement in a wardrobe. Select the replacement.
   - [ ] "In the set now" and "Swapping in · Preview" appear side by side with each piece's text.
   - [ ] The totals have **not** changed yet.
3. Press **Swap in**.
   - [ ] Compare swaps comes to the front with a chip like "Head: Old → New".
   - [ ] The table shows Now, After and Change. Changes read "+5" or "−3", with no good/bad colours.
   - [ ] The set gets a cyan dot in the set tree.
   - [ ] The button now reads "Replace staged swap", with "Staged: <item>" and "Remove swap" beside it.
4. Open a changed stat's arrow.
   - [ ] It lists the swap that caused the change, with its amount.
5. Stage a second swap in another slot. Click one chip.
   - [ ] Only the stats that swap changed are highlighted.
6. Press the ✕ on a chip.
   - [ ] Only that swap goes away. The other stays.
7. Pick a set with two rings (or earrings). Stage one ring copy in Ring 1, then click Ring 2.
   - [ ] The same copy is greyed out as "Used in Ring 1" and can't be swapped in twice.
8. Look at another set and come back.
   - [ ] Your staged swaps are still there.
9. Close the test build with swaps staged.
   - [ ] It asks before discarding them.

Reading the table: `?` means the app couldn't work the value out. `*` means the number is partial, because some
text on those items couldn't be read. Latent and other conditional effects are listed under "Only under conditions"
and are never added to the totals.

## Not built yet, so don't test

- Saving or copying a set of staged swaps (the footer with "Review changes…"). Staged swaps can't be written to
  your Lua yet. "Copy slot line" still works as it did in 2.2.0.
- Staged marks on the slot cards. The grid still shows the set's own piece; the chips show what is staged.
- Planning with gear you don't own.
- Anything from Nova's GearSwap framework. That lane is separate.

## What to send back

For each unchecked box: the box, what you saw, and a screenshot if it's visual. Mismatched numbers are the most
useful thing to report: the stat, the two items, and what the game or your own math says.
