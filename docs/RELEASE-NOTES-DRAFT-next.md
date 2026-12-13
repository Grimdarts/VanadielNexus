# Vana'diel Nexus 2.9.0 — draft

2.8.1 shipped 2026-12-11 (Selindrile sets fix); notes for 2.8.0 and 2.8.1 are in `docs/archive/`.

## World Map: HD maps

- **Sharper maps from the Remapster packs.** If you have downloaded the Remapster wiki map packs
  ([remapster.com/downloads](https://remapster.com/downloads/)), point **Settings → World Map → HD map pack** at
  the zip files. 152 zones then get HD map tabs: every city, most outdoor zones and dungeons, Escha, Reisenjima,
  Omen, all 17 Odyssey Sheol floors, Dynamis and Divergence, most of Abyssea, Limbus, Nyzul Isle, Pso'Xja and
  Walk of Echoes. The maps are read from your own files;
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
- **Abyssea and Dynamis apart.** The World Map shows Abyssea and Dynamis in their own columns, each in order: Abyssea by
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
- **Fixes:** **Open job file** on a Nexus set opens
  `Sets/<JOB>.lua` (where your sets are) and the hint beside it says what to search for and which line; a change
  applied with one of your Equipment.lua records no longer stays listed in Review; the Sets page offers
  **Follow game** after you change job in game while a replacement is picked.

## GearSwap framework 1.2.36

Update it in **Settings**, then type `//gs reload` in game.

- **Ctrl+W picks a teleport that's ready.** It tries your Warp Ring, then a Warp Cudgel, then an Instant Warp
  scroll. If one is on cooldown, it says how long is left and uses the next. When nothing is ready you get one
  line with every wait, instead of `Enchantment timed out.` 30 seconds later.
- **Dim. Rings cover for each other.** If the Dim. Ring you asked for is on cooldown, its key uses one of your
  others, since all three get you to Reisenjima.
- **Ctrl+W casts Warp first on BLM.** On Black Mage, or with BLM as your subjob, Ctrl+W casts Warp on you. If you
  can't cast it, one line says why and it moves on to your ring, Cudgel or scroll.
- **Warp II on a party member.** With a party member targeted, Ctrl+W casts Warp II on them and tells the party
  `Warping <their name> in 3 seconds!`. If it can't be cast, it tells you why and does nothing else, so it never
  warps you by mistake.
- **Press Ctrl+W again to cancel.** A second press stops the ring, Cudgel or spell. Warp and Warp II wait 3
  seconds first so you have time; change that in **Settings → GearSwap settings → Shared** (0 to 10, where 0 casts
  at once).
- **Typed AzureSets loads switch your macros (BLU).** Typing `//aset set <name>` now changes the macro page to
  that set's page, just like the G13 keys and hotkeys do.
- **Runes on /RUN.** With RUN as your subjob, Next rune and Use selected rune work like they do on RUN. To add them
  while you're on that job in game: in **Hotkeys**, pick your main job in **Job** (not All jobs), then
  **Add action…**; in **G13 controls**, choose **this job + subjob**, then **GearSwap Controls → Job Specials**.
- **Use selected rune on Hotkeys.** **Add action…** now offers it beside Next rune, on RUN and /RUN, so you can pick
  a rune with one key and use it with another.
- **No duplicate profiles.** If a character already has a GearSwap profile folder that Nexus didn't set up,
  setup now stops and tells you, instead of making a second profile beside it.
- **One color per message.** Long chat lines from the framework keep one color on every row.
