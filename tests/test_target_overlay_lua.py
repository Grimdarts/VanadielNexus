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
    res = {spells={[259]={en='Sleep II',status=2}, [143]={en='Fire',cast_time=4},
        [23]={status=134,skill=35}, [24]={status=134,skill=35,overwrites={23,230}},
        [230]={status=135,overwrites={23}}, [258]={status=11,skill=35}},
        buffs={[2]={},[11]={},[13]={},[37]={},[134]={},[135]={},
            [149]={},[343]={},[391]={},[392]={},[393]={}},
        weapon_skills={[46]={en='A weapon skill'}},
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
    durations = lua.execute((ROOT / "debuff_durations.lua").read_text(encoding="utf-8"))
    lua.globals().state = state_type.new(lua.globals().game, lua.globals().res,
                                       lua.eval("function() return now end"), durations)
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
    assert [list(row.values()) for row in read(state)[3:6]] == [[], [13], []]


def test_party_countdown_refresh_overwrite_wear_off_and_death(state):
    state.execute("game.get_party=function() return {a10={mob=ally}} end")
    action(state, 4, 23, 2, 5, actor="ally")
    assert read(state)[5][134] == "1:00"
    state.execute("now=100.9")
    assert read(state)[5][134] == "1:00"
    state.execute("now=101")
    assert read(state)[5][134] == "59"
    action(state, 4, 230, 2, 5)
    assert list(read(state)[4].values()) == [135]
    action(state, 4, 24, 2, 5, actor="ally")
    assert list(read(state)[4].values()) == [134]
    assert read(state)[5][134] == "2:00"
    state.execute("now=103")
    action(state, 4, 23, 2, 5)
    action(state, 4, 24, 85, 0)
    assert read(state)[5][134] == "1:58"
    action(state, 4, 24, 2, 5)
    assert read(state)[5][134] == "2:00"
    state.execute("now=223")
    assert list(read(state)[4].values()) == []
    action(state, 4, 24, 2, 5)
    state.execute(f"state:chunk(0x029, {lua_string(packet(206, 134))})")
    assert list(read(state)[4].values()) == []
    action(state, 4, 24, 2, 5)
    action(state, 4, 143, 113, 0)
    assert list(read(state)[4].values()) == []
    action(state, 4, 24, 2, 5)
    state.execute("mob.hpp=0")
    assert list(read(state)[4].values()) == []


def test_unknown_effects_and_observed_saboteur_leave_icons_without_a_number(state):
    action(state, 4, 258, 236, 11)
    assert list(read(state)[4].values()) == [11]
    assert read(state)[5][11] is None
    action(state, 6, 274, 100, 0, actor="ally", target="ally")
    action(state, 4, 23, 2, 5, actor="ally")
    assert read(state)[5][134] is None
    action(state, 4, 23, 2, 5)
    assert read(state)[5][134] == "1:00"
    state.execute("player.buffs={454}")
    action(state, 4, 23, 2, 5)
    assert read(state)[5][134] is None
    assert state.eval("select(6, state:read(mob, {}, false))") is None


def test_step_rank_replaces_icon_and_extends_only_observed_time(state):
    action(state, 14, 202, 520, 1)
    assert list(read(state)[4].values()) == [391]
    assert read(state)[5][391] == "1:00"
    state.execute("now=110")
    action(state, 14, 202, 520, 2, actor="ally")
    assert list(read(state)[4].values()) == [392]
    assert read(state)[5][392] == "1:20"
    state.execute("state:reset()")
    action(state, 14, 202, 520, 3)
    assert list(read(state)[4].values()) == [393]
    assert read(state)[5][393] is None
    action(state, 6, 170, 320, 149)
    assert read(state)[5][149] == "30"
    action(state, 6, 156, 319, 343, target="player")
    assert 343 not in read(state)[4].values()
    action(state, 1, 0, 1, 10, extra_message=160, extra_param=343)
    assert read(state)[5][343] == "30"


def test_enemy_casts_and_widescan(state):
    action(state, 8, 24931, 0, 143, actor="mob", target="ally")
    level, victim, cast, _, _, _ = read(state)
    assert level is None and victim.id == ALLY
    assert (cast.name, cast.label, cast.duration) == ("Fire", "Casting", 4)
    action(state, 4, 143, 2, 10, actor="mob", target="ally")
    assert read(state)[2] is None
    action(state, 7, 24931, 0, 300, actor="mob", target="ally")
    assert read(state)[2].name == "Sonic Boom"
    scan = struct.pack("<HHHBB", 0x04F4, 0, 0x1A4, 129, 0)
    state.execute(f"state:chunk(0x0F4, {lua_string(scan)})")
    assert read(state)[0] == 129


def test_quiet_check_blocks_every_reply_but_the_players_own(state):
    response = lua_string(packet(172, 129))
    chunk = f"state:chunk(0x029, {response})"
    assert state.eval(chunk) is None               # Nexus did not ask: not ours to hide
    state.execute("state:reset(); sent=0; send=function() sent=sent+1 end; state:check(mob, send); state:check(mob, send)")
    assert state.globals().sent == 1
    assert state.eval(f"state:chunk(0x029, {lua_string(packet(172, 129, actor=ALLY))})") is None
    assert state.eval(chunk) is True
    assert read(state)[0] == 129
    assert state.eval(chunk) is True               # another addon asked too
    state.execute("now = now + 6")
    assert state.eval(chunk) is True               # a late one
    state.execute("state:manual_check(mob.id)")
    assert state.eval(chunk) is None
    state.execute("now = now + 6")
    assert state.eval(chunk) is True
    state.execute("now = now + 60")
    assert state.eval(chunk) is None


@pytest.mark.parametrize("message", [
    "\\30\\3The Apex Bat\\30\\1 seems like a decent challenge.",
    "The \\31\\158Apex Bat\\31\\121 seems to be level 129 (DC).\\nIt seems to have low evasion and defense.",
    "The Apex Bat\\'s strength is impossible to gauge!",
    # BattleMod colors every word of a name by itself
    "The \\31\\208Apex\\30\\1 \\31\\208Bat\\30\\1 seems \\31\\200to\\30\\1 \\31\\200be\\30\\1 \\31\\200level\\30\\1 129 (DC).",
    "The \\31\\208Apex\\30\\1 \\31\\208Bat\\30\\1\\'s strength is impossible to gauge!",
])
def test_quiet_check_hides_the_reprints_of_chat_addons(state, message):
    response = lua_string(packet(172, 129))
    swallow = f"state:swallow_check_text('{message}')"
    assert state.eval(swallow) is None             # nothing checked yet
    state.execute("send=function() end; state:check(mob, send)")
    assert state.eval("state:swallow_check_text('Smalls: hello Apex Bat')") is None
    assert state.eval("state:swallow_check_text('The Pugil seems to be level 5 (TW).')") is None
    # Before the reply, after it, and twice when two addons asked
    assert state.eval(swallow) is True
    assert state.eval(f"state:chunk(0x029, {response})") is True
    assert state.eval(swallow) is True
    assert state.eval(swallow) is True
    # The player's own /check shows, also on another enemy with the same name
    state.execute("entities[77]={id=77, name='Apex Bat'}; state:manual_check(77)")
    assert state.eval(swallow) is None
    state.execute("now = now + 6")
    assert state.eval(swallow) is True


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
    assert state["overlay_protocol"] == 6
    assert state["addon_version"] == "1.24.12"   # so Setup can tell a game window that kept its old addon
    assert state["g13_overlay_recasts"] is True
    assert state["enemy_bar_debuff_timers"] is True
    assert state["overlay_fonts_protocol"] == 2
    assert state["find_max_lines"] == 21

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
    settings.update(overlay_size_g13=78, g13_overlay_see_through=60, g13_overlay_font="Segoe UI Variable",
                    enemy_bar_debuff_timers=False)
    settings["invite_names"] = ",".join(a + b + "x" * 14 for a in "abcde" for b in "abcdefgh")
    tools = small_addons.wire_values(settings, overlay_look.themes())
    assert len(small_addons.invite_names(settings["invite_names"])) == 40
    assert tools.endswith("|g13recasts,1|g13font,Segoe UI Variable|g13,1,keycaps,nexus,1,70,60")
    g.queued = f"SMALL_ADDONS|{session}|{nonce}|{tools}|parser,-,1"
    lua.execute("t=t+1; events['prerender']()")
    assert (data / "small-addons.txt").read_text().strip() == tools
    g.tools_loader = (home / "nexus_overlay" / "small_addons.lua").as_posix()
    g.addon_home = home.as_posix() + "/"
    assert lua.eval("assert(loadfile(tools_loader))().new(addon_home).settings.enemy_bar_debuff_timers") is False
    # F22: the per-overlay fonts arrive, a bad name is refused, and nothing complains in chat.
    for fonts in ("Georgia|Consolas|Segoe UI|Cascadia Code|Calibri", "Georgia|bad;font|a|b|c"):
        g.queued = f"OVERLAY_FONTS|{session}|{nonce}|{fonts}"
        lua.execute("t=t+1; events['prerender']()")
    lua.execute("sent={}; events['addon command']('moved', 'g13', '40', '60')")
    assert (data / "g13-position-Smalls.lua").read_text() == "return {x=40, y=60}\n"
    assert any('"LAYOUT_DRAGGED"' in m and '"nexus.g13":[40,60]' in m for m in lua.globals().sent.values())
    assert lua.eval("events['keyboard'](88, true, 0, false)") is True
    assert lua.eval("events['keyboard'](88, true, 0, false)") is True
    assert lua.eval("events['keyboard'](88, false, 0, false)") is True
    assert list(g.announced.values())[-1] == "nexus_overlay clean_screen on"
    # S53: another addon that loaded later asks, and hears the current state again (one topic, or all).
    lua.execute("announced={}; events['unhandled command']('nexus_overlay', 'skillchain', 'query')")
    assert list(g.announced.values()) == ["nexus_overlay skillchain on"]
    lua.execute("announced={}; events['unhandled command']('nexus_overlay', 'all', 'query')")
    assert list(g.announced.values())[:3] == ["nexus_overlay enemy_target_bar on", "nexus_overlay skillchain on",
                                              "nexus_overlay clean_screen on"]
    assert list(g.announced.values())[3].startswith("nexus_overlay g13_overlay ")
    lua.execute("events['unload'](); announced={}")
    g.theme_json = lua.table_from(json.loads((ROOT / "themes.json").read_text(encoding="utf-8")), recursive=True)
    lua.execute((home / "VanadielNexus.lua").read_text(encoding="utf-8"))
    lua.execute("events['load']()")
    assert g.announced[1] == "nexus_overlay enemy_target_bar on"
    assert g.announced[2] == "nexus_overlay skillchain on"


def _make_fake_status_dat(color_bgra: bytes) -> bytes:
    """Build a minimal 2-entry 57.DAT (entry 2 = Sleep) in FFXI's exact 0x1800-byte layout."""
    entry_size = 0x1800
    header_at = 0x295
    blank = bytearray(entry_size)
    icon_entry = bytearray(entry_size)
    # BITMAPINFOHEADER: size=40, width=32, height=32, planes=1, bpp=32
    struct.pack_into("<IIIHH", icon_entry, header_at, 40, 32, 32, 1, 32)
    pixels = color_bgra * (32 * 32)
    icon_entry[header_at + 40:header_at + 40 + len(pixels)] = pixels
    return bytes(blank) + bytes(blank) + bytes(icon_entry)


def test_status_icons_xipivot_order_fallback_and_cache_refresh(tmp_path):
    lupa = pytest.importorskip("lupa.lua51")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    addons_dir = tmp_path / "Windower4" / "addons"
    pivot_dir = addons_dir / "XIPivot" / "data"
    pivot_dir.mkdir(parents=True)
    ffxi_dir = tmp_path / "FFXI"
    game_dat = ffxi_dir / "ROM" / "119" / "57.DAT"
    game_dat.parent.mkdir(parents=True)

    # Distinct BGRA colors so we can prove which DAT was actually extracted.
    dat_game = _make_fake_status_dat(b"\x10\x20\x30\x80")
    dat_second = _make_fake_status_dat(b"\x40\x80\xC0\x80")
    dat_third = _make_fake_status_dat(b"\xAA\x55\x11\x80")
    game_dat.write_bytes(dat_game)

    second_dat = pivot_dir / "DATs" / "SecondPack" / "ROM" / "119" / "57.DAT"
    third_dat = pivot_dir / "DATs" / "ThirdPack" / "ROM" / "119" / "57.DAT"
    second_dat.parent.mkdir(parents=True)
    third_dat.parent.mkdir(parents=True)
    second_dat.write_bytes(dat_second)
    third_dat.write_bytes(dat_third)

    settings_xml = pivot_dir / "settings.xml"
    settings_xml.write_text(
        "<settings><global><overlays>EmptyFirst, SecondPack, ThirdPack</overlays></global></settings>\n",
        encoding="utf-8",
    )

    lua.globals().windower = lua.table_from({
        "ffxi_path": ffxi_dir.as_posix(),
        "addon_path": (addons_dir / "VanadielNexus").as_posix() + "/",
    })
    lua.globals()._py_bit = lua.table_from({
        "band": lambda a, b: int(a) & int(b),
        "bxor": lambda a, b: (int(a) ^ int(b)) & 0xFFFFFFFF,
        "rshift": lambda a, n: (int(a) & 0xFFFFFFFF) >> int(n),
        "bnot": lambda a: (~int(a)) & 0xFFFFFFFF,
    })
    lua.execute("package.preload.bit = function() return _py_bit end")
    icons = lua.execute((ROOT / "status_icons.lua").read_text(encoding="utf-8"))

    # Walks <overlays> in configured order, skipping EmptyFirst (no 57.DAT), picking SecondPack over ThirdPack.
    assert Path(icons.find_dat(addons_dir.as_posix())) == second_dat

    # Reversing order picks ThirdPack first.
    settings_xml.write_text(
        "<settings><global><overlays>ThirdPack, SecondPack</overlays></global></settings>\n",
        encoding="utf-8",
    )
    assert Path(icons.find_dat(addons_dir.as_posix())) == third_dat

    # Falling back when no XIPivot overlay supplies 57.DAT picks the game's ROM/119/57.DAT.
    settings_xml.write_text(
        "<settings><global><overlays>EmptyFirst</overlays></global></settings>\n",
        encoding="utf-8",
    )
    assert Path(icons.find_dat(addons_dir.as_posix())) == game_dat

    # Verify Overlay:load_icons() caches by fingerprint and re-extracts automatically when the source changes.
    assert install_addon(str(tmp_path / "Windower4"))
    vn_dir = addons_dir / "VanadielNexus"
    data_dir = vn_dir / "data"
    data_dir.mkdir(exist_ok=True)
    lua.globals().theme_json = lua.table_from(json.loads((ROOT / "themes.json").read_text(encoding="utf-8")), recursive=True)
    lua.execute("""
        package.preload.json = function() return {parse=function() return theme_json end} end
        windower.dir_exists = function(p) return false end
        windower.create_dir = function() end
        windower.add_to_chat = function() end
        windower.ffxi = {}
    """)
    lua.globals().windower.dir_exists = lambda p: Path(p).is_dir()
    lua.globals().windower.create_dir = lambda p: Path(p).mkdir(parents=True, exist_ok=True)
    lua.globals().windower.file_exists = lambda p: Path(p).is_file()
    Overlay = lua.execute((vn_dir / "nexus_overlay" / "overlays.lua").read_text(encoding="utf-8"))

    settings_xml.write_text(
        "<settings><global><overlays>SecondPack</overlays></global></settings>\n",
        encoding="utf-8",
    )
    ov = Overlay.new(vn_dir.as_posix() + "/", lua.table(), lambda: 100.0)
    ov.load_icons(ov)
    png_path = data_dir / "overlay-icons" / "2.png"
    ready_path = data_dir / "overlay-icons" / "ready.txt"
    assert png_path.is_file()
    first_png = png_path.read_bytes()
    first_ready = ready_path.read_text(encoding="utf-8").strip()
    assert first_ready.startswith("v2|") and "secondpack" in first_ready

    # Reloading with the same source DAT does NOT re-extract (cached fingerprint matches).
    png_path.write_bytes(b"cached-sentinel")
    lua.globals().theme_json = lua.table_from(json.loads((ROOT / "themes.json").read_text(encoding="utf-8")), recursive=True)
    ov_cached = Overlay.new(vn_dir.as_posix() + "/", lua.table(), lambda: 100.0)
    ov_cached.load_icons(ov_cached)
    assert png_path.read_bytes() == b"cached-sentinel"

    # Switch XIPivot to ThirdPack and reload -> cache refreshes automatically with new pixels!
    settings_xml.write_text(
        "<settings><global><overlays>ThirdPack</overlays></global></settings>\n",
        encoding="utf-8",
    )
    lua.globals().theme_json = lua.table_from(json.loads((ROOT / "themes.json").read_text(encoding="utf-8")), recursive=True)
    ov2 = Overlay.new(vn_dir.as_posix() + "/", lua.table(), lambda: 100.0)
    ov2.load_icons(ov2)
    second_png = png_path.read_bytes()
    second_ready = ready_path.read_text(encoding="utf-8").strip()
    assert second_png != first_png and second_png != b"cached-sentinel"
    assert "thirdpack" in second_ready

    # Updating the DAT file in place (same path, changed bytes) also triggers re-extraction!
    third_dat.write_bytes(_make_fake_status_dat(b"\x22\xEE\x44\x80"))
    lua.globals().theme_json = lua.table_from(json.loads((ROOT / "themes.json").read_text(encoding="utf-8")), recursive=True)
    ov3 = Overlay.new(vn_dir.as_posix() + "/", lua.table(), lambda: 100.0)
    ov3.load_icons(ov3)
    assert png_path.read_bytes() != second_png
    assert ready_path.read_text(encoding="utf-8").strip() != second_ready


def test_target_view_all_five_looks_box_toggle_always_red_and_icons():
    lupa = pytest.importorskip("lupa.lua51")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.globals().root = ROOT.as_posix() + "/"
    lua.globals().themes_raw = lua.table_from(
        json.loads((ROOT / "themes.json").read_text(encoding="utf-8")), recursive=True
    )
    lua.execute("""
        Pieces = assert(loadfile(root .. 'pieces.lua'))()
        View = assert(loadfile(root .. 'target_view.lua'))()
        for _, theme in pairs(themes_raw) do
            for _, field in ipairs{'panel', 'header', 'edge', 'text', 'muted', 'outline', 'track'} do
                theme[field] = Pieces.color(theme[field])
            end
        end
        function make_mock()
            local imgs, txts = {}, {}
            local function make_obj(store)
                local obj = {visible=false, set={}}
                local mt = {__index = function(self, k)
                    if k == 'show' then return function() self.visible = true end end
                    if k == 'hide' then return function() self.visible = false end end
                    if k == 'destroy' then return function() self.visible = false end end
                    if k == 'extents' then return function() return 40, 14 end end
                    if k == 'path' then return function(_, p) self.file = p end end
                    return function(_, a, b, c) self.set[k] = {a, b, c} end
                end}
                setmetatable(obj, mt)
                store[#store + 1] = obj
                return obj
            end
            local screen = Pieces.new(root,
                {new=function() return make_obj(imgs) end},
                {new=function() return make_obj(txts) end})
            return screen, imgs, txts
        end
        function render(opts)
            local screen, imgs, txts = make_mock()
            local w, h = View.draw(screen, opts)
            local vis_imgs, vis_txts = {}, {}
            for _, o in ipairs(imgs) do if o.visible then vis_imgs[#vis_imgs + 1] = o end end
            for _, o in ipairs(txts) do if o.visible then vis_txts[#vis_txts + 1] = o end end
            return w, h, vis_imgs, vis_txts
        end
    """)

    materials = {
        "crystal": {"mark": 1, "panel": [23, 36, 54], "header": [36, 61, 87], "edge": [136, 233, 255],
                    "text": [239, 250, 255], "muted": [181, 225, 237], "outline": [9, 16, 28],
                    "track": [53, 72, 103], "alpha": 241, "light": False},
        "brass": {"mark": 2, "panel": [41, 36, 32], "header": [64, 54, 43], "edge": [209, 167, 101],
                  "text": [255, 241, 215], "muted": [226, 195, 147], "outline": [21, 16, 11],
                  "track": [81, 66, 53], "alpha": 247, "light": False},
        "runestone": {"mark": 3, "panel": [20, 48, 45], "header": [41, 67, 63], "edge": [134, 198, 168],
                      "text": [232, 255, 242], "muted": [184, 217, 201], "outline": [8, 27, 23],
                      "track": [54, 87, 81], "alpha": 247, "light": False},
    }

    def run_draw(look, box=True, always_red=False, hpp=72, material=None):
        opts = lua.table_from({
            "x": 20, "y": 40, "scale": 1.0, "see_through": 0,
            "look": look, "box": box, "always_red": always_red,
            "target": {"name": "Apex Bat", "hpp": hpp, "index": 0x1A4},
            "claim": "party", "enemy": True, "level": 129,
            "victim": {"id": 9, "name": "Tiny", "hpp": 80}, "player_id": 1,
            "cast": {"label": "Readying", "name": "Sonic Boom", "start": 98, "duration": 4},
            "now": 100, "trail": hpp, "fade": 0,
            "buffs": [33, 40], "debuffs": [2, 13, 19],
            "debuff_labels": {2: "1:00", 13: "59"},
        }, recursive=True)
        opts.theme = lua.table_from(materials[material], recursive=True) if material else lua.globals().themes_raw.nexus
        opts.material = opts.theme if material else None
        opts.icon = lambda i: f"icons/{i}.png"
        return lua.globals().render(opts)

    # All 5 looks + Box ON/OFF + always-red ON/OFF.
    for look in ("panel", "framed", "ffxi", "ffxiv", "ffxiv-legacy"):
        w_on, h_on, imgs_on, txts_on = run_draw(look, box=True, always_red=False, hpp=72)
        w_off, h_off, imgs_off, txts_off = run_draw(look, box=False, always_red=False, hpp=72)
        assert w_on == 390 and w_off == 390
        # Panel masks appear ONLY when box=True.
        assert any(o.file and "panel_tl.png" in o.file for o in imgs_on.values())
        assert not any(o.file and "panel_tl.png" in o.file for o in imgs_off.values())
        # Unboxed text bumps stroke width to 2 for bright-scene readability.
        assert all(o.set.stroke_width[1] == 2 for o in txts_off.values())
        # Upgraded 24x24 dark-backed 1px-rimmed icon tiles (3 sprites per icon: well, icon, rim) + 30px pitch.
        wells = [o for o in imgs_on.values() if o.file and o.file.endswith("icon_well.png")]
        rims = [o for o in imgs_on.values() if o.file and o.file.endswith("icon_rim.png")]
        assert len(wells) == 5 and len(rims) == 5
        assert all(o.set.size[1] == 24 and o.set.size[2] == 24 for o in wells)
        buff_xs = sorted(o.set.pos[1] for o in wells[:2])
        assert buff_xs[1] - buff_xs[0] == 30
        # 36px status row height reserves 12px timer lane under each 24px tile.
        assert wells[2].set.pos[2] - wells[0].set.pos[2] == 36
        labels = {o.set.text[1]: o for o in txts_on.values()}
        assert labels["1:00"].set.pos[2] > wells[2].set.pos[2] + 24
        assert labels["59"].set.pos[1] > labels["1:00"].set.pos[1]
        # Classic looks use 3-sliced cap_l / track_mid / cap_r / bar_fill textures.
        if look in ("ffxi", "ffxiv", "ffxiv-legacy"):
            files = [o.file for o in imgs_on.values() if o.file]
            assert any(f"classic/{look}/cap_l.png" in f for f in files)
            assert any(f"classic/{look}/track_mid.png" in f for f in files)
            assert any(f"classic/{look}/cap_r.png" in f for f in files)
            assert any(f"classic/{look}/bar_fill.png" in f for f in files)
        # Always-red turns the HP fill solid red even at 72% HP in every look.
        _, _, imgs_red, _ = run_draw(look, box=True, always_red=True, hpp=72)
        if look in ("ffxi", "ffxiv", "ffxiv-legacy"):
            hp_norm = next(o for o in imgs_on.values() if o.file and o.file.endswith("bar_fill.png"))
            hp_red = next(o for o in imgs_red.values() if o.file and o.file.endswith("bar_fill.png"))
            assert hp_norm.set.color[2] > hp_norm.set.color[1]  # green at 72%
            assert hp_red.set.color[1] > 200 and hp_red.set.color[2] < 120  # red when always_red=True
        else:
            bar_on = [o for o in imgs_on.values() if o.file and o.file.endswith("cap_tl.png")]
            bar_red = [o for o in imgs_red.values() if o.file and o.file.endswith("cap_tl.png")]
            assert any(o.set.color[2] == 210 for o in bar_on)  # green HP bar at 72%
            assert not any(o.set.color[2] == 210 for o in bar_red)
            assert any(o.set.color[1] == 249 and o.set.color[2] == 108 for o in bar_red)  # red HP bar when always_red=True

    # A player's long buff list goes on more lines and the box grows; an enemy's stays on one line.
    def run_rows(count, wrap):
        return lua.globals().render(lua.table_from({
            "x": 20, "y": 40, "scale": 1.5, "see_through": 0, "look": "panel", "theme": lua.globals().themes_raw.nexus,
            "target": {"name": "Fern", "hpp": 100, "index": 1}, "claim": "open", "enemy": False, "now": 100,
            "trail": 100, "fade": 0, "buffs": list(range(1, count + 1)), "debuffs": [2], "wrap": wrap,
            "icon": lambda i: f"icons/{i}.png"}, recursive=True))

    heights = {}
    for count, wrap, shown, lines in ((10, True, 10, 1), (11, True, 11, 2), (32, True, 32, 4), (32, False, 10, 1)):
        width, height, imgs, _ = run_rows(count, wrap)
        wells = [o for o in imgs.values() if o.file and o.file.endswith("icon_well.png")]
        assert len(wells) == shown + 1
        assert len({o.set.pos[2] for o in wells}) == lines + 1
        assert max(o.set.pos[1] + o.set.size[1] for o in wells) <= 20 + width
        assert max(o.set.pos[2] + o.set.size[2] for o in wells) <= 40 + height
        heights[count, wrap] = height
    assert heights[10, True] == heights[32, False] < heights[11, True] < heights[32, True]

    # Framed with Box OFF keeps the thin accent line and material corner marks.
    for mat, expected_art in (("crystal", "material_crystal.png"), ("runestone", "material_rune.png")):
        _, _, imgs_mat_off, _ = run_draw("framed", box=False, material=mat)
        assert not any(o.file and "panel_tl.png" in o.file for o in imgs_mat_off.values())
        assert sum(1 for o in imgs_mat_off.values() if o.file and expected_art in o.file) == 2

    # Framed at low HP (18%) prefixes '! ' on the enemy name.
    _, _, _, txts_low = run_draw("framed", box=True, hpp=18)
    assert any(o.set.text[1] == "! Apex Bat" for o in txts_low.values())


def test_protocol_v5_wire_persistence_and_same_as_player_look(tmp_path):
    assert install_addon(str(tmp_path))
    home = tmp_path / "addons/VanadielNexus"
    data = home / "data"
    data.mkdir()
    lua = _load_addon(5556)
    g = lua.globals()
    g.windower.addon_path = home.as_posix() + "/"
    g.theme_json = lua.table_from(json.loads((ROOT / "themes.json").read_text(encoding="utf-8")), recursive=True)
    lua.execute("""
        package.preload.json = function() return {parse=function() return theme_json end} end
        windower.ffxi.get_player=function() return {id=5, name='Smalls'} end
        windower.ffxi.get_party=function() return {} end
        windower.ffxi.get_abilities=function() return {} end
        windower.send_ipc_message=function() end
        windower.ffxi.get_mob_by_target=function() end
        windower.add_to_chat=function(_, text) error(text) end
        windower.send_command=function() end
    """)
    lua.execute((home / "VanadielNexus.lua").read_text(encoding="utf-8"))
    lua.execute("events['load']()")
    packets, _ = decode_sent(lua)
    session, nonce = packets[0]["session_id"], "c" * 32
    g.queued = f"SCAN|{nonce}|{session}"
    lua.execute("sent={}; t=100; os.clock=function() return t end; events['prerender']()")

    # Send protocol v5 (15 value fields / 18 total parts) with Framed + brass + Box OFF + always red ON.
    config = "1|1|nexus|brass|100|0|0|0|global|1|0|100|framed|0|1"
    g.queued = f"OVERLAY_LOOK|{session}|{nonce}|{config}"
    lua.execute("t=t+1; events['prerender']()")
    assert (data / "overlay-look.txt").read_text(encoding="utf-8").strip() == config

    # Also test Overlay:resolve_enemy_look() for 'same' following player_bars_look.
    g.theme_json = lua.table_from(json.loads((ROOT / "themes.json").read_text(encoding="utf-8")), recursive=True)
    Overlay = lua.execute((home / "nexus_overlay" / "overlays.lua").read_text(encoding="utf-8"))
    ov = Overlay.new(home.as_posix() + "/", lua.table(), lambda: 100.0)
    assert ov.settings.enemy_look == "framed"
    assert ov.settings.boxes.enemy is False
    assert ov.settings.enemy_always_red is True
    ov.settings.enemy_look = "same"
    ov.small_addons = lua.table_from({"settings": {"player": {"look": "ffxiv-legacy"}}}, recursive=True)
    assert ov.resolve_enemy_look(ov, lua.table_from({"name": "Smalls"})) == "ffxiv-legacy"
    ov.small_addons = lua.table_from({"settings": {"player": {"look": "open"}}}, recursive=True)
    assert ov.resolve_enemy_look(ov, lua.table_from({"name": "Smalls"})) == "framed"

    # Protocol v6 (16 value fields / 19 total parts) persists enemy_hp_bar_length and rejects out-of-range values.
    config_v6 = "1|1|nexus|brass|100|0|0|0|global|1|0|100|framed|0|1|160"
    g.queued = f"OVERLAY_LOOK|{session}|{nonce}|{config_v6}"
    lua.execute("t=t+1; events['prerender']()")
    assert (data / "overlay-look.txt").read_text(encoding="utf-8").strip() == config_v6
    for bad_len in ("59", "161", "abc"):
        g.queued = f"OVERLAY_LOOK|{session}|{nonce}|1|1|nexus|brass|100|0|0|0|global|1|0|100|framed|0|1|{bad_len}"
        lua.execute("t=t+1; events['prerender']()")
        assert (data / "overlay-look.txt").read_text(encoding="utf-8").strip() == config_v6
    g.theme_json = lua.table_from(json.loads((ROOT / "themes.json").read_text(encoding="utf-8")), recursive=True)
    ov6 = Overlay.new(home.as_posix() + "/", lua.table(), lambda: 100.0)
    assert ov6.settings.enemy_hp_length == pytest.approx(1.6)


def test_target_view_hp_bar_length_60_100_160_every_look_and_f27_lift():
    lupa = pytest.importorskip("lupa.lua51")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.globals().root = ROOT.as_posix() + "/"
    lua.globals().themes_raw = lua.table_from(
        json.loads((ROOT / "themes.json").read_text(encoding="utf-8")), recursive=True
    )
    lua.execute("""
        Pieces = assert(loadfile(root .. 'pieces.lua'))()
        View = assert(loadfile(root .. 'target_view.lua'))()
        for _, theme in pairs(themes_raw) do
            for _, field in ipairs{'panel', 'header', 'edge', 'text', 'muted', 'outline', 'track'} do
                theme[field] = Pieces.color(theme[field])
            end
        end
        function render_len(look, box, hp_len)
            local imgs, txts = {}, {}
            local function make_obj(store)
                local obj = {visible=false, set={}}
                setmetatable(obj, {__index = function(self, k)
                    if k == 'show' then return function() self.visible = true end end
                    if k == 'hide' then return function() self.visible = false end end
                    if k == 'destroy' then return function() self.visible = false end end
                    if k == 'extents' then return function() return 40, 14 end end
                    if k == 'path' then return function(_, p) self.file = p end end
                    return function(_, a, b, c) self.set[k] = {a, b, c} end
                end})
                store[#store + 1] = obj
                return obj
            end
            local screen = Pieces.new(root,
                {new=function() return make_obj(imgs) end},
                {new=function() return make_obj(txts) end})
            local w, h = View.draw(screen, {
                x = 20, y = 40, scale = 1.0, see_through = 0,
                look = look, box = box, always_red = false, hp_length = hp_len,
                theme = themes_raw.nexus,
                target = {name = 'Apex Bat', hpp = 72, index = 0x1A4},
                claim = 'party', enemy = true, level = 129,
                victim = {id = 9, name = 'Tiny', hpp = 80}, player_id = 1,
                cast = {label = 'Readying', name = 'Sonic Boom', start = 98, duration = 4},
                now = 100, trail = 72, fade = 0,
                buffs = {33, 40}, debuffs = {2, 13},
                debuff_labels = {[2] = '1:00', [13] = '59'},
                icon = function(i) return 'icons/' .. i .. '.png' end,
            })
            local vis_imgs, vis_txts = {}, {}
            for _, o in ipairs(imgs) do if o.visible then vis_imgs[#vis_imgs + 1] = o end end
            for _, o in ipairs(txts) do if o.visible then vis_txts[#vis_txts + 1] = o end end
            return w, h, vis_imgs, vis_txts
        end
    """)

    expected_bar_w = {0.6: 221, 1.0: 368, 1.6: 589}
    expected_total_w = {0.6: 390, 1.0: 390, 1.6: 611}

    for look in ("panel", "framed", "ffxi", "ffxiv", "ffxiv-legacy"):
        for box in (True, False):
            baseline_icon_pos = None
            baseline_timer_pos = None
            for hp_len in (0.6, 1.0, 1.6):
                w, _h, imgs, txts = lua.globals().render_len(look, box, hp_len)
                assert w == expected_total_w[hp_len]
                # HP bar width matches hp_len * 368 in every look
                if look in ("ffxi", "ffxiv", "ffxiv-legacy"):
                    cap_l = next(o for o in imgs.values() if o.file and o.file.endswith("cap_l.png") and o.set.pos[2] == 75)
                    cap_r = next(o for o in imgs.values() if o.file and o.file.endswith("cap_r.png") and o.set.pos[2] == 75)
                    bar_span = (cap_r.set.pos[1] + cap_r.set.size[1]) - cap_l.set.pos[1]
                    assert bar_span == expected_bar_w[hp_len]
                else:
                    # Track pill at y=75 (bars_y = 40 + 22 + 13 = 75) has left/right corners spanning hp_w
                    track_tl = [o for o in imgs.values() if o.file and o.file.endswith("cap_tl.png") and o.set.pos[2] == 75]
                    track_tr = [o for o in imgs.values() if o.file and o.file.endswith("cap_tr.png") and o.set.pos[2] == 75]
                    bar_span = max((r.set.pos[1] + r.set.size[1]) - l.set.pos[1] for l, r in zip(track_tl, track_tr))
                    assert bar_span == expected_bar_w[hp_len]

                # Name line stays at y + 5 - lift; F27 lift applies cleanly for Framed with Box OFF
                name_txt = next(o for o in txts.values() if o.set.text[1] == "Apex Bat")
                expected_name_y = 42 if (look == "framed" and not box) else 45
                assert name_txt.set.pos[1] == 31
                assert name_txt.set.pos[2] == expected_name_y
                if look == "framed" and not box:
                    # F27 hairline at y + 22 + 8 = 70 sits cleanly between name (y=42) and HP bar (y=75)
                    hair = [o for o in imgs.values() if o.set.pos[2] == 70 and o.set.size[2] == 1]
                    assert hair, "Framed Box OFF hairline missing at y=70"

                # Debuff icons and timer lane stay at the exact same positions across 60/100/160
                wells = [(o.set.pos[1], o.set.pos[2]) for o in imgs.values() if o.file and o.file.endswith("icon_well.png")]
                timers = {o.set.text[1]: (o.set.pos[1], o.set.pos[2]) for o in txts.values() if o.set.text[1] in ("1:00", "59")}
                if baseline_icon_pos is None:
                    baseline_icon_pos, baseline_timer_pos = wells, timers
                else:
                    assert wells == baseline_icon_pos
                    assert timers == baseline_timer_pos
