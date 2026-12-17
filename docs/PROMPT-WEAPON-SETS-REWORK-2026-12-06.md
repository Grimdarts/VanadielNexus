# Prompt for a new window: Weapon Sets rework + CP mantle fix (framework)

Paste everything below the line into a new Claude Code window opened in `%USERPROFILE%\Games`.

---

Rework how the PlayerSystem GearSwap framework handles weapons, and fix the CP mantle not coming off. The owner found
both during the 2026-12-06 live test (running list `VN-app\docs\LIVE-TEST-RUNNING-LIST.md`, row 0b, check B4,
and fix rows F6/F7). Live testing is paused until this lands.

## Where things are

- Worktree: `%USERPROFILE%\Games\VN-app` (branch `next/app`, last commit e3f3fec). A lot of work is **uncommitted**
  and must ride along: framework 1.2.15-1.2.17 (`core/wording.lua`, plain errors in `core/routing.lua`, readable
  skipped-hotkey lines in `modules/hotkeys.lua`, `ps weapon next`, the G13 overlay freeze fix in
  `modules/g13_overlay.lua`), app changes (`core/guide_destinations.py` `held_slots`, `ui/context.py`
  `_suspicious_shrink`, Vesper's hotkey override work). Don't commit, push or release without the owner's word. A `.py`
  commit rebuilds and restarts his app.
- Framework source: `VN-app\gearswap\PlayerSystem\` (weapon logic: `core/routing.lua` `state.apply`, the `cycle`,
  `weapon` and `lock` commands, `selected_weapon`; DW tier: `core/tier2.lua` `dw`; subjob hooks:
  `routing.select_subjob`, `env.sub_job_change` in `core/bootstrap.lua`; Weapon Set destinations for the app:
  `core/managed_data.lua` around line 1298). Tests: `VN-app\gearswap\tests\`, full suite `py -3 -m pytest -q` from
  `VN-app` (about 8 minutes, 3289 passed / 1 skipped on 2026-12-06).
- Installed copy: `%USERPROFILE%\Games\Windower4\addons\GearSwap\data\PlayerSystem` (1.2.17 now). Install with
  `framework_install.update(windower_dir, VN-app\data)` from a script file, not by copying. A version bump means:
  `manifest.lua` version and file hashes, `TRUSTED_MANIFESTS` in `vanadiel_nexus/core/framework_install.py` (move
  the old hash into `PRIOR_MANIFESTS`), and the version strings in `gearswap/tests/test_framework_reader.py`,
  `tests/core/test_framework_install.py`, `tests/core/test_settings_edit_120.py`, `tests/ui/test_framework_setup_ui.py`.
- Someonesmall's profile: `...\GearSwap\data\PlayerProfiles\someonesmall\` (`Sets\<JOB>.lua`, `Settings.lua`,
  `Hotkeys.lua`). Back up to `%USERPROFILE%\Games\FFXI-Backups\` before editing (an earlier backup is
  `profile-before-weapons-2026-12-06`). Guide data and Fill from Guide: `vanadiel_nexus/core/guide_destinations.py`,
  `vanadiel_nexus/ui/guide_fill.py`.

## What the owner wants (his words, 2026-12-06, tidied)

1. Weapons follow the guide sets we built. **By default, the weapons in sets swap** like any other gear.
2. A **Weapon Set button** (Win+F8, and the G13 "Next Weapon Set" action) that lets players pick a set.
3. Picking a set **locks it on** so nothing changes the weapons.
4. **Cycling back to a "Default" step unlocks** it, so the sets' own weapons and off-hands swap again. The cycle
   does both jobs: it moves through the Weapon Sets, locks the one you land on, and Default unlocks.
5. The Weapon Lock toggle (Win+W): the second press removes the lock.
6. **Subjob-aware Weapon Sets.** RDM/SCH can hold one sword plus a shield; RDM/NIN or /DNC can dual wield. The
   framework should know which sets fit the current subjob and offer only those in the cycle, changing the list
   when the subjob changes.
7. Keep the list short: no "mile long" list of combos, but don't miss the important ones.

## How it works today (checked 2026-12-06)

| Wanted | Today | Gap |
|---|---|---|
| Set weapons swap by default | Only when no Weapon Set has been picked since the last `//gs reload` | Partly |
| Weapon Set button | Win+F8 cycles the job's Weapon Sets alphabetically, e.g. RDM Enspell > Magic > Naegling > Enspell | Works |
| Picked set stays on | A picked set wins over every set's weapons (`routing.lua` line ~233), lock or not | Works (no separate lock) |
| Cycle back to Default | No Default step: after the last set it wraps to the first. Only `//gs reload` gets set weapons back | **Missing** |
| Weapon Lock second press | Win+W toggles; it freezes whatever weapons you hold (not "the set") | Works, but overlaps 3/4 |
| Subjob-aware sets | One flat list per job (`{'weapons', Name}`, exactly 2 path parts). No subjob filter, no DW sets | **Missing** |
| Follow the guide | Owned guide weapons were written into RDM/RUN engaged sets, a few SCH casting sets and SMN summoning FC only. RDM casting sets have none | Partly |

Current Weapon Sets: BLM Grioavolr/Keraunos/Club; BLU Tizona/Naegling/Magic; BST Arktoi/DualWield; COR
Naegling/Lanun; NIN Kannakiri/Raicho/Naegling; RDM Naegling/Enspell/Magic; RUN Epeolatry/Aettir/Lionheart; SCH
Akademos/Coeus/Healing; SMN Nirvana/Espiritus/Gridarvor; THF and WAR none.

## Bugs to fix in the same change

- **F6: weapons never swap on RDM, even unlocked with no Weapon Set picked.** the owner did `//gs reload`, put on
  Nibiru Cudgel + Ammurapi Shield, locked with Win+W, engaged (Cudgel stayed, correct), unlocked mid-fight, cast
  and fought again: the Cudgel never changed to Naegling + Genmei Shield, although `engaged`,
  `engaged.Accuracy` and `engaged.Defensive` all name them. Not diagnosed yet. Start by reproducing it in the
  harness with his real `Sets/RDM.lua` and Settings; check which path `ps status` reports, the DW layer (/NIN),
  the Engaged mode he is in (he cycled F9 to Accuracy), and anything that clears `gear.main/sub`. If you need it,
  ask the owner to type `//gs c ps status` while engaged and send the line.
- **F7: CP mantle stays on after CP is turned off.** `Settings.lua` lists `Mecistopins Mantle` (and `Nexus Cape`,
  `Capacity Ring`, the XP rings) under `no_swap_gear`, so once CP mode puts the mantle on, nothing takes it off. The
  no-swap list is there to protect gear a player puts on by hand; gear the framework itself put on for CP mode
  must come off when CP goes off. Fix it in the framework (for example, `no_swap` doesn't hold an item while it
  came from the active `utility.CP` layer, and turning CP off restores the normal back/ring), not by editing his
  list. Test: CP on > mantle on; CP off > idle cape back; a mantle put on by hand with CP off still stays.

## Design notes to settle with the owner first (ask him; he answers in chat, one question at a time)

- Default step: name it `Default` (or "Set weapons"), first in the cycle; landing on it clears the pick and the
  lock and says so in chat (`Weapon Set: Default (your sets choose your weapons).`).
- Should Win+W stay a separate "freeze what I'm holding" lock, become "lock or unlock the current Weapon Set",
  or go away now that picking a set locks it? The owner asked for item 5, so keep a lock and make its relation to
  the cycle clear.
- Subjob sets: one idea is an optional `subjobs` field on a Weapon Set (e.g. `subjobs = {'NIN','DNC'}`) or a
  `dual_wield = true` tag the framework checks against the subjob's DW trait. Sets without a tag fit every subjob.
- Short list rule: for example at most 3-4 sets per job per subjob group (single wield / dual wield), picked
  from the gear guide's main roles (melee, magic, enspell/hybrid, a key WS weapon), and only weapons he owns.
  Propose the list per job and let the owner trim it before writing files.
- WS/JA precast sets keep weapons unchanged (TP); `held_slots` already does that on the app side.

## Done means

- Framework bumped (1.2.18 or whatever is next), tests added for: the Default step, auto-lock on pick, unlock on
  Default, Win+W second press, the subjob filter (list changes on subjob change; a picked set that stops fitting
  falls back to Default with a chat line), F6 reproduced then fixed, F7.
- App: Weapon Sets on the Sets page can carry the subjob tag; Fill from Guide or a small "suggest Weapon Sets"
  step proposes the short list from the guide. Hotkeys page wording for Win+F8/Win+W matches the new behaviour.
- Someonesmall's set files updated (backup first) with the agreed short list per job and subjob.
- Full suite passes; framework installed in Windower; a short live-check sheet
  `VN-app\docs\LIVE-CHECKS-<date>-WEAPON-SETS.md` for the owner, added to the running list. Update rows F6/F7.
- Nothing committed or released without the owner's word. Never delete files: move them to
  `%USERPROFILE%\Desktop\Review Before Deleting` with an `_INDEX.md` row. Use `py -3`, and run Python that
  spawns processes from a script file.
