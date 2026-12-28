from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1] / "vanadiel_nexus/resources/nexus_overlay"


@pytest.fixture
def lua():
    vm = pytest.importorskip("lupa.lua51").LuaRuntime()
    vm.globals().root = ROOT.as_posix() + "/"
    vm.execute("""
        Overlay=assert(loadfile(root..'overlays.lua'))()
        Pieces=assert(loadfile(root..'pieces.lua'))()
        operations, objects, now, zone, pet, parses, reads = 0, {}, 0, 17, nil, 0, 0
        function primitive(kind)
            local o={kind=kind, order=#objects+1}
            objects[#objects+1]=o
            for _,method in ipairs{'pos','size','color','alpha','path','text','bold','font',
                'stroke_width','stroke_color','stroke_alpha','italic','bg_visible','bg_alpha',
                'bg_color','pad'} do
                o[method]=function(self,...) operations=operations+1; self['last_'..method]={...} end
            end
            function o:show() operations=operations+1; self.visible=true end
            function o:hide() operations=operations+1; self.visible=false end
            function o:destroy() operations=operations+1; self.visible=false end
            function o:extents()
                operations=operations+1
                local text=(self.last_text or {''})[1]:gsub('['..string.char(128)..'-'..string.char(191)..']','')
                return #text*((self.last_size or {})[1]==6 and 4 or 7),10
            end
            return o
        end
        package.preload.images=function() return {new=function() return primitive('image') end} end
        package.preload.texts=function() return {new=function() return primitive('text') end} end
        party={party1_count=1,p0={name='Dawn',zone=17,hpp=86,mpp=77,tp=1450,mob={id=10,main_job=1}}}
        player={id=10,name='Dawn',main_job=1,buffs={}}
        target, subtarget = {id=10,hpp=86}, nil
        local function mob(key)
            if key=='t' then return target elseif key=='st' then return subtarget elseif key=='pet' then return pet end
        end
        game={get_party=function() reads=reads+1; return party end, get_mob_by_target=mob,
            get_info=function() return {zone=zone,logged_in=true} end}
        windower={ffxi=game,get_windower_settings=function() return {ui_x_res=1920,ui_y_res=1080} end,
            file_exists=function() return true end,packets={parse_action=function(data)
                parses=parses+1; return type(data)=='table' and data or action
            end}}
        theme={panel={20,21,22},header={32,33,34},edge={235,236,237},text={255,255,255},
            muted={142,152,162},outline={1,2,3},track={48,49,50},alpha=230}
        settings={enabled=true,look='game',theme='global'}
        o=setmetatable({root=root,ffxi=game,pieces=Pieces,themes={nexus=theme,vanadiel=theme},
            bar_materials={crystal=theme,brass=theme,runestone=theme},boxes={},positions={},
            settings={theme='nexus',scale=1.5,see_through=60},small_addons={settings={party=settings}},
            clock=function() return now end,position=function() return 350,200 end,
            icon=function(_,id) return 'buff/'..id..'.png' end,load_icons=function() end,
            res={jobs={},spells={[23]={en='Test Spell',cast_time=2}},
                job_abilities={[30]={en='Test Ability'}},weapon_skills={[40]={en='Test Skill'}}}}, Overlay)
        function frame() now=now+0.05; o:frame_party(player,{zone=zone},now,settings) end
        function settle() for _=1,16 do frame() end end
        function find_path(pattern)
            for _,obj in ipairs(objects) do
                if obj.visible and obj.last_path and obj.last_path[1]:find(pattern,1,true) then return obj end
            end
        end
        function text_visible(value)
            for _,obj in ipairs(objects) do
                if obj.visible and obj.last_text and obj.last_text[1]==value then return obj end
            end
        end
    """)
    return vm


def test_party_layer_order_and_stable_membership(lua):
    lua.execute("""
        o:configure_party_extras('1','0','12','auto')
        frame()
        assert(find_path('jobs/WAR.png'))
        local function icon_above_panel(icon)
            local ip, iz = icon.last_pos, icon.last_size
            for _,obj in ipairs(objects) do
                local path = obj.last_path and obj.last_path[1]
                local pos, size = obj.last_pos, obj.last_size
                if obj.visible and path and (path:find('fill.png',1,true) or path:find('/panel_',1,true)
                    or path:find('/edge_',1,true)) and pos[1]<ip[1]+iz[1] and pos[1]+size[1]>ip[1]
                    and pos[2]<ip[2]+iz[2] and pos[2]+size[2]>ip[2] then
                    assert(obj.order<icon.order)
                end
            end
        end
        local styles={'glass','match','crystal','brass','rune','tactician','nobox'}
        for _,layout in ipairs{'stacked','wide'} do
            for _,style in ipairs(styles) do
                o:configure_party_bars(layout,style,'1','0','1')
                settle()
                local icon=assert(find_path('jobs/WAR.png'))
                local panel=find_path('fill.png')
                assert(panel and panel.order<icon.order)
                icon_above_panel(icon)
                local count=#objects
                party.party1_count=2
                party.p1={name='Wwwmmmwwwmmmwww',zone=17,hpp=80,tp=99,mob={id=11,main_job=2}}
                settle()
                assert(#objects==count and text_visible(party.p1.name))
                icon_above_panel(assert(find_path('jobs/MNK.png')))
                icon_above_panel(assert(find_path('jobs/WAR.png')))
                party.party1_count,party.p1=1,nil
                settle()
                assert(#objects==count and not find_path('jobs/MNK.png'))
                operations=0; frame()
                assert(operations==0)
            end
        end
    """)


def test_stacked_text_and_tp_symbols_fit_at_real_segoe_ui_height(lua):
    import os

    image_font = pytest.importorskip("PIL.ImageFont")
    font_path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/segoeuib.ttf"
    if not font_path.is_file():
        pytest.skip("4K text measurement requires Windows Segoe UI Bold")

    # Claude's renderer uses 2 physical pixels per UI pixel and Pillow's default text anchor.
    fonts = {pt: image_font.truetype(str(font_path), round(pt * 96 / 72 * 2)) for pt in (6, 7)}

    def bounds(value):
        obj = lua.eval("text_visible")(value)
        font = fonts[obj.last_size[1]]
        _, top, _, bottom = font.getbbox(value)
        return obj.last_pos[2] + top / 2, obj.last_pos[2] + bottom / 2

    lua.execute("""
        o:configure_party_bars('stacked','glass','1','0','1')
        party.p0.name='Skywatcher'
        party.p0.hp,party.p0.hpp,party.p0.mp=342,18,1285
        settle()
    """)
    row = lua.eval("o.party_screen.party_frame.y + 11")
    assert bounds("Skywatcher")[1] <= row + 9
    assert bounds("! 342")[1] <= row + 9
    assert lua.eval("""
        (function()
            local row=o.party_screen.party_frame.y+11
            for _,obj in ipairs(objects) do
                if obj.kind=='image' and obj.visible and obj.last_color[1]==255
                    and obj.last_color[2]==92 and obj.last_color[3]==98 and obj.last_pos[2]<row+9 then
                    return false
                end
            end
            return true
        end)()
    """)
    assert bounds("1285")[1] <= row + 20
    top, bottom = bounds("1450")
    mark = lua.eval("find_path('tp_hex_full.png')")
    assert abs((top + bottom) / 2 - (mark.last_pos[2] + mark.last_size[2] / 2)) <= 1


@pytest.mark.parametrize("style", ["glass", "nobox", "match", "crystal", "brass", "rune", "tactician"])
def test_only_glass_and_no_box_use_the_party_theme(lua, style):
    lua.globals().style = style
    lua.execute("""
        local light={panel={236,224,195},header={222,202,152},edge={133,96,50},
            text={44,33,22},muted={84,67,49},outline={255,240,203},track={180,164,135},alpha=248,light=true}
        o.themes.parchment=light
        settings.theme='parchment'
        o:configure_party_bars('wide',style,'1','0','1')
        party.p0.hp,party.p0.hpp=2418,94
        settle()
        local follows=style=='glass' or style=='nobox'
        assert((o.party_screen.theme==light)==follows)
        if follows then
            assert(text_visible('2418').last_color[1]==light.text[1])
            party.p0.hp,party.p0.hpp=342,18
            settle()
            assert(text_visible('! 342').last_color[1]<190)
        end
    """)


def test_trust_weapon_skill_uses_monster_ability_name(lua):
    lua.execute("""
        o:configure_party_bars('wide','glass','1','1','1')
        o.res.monster_abilities={[54]={en='Starfall'}}
        party.party1_count=2
        party.p1={name='Cloudwarden',zone=17,mob={id=22,is_npc=true}}
        o:incoming(0x028,{actor_id=22,category=11,param=54},false)
        settle()
        assert(parses==1 and text_visible('» Starfall'))
        assert(o.party_casts[22].kind=='skill')
    """)


def test_wide_cast_can_cover_chat_but_clips_at_screen_edge(lua):
    lua.execute("""
        local function cast_plate()
            local plate=assert(find_path('party_cast_face.png'))
            return plate.last_pos[1],plate.last_size[1]
        end
        o:configure_party_bars('wide','glass','1','1','1')
        o.party_casts={[10]={kind='spell',name='Celestial Lullaby',duration=4,started=0,expires=5,zone=17}}
        settle()
        local x,w=cast_plate()
        assert(x>=0 and x<1920-324 and x+w<=1920)
        windower.get_windower_settings=function() return {ui_x_res=305,ui_y_res=1080} end
        settle()
        x,w=cast_plate()
        assert(x>=0 and x+w<=305 and w<35)
    """)


def test_snapped_geometry_and_free_dragging(lua):
    lua.execute("""
        o:configure_party_bars('stacked','glass','1','0','1')
        settle()
        assert(o.party_screen.scale==1 and o.party_screen.alpha==255)
        assert(not o.party_screen.catcher and not o.boxes.party)
        local frame=o.party_screen.party_frame
        assert(frame.x+frame.w==1905 and frame.y==1028 and frame.h==37)
        o:configure_party_bars('stacked','glass','0','0','1')
        settle()
        assert(o.boxes.party and o.party_screen.catcher and o.party_screen.scale==1.5)
        assert(o.party_screen.party_frame.x==350 and o.party_screen.party_frame.y==200)
    """)


def test_casts_filter_raw_actor_share_parse_and_clear(lua):
    lua.execute("""
        local raw=string.rep(string.char(0),5)..string.char(10,0,0,0)
        local outsider=raw:sub(1,5)..string.char(91,0,0,0)
        action={actor_id=10,category=8,param=24931,targets={{actions={{param=23}}}}}
        o:incoming(0x028,raw,false)
        assert(parses==0 and reads==0)
        o:configure_party_bars('stacked','glass','1','1','1')
        o:incoming(0x028,outsider,false)
        assert(parses==0)
        o:incoming(0x028,raw,false)
        assert(parses==1 and o.party_casts[10].name=='Test Spell')
        action.category=4; o:incoming(0x028,raw,false)
        assert(not o.party_casts[10])
        action.category=8; o:incoming(0x028,raw,false)
        action.param=28787; o:incoming(0x028,raw,false)
        assert(not o.party_casts[10])
        action.param=24931; o:incoming(0x028,raw,false)
        now=31; frame()
        assert(not o.party_casts[10])
        o.settings.enabled,o.settings.skillchain=true,true
        o.start_target=function() end; o.start_skillchain=function() end
        o.state={action=function() end}; o.chain_state=o.state
        local count=parses
        o:incoming(0x028,raw,false)
        assert(parses==count+1 and o.party_casts[10])
        o:incoming(0x00A,'',false)
        assert(not o.party_casts)
    """)


def test_pet_plate_is_opaque_below_unchanged_bottom_row_attachments(lua):
    lua.execute("""
        o:configure_party_bars('stacked','glass','1','1','1')
        o:configure_party_extras('1','1','12','left')
        player.buffs={3,33,40}
        o.party_casts={[10]={name='Test Skill',kind='skill',expires=60,zone=17}}
        local function plate()
            for _,obj in ipairs(objects) do
                local pos=obj.last_pos
                if obj.visible and pos and pos[1]==1680 and pos[2]==1041
                    and obj.last_size and obj.last_size[2]==15 then return obj end
            end
        end
        settle()
        assert(not plate())
        local buff=assert(find_path('buff/3.png'))
        local pill=assert(text_visible('» Test Skill'))
        local buff_x,pill_x=buff.last_pos[1],pill.last_pos[1]
        local count=#objects
        pet={id=33}
        frame()
        local cover=assert(plate())
        assert(cover.last_alpha[1]==255 and cover.order<buff.order and cover.order<pill.order)
        assert(buff.last_pos[1]==buff_x and pill.last_pos[1]==pill_x and #objects==count)
        pet=nil; frame()
        assert(not plate() and buff.last_pos[1]==buff_x and pill.last_pos[1]==pill_x)
        pet={id=33}
        o:configure_party_bars('wide','glass','1','1','1')
        frame(); assert(not plate())
        o:configure_party_bars('stacked','glass','0','1','1')
        frame(); assert(not plate())
    """)


def test_layout_style_vitals_buffs_and_symbol_matrix(lua):
    lua.execute("""
        local styles={'glass','match','crystal','brass','rune','tactician','nobox'}
        o:configure_party_extras('1','1','32','left')
        for slot=1,5 do
            party['p'..slot]={name='Member'..slot,zone=17,hpp=85,mpp=74,tp=2120,
                mob={id=10+slot,main_job=slot}}
        end
        party.p0.name='Wwwmmmwwwmmmwww'
        party.p0.hpp=15
        party.p1.hpp,party.p1.tp=0,2999
        party.p2.zone,party.p2.tp=18,2888
        party.p3.mob.is_npc=true
        party.p4.name=party.p0.name
        subtarget={id=14,hpp=55}
        party.a10={name='Rain',zone=17,tp=2110}
        for _,layout in ipairs{'stacked','wide','numbers'} do
            for _,style in ipairs(styles) do
                o:configure_party_bars(layout,style,'1','0','1')
                for n=1,6 do
                    party.party1_count=n
                    for _,amount in ipairs{0,12,32} do
                        player.buffs={}
                        for i=1,amount do player.buffs[i]=i end
                        frame()
                        if layout=='numbers' then
                            assert(text_visible('2110'))
                        else
                            assert(text_visible(party.p0.name) and text_visible('! 15%'))
                            assert(not text_visible('2999') and not text_visible('2888') and not text_visible('2110'))
                            if n>=2 then assert(text_visible('KO')) end
                            if n>=3 then assert(text_visible('Other zone')) end
                            if n>=5 then assert(find_path('ptr_sub.png') and find_path('ptr_'..style..'.png')) end
                            for _,obj in ipairs(objects) do
                                if obj.visible and obj.last_path and obj.last_path[1]:find('buff/',1,true) then
                                    local x=obj.last_pos[1]
                                    assert(x>=0 and x+obj.last_size[1]<=1920)
                                    if style~='nobox' then assert(x>=1920-o.party_view.chat2_room(1920)) end
                                end
                            end
                        end
                    end
                end
                if layout~='numbers' then
                    party.party1_count=1
                    for _,symbol in ipairs{'hex','diamond','gear','chevron','rune','bar'} do
                        o:configure_party_bars(layout,style,'1','0','0',symbol)
                        frame()
                        if symbol~='bar' then
                            assert(find_path('tp_'..symbol..'_full.png'))
                            assert(find_path('tp_'..symbol..'_part.png'))
                            assert(find_path('tp_'..symbol..'_empty.png'))
                        else
                            assert(not find_path('_part.png'))
                        end
                    end
                end
            end
        end
    """)


def test_chat2_limit_can_be_disabled_and_cast_progress_updates_only_its_image(lua):
    lua.execute("""
        o:configure_party_extras('0','1','32','right')
        o:configure_party_bars('stacked','glass','1','1','1')
        for i=1,32 do player.buffs[i]=i end
        o.party_casts={[10]={name='Test Spell',kind='spell',expires=10,started=0,duration=5,zone=17}}
        settle()
        assert(not find_path('buff/20.png'))
        o:configure_party_bars('stacked','glass','1','1','0')
        settle()
        assert(find_path('buff/20.png'))
        local bar=o.party_screen.party_progress[1].node.object
        local prior=bar.last_size[1]
        operations=0
        now=now+.5
        frame()
        assert(operations==1 and bar.last_size[1]>prior)
    """)


def test_old_app_look_mapping_and_casts_clear_on_leave(lua):
    lua.execute("""
        for old,new in pairs{game='numbers',deck='stacked',stacked='wide'} do
            settings.look=old
            settle()
            local design=o.party_screen.party_frame.design
            assert(design.layout==new and not design.snap and not design.casting)
            assert((o.boxes.party==nil)==(old=='game'))
        end
        o:configure_party_bars('stacked','glass','1','1','1')
        party.party1_count=2
        party.p1={name='Fictional',zone=17,hpp=99,mob={id=11,is_npc=true}}
        o:incoming(0x028,{actor_id=11,category=6,param=30},false)
        assert(o.party_casts[11].name=='Test Ability' and o.party_casts[11].expires-now==2.5)
        o:incoming(0x028,{actor_id=10,category=3,param=40},false)
        assert(o.party_casts[10].name=='Test Skill')
        party.party1_count,party.p1=1,nil
        frame()
        assert(not o.party_casts[11])
        o:configure_party_bars('stacked','glass','1','0','1')
        assert(not o.party_casts)
    """)


def test_a_member_elsewhere_shows_the_real_zone_name(lua):
    lua.execute("""
        o.res.zones={[17]={en='Here'},[18]={en='Promyvion - Dem'},[51]={en='Wajaom Woodlands'},
            [59]={en='Silver Sea route to Al Zahbi'}}
        party.party1_count=2
        party.p1={name='River',zone=18,hpp=50}
        for _,layout in ipairs{'stacked','wide'} do
            for _,style in ipairs{'glass','match','tactician','nobox'} do
                o:configure_party_bars(layout,style,'1','0','1')
                party.p1.zone=18; settle()
                assert(text_visible('Promyvion - Dem') and not text_visible('Other zone'))
                party.p1.zone=51; settle()          -- only the zone changed
                assert(text_visible('Wajaom Woodlands') and not text_visible('Promyvion - Dem'))
                for _,unknown in ipairs{0,999} do   -- the game has not said where, or a zone without a name
                    party.p1.zone=unknown; settle()
                    assert(text_visible('Other zone'))
                end
                party.p1.zone=17; settle()
                assert(not text_visible('Here') and not text_visible('Other zone'))
            end
        end
        -- The longest name stays inside the window, right of its left edge.
        local limit
        local text=Pieces.text
        Pieces.text=function(self,x,y,value,size,rgb,bold,room,...)
            if value=='Silver Sea route to Al Zahbi' then limit={x=x,room=room,s=self.scale} end
            return text(self,x,y,value,size,rgb,bold,room,...)
        end
        party.p1.zone=59
        for _,layout in ipairs{'stacked','wide'} do
            o:configure_party_bars(layout,'glass','1','0','1')
            settle()
            local frame=o.party_screen.party_frame
            assert(limit.room>=110*limit.s and limit.x-limit.room>=frame.x)
        end
    """)


def test_a_target_change_moves_no_other_piece_onto_a_new_picture(lua):
    """Reloading a picture shows as a blink, so only a piece that really changed may load one."""
    lua.execute("""
        local swaps, destroyed = 0, 0
        local plain=primitive
        primitive=function(kind)
            local obj=plain(kind)
            local path, destroy=obj.path, obj.destroy
            obj.path=function(self,...)
                -- Out of sight counts too: a target frame that loads as it appears covers the helmet under it.
                local fill=(...):find('fill.png',1,true)
                if self.visible or not fill then swaps=swaps+1 end
                return path(self,...)
            end
            obj.destroy=function(self) destroyed=destroyed+1; return destroy(self) end
            return obj
        end
        party={party1_count=6}
        for i=0,5 do
            party['p'..i]={name='Member'..i,zone=17,hpp=90,hp=1500,mpp=60,mp=700,tp=1200+i*300,
                mob={id=10+i,main_job=i+1}}
        end
        player.buffs={2,13,33,40,41}
        o:configure_party_extras('1','1','32','auto')
        for _,layout in ipairs{'stacked','wide','numbers'} do
            for _,style in ipairs{'glass','match','crystal','brass','rune','tactician','nobox'} do
                for _,snap in ipairs{'1','0'} do
                    for _,casting in ipairs{'1','0'} do
                        target,subtarget=nil,nil
                        o:configure_party_bars(layout,style,snap,casting,'1')
                        settle()
                        swaps,destroyed=0,0
                        for _,id in ipairs{11,14,99,10,15} do
                            target={id=id,hpp=80,name='x'}; settle()
                            subtarget={id=12,hpp=90}; settle()
                            subtarget=target; settle()
                            subtarget=nil; settle()
                        end
                        target=nil; settle()
                        party.p2.hpp=15; settle()
                        party.p2.hpp=90; settle()
                        assert(swaps==0,layout..' '..style..' reloaded '..swaps)
                        assert(destroyed==0)
                    end
                end
            end
        end
    """)


def test_a_target_change_leaves_helmets_alone_on_a_large_free_bar(lua):
    """Bigger, unsnapped bars laid over the game's list, with headpiece icons."""
    lua.execute("""
        party={party1_count=6}
        for i=0,5 do
            party['p'..i]={name='Member'..i,zone=17,hpp=90,hp=1500,mpp=60,mp=700,tp=1200+i*300,
                mob={id=10+i,main_job=i+1}}
        end
        player.buffs={2,13,33}
        o.position=function() return 1500,800 end
        for _,scale in ipairs{1,1.3,1.6,2.2} do
            o.party_scale=scale
            for _,tile in ipairs{'0','1'} do
                for _,layout in ipairs{'stacked','wide'} do
                    o:configure_party_bars(layout,'glass','0','1','1')
                    o:configure_party_extras('1','1','32','auto','empyrean',tile,'party','C:/icons',
                        'WAR:101,MNK:102,WHM:103,BLM:104,RDM:105,THF:106,')
                    target,subtarget=nil,nil
                    settle()
                    local helmets, touched = 0, 0
                    for _,obj in ipairs(objects) do
                        if obj.visible and obj.last_path and obj.last_path[1]:find('C:/icons/',1,true) then
                            helmets=helmets+1
                            for _,method in ipairs{'path','pos','size','color','alpha','show','hide','destroy'} do
                                local call=obj[method]
                                obj[method]=function(...) touched=touched+1; return call(...) end
                            end
                        end
                    end
                    assert(helmets==6)
                    for _,id in ipairs{11,14,10,15,12,11} do
                        subtarget={id=id,hpp=80,name='x'}; settle()
                        target,subtarget=subtarget,nil; settle()
                    end
                    assert(touched==0,layout..' '..scale..' touched '..touched)
                end
            end
        end
    """)


def test_free_panel_turns_solid_only_over_the_games_party_list(lua):
    lua.execute("""
        local spot={350,200}
        o.position=function() return spot[1],spot[2] end
        local function alpha_at(x,y)
            spot={x,y}; settle()
            return o.party_screen.alpha
        end
        for _,layout in ipairs{'stacked','wide'} do
            o:configure_party_bars(layout,'glass','0','0','1')
            local clear=alpha_at(350,200)
            assert(clear<255)
            assert(alpha_at(1650,1000)==255)       -- over the list
            local frame=o.party_screen.party_frame
            local solid=false
            for _,obj in ipairs(objects) do
                if obj.visible and obj.last_alpha and obj.last_alpha[1]==255 and obj.last_pos[1]==frame.x
                    and obj.last_pos[2]==frame.y and obj.last_size[1]==frame.w and obj.last_size[2]==frame.h then
                    solid=true
                end
            end
            assert(solid,'nothing solid behind the panel')
            assert(alpha_at(1650,700)==clear)      -- above a party of one
            party.party2_count=6
            assert(alpha_at(1650,700)==255)        -- over an alliance list
            party.party2_count=nil
            assert(alpha_at(350,200)==clear)
        end
    """)
