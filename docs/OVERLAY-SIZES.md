# Overlay size units

Each overlay has a 60–350% slider. At 100% it uses the approved chat-text reference size for that overlay. The file
`vanadiel_nexus/core/overlay_sizes.py` owns the conversion factors. The app saves `overlay_size_<kind>` and an
`overlay_size_units` marker, and the addon and GearSwap receive percentages in their existing drawing units.

| Kind | Drawing percentage at slider 100% |
|---|---:|
| `target` | 70 |
| `skillchain` | 65 |
| `info` | 70 |
| `player` | 70 |
| `party` | 100 |
| `parser` | 90 |
| `stats` | 85 |
| `bags` | 85 |
| `loot` | 85 |
| `panel` | 90 |
| `g13` | 90 |

The app reads old size settings during the one-time conversion and keeps the original values for older app
versions. New settings start at 100% per overlay. The legacy Skillchain size was the product of two settings and
could be fractional. The new slider and drawing wire use whole percentages, so conversion can round that result.
Party panels replaced by the redesign use its 100% baseline. The old native numbers size is preserved by the
conversion up to its existing 100% cap.

An addon advertising `overlay_sizes_protocol: 2` receives
`overlaysizes,<info>,<player>,<party>,<target>,<skillchain>` at the end of `SMALL_ADDONS`. Those five sizes are
independent. The addon loads the last valid line from `data/overlay-sizes.txt` at startup. The parser board,
stats, bags, job status panel and G13 keep their existing size fields in the existing messages.

The compatibility `OVERLAY_LOOK` keeps its original fields and limits. The shared field carries the Target
size clamped to 80–150%, and the Skillchain field carries an approximation of its ratio to that shared
value, clamped to 50–150%. A protocol 1 addon receives the three-number `overlaysizes` suffix with values in
70–150%. The parser board, stats, bags, job status panel and G13 also stay within 70–150% on older addons.

With an older app, the addon still accepts the three-number suffix and applies the old Skillchain product.
The app at `d014ed3` sends the three-number suffix only to an addon advertising exactly protocol 1. Paired
with protocol 2, that app therefore falls back to the shared wire size for Info, Player and Party during the
connection. The protocol number leaves no way to request those three separate values from that app unchanged.

Snapped Party panels stay at scale 1. The Numbers layout stays capped at scale 1. GearSwap's own G13 panel
size, 7–14, still multiplies the drawing scale. An overlay larger than the viewport keeps a reachable origin
in the game and in Layout. Its drawing size stays at the selected scale, so the viewport can crop the far edge.
