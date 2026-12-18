import json
from pathlib import Path
import shutil

import pytest

from vanadiel_nexus.core.small_addons import wire_values


ROOT = Path(__file__).resolve().parents[1]
MODULES = ROOT / "gearswap/PlayerSystem/modules"
OVERLAY = ROOT / "vanadiel_nexus/resources/nexus_overlay"


@pytest.fixture
def offline(tmp_path):
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    shared = tmp_path / "nexus_overlay"
    data = tmp_path / "data"
    data.mkdir()
    shared.mkdir()
    shutil.copyfile(OVERLAY / "pieces.lua", shared / "pieces.lua")
    shutil.copyfile(OVERLAY / "themes.json", shared / "themes.json")
    lua.globals().tools_path = (OVERLAY / "small_addons.lua").as_posix()
    prefs = data / "small-addons.txt"
    lua.globals().root = shared.as_posix() + "/"
    lua.globals().profile = tmp_path.as_posix()
    lua.globals().modules = MODULES.as_posix() + "/"
    lua.globals().parse_json = lambda raw: lua.table_from(json.loads(raw), recursive=True)
    lua.execute("""
        now, reads, made, destroyed, events, panel_x, panel_y=0,0,0,0,{}
        state={enabled=true,page='M1',activity=0,labels={
            [1]={label='Elemental Siphon',category='utility',available=true}}}
        local function node(value, settings)
            made=made+1
            local self={value='',face=settings and settings.text.font}
            if settings and made==1 then probe=self end
            if made==2 then panel_image=self end
            function self:text(value) self.value=value end
            function self:font(face) self.face=face end
            function self:alpha(alpha) self.opacity=alpha end
            function self:extents() return #self.value*5,11 end
            function self:show()
                if self.value=='Nexus' then panel_x,panel_y,header=self.x,self.y,self end
                if self.value:match('^Last:') then activity_text=self end
            end
            function self:pos(x,y) self.x,self.y=x,y end
            function self:destroy() destroyed=destroyed+1 end
            return setmetatable(self,{__index=function() return function() end end})
        end
        local function require_stub(name)
            if name=='json' then return {parse=parse_json} end
            if name=='images' then return {new=node} end
            error(name)
        end
        local env={dofile=dofile,gearswap={require=require_stub},texts={new=node},
            windower={ffxi={get_info=function() return {} end},
                send_command=function(line) sent_command=line end}}
        local controls={overlay_state=function() reads=reads+1;return state end}
        local routing={tier={},modes={Idle='Refresh',Engaged='Normal'}}
        local function observe(event,cb)
            events[event]=cb
            return function() events[event]=nil end
        end
        local overlay_type=assert(loadfile(modules..'g13_overlay.lua'))()
        View=assert(loadfile(modules..'g13_view.lua'))()
        overlay=overlay_type.new(env,{server=1,character='Dawn',job='SMN'},controls,routing,observe,
            function() return now end,function(message) error(message) end,profile,function() return false end,
            root,View)
        identity={sub='WHM'}
        windower={dir_exists=function() return true end}
        Tools=assert(loadfile(tools_path))()
        tools=Tools.new(profile..'/',function() return now end)
    """)
    return lua, prefs


def config(look="keycaps", enabled=True, stripes=True):
    return f"0|0|0|0|0|0|0|global|-|boxes|g13,{int(enabled)},{look},nexus,{int(stripes)},130,0\n"


def test_live_looks_keep_position_and_avoid_render_work_off(offline, tmp_path):
    lua, prefs = offline
    (tmp_path / "g13-overlay-1-dawn.layout").write_text("200 325 7\n")
    lua.execute("overlay.start(identity); assert(reads==0 and made==0)")
    prefs.write_text(config())
    lua.execute("now=1; overlay.tick(identity); assert(panel_x==213 and panel_y==335)")
    prefs.write_text(config("flat", stripes=False))
    lua.execute("now=2; overlay.tick(identity); assert(panel_x==213 and panel_y==335)")
    lua.execute("events['unhandled command']('nexus_overlay','layout','on'); now=2.1; overlay.tick(identity)")
    lua.execute("assert(events.mouse(1,220,337,0,false)==nil)")
    prefs.write_text(config(enabled=False))
    lua.execute("now=3; overlay.tick(identity); assert(destroyed>0); saved_reads=reads")
    lua.execute("now=3.1; overlay.tick(identity); assert(reads==saved_reads); overlay.stop()")
    assert (tmp_path / "g13-overlay-1-dawn.layout").read_text() == "200 325 7\n"


def test_popup_commands_key_and_long_action_name(offline, tmp_path):
    lua, prefs = offline
    prefs.write_text(config())
    (tmp_path / "g13-overlay-1-dawn.cfg").write_text("overlay=popup\n")
    lua.execute("""
        overlay.start(identity)
        assert(panel_x==nil)
        events.keyboard(56,true,0,false)
        events.keyboard(88,true,0,false)
        events.keyboard(88,false,0,false)
        overlay.tick(identity)
        assert(panel_x~=nil)
        overlay.command('size','9',identity)
        overlay.command('overlay','always',identity)
        local a,b=View.wrap('Elemental Siphon',55,function(value) return #value*5 end)
        assert(a=='Elemental' and b=='Siphon')
        overlay.stop()
    """)
    assert (tmp_path / "g13-overlay-1-dawn.cfg").read_text() == "overlay=always\n"
    assert (tmp_path / "g13-overlay-1-dawn.layout").read_text() == "20 220 9\n"


def test_drag_saves_the_spot_and_tells_nexus(offline, tmp_path):
    lua, prefs = offline
    prefs.write_text(config())
    (tmp_path / "data/g13-position-Dawn.lua").write_text("return {x=200, y=325}\n")
    lua.execute("""
        overlay.start(identity); now=1; overlay.tick(identity)
        assert(events.mouse(1,220,337,0,false)==true)
        assert(events.mouse(0,320,437,0,false)==true)
        assert(events.mouse(2,320,437,0,false)==true)
        now=1.1; overlay.tick(identity)
        assert(sent_command=='vn moved g13 300 425', sent_command)
        overlay.stop()
    """)
    assert (tmp_path / "g13-overlay-1-dawn.layout").read_text() == "300 425 7\n"


def test_appearance_settings_redraw_running_overlay_and_accept_legacy_file(offline):
    lua, prefs = offline
    prefs.write_text(config())
    lua.execute("overlay.start(identity); assert(panel_x==33 and header.face=='Segoe UI')")
    opaque = lua.eval("panel_image.opacity")
    wire = wire_values({"g13_overlay": True, "g13_overlay_size": 70,
                        "g13_overlay_see_through": 60, "g13_overlay_font": "Cascadia Code"}, {})
    lua.globals().wire = wire
    lua.execute("""
        tools:configure(wire)
        assert(Tools.new(profile..'/',function() return now end).saved==wire)
        now=1; overlay.tick(identity)
        assert(header.x==27)
        assert(header.face=='Cascadia Code' and activity_text.face=='Cascadia Code' and probe.face=='Cascadia Code')
    """)
    assert prefs.read_text() == wire + "\n"
    assert lua.eval("panel_image.opacity") == int(opaque * 0.4)
    prefs.write_text(config())
    lua.execute("now=2; overlay.tick(identity); assert(header.x==33 and header.face=='Segoe UI' and probe.face=='Segoe UI')")
