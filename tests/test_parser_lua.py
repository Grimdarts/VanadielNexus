"""Exercise the parser with decoded Windower actions in Lua 5.1."""
import json
from pathlib import Path

import pytest

from vanadiel_nexus.core import parser_exports


PARSER = Path(__file__).resolve().parents[1] / "vanadiel_nexus/resources/nexus_overlay/parser.lua"


@pytest.fixture
def lua():
    lupa = pytest.importorskip("lupa.lua51")
    runtime = lupa.LuaRuntime(unpack_returned_tuples=True)
    runtime.globals().Parser = runtime.execute(PARSER.read_text(encoding="utf-8"))
    runtime.execute("""
        now = 10
        parser = Parser.new({
            local_character_id=100, collector_character_id=100,
            clock=function() return now end,
            is_hostile=function(id) return id >= 900 end,
        })
        parser:set_roster({
            {id=100, kind='player', name='Aster'},
            {id=101, kind='player', name='Birch'},
            {id=102, kind='player', name='Cedar'},
            {id=103, kind='pet', owner_id=101},
            {id=104, kind='trust', owner_id=100},
            {id=105, kind='trust'},
        })
        local function target(id, ...)
            return {id=id, actions={...}}
        end
        function action(message, param, extra)
            local row = extra or {}
            row.message, row.param = message, param
            return row
        end
        function send(actor, category, id, ...)
            parser:on_action({actor_id=actor, category=category, param=id, targets={...}})
        end
        hit_target = target
        function attack(actor, category, id, ...)
            send(actor, category, id, target(900, ...))
        end
        function read(id)
            for _, player in ipairs(parser:snapshot().players) do
                if player.id == id then return player end
            end
        end
        assert(parser:start())
    """)
    return runtime


def test_damage_rounds_and_companion_attribution(lua):
    lua.execute("""
        attack(100, 1, 0, action(1, 100, {animation=0}), action(67, 180, {animation=1}),
            action(63, 999, {animation=2}))
        attack(104, 1, 0, action(15, 0))
        attack(100, 2, 0, action(352, 70), action(353, 90), action(354, 999))
        attack(101, 2, 0, action(157, 300))
        attack(103, 13, 0, action(110, 120))
        attack(102, 14, 0, action(802, 130))
        attack(105, 1, 0, action(1, 999))  -- unknown trust owner
        attack(700, 1, 0, action(1, 999))  -- outside player
        send(100, 1, 0, hit_target(101, action(1, 999)), hit_target(700, action(1, 999)))
        local a, b, c = read(100), read(101), read(102)
        assert(a.total_damage == 440 and a.damage.melee == 280 and a.damage.ranged == 160)
        assert(a.hits == 4 and a.misses == 3 and a.crits == 2)
        assert(a.melee_rounds == 2 and a.melee_hits_per_round[1].strikes == 0)
        assert(a.melee_hits_per_round[1].rounds == 1 and a.melee_hits_per_round[2].strikes == 2)
        assert(a.melee_attempts_per_round[1].strikes == 1 and a.melee_attempts_per_round[2].strikes == 3)
        assert(b.total_damage == 420 and b.damage.ranged == 300 and b.damage.abilities == 120)
        assert(c.damage.abilities == 130 and not read(104) and not read(105))
    """)


def test_ability_lines_count_uses_and_split_skillchain_and_burst_damage(lua):
    lua.execute("""
        send(100, 3, 42,
            hit_target(900, action(185, 400, {has_add_effect=true, add_effect_message=288, add_effect_param=250})),
            hit_target(901, action(264, 200)))
        attack(100, 3, 42, action(188, 999))
        attack(100, 3, 42, action(747, 900, {has_add_effect=true, add_effect_message=385, add_effect_param=999}))
        attack(100, 3, 43, action(187, 100))
        send(100, 4, 144, hit_target(900, action(2, 60)), hit_target(901, action(265, 140)))
        attack(100, 4, 144, action(274, 100))
        attack(100, 4, 144, action(16, 900))
        send(100, 4, 1, hit_target(101, action(7, 500)))  -- completed Cure
        attack(100, 4, 2, action(228, 50))  -- completed Aspir, MP only
        attack(100, 4, 3, action(275, 100)) -- burst also drains MP only
        attack(100, 8, 144, action(2, 999))  -- cast start
        local a = read(100)
        assert(a.damage.weapon_skills == 700 and a.damage.spells == 60)
        assert(a.damage.skillchains == 250 and a.damage.magic_bursts == 1140)
        assert(a.total_damage == 2150)
        local ws = a.abilities.weapon_skills[1]
        assert(ws.id == 42 and ws.count == 3 and ws.total == 1500)
        assert(ws.average == 500 and ws.min == 0 and ws.max == 900)
        assert(a.abilities.weapon_skills[2].id == 43)
        local spells = a.abilities.spells
        assert(#spells == 4 and spells[1].id == 1 and spells[1].total == 0)
        assert(spells[2].total == 0 and spells[3].total == 0)
        local fire = spells[4]
        assert(fire.id == 144 and fire.count == 2 and fire.total == 300)
        assert(fire.average == 150 and fire.min == 100 and fire.max == 200)
    """)


def test_defense_reactions_shadows_and_reverse_damage(lua):
    lua.execute("""
        send(900, 1, 0, hit_target(100, action(67, 50), action(15, 999),
            action(70, 999), action(15, 999, {reaction=11}), action(69, 999),
            action(1, 10, {reaction=12}), action(1, 7, {reaction=12, mitigation='guard'}),
            action(1, 5, {reaction=12, mitigation='block'}), action(31, 3),
            action(1, 8, {has_spike_effect=true, spike_effect_message=44, spike_effect_param=6})))
        send(901, 4, 144, hit_target(104, action(252, 75), action(31, 2)))
        attack(100, 1, 0, action(14, 1))
        attack(100, 1, 0, action(1, 15, {has_add_effect=true, add_effect_message=163, add_effect_param=5,
            has_spike_effect=true, spike_effect_message=536, spike_effect_param=9}))
        local a = read(100)
        local d = a.defense
        assert(d.total_damage == 164 and d.damage.melee == 89 and d.damage.magic_bursts == 75)
        assert(d.hits == 6 and d.crits == 1 and d.evades == 1 and d.parries == 2)
        assert(d.blocks == 2 and d.guards == 1 and d.blocks_or_guards == 1 and d.shadows_absorbed == 6)
        assert(a.damage.abilities == 6 and a.damage.melee == 20 and a.hits == 1 and a.misses == 1)
        attack(100, 1, 0, action(373, 50))  -- landed but absorbed
        send(900, 2, 0, hit_target(100, action(382, 400)))
        a = read(100)
        assert(a.total_damage == 26 and a.defense.total_damage == 164)
        assert(a.hits == 2 and a.defense.hits == 7)
    """)


def test_lifecycle_uses_only_running_time_and_snapshots_are_detached(lua):
    lua.execute("""
        now = 12
        attack(100, 1, 0, action(1, 100))
        assert(not parser:start() and parser:pause())
        now = 50
        attack(100, 1, 0, action(1, 999))
        local paused = parser:snapshot()
        assert(paused.state == 'paused' and paused.active_seconds == 2 and paused.players[1].dps == 50)
        paused.players[1].damage.melee = 0
        assert(read(100).damage.melee == 100 and parser:start())
        now = 53
        attack(100, 1, 0, action(1, 150))
        assert(parser:stop())
        now = 70
        attack(100, 1, 0, action(1, 999))
        local stopped = parser:snapshot()
        assert(stopped.state == 'stopped' and stopped.active_seconds == 5 and read(100).dps == 50)
        assert(parser:start())
        now = 71
        assert(parser:reset())
        assert(parser:snapshot().state == 'running' and not read(100))
        attack(100, 1, 0, action(1, 20))
        assert(read(100).dps == 0)
        now = 72
        assert(read(100).dps == 20 and parser:pause() and parser:stop())
        assert(parser:snapshot().active_seconds == 1)
        assert(parser:reset() and parser:snapshot().state == 'stopped')
        assert(parser:snapshot().active_seconds == 0 and #parser:snapshot().players == 0)
    """)


def test_roster_replacement_and_noncollector_short_circuit(lua):
    lua.execute("""
        attack(103, 1, 0, action(1, 20))
        parser:set_roster({{id=100, kind='player', name='Aster'}, {id=103, kind='pet', owner_id=100}})
        attack(103, 1, 0, action(1, 15))
        attack(101, 1, 0, action(1, 999))
        assert(read(100).total_damage == 15 and read(101).total_damage == 20)
        local function forbidden() error('inactive collector made a game lookup') end
        for _, options in ipairs({
            {local_character_id=101, collector_character_id=100, clock=forbidden, is_hostile=forbidden},
            {clock=forbidden, is_hostile=forbidden},
        }) do
            local disabled = Parser.new(options)
            assert(not disabled:start() and not disabled:reset())
            disabled:set_roster(nil)
            disabled:on_action(nil)
            assert(disabled:snapshot().state == 'disabled' and #disabled:snapshot().players == 0)
        end
    """)


@pytest.fixture
def collector(lua):
    lua.execute("""
        now = 0
        party = {
            p0={name='Aster', mob={id=100, name='Aster'}},
            p1={name='Birch', mob={id=101, name='Birch'}},
            p2={name='Cedar', mob={id=102, name='Cedar'}},
        }
        local_player = party.p0.mob
        collector = Parser.collector({
            player_id=100, clock=function() return now end,
            resources={spells={}}, escape=function(s) return s end,
            send=function(s) payload=s; return true end,
            report=function(channel, line) report_channel, report_line=channel,line end,
            ffxi={
                get_party=function() return party end,
                get_player=function() return local_player end,
                get_mob_by_id=function(id) return id == 900 and {spawn_type=16} end,
                get_mob_by_target=function() end,
                get_mob_by_index=function() end,
            },
        })
        function strike(id, damage)
            collector:action({actor_id=id, category=1,
                targets={{id=900, actions={{message=1, param=damage}}}}})
        end
    """)
    return lua


def test_party_report_matches_published_clock_and_python_exports(collector):
    collector.execute("""
        assert(collector:command('start'))
        strike(101, 1000000)
        strike(100, 945130)
        collector.deadline = 860
        now = 850.45
        collector:publish()
        assert(collector:command('report', 'p') and report_channel == 'p')
    """)
    snapshot = json.loads(collector.globals().payload)
    expected = "Nexus parse | 1.95M damage | 2,287/s | 14:10"
    assert snapshot["active_seconds"] == 850.45
    assert parser_exports.discord_text(snapshot).splitlines()[0] == expected
    assert collector.globals().report_line == parser_exports.ffxi_chat_line(snapshot) == (
        expected + " | Top: Birch, Aster"
    )


def test_report_keeps_whole_ranked_names_within_chat_limit(collector):
    collector.execute("""
        local names = {'Asterlongname', 'Birchlongname', 'Cedarlongname', 'Dogwoodlongname',
            'Elmlongname', 'Firl ongname', 'Ginkgolongname', 'Hazellongname'}
        for i, name in ipairs(names) do
            party['a1' .. i] = {name=name, mob={id=200+i, name=name}}
        end
        collector:command('start')
        for i, name in ipairs(names) do strike(200+i, 1000-i) end
        now = 3
        collector:publish()
        collector:command('report', 'p')
    """)
    line = parser_exports.ffxi_chat_line(json.loads(collector.globals().payload))
    assert line == collector.globals().report_line and len(line) <= 120
    assert line.split(" | Top: ")[1].split(", ") == [
        "Asterlongname", "Birchlongname", "Cedarlongname", "Dogwoodlongname",
    ]


def test_reset_and_next_fight_show_unchanged_roster_without_waiting_for_actions(collector):
    collector.execute("""
        collector:command('start')
        strike(101, 20)
        local rows = collector.engine:snapshot().players
        assert(#rows == 3 and rows[1].id == 100 and rows[1].total_damage == 0)
        now = 11
        collector:tick()
        assert(collector.mode == 'auto_paused')
        party.p0, local_player, party.p2.mob = nil, nil, nil
        assert(collector:command('reset'))
        rows = collector.engine:snapshot().players
        assert(#rows == 3 and rows[1].id == 100 and rows[2].total_damage == 0 and rows[3].id == 102)
        assert(rows[3].total_damage == 0)
        strike(101, 15)
        rows = collector.engine:snapshot().players
        assert(#rows == 3 and rows[1].total_damage == 0 and rows[2].total_damage == 15)
        party.p2 = nil
        collector:roster(now)
        assert(#collector.engine:snapshot().players == 2)
    """)
