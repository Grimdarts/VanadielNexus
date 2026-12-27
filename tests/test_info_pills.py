import json
from types import SimpleNamespace

import pytest

from tests.test_inventory_lua import _load_addon, decode_sent
from tests.test_layout_lua import LIBS, run_prerender
from tests.test_overlay_mouse_lua import bar  # noqa: F401 (fixture)
from tests.test_skillchain_overlay_lua import game  # noqa: F401 (dependency of bar)
from tests.test_target_overlay_lua import ROOT
from vanadiel_nexus.bridge.udp import GameBridge
from vanadiel_nexus.core.setup_check import install_addon
from vanadiel_nexus.core.small_addons import info_pills_values, wire_values


def test_separate_settings_are_strict_and_only_sent_to_capable_sessions():
    assert info_pills_values({}) == "0|0|0"
    settings = {"info_separate_zone_time": False, "info_separate_speed": True, "info_separate_distance": 1}
    assert info_pills_values(settings) == "0|1|0"
    assert wire_values(settings, {}) == wire_values({}, {})
    sent = []
    bridge = SimpleNamespace(_addon_settings=settings, _send_port=lambda msg, port: sent.append((msg, port)))
    session = SimpleNamespace(state={}, session_id="game", _session_challenge="challenge", port=5018)
    GameBridge._send_info_pills(bridge, session)
    assert not sent
    session.state["info_pills_protocol"] = 1
    GameBridge._send_info_pills(bridge, session)
    GameBridge._send_info_pills(bridge, session)
    assert sent == [("INFO_PILLS|game|challenge|0|1|0", 5018)]
    settings["info_separate_speed"] = False
    GameBridge._send_info_pills(bridge, session)
    GameBridge._send_info_pills(bridge, session, refresh=True)
    assert sent[1:] == [("INFO_PILLS|game|challenge|0|0|0", 5018)] * 2


@pytest.mark.parametrize("look", ["boxes", "strip"])
@pytest.mark.parametrize("scale", [80, 100, 150])
def test_pills_use_existing_look_scale_drag_clamp_and_visibility(bar, look, scale):
    bar.globals().test_look, bar.globals().test_scale = look, str(scale)
    bar.globals().theme_json = bar.table_from(json.loads((ROOT / "themes.json").read_text()), recursive=True)
    bar.execute("""
        overlay:configure({'0','0','nexus','global',test_scale,'0','0'})
        local settings={info=true,zone=true,speed=true,distance=true,look=test_look}
        overlay.small_addons={settings=settings}
        local original=overlay.ffxi.get_mob_by_target
        overlay.ffxi.get_mob_by_target=function(which)
            if which=='me' then return {movement_speed=6,z=-10} end
            if which=='pet' then return {distance=49} end
            return original(which)
        end
        local ui={ui_x_res=1920,ui_y_res=1080}
        windower.get_windower_settings=function() return ui end
        local function cell_count(box) return #overlay.info_screens[box].info_frame.cells end
        frame(101)
        assert(cell_count('info')==5 and not overlay.boxes.info_speed)
        overlay:configure_info_pills('0|1|0')
        frame(102)
        assert(cell_count('info')==4 and cell_count('info_speed')==1)
        local shared=overlay.info_screens.info.info_frame.cells
        assert(shared[1][1]=='In zone' and shared[2][1]=='Target' and shared[4][1]=='Pet')
        assert(overlay.boxes.info.width==overlay.info_view.size(shared,test_look,tonumber(test_scale)/100))
        local area=overlay.boxes.info_speed
        local x,y=area.x+10,area.y+10
        assert(not overlay:mouse(1,x,y,true))
        assert(overlay:mouse(1,x,y,false) and overlay:mouse(2,x,y,false))
        assert(#moves==0)
        assert(not overlay:mouse(1,1900,1000,false))
        assert(overlay:mouse(1,x,y,false) and overlay:mouse(0,1660,900,false)
            and overlay:mouse(2,1660,900,false))
        assert(moves[1][1]=='nexus.info_speed' and moves[1][2]==1650 and moves[1][3]==890)
        local next_overlay=Overlay.new(root,res,function() return now end)
        next_overlay.small_addons=overlay.small_addons
        overlay:unload()
        overlay=next_overlay
        frame(103)
        assert(overlay.boxes.info_speed.x==1650 and overlay.boxes.info_speed.y==890)
        player.name='Another'
        frame(103.25)
        assert(overlay.boxes.info_speed.x==24)
        player.name='Someonesmall'
        ui.ui_x_res,ui.ui_y_res=700,500
        frame(103.5)
        local small=overlay.boxes.info_speed
        assert(small.x+small.width==700 and small.y+small.height==500)
        overlay:configure_info_pills('1|1|1')
        frame(104)
        assert(not overlay.boxes.info and cell_count('info_distance')==3)
        assert(cell_count('info_zone_time')==1 and cell_count('info_speed')==1)
        overlay.hidden=true
        frame(105)
        assert(not overlay:mouse(1,small.x,small.y,false))
        for _,layer in pairs(overlay.info_screens) do assert(layer.count==0) end
        overlay.hidden=false
        frame(106)
        for _,layer in pairs(overlay.info_screens) do assert(layer.count>0) end
        settings.info=false
        frame(107)
        assert(next(overlay.info_screens)==nil and not overlay.boxes.info_distance)
        settings.info=true
        overlay:configure_info_pills('0|0|0')
        frame(108)
        assert(cell_count('info')==5 and not overlay.boxes.info_speed)
        local real_open=io.open
        io.open=function(path,mode)
            if mode=='w' and path:match('info%-pills%.txt$') then return nil end
            return real_open(path,mode)
        end
        overlay:configure_info_pills('0|1|0')
        frame(109)
        assert(cell_count('info_speed')==1)
        overlay:configure_info_pills('0|0|0')
        frame(110)
        assert(cell_count('info')==5 and not overlay.boxes.info_speed)
        io.open=real_open
    """)


def test_addon_accepts_versioned_pills_and_saves_real_layout_frames(tmp_path):
    assert install_addon(str(tmp_path))
    root = tmp_path / "addons/VanadielNexus"
    data = root / "data"
    data.mkdir()
    addon = _load_addon(port=5018, addon_path=root.as_posix() + "/", prepare=LIBS + """
        package.preload.json=function() return {parse=function()
            return {nexus={panel='111111',header='222222',edge='ffffff',text='ffffff',muted='eeeeee',
                outline='000000',track='000000',alpha=255}}
        end} end
        windower.ffxi.get_mob_by_target=function() return nil end
        windower.ffxi.get_party=function() return {} end
    """)
    addon.execute("events.load()")
    packets, _ = decode_sent(addon)
    session = packets[0]["session_id"]
    challenge = "a" * 32
    run_prerender(addon)
    addon.execute("sent={}")
    run_prerender(addon, f"SCAN|{challenge}|{session}")
    assert decode_sent(addon)[1]["info_pills_protocol"] == 1
    settings = wire_values(dict.fromkeys(("info_line", "info_zone_time", "info_speed", "info_distance"), True), {})
    run_prerender(addon, f"INFO_PILLS|{session}|{'b' * 32}|1|1|1",
                  f"INFO_PILLS|{session}|{challenge}|1|yes|1")
    assert not (data / "info-pills.txt").exists()
    addon.execute("sent={}; events['addon command']('layout')")
    assert json.loads(addon.globals().sent[1])["type"] == "LAYOUT_REQUEST"
    run_prerender(addon, f"INFO_PILLS|{session}|{challenge}|1|1|1", "LAYOUT_BEGIN",
                  "LAYOUT_ITEM|nexus.info|24|510|378|34|Info line", "LAYOUT_SHOW")
    assert (data / "info-pills.txt").read_text().strip() == "1|1|1"
    # Apply the ordinary settings while layout is active, so the test can use the layout-only drawing stubs.
    run_prerender(addon, f"SMALL_ADDONS|{session}|{challenge}|{settings}", "LAYOUT_SHOW")
    labels = [node.text for node in addon.globals().created.values() if node.kind == "text" and node.alive]
    assert {"Time in zone", "Speed", "Distance"}.issubset(labels)
    assert "Info line" not in labels
    frames = [node for node in addon.globals().created.values() if node.kind == "image" and node.alive]
    assert len(frames) == 3
    frames[1].x, frames[1].y = 400, 600
    addon.execute("sent={}; events['addon command']('layout','save')")
    assert (data / "info_speed-position-Alice.lua").read_text().strip() == "return {x=400, y=600}"
    sent = [json.loads(raw) for raw in addon.globals().sent.values()]
    assert any(packet["type"] == "LAYOUT_DRAGGED" and packet["positions"] == {"nexus.info_speed": [400, 600]}
               for packet in sent)
