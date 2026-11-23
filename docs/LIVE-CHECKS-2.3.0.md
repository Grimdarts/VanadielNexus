# Live checks: 2.3.0 release (Someonesmall, 2026-11-23)

Test app: `C:\Users\Jason\Games\VN-app\VanadielNexus.exe` (built 15:51 from `next/app`). Everything runs on
Someonesmall. Restore point: `FFXI-Backups\pre-live-test-snapshot-2026-11-23\`. Claude restores it when the test ends.

Claude logs issues as we go (bottom table), fixes small ones on the spot and queues big ones.

## A. Gear popup (app only, game not needed)

1. Gear page: rest the mouse on an owned item.
   - [ ] The popup opens beside the item, in plain words (no item numbers, codes or "unreported"), with your copies and augments.
   - [ ] Moving onto the popup keeps it open; moving away closes it.
2. Press **Alt+I** on a row, then **Esc**.
   - [ ] Alt+I keeps it open (**Pinned**); Esc closes it.
3. Guides page: hover a piece in a recommended set.
   - [ ] Same popup; an item you own two of shows a copy picker.
4. Sets page (RDM): stage a swap in a slot, or hover an owned replacement.
   - [ ] Side by side: **In the set now** | **Swapping in**, with key stat changes underneath and no red or green.
5. Settings → Appearance: untick **Show item popups on hover**.
   - [ ] Hover no longer opens popups; Alt+I still does. Tick it again afterwards.

## B. Addon 1.7.0 (solo)

1. Start FFXI on Someonesmall (RDM). In the app, open the **Setup** checklist in the top bar and click **Install** for the addon.
2. In game: `//lua reload vanadielnexus`.
   - [ ] The top bar says the game is connected.
   - [ ] `//vn scan` brings a fresh inventory (Inventory page time updates).
3. `//lua reload vanadielnexus` again.
   - [ ] It reconnects on its own.

## C. GearSwap framework update (1.0.12 → 1.0.14)

1. Settings → **GearSwap framework**.
   - [ ] It says an update is available, 1.0.12 to 1.0.14, in plain words.
2. Click **Update**.
   - [ ] It says it updated to 1.0.14.
3. In game: `//gs reload`, then `//gs c ps status`.
   - [ ] No errors; status starts with "Ready."; RDM idle and engaged gear still swap.

## D. Add BLM, WAR and THF to Someonesmall

1. Settings → GearSwap framework → **Set up a character…** → Someonesmall.
   - [ ] RDM shows as already set up; RUN, SMN, BLU, BST, COR, NIN, SCH show as not offered (they have your own files).
2. Tick **BLM**, **WAR**, **THF** → **Add jobs**.
   - [ ] It says the three jobs were added to your existing profile.

## E. One job from each wave

For each of BLM, WAR, THF: change job in game (GearSwap loads the new file), then `//gs c ps status`.

| Job | Check |
|---|---|
| BLM | [ ] loads, "Ready." · [ ] idle ↔ engaged swap · [ ] one nuke (e.g. Stone) swaps to the nuke set · [ ] one weapon skill |
| WAR | [ ] loads, "Ready." · [ ] idle ↔ engaged swap · [ ] Berserk (or another JA) · [ ] one weapon skill |
| THF | [ ] loads, "Ready." · [ ] idle ↔ engaged swap · [ ] one JA (e.g. Sneak Attack) · [ ] one weapon skill |

New jobs start with empty starter sets, so "swaps" here means no errors and GearSwap reports the right set;
there may be no gear in it yet. Optional: **Fill from Guide** one set on one of them.

## F. G13 (back on RDM)

Follow `docs/LIVE-CHECKS-G13.md`, starting at Setup step 2 (step 1 is done in C). Fresh Windower start first if you
played any of your own 7 jobs this session.

## G. Restore (Claude)

- [ ] Every file the test created or changed is in Review Before Deleting with an `_INDEX.md` row.
- [ ] GearSwap `data`, `scripts`, the addon and the app's data match the snapshot's checksums.

## Issues

| # | Step | What happened | Size | Status |
|---|---|---|---|---|
