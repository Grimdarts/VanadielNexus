# Release notes draft for the next release (owner reviews before release)

Paste the part under the line into the GitHub Release when `release.ps1` has run. Updated 2026-11-28 after the
2.3.0 live test: bundled GearSwap framework is 1.2.1 (1.2.0 plus the six live-test fixes), and the fixes and
requests from the live-check log (LC-1 to LC-49) are folded in. Items the owner moved to after release (LC-26 floor
maps, LC-30 map audit, LC-33 Skillchain redesign, LC-45 to LC-47 G13 and Hotkeys polish) are under Coming next.

---

## What's new in 2.3.0

- **Let the app build your GearSwap sets.** Settings → **GearSwap framework** sets up GearSwap for any of your
  characters and jobs, adds more jobs later, and keeps the framework up to date. It sits beside the GearSwap files
  you wrote yourself and never changes them.
- **Fill from Guide.** Fill one set from the gear guides with pieces you own, slot by slot, and add what you're
  missing to your Wishlist. Start it from Sets or straight from Guide upgrades.
- **Auto-Build.** Build every set for a job in one pass from your inventory. Sets you already have are left alone
  unless you tick them. **Select all** and **Clear all** tick or clear every set at once. If you own two copies of
  a piece that GearSwap can't tell apart, that one slot is skipped and listed in the preview so you can pick it by
  hand; the rest of the sets are still built.
- **Your weapons stay yours.** Fill and Auto-Build never write Main, Sub or Range (Bard instruments are the one
  exception), and never put arrows or bullets with a weapon you don't use.
- **GearSwap framework 1.2.1: smarter sets.** New sets worn on top of your normal gear when they matter: Kiting
  (on a key, or whenever you move), Town idle, Sleep wake-up, sets for when a party member casts Phalanx, Refresh,
  Cursna, Cure or Protect/Shell on you, and a Treasure Hunter mode for any job. One-piece overlays pick
  Hachirin-no-Obi or Orpheus's Sash for each elemental action, swap Moonshade for a Max-TP earring at the TP cap,
  and wear Lugra at night. Sets lists them under **Utility** and **Overlays** (hover one to see when it's worn),
  and **Use an Owned Item for a One-Piece Set…** fills one in a click. If you leave one of these sets out, GearSwap
  simply skips it, with no chat message. **New set…** starts any set your job supports (Town idle, Kiting, a
  Received set) even when no guide set matches, and you can tick several to create them all at once.
- **Job rules in framework 1.2.1.** Aftermath-aware sets for Mythic, Empyrean, Ergon, Aeonic, Relic and Prime
  weapons; Red Mage Chainspell and latent gear; Rune Fencer Embolden and ward rules; Ninja day and night movement
  feet, tool warnings and Migawari; Scholar Klimaform only in matching weather; Summoner and Beastmaster pet gear
  held through a Blood Pact or Ready move; Corsair rolls that keep your TP (**Adaptive**, the default). Weapon and
  stance variants get their own sets: Dark Knight and Samurai weapon styles, Ranger Gastraphetes with Flurry,
  Black Mage Comet magic bursts, Ninja Blade: Jin and Blade: Ku. Dispelga equips Daybreak for the cast unless
  **Weapon Lock** is on, in which case it warns you instead.
- **GearSwap settings, lockstyle and macros.** **Sets → GearSwap settings…** turns each feature on or off, sets
  each job's own options (thresholds, timers, the Corsair roll TP limit and the like) and the mode each job starts in, and
  sets every job's lockstyle and macro book and set (with a different book and set per subjob if you like). Your
  lockstyle comes back by itself after you change subjob. Optional safety switches: ask twice before Warp, Escape,
  Teleport and Recall, and keep warp, XP and CP rings where you put them. Changes go live in a running game without
  a `//gs reload`.
- **Swap and compare** on Sets: try pieces in a set and see every stat you gain and lose before anything is saved.
  For jobs set up with the framework, **Apply** saves the change for you, with a backup. **Owned replacements** can
  now be searched by stat or bag as well as name (try "movement" or "wardrobe 3"), and **Expand all** / **Collapse
  all** open or fold the whole set list.
- **G13 controls editor** for Logitech G13 owners: put spells, abilities, weapon skills and addon actions on
  G1–G22 for each job, and **Save & Apply** updates the game without a `//gs reload`. **Set up G13 keys…** writes
  the Windower keys the G13 needs. Job Point Gift spells (Refresh III, Utsusemi: San and the like) can go on keys.
- **Guide upgrades** grows to 522 recommended sets. Targets you saved carry over unchanged.
- **A new item popup.** Item details open right beside the item, in plain words, with
  your copies and augments. On Sets it shows the piece in the set and the one you're swapping in side by side.
  Settings → Appearance can turn hover popups off.
- **World Map.** Every zone on one map, grouped by region and era. Pick where you are, click where you're
  going, and the map draws the route with each step listed. Click **Zone map** (or double-click a zone) for that
  zone's maps: NM pop spots, elemental spots, gathering and fishing spots, and every floor, loaded from
  FFXIclopedia the first time you open them and kept on your PC. Map windows open larger and remember the size you
  give them. Sortie and Odyssey have a **Map & Objectives** button. About 190 zones have maps so far.
- **Skillchain Calculator (preview).** Set up your party (one to six players, with their weapons, weapon skills,
  and for SCH, BLU, SMN, BST and PUP their chain spells and pet moves), then see every skillchain you can make or
  the shortest routes to the one you want, with the magic burst elements at each step, coloured by element. It
  knows Prime and Aeonic weapon skills from your exact weapon, including Radiance and Umbra with Aeonic aftermath.
  You confirm which weapon skills, spells and pet moves each player has unlocked, and it assumes the party can hit
  the timing.
- **A tidier sidebar.** Pages are in the order you use them: JSE & PREMA, Sets, Guide upgrades, Wishlist,
  Inventory, Skillchain Calculator, World Map, Addons, Layout, Hotkeys, G13 controls, Settings. The app remembers
  how wide you drag its panels.
- **Windower addon 1.7.0.** Open the Setup checklist in the top bar and click **Install**, then type
  `//lua reload vanadielnexus` in game.

Your `data` folder is never touched by the update.

## Getting started with the new GearSwap features

1. Type `//vn scan` in game.
2. Settings → GearSwap framework → **Set up a character…**, tick your jobs, **Install**.
3. `//gs reload` in game, then **Fill from Guides ▾** on the Sets page.

Already using the framework? Settings shows **Update available** (any earlier version goes straight to 1.2.1).
Click **Update**, then `//gs reload` in game. Your sets and settings are kept; the new features start with their
default values, and **GearSwap settings…** changes them.

The [player guide](https://github.com/Grimdarts/VanadielNexus/blob/main/docs/USER-GUIDE.md#the-gearswap-framework)
walks through each step.

## Fixed since 2.2.0

- Wishlist → Add item: picking a different suggestion now changes the Slot to match.
- Sets: the Owned replacements selection stays picked when you switch pages and come back.
- Sets: the ↑ upgrade badge no longer suggests a copy another slot in the same set already uses.
- Sets: the tabs read Needs attention and Compare swaps, with no stray underline.
- Sets: a job set up with the framework is no longer labelled "read-only".
- Sets: the list heading reads in full, and the highlight stays on group headings when you move with the arrow keys.
- Sets: **⟳ Reload files** picks up jobs you just added, without restarting the app.
- Scrolling a page no longer changes a dropdown or number box the mouse passes over; click it first to change it.
- Every button shows a clear focus outline. Dropdowns show their arrow, and unticked boxes are easy to see.
- The Setup badge clears by itself after you update the addon.
- Guide set names show abbreviations in capitals (DT, JA, SIRD).
- The **Gear** page is now called **JSE & PREMA**, so it's clear that's where you track your AF, Relic and Empyrean
  armour and your Relic, Mythic, Empyrean, Aeonic, Ergon and Prime weapons.
- The sidebar labels line up.
- Guide upgrades reads in plain words: pieces you have ready say **Ready**, the **Needs** column says **Any copy** when
  no augments are needed, and Wardrobe 1 is called Wardrobe 1.
- Previews no longer show raw augment codes ("System: 1 ID: 1676 Val: 0").
- Inventory: Empyrean upgrade materials (Apademak Horn and the like) are listed as materials, not gear.
- GearSwap settings: the job tab's mode dropdowns are full height and the tab scrolls; Save works for every
  feature setting.
- Every job you set up with the framework starts with its main sets (idle, engaged, weapon skills and abilities)
  ready to fill, not an empty file.
- GearSwap's "Ready." and status lines print in the normal chat colour; red is kept for problems.
- Red Mage Enfeebling Duration and Immunobreak, Black Mage Spaekona and Death idle, White Mage Refresh idle, Scholar
  idle modes, Blue Mage Cruel Joke and Puppetmaster pet actions now swap the sets they should.
- Framework 1.2.1: Scholar Klimaform and weather gear now swap in on live nukes; the Ninja low-tools warning counts
  Shikanofuda (the Utsusemi tool); the G13 **Warp to Home Point** key works; Job Point Gift spells are no longer
  refused at level 99.
- World Map: the Legend's **Show** button is no longer cut off, the zone preview is sharp when zoomed in, and
  double-clicking Sortie opens its Map & Objectives.
- Skillchain Calculator: a ranged-only member (no main hand) can be saved, and weapons show plain names without
  item IDs or duplicates.

## Known issues

- **Layout:** windows you drag in game aren't picked up automatically. Use **Capture current** or `//vn layout`,
  then Save.
- **Sets:** long set names are shortened in the middle of the set list. Hover the set to see the full name.
- **GearSwap framework 1.2.1:** your own GearSwap files stay yours. To move a job you wrote yourself onto the
  framework, back your file up, move it out of GearSwap's `data` folder, then **Set up a character… → Add jobs**.
  The app doesn't read or convert your old file; you rebuild the sets with Auto-Build and Fill from Guide.
  Auto-Build only fills slots the gear guides name, so slots where you use your own picks start empty.
- **World Map:** some zones (mostly battlefields, Dynamis and instanced areas) have no zone map yet, and a few maps
  may be the wrong one (Abyssea - Empyreal Paradox, Dynamis - Xarcabard). Sortie's **Map & Objectives** shows a
  grid and links, not floor maps yet. Tell us which zone and it'll be fixed.
- **Skillchain Calculator:** it can't yet tell which weapon skills, spells or pet moves a player has unlocked, so
  each player confirms their own. It doesn't plan aftermath gained during a chain.

## Coming next

- A cleaner, more visual Skillchain Calculator results view.
- A World Map pass on endgame zones: real floor maps for Sortie, and fixes for missing or wrong Dynamis and Abyssea
  maps.
- G13 polish: a one-click Controls on/off button (and turning Controls on at login), nameable M-banks, a smaller
  in-game G13 picture.
- Hotkeys: bind the GearSwap framework's mode and lock commands to F9–F12 with modifiers, no typing.
- The G13's screen shows your status, timers and the Vana'diel clock for every job, and an in-game picture of your
  G13 keys shows full spell names, with cooldowns.
- A simpler Guide upgrades page with the 4×4 gear grid.
- Layout picks up windows you move in game.
- Live skillchains: an in-game display shows what's open on your target, how long the window lasts, what you can
  close it with and what to burst, and the Skillchain Calculator fills in your party for you.

Full player guide: [docs/USER-GUIDE.md](https://github.com/Grimdarts/VanadielNexus/blob/main/docs/USER-GUIDE.md) ·
Found a problem? [Open an issue](https://github.com/Grimdarts/VanadielNexus/issues).
