# World Map: zone maps, legend and objectives badge (plan, 2026-11-24)

From the owner's browser test on 2026-11-24 (`docs/TEST-RUN-2026-11-14.md`, W1-W4, I-46 to I-48). Applies to
both the Qt page (`ui/pages/world_map.py`) and the browser export (`core/world_map_export.py`). Follow
`DESIGN.md`.

## The owner's answers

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
   the gaps. Show the owner a few before building the rest.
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
   `tools/screenshot_pages.py`; the owner tests in the app.

## Open questions for later

- Browser export: load maps straight from BG-Wiki in the page, or leave the export without maps?
- Odyssey and Sortie already link their own BG-Wiki maps in Map & Objectives; reuse those pictures in the
  Map section.

## Future update proposal — HD maps and searchable NM locations (2026-12-10)

**Source and status.** the owner raised this in his December 10, 2026 chat with Nova (Codex), after seeing Nexus open some good zone maps alongside missing images, wrong images, and plain game maps with little guidance. He asked Nova to find his downloaded HD pack, check whether it could feed the existing double-click viewer, and estimate the work. In his words, the goal is to see that “this NM I'm looking for spawns in this area” without having to go to a webpage. He then asked for the discussion to be saved for Claude. This is a proposal for a future update. The owner requested documentation only and left implementation, scope, and release timing for later.

### What Nova checked

- The December 10 read-only check used the local VN-app checkout on next/app at b660f9d. World Map already opens zone images on double-click and has floor tabs, zoom, and pan. The current image resolver uses wiki references with an on-demand cache. [World Map page](../vanadiel_nexus/ui/pages/world_map.py) · [Viewer](../vanadiel_nexus/ui/zone_map_viewer.py) · [Image resolver](../vanadiel_nexus/core/zone_maps.py)
- The owner's PNG archives are under the local Games/FFXI-Graphics/downloads folder. remapster-wiki-pack-1-1024.zip has 170 images and remapster-wiki-pack-2-1024.zip has 206, for 376 distinct PNG filenames at 1024 × 1024. The separate DAT archive is for the in-game map system. The PNG archives are the proposed input for Nexus. [Remapster downloads](https://remapster.com/downloads/)
- The Nexus catalog listed 251 zones or activities, 191 with image references and 60 without. A filename pass that ignored punctuation and trailing floor numbers found 149 zone-name matches, including 13 of the 60 missing-image entries. These are candidates for review. The count gives no assurance about floor, instance variant, image accuracy, or annotations. Abyssea – Tahrongi is one candidate for filling a gap. Carpenters' Landing illustrates what to preserve, with a dedicated NMs tab already listed. [Current catalog](../vanadiel_nexus/resources/world_map_data.json) · [Existing map review](../tools/world_map/zone_map_review.json)

### Proposed player experience

1. Double-click a zone and open the most useful verified map for that zone and floor. Prefer a clear HD map when it carries the needed landmarks and labels. Keep a good existing annotated map as the default when it gives players better information, and make the other useful image available as an alternate. Preserve floor tabs, source credits, and existing wiki/cache fallback where appropriate.
2. Cross-reference the Remapster images with the existing catalog by zone ID, floor, and variant before selecting defaults. Keep useful existing maps and track wrong images, gaps, and uncertain matches. Include the prior endgame findings for Sortie, Dynamis, and Abyssea when reviewing those areas. Remapster's Wiki images emphasize navigation and services, so check which ones actually show NM locations and other useful landmarks. [Prior live-test findings, LC-26 and LC-30](LIVE-CHECKS-2.3.0.md) · [Remapster map types](https://github.com/AkadenTK/remapster_maps#map-types)
3. For in-map search, let a player type a Notorious Monster (NM) name, jump to the right floor, and highlight the verified spawn or pop area. Store the searchable name, zone, floor, location or area, and source as data. An image label can help a player read the map, but search needs its own data. Show an area when the source only supports an area, and record gaps without inventing coordinates.
4. A first pilot could use the owner's local PNGs. The earlier plan keeps wiki map images out of the public app bundle. Any later choice to distribute Remapster images or third-party annotations should account for the relevant asset terms and credits. [Remapster repository license](https://github.com/AkadenTK/remapster_maps/blob/main/LICENSE)

### Nova's initial effort estimates

| Scope | Estimate |
|---|---:|
| Wire HD images into the existing viewer and verify an 8–12 zone pilot that covers a gap, a multi-floor zone, and a zone with a good annotated map | 4–8 hours |
| Cross-reference the full catalog, choose defaults, preserve useful existing maps, and verify zone and floor coverage | 25–45 additional hours |
| Implement in-map NM search and floor/area highlighting | 12–20 hours |
| Verify and enter straightforward NM data | 15–40 minutes per zone, with more time for complex zones |

Estimates are from the feasibility discussion. The suggested first slice is the pilot, which would show where the pack fills gaps and where the existing maps should stay primary. Re-estimate the catalog pass after checking a sample of complex floor and variant matches.
