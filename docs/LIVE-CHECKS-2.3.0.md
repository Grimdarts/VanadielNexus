# Live checks: 2.3.0 release (Someonesmall, 2026-11-23)

Test app: `C:\Users\Jason\Games\VN-app\VanadielNexus.exe` (rebuilt 2026-11-24 from `next/app` `761a81d` or later,
with the World Map and Skillchain Calculator). Everything runs on
Someonesmall. Restore point: `FFXI-Backups\pre-live-test-snapshot-2026-11-23\`. Claude restores it when the test ends.

Claude logs issues as we go (bottom table), fixes small ones on the spot and queues big ones.

## A. Gear popup (app only, game not needed)

1. Gear page: rest the mouse on an owned item.
   - [x] The popup opens beside the item, in plain words (no item numbers, codes or "unreported"), with your copies and augments.
   - [x] Moving onto the popup keeps it open; moving away closes it.
2. Press **Alt+I** on a row, then **Esc**.
   - [ ] Alt+I keeps it open (**Pinned**); Esc closes it.
3. Guides page: hover a piece in a recommended set.
   - [x] Same popup; an item you own two of shows a copy picker. (BLU, Rosmerta's Cape)
4. Sets page (RDM): stage a swap in a slot, or hover an owned replacement.
   - [x] Side by side: **In the set now** | **Swapping in**, with key stat changes underneath and no red or green.
5. Settings → Appearance: untick **Show item popups on hover**.
   - [x] Hover no longer opens popups; Alt+I still does. Tick it again afterwards.
6. Guides page: pick SMN, then DNC.
   - [x] The new sets are there: SMN **Healing Ruby II**; DNC **Curing Waltz (self)**, **Engaged (Fencer)**,
     **Engaged (low haste)**. (Also new: DRG Ancient Circle, Angon, Healing Breath trigger; PUP Howling Fist,
     Overdrive (Valoredge); RUN Pflug.)
   - [x] A guide target you saved before this build still opens, with no update banner. (Aynon, BLU Refresh Idle)
7. Sets page (RDM, your Nexus profile).
   - [x] The list heading no longer says "read-only" (fix L-1). ("From your Nexus GearSwap profile")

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

## Where we stopped (2026-11-24, evening)

Section A done: A1-A7 all pass. LC-1 to LC-7 found and fixed in `8951a97` (suite 2332 passed, 1 skipped);
test app rebuilt and relaunched. Restore (section I) not done yet: the test continues.

Next session:
1. Re-test LC-1 to LC-7 (hover rest with no plain box; copies "showing 1 of 2" and ▾; Alt+I pins the hovered
   popup; pinned popup survives clicking the window, F6 switches, Esc closes; Guides header and Ring 2 reason).
2. Section B: start FFXI on Someonesmall (RDM), Setup -> Install the addon, `//lua reload vanadielnexus`.
3. Then C-H, then I (Claude restores), J only on Jason's word.

## Issues

| # | Step | What happened | Size | Status |
|---|---|---|---|---|
| LC-1 | A1, A3, A4 | Sometimes a second, plain popup opens on top of the item popup: the slot card's old tooltip (augments + "Set here: ...") on the Sets grid, and the cut-off name tooltip in tables (e.g. "Voltsurge Torque"). Seen 3-4 times: Sets grid, a table, Guide upgrades. Cause: Qt's own tooltip still fires once the mouse rests ~0.7 s; the item popup already opened at 0.35 s. Fix: while item popups are on, those widgets skip their own tooltip. | Small | Fixed 2026-11-24, re-test |
| LC-2 | A1 | **Your copies (2)** changes copy with the scroll wheel, but nothing shows there is more than one to look at (no arrow; long text runs to the edge). Fix: visible ▾ arrow and a "1 of 2" hint. | Small | Fixed 2026-11-24, re-test |
| LC-3 | A2 | Hovering Ear 1 (Genmei Earring popup open) and pressing **Alt+I** pinned **Back** (Rosmerta's Cape) instead: Alt+I opens the slot with keyboard focus (the cyan-bordered card), not the popup on screen. Jason expected the popup he was looking at to pin. Cause: `sets.py` `_open_item_details` uses `grid.focused_slot()`; the popup's own Alt+I only works when it has focus, and hover popups never take focus. Gear/Guides tables likely the same (they use the selected row). Fix: if a hover popup is showing, Alt+I pins that one; otherwise open the focused slot/row as now. | Small | Fixed 2026-11-24, re-test |
| LC-4 | A2 | Pinned popup: no keyboard way to move focus back to the main window while it stays open (only Esc, which closes it). Fix: while a popup is pinned, **F6** (Jason's pick) switches focus between the popup and the page; Esc still closes. Footer hint says so. | Small | Fixed 2026-11-24, re-test |
| LC-5 | A2 | A pinned popup still closes when Jason clicks elsewhere, so "Pinned" doesn't hold. Likely cause: selection changes in Sets (`equipment_analyzer.set_selection`, `_source_changed`, `invalidate`, the page's read `request`) call `card.invalidate()` without checking `pinned`. Fix: pinned stays until × or Esc (or the item is gone after a rescan); check every close path on Sets, Gear and Guides, with a test per path. | Small | Fixed 2026-11-24, re-test |
| LC-6 | A3 | Guide upgrades (RDM Fast Cast) shows internal notes to players: "verified (2026-11-04: Nexus composition review: exact IDs/names, ... hand legality ...)", "Revision: nexus:rdm:fast-cast:2026-11-04:7afefd461e1a · Explicit base/minimum checkpoint; no universal tier order", "This revision is not tracked.", and Inventory check "No matching item ID in this character snapshot." Breaks the plain-language rule (no hashes or internal notes on player screens). Fix: one plain line ("Recommended set · checked 4 Nov 2026"), the rest behind a details toggle or gone; "You don't have this" instead of the item ID line. Same for the notes under the BLU table ("Nexus-authored complete substitutions..."; also Aynon BLU Refresh Idle: header says "Nexus recommendation · unknown", the revision ID shows three times, every row says "No matching item ID in this character snapshot" when Aynon probably has no scan at all - say "No inventory scan for Aynon yet" once instead;, "Separately attributed defensive swap to3859...", "prime stage/AM...", "Partial, omitted and unknown slots remain explicit"). | Small-medium | Fixed 2026-11-24, re-test |
| LC-7 | A3 | Guide upgrades, Ring 2 Stikini Ring +1 ("Upgrade / verify"; Jason owns one, Ring 1 uses it): popup note reads "Required copy/rank/path/augments unmet, unreported or allocated to another slot." Jargon, and "unreported" is a word A1 says must not show. Fix: say the actual reason, e.g. "You own one; Ring 1 already uses it. This slot needs a second copy." (fall back per reason: wrong augments / rank / path). Same plain wording for the Status column. Also LC-1 seen again (plain "Ring 2" tooltip over the popup). Same note on BLU Rosmerta's Cape (two copies): it should name which copy the set wants, and the picker should open on the copy that fits if one does (seen: set asks DEX+20/Accuracy+20 Attack+20/DEX+10, picker opened on the INT/Fast Cast copy). Picker choice not done yet (neither of Jason's copies fits this set). | Small | Fixed 2026-11-24, re-test |
