# Live checks: maps and Apply all (2026-12-12)

What changed (owner's ideas from the 2026-12-12 morning test, built for this update):

- **S22 HD tabs first.** When a zone has HD maps, its HD tabs come first, then NMs, Gathering, Mining, Fishing
  and the old wiki maps. Zones that used to open on the old marked-up map (Carpenters' Landing, Inner Horutoto,
  Outer Ra'Kaznar, Dynamis - Qufim, Abyssea - Vunkerl...) now open on HD too.
- **S20 Default map.** Each map tab has a **Default map** box (bottom bar). Ticking it makes that tab the zone's
  zoomed-in World Map preview and the tab the map window opens on. Saved per zone. With no pick, the preview uses
  the first tab, so HD-only zones (Abyssea - Tahrongi) get a preview too.
- **S21 Floor words** on three zones, where the picture's stacked-layer mark shows one stack of floors:
  Dynamis - Tavnazia (`HD Map 1 · upper floor`, `HD Map 2 · main floor`, `HD Map 3 · basement`), Tavnazian
  Safehold (Map 1 top, 2 middle, 3 bottom), Palborough Mines (Map 1 bottom, 2 middle, 3 top). Other zones either
  have no mark (most outdoor and older dungeon maps), already have names (Delkfutt floors, Temenos, Apollyon),
  or show several separate stacks (Pso'Xja, Castle Oztroja), so they keep plain numbers.
- **S23 Abyssea and Dynamis split.** Two boxes on the World Map: Abyssea on the left (one row per expansion:
  Konschtat, Tahrongi, La Theine / Attohwa, Misareaux, Vunkerl / Altepa, Uleguerand, Grauberg / Empyreal
  Paradox), Dynamis on the right (Divergence / San d'Oria, Bastok, Windurst, Jeuno / Beaucedine, Xarcabard,
  Valkurm / Buburimu, Qufim, Tavnazia).
- **S26 Apply all** in Review changes: one button, one preview listing every staged change, one backup, then
  `//gs reload`.

**Setup:** test build (`VN-app\VanadielNexus.exe`), HD map packs set in Settings. Checks 1-8 need no game; 9-10
need Smalls in town on RDM with the Nexus framework.

| # | Do this | You should see | Result |
|---|---|---|---|
| 1 | World Map: open Inner Horutoto Ruins' map | Opens on `HD Map 1`; tab order HD Map 1-4, then NMs and the wiki maps | **Pass** (2026-12-13) |
| 2 | Open Carpenters' Landing, then Dynamis - Qufim | Both open on an HD tab first; the NMs/old maps follow | **Pass** (2026-12-13): Dynamis - Qufim opens on HD. Carpenters' Landing has no HD map in either Remapster pack, so it correctly stays on NMs (this sheet was wrong to expect HD there) |
| 3 | Open Dynamis - Tavnazia | Tabs read `HD Map 1 · upper floor`, `HD Map 2 · main floor`, `HD Map 3 · basement`, and the pictures match (the dark layer in the top-right mark) | **Pass** (2026-12-13), names match the picture. The owner: capitals and a dash. Changed to `HD Map 1 - Upper Floor`, look again in the next test build |
| 4 | Open Tavnazian Safehold and Palborough Mines | Safehold: `HD Map 2 · middle floor` first, then `HD Map 1 · top floor`, `HD Map 3 · bottom floor`. Palborough: Map 1 bottom, 2 middle, 3 top | **Pass** for Safehold (2026-12-13). Palborough: The owner reads the mine as going down, Remapster's floor mark shows Map 3 on top; now uses the map's own titles, `First Floor`, `Second Floor`, `Third Floor`. Look again in the next test build |
| 5 | Yorcia Weald map: pick the clean HD tab, tick **Default map**, close. Zoom in on the World Map and select Yorcia Weald | The preview beside the zone box is the HD map. Reopen the map window: it opens on that tab with the box ticked | **Pass** (2026-12-13) |
| 6 | In the same window, untick **Default map** (or tick it on another tab) | Preview follows the choice; another tab's box shows unticked | **Pass** (2026-12-13) |
| 7 | Zoom in and select **Abyssea - Tahrongi** (no wiki map) | A preview shows (its HD map) | **Pass** (2026-12-13). The owner: the page still needs work, good enough for now (S40) |
| 8 | Zoom out to the bottom left of the World Map | Two boxes, **Abyssea** left and **Dynamis / [D]** right, in the orders above. The owner may change the Abyssea order | **Grouping pass** (2026-12-13). The owner: make the groups columns instead of rows, and Dynamis Divergence the last column. Changed, look again in the next test build |
| 9 | Sets, RDM, midcast.Cure: stage two swaps (e.g. Ring 1 and Ear 1, putting back pieces you own). **Review changes** | Each change keeps its own **Apply…**; a bright **Apply all (2)…** button at the bottom | **Pass** (2026-12-13) |
| 10 | Click **Apply all (2)…**, read the preview, click Yes. Then `//gs reload` | One preview listing both changes and one backup line. Afterwards both swaps clear from Review (no `X → X` left over, I30) and the status says `Applied 2 changes to midcast.Cure (Sets/RDM.lua).` | **Pass** (2026-12-13): Apply all wrote both swaps at once. Putting them back one at a time also cleared both, nothing left over (I30) |
