"""Exercise the target bar with reconstructed Windower battle packets and a fake game."""
import json
import struct
from pathlib import Path

import pytest

from tests.test_inventory_lua import _load_addon, decode_sent
from vanadiel_nexus.core import overlay_look, small_addons
from vanadiel_nexus.core.setup_check import install_addon

ROOT = Path(__file__).parents[1] / "vanadiel_nexus/resources/nexus_overlay"
MOB, PLAYER, ALLY, PET = 0x010001A4, 0x00001002, 0x00001003, 0x01000201

WORLD = """
    now = 100
    player = {id=0x1002, name='Smalls', hpp=100}
    ally = {id=0x1003, name='Tiny', pet_index=0x201, hpp=78}
    mob = {id=0x010001A4, name='Apex Bat', index=0x1A4, spawn_type=16, hpp=62, claim_id=0}
    pet = {id=0x01000201, index=0x201, spawn_type=16, hpp=100}
    entities = {[mob.id]=mob, [pet.id]=pet, [player.id]=player, [ally.id]=ally}
    game = {
        get_player=function() return player end,
        get_party=function() return {p0={mob=player}, p1={mob=ally}, party1_count=2} end,
        get_mob_by_target=function(key) if key == 't' then return mob end end,
        get_mob_by_id=function(id) return entities[id] end,
        get_mob_by_index=function() return ally end,
        get_info=function() return {logged_in=true, chat_open=chat_open} end,
    }
    res = {spells={[259]={en='Sleep',status=2,duration=60}, [143]={en='Fire',cast_time=4}},
        buffs={[2]={},[13]={},[37]={}}, weapon_skills={[46]={en='A weapon skill'}},
        job_abilities={[46]={en='Shield Bash'},[66]={en='Jump'}},
        monster_abilities={[300]={en='Sonic Boom'}}}
"""


def packet(message, effect, actor=PLAYER, target=MOB):
    return struct.pack("<HHIIIIHHHH", 0x0E29, 0, actor, target, effect, 0, 0, 0x1A4, message, 0)


def lua_string(data):
    return "'" + "".join(f"\\{byte:03}" for byte in data) + "'"


@pytest.fixture
def state():
    lupa = pytest.importorskip("lupa.lua51")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(WORLD)
    state_type = lua.execute((ROOT / "target_state.lua").read_text(encoding="utf-8"))
    lua.globals().state = state_type.new(lua.globals().game, lua.globals().res, lua.eval("function() return now end"))
    lua.globals().State = state_type
    return lua


def action(lua, category, param, message, result, actor="player", target="mob",
           extra_message=0, extra_param=0):
    lua.execute(f"""state:action{{actor_id={actor}.id, category={category}, param={param},
        targets={{{{id={target}.id, actions={{{{message={message}, param={result},
            add_effect_message={extra_message}, add_effect_param={extra_param}}}}}}}}}}}""")


def read(lua):
    return lua.eval("function() local _, pets=state:party(); return state:read(mob, pets) end")()


def test_claim_colour_categories_and_party_pet(state):
    state.execute("members, pets = state:party()")
    assert state.eval("State.is_enemy(mob, pets)")
    assert not state.eval("State.is_enemy(pet, pets)")
    assert state.eval("State.claim(mob, members)") == "open"
    state.execute("mob.claim_id = ally.id")
    assert state.eval("State.claim(mob, members)") == "party"
    state.execute("mob.claim_id = 101")
    assert state.eval("State.claim(mob, members)") == "other"
    state.execute("mob.hpp = 0")
    assert state.eval("State.claim(mob, members)") == "dead"
    action(state, 4, 259, 236, 2, target="pet")
    assert state.eval("state.mobs[pet.id]") is None


def test_effects_sleep_wake_job_ability_and_wear_off(state):
    action(state, 4, 259, 236, 2)
    assert list(read(state)[4].values()) == [2]
    action(state, 6, 46, 1, 0)
    assert list(read(state)[4].values()) == [2]
    action(state, 6, 46, 1, 10, extra_message=160, extra_param=13)
    assert state.eval("state:action_name(6, 46)") == "Shield Bash"
    assert state.eval("state:action_name(6, 66)") == "Jump"
    assert state.eval("state:action_name(3, 46)") == "A weapon skill"
    assert read(state)[2] is None
    assert list(read(state)[4].values()) == [13]
    state.execute(f"state:chunk(0x029, {lua_string(packet(206 | 0x8000, 13))})")
    assert list(read(state)[4].values()) == []
    action(state, 4, 259, 236, 2)
    state.execute(f"state:chunk(0x029, {lua_string(packet(1, 10, actor=ALLY))})")
    assert list(read(state)[4].values()) == []
    action(state, 6, 46, 1, 10, extra_message=160, extra_param=13)
    action(state, 11, 300, 194, 37, actor="mob")
    assert list(read(state)[3].values()) == [37]
    assert list(read(state)[4].values()) == [13]
    state.execute("now = now + 301")
    assert [list(row.values()) for row in read(state)[3:]] == [[], []]


def test_enemy_casts_and_widescan(state):
    action(state, 8, 24931, 0, 143, actor="mob", target="ally")
    level, victim, cast, _, _ = read(state)
    assert level is None and victim.id == ALLY
    assert (cast.name, cast.label, cast.duration) == ("Fire", "Casting", 4)
    action(state, 4, 143, 2, 10, actor="mob", target="ally")
    assert read(state)[2] is None
    action(state, 7, 24931, 0, 300, actor="mob", target="ally")
    assert read(state)[2].name == "Sonic Boom"
    scan = struct.pack("<HHHBB", 0x04F4, 0, 0x1A4, 129, 0)
    state.execute(f"state:chunk(0x0F4, {lua_string(scan)})")
    assert read(state)[0] == 129


def test_quiet_check_blocks_only_pending_reply(state):
    response = lua_string(packet(172, 129))
    state.execute("sent=0; send=function() sent=sent+1 end; state:check(mob, send); state:check(mob, send)")
    assert state.globals().sent == 1
    assert state.eval(f"state:chunk(0x029, {lua_string(packet(172, 129, actor=ALLY))})") is None
    assert state.eval(f"state:chunk(0x029, {response})") is True
    assert read(state)[0] == 129
    assert state.eval(f"state:chunk(0x029, {response})") is None
    state.execute("state:reset(); state:check(mob, send); state:manual_check(mob.id)")
    assert state.eval(f"state:chunk(0x029, {response})") is None
    state.execute("state:reset(); state:check(mob, send); now = now + 6")
    assert state.eval(f"state:chunk(0x029, {response})") is None


def test_bridge_configures_addon_and_clean_key_survives_reload(tmp_path):
    assert install_addon(str(tmp_path))
    home = tmp_path / "addons/VanadielNexus"
    data = home / "data"
    data.mkdir()
    lua = _load_addon(5555)
    g = lua.globals()
    g.windower.addon_path = home.as_posix() + "/"
    g.theme_json = lua.table_from(json.loads((ROOT / "themes.json").read_text(encoding="utf-8")), recursive=True)
    lua.execute("""
        package.preload.json = function() return {parse=function() return theme_json end} end
        announced = {}
        windower.ffxi.get_player=function() return {id=5, name='Smalls'} end
        windower.ffxi.get_party=function() return {} end
        windower.ffxi.get_abilities=function() return {} end
        windower.send_ipc_message=function() end
        windower.ffxi.get_mob_by_target=function() end

        windower.add_to_chat=function(_, text) error(text) end
        windower.send_command=function(line) announced[#announced+1]=line end
    """)
    lua.execute((home / "VanadielNexus.lua").read_text(encoding="utf-8"))
    lua.execute("events['load']()")
    packets, state = decode_sent(lua)
    assert not state.get("overlay_protocol")
    session, nonce = packets[0]["session_id"], "a" * 32
    g.queued = f"SCAN|{nonce}|{session}"
    lua.execute("""
        sent={}; t=100; os.clock=function() return t end
        events['prerender']()
        if sent[1]:find('HEARTBEAT', 1, true) then table.remove(sent, 1) end
    """)
    _, state = decode_sent(lua)
    assert state["overlay_protocol"] == 4

    def configure(challenge, value):
        g.queued = f"OVERLAY_LOOK|{session}|{challenge}|{value}"
        lua.execute("t=t+1; events['prerender']()")

    config = "1|0|nexus|frost|125|20|88|1|parchment|0|1"
    configure("b" * 32, config)
    assert not (data / "overlay-look.txt").exists()
    configure(nonce, config)
    assert (data / "overlay-look.txt").read_text().strip() == config
    assert g.announced[2] == "nexus_overlay skillchain on"
    assert g.announced[1] == "nexus_overlay enemy_target_bar on"
    # Every small addon and bar switched on, with the longest name list, exactly as the app sends it.
    settings = {key: True for key in (*small_addons.FLAGS, "player_bars", "party_bars", "g13_overlay")}
    settings.update(g13_overlay_size=70, g13_overlay_see_through=60, g13_overlay_font="Segoe UI Variable")
    settings["invite_names"] = ",".join(a + b + "x" * 14 for a in "abcde" for b in "abcdefgh")
    tools = small_addons.wire_values(settings, overlay_look.themes())
    assert len(small_addons.invite_names(settings["invite_names"])) == 40
    assert tools.endswith("|g13font,Segoe UI Variable|g13,1,keycaps,nexus,1,70,60")
    g.queued = f"SMALL_ADDONS|{session}|{nonce}|{tools}"
    lua.execute("t=t+1; events['prerender']()")
    assert (data / "small-addons.txt").read_text().strip() == tools
    lua.execute("sent={}; events['addon command']('moved', 'g13', '40', '60')")
    assert (data / "g13-position-Smalls.lua").read_text() == "return {x=40, y=60}\n"
    assert any('"LAYOUT_DRAGGED"' in m and '"nexus.g13":[40,60]' in m for m in lua.globals().sent.values())
    assert lua.eval("events['keyboard'](88, true, 0, false)") is True
    assert lua.eval("events['keyboard'](88, true, 0, false)") is True
    assert lua.eval("events['keyboard'](88, false, 0, false)") is True
    assert list(g.announced.values())[-1] == "nexus_overlay clean_screen on"
    lua.execute("events['unload'](); announced={}")
    g.theme_json = lua.table_from(json.loads((ROOT / "themes.json").read_text(encoding="utf-8")), recursive=True)
    lua.execute((home / "VanadielNexus.lua").read_text(encoding="utf-8"))
    lua.execute("events['load']()")
    assert g.announced[1] == "nexus_overlay enemy_target_bar on"
    assert g.announced[2] == "nexus_overlay skillchain on"
