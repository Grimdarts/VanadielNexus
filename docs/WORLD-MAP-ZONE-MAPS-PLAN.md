# World Map: zone maps, legend and objectives badge (plan, 2026-11-24)

From Jason's browser test on 2026-11-24 (`docs/TEST-RUN-2026-11-14.md`, W1-W4, I-46 to I-48). Applies to
both the Qt page (`ui/pages/world_map.py`) and the browser export (`core/world_map_export.py`). Follow
`DESIGN.md`.

## Jason's answers

| Question | Answer |
|---|---|
| Where the map pictures come from | BG-Wiki, loaded when you open them. Never bundled: the repo is public and the maps are Square Enix's. |
| How the map shows | Both: zooming in shows a small preview on the zone's box; clicking opens the full map. |
| Map & Objectives | A badge on the Sortie/Odyssey box on the canvas (keep the side-panel button). |
| Legend | Small box in a canvas corner, open by default, folds away. |

## Steps

1. **Spike: find each zone's map on BG-Wiki.** Check how BG-Wiki names zone map files (many zones have
   several floors or map pages), how to get the image URL from a `File:` page, and how many of our zones have a
   map at all. Output: a `maps` list per zone in `world_map_data.json` (file names only, no pictures), plus
   the gaps. Show Jason a few before building the rest.
2. **Map cache.** Download on first open into the app's data folder (never `data/` tests, never the repo),
   keep it, and show a plain message offline ("Couldn't load the map. Check your connection, or open it on
   BG-Wiki."). Say where the picture comes from with a link under it.
3. **Full map on click.** In the side panel, a Map section (or a large pop-out) with the zone's floors as
   tabs and zoom/pan. If a route passes through, show the step text beside it (no marks on the picture in this
   pass: positions on the picture aren't in our data).
4. **Preview on zoom.** Past a zoom level, the selected zone's box shows a small preview of its map once it is
   cached. Only cached maps, so zooming never starts dozens of downloads.
5. **Legend (I-47)** and **objectives badge (I-48).** Small; can be done first.
6. **Tests first** for the data loading, cache and offline message; screenshot check with
   `tools/screenshot_pages.py`; Jason tests in the app.

## Open questions for later

- Browser export: load maps straight from BG-Wiki in the page, or leave the export without maps?
- Odyssey and Sortie already link their own BG-Wiki maps in Map & Objectives; reuse those pictures in the
  Map section.
