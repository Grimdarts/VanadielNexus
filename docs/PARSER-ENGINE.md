# Combat parser engine

The Lua 5.1 module `nexus_overlay/parser.lua` accepts decoded Windower actions and accumulates combat totals. Addon 1.20.0 connects the engine to Windower and the desktop bridge.

## Feeding the engine

- `Parser.new({local_character_id, collector_character_id, clock, is_hostile})` creates a stopped engine when the two character IDs match and are present. Other instances are disabled. The clock returns monotonic elapsed seconds and `is_hostile(entity_id)` accepts known enemy entities. The addon registers and decodes parser actions only on the designated character.
- `parser:set_roster(entries)` replaces the current party and alliance roster. Each entry has a numeric entity `id`, a `kind` of `player`, `pet`, or `trust`, and an optional `name`. Pass `owner_id` for a companion whose player owner appears in the same roster. Include friendly companions with unknown owners to protect them from being treated as enemies. Those companions produce no credited totals until their owner is known. Refresh the roster as entities change and clear it at zone boundaries. Earlier totals are retained until reset.
- `parser:on_action(event)` accepts the decoded 0x028 structure returned by `windower.packets.parse_action`. It reads `actor_id`, `category`, `param` (resource ID for a WS or spell) and `targets`. Each target has an `id` and an `actions` array. An action uses `message`, `param`, `reaction`, `effect`, and the Windower `has_add_effect` / `add_effect_message` / `add_effect_param` and `has_spike_effect` / `spike_effect_message` / `spike_effect_param` fields. The caller can supply `action.mitigation = 'block'` or `'guard'` if it has reliable evidence for that hit. Feed each packet once.
- `start()` starts or resumes accumulation. `pause()` and `stop()` freeze accumulation and active time. A later `start()` continues the same totals. `reset()` clears totals and active time and keeps the current collection state. Actions are accepted only while running. The active clock includes idle time while running, so a caller that wants combat-only DPS must pause when leaving combat.

## Snapshot version 1

`parser:snapshot()` returns a detached plain Lua table with `version = 1`, `state` (`disabled`, `stopped`, `running`, or `paused`), `active_seconds`, and a `players` array sorted by player ID. Rows appear once a player has a recorded result or ability use. Use the roster for zero-activity members. The bridge represents the ordered collections as JSON arrays, including when empty.

| Player field | Value |
| --- | --- |
| `id`, `name` | Player entity ID and latest name observed while counting. Companion totals use the owner's row. |
| `total_damage`, `damage` | Total and mutually exclusive buckets `melee`, `ranged`, `weapon_skills`, `spells`, `abilities`, `skillchains`, and `magic_bursts`. All keys are present, including at zero. |
| `dps` | Total damage divided by the session's active seconds. Zero before time has elapsed. |
| `hits`, `misses`, `crits` | Primary outcomes reported by the action. Crits are a subset of hits. A landed result can deal zero damage. Additional effects and retaliation can contribute damage without adding primary hits. |
| `melee_rounds`, `melee_hits_per_round`, `melee_attempts_per_round` | One round per category 1 action packet with a recognized outgoing melee attempt. Each histogram is an array of `{strikes, rounds}` sorted by strike count. Attempts include misses and recognized avoided strikes. A fully missed round is a zero-hit bin. |
| `abilities.weapon_skills`, `abilities.spells` | Arrays sorted by resource `id`, with `count`, `total`, `average`, `min`, `max` per entry. Resolve the display name from the relevant resource table. |
| `defense` | `total_damage`, the same `damage` buckets, `hits`, `crits`, `evades`, `parries`, `blocks`, `guards`, `blocks_or_guards`, and `shadows_absorbed`. Shadows count images consumed. A mitigated hit that still deals damage contributes to both the hit and mitigation counts. |

Each WS or spell finish with a nonempty result counts once per packet, excluding known interruption and casting failure messages. A miss or utility cast contributes zero to the usage line. Multi-target damage is summed before updating the line's average and range. A magic burst contributes to the primary WS or spell's usage line and to the burst damage bucket. A skillchain is credited to the closing actor and has its own damage bucket. Known additional HP damage follows the parent category. Counter and retaliation damage use the melee bucket, spikes use abilities, and all three credit the actor that dealt the return damage.

## Packet and attribution limits

- Windower's melee reaction values 4 and 12 can indicate either shield block or guard. The engine records these in `blocks_or_guards` unless the action gives a clear shield block message or a verified mitigation hint. It cannot infer guard from job or equipment alone.
- The caller must supply current party and alliance membership, hostility, and verified pet or trust ownership. The action packet carries entity IDs and gives no ownership relationship. The owner must be resolved by the time the event arrives. There is no retroactive attribution or packet deduplication.
- The engine tallies recognized HP damage and drains. Healing, absorbed hits that restore HP, skillchain absorption, MP/TP drains, and unsupported outcomes do not become damage. DoT ticks, environmental damage, and other events delivered outside this decoded stream are outside its coverage. It cannot reconstruct individual WS strikes or ranged volleys when the game reports one aggregate damage result. Pet and trust moves in ability categories use the abilities bucket, with per-WS lines reserved for the weapon-skill resource namespace.

Packet IDs were checked against the installed Windower action-message resources and the counting behavior of Scoreboard 1.15 and Parse 1.64. The engine is an independent implementation. The Lua harness uses hand-built events in Windower's decoded packet shape.

## Collector and controls

- Save `parser_collector` as a character name or `auto`. Call `ctx.sync_small_addons()` after changing it. In Auto, the earliest currently online character seen by the bridge is selected. If that character uses an older addon, collection waits for a compatible collector. An explicitly named offline character also leaves collection unavailable. The app’s viewed character can change independently.
- On `//vn parse start`, the clock waits for a party action or a hostile hit on a party member. It freezes after about 10 seconds without qualifying activity or when the party disengages after being engaged. Time accrued before the idle threshold counts. A manual `//vn parse pause` stays paused until Start. `//vn parse reset` clears totals and samples and preserves the collection mode. Zoning auto-pauses a running parse and clears entity mappings. Changing collector or opening a new bridge session starts a new parse.
- The collector gets party and alliance members from Windower and resolves pets from their owner's pet index or the local pet target. A Trust is credited when its subgroup has one possible player owner or a Trust cast matches a newly present same-subgroup Trust by its resource party name. Unresolved companions remain friendly and contribute no credited damage. Confirm multi-player Trust summon timing on retail.
- `//vn parse report p|l|l2` sends one party or linkshell summary line on explicit request. Both app and game commands share the same 1.5-second cooldown. Requests on cooldown produce a local notice.

## App API and transport

- `ctx.bridge.parser_character` is the collector name or `None`. Subscribe to `ctx.bridge.parser_changed` and read `ctx.bridge.parser_store.latest` (a detached snapshot or `None`) and `.samples` (an ordered tuple of up to 1,800 `DpsSample` values). Each sample has `active_seconds`, `party_dps` and `player_dps`, a tuple of `(player_id, dps)` pairs. Samples measure damage gained per active second since the last sample. The snapshot's player `dps` is cumulative.
- `ctx.bridge.parser_command("start")`, `"pause"`, `"reset"` or `parser_command("report", "p" | "l" | "l2")` routes to the collector and returns whether the bridge dispatched the command. In-game posting still depends on channel membership and the cooldown.
- `vanadiel_nexus.core.parser_exports` provides `discord_text(snapshot)`, `ffxi_chat_line(snapshot)`, `csv_text(snapshot)` and `json_v1(snapshot)`. They return strings suitable for clipboard actions.
- After authentication, capability `state.parser_protocol = 1` enables a `|parser,<lowercase name>,<generation>` or `|parser,-,<generation>` suffix on `SMALL_ADDONS`. The addon removes the suffix before applying or saving its other settings. Commands use `PARSER_COMMAND|session_id|challenge|generation|action[|channel]`. The assignment generation changes when the collector changes so late commands and snapshots from an earlier assignment cannot apply.
- `PARSER_CHUNK` uses the inventory hex-fragment envelope, with separate parser ordering and assembly in the app. Reassembly gives `{"type":"PARSER_SNAPSHOT","session_id":"…","challenge":"…","update_seq":21,"generation":2,"snapshot":{…}}`. The nested snapshot adds `mode` (`stopped`, `running`, `auto_paused`, or `paused`) and integer `run_id` to the engine schema. Reset increments `run_id`. A running collector publishes changed data about every two seconds. Mode commands and zone transitions can publish immediately.
