from pathlib import Path
from types import SimpleNamespace

import pytest

from vanadiel_nexus.bridge.udp import GameBridge
from vanadiel_nexus.core import party_extras


ROOT = Path(__file__).resolve().parents[1] / "vanadiel_nexus/resources/nexus_overlay"


@pytest.fixture
def lua():
    vm = pytest.importorskip("lupa.lua51").LuaRuntime()
    vm.globals().root = ROOT.as_posix() + "/"
    vm.execute("""
        Party = assert(loadfile(root .. 'party_state.lua'))()
        Overlay = assert(loadfile(root .. 'overlays.lua'))()
        View = assert(loadfile(root .. 'party_view.lua'))()
        prefix = {'p','a1','a2'}
    """)
    return vm


def test_settings_and_capability_gated_bridge():
    assert party_extras.wire_values({}) == "0|0|12|auto"
    assert party_extras.wire_values({"party_job_icons": 1, "party_buffs": True,
                                    "party_buffs_max": 40, "party_buffs_side": "|"}) == "0|1|32|auto"
    assert party_extras.wire_values({"party_buffs_max": 1, "party_buffs_side": "left"}) == "0|0|4|left"
    sent = []
    bridge = SimpleNamespace(_addon_settings={"party_job_icons": True, "party_buffs_side": "right"},
                             _send_port=lambda msg, port: sent.append((msg, port)))
    session = SimpleNamespace(state={}, session_id="session", _session_challenge="challenge", port=5018)
    GameBridge._send_party_extras(bridge, session)
    assert sent == []
    session.state["party_extras_protocol"] = 1
    GameBridge._send_party_extras(bridge, session)
    GameBridge._send_party_extras(bridge, session)
    assert sent == [("PARTY_EXTRAS|session|challenge|1|0|12|right", 5018)]
    bridge._addon_settings["party_buffs"] = True
    GameBridge._send_party_extras(bridge, session)
    assert sent[-1] == ("PARTY_EXTRAS|session|challenge|1|1|12|right", 5018)
    GameBridge._send_party_extras(bridge, session, refresh=True)
    assert len(sent) == 3


def test_headpiece_preview_and_wire_use_nq_only_when_enabled(tmp_path, monkeypatch):
    from vanadiel_nexus.core import jse_armor

    reads = []
    monkeypatch.setattr(party_extras.item_icon_dat, "dat_icon_path",
                        lambda item, *, texture: reads.append((item, texture)) or tmp_path / f"{item}.png")
    party_extras._headpiece_wire_paths.cache_clear()
    try:
        assert party_extras.wire_values({}, with_headpieces=True) == "0|0|12|auto|empyrean|1|party|-|-"
        assert reads == []
        for key, name in (("artifact", "AF"), ("relic", "Relic"), ("empyrean", "Empyrean")):
            for job in jse_armor.JOBS:
                nq = jse_armor.catalog()[job][name]["Head"]["ids"]["NQ"][0]
                assert party_extras.headpiece_path(job.lower(), key).name == f"{nq}.png"
                assert reads[-1] == (nq, True)
        settings = {"party_job_icons": True, "party_job_icon_set": "relic",
                    "party_job_icon_theme": "nexus", "party_job_icon_tile": False}
        sent = []
        bridge = SimpleNamespace(_addon_settings=settings, _send_port=lambda msg, _: sent.append(msg))
        session = SimpleNamespace(state={"party_extras_protocol": 1, "party_headpieces_protocol": 1},
                                  session_id="session", _session_challenge="challenge", port=5018)
        GameBridge._send_party_extras(bridge, session)
        assert sent[0].startswith(f"PARTY_EXTRAS|session|challenge|1|0|12|auto|relic|0|nexus|{tmp_path.as_posix()}|WAR:")
        assert len(sent[0].split("|")[-1].split(",")) == len(jse_armor.JOBS)
        GameBridge._send_party_extras(bridge, session, refresh=True)
        assert len(reads) == 4 * len(jse_armor.JOBS)
    finally:
        party_extras._headpiece_wire_paths.cache_clear()


def test_headpiece_tile_colors_and_legacy_fallback(lua):
    lua.execute("""
        local dark={header={10,20,30},text={110,120,130},edge={1,2,3}}
        local light={light=true,header={200,210,220},text={10,15,20},edge={4,5,6}}
        local o=setmetatable({themes={light=light}},Overlay)
        windower={file_exists=function(path) return path=='C:/cache/42.png' end}
        o:configure_party_extras('1','0','12','auto')
        assert(not o.party_extras.tile and next(o.party_extras.headpieces)==nil)
        o:configure_party_extras('1','0','12','auto','relic','1','light','C:/cache','RDM:42,WAR:43')
        assert(o.next_frame==0 and o.party_extras.headpieces.RDM=='C:/cache/42.png')
        assert(o.party_extras.headpieces.WAR==nil)
        local fill,edge,images
        local layer={
            pill=function(_,x,y,w,h,color) fill=color end,
            rounded=function(_,x,y,w,h,color) edge=color end,
            image=function(_,x,y,w,h,color,alpha,path) images=images+1; assert(path=='C:/cache/42.png') end,
        }
        local data={members={{tile='RDM',group=1,slot=0,name='Ari'}},count=1}
        local path=function() return o.party_extras.headpieces.RDM,true end
        for _,theme in ipairs{dark,light} do
            fill,edge,images=nil,nil,0
            View.draw_extras(layer,data,0,0,1920,1080,dark,1,'deck',o.party_extras,path,nil,nil,theme)
            assert(images==1 and edge==theme.edge)
            assert(fill[1]==(theme.light and 200 or 32) and fill[2]==(theme.light and 210 or 42))
        end
        o.party_extras.tile=false
        fill,edge,images=nil,nil,0
        View.draw_extras(layer,data,0,0,1920,1080,dark,1,'deck',o.party_extras,path,nil,nil,dark)
        assert(images==1 and not fill and not edge)
    """)


def test_shared_reader_decodes_once_and_drops_old_party_buffs(lua):
    lua.execute("""
        local function packet(ids)
            local slots = {}
            for i=1,5 do
                local id = ids[i] or 0
                slots[i] = string.char(id,0,0,0,0,0,0,0,2,0,0,0,0,0,0,0,100,2,33)
                    .. string.char(255):rep(29)
            end
            return string.char(0,0,0,0) .. table.concat(slots)
        end
        package.loaded.packets = {parse=function()
            return {ID=2, Name='Bryn', Zone=17, ['Main job']=21, ['Sub job']=5}
        end}
        local party={party1_count=4,
            p0={name='Ari',zone=17,mob={id=1}},
            p1={name='Bryn',zone=17,mob={id=2}},
            p2={name='Calla',zone=17,mob={id=3,is_npc=true}},
            p3={name='Dara',zone=18,mob={id=4}},
            a10={name='Eira',zone=17,mob={id=5}},
        }
        local received
        local calls = 0
        local overlay = setmetatable({
            root=root, settings={},
            small_addons={settings={party={enabled=true}}},
            stats_host={casters={},estimate={party_update=function(_,update)
                received=update; calls=calls+1
            end}},
            ffxi={get_info=function() return {zone=17,logged_in=true} end,
                get_party=function() return party end},
        }, Overlay)
        overlay:configure_party_extras('1','1','32','left')
        overlay:incoming(0x0DD,string.rep('x',40),true)
        assert(calls==0)
        overlay:incoming(0x0DD,string.rep('x',40),false)
        assert(overlay.party_roster:member_job(party.p1)=='GEO' and received.job==21)
        overlay:incoming(0x076,packet({2,3,4,5}),false)
        local state = overlay.party_roster
        assert(calls==2 and received.buffs[2] == state:member_buffs(party.p1))
        assert(table.concat(state:member_buffs(party.p1),',')=='2,33,612')
        assert(state:member_buffs(party.p2)==nil and state:member_buffs(party.p3)==nil)
        assert(state:member_buffs(party.a10)==nil)
        assert(table.concat(state:member_buffs(party.p0,{buffs={33,6}}),',')=='6,33')
        local unchanged = state.buffs[2]
        overlay:party_incoming(0x076,packet({2}))
        assert(state.buffs[2]==unchanged)

        state:update({actor=2,job=5,sub=21,zone=17},17,true)
        assert(state.buffs[2]==nil)
        overlay:party_incoming(0x076,packet({2}))
        assert(state.buffs[2])
        party.p1.mob=nil
        state:sync(party,17)
        party.p1.mob={id=2}
        state:sync(party,17)
        assert(state.buffs[2]==nil)
        overlay:party_incoming(0x076,packet({2}))
        state:update({actor=2,job=5,sub=21,zone=18},17,true)
        overlay:party_incoming(0x076,packet({2}))
        assert(state.buffs[2]==nil)
        party.p1=nil
        state:sync(party,17)
        assert(state.jobs[2]==nil)
        overlay:party_incoming(0x00A,'')
        assert(overlay.party_roster==nil)
        assert(Party.decode(0x076,'short')==nil)
    """)


def test_job_told_early_is_kept_until_the_member_is_listed_and_in_sight(lua):
    lua.execute("""
        local calla={name='Calla',zone=17}
        for _,update in ipairs{{actor=7,name='Calla',job=3,sub=5,zone=17},{actor=7,job=3,sub=5,zone=17}} do
            local state=Party.new()
            local party={party1_count=1,p0={name='Ari',zone=17,mob={id=1}}}
            state:sync(party,17)
            state:update(update,17,true)          -- before the member is on the list
            party.party1_count,party.p1=2,{name='Calla',zone=17}
            state:sync(party,17)                  -- listed, not in sight
            party.p1.mob={id=7}
            state:sync(party,17)                  -- in sight: the row is now keyed by id
            assert(state:member_job(party.p1)=='WHM')
            party.p1.main_job='BRD'; state:sync(party,17)
            party.p1.main_job='SAM'; state:sync(party,17)
            party.p1.main_job=nil; state:sync(party,17)
            assert(state:member_job(party.p1)=='SAM')
            state:update({actor=7,name='Calla',zone=17},17,true)
            party.p1.mob=nil; state:sync(party,17)
            assert(state:member_job(party.p1)==nil)
        end
    """)


def test_native_extras_render_matrix(lua):
    lua.execute("""
        local theme={text={},muted={}}
        local x,y,w,h=800,20,1920,1440
        local function job_path() return 'art/jobs/RDM.png' end
        local function icon(id) return 'buff/' .. id .. '.png' end
        local buffs={}
        for i=1,32 do buffs[i]=i end
        for n=1,18 do
            local members={}
            for i=1,n do
                members[i]={group=math.floor((i-1)/6)+1,slot=(i-1)%6,name='Member',
                    tile='RDM',buffs=i<=6 and buffs or nil}
            end
            local data={members=members,count=math.min(6,n)}
            for _, scale in ipairs{0.7,1.0,1.5} do
                local sizes={}
                for _, side in ipairs{'left','right','auto'} do
                    local icons, jobs, labels, hidden = 0,0,0,0
                    local expected = View.extras_scale('game',scale)
                    local layer={scale=expected,image=function(_,ix,iy,iw,ih,_,_,path)
                        assert(ix>=0 and ix+iw<=w and iy>=0 and iy+ih<=h and iw==ih)
                        if path:find('jobs',1,true) then
                            jobs=jobs+1
                            if jobs==1 then sizes[#sizes+1]=iw end
                            if jobs>6 then assert(iw<=16) end
                        else
                            icons=icons+1
                        end
                    end,text=function(_,ix,iy,value)
                        assert(ix>=0 and ix<w and iy>=0 and iy<h)
                        assert(value:match('^%+%d+$'))
                        labels=labels+1
                        hidden=hidden+tonumber(value)
                    end}
                    local options={side=side,max=32,buffs=true}
                    View.draw_extras(layer,data,x,y,w,h,theme,scale,'game',options,job_path,icon)
                    assert(jobs==n and icons<=32*data.count)
                    assert(icons>0 and icons+hidden==32*data.count)
                    if side=='right' then assert(labels==data.count) end
                    icons, labels = 0,0
                    View.draw_extras(layer,data,x,y,w,h,theme,scale,'game',{side=side,max=4},job_path,icon)
                    assert(icons<=4*data.count and labels==data.count)
                end
                for _, size in ipairs(sizes) do
                    if scale==1 then
                        assert(size==14)
                    else
                        assert(scale<1 and size<14 or scale>1 and
                            size==14)
                    end
                end
            end
        end
    """)


def test_off_uses_original_party_draw_and_skips_reader(lua):
    lua.execute("""
        windower = {get_windower_settings=function() return {ui_x_res=1920,ui_y_res=1080} end}
        local party={party1_count=1,p0={name='Ari',zone=17,tp=1500,main_job='RDM'}}
        local game={get_party=function() return party end, get_mob_by_target=function() end}
        local options={enabled=true,look='game',theme='nexus'}
        local theme={text={},muted={},header={},panel={},edge={}}
        local operations={}
        local layer=setmetatable({alpha=240,count=0,party_frame=false,catcher=false},{__index=function(_,key)
            return function(_,...) operations[#operations+1]={key,...} end
        end})
        layer.reserve=function() end
        local overlay=setmetatable({settings={scale=1,enabled=true,see_through=0},
            small_addons={settings={party=options}}, party_view=View, party_screen=layer,
            ffxi=game,themes={nexus=theme}, boxes={}, position=function() return 10,20 end,
            track=function() end, party_reader=function() error('reader must stay off') end},Overlay)
        overlay:frame_party({name='Ari'},{zone=17},0,options)
        local original=operations
        operations={}
        overlay:configure_party_extras('0','0','12','auto')
        overlay:party_incoming(0x076,string.rep('x',244))
        overlay:frame_party({name='Ari'},{zone=17},0,options)
        assert(#original==#operations and overlay.party_roster==nil)
        for i,row in ipairs(original) do
            for j=1,10 do
                if type(row[j])=='table' then assert(type(operations[i][j])=='table')
                else assert(row[j]==operations[i][j]) end
            end
        end
    """)


def test_party_jobs_survive_a_reload_a_job_change_and_a_zone(lua, tmp_path):
    lua.globals().data_dir = tmp_path.as_posix() + "/"
    lua.execute("""
        windower={dir_exists=function() return true end}
        local party={party1_count=2,p0={name='Ari',zone=17,mob={id=1}},p1={name='Calla',zone=17,mob={id=7}}}
        local real_time=os.time
        local ahead=0
        os.time=function() return real_time()+ahead end
        local function addon(name)
            return setmetatable({root=root,data=data_dir,settings={},party_extras={jobs=true},
                small_addons={settings={party={enabled=true}}},clear_chain_box=function() end,drop_info=function() end,
                ffxi={get_player=function() return {name=name} end,get_info=function() return {zone=17,logged_in=true} end,
                    get_party=function() return party end}},Overlay)
        end
        local function job(overlay)
            overlay.party_roster=overlay.party_roster or overlay:new_party_roster()
            overlay.party_roster:sync(party,17)
            return overlay.party_roster:member_job(party.p1)
        end
        local packet={ID=7,Name='Calla',Zone=17,['Main job']=3,['Sub job']=5}
        package.loaded.packets={parse=function() return packet end}
        local first=addon('Ari')
        assert(job(first)==nil)
        first:party_incoming(0x0DD,string.rep('x',40))
        assert(job(first)=='WHM')
        first:job_change(); assert(job(first)=='WHM')
        first:party_incoming(0x00A,''); assert(job(first)=='WHM')
        packet={ID=7}                                  -- an HP update without a job takes nothing away
        first:party_incoming(0x0DF,string.rep('x',40)); assert(job(first)=='WHM')
        first:unload()

        assert(job(addon('Ari'))=='WHM')               -- the reload
        assert(job(addon('Bryn'))==nil)                -- each character keeps its own
        local again=addon('Ari'); job(again)
        packet={ID=7,Name='Calla',Zone=17,['Main job']=12}
        again:party_incoming(0x0DD,string.rep('x',40)); assert(job(again)=='SAM')
        packet={ID=7,Name='Calla',Zone=17}             -- the game stopped telling the job
        again:party_incoming(0x0DD,string.rep('x',40)); assert(job(again)==nil)
        ahead=600; assert(job(addon('Ari'))==nil)      -- an old file is not trusted
        os.time=real_time
    """)


def test_member_walking_into_your_zone_gets_the_job_and_buffs(lua):
    lua.execute("""
        local sent
        local function dd(zone,job)
            sent={ID=7,Name='Calla',Zone=zone,['Main job']=job,['Sub job']=job}
            return Party.decode(0x0DD,string.rep('x',40),function() return sent end)
        end
        local calla={name='Calla',zone=17,mob={id=7}}
        local party={party1_count=2,p0={name='Ari',zone=17,mob={id=1}},p1=calla}
        local state=Party.new()
        state:sync(party,17); state:update(dd(0,3),17,true)
        state:update({buffs={[7]={33}}},17,true)
        assert(state:member_job(calla)=='WHM' and state:member_buffs(calla)[1]==33)

        state:update(dd(50,0),17,true)                 -- off to another zone: the game leaves the job out
        calla.zone,calla.mob=50,nil; state:sync(party,17)
        assert(state:member_job(calla)=='WHM' and state:member_buffs(calla)==nil)

        state:update(dd(0,3),17,true)                  -- back: zone 0 means your own zone
        state:update({buffs={[7]={40,2}}},17,true)     -- told once, before Calla is in sight
        calla.zone=17; state:sync(party,17)
        assert(state:member_buffs(calla)==nil)
        calla.mob={id=7}; state:sync(party,17)
        assert(state:member_job(calla)=='WHM' and table.concat(state:member_buffs(calla),',')=='2,40')

        for _=1,3 do                                   -- MP ticks that leave the job out
            state:update({actor=7},17,true); state:sync(party,17)
            assert(state:member_job(calla)=='WHM' and #state:member_buffs(calla)==2)
        end

        state:update(dd(0,0),17,true)                  -- in your zone with no job: hidden on purpose
        state:sync(party,17)
        assert(state:member_job(calla)==nil and #state:member_buffs(calla)==2)
    """)


def test_target_bar_shows_a_party_members_own_buffs_and_nobody_elses(lua):
    """2026-12-28: only what the game sent (yourself, and party members in your zone)."""
    lua.execute("""
        local function buff_packet(...)
            local slots = {}
            for _, entry in ipairs{...} do
                local id, list, body, mask = entry[1], entry[2], {}, {0,0,0,0,0,0,0,0}
                for i = 0, 31 do
                    local status = list[i+1] or 255
                    body[#body+1] = string.char(status % 256)
                    local at = math.floor(i/4)+1
                    mask[at] = mask[at] + math.floor(status/256) * 4^(i%4)
                end
                slots[#slots+1] = string.char(id,0,0,0,0,0,0,0,unpack(mask)) .. table.concat(body)
            end
            while #slots < 5 do slots[#slots+1] = string.rep('\\0',48) end
            return string.char(0x76,0,0,0) .. table.concat(slots)
        end
        local here = 17
        local player = {id=10, name='Dawn', main_job_id=7, buffs={40,255,2}}
        local ally = {name='Fern', zone=here, mob={id=11}}
        local party = {party1_count=2, party2_count=1, p0={name='Dawn',zone=here,mob={id=10}}, p1=ally,
            a10={name='Far',zone=here,mob={id=12}}}
        local drawn
        local pieces = {new=function() return {count=1, hide=function(self) self.count=0 end} end}
        local target
        windower = {ffxi={get_player=function() return player end, get_party=function() return party end,
            get_info=function() return {zone=here,logged_in=true} end,
            get_mob_by_id=function() end, get_mob_by_index=function() end,
            get_mob_by_target=function(key) if key=='t' then return target end end}}
        package.preload.images=function() return {} end
        package.preload.texts=function() return {} end
        local o = setmetatable({root=root, ffxi=windower.ffxi, pieces=pieces, themes={nexus={}}, bar_materials={},
            positions={}, boxes={}, clock=function() return 5 end, icon=function(_,id) return id end,
            load_icons=function() end, track=function() end, res={},
            view={draw=function(_,data) drawn=data; return 1,1,1,1 end},
            settings={enabled=true,everyone=true,theme='nexus',override='global',enemy_look='panel',scale=1,
                boxes={enemy=true}}}, Overlay)
        local function look(id, more)
            target = {id=id, name='x', hpp=100, index=id, spawn_type=13}
            for k,v in pairs(more or {}) do target[k]=v end
            o:frame_target(player, windower.ffxi.get_info(), 5)
            return table.concat(drawn.buffs,','), table.concat(drawn.debuffs,',')
        end
        local function expect(id, good, bad, more)
            local g, b = look(id, more)
            assert(g==good and b==bad, id..': '..g..' / '..b)
        end
        expect(10, '40', '2')                          -- yourself, the game's own list
        expect(11, '', '')                             -- nothing sent yet, so nothing claimed
        o:incoming(0x076, buff_packet({11,{33,214,214,3,580}}))
        expect(11, '33,214,214,580', '3')              -- two of the same song both show; party bars are off here
        assert(drawn.wrap and not drawn.enemy)
        local same = drawn.buffs
        look(11); assert(drawn.buffs == same)          -- same list, so icons aren't looked up again
        expect(12, '', '')                             -- alliance
        expect(99, '', '')                             -- someone outside the party
        expect(11, '', '', {hpp=0})
        o:incoming(0x076, buff_packet({11,{}}))
        expect(11, '', '')                             -- everything wore off
        o:incoming(0x076, buff_packet({11,{33}}))
        expect(11, '33', '')
        ally.zone, ally.mob = 50, nil
        expect(11, '', '')                             -- left the zone
        ally.zone, ally.mob = here, {id=11,is_npc=true}
        expect(11, '', '')                             -- trusts send no list
        o.settings.everyone = false
        o.next_frame, o.party_roster = 0, {}
        o.incoming(o, 0x076, buff_packet({11,{33}}))
        assert(not next(o.party_roster))               -- players switched off: the packet isn't even read
    """)
