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

**Setup:** test build, no game needed. The zips are in `%USERPROFILE%\Games\FFXI-Graphics\downloads\`
(`remapster-wiki-pack-1-1024.zip` and `remapster-wiki-pack-2-1024.zip`).

| # | Do this | You should see | Result |
|---|---|---|---|
| 1 | Settings → World Map → **Browse…**, select both zips | Both paths show in the box, joined by ` \| ` | **Pass** (2026-12-12): both paths shown, joined by ` \| ` |
| 2 | World Map → double-click **Abyssea - Tahrongi**. Close it, then select it and use the **Zone map** button | Opens straight on the HD map: purple map with Veridical Confluxes 1-8. Bottom says `Map from Remapster`. Fit, wheel zoom and drag work. (Before this, Abyssea - Tahrongi had no map at all) | **Pass** (2026-12-12): opens on the purple HD map; Fit, zoom and drag work. The owner noticed: a wiki map opened for the first time takes about 3 s (it downloads, then it's cached), and the zoomed-in preview only shows for zones whose first wiki map is already downloaded, never an HD map. Idea logged as S20 |
| 3 | Open **Reisenjima**, then **Dynamis - Tavnazia**, and click through their tabs | Reisenjima opens on `HD Main` with Ingresses 1-6; the sub-map tabs (Quetzacoatl's Domain, Goblin's Hideaway, Reflecting Pool, Ou's Approach) are easy to find. Dynamis opens on `HD Map 1`. Tell me if any tab name is confusing | **Pass** (2026-12-12): both open on the right tab. The owner: Tavnazia's order feels backwards (Map 2 is the main floor, Map 1 the floor above, Map 3 the basement). Checked: the tab numbers are Remapster's and the game's own map numbers (titles say Map #1-#3; the layer mark shows Map 1 on top, 2 middle, 3 bottom), so nothing is mislabeled, but the numbers don't say which floor is which. Logged as S21 |
| 4 | Open **Carpenters' Landing**, then **Inner Horutoto Ruins** | Both open on their existing **NMs** tab (old wiki map with NM pop points). Inner Horutoto also has `HD Map 1`-`HD Map 4` tabs at the end | **Pass** (2026-12-12): both open on NMs; Horutoto has the HD tabs. The owner: where a zone has HD maps, put the HD tabs first and NMs, Fishing and other maps after them. Logged as S22 |
| 5 | Open **Upper Jeuno** or **Escha - Zi'Tah** | Opens on the HD map (Home Points numbered / travel icons and `???` spots). Your call: is HD the better first tab here? | **Pass** (2026-12-12): Upper Jeuno and Escha - Zi'Tah both open on HD and look good; yes, HD first (see S22) |
| 6 | Clear the HD map pack box (the little x), go back to World Map and select **Abyssea - Tahrongi** | Zone map button is greyed out ("No map for this zone yet"); other zones show only their old tabs | **Pass** (2026-12-12): button greyed out, other zones only show wiki tabs |

## Part 1 of the full pass: Endgame (added 2026-12-11, merge `ad69f1e`)

Run these with both zips set (do check 6 last). Pictures: `Games/Archive/Screenshots/HD-Maps-Full-Pass-2026-12-11/`.

| # | Do this | You should see | Result |
|---|---|---|---|
| 7 | Open **Odyssey** and go through the tabs | `HD Sheol A-1` to `HD Sheol C-4`, 17 tabs; each tab name matches the title on its map, and all 17 are easy to reach | **Pass** (2026-12-12): all 17 tabs there, names match |
| 8 | Open **Omen**, then **Dynamis Divergence** | Omen: `HD Map 1`-`HD Map 6` and `HD Ou's Henge`. Divergence: one tab each for San d'Oria, Bastok, Windurst and Jeuno | **Pass** (2026-12-12): all tabs there in both |
| 9 | Open **Outer Ra'Kaznar**, **Dynamis - Qufim** and **Abyssea - Vunkerl** | Each opens on its old marked-up wiki map, with the HD tab(s) at the end | **Pass** (2026-12-12): all three open on the wiki map, HD at the end. The owner still wants HD first here too (S22). New idea for the World Map layout: S23 |
| 10 | After clearing the pack box in check 6, open **Reisenjima**, then select **Dynamis - Tavnazia** | Reisenjima shows a real map, not the bamboo photo. Tavnazia has no map, so its button is greyed out | **Pass** (2026-12-12): Reisenjima shows a real map, Tavnazia greyed out |

## Part 2 of the full pass: Cities and the rest (added 2026-12-11, merge `cb69837`)

The whole catalog is done now: 152 zones with HD maps, 374 HD pictures. Run these with both zips set (checks 6
and 16 clear the box, so do them last and set the zips again afterwards). Nova's write-up:
`RETURN-TO-CLAUDE-2026-12-11-nova-hd-maps-full-pass-part-2.md`.

| # | Do this | You should see | Result |
|---|---|---|---|
| 11 | Open **Windurst Waters**, switch between Map (North) and Map (South) in both the wiki and HD tabs, then open **Windurst Waters [S]** | North and South match in both sources. The [S] zone keeps its own wiki maps (no present-day HD map on it) | **Pass** (2026-12-12): North/South match; [S] keeps its own maps. The owner: the [S] maps look the same as the present-day ones. Checked: they are separate FFXIclopedia pictures and the past city has the same streets; the [S] picture only drops present-day things (e.g. the Teleport wizard and the Windurst Walls arrow on North). Nothing to fix |
| 12 | Open **Western Adoulin** and **Eastern Adoulin**; check **Foret de Hennetiel**'s Gathering tab, **Kamihr Drifts**' Mining tab and Fishing in **Aht Urhgan Whitegate** or **Nashmau** | Both cities open on an HD map, not a scenery picture. The Gathering, Mining and Fishing tabs are still there | **Pass** (2026-12-12): both Adoulin cities open on HD; Gathering, Mining and Fishing tabs all there. New idea: S24 (warp points in your current zone) |
| 13 | Open **Woh Gates** and compare `Map 1` with `HD Map 1`, and `Map 2` with `HD Map 2` | Same floor each time | **Pass** (2026-12-12): floors match on both |
| 14 | Open **Pso'Xja**, **Temenos** and **Walk of Echoes**; click the first and last tab, using the tab-bar arrows | Pso'Xja has HD Map 1-20, Temenos starts on Entrance, Walk of Echoes starts on Hub. Every tab is reachable | **Pass** (2026-12-12): every tab reachable, Temenos and Walk of Echoes open on the right tab. New idea: S25 (your character on the map) |
| 15 | Open **Tavnazian Safehold**, then **Castle Oztroja** (compare `Map 2` with `HD Map 2`) | Safehold opens on the map with the Misareaux and Lufaise entrances. Oztroja's two Map 2 tabs show the same floor (Altar Room exit on the left) | **Pass** (2026-12-12): Safehold opens right, Oztroja's Map 2 floors match |
| 16 | Clear the pack box and open **Rala Waterways**, **Yorcia Weald** and **Woh Gates**; set the zips again afterwards | Each still opens on a wiki map, not a scenery picture | **Pass** (2026-12-12): all three open on wiki maps; zips set again |
| 17 | *(Wrap-up)* At 130% text, look under **Settings → World Map → HD map pack** | One line under the box says where to download both Remapster Wiki packs and to use the ZIP files as they are | **Pass** (2026-12-12, screenshot at 130%): one line, fits, reads right |
