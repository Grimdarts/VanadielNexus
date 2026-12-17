# S11: JSE & PREMA page read from the game (plan)

Claude, 2026-12-08. Status: **built 2026-12-08**, not live-tested yet (`LIVE-CHECKS-2026-12-08-S11-JSE-FROM-GAME.md`).
Weapons: The owner answered decision `CLAUDE-20261208-01` "Owned + Add weapon" (option 1).

## What changed from the plan while building

- **Item IDs, not names.** The game's long names are not consistent between tiers ("heathen's flanchards +3",
  "laksamana tricorne +4" next to "laksamana's gants +4", Spae. Gloves +4 whose long name has no "+4"), so
  `tools/build_jse_armor.py` works out every tier's item ID once and the app matches scans by ID. DNC head and body
  have one item per race; both count.
- **Not owned reads "None"** in the Tier column: players' saved column widths keep that column narrow.
- **Old records are never changed.** A hand-typed record lends its notes to its piece (matched by set and slot;
  "Empy" counts as Empyrean) until the player edits notes here, which saves them in `jse_notes`. So no backup or
  one-off migration is needed, and an older app version still reads the file.
- **Weapons** (`tools/build_prema_weapons.py`, `core/prema_weapons.py`): 84 weapons (16 Relic, 20 Mythic,
  16 Empyrean, 16 Aeonic, 2 Ergon, 14 Prime) with every stage's item ID and the jobs that can use them. The tab shows
  owned weapons at their best stage, plus the weapons you saved; your own stage words ("iLvl 119 III") win over the
  game's "Item level 119". Add weapon lists only the picked job's weapons.

## The problem

The JSE armor tab shows records typed in by hand (`ffxi_database.json` → `jse_by_job`). Nothing checks them against
the game, so they go stale: The owner's RDM rows said +3 for pieces that are +2 (early test data). Only 8 jobs have rows
at all, and some of those are incomplete (RDM has 3 of 15 pieces).

## What the player gets

- Pick a job and see all 15 pieces: Artifact, Relic and Empyrean, each with Head, Body, Hands, Legs and Feet.
- **Tier** is read from the last inventory scan of the selected character: the highest tier owned of that piece
  (NQ, +1, +2, +3, +4), or **Not owned**. No typing, and it updates by itself after `//vn scan`.
- **Where** is the bag the best copy is in (Wardrobe 3, Safe 2...), from the same scan.
- Max tier is gold, as today (Artifact and Relic stop at +4, Empyrean at +3).
- **Next step** and **Materials** stay the player's own notes. They are kept per piece (job + set + slot), so
  nothing typed today is lost: existing rows are matched to their piece once and their notes carried over.
- A small line above the table: "Read from <character>'s inventory scan, <time>." With no scan yet: "Scan your
  inventory in game (//vn scan) to see which tier you have."
- Works for every job with no setup, including jobs never typed in.

## How it works

1. **Which pieces exist.** A new bundled file `resources/jse_armor.json` lists, for each of the 22 jobs, the
   long game name of each piece's base tier, for example `RDM / Empyrean / Legs: "lethargy fuseau"`. 330 names,
   taken once from the game's own item list and checked against BG-Wiki's Artifact, Relic and Empyrean armour
   pages (the reforged lines: Atrophy / Vitiation / Lethargy for RDM). Names only, no wiki text copied.
2. **Which item is which tier.** Windower's `res/items.lua` already has every tier as its own item with a long
   name (`enl`): `lethargy fuseau`, `lethargy fuseau +1` ... `+3`. A tiny core module (`core/jse_armor.py`, no
   UI) maps each piece to its item IDs by tier. A test fails the build if any of the 330 names has no match in
   the item list, so a typo can't ship.
3. **What the player owns.** Match the selected character's scan rows by item ID (never by short name), take the
   highest tier, and the bag of that copy. Same character choice as Guide upgrades and the Wishlist (logged-in
   character first, then the last one picked).
4. **The page.** `ui/pages/gear.py` builds the armour rows from steps 1-3 instead of `jse_by_job`. The **Add**
   button and edit dialog for armour go (the rows are always complete); **Edit** remains for notes and materials.
   The JSON key `jse_by_job` stays in the database file, so an older app version still opens it.
5. **Old records.** On first run, each hand-typed row is matched to its piece by job + set + slot, its notes and
   materials move to the new per-piece notes, and its typed tier and location are ignored (the scan wins).
   Rows that don't match any piece (a typo, a non-JSE item) are kept and shown under "Your other notes" so
   nothing disappears. A backup of `ffxi_database.json` is made before the change.

## Slices (each tested before the next)

1. `jse_armor.json` + `core/jse_armor.py` + tests (every name resolves; tier and bag picked right; another
   character's copy doesn't count). No visible change.
2. JSE armor tab reads from the game; notes carried over; live-check sheet.
3. Weapons, after the owner's answer to `CLAUDE-20261208-01`.

## Out of scope

- Upgrade material counts (how many cards/gallimaufry the next tier costs). That is a later idea; the
  Next step notes cover it for now.
- Original (non-reforged) AF and the old 75-era Relic and Empyrean lines: they are not worth tracking at 99.
  If a player owns them they don't show here.
