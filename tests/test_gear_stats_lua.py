from pathlib import Path

import pytest

from vanadiel_nexus.core.stat_lines import read_description


@pytest.fixture
def gear_lua():
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    root = Path("vanadiel_nexus/resources/nexus_overlay")
    lua.globals().Gear = lua.execute((root / "gear_stats.lua").read_text(encoding="utf-8"))
    lua.globals().Bonuses = lua.execute((root / "gear_bonus_data.lua").read_text(encoding="utf-8"))
    return lua


def test_worn_effects_match_app_reader_for_shared_families(gear_lua):
    text = ('DEF:104 Haste+6% "Store TP"+8 "Double Attack"+5% "Dual Wield"+3\n'
            'Magic Accuracy+20 Mag. Eva.+51 Damage taken-4% Physical damage taken-3%\n'
            'Critical hit damage+9% Spell interruption rate down 10%\n'
            'Pet: Accuracy+15 Attack+10 Haste+5% Damage taken-2% "Regen"+3\n'
            'Set: "Refresh"+1\nLatent effect: Haste+25%')
    aliases = {"haste": "haste_gear", "critical_hit_damage": "crit_damage",
               "accuracy": "acc", "attack": "att"}
    expected = {}
    for effect in read_description(text).effects:
        if effect.stat == "defense":
            continue
        name = aliases.get(effect.stat, effect.stat)
        if effect.recipient == "pet":
            name = "pet_" + {"haste_gear": "haste"}.get(name, name)
        expected[name] = effect.value
    values, has_set = gear_lua.globals().Gear.parse(text)
    assert dict(values.items()) == expected
    assert has_set


def test_description_index_copy_cache_and_distinct_set_members(gear_lua, tmp_path):
    descriptions = tmp_path / "descriptions.lua"
    descriptions.write_bytes(b'return {\r\n'
                             b' [25577] = {id=25577,en="Haste+4%\\nSet: \\"Refresh\\"+1",ja=""},\r\n'
                             b' [25793] = {id=25793,en="Haste+3%\\nSet: \\"Refresh\\"+1",ja=""},\r\n'
                             b' [21519] = {id=21519,en="DMG:+180 Delay:+96",ja=""},\r\n}\r\n')
    gear_lua.globals().path = str(descriptions)
    gear_lua.execute("""
        calls, augments = 0, 0
        local equipped = {head=1, head_bag=0, body=2, body_bag=0, hands=1, hands_bag=8}
        local ffxi = {get_items=function(bag, index)
            calls=calls+1
            if bag=='equipment' then return equipped end
            return {id=index==1 and 25577 or 25793, extdata='a'}
        end}
        local stats=Gear.new(ffxi, {items={[21519]={skill=1,category='Weapon',delay=336}}}, function()
            augments=augments+1; return '', {'"Dbl.Atk."+3'}
        end, path, Bonuses)
        assert(calls==0 and not stats.index_checked)
        local a=stats:read()
        assert(stats:item(21519).delay==96)
        assert(a.values.haste_gear==11 and a.values.refresh==1 and a.values.double_attack==9)
        assert(stats:read()==a and calls==4 and augments==2)
        equipped.body=0; stats:invalidate()
        local b=stats:read()
        assert(b.values.haste_gear==8 and b.values.refresh==nil and calls==7 and augments==2)
    """)


def test_exact_rank_and_set_bonuses_report_only_uncovered_effects(gear_lua, tmp_path):
    descriptions = tmp_path / "descriptions.lua"
    descriptions.write_text(
        '[25614] = {en="Haste+8%\\nSet: Increases rate of critical hits"},\n'
        '[27118] = {en="Haste+5%\\nSet: Increases rate of critical hits"},\n'
        '[23768] = {en="Haste+3%"},\n'
        '[23771] = {en="\\\"Double Attack\\\"+6%"},\n'
        '[23765] = {en="\\\"Triple Attack\\\"+4%"},\n'
        '[28428] = {en="Haste+9%\\nUnity Ranking: Attack+10~15"},\n'
        '[20607] = {en="\\\"Double Attack\\\"+3%\\nUnity Ranking: \\\"Store TP\\\"+1~5"},\n'
        '[11111] = {en="Haste+4%\\nSet: Increases unknown effects"},\n',
        encoding="utf-8",
    )
    gear_lua.globals().path = str(descriptions)
    gear_lua.execute("""
        local blank = string.rep('\0',24)
        local function extdata(path, rank)
            return string.char(2,0x83,0,0,path,0,rank*4)..string.rep('\0',17)
        end
        local items = {
            {id=25614,extdata=blank}, {id=23768,extdata=extdata(1,30)},
            {id=27118,extdata=blank}, {id=28428,extdata=extdata(0,15)},
            {id=23771,extdata=extdata(0,25)}, {id=23765,extdata=extdata(0,30)},
            {id=20607,extdata=blank}, {id=11111,extdata=blank},
        }
        local equip={head=1,head_bag=0,body=2,body_bag=0,hands=3,hands_bag=0,waist=4,waist_bag=0}
        local ffxi={get_items=function(bag,index) if bag=='equipment' then return equip end; return items[index] end}
        local stats=Gear.new(ffxi,{items={}},function(item)
            local data=item.extdata
            return '',{}, {augment_system=4,path=string.char(65+data:byte(5)),rank=data:byte(7)/4}
        end,path,Bonuses)
        local function read()
            stats:invalidate()
            return stats:read()
        end
        local first=read()
        assert(not first.partial and first.values.crit_rate==4)
        assert(first.values.ws_damage==13 and first.values.double_attack==12)
        items[2].extdata=extdata(2,30)
        local other_path=read()
        assert(not other_path.partial and other_path.values.ws_damage==nil)
        assert(other_path.values.magic_burst_ii==7 and other_path.values.magic_damage==40)
        items[2].extdata=extdata(1,29)
        local unknown=read()
        assert(unknown.partial and unknown.complete and unknown.values.ws_damage==nil)
        equip.hands=5; equip.body=6
        local other_sets=read()
        assert(not other_sets.partial and other_sets.values.store_tp==15 and other_sets.values.regen==3)
        assert(other_sets.values.magic_accuracy==25)
        assert(other_sets.values.double_attack==11 and other_sets.values.triple_attack==4)
        equip.waist=7
        local unity=read()
        assert(unity.partial and unity.values.store_tp==15)
        equip.waist=0; equip.head=8
        assert(read().partial)
        equip.head=9
        assert(not read().complete)
    """)


def test_item_that_loads_late_is_read_again(gear_lua, tmp_path):
    descriptions = tmp_path / "descriptions.lua"
    descriptions.write_bytes(b' [25577] = {id=25577,en="Haste+4%",ja=""},\n')
    gear_lua.globals().path = str(descriptions)
    gear_lua.execute("""
        local loaded = false
        local ffxi = {get_items=function(bag)
            if bag == 'equipment' then return {head=1, head_bag=8} end
            return {id=loaded and 25577 or 0}
        end}
        local stats = Gear.new(ffxi, {items={}}, nil, path, Bonuses)
        assert(not stats:read().complete)
        loaded = true
        local ready = stats:read()
        assert(ready.complete and ready.values.haste_gear == 4)
        assert(stats:read() == ready)
    """)
