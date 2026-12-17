# S4 New Weapon Set… and S5 Sets toolbar at 130% (plan, 2026-12-07)

Status: The owner approved 2026-12-07 ("Yes, build it"); built the same day. Live checks:
`LIVE-CHECKS-2026-12-07-NEW-WEAPON-SET.md`.

## What the framework already does (checked read-only, gearswap/ 1.2.19)

- A Weapon Set is any definition whose path is `{'weapons', '<Name>'}` with `main` / `sub` / `range` slots
  (`managed_data.lua` sets parser; `routing.lua` lists every `weapons.<Name>` for Win+F8 / Win+Shift+F8).
- Dual wield is worked out by the framework from the off-hand: a weapon there makes it a DW set; a shield,
  grip or empty off-hand fits every subjob (`routing.lua` `offhand_is_weapon`). Nothing extra to write.
- Optional `subjobs = {'NIN', 'DNC'}` on a Weapon Set narrows it (already parsed and checked).
- Reserved names: `Default`, `next`, `nextdw` (any case) are commands, so a set can't use them.
- So **no framework change**. The app writer needs one change: today `plan_destination_fills` only writes
  declared destinations, and a Weapon Set is declared only once it exists. S4 adds "new Weapon Set" as an
  app-side allowed path (`weapons.<Name>`), plus `subjobs`, rename and delete, in the same transaction
  writer with the same `.backups` copy.

## Where it goes on the page (S4 + S5 together)

One new toolbar button **Weapon Sets ▾** (not three), menu:

- New Weapon Set…
- Rename Weapon Set…  (greyed unless a Weapon Set is selected in the tree)
- Delete Weapon Set…  (same)

Right-clicking a Weapon Set row in the tree offers Rename and Delete too.

S5: the toolbar's buttons go in a `widgets.FlowLayout`, so at 130% in a narrow window they wrap onto a second
line instead of being cut. Labels stay as they are (`⟳ Reload files` kept: other messages tell players to
"press Reload files").

## New Weapon Set dialog (mockup)

```
┌ New Weapon Set (RDM) ─────────────────────────────────────────┐
│ Name        [ Club                         ]                   │
│             Letters and numbers only, e.g. Naegling, Magic.    │
│                                                                │
│ Main hand   [ Maxentius                       ▾ ]              │
│ Off-hand    [ Genmei Shield                   ▾ ]              │
│ Ranged      [ (none)                          ▾ ]              │
│                                                                │
│ Dual wield  No: the off-hand is a shield, so this set fits     │
│             every subjob.                                      │
│                                                                │
│ Subjobs     (•) Every subjob it fits                           │
│             ( ) Only on: [NIN] [DNC] [WAR] … (tick boxes)      │
│                                                                │
│                                  [ Cancel ]  [ Next ]          │
└────────────────────────────────────────────────────────────────┘
```

- **Lists show only weapons you own that this job can use**, from the last inventory scan. Items not in an
  equippable bag show with "(in Mog Safe 2: move it to a wardrobe)" like elsewhere on the page.
- Off-hand list: shields and grips, plus one-handed weapons. Picking a weapon there changes the Dual wield
  line to *"Yes: this set dual wields, so Win+Shift+F8 offers it on /NIN, /DNC or a job with Dual Wield."*
  A grip is only offered with a two-handed main hand.
- At least a main hand is needed. Name checks as you type: empty, already used, or a reserved name
  ("Default is the step that unlocks your weapons, so pick another name.").
- **Next** shows the usual confirm screen (same as Fill from Guide): what is written to `Sets/RDM.lua`,
  "A backup of RDM.lua is kept in the profile's .backups folder.", button **Create**. After Create the app
  sends `//gs reload` if the game is connected, else the status line says to type it.

## Rename and Delete

- Rename: one field, same name checks. Confirm: *"Rename Weapon Set Club to Maxentius in RDM.lua?"*
- Delete: confirm *"Delete Weapon Set Club from RDM.lua? Its weapons stay in your inventory; only the set goes.
  A backup is kept."* Button **Delete**.
- If `Hotkeys.lua` has a key that picks that set by name (`ps weapon Club`), the confirm says so: *"Your
  Ctrl+F3 key picks this set by name; change it on the Hotkeys page afterwards."* (No automatic edit there.)
- If the set being renamed or deleted is the one picked in game, after `//gs reload` the framework falls back
  to Default on its own.

## User Guide

Weapon Sets section: replace the "edit Sets/<JOB>.lua by hand" steps with "Sets page → Weapon Sets ▾ → New
Weapon Set…", keep the hand-edit way as a short note for advanced players.

## Order of work

1. Core writer (`framework_edit`): new / rename / delete Weapon Set plans + `subjobs`; tests.
2. Dialog + toolbar menu + right-click; FlowLayout toolbar (S5); UI tests and a 130% screenshot.
3. User Guide section; live-check sheet `docs/LIVE-CHECKS-<date>-NEW-WEAPON-SET.md`; running list rows S4/S5.
