# Stat families the general description reader reads

Code: `vanadiel_nexus/core/stat_lines.py` (rule `general.reader.v1` in `equipment_effects`). Plan: `docs/NEXT-APP-PLAN.md`
section 6, decision D2 (D6 amended 2026-11-22). Tests: `tests/core/test_stat_lines.py` (fictional descriptions, totals
checked by hand).

The owner, 2026-11-22 (I-32): the app should understand every stat line on a piece. Lines it still can't read are
listed for the owner to research, never guessed. That list is made from his inventory, so it stays out of the public
repo (`data/I-32-unread-lines-on-your-gear.md` next to the test build).

## What it reads

| Family | Stat keys | Unit |
|---|---|---|
| Defense | `defense` (`DEF:N`, and `DEF+N` as augments write it) | points |
| Attributes | `hp`, `mp`, `str`, `dex`, `vit`, `agi`, `int`, `mnd`, `chr`; `hp_percent`, `mp_percent` (`HP+7%`) | points / percentage points |
| Offense | `accuracy` (`Acc.`), `attack` (`Atk.`), `ranged_accuracy`, `ranged_attack`, `magic_accuracy` (`Magic Acc.`, `Mag. Acc.`), `mab` ("Magic Atk. Bonus"), `magic_damage`, `weapon_skill_accuracy`, `magic_accuracy_skill` | points |
| Defense stats | `evasion` (`Eva.`), `magic_evasion` (`Mag. Eva.`), `mdb` ("Magic Def. Bonus", `"M. Def. B."`), `shield_block` ("Chance of successful block") | points |
| Damage taken | `dt`, `pdt`, `mdt`, `breath_dt`, `pdt_ii`, `mdt_ii` | percentage points |
| Damage limits | `pdl` ("Physical damage limit"), `critical_hit_damage`, `magic_burst_damage`, `magic_burst_damage_ii`, `magic_critical_rate`, `enemy_critical_rate` | percentage points |
| Speed | `haste`, `fast_cast`, `movement_speed`; `<school or spell>_casting_time`, `<school or spell>_recast_delay` (e.g. `song_casting_time`, `elemental_magic_recast_delay`) | percentage points (recast: as written) |
| Healing | `cure_potency`, `cure_potency_ii`, `cure_received`, `cure_casting_time` | percentage points |
| Enmity | `enmity` | points |
| Regain | `refresh` (MP per tick), `regen` (HP per tick), `regain` (TP per tick) | per 3-second tick |
| TP | `store_tp`, `dual_wield`, `conserve_tp`, `tp_bonus`, `skillchain_bonus` | points |
| Multi-hit and crits | `double_attack`, `triple_attack`, `quadruple_attack`, `critical_rate`, `wsd` (Weapon skill damage), `counter`, `kick_attacks`, `zanshin`, `subtle_blow`, `subtle_blow_ii`, `inquartata` | percentage points (Subtle Blow, Kick Attacks, Zanshin: points) |
| Resistances | `resist_<status>` (`"Resist Silence"+15`), `resist_all_status` ("Resistance to all status ailments"), `<element>_resistance` (`Fire+15`), `all_elements_resistance` ("Resist all elements") | points |
| Ranged | `snapshot`, `rapid_shot` | points |
| Job traits | `treasure_hunter`, `enhancing_duration`, `blood_pact_delay`, `blood_pact_damage`, `perpetuation_cost`, `waltz_potency` | as written |
| Named traits and abilities | Any `"Name"+N`, `"Name" duration +N`, `"Name" potency +N%`, `"Name" received +N`, `"Name" recast delay -N`, `"Name" damage +N`: counted under the name (`"Reward"+15` is `reward`, `"Jig" duration +10%` is `jig_duration`). Other spellings of a listed stat fold into it (`"Quad Attack"` is `quadruple_attack`). | % when written with %, else points |
| Casting | `conserve_mp`; `spell_interruption` ("Spell interruption rate down N%", stored as -N) | points / percentage points |
| Skills | `all_magic_skills`; `<weapon>_skill` (e.g. `sword_skill`); `<school>_magic_skill` (e.g. `enhancing_magic_skill`); `geomancy_skill`, `handbell_skill`, `ninjutsu_skill`, `singing_skill`, instrument skills | points |

Rates the game sometimes writes without a `%` read as percent: Double/Triple/Quadruple Attack, Fast Cast, Counter,
Inquartata, Magic burst damage (the game's Japanese text shows the %).

## Understood, but not a counted stat

Listed once under **Not a counted stat** in Compare swaps; they never make a total unsure.

- Weapon `DMG:` and `Delay:` (shown on the weapon, not added across slots).
- `Additional effect: ...` (on hit) and `Enchantment: ...` (use) lines.
- A line that is only a quoted name (`"Final Heaven"`: a weapon skill or ability the item grants).
- `Enhances "Name" effect` when Name is an ability, not a counted stat (`Enhances "Counterstance" effect`).
- `Converts N HP to MP`, `Cannot Equip Handgear`, `This item cannot currently be equipped.`
- Crafting, fishing and experience/capacity point text (I-29).

## Rules

- **One reader per span.** The hash-pinned rules in `equipment_effects` run first and claim their spans; this
  reader reads only what's left. Within it, the longest label wins (`Magic Damage taken` before `Damage taken`);
  the named-trait and casting-time patterns run last.
- **No borrowed labels.** A label must start a token: `Breath damage taken` is never read as `Damage taken`,
  `"Double Attack" damage` is never `Double Attack` (it is `double_attack_damage`). `DEF:` is the exception: it is
  read after a word too (`Cannot Equip Handgear DEF:62`).
- **Wrapped lines (I-32).** A line that ends mid-phrase (`and`, `or`, `of`, `to`, `the`, `with`, a comma...) or a
  next line that starts in lower case is joined into one line, unless the next line starts a block, starts with a
  trigger word, or holds a span another rule claimed.
- **Recipients.** `Pet:`, `Avatar:`, `Wyvern:`, `Automaton:`, `Luopan:` start a block that carries to the next block.
- **Conditions.** `Latent effect:`, `Set:`, `Aftermath:`, `Unity Ranking:`, days, weather, content names, a job
  ability heading (`"Hasso": Haste+5%`, `Seigan:`), places (`In areas under own nation's control:`) and times
  (`Dusk to dawn:`) start a conditional block; `while`, `when`, `vs.`, `during`, `against` in a line make that line
  and the rest of its block conditional. Conditional effects are listed separately and never added to totals.
- **`DMG:+10` is not a heading.** A `Something:` prefix followed by a number is a value, never a block heading.
- **Headings in the middle of a line.** `DEF:18 Latent Effect:` and `"Refresh"+2 Sphere: "Refresh"+1` split at the
  heading (Latent effect, Enchantment, Dispense, Sphere, Set, Grimoire, Aftermath, Unity Ranking, Additional effect,
  Main hand, Sub hand, Right/Left ear or ring), so what follows is in its own block. Slot headings (`Right ear:`),
  mode headings (`Grimoire:`, `Sphere:`), avatar names (`Carbuncle:`) and `While ...:` are conditions;
  `Summoned Pet:` is a recipient.
- **A line about one stat.** A line with no number that names one counted stat (`Enhances "Fast Cast" effect`,
  `Adds "Refresh" effect`, `Decreases movement speed`) makes only that stat unsure.
- **Unknown, never zero.** Other text nothing reads (prose, ranges like `+1～2`, unknown `Something:` prefixes) is
  unknown. An unknown span can change any stat of its recipient for that item; a stat absent from an item whose
  every line was read is a verified 0.
- **Not read (this cycle):** caps, damage simulation.
