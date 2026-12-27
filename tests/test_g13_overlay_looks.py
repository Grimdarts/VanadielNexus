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
    shutil.copyfile(OVERLAY / "dock.lua", shared / "dock.lua")
    shutil.copyfile(OVERLAY / "themes.json", shared / "themes.json")
    lua.globals().tools_path = (OVERLAY / "small_addons.lua").as_posix()
    prefs = data / "small-addons.txt"
    lua.globals().root = shared.as_posix() + "/"
    lua.globals().profile = tmp_path.as_posix()
    lua.globals().modules = MODULES.as_posix() + "/"
    lua.globals().parse_json = lambda raw: lua.table_from(json.loads(raw), recursive=True)
    lua.execute("""
        now, reads, made, destroyed, events, panel_x, panel_y=0,0,0,0,{}
        nodes={}
        function shown(value)
            for _,node in ipairs(nodes) do
                if node.visible and node.value==value then return true end
            end
            return false
        end
        state={enabled=true,page='M1',activity=0,labels={
            [1]={label='Elemental Siphon',category='utility',available=true}}}
        local function node(value, settings)
            made=made+1
            local self={value='',face=settings and settings.text.font}
            nodes[#nodes+1]=self
            if made==1 then panel_image=self end
            function self:text(value) self.value=value end
            function self:font(face) self.face=face end
            function self:alpha(alpha) self.opacity=alpha end
            function self:extents() return #self.value*5,11 end
            function self:show()
                self.visible=true
                if self.value=='Nexus' then panel_x,panel_y,header=self.x,self.y,self end
                if self.value:match('^Last:') then activity_text=self end
            end
            function self:hide() self.visible=false end
            function self:pos(x,y) self.x,self.y=x,y end
            function self:destroy() destroyed=destroyed+1; self.visible=false end
            return setmetatable(self,{__index=function() return function() end end})
        end
        local function require_stub(name)
            if name=='json' then return {parse=parse_json} end
            if name=='images' then return {new=node} end
            error(name)
        end
        env={dofile=dofile,gearswap={require=require_stub},texts={new=node},
            windower={ffxi={get_info=function() return {} end},dir_exists=function() return true end,
                get_windower_settings=function() return {ui_x_res=1280,ui_y_res=720} end,
                send_command=function(line) sent_command=line end}}
        local controls={overlay_state=function() reads=reads+1;return state end}
        routing={tier={},modes={Idle='Refresh',Engaged='Normal'}}
        function observe(event,cb)
            events[event]=cb
            return function() events[event]=nil end
        end
        overlay_type=assert(loadfile(modules..'g13_overlay.lua'))()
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


def test_g13_dock_command_click_and_restart(offline, tmp_path):
    lua, _ = offline
    lua.globals().wire = config().strip()
    lua.execute("""
        tools:configure(wire)
        tools:configure_g13_dock('g13dock,1,bottom,live,smooth')
        overlay.start(identity)
        assert(shown('G13 · M1 · SMN') and not shown('Nexus'))
        assert(sent_command:match('^nexus_overlay g13_rail bottom '))
        local parked = made
        for i=1,10 do now=i/100; overlay.tick(identity) end
        assert(reads==1 and made==parked)
        events['unhandled command']('nexus_overlay','g13_dock','open')
        now=0.2; overlay.tick(identity)
        local start=header.y
        now=0.325; overlay.tick(identity)
        assert(header.y<start and made>parked)
        local moving=header.y
        now=0.46; overlay.tick(identity)
        assert(header.y<moving and shown('Nexus'))
        overlay.stop()
        overlay.start(identity)
        assert(shown('Nexus'))
        assert(events.mouse(1,640,335,0,false))
        assert(events.mouse(2,640,335,0,false))
        now=0.5; overlay.tick(identity)
        now=0.8; overlay.tick(identity)
        assert(shown('G13 · M1 · SMN') and not shown('Nexus'))
        overlay.stop()
    """)
    assert (tmp_path / 'data/g13-dock-Dawn.txt').read_text() == 'docked\n'


def test_live_looks_keep_position_and_avoid_render_work_off(offline, tmp_path):
    lua, prefs = offline
    (tmp_path / "g13-overlay-1-dawn.layout").write_text("200 325 7\n")
    lua.execute("overlay.start(identity); assert(reads==0 and made==0)")
    prefs.write_text(config())
    lua.execute("now=1; overlay.tick(identity); assert(panel_x==212 and panel_y==327)")
    prefs.write_text(config("flat", stripes=False))
    lua.execute("now=2; overlay.tick(identity); assert(panel_x==212 and panel_y==327)")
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
        assert(events.mouse(0,320,357,0,false)==true)
        assert(events.mouse(2,320,357,0,false)==true)
        now=1.1; overlay.tick(identity)
        assert(sent_command=='vn moved g13 300 345', sent_command)
        overlay.stop()
    """)
    assert (tmp_path / "g13-overlay-1-dawn.layout").read_text() == "300 345 7\n"


def test_appearance_settings_redraw_running_overlay_and_accept_legacy_file(offline):
    lua, prefs = offline
    prefs.write_text(config())
    lua.execute("overlay.start(identity); assert(panel_x==31 and header.face=='Segoe UI')")
    opaque = lua.eval("panel_image.opacity")
    wire = wire_values({"g13_overlay": True, "overlay_size_g13": 78,
                        "g13_overlay_see_through": 60, "g13_overlay_font": "Cascadia Code",
                        "g13_overlay_recasts": False}, {})
    lua.globals().wire = wire
    lua.execute("""
        tools:configure(wire)
        assert(Tools.new(profile..'/',function() return now end).saved==wire)
        now=1; overlay.tick(identity)
        assert(header.x==26,header.x)
        assert(header.face=='Cascadia Code' and activity_text.face=='Cascadia Code')
    """)
    assert prefs.read_text() == wire + "\n"
    assert lua.eval("panel_image.opacity") == int(opaque * 0.4)
    prefs.write_text(config())
    lua.execute("now=2; overlay.tick(identity); assert(header.x==31 and header.face=='Segoe UI')")


@pytest.mark.parametrize("look", ["keycaps", "flat"])
def test_recast_countdowns_use_local_actions_and_poll_only_while_visible(offline, look):
    lua, _ = offline
    settings = {"g13_overlay": True, "g13_overlay_look": look}
    lua.globals().wire_on = wire_values(settings, {})
    lua.globals().wire_off = wire_values(dict(settings, g13_overlay_recasts=False), {})
    lua.execute("""
        local Controls=assert(loadfile(modules..'controls.lua'))()
        local ffxi=env.windower.ffxi
        ffxi.get_player=function() return {} end
        ffxi.get_abilities=function() return {job_abilities={101,103},pet_commands={102}} end
        spell_reads,ability_reads=0,0
        local spells,abilities={[20]=121},{[7]=65,[8]=13}
        ffxi.get_spell_recasts=function() spell_reads=spell_reads+1; return spells end
        ffxi.get_ability_recasts=function() ability_reads=ability_reads+1; return abilities end
        env.gearswap.res={spells={[3]={id=3,en='Cure',recast_id=20}},job_abilities={
            [101]={id=101,en='Elemental Siphon',recast_id=7},
            [102]={id=102,en='Healing Ruby',recast_id=8},
            [103]={id=103,en='Release',recast_id=9}}}
        local function key(command,name,target)
            return {action={command=command,args={name,'<me>'},target_character=target}}
        end
        local inputs=Controls.new(env,routing,nil,function() end)
        inputs.sync({candidate={settings={controls=true},controls={jobs={},shared={pages={
            M1={keys={key('ma','Cure'),key('ja','Elemental Siphon','@all'),key('pet','Healing Ruby'),
                key('pet','Release'),key('ma','Cure','Other'),key('ws','Shining Strike')}},
            M2={keys={key('ws','Shining Strike')}},
        }}}}},identity)
        overlay=overlay_type.new(env,{server=1,character='Dawn',job='SMN'},inputs,routing,observe,
            function() return now end,function(message) error(message) end,profile,function() return false end,
            root,View)
        tools:configure(wire_on)
        overlay.start(identity)
        assert(shown('3s') and shown('1:05') and shown('13s'))
        local spell_timers=0
        for _,node in ipairs(nodes) do
            if node.visible and node.value=='3s' then spell_timers=spell_timers+1 end
        end
        assert(spell_timers==1 and spell_reads==1 and ability_reads==1)
        now=0.2; inputs.set_page('M2'); overlay.tick(identity)
        assert(not shown('3s') and not shown('1:05') and not shown('13s'))
        now=0.4; inputs.set_page('M1'); overlay.tick(identity)
        assert(shown('3s') and shown('1:05') and shown('13s'), 'a switch back must not wait for the next second')
        assert(spell_reads==2 and ability_reads==2)
        now=0.6; overlay.tick(identity)
        assert(spell_reads==2 and ability_reads==2)
        spells[20]=0; abilities[7]=64
        now=1.4; overlay.tick(identity)
        assert(not shown('3s') and shown('1:04') and spell_reads==3 and ability_reads==3)
        overlay.toggle(identity)
        now=2; overlay.tick(identity)
        assert(not shown('1:04') and spell_reads==3 and ability_reads==3)
        overlay.toggle(identity)
        assert(shown('1:04') and spell_reads==4 and ability_reads==4)
        tools:configure(wire_off)
        now=2.5; overlay.tick(identity)
        assert(not shown('1:04') and not shown('13s') and shown('G1'))
        now=4; overlay.tick(identity)
        assert(spell_reads==4 and ability_reads==4)
        overlay.stop()
    """)


def test_s49_two_row_header_metrics_and_no_clipping(offline):
    lua, prefs = offline
    prefs.write_text("0|0|0|0|0|0|0|global|-|boxes|g13recasts,0|g13font,Segoe UI|g13,1,keycaps,nexus,1,100,0\n")
    lua.execute("""
        local s,kw,kh,w,h=View.metrics('keycaps',7,1.0)
        assert(s==1 and kw==84 and kh==48 and w==624 and h==286)
        local sf,kwf,khf,wf,hf=View.metrics('flat',7,1.0)
        assert(sf==1 and kwf==78 and khf==44 and wf==582 and hf==270)
        routing.tier.kiting=true
        routing.modes.TH='Tag'
        state.page_name='Combat & Wyvern Long'
        local pills={}
        local real_pill=nil
        overlay.start(identity)
        local nexus_y, id_y, mode_y, bank_y
        for _,n in ipairs(nodes) do
            if n.visible then
                if n.value=='Nexus' then nexus_y=n.y end
                if n.value:find('Dawn',1,true) and n.value:find('SMN/WHM',1,true) then id_y=n.y end
                if n.value=='Idle Refresh' then mode_y=n.y end
                if n.value=='M1 Combat & Wyvern Long' then bank_y=n.y end
            end
        end
        assert(nexus_y and id_y and mode_y and bank_y)
        assert(math.abs(nexus_y-id_y)<=1 and math.abs(mode_y-nexus_y)<=2)
        assert(bank_y>nexus_y+16, 'bank pills must sit on row 2 below row 1')
        assert(shown('TP Normal') and shown('Kite') and shown('TH Tag') and shown('M2') and shown('M3'))
        overlay.stop()
    """)


def test_s49_seven_category_action_colors_no_grey_fallthrough(offline):
    lua, _ = offline
    lua.execute("""
        local Controls=assert(loadfile(modules..'controls.lua'))()
        env.windower.ffxi.get_player=function() return {main_job='DRG',sub_job='RDM'} end
        env.gearswap.res={
            skills={[33]={en='Healing Magic'},[34]={en='Enhancing Magic'},[35]={en='Enfeebling Magic'},[36]={en='Elemental Magic'}},
            spells={
                [4]={id=4,en='Cure IV',skill=33},
                [106]={id=106,en='Phalanx',skill=34},
                [23]={id=23,en='Dia II',skill=35},
                [144]={id=144,en='Fire',skill=36},
            },
            job_abilities={[1]={id=1,en='Spirit Jump'},[2]={id=2,en='Steady Wing'}},
            weapon_skills={[1]={id=1,en='Savage Blade'}},
            items={[1]={id=1,en='Panacea'}},
        }
        routing.supports_command=function() return true end
        local function k(cmd,arg) return {action={command=cmd,args=arg and {arg} or {}}} end
        local inputs=Controls.new(env,routing,nil,function() end,function(args) return 'input //test',args[1],'test' end)
        inputs.sync({candidate={settings={controls=true},controls={jobs={},shared={pages={
            M1={keys={
                k('ws','Savage Blade'),
                k('ma','Cure IV'),
                k('ma','Phalanx'),
                k('ma','Dia II'),
                k('ma','Fire'),
                k('ja','Spirit Jump'),
                k('pet','Steady Wing'),
                k('item','Panacea'),
                k('addon','test.op'),
                k('follow','Smalls'),
                k('ps.mode','Idle'),
                k('run.rune.cycle'),
            }},
        }}}}},identity)
        local snap=inputs.overlay_state(true)
        assert(snap.labels[1].category=='ws')
        assert(snap.labels[2].category=='spell')
        assert(snap.labels[3].category=='spell')
        assert(snap.labels[4].category=='spell')
        assert(snap.labels[5].category=='spell')
        assert(snap.labels[6].category=='ja')
        assert(snap.labels[7].category=='pet')
        assert(snap.labels[8].category=='item')
        assert(snap.labels[9].category=='addon')
        assert(snap.labels[10].category=='addon')
        assert(snap.labels[11].category=='mode')
        assert(snap.labels[12].category=='mode')
        for i=1,12 do assert(snap.labels[i].category~='utility') end
    """)


def test_s49_marker_top_left_and_box_on_off(offline):
    lua, prefs = offline
    lua.execute("""
        -- Track image sizes/colors and text x positions on a recording layer.
        local function draw_record(cfg, theme_id)
            local imgs, txts = {}, {}
            local rec = {alpha=238, panels=0}
            function rec:begin(t, s, see, op) self.alpha=math.floor(t.alpha*(1-see/100)) end
            function rec:panel(x,y,w,h) self.panels=self.panels+1 end
            function rec:header() end
            function rec:pill() end
            function rec:rounded() end
            function rec:image(x,y,w,h,rgb,alpha) imgs[#imgs+1]={x=x,y=y,w=w,h=h,rgb=rgb,alpha=alpha} end
            function rec:text(x,y,v) txts[v]=x end
            function rec:finish() end
            local theme = parse_json(assert(io.open(root..'themes.json','rb')):read('*a'))[theme_id]
            local pieces = dofile(root..'pieces.lua')
            for _,f in ipairs{'panel','header','edge','text','muted','outline','track'} do theme[f]=pieces.color(theme[f]) end
            local st={page='M1',labels={[1]={label='Savage Blade',category='ws',available=true}}}
            View.draw(rec, cfg, 7, 20, 220, theme, 1, 'DRG', 'RDM', {Idle='Refresh',Engaged='Hybrid'},
                st, false, nil, 'Smalls')
            return rec, imgs, txts
        end

        local cfg_top={look='keycaps',theme='nexus',stripes=true,scale=1,see=0,font='Segoe UI',marker='top',box=true}
        local r_top, i_top, t_top = draw_record(cfg_top, 'nexus')
        assert(r_top.panels==1)
        local found_top_bar, found_wash = false, false
        for _,im in ipairs(i_top) do
            if im.rgb[1]==224 and im.rgb[2]==176 and im.rgb[3]==74 then
                if im.alpha==255 and im.w>im.h and im.h==3 then found_top_bar=true end
                if im.alpha>0 and im.alpha<60 and im.h>15 then found_wash=true end
            end
        end
        assert(found_top_bar and found_wash)

        local cfg_left={look='keycaps',theme='nexus',stripes=true,scale=1,see=0,font='Segoe UI',marker='left',box=false}
        local r_left, i_left, t_left = draw_record(cfg_left, 'nexus')
        assert(r_left.panels==0, 'box=false must omit outer panel')
        local found_left_bar = false
        for _,im in ipairs(i_left) do
            if im.rgb[1]==224 and im.rgb[2]==176 and im.rgb[3]==74 and im.alpha==255 and im.h>im.w then
                found_left_bar=true
            end
        end
        assert(found_left_bar)
        assert(t_left['G1'] > t_top['G1'], 'left stripe shifts G1 text right to prevent overlap')

        -- Verify g13_overlay.lua parses g13marker and g13box tokens and defaults cleanly when missing.
        local g1_x = function()
            for _,n in ipairs(nodes) do
                if n.visible and n.value=='G1' then return n.x end
            end
        end
    """)
    prefs.write_text("0|0|0|0|0|0|0|global|-|boxes|g13recasts,0|g13font,Segoe UI|g13,1,keycaps,nexus,1,100,0\n")
    lua.execute("overlay.start(identity); g1_default=nil; for _,n in ipairs(nodes) do if n.visible and n.value=='G1' then g1_default=n.x end end; assert(g1_default)")
    prefs.write_text("0|0|0|0|0|0|0|global|-|boxes|g13box,0|g13marker,left|g13recasts,0|g13font,Segoe UI|g13,1,keycaps,nexus,1,100,0\n")
    lua.execute("now=1; overlay.tick(identity); g1_left=nil; for _,n in ipairs(nodes) do if n.visible and n.value=='G1' then g1_left=n.x end end; assert(g1_left and g1_left>g1_default); overlay.stop()")



def test_small_sizes_keep_every_text_inside_its_box(offline):
    """Found 24: at 77% the header texts ran over each other and out of their pills."""
    lua, _ = offline
    lua.execute("""
        local themes=parse_json(assert(io.open(root..'themes.json','rb')):read('*a'))
        local pieces=dofile(root..'pieces.lua')
        local theme=themes.nexus
        for _,f in ipairs{'panel','header','edge','text','muted','outline','track'} do theme[f]=pieces.color(theme[f]) end
        for _,look in ipairs{'keycaps','flat'} do for _,box in ipairs{true,false} do
            for _,scale in ipairs{0.54,0.69,0.77,0.9,1,1.3,2} do
                local boxes,texts={}, {}
                local rec={begin=function(self,t) self.alpha=t.alpha end,panel=function() end,header=function() end,
                    image=function() end,finish=function() end,
                    pill=function(_,x,y,w,h) boxes[#boxes+1]={x,y,w,h} end,rounded=function() end,
                    text=function(_,x,y,value,size,_,bold)
                        local pts=math.floor(size*scale+0.5)
                        texts[#texts+1]={value=value,x=x+pts*0.2,mid=y+pts*1.31,pts=pts,
                            w=View.text_width(value,pts,'Segoe UI',bold)}
                    end}
                local st={page='M1',labels={[1]={label='Elemental Siphon',category='pet',available=true,entry='a'},
                    [2]={label='Sublimation',category='ja',available=true}}}
                local w=View.draw(rec,{look=look,box=box,stripes=true,marker='top',scale=scale,see=0,font='Segoe UI',
                    mode='dock'},7,0,0,theme,1,'NIN','WAR',{Idle='Normal',Engaged='Normal'},st,false,{a=65},'Skywatcher')
                local found={}
                for _,text in ipairs(texts) do
                    found[text.value]=text
                    assert(text.x>=0 and text.x+text.w<=w,text.value..' '..scale)
                    assert(not text.value:find('…',1,true),text.value..' '..scale)
                end
                assert(found.Nexus.x+found.Nexus.w<found['Skywatcher · NIN/WAR'].x)
                for _,value in ipairs{'Idle Normal','TP Normal','M1','M2','M3','1:05'} do
                    local text,fits=found[value],false
                    for _,b in ipairs(boxes) do
                        if text.x>=b[1] and text.x+text.w<=b[1]+b[3]+1 and math.abs(b[2]+b[4]/2-text.mid)<=1 then fits=true end
                    end
                    assert(fits,value..' at '..scale..' '..text.x..' '..text.w..' '..text.mid)
                end
                assert(found.Elemental and found.Siphon and (found.Sublimation or scale<0.6),scale..look)
                assert(scale<0.6 or found.Siphon.mid-found.Elemental.mid>=found.Siphon.pts*1.2-1,scale..look)
            end
        end end
    """)
