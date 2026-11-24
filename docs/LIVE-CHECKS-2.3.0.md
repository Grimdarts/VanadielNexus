# Live checks: 2.3.0 release (Someonesmall, 2026-11-23)

Test app: `C:\Users\Jason\Games\VN-app\VanadielNexus.exe` (rebuilt 2026-11-24 from `next/app` `761a81d` or later,
with the World Map and Skillchain Calculator). Everything runs on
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
6. Guides page: pick SMN, then DNC.
   - [ ] The new sets are there: SMN **Healing Ruby II**; DNC **Curing Waltz (self)**, **Engaged (Fencer)**,
     **Engaged (low haste)**. (Also new: DRG Ancient Circle, Angon, Healing Breath trigger; PUP Howling Fist,
     Overdrive (Valoredge); RUN Pflug.)
   - [ ] A guide target you saved before this build still opens, with no update banner.
7. Sets page (RDM, your Nexus profile).
   - [ ] The list heading no longer says "read-only" (fix L-1).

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
| BLM | [ ] loads, "Ready." · [ ] idle ↔ engaged swap · [ ] one nuke (e.g. Stone) swaps to the nuke set |
| WAR | [ ] loads, "Ready." · [ ] idle ↔ engaged swap · [ ] Berserk (or another JA) |
| THF | [ ] loads, "Ready." · [ ] idle ↔ engaged swap · [ ] one JA (e.g. Sneak Attack) |
| Any one | [ ] one weapon skill on whichever job is easiest (WAR or THF on an easy mob near a home point) |

The jobs are about level 50 (sub jobs) and gear doesn't matter: new jobs start with empty starter sets, so "swaps"
here means no errors and GearSwap reports the right set. One weapon skill in total is enough, because the weapon skill
path is the same on every job. Grab a weapon from storage first if a job has none (WAR: axe or great axe; THF:
dagger). Optional: **Fill from Guide** one set on one of them.

## F. G13 (back on RDM)

Follow `docs/LIVE-CHECKS-G13.md`, starting at Setup step 2 (step 1 is done in C). Fresh Windower start first if you
played any of your own 7 jobs this session.

## G. World Map (app only; game optional)

Added 2026-11-24: the World Map and Skillchain Calculator ship in this release too.

1. Click **World Map** (◎) in the sidebar.
   - [ ] The map opens, readable, with the **Legend** box in a corner; **Hide** folds it away and **Show** brings it back.
2. Pick a zone in **From:**, then click a zone far away (or type it in the search box).
   - [ ] A gold route appears, and the steps are listed beside the map.
3. Click Batallia Downs → **Zone map**.
   - [ ] A map window opens with tabs in this order: **NMs**, **Map**, **Elementals**, **Fishing**. NMs shows the red pop spots.
   - [ ] Zoom and drag work; the picture's source (FFXIclopedia) is named with a link.
4. Spot-check a few zones you know (a dungeon with floors, a city, a past [S] zone, a Dynamis zone).
   - [ ] The tabs show that zone's maps, annotated ones first, with sensible names ("NMs, map 2", "Map (North)").
   - Any wrong map: note the zone and tab in the Issues table (fixed later, not a release blocker).
5. Zoom far in on a zone whose map you've opened.
   - [ ] A small preview of its map shows on the zone's box.
6. Find the Sortie or Odyssey box.
   - [ ] It has a gold **Map & Objectives** tag, and the button opens its maps and objectives.
7. Optional, with the game running: change zones.
   - [ ] The map marks your live zone.

## H. Skillchain Calculator (app only)

1. Click **Skillchain Calculator** (⇄) in the sidebar. **Add member**: RDM, Naegling, tick Savage Blade.
   **Add member**: COR, Fomalhaut, tick Last Stand. **Maximum actions** 2.
   - [ ] Weapons are found by typing; each member shows in the party list.
2. **Explore all results** → **Find routes**.
   - [ ] **Light** is listed, with the close bursting Fire, Wind, Lightning and Light.
3. Pick **Light** as the target → **Find routes**.
   - [ ] The shortest routes come first, in order (player, weapon skill, skillchain, burst elements).
4. Edit the COR, set Aeonic aftermath to level 3, and run again.
   - [ ] Last Stand twice gives **Radiance**. At aftermath level 1 there's no Radiance, but Double Light is offered.
5. Add a SCH or BLU and open its **Spells and pets** tab; add one chain spell (SCH: Immanence charges; BLU: one Chain Affinity spell).
   - [ ] Routes mixing the spell with weapon skills appear.
6. Add a SMN (one avatar, one pact) or BST (one pet, Ready charges).
   - [ ] Pet moves show up in routes.
7. Plain words check: the page reads clearly at your normal window size, nothing cut off.
   - [ ] Yes. Note anything confusing in the Issues table.

## I. Restore (Claude)

- [ ] Every file the test created or changed is in Review Before Deleting with an `_INDEX.md` row.
- [ ] GearSwap `data`, `scripts`, the addon and the app's data match the snapshot's checksums.

## J. Release (after A–I pass, on Jason's word)

- [ ] Every issue in the table below is fixed or marked "after release" by Jason.
- [ ] Jason reads `docs/RELEASE-NOTES-2.3.0-DRAFT.md` and the player guide and OKs them.
- [ ] Claude merges `next/app` into `main`; full suite passes; frozen-build check passes (World Map and
  Skillchain Calculator pages included).
- [ ] Jason says "release"; Claude runs `.\release.ps1 2.3.0`, then checks the GitHub Release built and the app
  offers the update.

## Issues

| # | Step | What happened | Size | Status |
|---|---|---|---|---|
