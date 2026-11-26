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
   - [x] Alt+I keeps it open (**Pinned**); Esc closes it. (Passed on the LC-3 to LC-5 re-test, 2026-11-26.)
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
   - [x] The top bar says the game is connected.
   - [x] `//vn scan` brings a fresh inventory (Inventory page time updates).
3. `//lua reload vanadielnexus` again.
   - [x] It reconnects on its own.

## C. GearSwap framework update (1.0.12 → 1.0.14)

1. Settings → **GearSwap framework**.
   - [x] It says an update is available, 1.0.12 to 1.0.14, in plain words.
2. Click **Update**.
   - [x] It says it updated to 1.0.14.
3. In game: `//gs reload`, then `//gs c ps status`.
   - [x] No errors; status starts with "Ready."; RDM idle and engaged gear still swap. (Also enfeebling and enhancing magic swap, 2026-11-26.)

## C2. GearSwap framework update (1.0.14 → 1.2.0)

Rewritten 2026-11-26 (evening). The test app now bundles **Framework 1.2.0** (Nova's public build `d139d72`, contract
v1.4). 1.1.0 was never installed in game, so this goes straight from 1.0.14 and replaces the 1.1.0 check.

1. Start the rebuilt app (`VN-app\VanadielNexus.exe`, Step 4 build). Settings → **GearSwap framework**.
   - [ ] It says an update is available, **1.0.14 to 1.2.0**.
2. Click **Update**.
   - [ ] It says it updated to 1.2.0, and that a backup of 1.0.14 was kept.
3. In game on RDM: `//gs reload`, then `//gs c ps status`.
   - [ ] "Ready." prints in white (LC-11), not red. RDM idle and engaged still swap.
   - [ ] With G13 Controls off, no keypad overlay shows; `//gs c ps controls on` shows it, `Alt+F12` cycles it.

## D. Add jobs (done; not part of the live test any more)

Done 2026-11-26 morning: BLM, WAR and THF were added to `rdm_live`. They are sub-job level on Someonesmall, so they
are **not** used for live checks (the app and its sets are built for level 99). Section I restores this.

- [x] RDM shows as already set up; RUN, SMN, BLU, BST, COR, NIN, SCH show as not offered (they have your own files).
- [x] BLM, WAR, THF were added to the existing profile.

## E. Framework 1.2.0 on your eight 99 jobs

Live GearSwap checks run only on jobs you have at 99 with real gear: **RDM, RUN, SCH, BLU, NIN, COR, SMN, BST**.
RDM is already on your Nexus profile. The other seven use your own GearSwap files, so each one is moved onto the
framework for the test (E4), one job at a time, after Claude backs them up (E0). Section I asks you, job by job,
whether to keep the framework version or put your own file back.

**E0. Back up your seven own job files (Claude, before anything moves)**

Claude copies these from `Windower4\addons\GearSwap\data` to
`FFXI-Backups\pre-framework-120-own-jobs-2026-11-26\`, with a `SHA256SUMS.txt`, and checks the copies match:

| Job | Job file | Files it includes (copied too, never moved) |
|---|---|---|
| RUN | `Someonesmall-RUN.lua` | `Nova-RUN-sets.lua` |
| SCH | `Someonesmall_SCH.lua` | `Mote-Include.lua` (stock GearSwap `libs`, not copied) |
| BLU | `Someonesmall_BLU.lua` | `Nova-BLU-sets.lua` |
| NIN | `Someonesmall_NIN.lua` | `Nova-GuideCandidates.lua`, `Nova-NewJob.lua` |
| COR | `Someonesmall_COR.lua` | `Nova-GuideCandidates.lua`, `Nova-NewJob.lua` |
| SMN | `Someonesmall-SMN.lua` | `Someonesmall-SMN-sets.lua`, `Someonesmall-SMN-lib.lua`, `Someonesmall-SMN-hud.lua` |
| BST | `Someonesmall_BST.lua` | `Nova-GuideCandidates.lua`, `Nova-NewJob.lua` |

All seven also include `Someonesmall-gear.lua` and `Nova-Common.lua`; those are copied once. Also copied:
`Someonesmall-Augments-lib.lua`, `Nova-HUD-settings.lua`, `Nova-controls-live.json` and the whole
`PlayerProfiles\rdm_live` folder.

- [ ] Backup folder exists, 7 job files plus includes, checksums match.

**E1. RDM: the Sets page (app)**
1. Sets → Someonesmall · RDM.
   - [ ] The toolbar has **GearSwap settings…** and **New set…**; **Fill from Guides ▾** has **Use an Owned Item
     for a One-Piece Set…**.
2. **Use an Owned Item for a One-Piece Set…** → *Hachirin-no-Obi* or *Orpheus's Sash* (whichever you own) →
   Review → Apply.
   - [ ] The preview says one new set with one piece; after Apply the set is listed under a new **Overlays** group.
   - [ ] Hovering it says when it applies.
3. If you own Moonshade Earring and another TP earring: same again for **Max-TP earring**.
   - [ ] Picking ear 2 when the set already has ear 1 replaces it (the set ends with just your pick).
4. **New set…** → **Town idle** → Create.
   - [ ] The preview says one new empty set; after Create it's listed (No gear in this set yet), and you can swap
     pieces in and Apply.

**E2. RDM: GearSwap settings (app)**
1. **GearSwap settings…**
   - [ ] A **Shared** tab and an **RDM** tab (plus BLM/WAR/THF). Switches show your current values in plain words.
   - [ ] The RDM tab has RDM settings (Enspell TP limit and the like), **Default modes** and **Lockstyle & Macros**.
2. RDM: **Lockstyle set** = one of your saved lockstyles; **Macro book** / **Set** = your RDM book and set;
   **Add subjob** → NIN with a different set. Change one **Default mode**. Tick **Ask twice before Warp, Escape,
   Teleport and Recall**. **Review and save…**
   - [ ] The preview lists each change. Because `rdm_live` was made before 1.1.0, it also says the standard
     features block is added.
   - [ ] After **Save**: "Saved GearSwap settings." and, with the game running, "Sent to the game (Apply Now)".
3. In game:
   - [ ] Within a few seconds of `//gs reload`, your lockstyle is applied.
   - [ ] Changing subjob to NIN switches to the NIN macro set; back to your other subjob switches back.
   - [ ] `//gs c ps status` shows the default mode you picked.

**E3. RDM: framework rules in game**

| Check | |
|---|---|
| Elemental belt | [ ] A nuke swaps in the belt you added in E1 (`//gs c ps status` lists `overlay.…`) |
| Max-TP | [ ] (if E1.3) Savage Blade at 2750+ TP swaps the Moonshade ear to your Max-TP earring; under 2750 it keeps Moonshade |
| Chainspell | [ ] Under Chainspell, a spell goes straight to its midcast gear |
| Dispelga | [ ] (if you own Daybreak) Weapon Lock off: Dispelga equips Daybreak for the cast. Weapon Lock on: the cast is stopped with a chat warning |
| TransportLock | [ ] (if you have a warp spell via /BLM or /WHM) the first Warp/Escape/Teleport is cancelled with a chat line; again within 3 minutes goes through |
| Town idle | [ ] (after E1.4) idle in a city wears `idle.Town`; leaving town brings normal idle back |
| Kiting key | [ ] G13 page: **Kite** offered under GearSwap Controls (assign it or skip) |

**E4. Move each own job onto the framework (one job at a time)**

For each job, in this order: **RUN, SCH, BLU, NIN, COR, SMN, BST**.
1. Claude moves only that job's file (E0 table) out of GearSwap `data` into the E0 backup folder's `moved\`
   subfolder (the checksummed copy stays untouched); include files stay where they are.
2. Settings → **Set up a character…** → Someonesmall → the job is now offered → tick it → **Add jobs**.
3. In game, change to the job (or `//gs reload`), then `//gs c ps status`: "Ready.".
4. Sets → the job → **Auto-Build Job Sets from My Inventory…** → Review → Apply → `//gs reload`.
5. Run the job's row below, plus idle ↔ engaged and one weapon skill or nuke.

| Job | Ready + Auto-Build | 1.2.0 job check |
|---|---|---|
| RUN | [ ] | [ ] Embolden stays on through the next enhancing spell; a ward cancels as set on the RUN tab |
| SCH | [ ] | [ ] Klimaform gear only in matching weather; the SCH tab's Seidr threshold shows and saves |
| BLU | [ ] | [ ] An Unbridled Learning spell without the buff gives a chat reminder |
| NIN | [ ] | [ ] Movement feet change between day and night; low tools warning; Blade: Jin / Blade: Ku use their own sets once filled |
| COR | [ ] | [ ] RollMode **Adaptive**: a roll while idle under 300 TP swaps the roll weapon and puts it back; engaged it doesn't. Leaden Salute uses the Obi/Orpheus overlay if added |
| SMN | [ ] | [ ] A Blood Pact keeps pet gear on until the avatar acts (Conduit hold if you use Conduit) |
| BST | [ ] | [ ] A Ready move keeps pet gear on until the pet acts; weapons stay put |

If a job can't be moved (Auto-Build fills too little to play, or you need your own file today), mark it "skipped"
and Claude puts that file straight back.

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

- [ ] For each of RUN, SCH, BLU, NIN, COR, SMN, BST, Jason says **keep framework** or **restore my file**. Restore:
  the job's framework entry file goes to Review Before Deleting and the E0 copy comes back (checksum checked).
- [ ] Every file the test created or changed is in Review Before Deleting with an `_INDEX.md` row.
- [ ] GearSwap `data`, `scripts`, the addon and the app's data match the snapshot's checksums.

## J. Release (after A–I pass, on Jason's word)

- [ ] Every issue in the table below is fixed or marked "after release" by Jason.
- [ ] Jason reads `docs/RELEASE-NOTES-2.3.0-DRAFT.md` and the player guide and OKs them.
- [ ] Claude merges `next/app` into `main`; full suite passes; frozen-build check passes (World Map and
  Skillchain Calculator pages included).
- [ ] Jason says "release"; Claude runs `.\release.ps1 2.3.0`, then checks the GitHub Release built and the app
  offers the update.

## Where we stopped (2026-11-26, evening)

Framework **1.2.0** (Nova's public build `d139d72`, contract v1.4) is merged into `next/app` and committed locally
(Step 4); the test app is rebuilt. C2 now updates 1.0.14 straight to 1.2.0, and E covers all eight 99 jobs (E0
backs up the seven own job files first). Resume at **C2**, then E0 to E4, F (G13 on RDM), G and H.

## Where we stopped (2026-11-26, afternoon)

Framework 1.1.0 (contract v1.3 Tier 1) is integrated on `next/app`, reviewed, and the test app is rebuilt (2:25 PM).
Sections D and E were rewritten for your 99 jobs (C2 and E above). Resume at **C2**, then E, F (G13 on RDM), G and H.
Still uncommitted.

## Where we stopped (2026-11-26, morning)

Paused by Jason after section D. A, B, C and D pass; LC-1 to LC-7 re-tests pass. In E only "BLM loads, Ready."
and the weapon skill (done on RDM) are ticked.

Why paused: E assumes jobs can be tested at sub-job level, but the app and its sets are built for level 99
characters upgrading endgame gear, and Jason can only test jobs he has at 99. Vesper is researching GearSwap Lua
files for Jason; the Lua files may be restructured before testing resumes, so E (and maybe D) will need a new plan.

State left in place (section I restores it when the test ends):
- Framework 1.0.14 installed (backup of 1.0.12 in `GearSwap/data/PlayerSystem.backups`).
- Profile `rdm_live` now has BLM, WAR and THF (new `Sets/BLM.lua`, `WAR.lua`, `THF.lua`, `Profile.lua` changed,
  backup in `.backups`), plus entry files `Someonesmall_BLM.lua`, `_WAR.lua`, `_THF.lua` in GearSwap `data`.
- Test app still `VN-app\VanadielNexus.exe` from `8951a97`; nothing rebuilt today.

Batched fixes waiting: LC-8, LC-9, LC-10, LC-12 (release blocker), plus LC-11 and LC-13 for Jason to place.

Update 2026-11-26 (later): all six (LC-8 to LC-13) fixed on `next/app`, not committed; test app rebuilt. LC-12 changed
Nova's Wave 3-4 starter test (`test_wave3_and_wave4_real_job_registries_and_starters`): it pinned empty starters and
the DRG/BST revisions, which include starter content; it now requires idle and engaged, and the two pins were
updated. LC-11 makes the bundled framework 1.0.15.
G (World Map) and H (Skillchain Calculator) are app-only and don't depend on the Lua question.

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
| LC-1 | A1, A3, A4 | Sometimes a second, plain popup opens on top of the item popup: the slot card's old tooltip (augments + "Set here: ...") on the Sets grid, and the cut-off name tooltip in tables (e.g. "Voltsurge Torque"). Seen 3-4 times: Sets grid, a table, Guide upgrades. Cause: Qt's own tooltip still fires once the mouse rests ~0.7 s; the item popup already opened at 0.35 s. Fix: while item popups are on, those widgets skip their own tooltip. | Small | Fixed 2026-11-24; re-test passed 2026-11-26 |
| LC-2 | A1 | **Your copies (2)** changes copy with the scroll wheel, but nothing shows there is more than one to look at (no arrow; long text runs to the edge). Fix: visible ▾ arrow and a "1 of 2" hint. | Small | Fixed 2026-11-24; re-test passed 2026-11-26 |
| LC-3 | A2 | Hovering Ear 1 (Genmei Earring popup open) and pressing **Alt+I** pinned **Back** (Rosmerta's Cape) instead: Alt+I opens the slot with keyboard focus (the cyan-bordered card), not the popup on screen. Jason expected the popup he was looking at to pin. Cause: `sets.py` `_open_item_details` uses `grid.focused_slot()`; the popup's own Alt+I only works when it has focus, and hover popups never take focus. Gear/Guides tables likely the same (they use the selected row). Fix: if a hover popup is showing, Alt+I pins that one; otherwise open the focused slot/row as now. | Small | Fixed 2026-11-24; re-test passed 2026-11-26 |
| LC-4 | A2 | Pinned popup: no keyboard way to move focus back to the main window while it stays open (only Esc, which closes it). Fix: while a popup is pinned, **F6** (Jason's pick) switches focus between the popup and the page; Esc still closes. Footer hint says so. | Small | Fixed 2026-11-24; re-test passed 2026-11-26 |
| LC-5 | A2 | A pinned popup still closes when Jason clicks elsewhere, so "Pinned" doesn't hold. Likely cause: selection changes in Sets (`equipment_analyzer.set_selection`, `_source_changed`, `invalidate`, the page's read `request`) call `card.invalidate()` without checking `pinned`. Fix: pinned stays until × or Esc (or the item is gone after a rescan); check every close path on Sets, Gear and Guides, with a test per path. | Small | Fixed 2026-11-24; re-test passed 2026-11-26 |
| LC-6 | A3 | Guide upgrades (RDM Fast Cast) shows internal notes to players: "verified (2026-11-04: Nexus composition review: exact IDs/names, ... hand legality ...)", "Revision: nexus:rdm:fast-cast:2026-11-04:7afefd461e1a · Explicit base/minimum checkpoint; no universal tier order", "This revision is not tracked.", and Inventory check "No matching item ID in this character snapshot." Breaks the plain-language rule (no hashes or internal notes on player screens). Fix: one plain line ("Recommended set · checked 4 Nov 2026"), the rest behind a details toggle or gone; "You don't have this" instead of the item ID line. Same for the notes under the BLU table ("Nexus-authored complete substitutions..."; also Aynon BLU Refresh Idle: header says "Nexus recommendation · unknown", the revision ID shows three times, every row says "No matching item ID in this character snapshot" when Aynon probably has no scan at all - say "No inventory scan for Aynon yet" once instead;, "Separately attributed defensive swap to3859...", "prime stage/AM...", "Partial, omitted and unknown slots remain explicit"). | Small-medium | Fixed 2026-11-24; re-test passed 2026-11-26 |
| LC-7 | A3 | Guide upgrades, Ring 2 Stikini Ring +1 ("Upgrade / verify"; Jason owns one, Ring 1 uses it): popup note reads "Required copy/rank/path/augments unmet, unreported or allocated to another slot." Jargon, and "unreported" is a word A1 says must not show. Fix: say the actual reason, e.g. "You own one; Ring 1 already uses it. This slot needs a second copy." (fall back per reason: wrong augments / rank / path). Same plain wording for the Status column. Also LC-1 seen again (plain "Ring 2" tooltip over the popup). Same note on BLU Rosmerta's Cape (two copies): it should name which copy the set wants, and the picker should open on the copy that fits if one does (seen: set asks DEX+20/Accuracy+20 Attack+20/DEX+10, picker opened on the INT/Fast Cast copy). Picker choice not done yet (neither of Jason's copies fits this set). | Small | Fixed 2026-11-24; re-test passed 2026-11-26 |
| LC-8 | LC-6 re-test | The internal notes are gone and the header is plain (pass), but some wording on Guide upgrades is still technical: status **Ready in snapshot**, column **Target / assumptions** with "No explicit augment requirement" on every row, and buttons **Review available revision...** / **Track this revision**. **In Wardrobe.** for Wardrobe 1 items (Naegling) is I-17, still open: `gear_guides.revision_rows` takes bag names from res (bag 8 = "Wardrobe"). Aynon's rows saying "You don't have this" are correct: Aynon has a real scan (17 items, Inventory + Mog Safe 1). | Small | Fixed 2026-11-26 (not committed): status **Ready** / **Owned · not in a wardrobe**, column **Needs** with **Any copy**, buttons **Track this set** / **Review update…**, Wardrobe 1 named right (I-17). Re-test |
| LC-9 | B | Sidebar labels don't line up: each icon glyph has its own width, so the text starts at a different spot on every row (Sets, Layout, G13 controls sit further left; Gear, Hotkeys, Settings further right). Fix: fixed-width icon column so every label starts at the same x. | Small | Fixed 2026-11-26 (not committed): each glyph is drawn as a same-size icon (tinted muted / white on hover / cyan when picked), so every label starts at the same x. Re-test |
| LC-10 | B | Rename the **Gear** page to **JSE & PREMA** in the sidebar and page title, so players know it's where AF/Relic/Empyrean and Relic/Mythic/Empyrean/Aeonic/Ergon/Prime upgrades are tracked (Jason, 2026-11-26; settles the name question in I-42). Mind `&` in Qt labels (I-48 lesson: needs `&&`). | Small | Fixed 2026-11-26 (not committed): page title, sidebar, Inventory **Tracked** column, Wishlist "Add to JSE & PREMA → Goals", README and release notes. Page key stays `gear`, so your last page is remembered. Re-test |
| LC-11 | C3 | Every framework chat line, including "Ready. Last applied paths were none.", prints in chat colour 123 (red, the error colour): `core/bootstrap.lua:34` uses one colour for all messages. A good status reads like a failure. Fix: normal colour for Ready/status, red only for failures. Framework lane (bundled 1.0.14), so it means a framework bump. | Small | Fixed 2026-11-26 (not committed), framework **1.0.15**: "Ready.", "Starting...", help and on/off lines use chat colour 207 (the ordinary addon colour, like `[VanadielNexus]` lines); failures stay red. Only `core/bootstrap.lua` changed; manifest, `TRUSTED_MANIFESTS` (1.0.14 moved to `PRIOR_MANIFESTS`) and version pins updated. Re-test: Settings offers 1.0.14 to 1.0.15, Update, `//gs reload`, `//gs c ps status` prints in white |
| LC-12 | D/E | **Release blocker.** WAR and THF were added, load in game ("Ready.") but have **no sets at all**: the Sets page tree is empty. Cause: the starter files `gearswap/examples/Sets/<JOB>.lua` for 12 jobs (BST, DNC, DRG, DRK, MNK, NIN, PLD, PUP, RNG, SAM, THF, WAR; Wave 3 onward) have `definitions = {}`, while Waves 1-2 (BLM, BLU, BRD, COR, GEO, RDM, RUN, SCH, SMN, WHM) have 5-8 starter sets. The jobs' framework files do list destinations (WAR 36, THF 35). Fix: give those 12 starter files a starter list from their own destinations (idle, engaged, main WS/JA), plus a test that every starter has idle and engaged and only valid paths. Examples aren't in the framework manifest, so no framework bump. | Medium | Fixed 2026-11-26 (not committed): the 12 starter files now hold idle, engaged and every full set Auto-Build fills for that job (WAR 9, THF 9, PLD 20…); a new test fails if any job's starter lacks idle/engaged or a full Auto-Build set. Your live `rdm_live` WAR/THF files are still the empty ones (section I restores them anyway) |
| LC-13 | E | BLM idle (0/16 set) says **✓ All pieces owned** over a grid of empty slots: I-15 is still open. Each card also says "Not specified" and "Not set" twice over. | Small | Fixed 2026-11-26 (not committed): a set with no gear says **No gear in this set yet** (grey). Re-test on any starter set |
