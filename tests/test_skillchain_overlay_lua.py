"""Exercise the live overlay through its Windower action, frame and IPC entry points."""
import json

import pytest

from tests.test_target_overlay_lua import ROOT, WORLD
from tools.make_skillchain_rules import source
from vanadiel_nexus.core.setup_check import install_addon
from vanadiel_nexus.core.skillchains import PartyAction, skillchain_outcomes, skillchain_routes


GAME = """
player.name, ally.name = 'Someonesmall', 'Someonetiny'
player.vitals, player.buffs = {tp=1520}, {}
pet.name = 'Ifrit'
other = {id=0x010001A5, index=0x1A5, name='Second bat', spawn_type=16, hpp=50}
entities[other.id] = other
selected, battle = mob, other
game.get_mob_by_target = function(which)
    if which == 't' then return selected end
    if which == 'bt' then return battle end
end
game.get_mob_by_index = function(index) if index == pet.index then return pet end end
game.get_info = function() return {logged_in=true, menu_open=menu, zone=180} end
ally_tp, ws = 800, {42}
game.get_party = function() return {p0={mob=player}, a10={mob=ally, tp=ally_tp}} end
game.get_abilities = function() return {weapon_skills=ws} end
res.weapon_skills = {
    [42]={en='Savage Blade', skill=3, skillchain_a='Fragmentation', skillchain_b='Scission'},
    [221]={en='Last Stand', skill=26, skillchain_a='Fusion', skillchain_b='Reverberation'},
    [1]={en='Water opener', skillchain_a='Reverberation'},
    [2]={en='Ice hit', skillchain_a='Induration'},
    [3]={en='Fire hit', skillchain_a='Fusion'},
    [4]={en='Dark opener', skillchain_a='Compression'},
    [5]={en='Light hit', skillchain_a='Transfixion'},
    [6]={en='Earth hit', skillchain_a='Scission'},
    [7]={en='Gravitation hit', skillchain_a='Gravitation'},
    [8]={en='Light closer', skillchain_a='Light'},
}
res.job_abilities[546] = {en='Burning Strike', skillchain_a='Impaction'}
res.monster_abilities[1943] = {en='Slapstick', skillchain_a='Reverberation'}
res.monster_abilities[3930] = {en='Swooping Frenzy', skillchain_a='Fusion', skillchain_b='Reverberation'}
res.spells = {
    [144]={en='Fire', element=0}, [164]={en='Thunder', element=4}, [502]={en='Stone not in spell list', element=3},
    [529]={en='Bomb Toss'}, [564]={en='Blitzstrahl'},
}
messages, parse_calls, sent_ipc = {}, 0, {}
windower = {
    ffxi=game, packets={parse_action=function(data) parse_calls=parse_calls+1; return data end},
    dir_exists=function() return true end,
    get_windower_settings=function() return {ui_x_res=1920, ui_y_res=1080} end,
    send_command=function(msg) messages[#messages+1]=msg end,
    send_ipc_message=function(msg) sent_ipc[#sent_ipc+1]=msg end,
}
package.preload.json = function() return {parse=function() return theme_json end} end
local function primitive()
    return setmetatable({}, {__index=function(self, key)
        if key == 'text' then return function(_, value) self.value=value end end
        if key == 'extents' then return function() return #self.value * 6 end end
        return function() end
    end})
end
package.preload.images = function() return {new=primitive} end
package.preload.texts = package.preload.images

function finish(category, id, message, result, actor, target)
    overlay:incoming(0x028, {
        actor_id=actor.id, category=category, param=id,
        targets={{id=target.id, actions={{message=message, add_effect_message=result}}}},
    })
end
function tick(time, layout)
    now=time
    overlay:frame(layout)
    return overlay.chain_state and overlay.chain_state:read(player, now, menu)
end
"""


@pytest.fixture
def game(tmp_path):
    lupa = pytest.importorskip("lupa.lua51")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(WORLD + GAME)
    lua.globals().theme_json = lua.table_from(json.loads((ROOT / "themes.json").read_text()), recursive=True)
    install_addon(str(tmp_path))
    root = tmp_path / "addons/VanadielNexus"
    (root / "data").mkdir()
    lua.globals().root = root.as_posix() + "/"
    lua.execute("""
        Overlay=assert(loadfile(root .. 'nexus_overlay/overlays.lua'))()
        overlay=Overlay.new(root, res, function() return now end)
        function enable()
            overlay:configure({'0','1','nexus','global','100','0','88','1','global'})
        end
    """)
    return lua


@pytest.mark.parametrize(("links", "outcomes", "elements"), [
    ((1, 2, 1, 3), ("Induration", "Fragmentation", "Light"), ("Fire", "Wind", "Lightning", "Light")),
    ((4, 5, 6, 7), ("Transfixion", "Distortion", "Darkness"), ("Ice", "Earth", "Water", "Dark")),
])
def test_opener_wait_go_chain_levels_and_fade(game, links, outcomes, elements):
    results = (296, 291, 288) if outcomes[-1] == "Light" else (298, 292, 289)
    tick = game.globals().tick
    game.execute("enable()")
    game.execute(f"finish(3, {links[0]}, 185, 0, ally, mob)")
    first = tick(100)
    assert first.phase == "WAIT" and first.seconds == 3 and first.chain.name == "Someonetiny"
    assert tick(103.01).phase == "GO!"
    assert tick(104).fill < 1
    for step, (ws, message, outcome) in enumerate(zip(links[1:], results, outcomes), 1):
        game.execute(f"now={100 + step * 4}; finish(3, {ws}, 185, {message}, player, mob)")
        current = tick(100 + step * 4)
        assert current.chain.result == outcome
        assert current.level == step and current.chain.step == step + 1
    assert tuple(current.elements.values()) == elements
    assert tick(119.2).phase == "BURST"
    faded = tick(120.2)
    assert 0 < faded.opacity < 1
    assert tick(120.6) is None
    assert game.eval("overlay.chain_screen.count") == 0


def test_terminal_chain_has_burst_only_window(game):
    game.execute("enable(); finish(3, 221, 185, 0, ally, mob); now=104; finish(3,42,185,288,player,mob)")
    game.execute("now=108; finish(3,8,185,288,ally,mob)")
    tick = game.globals().tick
    current = tick(108)
    assert current.phase == "BURST" and current.seconds == 8 and current.level == 3
    assert current.chain.result == "Double Light"
    game.execute("now=117; finish(3,8,185,767,ally,mob)")
    current = tick(117)
    assert current.phase == "BURST" and current.level == 4


@pytest.mark.parametrize(("category", "move", "name"), [
    (13, 546, "Burning Strike"), (11, 1943, "Slapstick"), (11, 3930, "Swooping Frenzy"),
])
def test_party_pet_and_battle_target_fallback(game, category, move, name):
    # No enemy targeted: the battle target's chain shows.
    game.execute(f"selected=nil; enable(); finish({category}, {move}, 317, 0, pet, other)")
    data = game.globals().tick(104)
    assert data.chain.name == "Ifrit"
    assert data.chain.move == name
    game.execute("finish(3,42,185,293,ally,other)")
    assert game.globals().tick(104.1).chain.result == "Fusion"
    game.execute("selected=mob; finish(3,221,185,0,ally,mob)")
    assert game.globals().tick(104.2).chain.move == "Last Stand"


def test_targeted_enemy_ignores_chains_on_other_mobs(game):
    # Owner, 2026-12-20: a weapon skill on another mob took over the readout.
    tick = game.globals().tick
    game.execute("enable(); finish(3,221,185,0,ally,other)")
    assert tick(100) is None
    game.execute("finish(3,42,185,0,player,mob)")
    assert tick(100.1).chain.move == "Savage Blade"
    game.execute("now=101; finish(3,221,185,0,ally,other)")
    assert tick(101).chain.move == "Savage Blade"


def test_trust_with_its_own_moves_is_named_and_can_open(game):
    game.execute("res.monster_abilities[3710] = {en='Arrogance Incarnate'}")
    game.execute("enable(); finish(11,3930,185,0,ally,mob)")
    assert game.globals().tick(100).chain.move == "Swooping Frenzy"
    game.execute("now=104; finish(11,3710,185,289,ally,mob)")
    chain = game.globals().tick(104).chain
    assert chain.result == "Darkness" and chain.move == "Arrogance Incarnate"


@pytest.mark.parametrize(("activate", "start", "close"), [(317, 144, 164), (94, 529, 564), (93, 529, 564)])
def test_spell_ability_opener_and_observed_result(game, activate, start, close):
    game.execute(f"enable(); finish(4,{start},2,0,ally,mob)")
    assert game.globals().tick(100) is None
    game.execute(f"finish(6,{activate},100,0,ally,ally); finish(4,{start},2,0,ally,mob)")
    assert game.globals().tick(100.1).chain.properties[1] == "Liquefaction"
    game.execute(f"now=104; finish(4,{close},2,293,ally,mob)")
    assert game.globals().tick(104).chain.result == "Fusion"


def test_close_with_live_tp_ipc_and_visibility(game):
    game.execute("""
        finish(3,221,185,0,ally,mob)
        tick(100)
        overlay:ipc('VN_SKILLCHAIN_1|180|4099|0||221')
    """)
    assert game.eval("parse_calls") == 0
    assert game.eval("overlay.chain_state") is None
    assert len(game.globals().sent_ipc) == 0
    game.execute("enable(); finish(3,221,185,0,ally,mob); tick(100)")
    assert game.globals().sent_ipc[1] == "VN_SKILLCHAIN_1|180|4098|0||42"
    assert game.globals().tick(100.1).rows[1].move == "Savage Blade"
    game.execute("""
        finish(3,42,185,0,player,mob)
        overlay:ipc('VN_SKILLCHAIN_1|181|4099|0||221')
        overlay:ipc('VN_SKILLCHAIN_1|180|4099|0||221')
        menu=true
    """)
    tick = game.globals().tick
    row = tick(103.5).rows[1]
    assert (row.name, row.move, row.result, row.level, row.tp, row.ready) == (
        "Someonetiny", "Last Stand", "Light", 3, 800, False,
    )
    assert game.eval("overlay.chain_screen.count") > 0
    game.execute("ally_tp=1000; selected=nil; battle=nil")
    assert tick(103.6).rows[1].ready
    assert game.eval("overlay:key(88, true, false)")
    assert game.eval("overlay.chain_screen.count") == 0
    game.execute("overlay:key(88, false, false); overlay:key(88, true, false)")
    tick(103.7, True)
    assert game.eval("overlay.chain_screen.count") == 0
    tick(103.8)
    assert game.eval("overlay.chain_screen.count") > 0
    game.execute("menu=false")
    assert tick(103.9) is None
    game.execute("""
        overlay:configure({'0','1','nexus','global','100','0','88','0','global'})
        finish(3,221,185,0,ally,mob)
        tick(104)
    """)
    assert game.eval("overlay.chain_state") is None
    assert game.eval("overlay.chain_screen") is None
    assert game.eval("parse_calls") == 2
    assert list(game.globals().messages.values()) == [
        "nexus_overlay skillchain on", "nexus_overlay clean_screen on",
        "nexus_overlay clean_screen off", "nexus_overlay skillchain off",
    ]


def test_lists_every_weapon_skill_of_yours_that_fits(game):
    game.execute("""
        ws = {2, 3, 7, 8, 42}
        enable()
        tick(99)
        overlay:ipc('VN_SKILLCHAIN_1|180|4099|0||221,42')
        finish(3,221,185,0,ally,mob)
    """)
    rows = [(row.name, row.move, row.result, row.level, bool(row.again)) for row in game.globals().tick(103.5).rows.values()]
    own = [row for row in rows if row[0] == "Someonesmall"]
    assert rows[:len(own)] == own and len(own) > 1
    assert [row[3] for row in own] == sorted((row[3] for row in own), reverse=True)
    assert [row[4] for row in own] == [False] + [True] * (len(own) - 1)
    assert len([row for row in rows if row[0] == "Someonetiny"]) <= 1


def test_box_has_its_own_size(game):
    game.execute("finish(3,221,185,0,ally,mob); enable(); finish(3,221,185,0,ally,mob); tick(100)")
    full = game.eval("overlay.boxes.skillchain.width"), game.eval("overlay.boxes.skillchain.height")
    game.execute("overlay:configure({'0','1','nexus','global','100','0','88','1','global','1','0','60'}); tick(100.2)")
    small = game.eval("overlay.boxes.skillchain.width"), game.eval("overlay.boxes.skillchain.height")
    assert full[0] == 460 and small == (276, int(full[1] * .6))
    game.execute("overlay:configure({'0','1','nexus','global','100','0','88','1','global','1','0','20'})")
    assert game.eval("overlay.settings.skillchain_size") == 0.6   # out of range, so nothing changes


def test_layout_position_changes_while_loaded(game, tmp_path):
    game.execute("enable(); finish(3,221,185,0,ally,mob); tick(100)")
    assert game.eval("overlay.positions.skillchain.y") == 280
    path = tmp_path / "addons/VanadielNexus/data/skillchain-position-Someonesmall.lua"
    path.write_text("return {x = 92, y = 348}")
    game.globals().tick(100.8)
    assert game.eval("overlay.positions.skillchain.y") == 348


def test_generated_rules_match_app():
    assert (ROOT / "skillchain_rules.lua").read_text(encoding="utf-8") == source()


def test_predictions_match_planner_for_ordered_properties_and_aftermath(game):
    game.execute("enable(); tick(100)")
    predict = game.eval("function(p, q, step, level) return overlay.chain_state:predict(p, q, step, level) end")
    props = [
        (name,) for name in skillchain_outcomes()
        if name not in ("Double Light", "Double Darkness", "Radiance", "Umbra")
    ]
    props.extend([("Fusion", "Reverberation"), ("Fragmentation", "Scission"), ("Light", "Fusion")])
    for left in props:
        for right in props:
            for aftermath in (0, 3):
                available = (PartyAction("Someonetiny", "Opener", left),
                             PartyAction("Someonesmall", "Closer", right, aeonic_aftermath=aftermath))
                expected = next((route[-1].result for route in skillchain_routes(available, max_steps=2)
                                 if route[0].action == available[0] and route[-1].action == available[1]), None)
                assert predict(game.table_from(left), game.table_from(right), 2, aftermath) == expected
