# Stats overlay and bag readout (S76, S77) and parser board size (S71)

Decided 2026-12-23 (decision CLAUDE-20261223-01). For update 2.12. This file is the contract between the game side and
the screen side. If it has to change, say so in the return file; don't change it quietly.

## What the owner picked

- **A complete stat readout**, including estimated total haste and Dual Wield needed from spells, songs, rolls and
  Geomancy, marked `~`.
- Real numbers from the game's `/checkparam`, about 2 s after gear or buffs change, at most once every 5 s, reply hidden
  from chat, and only while a stat that needs it is shown.
- **Fully adjustable layout:** choose how many columns and rows, and which cell each stat sits in. Empty cells allowed.
- Similar stats share a color, and the player can change each group's color.
- Several display styles.
- A sensible short list per job at first; every stat has its own switch.
- **Bag readout:** every bag on at first, each can be turned off. The player sets the free-slot count where green turns
  orange and where orange turns red. Gil too. Font and size settings.
- Both overlays are off at first and on/off per character, like the Job Status Panel.
- Light: several game clients run at once. An overlay that is off creates no objects, reads nothing and sends nothing.

## Where each number comes from

| Source tag | Stats |
|---|---|
| `game` | Attack and defense (packet 0x061); accuracy and attack for main, off hand and ranged, evasion, defense (`/checkparam` replies, action messages 712-715) |
| `gear` | Everything else, added up from worn items, augments and set bonuses |
| `est` | Total haste, Dual Wield needed, TP per hit, hits to 1000 TP: gear + job traits + buffs. Shown with `~` |

Rules:
- Never show a guess as a fact. A stat that can't be read is `nil` (drawn as `--`), never 0.
- Haste has separate stats: `haste_gear` (cap 25%), `haste_magic` (cap 43.75%), `haste_ja` (cap 25%), `haste_total` (cap 80%).
- A buff whose strength Nexus didn't see (for example it was up before loading) uses the documented base value and sets
  the snapshot's `partial` flag. The view shows that the estimate may be off.
- Only the player's own Nexus settings and data the client already receives are used. No new packets are injected; the
  only thing sent is the game's own `/checkparam <me>` command.
- If the player types `/checkparam` themselves, or an addon does, the reply still shows.
- **GearInfo has no license: don't copy its code or its data tables.** Write the math and tables from published game data
  (BG-wiki), with the source noted. CheckParam is BSD: don't copy it either.

## Stat ids (fixed)

| Group id | Label | Stats |
|---|---|---|
| `offense` | Offense | `acc_main` `acc_sub` `acc_ranged` `att_main` `att_sub` `att_ranged` `double_attack` `triple_attack` `quad_attack` `crit_rate` `crit_damage` `ws_damage` `subtle_blow` |
| `tempo` | Haste and TP | `haste_total` `haste_gear` `haste_magic` `haste_ja` `dual_wield` `dw_needed` `martial_arts` `store_tp` `tp_per_hit` `hits_to_ws` `snapshot` `rapid_shot` |
| `defense` | Defense | `defense` `evasion` `magic_evasion` `dt` `pdt` `mdt` `bdt` `enmity` |
| `magic` | Magic | `magic_accuracy` `magic_attack` `magic_damage` `magic_burst` `fast_cast` `quick_cast` `cure_potency` `spell_interruption` |
| `upkeep` | Recovery | `regen` `refresh` |
| `pet` | Pet | `pet_acc` `pet_att` `pet_haste` `pet_dt` `pet_regen` |

`dt` is the general damage taken total; `pdt`/`mdt`/`bdt` include it and show their real cap.

## Screen-side interface (game side calls it, screen side builds it)

`nexus_overlay/stats_view.lua` and `nexus_overlay/bag_view.lua`, same shape as `parser_board.lua`:
`View.new({root, pieces, themes, materials, clock})`, `:update(snapshot, opts)` (returns true when it redrew; must do
nothing when snapshot values and opts are unchanged), `:set_position(x,y)`, `:get_position()`, `:bounds()`,
`:layout_bounds(opts)`, `:hide()`, `:destroy()`, `.visible`. No `windower` calls inside a view.

Stats snapshot:
`{job='NIN', sub='WAR', partial=false, stats={haste_total={value=68, cap=80, source='est', capped=false}, ...}}`
Only enabled stats are filled in. Percent stats carry plain numbers.

Stats opts: `{style, columns, rows, cells={{id='acc_main', col=1, row=1}, ...}, colors={offense={r,g,b}, ...},
cap_color={r,g,b}, labels='short'|'full', theme, global_theme, font, scale (70-150), see_through, box, force}`

Bag snapshot: `{gil=1234567, bags={{id='inventory', label='Inventory', used=62, max=80}, ...}}`, enabled bags the
character owns only.

Bag opts: `{layout='row'|'column', show='both'|'used'|'free', orange=10, red=0, gil=true, theme, global_theme, font,
scale, see_through, box, force}`. Color goes by free slots: green above `orange`, orange at or under it, red at or
under `red`.

Styles for stats: `plain` (text only), `pills`, `cards`, `bars` (a thin bar toward the cap where there is one),
`strip` (one dense line per row). Default `plain`, box off.

## App settings (game side reads and checks them, screen side writes them)

| Key | Meaning |
|---|---|
| `stats_overlay`, `bag_overlay` | On/off. Per character through `nexus.stats_overlay` and `nexus.bag_overlay` |
| `stats_style` `stats_labels` `stats_theme` `stats_font` `stats_size` `stats_see_through` `stats_box` | Look |
| `stats_columns` (1-8), `stats_rows` (1-20) | Grid |
| `stats_layouts` | `{"NIN": [["acc_main",1,1], ...]}`; a job without an entry uses its built-in default; `"*"` = one layout for all jobs |
| `stats_group_colors`, `stats_cap_color` | `"#rrggbb"`; not set = the default that suits the theme (`GROUP_COLORS` / `GROUP_COLORS_LIGHT`), sent as `-` |
| `bag_layout` `bag_show` `bag_hidden` (list of bag ids) `bag_gil` `bag_orange` `bag_red` `bag_theme` `bag_font` `bag_size` `bag_see_through` `bag_box` | Bag readout |
| `parser_board_scale` | 70-150, beside Small / Medium / Detailed. Not set = the shared overlay size. The view gets `opts.scale` as 0.70-1.50 |

`core/stats_overlay.py` (game side) offers: `GROUPS`, `STATS` (id, group, short and full label, unit, cap, source),
`default_layout(job)`, `read(settings, job)`, `wire_lines(settings, themes)`. `core/bag_overlay.py` offers `BAGS`,
`read(settings)`, `wire_line(settings, themes)`. The screen side takes labels, caps, groups and defaults from there and
never keeps its own copy.

## Saved players' buff gear (S81)

Another player's equipment can't be read, so the player types in what they know once and the app keeps it.

`buff_casters` = `{"<character name>": {...}}`, matched without regard to case. Every field is optional:

| Field | Value | Used for |
|---|---|---|
| `geomancy` | total Geomancy+ from gear, whole number (Idris 10, Dunna 5) | Geo-/Indi-Haste and Slow |
| `song` | total March/All Songs+ from gear, whole number | Marches |
| `roll` | Phantom Roll+ from gear, whole number | Samurai and Blitzer's Roll |
| `haste` | `{"geo": percent, "victory": percent, "advancing": percent, "honor": percent}` | an exact strength, used instead of the calculation |

- A value applies only to a buff known to come from that player. A caster who isn't saved keeps today's estimate.
- With the strength saved, the buff no longer sets `partial`. It stays marked `~`.
- Names stay in the player's own settings. Never put a real one in the repo, a log or a test.

### Core and addon integration

- Import `vanadiel_nexus.core.buff_casters`. `read(settings)` returns the cleaned mapping with lowercase keys.
  `clean_entry(entry)` validates a single row. `gear_choices(field)` returns `(label, bonus)` pairs for
  `geomancy`, `song` or `roll`. Zero is a valid saved value. Use the highest single Geomancy+ or Phantom
  Roll+ item. For March, add up the March+ and All Songs+ actually worn to cast that song.
- `strengths(entry, roll_total=None)` gives percent for `geo`, `slow`, `victory`, `advancing`, `honor` and
  `blitzer`, and Store TP for `samurai`. The haste preview is before caps, and Slow is shown as a positive
  delay increase. Roll previews show the gear contribution alone until given a dice total from 1 to 11.
  Preview and runtime numbers have a parity test. Save a fresh mapping with `settings.set("buff_casters", rows)`.
- An addon that advertises `buff_casters_protocol: 1` receives
  `BUFF_CASTERS|session|challenge|revision|part|count|rows` on its existing local port. A new revision
  supersedes the old one on its first valid part and applies after it is complete. `-` clears the list.
  Repeated and out-of-order parts are safe. The bridge retries on heartbeats. A session with an empty list
  from the start receives no caster datagrams. The addon does not send party names back to the app.

### Strength and attribution limits

- Geo-/Indi-Haste uses the 900-skill estimate. The baseline is 306/1024, Dunna is 362/1024, and Idris
  is 417/1024 before the haste cap. Only the strongest equipped Geomancy+ piece counts. Entrusted Indi
  spells use the skill baseline where the cast is seen. A deliberately entered exact percentage overrides
  that baseline, just as it overrides the ordinary gear estimate. [Square Enix's Geomancy values](https://forum.square-enix.com/ffxi/threads/threads/threads/45458-Where-is-Indi-Regain-Geo-Regain?goto=nextnewest) · [Player measurements](https://www.ffxiah.com/forum/topic/52145/finally-releasing-this-addon-gearinfo/6/) · [Entrust testing](https://www.ffxiah.com/forum/topic/47860/macros-and-indigeo-utilization-question/)
- Party and alliance casts can be observed away from the player. A recent cast and the local aura icon
  can identify the source. There is a short association window because the aura icon does not name
  its caster. Seeing overlapping auras, missing roster jobs, or seeing multiple possible casters keeps
  the usual estimate. A lone eligible party caster can supply the estimate for a missed cast. Unseen
  Entrust can still be ambiguous when the client's Colure Active data is missing. Once a buff expires,
  its attribution expires with it. The normal zoning grace period preserves attribution for surviving buffs.
- The preview includes full-skill Slow. The player stats overlay adjusts a local Geo-Slow only when
  the client identifies a saved caster through a successful direct hit. An allied Slow aura usually
  affects enemies, and an unidentified Slow on the player keeps the baseline. [Square Enix's Slow values](https://forum.square-enix.com/ffxi/threads/48432-Effect-Values-of-Indicolure-Enfeebling-Spells)
- March+ adds 10% of base per point, floored to game units. Honor March uses a maximum of +4 because
  it requires Marsyas. Enter a per-song exact haste value if the saved March bonus is different for a
  particular song. An unseen song or a roll with an unknown dice total can still show partial.
  Phantom Roll+ adds 4 Store TP per point for Samurai and 1% delay reduction per point for Blitzer.
  The strongest roll item counts. The existing roll table is an estimate. [March mechanics and gear](https://wiki.ffo.jp/html/2151.html) · [Roll tests](https://github.com/Windower/Lua/blob/master/addons/rolltracker/rolltracker.lua#L164) · [Phantom Roll gear](https://www.ffxiah.com/forum/topic/52018/luck-of-the-draw-a-corsairs-guide-new/93/)
- The overlay can account for the local caster's Soul Voice on a seen March and visible local Bolster
  on a known aura. Other players' Soul Voice and Bolster, Marcato, Blaze of Glory, Ecliptic Attrition,
  Crooked Cards, roll job bonuses and varying skill remain outside the gear model. A saved value can
  remove that buff's partial flag, while other effects may still make the overall overlay partial.
