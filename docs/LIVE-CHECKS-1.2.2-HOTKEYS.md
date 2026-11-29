# Live checks: framework 1.2.2 hotkeys and G13 overlay (2026-11-29)

Installed in Windower 2026-11-29 06:39 (1.2.1 moved to `PlayerSystem.backups\1.2.1-20261129-063921`).
Your hotkeys are in `PlayerProfiles\someonesmall\Hotkeys.lua`. Full backup of the files before this change:
`FFXI-Backups\framework-1.2.2-install-2026-11-29`.

All hotkeys only work while the chat line is closed. Load any job (start with RDM or COR), then
`//gs reload` if GearSwap was already loaded.

## A. Hotkeys (any job)

| # | Press | Expect | OK? |
|---|---|---|---|
| A1 | Ctrl+E / Ctrl+R / Ctrl+P / Ctrl+H | Uses Echo Drops / Remedy / Panacea / Holy Water on yourself (one at a time, if you carry them) | |
| A2 | F9 / F10 / F11 / F12 | Cycles Engaged / WS / Casting / Idle mode; the chat line says the new mode | |
| A3 | Win+W | Weapon lock on, press again: off | |
| A4 | Win+D | Defense lock on/off (jobs with a Defensive set) | |
| A5 | Win+K | Kiting on/off | |
| A6 | Win+F8 | Cycles weapon set (jobs with Weapon Sets) | |
| A7 | Win+C | CP mode on/off; on a job without a CP set the chat says it was skipped once | |
| A8 | Open the chat line and press F9 or Ctrl+E | Nothing happens (the chat guard) | |
| A9 | Alt+F12 | Shows/hides the G13 overlay | |

## B. Teleport rings (do these last, they move you)

| # | Do | Expect | OK? |
|---|---|---|---|
| B1 | Ctrl+W with a Warp Ring in an equippable bag | Ring goes on, stays on through the wait (no swap takes it off), is used, then normal gear comes back | |
| B2 | Ctrl+W, then Ctrl+W again during the wait | "Warp Ring cancelled." and normal gear comes back | |
| B3 | Ctrl+Q with Dim. Ring (Holla) | Same as B1 | |
| B4 | Ctrl+W with no Warp Ring | A plain message saying you don't have one; nothing equips | |

## C. Job changes

| # | Do | Expect | OK? |
|---|---|---|---|
| C1 | Change to SCH | Ctrl+` casts Stun on your target | |
| C2 | Change from SCH to another job | Ctrl+` does nothing any more; the other hotkeys still work | |
| C3 | `//lua unload gearswap` | None of the hotkeys do anything; `//lua load gearswap` brings them back | |

## D. G13 overlay

| # | Look at | Expect | OK? |
|---|---|---|---|
| D1 | Size | Much smaller than before; one line per key row | |
| D2 | Shape | 7 / 7 / 5 / 3 keys, with the two short rows centred like the G13 | |
| D3 | Unassigned keys | Dim, not missing | |
| D4 | `gs c nova size 9` | Text gets bigger; the size and position stay after a reload | |

## Issues found

| # | What | Fix |
|---|---|---|
