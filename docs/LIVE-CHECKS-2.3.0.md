# Live checks: 2.3.0 release (Someonesmall, 2026-11-23)

Test app: `%USERPROFILE%\Games\VN-app\VanadielNexus.exe` (rebuilt 2026-11-24 from `next/app` `761a81d` or later,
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
   - [x] It says an update is available, **1.0.14 to 1.2.0**.
2. Click **Update**.
   - [x] It says it updated to 1.2.0, and that a backup of 1.0.14 was kept.
3. In game on RDM: `//gs reload`, then `//gs c ps status`.
   - [x] "Ready." prints in white (LC-11), not red. RDM idle and engaged still swap.
   - [x] With G13 Controls off, no keypad overlay shows; `//gs c ps controls on` shows it, `Alt+F12` cycles it.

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

- [x] Backup folder exists, 7 job files plus includes, checksums match. (44 files verified in `FFXI-Backups\pre-framework-120-own-jobs-2026-11-26\`, 2026-11-26.)

**E1. RDM: the Sets page (app)**
1. Sets → Someonesmall · RDM.
   - [x] The toolbar has **GearSwap settings…** and **New set…**; **Fill from Guides ▾** has **Use an Owned Item
     for a One-Piece Set…**.
2. **Use an Owned Item for a One-Piece Set…** → *Hachirin-no-Obi* or *Orpheus's Sash* (whichever you own) →
   Review → Apply.
   - [x] The preview says one new set with one piece; after Apply the set is listed under a new **Overlays** group.
   - [x] Hovering it says when it applies. *(LC-14 re-test passed 2026-11-27: shows plain-language tooltips like `Max-TP earring (replaces Moonshade at high TP)` and `Orpheus's Sash (distance belt)`.)*
3. If you own Moonshade Earring and another TP earring: same again for **Max-TP earring**.
   - [x] Picking ear 2 when the set already has ear 1 replaces it (the set ends with just your pick). *(Verified with Alabaster Earring in Ear 2; LC-15 raw augment text seen on exact-copy preview.)*
4. **New set…** → **Town idle** → Create.
   - [x] The preview says one new empty set; after Create it's listed (No gear in this set yet), and you can swap
     pieces in and Apply.

**E2. RDM: GearSwap settings (app)**
1. **GearSwap settings…**
   - [x] A **Shared** tab and an **RDM** tab (plus BLM/WAR/THF). Switches show your current values in plain words.
   - [x] The RDM tab has RDM settings (Enspell TP limit and the like), **Default modes** and **Lockstyle & Macros**. *(LC-18, LC-19 re-test passed 2026-11-27; mouse-wheel guard verified.)*
2. RDM: **Lockstyle set** = one of your saved lockstyles; **Macro book** / **Set** = your RDM book and set;
   **Add subjob** → NIN with a different set. Change one **Default mode**. Tick **Ask twice before Warp, Escape,
   Teleport and Recall**. **Review and save…**
   - [x] The preview lists each change. Because `rdm_live` was made before 1.1.0, it also says the standard
     features block is added. *(LC-20 re-test passed 2026-11-27.)*
   - [x] After **Save**: "Saved GearSwap settings." and, with the game running, "Sent to the game (Apply Now)".
3. In game:
   - [x] Within a few seconds of `//gs reload`, your lockstyle is applied. *(Note LC-24: changing subjob drops lockstyle and doesn't re-apply it.)*
   - [x] Changing subjob to NIN switches to the NIN macro set; back to your other subjob switches back.
   - [x] `//gs c ps status` shows the default mode you picked.

**E3. RDM: framework rules in game**

| Check | |
|---|---|
| Elemental belt | [x] A nuke swaps in the belt you added in E1 (`//gs c ps status` lists `overlay.…`) *(Verified via `//gs showswaps`: `waist Austerity Belt +1` on midcast.)* |
| Max-TP | [x] (if E1.3) Savage Blade at 2750+ TP swaps the Moonshade ear to your Max-TP earring; under 2750 it keeps Moonshade *(Verified via `//gs showswaps`: `Moonshade Earring` < 2750, `Alabaster Earring` at 2750+.)* |
| Chainspell | [x] Under Chainspell, a spell goes straight to its midcast gear *(Verified via `//gs showswaps`: Stoneskin/Blink/Phalanx went straight to midcast sets in precast, skipping FC.)* |
| Dispelga | [x] (if you own Daybreak) Weapon Lock off: Dispelga equips Daybreak for the cast. Weapon Lock on: the cast is stopped with a chat warning *(N/A — does not own Daybreak.)* |
| TransportLock | [x] (if you have a warp spell via /BLM or /WHM) the first Warp/Escape/Teleport is cancelled with a chat line; again within 3 minutes goes through |
| Town idle | [x] (after E1.4) idle in a city wears `idle.Town`; leaving town brings normal idle back |
| Kiting key | [x] G13 page: **Kite** offered under GearSwap Controls (assign it or skip) |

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
| RUN | [x] | [x] Embolden stays on through the next enhancing spell; a ward cancels as set on the RUN tab *(Verified 2026-11-28: Valiance cancelled active Vallation automatically; Embolden equipped `Evasionist's Cape` on `buff_change`, kept it on for Phalanx midcast, and restored `Ogma's Cape` only after Embolden wore off.)* |
| SCH | [x] | [ ] Klimaform gear only in matching weather; the SCH tab's Seidr threshold shows and saves *(2026-11-28: Ready + Auto-Build hit LC-37 on `midcast.DrainAspir` `Bookworm's Cape`, rest filled after unticking it; Seidr threshold shows; Klimaform **failed** in live game due to **LC-41** — `SCH.lua:331` compares numeric `ctx.weather` to string `spell.element`, so `weather_match` is always false! Also hit **LC-42** red overlay spam on nukes.)* |
| BLU | [x] | [x] An Unbridled Learning spell without the buff gives a chat reminder *(Verified 2026-11-28: `Mighty Guard requires Unbridled Learning or Unbridled Wisdom.`; engaged, WS, Blue Magic, and buffing swaps all passed. Saw `overlay.Lugra has no declared set` — same optional-overlay guard as LC-42.)* |
| NIN | [x] | [x] Movement feet change between day and night; low tools warning; Blade: Jin / Blade: Ku use their own sets once filled *(Verified 2026-11-28: Utsusemi, engaged, WS precast, and low-tools warning all fired cleanly. Caught **LC-44**: Utsusemi low-tools check names `Chonofuda` instead of `Shikanofuda`.)* |
| COR | [x] | [x] RollMode **Adaptive**: a roll while idle under 300 TP swaps the roll weapon and puts it back; engaged it doesn't. Leaden Salute uses the Obi/Orpheus overlay if added *(Verified 2026-11-28: Ready, Auto-Build, COR sets filled, and swaps working cleanly in game.)* |
| SMN | [x] | [x] A Blood Pact keeps pet gear on until the avatar acts (Conduit hold if you use Conduit) *(Verified 2026-11-28: Summon FC → Perpetuation on `pet_change`, Rage BP precast → `pet_midcast` hold → `pet_aftercast` back to Perpetuation, Ward BP (`Inferno Howl`) precast → `pet_midcast` hold → `pet_aftercast`, and engaged `status_change` all textbook.)* |
| BST | [x] | [x] A Ready move keeps pet gear on until the pet acts; weapons stay put *(Verified 2026-11-28: `Bestial Loyalty` → `VivaciousVickie`, `Zealous Snort` precast → `pet_midcast` hold → `pet_aftercast` with weapons untouched, plus engaged/idle/WS swaps all passed. Saw `overlay.Lugra` = LC-42.)* |

If a job can't be moved (Auto-Build fills too little to play, or you need your own file today), mark it "skipped"
and Claude puts that file straight back.

## F. G13 (back on RDM)

Follow `docs/LIVE-CHECKS-G13.md`, starting at Setup step 2 (step 1 is done in C). Fresh Windower start first if you
played any of your own 7 jobs this session.

## G. World Map (app only; game optional)

Added 2026-11-24: the World Map and Skillchain Calculator ship in this release too.

1. Click **World Map** (◎) in the sidebar.
   - [x] The map opens, readable, with the **Legend** box in a corner; **Hide** folds it away and **Show** brings it back. *(Note LC-25: "Show" text is slightly clipped on the left when collapsed.)*
2. Pick a zone in **From:**, then click a zone far away (or type it in the search box).
   - [x] A gold route appears, and the steps are listed beside the map. *(Note: The owner wants a post-release segmented map-audit plan, starting with Endgame zones first.)*
3. Click Batallia Downs → **Zone map**.
   - [x] A map window opens with tabs in this order: **NMs**, **Map**, **Elementals**, **Fishing**. NMs shows the red pop spots.
   - [x] Zoom and drag work; the picture's source (FFXIclopedia) is named with a link.
4. Spot-check a few zones you know (a dungeon with floors, a city, a past [S] zone, a Dynamis zone).
   - [x] The tabs show that zone's maps, annotated ones first, with sensible names ("NMs, map 2", "Map (North)"). *(Multiple map windows side-by-side work great; see LC-30 for Abyssea - Empyreal Paradox screenshot and Dynamis - Xarcabard blank map.)*
   - Any wrong map: note the zone and tab in the Issues table (fixed later, not a release blocker).
5. Zoom far in on a zone whose map you've opened.
   - [x] A small preview of its map shows on the zone's box. *(Note LC-29: inline preview thumbnail is blurry/low-res when zoomed in.)*
6. Find the Sortie or Odyssey box.
   - [x] It has a gold **Map & Objectives** tag, and the button opens its maps and objectives. *(Note LC-26: Sortie Zone map is greyed out / double-click doesn't open Map & Objectives; Map & Objectives only has ASCII dot-grid + external links, not actual floor map images, and whole-floor "Show on map" just scrolls to top. Also LC-27 window size persistence.)*
7. Optional, with the game running: change zones.
   - [x] The map marks your live zone. *(Verified: updated live to `Lower Jeuno`.)*

## H. Skillchain Calculator (app only)

1. Click **Skillchain Calculator** (⇄) in the sidebar. **Add member**: RDM, Naegling, tick Savage Blade.
   **Add member**: COR, Fomalhaut, tick Last Stand. **Maximum actions** 2.
   - [x] Weapons are found by typing; each member shows in the party list. *(Passed using Main hand = None workaround for LC-31; also logged LC-32 to remove raw `· ID` suffixes and deduplicate weapons.)*
2. **Explore all results** → **Find routes**.
   - [x] **Light** is listed, with the close bursting Fire, Wind, Lightning and Light. *(Note LC-33: `Route 1 · 2 a...` truncated; the owner wants a cleaner, more visual layout later.)*
3. Pick **Light** as the target → **Find routes**.
   - [x] The shortest routes come first, in order (player, weapon skill, skillchain, burst elements).
4. Edit the COR, set Aeonic aftermath to level 3, and run again.
   - [x] Last Stand twice gives **Radiance**. At aftermath level 1 there's no Radiance, but Double Light is offered.
5. Add a SCH or BLU and open its **Spells and pets** tab; add one chain spell (SCH: Immanence charges; BLU: one Chain Affinity spell).
   - [x] Routes mixing the spell with weapon skills appear. *(Verified with SCH Immanence `Fire` mixing with `Savage Blade` and `Last Stand`.)*
6. Add a SMN (one avatar, one pact) or BST (one pet, Ready charges).
   - [x] Pet moves show up in routes. *(Verified: `Summoner · Volt Strike (Blood Pact)` chained into a 5-step multi-player route with SCH Immanence, RDM Savage Blade, and COR Last Stand!)*
7. Plain words check: the page reads clearly at your normal window size, nothing cut off.
   - [x] Yes. Note anything confusing in the Issues table. *(Logged LC-31 through LC-35 for blank-main-hand save bug, raw weapon IDs, Route column truncation/UX polish, missing dropdown arrows/checkbox contrast, and Expand/Collapse all.)*

## I. Restore (Claude)

- [x] For each of RUN, SCH, BLU, NIN, COR, SMN, BST, the owner says **keep framework** or **restore my file**. *(owner 2026-11-28: **keep framework** on all 7 jobs and build off the filled sets! Still clean up BLM/WAR/THF test files if desired before release.)*
- [ ] Every file the test created or changed is in Review Before Deleting with an `_INDEX.md` row.
- [ ] GearSwap `data`, `scripts`, the addon and the app's data match the snapshot's checksums.

## J. Release (after A–I pass, on the owner's word)

- [ ] Every issue in the table below is fixed or marked "after release" by the owner.
- [ ] the owner reads `docs/RELEASE-NOTES-2.3.0-DRAFT.md` and the player guide and OKs them.
- [ ] Claude merges `next/app` into `main`; full suite passes; frozen-build check passes (World Map and
  Skillchain Calculator pages included).
- [ ] the owner says "release"; Claude runs `.\release.ps1 2.3.0`, then checks the GitHub Release built and the app
  offers the update.

## Where we stopped (2026-11-27, late morning — Session 2 paused for a nap)

Paused by the owner mid-**E4** to take a nap; plans to finish testing today so we can ship 2.3.0 (saving remaining UI polish like Skillchain Calculator visual redesign for post-release).
- **Passed this morning (all 12 rebuilt UI spot-checks!):**
  - **LC-14** (E1.2 plain-language overlay tooltips), **LC-15** (no raw augment decode text on exact-copy preview), **LC-16** (sidebar tab order), **LC-17** (Owned replacements stat/description search), **LC-21** (Auto-Build Select all / Clear all), **LC-22** (Sets Expand/Collapse all), **LC-23** (`Apademak Horn` under Upgrade Currencies & REMA / JSE Mats), **LC-25** (World Map collapsed Legend "Show" button), **LC-26** (partial: double-clicking Sortie/Odyssey opens Map & Objectives), **LC-27** (larger & remembered popup map window sizes), **LC-28** (remembered Sets right-column panel width), **LC-29** (crisp World Map zoom-in preview), **LC-31** (blank Main hand saves cleanly for ranged-only COR), **LC-32** (plain deduplicated weapon names without `· ID`), **LC-33** (partial: wider Route column), **LC-34** (visible dropdown arrows & higher-contrast checkboxes), **LC-35** (Skillchain Expand/Collapse all).
- **Polished & rebuilt while the owner napped (`VN-app\VanadielNexus.exe` rebuilt, not yet committed):**
  - **LC-33 (Skillchain Calculator visual polish):** Wrapped Party in a `#Card` with `N / 6` pill, inline header buttons, and snug list styling; placed Target / Max actions / Find routes in a `#Panel` bar; added inline flow summaries (`Last Stand → Savage Blade`) on every route row; added a custom `_PillDelegate` painting color-coded Skillchain badges (`Light`, `Darkness`, `Fusion`, `Opener`, etc.) and Magic Burst element pills (`Fire`, `Ice`, `Wind`, `Earth`, `Lightning`, `Water`, `Light`, `Dark`); added `tests/ui/test_skillchains_page.py` and verified `tools/check_frozen.py VanadielNexus.exe` (`ok: true`, `0.23s` spawn).
- **E4 progress:**
  - **RUN:** `Someonesmall-RUN.lua` is in `FFXI-Backups\pre-framework-120-own-jobs-2026-11-26\moved\` (E0 backup & `Nova-RUN-sets.lua` untouched). RUN added to `rdm_live`, loads `"Ready."`, Auto-Build applied cleanly, and idle/engaged/WS/buff swaps verified in game. Afternoon 2026-11-27: enabled `RUN: Ward cancel` and `RUN: Embolden hold` in GearSwap settings; backed up `Equipment.lua` & `Sets\RUN.lua` to `FFXI-Backups\run-sets-fill-2026-11-27\` and populated all 36 active RUN sets in `rdm_live\Sets\RUN.lua` (including `buff.Embolden`, `midcast.Enhancing.Embolden`, `utility.Embolden` wired to `Evasionist's Cape`) using the owner's owned gear verified against `inventory_snapshot.json` (`lupa` verified, 0 errors). Also logged **LC-36** (Select all / Clear all on `New empty set` dialog) and the owner's **LC-33** feedback (Skillchain Calculator better & good enough for 2.3.0; redesign post-release).
  - **Still to finish on RUN (resuming tonight):** `//gs reload` + quick check of **Embolden** (`Evasionist's Cape` holds & stays through next enhancing spell) + **ward cancel** on the RUN tab.
  - **Remaining E4 jobs (in order):** **SCH, BLU, NIN, COR, SMN, BST** → then **F (G13)** → **I (Restore / keep choices)** → **J (Release only on the owner's explicit word)**.
  - *Note for Section I / post-test:* the owner noticed Auto-Build only fills slots with guide-matched gear (leaving custom/sidegrade slots empty compared to his hand-built `Nova-*-sets.lua` files); we can either restore his own files or port his curated sets from `Nova-*-sets.lua` into `Sets/<JOB>.lua` so he doesn't rebuild by hand.

## Where we stopped (2026-11-27, morning — Session 1 complete!)

Completed all of **Session 1**: **E2**, **E3**, **G (World Map)**, and **H (Skillchain Calculator)**.
- **Passed today:**
  - **E2:** LC-18, LC-19, LC-20, and mouse-wheel guard all verified; RDM lockstyle, macro book/set, `/NIN` subjob macro switch, default mode, and TransportLock all saved & applied cleanly.
  - **E3:** Elemental belt (`overlay.Orpheus` → `Austerity Belt +1`), Max-TP (`Moonshade Earring` < 2750 TP → `Alabaster Earring` at 2750+ TP), Chainspell (direct midcast, skipping FC), TransportLock (first cast blocked, second goes through), Town idle (`idle.Town` when `Idle = Normal`, swaps back outside), G13 Kiting key all passed; Dispelga N/A (no Daybreak).
  - **G (World Map):** G.1–G.7 all passed (including multi-window maps & live zone updates to `Lower Jeuno`).
  - **H (Skillchain Calculator):** H.1–H.7 all passed (RDM + COR + SCH Immanence + SMN Ramuh Volt Strike 5-step chains, Aeonic AM Lv.3 Radiance vs. Lv.1 Double Light).
- **New issues/requests logged today (LC-21..LC-35):**
  - *App bugs/UX:* **LC-23** (`Apademak Horn` mislabeled Head & Neck), **LC-25** (World Map collapsed Legend "Show" clipped), **LC-26** (Sortie double-click / ASCII dot-grid vs floor maps), **LC-29** (blurry zoom-in preview thumbnail), **LC-30** (Endgame map audit: `Abyssea - Empyreal Paradox` room screenshot, `Dynamis - Xarcabard` blank map), **LC-31** (Skillchain blank Main hand save error on ranged-only COR), **LC-32** (remove raw `· ID` suffixes & deduplicate weapons), **LC-33** (Skillchain results `Route 1 · 2 a...` truncation & visual polish), **LC-34** (Skillchain missing dropdown arrows & faint checkboxes).
  - *the owner feature requests:* **LC-21** (Auto-Build Select all / Clear all), **LC-22** (Sets Expand/Collapse all), **LC-27** (bigger default & remembered popup map window sizes), **LC-28** (remember dragged panel/splitter widths, esp. Sets right column), **LC-35** (Skillchain Expand/Collapse all).
  - *Framework 1.2.0:* **LC-24** (`tier1.lua` doesn't re-apply lockstyle after subjob change).
- **Resume next (Session 2) at:** **E4** (migrate & test the remaining 7 level-99 jobs one at a time: `RUN, SCH, BLU, NIN, COR, SMN, BST`) → **F** (G13 live check) → batch-fix/triage open LC items → **I & J** (release only on the owner's explicit word).

## Where we stopped (2026-11-26, late evening)

Paused by the owner after **E1** (and hitting **LC-18/LC-19/LC-20** in **E2**).
- **Done tonight:** **E0** (44-file checksummed backup verified), **C2** (updated Framework `1.0.14 → 1.2.0`; LC-8, LC-9, LC-10, LC-11 all re-tested and passed), **E1** (E1.1, E1.2 overlay creation, E1.3 Ear 2 replaces Ear 1, E1.4 `idle.Town` + LC-13 passed).
- **Fixed & rebuilt tonight (`VN-app\VanadielNexus.exe` rebuilt, not yet committed):** **LC-18** (wrapped Job tab in `QScrollArea` so RDM Default modes dropdowns never squish), **LC-19** (`Lockstyle && Macros`), **LC-20** (`settings_edit._record_value` / `features_block` now preserve 1.2.0 leaves like `th.tag_ttl` when writing the initial `features` block on pre-1.1.0 profiles), plus a mouse-wheel guard on unfocused spinboxes/comboboxes in `FrameworkSettingsDialog`. Regression tests added (`97 passed`).
- **Open for batch polish later:** **LC-14** (overlay tree hover tooltip shows raw path `sets.overlay.MaxTP`), **LC-15** (raw augment text on `Lethargy Earring` exact-copy preview), **LC-16** (sidebar tab order request), **LC-17** (stat/description search in gear search boxes).
- **Resume tomorrow morning at:** **E2** (re-test fixed RDM GearSwap settings + Save & Apply Now + in-game lockstyle/macros/default mode) → **E3** → **G** (World Map) → **H** (Skillchain Calculator) → then **E4** (7 remaining 99 jobs) + **F** (G13).

## Where we stopped (2026-11-26, evening)

Framework **1.2.0** (Nova's public build `d139d72`, contract v1.4) is merged into `next/app` and committed locally
(Step 4); the test app is rebuilt. C2 now updates 1.0.14 straight to 1.2.0, and E covers all eight 99 jobs (E0
backs up the seven own job files first). Resume at **C2**, then E0 to E4, F (G13 on RDM), G and H.

## Where we stopped (2026-11-26, afternoon)

Framework 1.1.0 (contract v1.3 Tier 1) is integrated on `next/app`, reviewed, and the test app is rebuilt (2:25 PM).
Sections D and E were rewritten for your 99 jobs (C2 and E above). Resume at **C2**, then E, F (G13 on RDM), G and H.
Still uncommitted.

## Where we stopped (2026-11-26, morning)

Paused by the owner after section D. A, B, C and D pass; LC-1 to LC-7 re-tests pass. In E only "BLM loads, Ready."
and the weapon skill (done on RDM) are ticked.

Why paused: E assumes jobs can be tested at sub-job level, but the app and its sets are built for level 99
characters upgrading endgame gear, and the owner can only test jobs he has at 99. Vesper is researching GearSwap Lua
files for the owner; the Lua files may be restructured before testing resumes, so E (and maybe D) will need a new plan.

State left in place (section I restores it when the test ends):
- Framework 1.0.14 installed (backup of 1.0.12 in `GearSwap/data/PlayerSystem.backups`).
- Profile `rdm_live` now has BLM, WAR and THF (new `Sets/BLM.lua`, `WAR.lua`, `THF.lua`, `Profile.lua` changed,
  backup in `.backups`), plus entry files `Someonesmall_BLM.lua`, `_WAR.lua`, `_THF.lua` in GearSwap `data`.
- Test app still `VN-app\VanadielNexus.exe` from `8951a97`; nothing rebuilt today.

Batched fixes waiting: LC-8, LC-9, LC-10, LC-12 (release blocker), plus LC-11 and LC-13 for the owner to place.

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
3. Then C-H, then I (Claude restores), J only on the owner's word.

## Issues

| # | Step | What happened | Size | Status |
|---|---|---|---|---|
| LC-1 | A1, A3, A4 | Sometimes a second, plain popup opens on top of the item popup: the slot card's old tooltip (augments + "Set here: ...") on the Sets grid, and the cut-off name tooltip in tables (e.g. "Voltsurge Torque"). Seen 3-4 times: Sets grid, a table, Guide upgrades. Cause: Qt's own tooltip still fires once the mouse rests ~0.7 s; the item popup already opened at 0.35 s. Fix: while item popups are on, those widgets skip their own tooltip. | Small | Fixed 2026-11-24; re-test passed 2026-11-26 |
| LC-2 | A1 | **Your copies (2)** changes copy with the scroll wheel, but nothing shows there is more than one to look at (no arrow; long text runs to the edge). Fix: visible ▾ arrow and a "1 of 2" hint. | Small | Fixed 2026-11-24; re-test passed 2026-11-26 |
| LC-3 | A2 | Hovering Ear 1 (Genmei Earring popup open) and pressing **Alt+I** pinned **Back** (Rosmerta's Cape) instead: Alt+I opens the slot with keyboard focus (the cyan-bordered card), not the popup on screen. The owner expected the popup he was looking at to pin. Cause: `sets.py` `_open_item_details` uses `grid.focused_slot()`; the popup's own Alt+I only works when it has focus, and hover popups never take focus. Gear/Guides tables likely the same (they use the selected row). Fix: if a hover popup is showing, Alt+I pins that one; otherwise open the focused slot/row as now. | Small | Fixed 2026-11-24; re-test passed 2026-11-26 |
| LC-4 | A2 | Pinned popup: no keyboard way to move focus back to the main window while it stays open (only Esc, which closes it). Fix: while a popup is pinned, **F6** (owner's pick) switches focus between the popup and the page; Esc still closes. Footer hint says so. | Small | Fixed 2026-11-24; re-test passed 2026-11-26 |
| LC-5 | A2 | A pinned popup still closes when the owner clicks elsewhere, so "Pinned" doesn't hold. Likely cause: selection changes in Sets (`equipment_analyzer.set_selection`, `_source_changed`, `invalidate`, the page's read `request`) call `card.invalidate()` without checking `pinned`. Fix: pinned stays until × or Esc (or the item is gone after a rescan); check every close path on Sets, Gear and Guides, with a test per path. | Small | Fixed 2026-11-24; re-test passed 2026-11-26 |
| LC-6 | A3 | Guide upgrades (RDM Fast Cast) shows internal notes to players: "verified (2026-11-04: Nexus composition review: exact IDs/names, ... hand legality ...)", "Revision: nexus:rdm:fast-cast:2026-11-04:7afefd461e1a · Explicit base/minimum checkpoint; no universal tier order", "This revision is not tracked.", and Inventory check "No matching item ID in this character snapshot." Breaks the plain-language rule (no hashes or internal notes on player screens). Fix: one plain line ("Recommended set · checked 4 Nov 2026"), the rest behind a details toggle or gone; "You don't have this" instead of the item ID line. Same for the notes under the BLU table ("Nexus-authored complete substitutions..."; also Aynon BLU Refresh Idle: header says "Nexus recommendation · unknown", the revision ID shows three times, every row says "No matching item ID in this character snapshot" when Aynon probably has no scan at all - say "No inventory scan for Aynon yet" once instead;, "Separately attributed defensive swap to3859...", "prime stage/AM...", "Partial, omitted and unknown slots remain explicit"). | Small-medium | Fixed 2026-11-24; re-test passed 2026-11-26 |
| LC-7 | A3 | Guide upgrades, Ring 2 Stikini Ring +1 ("Upgrade / verify"; the owner owns one, Ring 1 uses it): popup note reads "Required copy/rank/path/augments unmet, unreported or allocated to another slot." Jargon, and "unreported" is a word A1 says must not show. Fix: say the actual reason, e.g. "You own one; Ring 1 already uses it. This slot needs a second copy." (fall back per reason: wrong augments / rank / path). Same plain wording for the Status column. Also LC-1 seen again (plain "Ring 2" tooltip over the popup). Same note on BLU Rosmerta's Cape (two copies): it should name which copy the set wants, and the picker should open on the copy that fits if one does (seen: set asks DEX+20/Accuracy+20 Attack+20/DEX+10, picker opened on the INT/Fast Cast copy). Picker choice not done yet (neither of the owner's copies fits this set). | Small | Fixed 2026-11-24; re-test passed 2026-11-26 |
| LC-8 | LC-6 re-test | The internal notes are gone and the header is plain (pass), but some wording on Guide upgrades is still technical: status **Ready in snapshot**, column **Target / assumptions** with "No explicit augment requirement" on every row, and buttons **Review available revision...** / **Track this revision**. **In Wardrobe.** for Wardrobe 1 items (Naegling) is I-17, still open: `gear_guides.revision_rows` takes bag names from res (bag 8 = "Wardrobe"). Aynon's rows saying "You don't have this" are correct: Aynon has a real scan (17 items, Inventory + Mog Safe 1). | Small | Fixed 2026-11-26; re-test passed 2026-11-26 |
| LC-9 | B | Sidebar labels don't line up: each icon glyph has its own width, so the text starts at a different spot on every row (Sets, Layout, G13 controls sit further left; Gear, Hotkeys, Settings further right). Fix: fixed-width icon column so every label starts at the same x. | Small | Fixed 2026-11-26; re-test passed 2026-11-26 |
| LC-10 | B | Rename the **Gear** page to **JSE & PREMA** in the sidebar and page title, so players know it's where AF/Relic/Empyrean and Relic/Mythic/Empyrean/Aeonic/Ergon/Prime upgrades are tracked (owner, 2026-11-26; settles the name question in I-42). Mind `&` in Qt labels (I-48 lesson: needs `&&`). | Small | Fixed 2026-11-26; re-test passed 2026-11-26 |
| LC-11 | C3 | Every framework chat line, including "Ready. Last applied paths were none.", prints in chat colour 123 (red, the error colour): `core/bootstrap.lua:34` uses one colour for all messages. A good status reads like a failure. Fix: normal colour for Ready/status, red only for failures. Framework lane (bundled 1.0.14), so it means a framework bump. | Small | Fixed 2026-11-26 (in 1.2.0); re-test passed 2026-11-26 |
| LC-12 | D/E | **Release blocker.** WAR and THF were added, load in game ("Ready.") but have **no sets at all**: the Sets page tree is empty. Cause: the starter files `gearswap/examples/Sets/<JOB>.lua` for 12 jobs (BST, DNC, DRG, DRK, MNK, NIN, PLD, PUP, RNG, SAM, THF, WAR; Wave 3 onward) have `definitions = {}`, while Waves 1-2 (BLM, BLU, BRD, COR, GEO, RDM, RUN, SCH, SMN, WHM) have 5-8 starter sets. The jobs' framework files do list destinations (WAR 36, THF 35). Fix: give those 12 starter files a starter list from their own destinations (idle, engaged, main WS/JA), plus a test that every starter has idle and engaged and only valid paths. Examples aren't in the framework manifest, so no framework bump. | Medium | Fixed 2026-11-26 (not committed): the 12 starter files now hold idle, engaged and every full set Auto-Build fills for that job (WAR 9, THF 9, PLD 20…); a new test fails if any job's starter lacks idle/engaged or a full Auto-Build set. Your live `rdm_live` WAR/THF files are still the empty ones (section I restores them anyway) |
| LC-13 | E | BLM idle (0/16 set) says **✓ All pieces owned** over a grid of empty slots: I-15 is still open. Each card also says "Not specified" and "Not set" twice over. | Small | Fixed 2026-11-26; re-test passed 2026-11-26 (`idle.Town` shows **No gear in this set yet**) |
| LC-14 | E1.2 | Hovering an overlay set in the Sets tree (`overlay.MaxTP`) shows the raw path tooltip `sets.overlay.MaxTP` instead of a plain-language explanation of when the overlay applies. | Small | Fixed 2026-11-27 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-15 | E1.3 | Exact-copy preview dialog (`Apply 1 set to Equipment.lua and Sets/RDM.lua?`) shows raw augment decode text on `Lethargy Earring`: `(System: 1 ID: 1676 Val: 0, Accuracy+7, Mag. Acc.+7)`. | Small | Fixed 2026-11-27 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-16 | E1 (Request) | Reorder sidebar tabs to: **JSE & PREMA, Sets, Guide Upgrades, Wishlist, Inventory, Skillchain Calculator, World Map, Addons, Layout, Hotkeys, G13 Controls, Settings**. | Small | Fixed 2026-11-27 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-17 | E1.4 (Request) | Allow gear search boxes (starting with **Owned replacements** on Sets and other relevant gear search windows) to search item stats/descriptions too (e.g. searching "movement" to find movement speed feet). | Small-medium | Fixed 2026-11-27 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-18 | E2.1 | GearSwap settings → RDM tab: all **Default modes** dropdowns are vertically squished to a few pixels tall so the selected value cannot be read. | Small | Fixed 2026-11-26 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-19 | E2.1 | GearSwap settings → RDM tab: section title shows `Lockstyle _Macros` instead of `Lockstyle & Macros` (unescaped `&` in Qt label/group box). | Small | Fixed 2026-11-26 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-20 | E2.2 | **Blocker for E2.** GearSwap settings → **Review and save…** fails with `Can't save these settings — Could not verify features.th.tag_ttl.` (also noticed mouse wheel scrolling the Shared tab accidentally bumps spinboxes like HP=303 / TH tag_ttl=178). | Medium | Fixed 2026-11-26 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-21 | E2 (Request) | **Auto-Build Job Sets from My Inventory** dialog: add **Select all** / **Clear all** buttons so players can toggle all sets at once instead of ticking 20+ rows one by one. | Small | Fixed 2026-11-27 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-22 | E2 (Request) | **Sets** page tree: add **Expand all** / **Collapse all** buttons above the sets list. | Small | Fixed 2026-11-27 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-23 | E2 (Spot-check) | **Inventory** page: `Apademak Horn` (Empyrean upgrade material) is mislabeled under **Head & Neck** instead of upgrade materials / misc. | Small | Fixed 2026-11-27 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-24 | E2.3 | **Framework 1.2.0 (`PlayerSystem/core/tier1.lua`).** Changing subjob in FFXI drops lockstyle and the framework does not re-apply it (`lock_due` is only scheduled on load, not inside `state.subjob`). | Small | Fixed 2026-11-28 in Framework 1.2.1 (pending spot-check) |
| LC-25 | G.1 | **World Map:** when the **Legend** box is collapsed, the **Show** button text is slightly clipped on the left. | Small | Fixed 2026-11-27 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-26 | G.6 | **World Map — Endgame Map & Objectives (Sortie):** double-clicking Sortie doesn't open anything (Zone Map is greyed out); Map & Objectives only shows an ASCII dot-grid (`A–P × 1–15`) + external links rather than real floor map images, and whole-floor "Show on map" links just scroll to the top without showing a map. | Medium | Partial fix 2026-11-27 (double-click re-test passed 2026-11-27); embedded floor maps queued for Endgame map audit |
| LC-27 | G.6 (Request) | **Zone map & Endgame Map & Objectives popups:** open larger by default and save/remember the user's resized window dimensions. | Small | Fixed 2026-11-27 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-28 | G.6 (Request) | **App panels / splitters (especially Sets page right column):** save/remember user-resized panel/splitter widths so the right column isn't cut off every time you switch back to Sets. | Small | Fixed 2026-11-27 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-29 | G.5 | **World Map zoom-in preview:** the inline map preview thumbnail under a selected zone is low-res/blurry when zoomed in (compared to the crisp popup map). | Small | Fixed 2026-11-27 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-30 | G.4 | **World Map — bad/missing maps (Endgame audit):** `Abyssea - Empyreal Paradox` shows an in-game room screenshot instead of a map; `Dynamis - Xarcabard` shows an unannotated blank map; several Dynamis zones lack maps. (Part of post-release segmented map audit, starting with Endgame zones.) | Medium | Open (after release / map audit) |
| LC-31 | H.1 | **Skillchain Calculator (`skillchains.py:229`):** Adding a ranged-only member (e.g. COR with `Fomalhaut`, Main hand left blank) fails on OK with *"Select the weapon from the matching results."* because blank `Main hand` text (`""`) doesn't match `"None"`. | Small | Fixed 2026-11-27 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-32 | H.1 | **Skillchain Calculator weapon picker:** shows raw item IDs (`Fomalhaut · ID 21485`) and multiple entries for weapons sharing a name; should show plain weapon names (deduplicated or labeled in plain words, no raw IDs). | Small-medium | Fixed 2026-11-27 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-33 | H.2 (UX) | **Skillchain Calculator results table:** `Route 1 · 2 a...` is truncated in the narrow Route column, and the plain monochrome tree doesn't pop visually — consider wider column + colored skillchain/element badges or horizontal flow cards (`Opener → Closer ⇒ Light`). | Medium | Partial polish 2026-11-27 (rebuilt, not committed); the owner: better and good enough for 2.3.0, but still feels like a nested tree and pills feel cluttered — full redesign queued post-release |
| LC-34 | H.4 (UI) | **Skillchain Calculator (Party member dialog & main page):** dropdown combo boxes (`Job`, `Main hand`, `Ranged`, `Aeonic aftermath`, target picker) have no visible dropdown arrows, and unchecked checkboxes in the Weapon skills list are barely visible (too low-contrast on dark background). | Small | Fixed 2026-11-27 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-35 | H.5 (Request) | **Skillchain Calculator routes tree:** add **Expand all** / **Collapse all** buttons above the results tree (matching LC-22 on Sets). | Small | Fixed 2026-11-27 (rebuilt, not committed); re-test passed 2026-11-27 |
| LC-36 | E4 (Request) | **Sets → New empty set dialog (`New set…`):** allow multi-select with a **Select all** / **Clear all** button (matching LC-21 on Auto-Build) so players can add multiple missing sets at once instead of one by one. | Small | Fixed 2026-11-28 (rebuilt, pending spot-check) |
| LC-37 | E4 (SCH) | **Auto-Build fails the whole batch on one ambiguous copy (`framework_edit.py:186`):** the owner owns two `Bookworm's Cape` copies in Wardrobe 4 (one unaugmented, one augmented). `sets.midcast.DrainAspir back` refused the unaugmented copy because GearSwap could equip the other copy in the same bag, aborting all selected SCH sets instead of skipping/warning on that one slot. | Small-medium | Fixed 2026-11-28 (rebuilt: skips & lists ambiguous slots in preview, pending spot-check) |
| LC-38 | E4 (SCH) | **Sets tree header:** `From your Nexus GearSwap profile` clips to `From your Nexus GearS` next to the new `Expand all` / `Collapse all` buttons. | Small | Fixed 2026-11-28 (rebuilt, pending spot-check) |
| LC-39 | E4 (SCH) | **Sets tree keyboard navigation:** moving Up/Down onto a group heading (`Idle`, `Melee / TP`, `Precast`, etc.) in the Sets column loses the selection highlight (same focus/highlight gap fixed for Owned replacements in I-36). | Small | Fixed 2026-11-28 (rebuilt, pending spot-check) |
| LC-40 | E4 (SCH) | **Scroll-wheel guard app-wide (incl. Sets `Compare against` & `Unity standing`):** scrolling down on pages accidentally changes unfocused dropdowns/spinboxes. Apply the same wheel guard used in `FrameworkSettingsDialog`. | Small | Fixed 2026-11-28 (rebuilt in `ui/keys.py`, pending spot-check) |
| LC-41 | E4 (SCH) | **Framework 1.2.0 bug (`PlayerSystem/jobs/SCH.lua:330-331`):** `Klimaform` and `Weather` overlays never fire on live SCH nukes! Live GearSwap passes `spell.element` as a string (`"Fire"`), while `ctx.weather` is a numeric element ID (`0`). `SCH.lua` compares `ctx.weather == element` without normalizing `spell.element` to an ID (unlike `tier1.lua:322`), so `weather_match` is always `false` (except Kaustra). Needs `VN-gearswap` fix + bump. | Small | Fixed 2026-11-28 in Framework 1.2.1 (pending spot-check) |
| LC-42 | E4 (SCH, BLU, BST) | **Framework 1.2.0 bug (`PlayerSystem/core/tier1.lua`):** Shared optional overlays (`overlay.Hachirin`, `overlay.Orpheus`, `overlay.Lugra`, `overlay.MaxTP`, and `idle.Town`) print red `[PlayerSystem] X has no declared set` on jobs that haven't declared them, because `tier1.lua` returns paths without guarding with `candidate.lookup(...)`. | Small | Fixed 2026-11-28 in Framework 1.2.1 (`routing.lua` layers silently, pending spot-check) |
| LC-43 | E4 (NIN) | **Sets page stale job list (`sets.py`):** Adding a job in **Settings → Set up a character…** or clicking **Reload files** does not re-run `_fill_jobs()`, so a job whose file didn't exist when you switched to it stays stuck as `<JOB> (no file)` (and disabled) until you change the Character dropdown or restart the app. | Small | Fixed 2026-11-28 (rebuilt: `Reload files` re-scans job files, pending spot-check) |
| LC-44 | E4 (NIN) | **Framework 1.2.0 bug (NIN low-tools warning):** Utsusemi low-tools check prints `0 Shihei, 0 Chonofuda` — `Chonofuda` is the Enfeebling Ninjutsu universal tool; Utsusemi is Enhancing Ninjutsu and uses **Shikanofuda**! | Small | Fixed 2026-11-28 in Framework 1.2.1 (`2972` / `Shikanofuda`, pending spot-check) |
| LC-45 | F (G13) | **G13 Controls UI polish:** `M1 · Combat` / `M2` / `M3` pills are slightly clipped at the bottom; move `Set up G13 keys…` button from the bottom up to the top toolbar; in-game G13 overlay is too large / layout needs redesign (already queued post-release). | Small / Post-release | **App part done 2026-11-29 (local, not released):** pills no longer clipped at 100% or 130% (the row now sizes each pill by its real height; pills grow with text size), **Set up G13 keys…** moved to the top toolbar. Overlay part done by Nova in framework 1.2.2. The owner to eyeball in the test exe. |
| LC-46 | F (G13) | **G13 Controls UX (post-release):** Add a one-click **Enable / Disable Controls** button in the G13 Controls toolbar (and an option to auto-enable Controls on login so crashes/relogs don't turn them off); allow renaming the `M1` / `M2` / `M3` pages instead of hardcoded Combat/Utility/Modes labels. | Medium | Deferred post-release (window-by-window polish pass) |
| LC-47 | F (Hotkeys) | **Hotkeys page (post-release):** Make it easy to bind Nexus framework commands (`ps cycle Idle/Engaged/Casting`, `ps lock Weapon/Defense`, etc.) to `F9`–`F12` + `Shift`/`Ctrl`/`Alt`/`Win` modifiers without typing raw commands. | Medium | Deferred post-release (window-by-window polish pass) |
| LC-48 | F (G13) | **Framework 1.2.0 bug (`PlayerSystem/modules/controls.lua:59` & `core/tier2.lua:490`):** Job Point Gift spells (`Refresh III`, `Temper II`, `Distract III`, `Utsusemi: San`, etc.) have `row.levels[job_id] > 99` (JP requirement, e.g. `1200`), so `main_lvl >= row.levels[main_id]` (`99 >= 1200`) is always `false` and marks every JP gift spell unavailable! Fix: treat `req > 99` as requiring `main_lvl >= 99` (and rely on `ffxi.get_spells()[id]` for learned check). | Small | Fixed 2026-11-28 in Framework 1.2.1 (pending spot-check) |
| LC-49 | F (G13) | **Framework 1.2.0 bug (`PlayerSystem/core/managed_data.lua:833`):** `homepoint.warp` sends `lua c hp warp ...`, but Windower's `lua c` requires the addon's actual name (`homepoints`), not its short alias (`hp`), so Homepoints warp keys silently do nothing! Fix: `command = 'lua c homepoints warp'` (check all other `lua c` entries in `managed_data.lua` too). | Small | Fixed 2026-11-28 in Framework 1.2.1 (pending spot-check) |
| LC-50 | Post-release (2.3.0 update prompt) | **Update available dialog (`ui/main_window.py:_offer_update`):** Uses stock `QMessageBox.question()`, which slices release notes mid-word at 600 chars (`[:600]`), dumps raw GitHub Markdown (`##`, `**bold**`, hard wraps) as plain text, leaves a giant gap next to the blue `?` icon, has no scrolling, and uses generic `Yes`/`No` buttons. Fix: replace with a DESIGN.md-styled custom `UpdateDialog(QDialog)` (dark title bar, version pill `v2.2.0 → v2.3.0`, scrollable `QTextBrowser` using `setMarkdown()` with full untruncated release notes, optional "View on GitHub" link from `release["html_url"]`, and clear `Update now` / `Later` buttons). | Small | Built 2026-11-29 (`ui/update_dialog.py`, screenshot `docs/screenshots/lc50-update-dialog.png`); waiting for the owner's look |
