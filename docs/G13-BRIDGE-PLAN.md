# G13 bridge plan (LCD for every job)

Status: agreed design, build after the current release (owner, 2026-11-23). Owner: Claude (app and addon).
Decision log: Hub `03 Decisions/Open/CLAUDE-20261122-04__VN-RELEASE-READINESS.md`.

## What it is

Vana'diel Nexus drives the G13's little LCD screen for whatever job you're playing. It replaces the old
Summoner-only bridge (`Windower4\addons\g13_smn_bridge` and `Windower4\ffxi_smn_g13_applet.py`). Those keep
working until the new one passes the owner's live test. Then they move to `%USERPROFILE%\Games\FFXI-Backups`
(they are archived, not deleted).

- **Switch:** "G13 bridge: on/off" on the app's G13 page. Off by default. Nothing is added to Windows startup.
- **Needs:** Logitech Gaming Software 9.x already installed (contract §12). With no LGS found the app says
  "G13 screen not found: Logitech Gaming Software 9 isn't installed", and the rest of G13 still works.
- **Display only:** the bridge never binds keys or sends game commands.

## Pages and buttons

The LCD has four soft buttons under a screen that shows 4 lines × 27 characters. Line 4 is always the button bar,
and the open page is shown in brackets.

| Button | Does |
|---|---|
| 1 | Opens **Status** |
| 2 | Opens **Timers** |
| 3 | Opens **Clock** |
| 4 | **Next**: moves to the next group on the open page (the next timer group, BLU traits, more gear modes). Shows `[ -- ]` when the page has nothing more to show. |

The bridge opens on Status. It remembers the last page between sessions.

### 1. Status

```
The owner  SMN/WHM   Bank M1
Idle:Refresh  TP:Normal
Locks: none   Controls On
[STAT] TIMR  CLOK  [ -- ]
```

- Line 1: character, main/sub job, the G13 bank (M1–M3) that's active.
- Line 2: gear modes from the live GearSwap state, two per line. With more than two modes, button 4 shows the next two
  (`[NEXT]`).
- Line 3: locked slots (`Locks: Main,Sub` or `none`), and whether Controls are on.
- With no live state: `Waiting for GearSwap` on line 2. The app never shows modes it's guessing.

### 2. Timers

This job's key recasts, three lines at a time. Button 4 moves to the next group.

```
Ifrit  HP:100% TP: 450
BP Rage: READY  Ward: 12s
Apogee: 4:31  Astral: --
 STAT [TIMR] CLOK  [NEXT]
```

Starting list for each job (draft; the owner can change any line):

| Job | First group | Next groups |
|---|---|---|
| SMN | Avatar HP/TP; Blood Pact Rage / Ward; Apogee / Astral Flow | Mana Cede, Elemental Siphon |
| BLU | Chain Affinity, Burst Affinity, Unbridled Learning recasts | Traits from set spells, one per group, shown as "≥ tier, gear not counted" |
| SCH | Stratagem charges (worked out from the stratagem timer, labelled), Sublimation, Arts active | Tabula Rasa, Modus Veritas |
| RDM | Composure, Convert, Saboteur recasts | Self-buffs active "(any source)", no countdown |
| BST, PUP, DRG, GEO | Pet HP/TP or Luopan HP; job's two main pet abilities | Other job abilities |
| Every other job | The job's main job abilities in recast order | Remaining abilities, then the two-hour |

Rules (from contract §12):

- Missing or old data shows `--`, never `READY`. The app doesn't guess forward from old data and doesn't run timers of its own.
  The old SMN applet's manual Blood Pact timer (button 3) is **not** kept.
- Values the app works out itself are labelled (SCH charges, BLU traits, RDM "(any source)").
- Long names are shortened from a fixed short-name table (e.g. `Elemental Siphon` → `E.Siphon`), never cut off
  mid-word at random.

### 3. Clock

Kept from the old SMN applet, for every job:

```
VANA 14:22 Firesday (03:10)
Moon: 62% Waxing Gibbous
Day: Ifrit (+Fire>Ice)
 STAT  TIMR [CLOK] [ -- ]
```

Line 3 shows the day's element and what it's strong against. The avatar name stays for SMN; other jobs see
`Day: Fire (+Fire>Ice)`.

## Where the data comes from

| Data | Source |
|---|---|
| Character, job, bank, modes, locks, Controls | GearSwap live state file (contract §10), already read by the G13 page |
| Recasts, pet HP/TP, buffs, BLU set spells | VanadielNexus addon, new versioned UDP message `vn.telemetry` v1 on the existing app link (contract §13) |
| Vana'diel time, moon | Worked out in the app (code moves over from the old applet) |

The addon sends `vn.telemetry` about twice a second while the bridge is on, and nothing while it's off (the app tells it).
The message holds raw recast seconds and pet values only. The app turns them into screen text.

## Build steps (after release)

1. **Addon:** add `vn.telemetry` v1 (recasts, pet, buffs, BLU spells) with on/off from the app. Version bump, tests
   with recorded packets.
2. **App, LCD driver:** load `LogitechLcd.dll` only by full path from the LGS folder; poll buttons; draw 4 lines.
   Pure text-building functions for each page, with tests that check every line is 27 characters or fewer.
3. **App, switch and preview:** "G13 bridge" switch on the G13 page; the page's LCD preview shows the same text the
   G13 shows.
4. **Contract:** update §12 (button 4 is Next on every page, the three pages, `vn.telemetry`).
5. **Live check with the owner:** SMN plus one melee job and one pet job; unplug/replug the G13; LGS closed; game closed
   (screen shows `--`, not `READY`).
6. **Retire the old bridge:** after the owner's OK, back up and move `g13_smn_bridge` and `ffxi_smn_g13_applet.py` to
   `FFXI-Backups`, and remove the old addon's autoload line (backed up first).

## Not in this plan

- The in-game G13 overlay (the on-screen panel in FFXI). That's framework work for Nova and gets its own design.
- Multibox: one G13 shows the character whose window is in front. It doesn't show two characters at once.
