# Next-cycle test build: checklist (2026-11-09, sections 4 and 5 added 2026-11-11)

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

For the new T7 catalog, see [section 7](#7-t7-candidate-preview-offline). It has its own offline launcher.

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

## 4. Slot cards, footer, Review and planning (new, added 2026-11-11)

Needs a test build made on or after 2026-11-11. Use the same job as section 3.

### Slot cards

1. Pick a set that builds on another set (for example an Idle set built with `set_combine`).
   - [ ] Each slot card has a small line under the item: "Set here", "From <other set>", "Removes gear" or
         "Not set". The bag is still shown too.
   - [ ] Hovering "Not set" or "Removes gear" explains the difference.
2. Stage a swap in one slot (as in section 3).
   - [ ] That card gets a thicker cyan border and a faint cyan tint, shows the new item, and below it
         "Staged" with the old item crossed out.
   - [ ] The staged card still looks different from the card you have clicked on (selected).
3. Press ✕ on its chip in Compare swaps.
   - [ ] The card goes back to normal straight away.

### Footer

4. With nothing staged, look under the middle column.
   - [ ] It reads "No swaps staged".
5. Stage two swaps.
   - [ ] It reads "2 staged · not saved", a short summary, **Undo** and **Review changes…**.
   - [ ] **Review changes…** is the only bright (cyan) button on the page. "Copy slot line" is plain now.
6. Click the summary text.
   - [ ] The Compare swaps tab comes to the front.
7. Press **Undo** (or Ctrl+Z).
   - [ ] The last swap goes away, the other stays.

### Review changes

8. Stage two swaps again and press **Review changes…**.
   - [ ] A window titled "Review changes · <set>" lists each change: the slot, old → new, and where in your Lua
         it goes.
   - [ ] There is a short "How to paste" guide and the buttons **Copy full set** (or **Copy changes**) and **Close**.
   - [ ] If **Copy full set** is greyed out, a line under it says why.
9. Press **Copy full set** (or **Copy changes**). Paste into Notepad (not your real Lua).
   - [ ] The pasted text is your set with the two new items in place. Nothing else in the set changed.
   - [ ] The status line says what was copied. The swaps are still staged (copying never clears them).
10. Press **Copy** next to one change only. Paste into Notepad.
    - [ ] Only that one line or change is pasted.
11. Optional, on a throwaway copy of your job file only: paste the full set into the copy, save, and press
    **Reload** in the app.
    - [ ] The swaps you pasted disappear from the chips, because the file now has them.

### Planning with gear you don't own

12. Click a slot, then press **Plan with gear you don't own** (top right of the replacements list).
    - [ ] The list now shows gear you don't own that fits the slot and job, marked "Not owned". The button
          reads "Back to gear you own".
13. Type part of a name in the filter, pick a piece, press **Swap in**.
    - [ ] The slot card has a dashed border and says "Planned".
    - [ ] Compare swaps counts it with its listed stats.
14. Click another slot.
    - [ ] The list is back on gear you own.

### Change it in the base set instead

15. Click a slot whose card says "From <other set>". Select a replacement.
    - [ ] A checkbox reads "Change it in <other set> instead (also changes N sets)". Hovering lists those sets.
16. Tick it, stage the swap, open **Review changes…**.
    - [ ] The change says it goes into the other set and names the sets it also changes.
17. Untick it.
    - [ ] Review now shows it as a change in the set you are looking at.

## 5. Keyboard, Compare in Sets, bigger text (new, added late 2026-11-11)

Needs a test build made after 23:00 on 2026-11-11 (DT7, DT8, DT10).

### Keyboard (Sets)

1. Click an empty spot in the slot grid, then use the arrow keys.
   - [ ] A thin dotted ring moves between slot cards. It looks different from the clicked (selected) card.
2. Press **Enter** on a slot.
   - [ ] The slot panel opens and **Up/Down** move through its candidates (the tally doesn't change yet).
3. Press **Enter** on a candidate you own.
   - [ ] It is staged, the same as pressing **Swap in**.
4. Press **Ctrl+Z**.
   - [ ] The swap is undone.
5. Stage it again, then press **Esc**.
   - [ ] The panel closes (or, in a wide window, the ring goes back to the grid) and the swap stays staged.
6. Type in the search box, then press **Ctrl+Z** there.
   - [ ] Only the typing is undone; your staged swap stays.

### Compare in Sets (from Guide upgrades)

7. In **Guide upgrades**, pick a set for a job you have a GearSwap file for, and click one piece in the list.
   - [ ] **Compare in Sets** is enabled (it stays greyed out for "Not specified" rows).
8. Click **Compare in Sets**.
   - [ ] Sets switches to that character and job and asks which set to try it in.
   - [ ] After you pick one, that slot is open with the piece selected as a Preview. Nothing is staged.
   - [ ] If you don't own it, the panel is in "Plan with any gear" with the piece selected.
   - [ ] "← Back to Guide upgrades" at the top of the panel takes you back.
9. Try it from a guide for a job with no GearSwap file.
   - [ ] A message says "No GearSwap file for <character> <job>." and you stay on Guide upgrades.
10. Stage a swap in Sets, then use Compare in Sets from a guide for another character.
    - [ ] You are asked about the staged swaps first; **No** leaves both pages as they were.

### Bigger text

11. In Settings, set the text size to 130%, then open Sets in a normal-size window and click a slot.
    - [ ] The slot panel doesn't cover the footer: **Undo** and **Review changes…** are still visible.
    - [ ] "Review changes…" isn't cut off, and the panel's lines aren't cut at the right edge.
    - Known: in a very small window (about 900×600) at 130% the set names in the tree get shortened.
12. Set the text size to 90%.
    - [ ] No text gets smaller than the small grey captions are at 100%.

## 6. Re-check the fixes from 2026-11-17 (quick, before section 4 step 8)

Use RUN `Idle.Standard`, as on 2026-11-17.

1. Pick **Compare against: sets.Cures**, then click another set.
   - [ ] Compare against is back to "This set before swaps" (I-22).
2. Stage Feet: Turms Leggings +1 → the Herculean Boots with Accuracy+6 in its augments.
   - [ ] Accuracy reads **−32** (not −38) and Attack **+11** (not +10). Open the Accuracy arrow: the boots'
         augment is part of the amount (I-24).
   - [ ] Fewer rows have a `*`: Futhark Torque's "Rank 20" no longer counts as unreadable, and "Regain" on Turms Cap
         +1 is read (I-24).
3. Stage a second swap, then click one chip.
   - [ ] The rows it changed are clearly tinted cyan with cyan text, not only bold (I-25).
4. Stage Ring 1: Stikini Ring +1 → Artificer's Ring.
   - [ ] All magic skills reads 8 → 0, not "?" (I-29).
5. Click another slot, then click the staged Ring 1 card again.
   - [ ] Artificer's Ring is already selected in the list, and the side-by-side and copy area show (I-28).
6. Look at the cards on `Idle.Town`.
   - [ ] They read "From Standard" (not "From Idle…dard"); hovering says the piece comes from Idle.Standard (I-27).
7. Close the test build with swaps staged.
   - [ ] **No** is the highlighted button, and the message lists each set with its character and job (I-26).
         Press No.

## 7. T7 candidate preview (offline)

### T7 Guide upgrades offline preview

Open `C:\Users\Jason\AppData\Local\VanadielNexus-Offline\T7-20261118\preview\Launch-T7-Offline-Preview.ps1` in PowerShell. The window title is **Vana'diel Nexus — T7 Offline Preview**. It starts with fictional data and opens Guide upgrades. You can do these checks with FFXI closed.

- [ ] **T7-P1 — Launch.** Guide upgrades opens without a catalog error, the job picker includes all 22 jobs, and the character picker shows **Fictional**.
- [ ] **T7-P2 — New guide targets.** Open the following from the Job → Purpose → Set pickers and confirm each opens its equipment table. DRG: Angon, Ancient Circle, Healing Breath Trigger. PUP: Howling Fist, Overdrive Valoredge. DNC: Engaged Single-Wield Fencer, Engaged Low Haste, Curing Waltz (Self). RUN: Pflug. SMN: Healing Ruby II.
- [ ] **T7-P3 — Saved history.** Select **Fictional** and open the preloaded BST target from the saved-target picker. It shows the replacement notice. Leave it on the saved revision.
- [ ] **T7-P4 — Guide to Sets.** Open DNC → Engaged → **Engaged Single-Wield Fencer**. Select **Twashtar**, press **Compare in Sets**, and choose the fictional Engaged set. Sets opens Main with Twashtar selected as a Preview and shows **No swaps staged**.

Report the test ID, the job and target if relevant, what you saw, and a screenshot if the problem is visual.

### Coordinated in-game check

RDM Cure Slice 1 is a separate session with Claude. Resume at S1.1 using the [Slice 1 live runbook](SLICE1-LIVE-CHECK-RUNBOOK.md).

## Not built yet, so don't test

- "Apply to <file>" in Review (writes the file for you). It comes with the GearSwap framework check, which we do
  together, one step at a time (second try pending, see the status doc).
- Anything from Nova's GearSwap framework. That lane is separate.

## What to send back

For each unchecked box: the box, what you saw, and a screenshot if it's visual. Mismatched numbers are the most
useful thing to report: the stat, the two items, and what the game or your own math says.
