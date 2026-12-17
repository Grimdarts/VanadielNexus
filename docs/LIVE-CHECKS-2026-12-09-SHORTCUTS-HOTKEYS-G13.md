# Live checks: GearSwap shortcuts on Hotkeys and G13 (2026-12-09)

Row 8 of `LIVE-TEST-RUNNING-LIST.md`. These check the app side: that **Hotkeys → Add action…** and
**G13 → GearSwap Controls** offer the new framework shortcuts on the right jobs, and that a key you assign
does what it says. The framework sheets (1.2.23-1.2.26) cover the gear rules behind them.

Built by Nova (`a1d9017` Unpack, `c4a36c0` Siphon, `6521031` Next rune) and Claude (`bb7e5ce` Next rune on RUN
main only, `8cb8c32` Refresh Maneuver).

**Before you start:** the framework is updated to 1.2.26 from the app ("Before the session" step 3), and
`//gs reload` is done. Checks 1-4 work in town. Checks 5-6 need a pet, so they wait for play time.

## Now (in town)

1. **Plain setting names.** Open **Sets → GearSwap settings…** on RDM, then switch to PUP and DNC.
   - **Pass:** every setting reads as plain words (for example **Enable the Maneuver refresh shortcut**,
     **Enable Unpack hotkeys**). No raw names like `maneuver_command`.
   - **Result 2026-12-09: Pass.** RDM and PUP tabs (plus BLU, BRD, GEO, SMN, WAR, DNC earlier today): every setting reads as plain words, e.g. **Enable the Maneuver refresh shortcut**, **Turn self-cast Phalanx II into Phalanx**. Small polish only: a few Default modes labels still run words together (`DWTier`, `Pet WSGear`, `Song DWDuration`), and PUP's oil setting asks for an item ID.

2. **Unpack (any job).** In **Shared** settings turn on **Enable Unpack hotkeys** and save. On **Hotkeys**, use
   **Add action…**, pick **Unpack**, choose a pouch, quiver or toolbag you carry, and press a free key.
   - **Pass:** pressing the key in game opens one of that item.
   - **Result 2026-12-09: app side Pass; key press Skipped (owner's choice, no bags opened).** Hotkeys → Add action… offers **Unpack**; the Name list offered six items and took **Toolbag (Shihe)**; Cancel saved nothing. The list is six fixed examples (`g13_actions.py` `_UNPACK_EXAMPLE_IDS`), not what he owns (I20). The owner wants **Add action…** moved to the top of the page (S16).

3. **Next rune on RUN main.** Change to RUN in town. On **Hotkeys → Add action…** pick
   **Next rune (select, don't cast)**: there's a tip and no Name or "Use it on" field. Assign a key. Do the same on
   **G13 → GearSwap Controls → Job Specials** and check the **Next Rune** keycap.
   - **Pass:** each press of either key prints the next rune in chat (Tenebrae wraps to Ignis) with no ability
     used. Your existing Apply rune key then uses only the selected rune. The title fits at your usual text size.
   - **Result 2026-12-09 (Hotkeys half so far):** Kind list offers **Next rune (select, don't cast)** only with Job = RUN (owner likes that); no Name/Use it on field; assigned **Alt+R**, shows under My actions with the tip line. Presses printed Flabra, Tellus, Sulpor, Unda, Lux, Tenebrae with no ability used. Next press wrapped Tenebrae -> `Selected rune: Ignis.`; `ps rune apply` then used Ignis (`Ignis -> Someonesmall`). Hotkeys half **Pass**. G13: **Next Rune** under Job Specials on G1 (keycap fits at 100%), **Use Selected Rune** (keycap Use Rune, under Runes (RUN), not Job Specials, which the owner looked for first) on G2. G1 presses printed Tenebrae -> Ignis -> Gelus, G2 used Gelus. **Result 2026-12-09: Pass.** The in-game overlay shortens the labels to `Next R.` and `Use Ru.`.

4. **Not offered where it can't work.** Change to a job with RUN as the subjob (for example RDM/RUN).
   - **Pass:** neither **Add action…** nor the G13 list offers Next rune. (The framework can't run rune commands
     on /RUN yet, so the app hides it there.) On a job that isn't PUP, **Refresh Maneuver** isn't offered either.
   - **Result 2026-12-09: Pass.** G13 page with Main RDM, Sub /RUN (in game RUN/BLU): GearSwap Controls lists Modes, Locks & Weapons, Protections & Reactions, Job Modes, Unpack: no Runes group, no Job Specials, no Next rune, no Refresh Maneuver. On Hotkeys, Add action… offered Next rune only with Job = RUN (owner, check 3). The Hotkeys page picks a main job only, so /RUN can't be shown there.

## Play time (needs a pet)

5. **Refresh Maneuver on PUP.** In **GearSwap settings → PUP** turn on **Enable the Maneuver refresh shortcut**
   and save. On **Hotkeys → Add action…** pick **Refresh Maneuver (shortest one left)** and assign a key; also try
   it on **G13 → GearSwap Controls**. With your automaton out and 1-2 Maneuvers up, press the key.
   - **Pass:** it uses again the Maneuver with the least time left, once. With 3 up, chat says to wait and
     nothing is used. With the setting off, chat says the shortcut is turned off.

6. **Elemental Siphon on SMN.** Turn on **Enable the Elemental Siphon shortcut**, assign
   **Elemental Siphon (summon, siphon, release)** on Hotkeys or G13, and press it outside town.
   - **Pass:** it summons the spirit for the weather or day, uses Elemental Siphon, and releases it.
