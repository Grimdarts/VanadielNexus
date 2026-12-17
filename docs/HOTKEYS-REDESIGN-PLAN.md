# Hotkeys page redesign (LC-47)

Source: The owner's description, 2026-11-29, and his answers in Hub decision CLAUDE-20261129-01 (all suggested
defaults, plus the notes below). Mockup: `HOTKEYS-REDESIGN-MOCKUP-1.png` (static picture, sample data; the
Ctrl+P conflict is made up to show the colour).

## The page

- **Top half: actions.** One row per action. Left: plain name and one-line description. Right: the key(s)
  set, or "Click to set a key". Sections: Gear & modes, Items & rings, Spells & abilities, Overlay & tools,
  then **My actions** with "Add action…".
- **Tabs:** action tabs (All · Gear & modes · Items & rings · Spells & abilities · Overlay & tools) and
  read-only "Already set by" tabs (Game · Windower & addons · Job files). These replace the old full table.
  The owner may regroup them after using the page.
- **Search** across everything; also offers matching spells, job abilities, weapon skills and items from the
  game's list (filtered to the picked job) with "Add as hotkey". The framework already dispatches `ma`, `ja`,
  `ws`, `pet` and `item` (controls.lua), so no framework change is needed.
- **Job picker**, default "All jobs" (Hotkeys.lua `shared`); a job shows its `jobs.<JOB>` keys too. A job key
  that replaces a shared one is an override, not a conflict.
- **Setting a key:** click the right side, press the combo on the real keyboard; the virtual keyboard mirrors
  it. Clicking virtual keys also works. One key per action, "+ another key" for a second.
- **Bottom half: virtual keyboard.** Modifier toggles (Ctrl/Alt/Shift/Win) pick the layer shown. Colours:
  free = plain, yours = accent, used by game/Windower = dim, conflict = amber. Hover shows the action.
  A splitter lets the player trade list height for keyboard height.
- **Keyboard types** (remembered per player): Full 100%, 96% compact (owner's RK F99, match it closely),
  TKL 87%, 75%, 65%, 60%. On 65/60 the F-keys show as an extra "Fn" row. Scales to the window.
- **Conflicts:** warn, don't block ("Use it anyway" / "Pick another"), same detection as today.
- **Apply / Revert:** edits are staged; "N changes not applied yet". Apply writes Hotkeys.lua with a backup and
  the framework rebinds live; game closed → takes effect at login.
- **Chat safety:** every Nexus key keeps Windower's chat-closed modifier (`%`), never shown.
- **Job files tab:** keeps today's "Change key…" / "Turn off bind" with plain explanations, plus
  "Move to Nexus hotkeys".
- **No framework installed:** same page, read-only, one plain line about installing the framework.
- **Wording:** Claude drafts every action's name/description; the owner approves the list before H3 ships.

## Build slices

Each slice is tested and committed on its own; the owner checks it in the test exe.

| Slice | What | Notes |
|---|---|---|
| H1 | Core: action catalogue + plain wording, read/write Hotkeys.lua (shared/jobs, keep `%`), chord ↔ "Ctrl+E" display, conflicts vs scanned binds, backup on write | Wording list goes to the owner for approval |
| H2 | Virtual keyboard widget: 6 layouts, layers, colours, hover, key capture | Screenshot each layout |
| H3 | New page top half: tabs, search (listed actions), rows, set/clear key, job picker, Apply/Revert + live refresh | Replaces old page; old table logic moves to H4 |
| H4 | "Already set by" tabs (Game, Windower & addons, Job files) with Job-files edit actions and "Move to Nexus hotkeys" | Reuses `core/hotkeys.scan_all_hotkeys_and_conflicts`. Built 2026-11-29: `core/hotkey_sources.py` (plain wording, bind → Nexus entry); rows grouped by file; Move is staged and the file line is turned off on Apply; GearSwap library binds (Mote-Globals) no longer count as clashing with Nexus keys; scanner reads `input /ma "Name" <t>` to the closing quote |
| H5 | Search → game spells/abilities/WS/items, "Add action…" dialog, My actions | Built 2026-11-29: `core/hotkey_catalog.py` (spells, job abilities, pet commands, weapon skills, usable items from res; spell scrolls left out; usual target from the res bitmask). Search shows "From the game" under the rows (first 25; the picked job's actions first, others say the sub job might have them). "Add as hotkey" / Add action… put it in My actions and start key capture; an action already listed just gets its key. Unkeyed added actions last for the session. Framework check: `supports_hotkey` passes every non-`ps.` command, and `ma/ja/ws/pet/item` are checked at press time, so no framework change |
| H6 | No-framework read-only mode, polish, live checks doc (`LIVE-CHECKS-HOTKEYS-PAGE.md`) | Built 2026-11-29: without a framework (or with an unreadable Hotkeys.lua) the page is look-only: one plain line plus Open Settings (installer), keys shown, no Set a key / Add action / Apply / Revert, no game results. Unapplied changes are never lost silently: closing the app or switching profile asks (Keep editing is the default), and a refresh keeps staged changes while the file on disk is unchanged. Then live test in game |
