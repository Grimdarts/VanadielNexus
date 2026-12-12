# Live checks: World Map HD maps trial (2026-12-11)

What changed: Settings has a new **World Map → HD map pack (optional)** box. Point it at your Remapster
wiki-pack zips and 10 zones get sharper HD map tabs, read straight from the zips (nothing is copied or
shipped). Built by Nova, reviewed and merged by Claude. Nova's full write-up, with a phone screenshot of every
pilot map: `Games/Archive/Handoffs and Prompts/RETURN-TO-CLAUDE-2026-12-11-nova-hd-maps-trial.md` and
`Games/Archive/Screenshots/HD-Maps-Trial-2026-12-11/`.

Pilot zones: Abyssea - Tahrongi, Dynamis - Tavnazia (3 floors), Inner Horutoto Ruins (4 floors), Upper/Lower/Port
Jeuno, Western Adoulin, Escha - Zi'Tah, Escha - Ru'Aun, Reisenjima (main + 4 sub-maps). Carpenters' Landing
is the control: no HD map, it keeps its NMs tab.

Nova's finding: every HD map has useful markings (Home Points, warps, Confluxes, Ingresses, exits, shops),
but **none pin NMs by name**. NM search would need its own location data. Your call on what comes next is
decision `NOVA-20261211-01` in the Hub.

**Setup:** test build, no game needed. The zips are in `C:\Users\Jason\Games\FFXI-Graphics\downloads\`
(`remapster-wiki-pack-1-1024.zip` and `remapster-wiki-pack-2-1024.zip`).

| # | Do this | You should see | Result |
|---|---|---|---|
| 1 | Settings → World Map → **Browse…**, select both zips | Both paths show in the box, joined by ` \| ` | |
| 2 | World Map → double-click **Abyssea - Tahrongi**. Close it, then select it and use the **Zone map** button | Opens straight on the HD map: purple map with Veridical Confluxes 1-8. Bottom says `Map from Remapster`. Fit, wheel zoom and drag work. (Before this, Abyssea - Tahrongi had no map at all) | |
| 3 | Open **Reisenjima**, then **Dynamis - Tavnazia**, and click through their tabs | Reisenjima opens on `HD Main` with Ingresses 1-6; the sub-map tabs (Quetzacoatl's Domain, Goblin's Hideaway, Reflecting Pool, Ou's Approach) are easy to find. Dynamis opens on `HD Map 1`. Tell me if any tab name is confusing | |
| 4 | Open **Carpenters' Landing**, then **Inner Horutoto Ruins** | Both open on their existing **NMs** tab (old wiki map with NM pop points). Inner Horutoto also has `HD Map 1`-`HD Map 4` tabs at the end | |
| 5 | Open **Upper Jeuno** or **Escha - Zi'Tah** | Opens on the HD map (Home Points numbered / travel icons and `???` spots). Your call: is HD the better first tab here? | |
| 6 | Clear the HD map pack box (the little x), go back to World Map and select **Abyssea - Tahrongi** | Zone map button is greyed out ("No map for this zone yet"); other zones show only their old tabs | |

## Part 1 of the full pass: Endgame (added 2026-12-11, merge `ad69f1e`)

Run these with both zips set (do check 6 last). Pictures: `Games/Archive/Screenshots/HD-Maps-Full-Pass-2026-12-11/`.

| # | Do this | You should see | Result |
|---|---|---|---|
| 7 | Open **Odyssey** and go through the tabs | `HD Sheol A-1` to `HD Sheol C-4`, 17 tabs; each tab name matches the title on its map, and all 17 are easy to reach | |
| 8 | Open **Omen**, then **Dynamis Divergence** | Omen: `HD Map 1`-`HD Map 6` and `HD Ou's Henge`. Divergence: one tab each for San d'Oria, Bastok, Windurst and Jeuno | |
| 9 | Open **Outer Ra'Kaznar**, **Dynamis - Qufim** and **Abyssea - Vunkerl** | Each opens on its old marked-up wiki map, with the HD tab(s) at the end | |
| 10 | After clearing the pack box in check 6, open **Reisenjima**, then select **Dynamis - Tavnazia** | Reisenjima shows a real map, not the bamboo photo. Tavnazia has no map, so its button is greyed out | |

## Part 2 of the full pass: Cities and the rest (added 2026-12-11, merge `cb69837`)

The whole catalog is done now: 152 zones with HD maps, 374 HD pictures. Run these with both zips set (checks 6
and 16 clear the box, so do them last and set the zips again afterwards). Nova's write-up:
`RETURN-TO-CLAUDE-2026-12-11-nova-hd-maps-full-pass-part-2.md`.

| # | Do this | You should see | Result |
|---|---|---|---|
| 11 | Open **Windurst Waters**, switch between Map (North) and Map (South) in both the wiki and HD tabs, then open **Windurst Waters [S]** | North and South match in both sources. The [S] zone keeps its own wiki maps (no present-day HD map on it) | |
| 12 | Open **Western Adoulin** and **Eastern Adoulin**; check **Foret de Hennetiel**'s Gathering tab, **Kamihr Drifts**' Mining tab and Fishing in **Aht Urhgan Whitegate** or **Nashmau** | Both cities open on an HD map, not a scenery picture. The Gathering, Mining and Fishing tabs are still there | |
| 13 | Open **Woh Gates** and compare `Map 1` with `HD Map 1`, and `Map 2` with `HD Map 2` | Same floor each time | |
| 14 | Open **Pso'Xja**, **Temenos** and **Walk of Echoes**; click the first and last tab, using the tab-bar arrows | Pso'Xja has HD Map 1-20, Temenos starts on Entrance, Walk of Echoes starts on Hub. Every tab is reachable | |
| 15 | Open **Tavnazian Safehold**, then **Castle Oztroja** (compare `Map 2` with `HD Map 2`) | Safehold opens on the map with the Misareaux and Lufaise entrances. Oztroja's two Map 2 tabs show the same floor (Altar Room exit on the left) | |
| 16 | Clear the pack box and open **Rala Waterways**, **Yorcia Weald** and **Woh Gates**; set the zips again afterwards | Each still opens on a wiki map, not a scenery picture | |
| 17 | *(Wrap-up)* At 130% text, look under **Settings → World Map → HD map pack** | One line under the box says where to download both Remapster Wiki packs and to use the ZIP files as they are | |
