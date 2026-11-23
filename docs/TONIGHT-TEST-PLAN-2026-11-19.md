# Tonight's test plan (2026-11-19)

One ordered list for tonight. It replaces jumping between the checklist, the re-test list and the runbook.

**Where things stand.** Checklist sections 1, 3, 4, 5 and 6 and the T7 preview (section 7) are done. On
2026-11-18 you found I-30 to I-40. The overnight pass fixed most of them. What's left: re-testing those fixes,
the RDM Slice 1 live check, and a few small section 2 boxes that never got checked.

**Build.** `C:\Users\Jason\Games\VN-app\VanadielNexus.exe`, rebuilt on the morning of 2026-11-19 from `3f4d641`
(last night's fixes plus the code review's follow-ups). You don't need to rebuild anything. Close the desktop app
first.

Report each item the usual way: the number, what you saw, and a screenshot if it's visual.

---

## Part 1: Re-test last night's fixes (about 15 minutes, FFXI open, RUN)

Start the test build, then in game `//lua reload vanadielnexus` and `//vn scan`. Use RUN unless an item says
otherwise.

1. **Number-pad Enter (I-36).** Sets → `Idle.Standard` → click a slot → arrow down to an owned piece → press the
   **number-pad** Enter.
   - [ ] The piece is staged, the same as with the main Enter key.
2. **Group headings (I-36).** In the same list, arrow up onto "In your wardrobes".
   - [ ] The heading stays highlighted, so you can see where you are.
   - [ ] Enter closes it. Enter again opens it.
3. **Enter on buttons (I-36).** Tab to **Swap in** or **Review changes…** and press Enter.
   - [ ] It presses the button, the same as Space.
4. **Tooltip speed (I-35).** Click an `Idle.Town` slot whose card says "From Standard", select a replacement, and
   hover the "Change it in Idle.Standard instead" checkbox.
   - [ ] The tooltip shows up in under half a second.
5. **Element words (I-39).** Open Item details for Warder's Charm +1.
   - [ ] It reads "Fire+20 Ice+20 Wind+20 / Earth+20 Lightning+20 Water+20", with no boxes or odd symbols.
6. **Couldn't read (I-32, the safe part).** On `Idle.Standard`, stage Feet: Turms Leggings +1 → the Herculean Boots
   with Accuracy+6. Open the Couldn't read list.
   - [ ] The list is shorter than last night (16 lines).
   - [ ] Wrapped lines read as whole sentences, e.g. `Enhances effect of "Protect" and "Shell" spells cast on wearer`.
   - [ ] The boots' "Triple Attack"+2 is no longer in the list. It's counted now.
   - Expected, not a bug: the rows still have `*`. That's the open `*` question at the end.
7. **Grip into a set with no Sub (I-37).** Guide upgrades → RUN → pick a grip → **Compare in Sets** → pick
   `Idle.Standard`.
   - [ ] Sub opens with the grip selected, with the Preview and side-by-side showing.
   - [ ] The panel says "Idle.Standard doesn't set Sub yet. Swap in adds a sub= line."
   - [ ] Optional: try a main weapon into a set that has no main line. Same behaviour.
   - [ ] Also try a grip you **don't** own. It opens in "Plan with any gear" with the grip selected. The code
         review found this case was still broken, and it was fixed this morning (`3f4d641`).
8. **90% text (I-38).** Settings → text size 90% → RUN `Utility.MDTTank`.
   - [ ] No overlapping lines on any slot card (Ammo, Body, Hands, Neck, Legs and Feet overlapped last night).
   - Set the text size back to 100% afterwards. 130% is still known-bad (that's I-23, not tonight).
9. **Discard question (I-26 + I-36).** Close the test build with swaps staged.
   - [ ] Enter presses **No** (the focused button), and the app stays open.
10. **Totals warning (I-31).** Only if Compare swaps fails to work out the totals at any point tonight:
    - [ ] An amber warning box appears in plain words, with a **Show details** option. Screenshot it.

**T7-P4 again (I-40), offline preview.** Skip this unless the preview has been refreshed from `next/app`. The
preview runs its own copy of the app, so last night's fix only shows there after it's refreshed. Ask me or Nova
first. If it has been refreshed: DNC → Engaged → Engaged Single-Wield Fencer → Twashtar → Compare in Sets.
- [ ] Twashtar is selected, with the Preview and side-by-side showing.

## Part 2: RDM Slice 1 live check (about 30–45 minutes, with Claude, in game)

This is the last thing blocking release, so do it together with me, one step at a time. Runbook:
`docs/SLICE1-LIVE-CHECK-RUNBOOK.md`. Steps A and B (set your RDM file aside, install framework 1.0.2) are done.
1.0.2 has been installed since 11-16.

1. **Step C: give the sets some gear.** The starter sets are empty. Put a piece or two into `precast.FC` and
   `midcast.Cure` using Swap in → Review changes… → **Apply…**. For S1.8, first add the Merlinic Hood record to
   `Equipment.lua` (I'll paste it with you).
2. **Step D: S1.1 to S1.11**, one at a time:
   - In game: S1.1 status, S1.2 Cure, S1.3 Light day or weather (skip if not available), S1.4 interrupt,
     S1.5 reload, S1.6 job change and back.
   - In the app: S1.7 profile matches the game, S1.8 augmented copy, S1.9 two pieces, S1.10 undo/redo,
     S1.11 Apply one of the two.

## Part 3: Leftover section 2 boxes (optional, about 5 minutes)

These were never ticked. I-4, I-6 and the Needs attention list already passed on 11-16.

- [ ] **Owned replacements remembered.** Click a slot, pick a replacement, go to another page and come back. The
      same replacement is still picked.
- [ ] **Focus outlines.** Press Tab through a page. Every focused button shows an outline, the cyan ones too.
- [ ] **Setup badge.** With addon 1.6.0 installed, the sidebar's Setup badge is gone without a restart.
- [ ] **Guides.** Set names show abbreviations in capitals (DT, JA, SIRD).
- [ ] **Wishlist (A26).** Pick one suggestion, then a different one. The slot changes to the new item's slot.

Still skipped: 5.10, which needs a second character.

## Two decisions for you (any time, a few words each)

1. **The `*` rule (I-32).** Today one unreadable line puts `*` on every stat, and a stat that should show 0 shows
   "?" instead. My pick: **option 2**. Keep a hand-checked list of effects that are clearly not stats ("Resist
   Silence", Counter, Subtle Blow, Movement speed, "Vallation duration"...), list them once as "Not a counted
   stat", and only unknown text still marks everything. You can add **option 4** on top: one line under the
   table instead of a `*` on every row. Full options in `VanadielNexus\docs\TEST-RUN-2026-11-14.md`, "Fix pass
   2026-11-19". Reply "2", "2+4", "keep" or "3".
2. **New stats (I-32).** Should Counter, Subtle Blow, Inquartata, Movement speed, Resist <status>, elemental
   resistance and `"Fast Cast"+N` without % become counted stats? They aren't in `STAT-FAMILIES.md` yet, so the
   reader skips them. Yes/no, or pick some.

After tonight: the I-23 design review (Compare swaps area and the 130% layout), then release on your word.
