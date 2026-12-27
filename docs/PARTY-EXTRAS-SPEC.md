# Party bars and party extras

Party 1 can use Stacked, Wide Row, or the native TP numbers layout. The numbers layout also keeps the existing alliance TP
numbers. Job icons, buffs and casting each have their own switch and default to off.

| Setting | Values | Default |
|---|---|---|
| `party_bars_layout` | `stacked`, `wide`, `numbers` | `stacked` |
| `party_bars_style` | `glass`, `match`, `crystal`, `brass`, `rune`, `tactician`, `nobox` | `glass` |
| `party_bars_snap` | bool | on |
| `party_bars_casting` | bool | off |
| `party_bars_chat2` | Keep snapped buffs clear of Chat Window 2 | on |
| `party_bars_tp_symbol` | `auto`, `hex`, `diamond`, `gear`, `chevron`, `rune`, `bar` | `auto` |

| Setting | Values | Meaning |
|---|---|---|
| `party_job_icons` | bool, off | A job headpiece left of each name |
| `party_job_icon_set` | `artifact`, `relic`, `empyrean` (default) | Select the armour set |
| `party_job_icon_tile` | bool, on | Show a rounded box behind each headpiece |
| `party_job_icon_theme` | Any overlay theme, or `party` (default) | Follow the Party bars theme or select a specific theme |
| `party_buffs` | bool, off | A row of buff icons beside each member |
| `party_buffs_max` | 4 to 32, 12 | Most icons per member; the rest shows as `+3` |
| `party_buffs_side` | `left`, `right`, `auto` | Side of the name the row goes on; `auto` picks the one with room on screen |

- **Size.** Stacked and Wide use 16 UI px helmets at 100%, with an 8 px Stacked overhang. The native numbers layout keeps
  its previous sizing from the native name line. Free-standing panels scale from 70% to 150%. Names use the full string,
  and the panel adds width on the left to fit the widest measured name.
- **Jobs** use the NQ Head entry for each job and set in `resources/jse_armor.json`. The app reads 32×32 transparent headpieces
  from the player's own FFXI install into its local `data/item-icons` cache only while Job icons is enabled. Game art is absent from
  the repository and release. The drawn `nexus_overlay/art/jobs/<JOB>.png` covers a missing headpiece. If the drawing is also
  missing, the overlay can show the job's three letters.
- **Box** uses the selected theme's `edge` for the border. Its fill is `header` on light themes and `header` mixed 22% toward
  `text` on dark themes, rounding each channel to the nearest integer.
- **Preview** calls `vanadiel_nexus.core.party_extras.headpiece_path(job, icon_set)` only while Job icons is on. It returns a
  `pathlib.Path` to a transparent PNG or `None` for the drawn fallback. Use the current name-line height and smooth pixmap scaling.
- **Snapped placement.** The right and bottom edges are 15 UI px from the screen edge. The top is `ui_h - 52 - 20*(N-1)`
  for a party of N members. Chrome starts with 11 px followed by 20 px rows and 6 px bottom padding. The panel is opaque
  and click-through. The 16 px arrow lane stays beside the panel even with job icons off. No Box is always free-standing.
- **Party theme.** Glass and No Box use the Party bars theme, with the shared overlay theme as the fallback for `global`.
  Match, Crystal, Brass, Rune and Tactician use their own palettes. Numbers keeps its existing theme behavior.
- **Pet plate.** When snapped with a pet out, an opaque extension covers the exposed part of the native pet bar.
  Its measured rectangle starts at `ui_w - 240` and spans `ui_h - 39` through `ui_h - 25` inclusive. Wide Row already
  covers that area. The arrows, casting pill and buff positions are independent of the plate.
- **Buffs.** The game sends buffs for Party 1 players. Your own come from player data. Snapped panels put debuffs nearest
  the arrow lane or casting pill, with a crimson rim, then buffs and the overflow count. Chat Window 2 sets the left
  boundary at `ui_w - 324`. Turning that setting off uses the screen edge. Free-standing panels use the selected side
  when idle and put the buffs beyond the casting pill while a cast is active.
- **Casting.** Party 1 spells, job abilities and weapon skills, including Trusts' own weapon skills, share the action
  decode with the other overlays and parser.
  When casting alone needs a packet, the raw actor ID is checked first. The spell pill clears on completion, interruption,
  zone changes, party departure or timeout. Its progress underline updates at most ten times per second. Job abilities
  and weapon skills show for 2.5 seconds. Casting can sit over Chat Window 2 and clips at the screen edge. The numbers
  layout keeps its existing presentation.
- **Drawing.** Panel, headpieces and arrows are drawn in order on the same layer, followed by casting and buffs. The
  unchanged-frame check includes roster, vitals, targets, casts, buffs, pet presence, appearance and placement.
  The app resolves each selected headpiece set once per process and extracts each PNG once for the persistent cache.
- **Party extras protocol.** The app sends `PARTY_EXTRAS` to an addon reporting `party_extras_protocol: 1`. The four values remain
  `jobs|buffs|max|side`. When the addon also reports `party_headpieces_protocol: 1`, append
  `set|tile|theme|cache-directory|JOB:item-id,...`. A missing directory or list is represented by `-`.
- **Party bars protocol.** Addons reporting `party_bars_protocol: 1` receive
  `PARTY_BARS|session|challenge|layout|style|snap|casting|chat2|tp_symbol`. Enablement still comes from
  `SMALL_ADDONS`, including per-character overrides. Its legacy look is always `game`, `deck` or `stacked`.
  An older app's `game` maps to Numbers, `deck` to free-standing Stacked and `stacked` to free-standing Wide.
  The addon keeps the last valid `PARTY_BARS` message in `data/party-bars.txt` and loads it even before the app connects.
  A new bridge session clears the active casts and uses the saved look until it receives an update. Without a saved
  `PARTY_BARS` message the addon uses the legacy mapping. The newer app uses the same fallback for a saved legacy look.
  The bridge and preview share
  `vanadiel_nexus.core.small_addons.party_bars_settings(settings)`, which resolves the actual TP symbol without rewriting
  the saved choices.
