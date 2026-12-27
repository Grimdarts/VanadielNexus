from pathlib import Path

import pytest

from vanadiel_nexus.core.small_addons import dock_values, parser_board_values, search, wire_values
from vanadiel_nexus.core.setup_check import install_addon


def test_off_defaults_and_exact_name_wire():
    assert wire_values({}, {}) == "0|0|0|0|0|0|0|global|-|boxes|player,0,saved,saved,saved,saved,global,0,saved|party,0,game,global|debufftimers,1|panel,0,nexus,90,0,1,1|panelfont,Segoe UI|g13box,1|g13marker,top|g13recasts,1|g13font,Segoe UI|g13,0,keycaps,nexus,1,90,0"
    assert wire_values({"accept_invites": True, "invite_names": "Dawn, DAWN Night bad|name"}, {}) == (
        "0|1|0|0|0|0|0|global|dawn,night|boxes|player,0,saved,saved,saved,saved,global,0,saved|party,0,game,global|debufftimers,1|panel,0,nexus,90,0,1,1|panelfont,Segoe UI|g13box,1|g13marker,top|g13recasts,1|g13font,Segoe UI|g13,0,keycaps,nexus,1,90,0")


def test_parser_board_wire_defaults_and_sanitizes_saved_values():
    default = "parserboard,0,medium,framed,global,1,8,Segoe UI"
    assert parser_board_values({}, {}) == default
    assert parser_board_values({
        "parser_board_enabled": 1, "parser_board_size": "large", "parser_board_look": [],
        "parser_board_theme": "unknown", "parser_board_box": None, "parser_board_max_rows": 5.0,
        "parser_board_font": "Arial|extra",
    }, {}) == default
    assert parser_board_values({
        "overlay_font": "Trebuchet MS", "parser_board_font": "global",
        "parser_board_theme": "parchment", "parser_board_max_rows": 18,
    }, {"parchment": {}}) == "parserboard,0,medium,framed,parchment,1,18,Trebuchet MS"
    assert parser_board_values({
        "parser_board_look": "same", "parser_board_theme": "runestone", "player_bars_theme": "brass",
    }, {}) == "parserboard,0,medium,same,brass,1,8,Segoe UI"


def test_g13_appearance_overrides_shared_defaults_independently_of_recasts():
    shared = {"g13_overlay": True, "overlay_text_size": 120,
              "overlay_see_through": 30, "overlay_font": "Trebuchet MS"}
    assert wire_values(shared, {}).endswith("|g13font,Trebuchet MS|g13,1,keycaps,nexus,1,90,30")
    settings = dict(shared, overlay_size_g13=78, g13_overlay_see_through=0, g13_overlay_font="Cascadia Code")
    wire = wire_values(settings, {})
    assert wire.endswith("|g13font,Cascadia Code|g13,1,keycaps,nexus,1,70,0")
    assert wire.replace("|g13recasts,1|", "|g13recasts,0|") == wire_values(
        dict(settings, g13_overlay_recasts=False), {})
    invalid = dict(shared, overlay_size_g13=True, g13_overlay_see_through="0", g13_overlay_font="Segoe UI|extra")
    assert wire_values(invalid, {}).endswith("|g13font,Segoe UI|g13,1,keycaps,nexus,1,90,30")


def test_status_panel_settings_round_trip(lua):
    wire = wire_values({"status_panel": True, "status_panel_font": "Consolas", "status_panel_theme": "frost",
                        "overlay_size_panel": 180, "status_panel_see_through": 35,
                        "status_panel_box": False, "status_panel_job_lines": False}, {"frost": {}})
    lua.globals().wire = wire
    lua.execute("""
        tool:configure(wire)
        tool = Tools.new(root, clock)
        local p = tool.settings.panel
        assert(p.enabled and p.theme=='frost' and p.size==162 and p.see==35)
        assert(not p.box and not p.job_lines and p.font=='Consolas')
        tool:configure('0|0|0|0|0|0|0|global|-')
        assert(tool.settings.panel.font=='Consolas')
    """)


def test_saved_search_rolls_up_each_bag_and_caps_chat():
    item = {"name": "Iron Ore", "bag": "Case", "count": 2}
    scans = {"Dawn": [item, item], "Night": [{**item, "bag": "Sack"}], "Imported: Demo": [item]}
    assert search(scans, {"Dawn": 60}, "on o", 180, limit=1) == [
        "Iron Ore ×4 · Dawn, Case · 2m ago", "1 more. Try a more specific name."]
    assert "scan age unknown" in search(scans, {}, "ore", 180)[-1]
    assert search({}, {}, "ore", 180)[0].startswith("No inventory scans")
    assert search(scans, {}, "dirt", 180)[0].startswith("No matches")


@pytest.fixture
def lua(tmp_path):
    runtime = pytest.importorskip("lupa.lua51").LuaRuntime()
    assert install_addon(str(tmp_path))
    root = tmp_path / "addons/VanadielNexus"
    (root / "data").mkdir()
    runtime.globals().root = root.as_posix() + "/"
    runtime.execute("""
        now, commands, messages = 0, {}, {}
        party, treasure = {party1_count=1}, {}
        player = {main_job='WAR', sub_job='NIN'}
        windower = {
            dir_exists=function() return true end,
            send_command=function(command) commands[#commands+1]=command end,
            add_to_chat=function(_, text) messages[#messages+1]=text end,
            ffxi={
                get_player=function() return player end,
                get_party=function() return party end,
                get_items=function() return treasure end,
            },
        }
        Tools = assert(loadfile(root .. 'nexus_overlay/small_addons.lua'))()
        clock = function() return now end
        tool = Tools.new(root, clock)
    """)
    return runtime


def test_azure_events_and_saved_switch(lua):
    lua.execute("tool:job_event(0); tool:tick()")
    assert lua.eval("#commands") == 0


    lua.execute("""
        tool:configure('1|0|0|0|0|0|0|global|-')
        tool = Tools.new(root, clock)
        tool:job_event(0); tool:tick()
        player = {main_job='RUN', sub_job='BLU'}
        tool:job_event(2); tool:tick()
    """)
    assert lua.eval("#commands") == 0
    lua.execute("""
        now=2; tool:tick()
        tool:job_event(0); tool:tick()
        player.main_job='WAR'; tool:job_event(0); tool:tick()
        player.sub_job='NIN'; tool:job_event(0); tool:tick()
        player.main_job='BLU'; tool:job_event(0); tool:tick()
    """)
    assert list(lua.globals().commands.values()) == [
        "lua load azuresets", "lua unload azuresets", "lua load azuresets"]


def test_dock_grace_manual_override_and_per_edge_offsets(lua):
    lua.execute("""
        local Dock=loadfile(root..'nexus_overlay/dock.lua')()
        local options={path=root..'data/parser-dock-Dawn.txt',dir=root..'data/',windower=windower,clock=clock}
        local dock=Dock.new(options)
        dock.config=assert(Dock.decode('1,right,live,instant,1'))
        assert(dock.docked)
        dock:combat('running')
        now=10; dock:combat('auto_paused')
        now=12.9; dock:combat('auto_paused'); assert(dock.docked)
        dock:combat('running'); assert(dock.docked)
        now=13; dock:combat('auto_paused')
        now=16; dock:combat('auto_paused'); assert(not dock.docked)
        dock:combat('running'); assert(dock.docked)
        dock:combat('running',true); dock:toggle('open')
        now=20; dock:combat('auto_paused')
        now=30; dock:combat('auto_paused'); assert(not dock.docked)
        dock.offsets.right=240
        dock.offsets.bottom=480
        dock:save()
        local resumed=Dock.new(options)
        assert(not resumed.docked and resumed.offsets.right==240 and resumed.offsets.bottom==480)
    """)


def test_invite_refusals_pool_and_case(lua):
    lua.execute("""
        tool:party_invite('Dawn')
        tool:configure('0|1|0|0|0|0|0|global|-'); tool:party_invite('Dawn')
        tool:configure('0|1|0|0|0|0|0|global|dawn')
        tool:party_invite('Dawner')
        party.party1_count=2; tool:party_invite('Dawn')
        party.party1_count=1; party.a10={}; tool:party_invite('Dawn')
        party.a10=nil; treasure[0]={}; tool:party_invite('DAWN')
    """)
    assert lua.eval("#commands") == 0
    lua.execute("""
        now=1; tool:tick()
        assert(#commands == 0)
        treasure={}; now=2; tool:tick()
        treasure[0]={}; tool:party_invite('DAWN'); tool:party_invite('Other')
        treasure={}; now=3; tool:tick()
        treasure[0]={}; tool:party_invite('DAWN')
        treasure={}; now=94; tool:tick()
    """)
    assert list(lua.globals().commands.values()) == ["input /join"]


def test_find_reply_and_closed_app(lua):
    lua.execute("""
        sent = function(query, id) assert(query == 'ore'); last_id=id end
        tool:find('ore', '', sent)
        assert(#messages == 0)
        tool:configure('0|0|1|0|0|0|0|global|-')
        tool:find('ore', '', sent)
        tool:find('ore', 'challenge', sent)
        tool:find_result(last_id+1, '6f7265')
        tool:find_result(last_id, '6f7265')
        tool:find('ore', 'challenge', sent)
        now=4; tool:tick()
    """)
    assert len(lua.globals().messages) == 3
    assert lua.eval("messages[2]") == "[Nexus] ore"
    assert "Open Vana'diel Nexus" in lua.eval("messages[3]")


def test_find_reply_colors_the_item_and_the_place(lua):
    line = "Rem's Tale Ch.1 ×12 · Alpha, Mog Sack · 2h ago"
    more = "4 more. Try a more specific name."
    lua.globals().wire = "|".join(text.encode("utf-8").hex() for text in (line, more))
    lua.execute("""
        tool:configure('0|0|1|0|0|0|0|global|-')
        tool:find('ore', 'challenge', function(_, id) last_id=id end)
        tool:find_result(last_id, wire)
    """)
    assert lua.eval("messages[1]") == ("[Nexus] \x1e\x02Rem's Tale Ch.1\x1e\x08 ×12\x1e\x01 · "
                                       "\x1e\x05Alpha, Mog Sack\x1e\x01 · 2h ago")
    assert lua.eval("messages[2]") == "[Nexus] " + more


def test_info_readouts_only_read_selected_data(lua):
    lua.execute("""
        View = assert(loadfile(root .. 'nexus_overlay/info_view.lua'))()
        game = {get_mob_by_target=function(key)
            if key=='t' then return {distance=169} end
            if key=='me' then return {movement_speed=6} end
        end}
        cells = View.read(game, {zone=true, speed=true, distance=true}, 3725)
        timer = View.read({}, {zone=true}, 0)
    """)
    assert [lua.eval(f"cells[{i}][2]") for i in range(1, 4)] == ["1:02:05", "+20%", "13.00 yalms"]
    assert lua.eval("timer[1][2]") == "0:00:00"
    assert lua.eval("#timer") == 1


def test_distance_adds_height_and_pet_only_when_out(lua):
    lua.execute("""
        View = assert(loadfile(root .. 'nexus_overlay/info_view.lua'))()
        local pet_out = true
        game = {get_mob_by_target=function(key)
            if key=='t' then return {distance=169, z=-12.5} end
            if key=='me' then return {movement_speed=5, z=-10.1} end
            if key=='pet' and pet_out then return {distance=20.25} end
        end}
        cells = View.read(game, {distance=true}, 0)
        pet_out = false
        alone = View.read(game, {distance=true}, 0)
        none = View.read({get_mob_by_target=function() end}, {distance=true}, 0)
        width = View.size(cells, 'boxes', 1)
    """)
    assert [lua.eval(f"cells[{i}][1]") for i in range(1, 4)] == ["Target", "Height", "Pet"]
    assert [lua.eval(f"cells[{i}][2]") for i in range(1, 4)] == ["13.00 yalms", "2.4y", "4.50 yalms"]
    assert lua.eval("#alone") == 2
    assert [lua.eval(f"none[{i}][2]") for i in range(1, 3)] == ["--", "--"]
    assert lua.eval("width") == 8 + 2 * 4 + 126 + 104 + 126


def test_app_only_sends_settings_to_supported_addons():
    from types import SimpleNamespace
    from vanadiel_nexus.bridge.udp import GameBridge

    sent = []
    bridge = SimpleNamespace(_small_addons="0|1|0|0|0|0|0|global|dawn|strip",
                             _send_port=lambda value, port: sent.append((value, port)))
    older = SimpleNamespace(state={"overlay_protocol": 2}, port=5051)
    GameBridge._send_small_addons(bridge, older)
    assert sent == []
    current = SimpleNamespace(state={"small_addons_protocol": 1}, port=5052,
                              session_id="game", _session_challenge="test")
    GameBridge._send_small_addons(bridge, current)
    GameBridge._send_small_addons(bridge, current)
    assert sent == [("SMALL_ADDONS|game|test|0|1|0|0|0|0|0|global|dawn", 5052)]

    newer = SimpleNamespace(state={"small_addons_protocol": 2}, port=5053,
                            session_id="new", _session_challenge="test")
    GameBridge._send_small_addons(bridge, newer)
    assert sent[-1] == ("SMALL_ADDONS|new|test|0|1|0|0|0|0|0|global|dawn|strip", 5053)

    bridge._small_addons = wire_values({"g13_overlay": True, "g13_overlay_font": "Cascadia Code"}, {})
    newer.state["small_addons_protocol"] = 5
    GameBridge._send_small_addons(bridge, newer)
    assert sent[-1][0].endswith("|party,0,game,global|g13,1,keycaps,nexus,1,90,0")
    newer.state["g13_overlay_font"] = True
    GameBridge._send_small_addons(bridge, newer)
    assert sent[-1][0].endswith("|party,0,game,global|g13font,Cascadia Code|g13,1,keycaps,nexus,1,90,0")

    newer.state["g13_overlay_recasts"] = True
    GameBridge._send_small_addons(bridge, newer)
    assert sent[-1][0].endswith("|g13recasts,1|g13font,Cascadia Code|g13,1,keycaps,nexus,1,90,0")
    bridge._small_addons = wire_values({"g13_overlay_recasts": False}, {})
    GameBridge._send_small_addons(bridge, newer)
    assert sent[-1][0].endswith("|g13recasts,0|g13font,Segoe UI|g13,0,keycaps,nexus,1,90,0")
    assert "|debufftimers," not in sent[-1][0]
    newer.state["enemy_bar_debuff_timers"] = True
    bridge._small_addons = wire_values({"enemy_bar_debuff_timers": False}, {})
    GameBridge._send_small_addons(bridge, newer)
    assert "|debufftimers,0|g13recasts,1|" in sent[-1][0]
    assert "|g13box," not in sent[-1][0] and "|g13marker," not in sent[-1][0]
    newer.state["g13_overlay_polish"] = True
    bridge._small_addons = wire_values({"g13_overlay_box": False, "g13_overlay_marker": "left"}, {})
    GameBridge._send_small_addons(bridge, newer)
    assert "|debufftimers,1|g13box,0|g13marker,left|g13recasts,1|g13font,Segoe UI|g13," in sent[-1][0]
    assert "|panel," not in sent[-1][0]
    newer.state["status_panel_protocol"] = 1
    bridge._small_addons = wire_values({"status_panel": True, "status_panel_box": False}, {})
    GameBridge._send_small_addons(bridge, newer)
    assert "|panel,1,nexus,90,0,0,1|panelfont,Segoe UI|g13box," in sent[-1][0]


def test_g13_marker_and_box_wire_defaults_and_values():
    assert "|g13box,1|g13marker,top|" in wire_values({}, {})
    assert "|g13box,1|g13marker,top|" in wire_values({"g13_overlay_marker": "bogus"}, {})
    assert "|g13box,0|g13marker,left|" in wire_values({"g13_overlay_box": False, "g13_overlay_marker": "left"}, {})


def test_parser_board_wire_requires_the_capable_collector():
    from types import SimpleNamespace
    from vanadiel_nexus.bridge.udp import GameBridge

    sent = []
    collector = SimpleNamespace(state={"small_addons_protocol": 5, "parser_protocol": 1},
                                session_id="collector", _session_challenge="test", port=5051, key=("alice", 1))
    alt = SimpleNamespace(state={**collector.state, "parser_board_protocol": 1},
                          session_id="alt", _session_challenge="test", port=5052, key=("bob", 1))
    board = parser_board_values({"parser_board_enabled": True}, {})
    bridge = SimpleNamespace(_small_addons=wire_values({}, {}), _parser_board=board, _parser_session=collector,
                             _parser_generation=7, _send_port=lambda value, port: sent.append((value, port)))
    GameBridge._send_small_addons(bridge, collector)
    assert sent[-1][0].endswith("|parser,alice,7")
    GameBridge._send_small_addons(bridge, alt)
    assert sent[-1][0].endswith("|parser,-,7")
    collector.state["parser_board_protocol"] = 1
    GameBridge._send_small_addons(bridge, collector)
    assert sent[-1][0].endswith(f"|parser,alice,7|{board}")
    bridge._parser_dock = dock_values({"parser_dock": True, "parser_dock_edge": []}, "parser")
    bridge._g13_dock = dock_values({"g13_dock": True, "g13_dock_tab": "arrow"}, "g13")
    assert dock_values({}, "parser") is None
    collector.state["overlay_dock_protocol"] = 1
    GameBridge._send_small_addons(bridge, collector)
    assert sent[-1][0].endswith(f"|{board}|parserdock,1,right,live,smooth,0|g13dock,1,bottom,arrow,smooth")
    GameBridge._send_small_addons(bridge, alt, refresh=True)
    assert sent[-1][0].endswith("|parser,-,7")
    alt.state["overlay_dock_protocol"] = 1
    GameBridge._send_small_addons(bridge, alt)
    assert sent[-1][0].endswith("|parser,-,7|g13dock,1,bottom,arrow,smooth")


def test_g13_marker_and_box_survive_a_line_without_the_g13_section(lua):
    full = wire_values({"g13_overlay": True, "g13_overlay_box": False, "g13_overlay_marker": "left"}, {})
    lua.execute(f"""
        tool:configure('{full}')
        assert(tool.saved:find('|g13box,0|g13marker,left|g13recasts,1|g13font,Segoe UI|g13,1,', 1, true), tool.saved)
        tool:configure('0|1|0|1|1|1|1|global|strip')
        assert(tool.saved:find('|g13box,0|g13marker,left|g13recasts,1|g13font,Segoe UI|g13,1,', 1, true), tool.saved)
    """)
    bad = full.replace("g13marker,left", "g13marker,side")
    lua.execute(f"""
        local before = tool.saved
        tool:configure('{bad}')
        assert(tool.saved == before)
    """)


def test_info_look_switches_live_and_survives_restart(lua):
    lua.execute("""
        assert(tool.settings.look == 'boxes')
        tool:configure('0|1|0|1|1|1|1|global|strip')
        assert(tool.settings.look == 'boxes' and tool.settings.names.strip)
        tool:configure('0|1|0|1|1|1|1|global|strip|strip')
        assert(tool.settings.look == 'strip' and tool.settings.names.strip)
        assert(Tools.new(root, clock).settings.look == 'strip')

        local View = assert(loadfile(root .. 'nexus_overlay/info_view.lua'))()
        local calls = {}
        local theme = {text={}, muted={}, edge={}, header={}}
        local view = setmetatable({art='art/', alpha=230}, {__index=function(_, key)
            return function(_, ...) calls[#calls+1] = {key, ...} end
        end})
        local cells = {{'In zone','1:23:45'}, {'Speed','-25%',3.75}, {'Target','14.82 yalms'}}
        for _, look in ipairs{'boxes','strip'} do
            calls = {}
            local width, height = View.size(cells, look, 1.3)
            assert(width == (look == 'boxes' and 520 or 486))
            assert(height == (look == 'boxes' and 44 or 36))
            View.draw(view, cells, 0, 0, theme, 1.3, 0, look)
            local icons, neutral = 0, false
            for _, call in ipairs(calls) do
                if call[1] == 'image' and call[8] then icons = icons + 1 end
                if call[1] == 'text' and call[4] == '14.82y' then neutral = call[6] == theme.text end
            end
            assert(icons == (look == 'boxes' and 3 or 0) and neutral)
            assert(View.size({cells[1]}, look, 1) < width)
        end
    """)


def test_speed_arrow_keeps_a_font_that_has_it(lua):
    lua.execute("""
        local View = assert(loadfile(root .. 'nexus_overlay/info_view.lua'))()
        local theme = {text={}, muted={}, edge={}, header={}, panel={}}
        for speed, arrow in pairs{[3.75]='\\226\\150\\188', [6]='\\226\\150\\178'} do
            for _, look in ipairs{'boxes', 'strip'} do
                local texts = {}
                local view = setmetatable({art='art/', alpha=230,
                    text=function(_, x, _, value, _, _, _, _, _, _, style)
                        texts[value] = {x=x, style=style}; return 50 end},
                    {__index=function() return function() end end})
                View.draw(view, {{'Speed', '+20%', speed}}, 0, 0, theme, 1, 0, look)
                assert(texts['+20%'] and not texts['+20%'].style)
                assert(texts[arrow].style.symbol and texts[arrow].x == texts['+20%'].x - 50)
            end
        end
    """)


def test_trusted_names_keep_their_spelling_and_refuse_bad_ones():
    from vanadiel_nexus.core import small_addons
    names = small_addons.invite_name_list("Dawn, DAWN Night bad|name")
    assert names == ["Dawn", "Night"]
    assert small_addons.invite_name_problem(names, "Dusk") == ""
    for bad in ("", "two words", "Dusk2", "x" * 17, "dawn"):
        assert small_addons.invite_name_problem(names, bad)
    full = ["a" * (i % 16 + 1) + "bcd"[i // 16] for i in range(40)]
    assert "full" in small_addons.invite_name_problem(full, "Dusk")
