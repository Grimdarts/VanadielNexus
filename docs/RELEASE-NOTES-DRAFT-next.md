# Vana'diel Nexus (next update) — draft

2.8.1 shipped 2026-12-11 (Selindrile sets fix); notes for 2.8.0 and 2.8.1 are in `docs/archive/`.

## World Map: HD maps

- **Sharper maps from the Remapster packs.** If you have downloaded the Remapster wiki map packs
  ([remapster.com/downloads](https://remapster.com/downloads/)), point **Settings → World Map → HD map pack** at
  the zip files. 152 zones then get HD map tabs: every city, most outdoor zones and dungeons, Escha, Reisenjima,
  Omen, all 17 Odyssey Sheol floors, Dynamis and Divergence, most of Abyssea, Limbus, Nyzul Isle, Pso'Xja and
  Walk of Echoes. Maps that mark NMs or enemy areas still open first. The maps are read from your own files;
  Vana'diel Nexus doesn't include them.
- **Wrong pictures removed.** About 20 zones, among them the Adoulin areas, Pso'Xja, Temenos, Apollyon and
  Reisenjima, had a scenery picture filed as a map. Those are gone; most of these zones now open on a real map.
- **HD maps open first.** In zones with HD maps, the HD tabs now come first, with the marked-up NM, gathering and
  old wiki maps after them.
- **Default map.** Tick **Default map** on any tab of a zone's map window: the window opens on that tab next
  time, and it's the picture shown beside the zone when you zoom in on the World Map. Zones with only HD maps,
  like Abyssea - Tahrongi, now get that picture too.
- **Floor names** on Dynamis - Tavnazia, Tavnazian Safehold and Palborough Mines, for example
  `HD Map 2 - Main Floor`.
- **Abyssea and Dynamis apart.** The World Map shows Abyssea and Dynamis in two boxes, each in order: Abyssea by
  expansion, Dynamis with the cities, then the Dreamlands, then Divergence.
- **Floor numbers fixed.** In Pso'Xja, Tavnazian Safehold, Castle Oztroja and some other dungeons, the old map
  tabs were numbered differently from the game. They now match, so `Map 2` and `HD Map 2` are the same floor.

## Sets: remove a piece from a set

- **Remove from set…** If you use the Nexus GearSwap framework, click a slot on the Sets page and choose
  **Remove from set…**. **Leave the slot alone** makes the set stop changing that slot, so whatever you're
  wearing there stays on. **Take the piece off** makes the set unequip that slot. Like every change from the app,
  you see what changes first (including sets that build on this one), a backup is kept, and `//gs reload` in
  game puts it to use.

- **Apply all.** With several changes staged, **Review changes** has an **Apply all** button: one preview of every
  change, one backup, then `//gs reload`.
- **Fixes:** the Remove from set buttons show their whole text; **Open job file** on a Nexus set opens
  `Sets/<JOB>.lua` (where your sets are) and the hint beside it says what to search for and which line; a change
  applied with one of your Equipment.lua records no longer stays listed in Review; the Sets page offers
  **Follow game** after you change job in game while a replacement is picked.

## GearSwap framework 1.2.36

- **Instant Warp works as the last backup.** With the Warp Ring and Warp Cudgel on cooldown, Ctrl+W now uses your
  Instant Warp scroll. Before, it said the scroll had no charges left.
- **One color per message.** Long chat lines no longer change color partway through, and teleport messages print
  in the normal color instead of red.

## GearSwap framework 1.2.35

- **Warp spells wait 3 seconds, and a second Ctrl+W cancels.** Ctrl+W now says `Casting Warp (BLM) in 3 seconds
  (press Ctrl+W again to cancel).` and casts after 3 seconds; press Ctrl+W again before then and you get
  `Warp cancelled.` For Warp II on the party member you have targeted it also tells your party `Warping <their name> in 3 seconds!`, and
  `Warp cancelled.` if you stop it. Warp II goes to that member by name, so changing your target meanwhile is safe.
  The wait is a setting: Settings → GearSwap settings → Shared, **Wait before casting Warp or Warp II with Ctrl+W
  (seconds)**, 0 to 10 (0 casts at once, with no cancel and no party message). It covers every job, since any job
  can be /BLM.
- **Ring and Cudgel cooldowns are read correctly.** The framework read the game's item timers five hours early,
  so a Warp Ring that had just been used looked ready: it went on, waited, and gave up with `Enchantment timed
  out.` Now a ring on cooldown says how long is left and Ctrl+W moves on to the next teleport.

## GearSwap framework 1.2.34

- **Ctrl+W casts Warp first on BLM.** On Black Mage, or with BLM as your subjob, Ctrl+W casts Warp on you when
  you can (you know the spell, your level is high enough, you have the MP, it's off recast and you aren't
  silenced). If you can't, one line says why, for example `Warp is on recast (ready in 45s), so using Warp Ring.`,
  and Ctrl+W goes on to your Warp Ring, Warp Cudgel or Instant Warp as before.
- **Warp II on a party member.** With a party member targeted, Ctrl+W casts Warp II on them. If it can't be cast,
  it tells you why and does nothing else, so it never warps you by mistake.

## GearSwap framework 1.2.33

- **Typed AzureSets loads switch your macros (BLU).** Typing `//aset set <name>` now changes the macro page to
  that set's page, just like the G13 keys and hotkeys do. It switches once AzureSets says the set is on.
- **Runes on /RUN.** With RUN as your subjob, Next rune and Apply rune work like they do on RUN, and Next rune
  is offered in **Hotkeys → Add action…** and **G13 → GearSwap Controls**.
- **No duplicate profiles.** If a character already has a GearSwap profile folder that Nexus didn't set up,
  setup now stops and tells you, instead of making a second profile beside it.

## GearSwap framework 1.2.32

- **Teleports on cooldown pick the next one.** If your Warp Ring is on cooldown, Ctrl+W tells you how long is
  left and uses a Warp Cudgel instead, or an Instant Warp scroll if you have no Cudgel. If a Dim. Ring is on
  cooldown, its key uses one of your other Dim. Rings, since all three get you to Reisenjima. When nothing is
  ready you get one line with every wait, instead of a "timed out" message 30 seconds later.
