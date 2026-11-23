# Release notes draft for the next release (Jason reviews before release)

Paste the part under the line into the GitHub Release when `release.ps1` has run. The version number is assumed
to be 2.3.0; change it if you pick another. The gear popup lines are marked **(if Vesper's popup ships)**:
delete them if it doesn't make this release.

---

## What's new in 2.3.0

- **Let the app build your GearSwap sets.** Settings → **GearSwap framework** sets up GearSwap for any of your
  characters and jobs, adds more jobs later, and keeps the framework up to date. It sits beside the GearSwap files
  you wrote yourself and never changes them.
- **Fill from Guide.** Fill one set from the gear guides with pieces you own, slot by slot, and add what you're
  missing to your Wishlist. Start it from Sets or straight from Guide upgrades.
- **Auto-Build.** Build every set for a job in one pass from your inventory. Sets you already have are left alone
  unless you tick them.
- **Your weapons stay yours.** Fill and Auto-Build never write Main, Sub or Range (Bard instruments are the one
  exception), and never put arrows or bullets with a weapon you don't use.
- **Swap and compare** on Sets: try pieces in a set and see every stat you gain and lose before anything is saved.
  For jobs set up with the framework, **Apply** saves the change for you, with a backup.
- **G13 controls editor** for Logitech G13 owners: put spells, abilities, weapon skills and addon actions on
  G1–G22 for each job, and **Save & Apply** updates the game without a `//gs reload`. **Set up G13 keys…** writes
  the Windower keys the G13 needs.
- **Guide upgrades** grows to 522 recommended sets. Targets you saved carry over unchanged.
- **(if Vesper's popup ships)** **A new item popup.** Item details open right beside the item, in plain words, with
  your copies and augments. On Sets it shows the piece in the set and the one you're swapping in side by side.
  Settings → Appearance can turn hover popups off.
- **Windower addon 1.7.0.** Open the Setup checklist in the top bar and click **Install**, then type
  `//lua reload vanadielnexus` in game.

Your `data` folder is never touched by the update.

## Getting started with the new GearSwap features

1. Type `//vn scan` in game.
2. Settings → GearSwap framework → **Set up a character…**, tick your jobs, **Install**.
3. `//gs reload` in game, then **Fill from Guides ▾** on the Sets page.

The [player guide](https://github.com/Grimdarts/VanadielNexus/blob/main/docs/USER-GUIDE.md#the-gearswap-framework)
walks through each step.

## Fixed since 2.2.0

- Wishlist → Add item: picking a different suggestion now changes the Slot to match.
- Sets: the Owned replacements selection stays picked when you switch pages and come back.
- Sets: the ↑ upgrade badge no longer suggests a copy another slot in the same set already uses.
- Sets: the tabs read Needs attention and Compare swaps, with no stray underline.
- Sets: a job set up with the framework is no longer labelled "read-only".
- Every button shows a clear focus outline.
- The Setup badge clears by itself after you update the addon.
- Guide set names show abbreviations in capitals (DT, JA, SIRD).

## Known issues

- **Layout:** windows you drag in game aren't picked up automatically. Use **Capture current** or `//vn layout`,
  then Save.
- **Sets:** long set names are shortened in the middle of the set list. Hover the set to see the full name.

## Coming next

- The G13's screen shows your status, timers and the Vana'diel clock for every job, and an in-game picture of your
  G13 keys shows full spell names, with cooldowns.
- A simpler Guide upgrades page with the 4×4 gear grid.
- Layout picks up windows you move in game.

Full player guide: [docs/USER-GUIDE.md](https://github.com/Grimdarts/VanadielNexus/blob/main/docs/USER-GUIDE.md) ·
Found a problem? [Open an issue](https://github.com/Grimdarts/VanadielNexus/issues).
