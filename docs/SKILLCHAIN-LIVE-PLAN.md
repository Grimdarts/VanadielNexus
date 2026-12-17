# Live skillchains (next release after 2.3.0)

The owner, 2026-11-24: build this for the **next** release, not 2.3.0. It replaces the third-party Skillchains addon
(Ivaar/Sammeh 1.8.0), which he finds unreliable, especially on SCH.

## Goal

An in-game skillchain display in Nexus style that players can trust, plus a live mode for the Skillchain
Calculator page.

## Pieces

- **Calculator results redesign (LC-33)** goes in with this work (owner, 2026-11-29): the Route column is
  too narrow and the result tree is plain. Wider routes and coloured skillchain/element badges, or flow cards
  such as `Opener -> Closer => Light`, designed together with the live mode.

1. **In-game display (Windower addon).** Reads the game's action packets for weapon skills, spells, job abilities
   and pet moves, for every party member and trust. Shows the open skillchain on the current target, a countdown
   for the window, what *you* can close it with now, and the burst elements. Chain abilities (Immanence, Chain
   Affinity, Azure Lore) come from real buffs for yourself, not from timers. Aeonic aftermath is read from buffs.
   It works without the app running. Look: original, follows `DESIGN.md` (readable font, dark panel, no loud
   colours). Rough size: 2–3 days, plus a few play sessions to test (SCH, a weapon skill job, trusts).
2. **App live mode.** The Skillchain Calculator page takes the party from the addon's Party Roster (addon 1.7.0
   already sends it) and shows the same live chain. Rough size: 1–2 days.
3. **Retire the old addon.** After the owner's live test passes: move `Windower4/addons/Skillchains` to FFXI-Backups
   and take it out of autoload.

Engine to reuse: `vanadiel_nexus/core/skillchains.py`, `core/skillchain_party.py`, `core/skillchain_actions.py`.

## Bugs found in the old addon (fixed locally in the owner's copy, 2026-11-24)

These are the cases the new display must get right:

- Elemental spells were offered as chain moves on SCH even without Immanence.
- An Immanence opener was stored as an undefined name, so the chain was lost.
- Chain abilities were assumed up for a fixed time after use; an old timer could clear a newer use.

Original kept in `%USERPROFILE%\Games\FFXI-Backups\Skillchains-addon-before-fix-2026-11-24\`.
