import json
from types import SimpleNamespace

import pytest

from tests.test_layout_lua import LIBS, run_prerender
from tests.test_inventory_lua import _load_addon, decode_sent
from tests.test_overlay_mouse_lua import bar  # noqa: F401
from tests.test_skillchain_overlay_lua import game  # noqa: F401
from vanadiel_nexus.bridge.udp import GameBridge
from vanadiel_nexus.core import small_addons
from vanadiel_nexus.core.setup_check import install_addon


@pytest.mark.parametrize(("key", "expected"), [
    ("overlay_size_info", "overlaysizes,150,70,100"),
    ("overlay_size_player", "overlaysizes,70,150,100"),
    ("overlay_size_party", "overlaysizes,70,70,150"),
])
def test_saved_overlay_size_reaches_only_capable_sessions(key, expected):
    sent = []
    settings = {key: 350}
    bridge = SimpleNamespace(_small_addons=small_addons.wire_values(settings, {}), _addon_settings=settings,
                             _send_port=lambda message, port: sent.append(message))
    old = SimpleNamespace(state={"small_addons_protocol": 5}, port=5051, session_id="game",
                          _session_challenge="challenge")
    GameBridge._send_small_addons(bridge, old)
    assert "overlaysizes" not in sent[0]
    old.state["overlay_sizes_protocol"] = 1
    GameBridge._send_small_addons(bridge, old)
    assert sent[-1].endswith("|" + expected)
    settings.clear()
    GameBridge._send_small_addons(bridge, old)
    assert sent[-1].endswith("|overlaysizes,70,70,100")


def test_same_enemy_look_uses_player_palette_and_material(bar):
    bar.execute("""
        overlay.settings.enemy_look='same'
        overlay.settings.override='nexus'
        overlay.small_addons={settings={player={look='framed',theme='crystal'}}}
        frame(101)
        assert(overlay.screen.theme==overlay.bar_materials.crystal)
        overlay.small_addons.settings.player.theme='frost'
        frame(102)
        assert(overlay.screen.theme==overlay.themes.frost)
        overlay.settings.enemy_look='framed'
        frame(103)
        assert(overlay.screen.theme==overlay.themes.nexus)
    """)


@pytest.mark.parametrize("look", ["panel", "same", "framed", "ffxi", "ffxiv", "ffxiv-legacy"])
@pytest.mark.parametrize("percent", [80, 100, 150])
def test_enemy_bounds_match_drawing_and_layout(bar, look, percent):
    bar.globals().look, bar.globals().percent = look, percent
    bar.execute("""
        overlay.settings.enemy_look=look
        overlay.settings.scale=percent/100
        frame(101)
        local area=overlay.boxes.target
        assert(area.width==math.floor(390*percent/100))
        local layout=overlay:layout_area('nexus.target')
        assert(layout==area and area.height>0)
        tick(102,true)
        assert(overlay.screen.count==0)
        frame(103)
        assert(overlay:mouse(1,area.x+area.width-1,area.y+2,false))
        assert(overlay:mouse(2,area.x+area.width-1,area.y+2,false))
        assert(not overlay:mouse(1,area.x+area.width+1,area.y+2,false))
    """)


@pytest.mark.parametrize("look", ["saved", "framed", "open", "wide", "ffxi", "ffxiv", "ffxiv-legacy"])
@pytest.mark.parametrize("percent", [70, 100, 150])
def test_player_and_pet_follow_own_slider_in_all_looks(bar, look, percent):
    bar.globals().look, bar.globals().percent = look, percent
    bar.execute("""
        local opts={enabled=true,look=look,size='full',pet_look='same',pet_size='same',
            theme='nexus',down=false,details='hide'}
        overlay.small_addons={settings={player=opts}}
        overlay.player_profile={name=player.name,look='framed',pet_size=1,pet_x=0,pet_y=0,x=0,y=0,
            full={},compact_bar={},font='Segoe UI',text_alpha=255,stroke_width=1,stroke_alpha=220,
            color={255,255,255},stroke={0,0,0},full_tp={255,255,255},size=14,pet_name_size=11,text_offset=0}
        overlay:configure_overlay_sizes('overlaysizes,0,'..percent..',0')
        local get=game.get_mob_by_target
        game.get_mob_by_target=function(which) return which=='pet' and pet or get(which) end
        frame(101)
        local area, s=overlay.boxes.player, percent/100
        local actual=look=='saved' and 'framed' or look
        local w,h=overlay.player_view.size(actual,false)
        local _,ph=overlay.player_view.size(actual,false,true)
        assert(math.abs(area.width-w*s)<.001 and math.abs(area.height-(h+ph+3)*s)<.001)
        assert(overlay:layout_area('nexus.player')==area)
        local inside_x, inside_y=area.x+3,area.y+3
        assert(overlay:mouse(1,inside_x,inside_y,false))
        assert(overlay:mouse(0,1920,1080,false))
        frame(101.01)
        local moved=overlay.boxes.player
        assert(math.abs(moved.x+moved.width-1920)<.001 and math.abs(moved.y+moved.height-1080)<.001)
        assert(overlay:mouse(2,1919,1079,false))
        tick(102,true)
        assert(overlay.player_screen.count==0)
    """)


@pytest.mark.parametrize("look", ["boxes", "strip"])
@pytest.mark.parametrize("percent", [70, 100, 150])
def test_info_line_and_separate_pills_follow_own_slider_in_layout(bar, look, percent):
    bar.globals().look, bar.globals().percent = look, percent
    bar.execute("""
        overlay.small_addons={settings={info=true,zone=true,speed=true,look=look}}
        overlay:configure_overlay_sizes('overlaysizes,'..percent..',0,0')
        overlay:configure_info_pills('0|1|0')
        frame(101)
        local height=math.floor((look=='strip' and 28 or 34)*percent/100)
        assert(overlay.boxes.info.height==height and overlay.boxes.info_speed.height==height)
        tick(102,true)
        local items={}
        assert(overlay:info_layout_items(items) and #items==2)
        assert(items[1].h==height and items[2].h==height)
        overlay:configure_overlay_sizes('overlaysizes,0,0,0')
        overlay.settings.scale=.8
        frame(103)
        assert(overlay.boxes.info.height==math.floor((look=='strip' and 28 or 34)*.8))
    """)


@pytest.mark.parametrize("look", ["game", "deck", "stacked"])
@pytest.mark.parametrize("percent", [70, 100, 150])
def test_party_looks_follow_slider_and_native_rows_stay_anchored(bar, look, percent):
    bar.globals().look, bar.globals().percent = look, percent
    bar.execute("""
        overlay.small_addons={settings={party={enabled=true,look=look,theme='global'}}}
        overlay:configure_overlay_sizes('overlaysizes,0,0,'..percent)
        game.get_party=function()
            return {party1_count=1,p0={name=player.name,mob=player,zone=180,tp=1500,hpp=75}}
        end
        frame(101)
        if look=='game' then
            assert(overlay.party_screen.scale==math.min(1,percent/100))
            assert(not overlay.boxes.party and not overlay:layout_area('nexus.party'))
        else
            local area=overlay:layout_area('nexus.party')
            local width=look=='deck' and 148 or 247
            assert(area.width==math.floor(width*percent/100))
            assert(area.height==math.floor(37*percent/100))
        end
        tick(102,true)
        assert(overlay.party_screen.count==0)
    """)


def test_small_addons_dispatch_accepts_size_suffix_and_preserves_shared_file(tmp_path):
    install_addon(str(tmp_path))
    root = tmp_path / "addons" / "VanadielNexus"
    (root / "data").mkdir()
    lua = _load_addon(port=5018, addon_path=root.as_posix() + "/", prepare=LIBS + """
        package.preload.json=function() return {parse=function()
            return {nexus={panel='111111',header='222222',edge='ffffff',text='ffffff',muted='eeeeee',
                outline='000000',track='000000',alpha=255}}
        end} end
        windower.ffxi.get_mob_by_target=function() return nil end
        windower.ffxi.get_party=function() return {} end
    """)
    lua.execute("events.load()")
    sent, _ = decode_sent(lua)
    session = sent[0]["session_id"]
    challenge = "c" * 32
    run_prerender(lua)
    lua.execute("sent={}")
    run_prerender(lua, f"SCAN|{challenge}|{session}")
    state = decode_sent(lua)[1]
    assert state["overlay_sizes_protocol"] == 2 and state["party_bars_protocol"] == 1
    # Enter Layout before enabling Info to avoid invoking Windower drawing from the protocol stub.
    run_prerender(lua, "LAYOUT_BEGIN", "LAYOUT_SHOW")
    wire = f"SMALL_ADDONS|{session}|{challenge}|0|0|0|1|1|0|0|global|-|boxes|party,1,stacked,global"
    party_wire = f"PARTY_BARS|{session}|{challenge}|wide|rune|1|1|0|gear"
    run_prerender(lua, wire + "|overlaysizes,70,70,100,42,39", party_wire, "LAYOUT_BEGIN",
                  "LAYOUT_ITEM|nexus.party|100|200|136|390|Party Bars")
    lua.execute("""
        for i=1,100 do
            local key, value=debug.getupvalue(events.prerender,i)
            if key=='overlay' then
                loaded_overlay=value
                local party=value:party_design(value.small_addons.settings.party)
                assert(party.layout=='wide' and party.style=='rune' and party.snap and not party.chat2)
                assert(party.tp_symbol=='gear' and party.casting)
                assert(value.target_scale==.42 and value.skillchain_scale==.39)
                value.boxes.player={screen={count=1},x=100,y=100,width=245,height=78,spot_x=100,spot_y=143}
                break
            end
        end
    """)
    run_prerender(lua, "LAYOUT_ITEM|nexus.player|24|565|472|50|Player Bars", "LAYOUT_SHOW")
    frames = [piece for piece in lua.globals().created.values() if piece.kind == "image" and piece.alive]
    player, info = frames
    assert (player.x, player.y, player.w, player.h) == (100, 100, 245, 78)
    assert (info.w, info.h) == (93, 23)
    saved = (root / "data" / "small-addons.txt").read_text()
    assert "overlaysizes" not in saved and "gear" not in saved
    assert (root / "data" / "overlay-sizes.txt").read_text().strip() == "overlaysizes,70,70,100,42,39"
    assert "party,1,stacked,global" in saved
    player.x, player.y = 200, 250
    lua.execute("sent={}; events['addon command']('layout','save')")
    packets = [json.loads(packet) for packet in lua.globals().sent.values()]
    result, = (packet for packet in packets if packet["type"] == "LAYOUT_RESULT")
    assert result["positions"] == {"nexus.player": [200, 293]}
    design_file = root / "data" / "party-bars.txt"
    assert design_file.read_text().strip() == "wide|rune|1|1|0|gear"
    # This fixture does not implement the Windower drawing methods.
    lua.execute("loaded_overlay.hidden=true; loaded_overlay.party_casts={[10]={name='Test cast'}}")
    run_prerender(lua, f"SCAN|{'a' * 32}|{session}")
    lua.execute("""
        assert(loaded_overlay.party_casts==nil)
        assert(loaded_overlay:party_design({look='game'}).tp_symbol=='gear')
        fresh=loaded_overlay.new(windower.addon_path,{},os.clock)
        assert(fresh:party_design({look='game'}).layout=='wide')
        assert(fresh:party_design({look='game'}).tp_symbol=='gear')
        assert(fresh:party_design({look='game'}).casting)
    """)
    design_file.write_text("wide||rune|1|0|0|gear\n")
    lua.execute("""
        fresh=loaded_overlay.new(windower.addon_path,{},os.clock)
        assert(fresh:party_design({look='game'}).layout=='numbers')
    """)
