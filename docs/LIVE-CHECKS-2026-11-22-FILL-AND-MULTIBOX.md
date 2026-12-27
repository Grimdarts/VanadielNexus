# Live checks: two-file Apply, Fill from Guide, Auto-Build, addon 1.7.0 (2026-11-22)

Tests the `next/app` test build (framework 1.0.12). Nothing here is released, pushed or merged.
We go one check at a time: Claude says what each one checks, you report what you see, then we move on.

- Q5 is settled (gear changes while asleep, stunned, terrified or petrified), so it isn't tested here.
- The two-character check (a) is skipped tonight. Decision CLAUDE-20261122-03: multibox stays in the app, and a multibox tester
  tests it after release.
- Checks (b) to (d) use **Someonesmall · RDM** and the Nexus profile `rdm_live` you already have. RDM is a Wave 1
  job, and the 1.0.12 reader reads that profile cleanly (51 declared RDM sets).

## Which program

- Close the desktop app first. Run only the test build: `%USERPROFILE%\Games\VN-app\VanadielNexus.exe`.
  The two builds use the same game ports, so never run both at once.

## Setup (about 5 minutes)

1. **Set the old framework folder aside.** `GearSwap\data\PlayerSystem\` in Windower is 1.0.4. Nexus can't
   update it in place yet, so move it to `FFXI-Backups\live-2026-11-22\PlayerSystem-1.0.4\`. You do this step or
   OK Claude doing it. Nothing gets deleted.
2. **Put framework 1.0.12 in.** With your OK, Claude copies the 1.0.12 framework files from the test build into
   `GearSwap\data\PlayerSystem\` and checks every file against the framework's own list of fingerprints. No new
   profile and no new job entry: your other jobs' GearSwap files aren't touched.
3. In game, on RDM: `//gs reload`, then `//gs c ps status`.
   - [ ] No errors, and the reply starts with "Ready."
4. In the test build: `//vn scan` in game, then open **Sets** → Someonesmall · RDM.
   - [ ] The sets load, and the line under the toolbar does not say "server unknown".

## (b) Two-file Apply: a new Equipment.lua record plus a set reference

Checks that one Apply writes both files together when the piece needs an exact-copy record.

**Result 2026-11-22: PASS.** Vanya Hood into midcast.Cure head: new `vanyaHood` record + set reference in one save, two backups, no errors on reload, the exact hood went on for Cure.

1. **Sets** → pick a set (for example `precast.FC` or `midcast.Cure`) → click a slot → pick an owned piece **with
   augments** (or one you own two copies of) → **Swap in** → **Review changes…** → **Apply…**.
   - [ ] The preview lists the new `Equipment.lua` record **and** the set change, as one save.
2. Press **Yes**.
   - [ ] It says saved. `PlayerProfiles\rdm_live\Equipment.lua` and `Sets\RDM.lua` both changed, and each has a
         backup in `.backups\`.
3. In game: `//gs reload`, then do what that set is for (cast Cure, for example).
   - [ ] No errors. The exact augmented copy goes on.

## (c) Fill GearSwap Set from Guide: a free set, then an occupied one

Checks the Fill flow in both cases: a new set at a free spot, and replacing a set that already exists.

**Result 2026-11-22: PASS** (after fixes L-5 to L-9). Free: `precast.WS['Savage Blade']` from the Savage Blade guide set, 5 pieces, weapons untouched. Occupied: `midcast.Cure` replace with the Replace gate, kept Vanya Hood and Anhur Robe, new `vanyaClogs` record. Guides shortcut opened the fill after the L-9 fix. `//gs reload` clean; Cure put on the Vanya Clogs and Defending Ring.
Weapons are never written by a fill: main, sub and range (and ammo, when the guide set has a ranged weapon) show
**"Not changed (weapon slot)"**. That is expected.

1. **Free set.** **Sets** → **Fill from Guides ▾** → **Fill GearSwap Set from Guide…**. Pick a Guide set whose
   GearSwap set doesn't exist yet.
   - [ ] Each armour slot shows a choice: write, keep current, stand-in from an older guide version, or leave
         unset. Weapon slots read "Not changed (weapon slot)".
   - [ ] The confirmation lists the new set, its slots and any new `Equipment.lua` records.
   - [ ] Apply saves it. The set appears in the Sets tree.
2. **Occupied set.** Do it again for a set that already has gear (the one from (b) works).
   - [ ] The dialog needs the **Replace** tick before it lets you go on.
   - [ ] The confirmation says which slots get replaced, what stops inheriting, and which sets inherit the change.
   - [ ] Apply saves it. The weapon you had in that set is still there.
3. **Guides page shortcut.** On **Guides**, open an RDM set and press **Fill GearSwap set…**.
   - [ ] The same Fill dialog opens for that Guide set.
4. In game: `//gs reload`.
   - [ ] No errors, and the filled sets are worn in their situations.

## (d) Auto-Build Job Sets from My Inventory (RDM)

Checks the one-button build for every mapped RDM set.

**Result 2026-11-22: PASS** (after fixes L-10, L-11). 30 new sets and 7 new Equipment.lua records in one save; existing sets left unticked and untouched; weapons left alone. `//gs reload` clean; buffs, debuffs and weapon skills swapped as expected.

1. **Sets** → **Fill from Guides ▾** → **Auto-Build Job Sets from My Inventory…**.
   - [ ] One row per mapped set. Free sets are ticked; sets that already exist are unticked.
2. Leave the defaults and press Apply.
   - [ ] One confirmation lists every new set. Apply saves them all at once.
   - [ ] Slots you own nothing for are left unset (offered for the Wishlist), not filled with a wrong item.
         Weapons are left alone.
3. In game: `//gs reload`, then a few actions (idle, engage, a spell, a weapon skill).
   - [ ] No errors. The sets change as expected.

## (a) Optional: addon 1.7.0 and a second character

**Skipped on 2026-11-22** (CLAUDE-20261122-03: multibox stays; a multibox tester checks it after release). Kept for that test.
Addon 1.7.0 goes into Windower only for this part. Put 1.6.0 back before you play on the desktop app again.

1. With your OK, Claude backs up `Windower4\addons\VanadielNexus\VanadielNexus.lua` (1.6.0) to
   `FFXI-Backups\live-2026-11-22\` and copies 1.7.0 in. In game: `//lua reload vanadielnexus`, `//vn scan`.
   - [ ] **One character:** the app works as before, and no Party strip appears.
2. Log in the second character, then `//lua reload vanadielnexus` and `//vn scan` on it.
   - [ ] A **Party** strip appears with one pill per character, each showing its job.
3. Click the other character's pill.
   - [ ] Inventory and Sets switch to that character. The pill you clicked turns green.
4. `//lua unload vanadielnexus` on one character, then `//lua load vanadielnexus`.
   - [ ] Its pill disappears within about 30 seconds and comes back after the load, without restarting the app.

## After the session

1. Close the test build.
2. If you did (a): Claude puts addon 1.6.0 back from `FFXI-Backups\live-2026-11-22\` (with your OK), then
   `//lua reload vanadielnexus`.
3. Start the desktop app as usual. Framework 1.0.12 and the RDM profile can stay; the desktop app doesn't use them.

## Issue log

| # | Check | What happened | Size | Status |
|---|---|---|---|---|
| L-1 | Setup 4 | The Sets tree is headed "From your Lua (read-only)" even for a Nexus profile the app can edit (fixed text, `ui/pages/sets.py:334`). Misleading. | Small | Queued (the Sets page may be in use by the other app-lane session) |
| L-2 | (b) | Confirm dialogs: text pushed far right. The theme gave every label in a message box a 320 px minimum, including the icon label. | Small | Fixed: rule removed (all message boxes) |
| L-3 | (b) | The Yes button's "Y" was clipped. | Small | Fixed: message box buttons get a minimum width |
| L-4 | (b) | The Apply preview showed GearSwap code (`{ref = 'fcHood'} → {ref = 'vanyaHood'}` and the record in Lua). | Small | Fixed for the one-slot Apply: plain names and augments. Fill/Auto-Build preview still lists records as Lua; check in (c) |
| L-5 | (c) | Fill dialog "You own" column cut off "Weapons stay as you set them" as "Wea…" on weapon rows. | Small | Fixed in source (shows "—"; Choice says "Not changed (weapon slot)"); commit after (c) so the exe restart doesn't close the dialog |
| L-6 | (c) | Fill into a free set: a missing piece's dropdown listed "Leave unset" twice (Keep current turned into a second Leave unset). | Small | Fixed in source (`guide_seeding.for_free_destination` drops the duplicate) + test; committed `830c9fe` |
| L-7 | (c) | Fill/Auto-Build confirmation showed GearSwap quoting ('Fotia Gorget', {ref = …}, records as Lua). Rest of L-4. | Small | Fixed in source (`guide_fill.value_plain` / `record_plain`) + test; committed `830c9fe` |
| L-8 | (c) | Replace preview said "Shares record vanyaHood with other sets" when no other set uses it (it means: reuses an existing record). | Small | Fixed in source: "Uses copies already saved in Equipment.lua: …"; committed `830c9fe` |
| L-9 | (c) step 3 | Guides → "Fill GearSwap set…" said "Open a job that uses a Nexus GearSwap profile first" with RDM open. Showing Sets starts a re-read; the fill saw the page busy and refused. | Small | Fixed: the fill waits for that read, then opens + test; committed `830c9fe` |
| L-10 | (d) | Auto-Build opened too narrow: the Note column ("Has a set · tick to replace it") was cut off. | Small | Fixed: opens at 1240x760 (or 90% of the screen) |
| L-11 | (d) | **Big.** The 30-set Auto-Build confirmation was a message box taller than the screen; Yes/No were off screen, so it could not be approved. | Big, fixed now (blocked (d)) | New confirmation window: summary line, one openable row per set in a scrolling list, Open all / Close all, Apply and Cancel always in view (Cancel is the Enter default) |
| T-1 | Suite | `test_reading_changes_no_file_under_windower` failed: the running framework rewrote `rdm_live/.live/state.json` in game during the test. | Small | Test skips `.live` folders. `test_sets_page_construction_is_fast` (50 ms) also fails while FFXI and the app run: known timing flake, left alone |
| L-12 | (d) | Wish: clicking a set name in the confirmation should open it, not only the arrow. | Small | Done: a click on a set row opens/closes it + test |
| L-13 | (d) | `midcast.Enfeebling.Accuracy` was grouped under "Midcast: healing": "cura" matched inside acCURAcy. | Small | Fixed: "cura" must be a whole word; "curaga" still matches + test |
| L-14 | (d) | Long set names are cut in the middle in the Sets tree ("midcast.Enfee…g.Immunobreak") at the default splitter width. | Small | Queued (cosmetic; widening the tree shows it) |
