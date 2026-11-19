# Stat families the general description reader reads

Code: `vanadiel_nexus/core/stat_lines.py` (rule `general.reader.v1` in `equipment_effects`). Plan: `docs/NEXT-APP-PLAN.md`
section 6, decision D2. Tests: `tests/core/test_stat_lines.py` (fictional descriptions, totals checked by hand).

## What it reads

| Family | Stat keys | Unit |
|---|---|---|
| Defense | `defense` (`DEF:N`) | points |
| Attributes | `hp`, `mp`, `str`, `dex`, `vit`, `agi`, `int`, `mnd`, `chr` | points |
| Offense | `accuracy`, `attack`, `ranged_accuracy`, `ranged_attack`, `magic_accuracy`, `mab` ("Magic Atk. Bonus"), `magic_damage` | points |
| Defense stats | `evasion`, `magic_evasion`, `mdb` ("Magic Def. Bonus") | points |
| Damage taken | `dt`, `pdt`, `mdt`, `breath_dt` | percentage points |
| Speed | `haste`, `fast_cast` | percentage points |
| Healing | `cure_potency`, `cure_received` | percentage points |
| Enmity | `enmity` | points |
| Regain | `refresh` (MP per tick), `regen` (HP per tick) | per 3-second tick |
| TP | `store_tp`, `dual_wield` | points |
| Multi-hit and crits | `double_attack`, `triple_attack`, `critical_rate`, `wsd` (Weapon skill damage) | percentage points |
| Casting | `conserve_mp`; `spell_interruption` ("Spell interruption rate down N%", stored as -N) | points / percentage points |
| Skills | `all_magic_skills`; `<weapon>_skill` (e.g. `sword_skill`); `<school>_magic_skill` (e.g. `enhancing_magic_skill`); `ninjutsu_skill`, `singing_skill`, instrument skills | points |

## Rules

- **One reader per span.** The hash-pinned rules in `equipment_effects` run first and claim their spans; this
  reader reads only what's left. Within it, the longest label wins (`Magic Damage taken` before `Damage taken`).
- **No borrowed labels.** A label must start a token: `Breath damage taken` is never read as `Damage taken`,
  `"Double Attack" damage` is never `Double Attack`.
- **Wrapped lines (I-32).** A line that ends mid-phrase (`and`, `or`, `of`, `to`, `the`, `with`, a comma...) or a
  next line that starts in lower case is joined into one line, unless the next line starts a block, starts with a
  trigger word, or holds a span another rule claimed. `"Double Attack"+N` and `"Triple Attack"+N` without a `%`
  read as percent (the game's Japanese text shows the %).
- **Recipients.** `Pet:`, `Avatar:`, `Wyvern:`, `Automaton:`, `Luopan:` start a block that carries to the next block.
- **Conditions.** `Latent effect:`, `Set:`, `Aftermath:`, `Unity Ranking:`, days, weather and content names start a
  conditional block; `while`, `when`, `vs.`, `during`, `against` in a line make that line and the rest of its block
  conditional. Conditional effects are listed separately and never added to totals.
- **Unknown, never zero.** Text nothing reads (prose, ranges like `+1～2`, unlisted stats, unknown `Something:`
  prefixes) is unknown. An unknown span makes every stat of its recipient unknown for that item; a stat absent from
  an item whose every line was read is a verified 0.
- **Not read (this cycle):** observed augment text, caps, damage simulation.
