from pathlib import Path
from string import ascii_lowercase

import pytest

from tests.test_bridge_multibox import bridge, clock, join, update
from vanadiel_nexus.core import buff_casters


@pytest.fixture
def lua():
    runtime = pytest.importorskip("lupa.lua51").LuaRuntime(unpack_returned_tuples=True)
    root = Path("vanadiel_nexus/resources/nexus_overlay")
    for name, path in (("Data", "buff_estimate_data"), ("Estimates", "buff_estimates"), ("Wire", "buff_caster_wire")):
        runtime.globals()[name] = runtime.execute((root / f"{path}.lua").read_text(encoding="utf-8"))
    return runtime


def test_clean_settings_and_preview():
    settings = {"buff_casters": {
        "  Zephora  ": {"geomancy": 10, "song": True, "roll": -1, "haste": {"geo": 39.125, "slow": 1}},
        "nexora": {"geomancy": 20, "song": 1.5, "roll": "8", "haste": {"geo": float("nan")}},
        "novelle": {"haste": {"geo": float("inf"), "honor": 101, "advancing": -1}},
        "y" * 3000: {"geomancy": 10}, "Ca|ster": {"geomancy": 10}, "Câster": {"geomancy": 10},
        "Kyrella": {"geomancy": 0, "haste": {"geo": 0}},
    }}
    assert buff_casters.read(settings) == {
        "zephora": {"geomancy": 10, "haste": {"geo": 39.125}},
        "kyrella": {"geomancy": 0, "haste": {"geo": 0}},
    }
    assert dict(buff_casters.gear_choices("geomancy"))["Idris"] == 10
    assert dict(buff_casters.gear_choices("geomancy"))["Dunna"] == 5
    assert buff_casters.strengths({"geomancy": 5})["geo"] == 36200 / 1024
    assert buff_casters.strengths({"roll": 7}) == {"samurai": 28, "blitzer": 7}
    assert buff_casters.strengths({"roll": 7}, roll_total=11) == {"samurai": 68, "blitzer": 19}


def test_bridge_negotiation_sixty_casters_and_removal(bridge, lua):
    old = join(bridge, "old", "Fennora", 51001)
    new = join(bridge, "new", "Javora", 51002)
    bridge._handle_payload(update("new", 3, "Javora", 51002, new, buff_casters_protocol=1))
    assert not any(message.startswith("BUFF_CASTERS|") for message, _ in bridge.out)
    names = ["fictionalslot" + a + b for a in "abc" for b in ascii_lowercase[:20]]
    settings = {"buff_casters": {name: {"geomancy": 10, "song": 7, "roll": 8, "haste": {
        key: 32.1234567890123 for key in ("geo", "victory", "advancing", "honor")
    }} for name in names}}
    bridge._addon_settings = settings
    bridge.out.clear()
    bridge._apply_addon_characters()
    messages = bridge.out[:]
    assert len(messages) > 1
    receiver = lua.eval("Wire.new()")

    def deliver(message):
        command, session, challenge, *parts = message.split("|")
        assert (command, session, challenge) == ("BUFF_CASTERS", "new", new)
        return receiver.receive(receiver, *parts)

    for message, port in reversed(messages):
        assert port == 51002 and len(message.encode("utf-8")) <= 1300
        result = deliver(message)
    changed, roster = result
    assert changed and set(roster) == set(names)
    assert roster[names[0]].honor == 32.1234567890123
    assert deliver(messages[0][0]) is None

    bridge.out.clear()
    settings["buff_casters"] = {names[1]: {"geomancy": 5}}
    bridge._apply_addon_characters()
    changed, roster = deliver(bridge.out.pop()[0])
    assert changed and set(roster) == {names[1]} and roster[names[1]].geomancy == 5
    assert deliver(messages[0][0]) is None

    settings.pop("buff_casters")
    bridge._apply_addon_characters()
    assert deliver(bridge.out.pop()[0]) == (True, None)
    bridge._handle_payload(dict(type="HEARTBEAT", session_id="old", update_seq=3,
                                challenge=old, listen_port=51001))
    assert bridge.out == []


def test_malformed_and_incomplete_wire_revisions(lua):
    lua.execute("""
        local wire = Wire.new()
        for _, bad in ipairs{'a,11,-,-,-,-,-,-','a,1.5,-,-,-,-,-,-','a,-,-,-,-,-,-,101',
            'a,1,-,-,-,-,-,-,','a,1,-,-,-,-,-,-;;b,1,-,-,-,-,-,-',
            string.rep('a', 100) .. ',10,-,-,-,-,-,-', 'a,1,-,-,-,-,-,nan'} do
            assert(not wire:receive('1','1','1',bad))
        end
        local changed, roster = wire:receive('1','1','1','zephora,10,-,-,-,-,-,-')
        assert(changed and roster.zephora.geomancy==10)
        changed, roster = wire:receive('2','2','2','virelyn,5,-,-,-,-,-,-')
        assert(changed and not roster)
        assert(not wire:receive('1','1','1','zephora,10,-,-,-,-,-,-'))
        assert(not wire:receive('2','2','2','virelyn,5,-,-,-,-,-,-'))
        changed, roster = wire:receive('2','1','2','fennora,0,-,-,0,-,-,-')
        assert(changed and not roster.zephora and roster.virelyn.geomancy==5 and roster.fennora.geo==0)
    """)


@pytest.mark.parametrize("spell,seen", [(801, True), (771, True), (801, False), (771, False)])
def test_geo_haste_seen_or_unique_and_unsaved(lua, spell, seen):
    lua.globals().spell, lua.globals().seen = spell, seen
    lua.execute("""
        local p = {id=1, name='Fennora', main_job='NIN', buffs={580}}
        local caster = {id=2, name='Zephora', main_job=21}
        local other = {id=3, name='Kyrella', main_job=1}
        local party = {p0=p, p1=caster, p2=other}
        local api = {get_party=function() return party end}
        local gear = {complete=true, values={}, slots={}}
        local e = Estimates.new(Data, api)
        e:configure({zephora={geomancy=10}})
        local function cast(actor, target)
            e:action({category=4, param=spell, actor_id=actor,
                targets={{id=target,actions={{message=spell==801 and 0 or 230}}}}}, p.id, p, 1)
        end
        if seen then cast(2, spell==801 and 3 or 2) end
        e:sync(p.buffs, 2, p)
        local stats, partial = e:read(p, gear)
        assert(stats.haste_magic==41700/1024 and not partial)
        e:zone()
        assert(not e:sync({}, 20, p))
        e:sync(p.buffs, 21, p)
        e:configure({zephora={geomancy=5}})
        stats, partial=e:read(p, gear)
        assert(stats.haste_magic==36200/1024 and not partial)
        e:configure(nil)
        stats, partial=e:read(p, gear)
        assert(stats.haste_magic==30600/1024 and partial)
        e:configure({zephora={geomancy=10}})
        e:sync({}, 22, p)
        assert(not e.geo_source and not e.geo_pending)
        other.main_job = 21
        if seen then cast(3, 3) end
        e:sync(p.buffs, 23, p)
        stats, partial=e:read(p, gear)
        assert(stats.haste_magic==30600/1024 and partial)
    """)


def test_geo_ambiguity_entrust_and_no_settings(lua):
    lua.execute("""
        local p = {id=1, name='Fennora', main_job='NIN', buffs={580}}
        local party = {p0=p, p1={id=2,name='Zephora'}, a10={id=3,name='Kyrella'}}
        local reads = 0
        local e = Estimates.new(Data, {get_party=function() reads=reads+1; return party end})
        local gear = {complete=true,values={},slots={}}
        local function check(partial_expected)
            local values, partial=e:read(p,gear)
            assert(values.haste_magic==30600/1024 and partial==partial_expected)
        end
        e:sync(p.buffs, 1, p); check(true)
        assert(reads==0)
        e:configure({zephora={geomancy=10}})
        e:party_update({actor=2, name='Zephora', job=21, sub=5})
        e:party_update({actor=3, job=21, sub=5})
        -- Someone else's alliance party can't reach us with an aura, by job or by cast.
        e:sync(p.buffs, 2, p)
        e:action({category=4,param=801,actor_id=3,targets={{id=3,actions={{message=0}}}}},1,p,2)
        local saved, saved_partial=e:read(p,gear)
        assert(saved.haste_magic==41700/1024 and not saved_partial)
        -- A second geomancer in our own party could be the one.
        party.p2=party.a10; party.a10=nil
        e:sync({}, 3, p); e:sync(p.buffs, 3, p); check(true)
        e:sync({}, 3, p)
        party.p2=nil
        e:action({category=4,param=771,actor_id=2,targets={{id=1,actions={{message=230}}}}},1,p,4)
        e:sync(p.buffs, 5, p); check(true)
        e:configure({zephora={geomancy=10,geo=41}})
        local override, partial=e:read(p,gear)
        assert(override.haste_magic==41 and not partial)
        e:sync({}, 6, p)
        p.buffs={580,612}
        e:sync(p.buffs, 7, p); check(true)
    """)


def test_two_marches_roll_exact_override_and_cap(lua):
    lua.execute("""
        local p = {id=1, name='Fennora', main_job='NIN'}
        local names = {[2]={name='Zephora'},[3]={name='Kyrella'},[4]={name='Verulon'}}
        local e=Estimates.new(Data, {get_mob_by_id=function(id) return names[id] end})
        local gear={complete=true,values={},slots={main={skill=9,delay=227}}}
        local function action(actor, id, category, message, value)
            e:action({category=category,param=id,actor_id=actor,targets={{id=1,
                actions={{message=message,param=value}}}}},1,p,1)
        end
        e:configure({zephora={song=6},kyrella={song=3,advancing=12.125},verulon={roll=8}})
        action(2,420,4,230); action(3,419,4,230); action(4,109,6,420,11)
        e:sync({214,214,321},2,p)
        local stats, partial=e:read(p,gear)
        assert(stats.haste_magic==26000/1024+12.125 and not partial)
        assert(stats.tp_per_hit==123) -- floor(72 * (1 + (40 + 32)/100)).
        e:configure({zephora={song=6,victory=80},kyrella={song=3},verulon={roll=8}})
        local capped, still_partial, caps=e:read(p,gear)
        assert(capped.haste_magic==43.75 and caps.haste_magic and not still_partial)
        e:sync({214},3,p)
        stats, partial=e:read(p,gear)
        assert(stats.haste_magic==16300/1024 and partial)
    """)


def test_python_lua_strengths_match_for_every_bonus(lua):
    game = lua.eval("""function(geo, song, roll, total, exact)
        local e = Estimates.new(Data)
        local saved = {geomancy=geo,song=song,roll=roll}
        if exact then saved.geo=34.75; saved.honor=19.125 end
        e:configure({zephora=saved})
        e.geo_source={name='zephora',own_party=true}
        local record, p = {name='zephora'}, {id=1}
        local result={}
        result.geo=e:magic_strength(580,nil,nil,306,p)*100/1024
        result.slow=-e:magic_strength(565,nil,record,-153,p)*100/1024
        for id, row in pairs(Data.spells) do
            if row[1]==214 then
                local key=Data.caster_gear.march[id][1]
                result[key]=e:magic_strength(214,id,record,row[2],p)*100/1024
            end
        end
        result.samurai=Data.rolls[321].values[total]+roll*Data.rolls[321].gear
        result.blitzer=Data.rolls[333].values[total]+roll*Data.rolls[333].gear
        return result
    end""")
    for i in range(11):
        bonus = min(i, 8)
        for total in range(1, 12):
            for exact in (False, True):
                entry = {"geomancy": i, "song": bonus, "roll": bonus}
                if exact:
                    entry["haste"] = {"geo": 34.75, "honor": 19.125}
                assert dict(game(i, bonus, bonus, total, exact)) == pytest.approx(
                    buff_casters.strengths(entry, roll_total=total))


def test_caster_is_found_when_party_jobs_arrive_after_the_buff(lua):
    lua.execute("""
        local p = {id=1, name='Fennora', main_job='NIN', buffs={580}}
        local party = {p0=p, p1={id=2,name='Zephora'}, p2={id=3,name='Kyrella'}}
        local e = Estimates.new(Data, {get_party=function() return party end})
        local gear = {complete=true,values={},slots={}}
        e:configure({zephora={geomancy=10}})
        e:sync(p.buffs, 1, p)
        assert(e:read(p,gear).haste_magic==30600/1024)
        local function job(id, main, sub)
            e:party_update({actor=id, job=main, sub=sub})
        end
        job(2, 21, 5); e:sync(p.buffs, 2, p)
        assert(e:read(p,gear).haste_magic==30600/1024)
        job(3, 5, 21); e:sync(p.buffs, 3, p)
        local stats, partial=e:read(p,gear)
        assert(stats.haste_magic==41700/1024 and not partial)
        -- The same job again is no news, so nothing is looked up again.
        e.dirty=false; job(3, 5, 21); assert(not e.dirty)
    """)


def test_trusts_do_not_hide_the_only_caster(lua):
    lua.execute("""
        local p = {id=1, name='Fennora', main_job='NIN', buffs={580}}
        local trust = {id=9, name='Kupipi', mob={id=9, is_npc=true}}
        local party = {p0=p, p1={id=2,name='Zephora',main_job=21}, p2=trust}
        local e = Estimates.new(Data, {get_party=function() return party end})
        local gear = {complete=true,values={},slots={}}
        e:configure({zephora={geomancy=10}})
        e:sync(p.buffs, 1, p)
        assert(e:read(p,gear).haste_magic==41700/1024)
        trust.name='Sylvie'
        e:sync({}, 2, p); e:sync(p.buffs, 3, p)
        assert(e:read(p,gear).haste_magic==30600/1024)
    """)
