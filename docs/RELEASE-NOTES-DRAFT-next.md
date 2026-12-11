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
- **Floor numbers fixed.** In Pso'Xja, Tavnazian Safehold, Castle Oztroja and some other dungeons, the old map
  tabs were numbered differently from the game. They now match, so `Map 2` and `HD Map 2` are the same floor.

## GearSwap framework 1.2.32

- **Teleports on cooldown pick the next one.** If your Warp Ring is on cooldown, Ctrl+W tells you how long is
  left and uses a Warp Cudgel instead, or an Instant Warp scroll if you have no Cudgel. If a Dim. Ring is on
  cooldown, its key uses one of your other Dim. Rings, since all three get you to Reisenjima. When nothing is
  ready you get one line with every wait, instead of a "timed out" message 30 seconds later.
