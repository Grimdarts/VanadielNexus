"""Offline Lua 5.1 profile. Run from the checkout with py -3 -m tools.profile_overlays."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from tests.test_inventory_lua import _load_addon
from tests.test_skillchain_overlay_lua import GAME, WORLD
from vanadiel_nexus.core.overlay_sizes import convert
from vanadiel_nexus.core.setup_check import install_addon
from vanadiel_nexus.core.small_addons import wire_values


ROOT = Path(__file__).resolve().parents[1]
THEMES = json.loads((ROOT / "vanadiel_nexus/resources/nexus_overlay/themes.json").read_text())
PREPARE = """
local socket_loader = package.preload.socket
local inventory_api = windower.ffxi
""" + WORLD + GAME + """
game.get_items = function(bag,index)
    if bag=='equipment' then return equipment end
    if index then return bags[bag] and bags[bag][index] end
    return inventory_api.get_items(bag)
end
game.get_bag_info = function() return {count=30,max=80,enabled=true} end
game.get_mob_by_target = function(which)
    if which=='me' then return player end
    if which=='pet' then return pet end
    if which=='t' then return selected end
    if which=='bt' then return battle end
end
windower.addon_path = profile .. '/'
local incoming = {}
windower.register_event = function(name, fn)
    if name=='incoming chunk' then incoming[#incoming+1]=fn end
    events[name]=fn
end
function incoming_chunk(id, data)
    for _, fn in ipairs(incoming) do fn(id,data,data,false,false) end
end
windower.file_exists = function() return true end
windower.add_to_chat = function() end
windower.send_command = function() end
windower.send_ipc_message = function() end
package.preload.resources = function() return res end
package.preload.packets = function() return {new=function() return {} end,inject=function() end} end
package.preload.xml = function() return {parse=function() return nil end} end
res.items,res.zones,res.jobs,res.buffs = {}, {}, {}, res.buffs or {}
res.items[1] = {en='Test Sword', category='Weapon'}
res.items[2] = res.items[1]
os.clock = function() return now end
local scheduled = {}
coroutine.schedule = function(fn, delay) scheduled[#scheduled+1] = {fn, now+delay} end
function advance()
    local i = 1
    while i <= #scheduled do
        local task=scheduled[i]
        if task[2]<=now then
            table.remove(scheduled,i)
            task[1]()
        else i=i+1 end
    end
end
package.preload.socket = function()
    local s=socket_loader()
    s.gettime=os.clock
    return s
end

timings, calls, active = {}, {}, 'Shared'
local function record(kind, duplicate)
    if not duplicate then return end
    local row=calls[active]
    if not row then row={image=0,text=0}; calls[active]=row end
    row[kind]=row[kind]+1
end
local function primitive(kind, value)
    local obj = {value=value, shown=false}
    for _,key in ipairs{'text','size','pos','color','alpha','stroke_width','stroke_color',
                        'stroke_alpha','bold','path','font','italic'} do
        obj[key]=function(self,a,b,c)
            local old=self['last_'..key]
            record(kind,old and old[1]==a and old[2]==b and old[3]==c)
            if not old then old={}; self['last_'..key]=old end
            old[1],old[2],old[3]=a,b,c
            if key=='text' then self.value=a end
        end
    end
    function obj:show() record(kind,self.shown); self.shown=true end
    function obj:hide() record(kind,not self.shown); self.shown=false end
    function obj:destroy() self.shown=false end
    function obj:extents()
        local width,height=0,0
        for line in (self.value..'\\n'):gmatch('(.-)\\n') do
            width,height=math.max(width,#line*5),height+13
        end
        return width,height
    end
    return obj
end
package.preload.images = function() return {new=function() return primitive('image','') end} end
package.preload.texts = function() return {new=function(v) return primitive('text',v) end} end
package.preload.json = function() return {parse=function() return parse_theme() end} end
"""

SETUP = """
local function upvalue(fn, key)
    for i=1,100 do
        local name,value=debug.getupvalue(fn,i)
        if name==key then return value end
        if name==nil then break end
    end
end
local function timed(name, fn, ...)
    local prior, start = active, timer()
    active=name
    local a,b,c,d=fn(...)
    timings[name]=(timings[name] or 0)+timer()-start
    active=prior
    return a,b,c,d
end
local function wrap(obj, key, name)
    local fn=obj[key]
    obj[key]=function(...) return timed(name,fn,...) end
end
local frame=events.prerender
local o=assert(upvalue(frame,'overlay'))
local tools=assert(upvalue(frame,'small_addons'))
local combat=assert(upvalue(frame,'combat'))
local collector
local host=o.stats_host
local root=o.root
local busy=scene=='busy'
local parked=scene=='docked / hidden'
local roster={party1_count=busy and 6 or 3, party2_count=busy and 6 or 0, party3_count=busy and 6 or 0}
local allies={player}
for group,prefix in ipairs{'p','a1','a2'} do
    for slot=0,roster['party'..group..'_count']-1 do
        local m=group==1 and slot==0 and player or {
            id=player.id+group*6+slot, name='Member'..group..slot, hpp=92, mpp=70, status=busy and 1 or 0}
        allies[#allies+1]=m
        roster[prefix..slot]={mob=m,name=m.name,zone=180,main_job=group+slot,
            sub_job=1,hpp=m.hpp,mpp=70,vitals={tp=800},tp=800,hp=1800,mp=400}
    end
end
game.get_party=function() return roster end
player.vitals.hp,player.vitals.mp,player.vitals.mpp=1800,400,80
player.status,player.main_job,player.sub_job,player.main_job_level=busy and 1 or 0,'NIN','WAR',99
player.buffs,player.z,player.movement_speed={33,40,43},1,5
selected,battle=mob,busy and mob or nil
mob.distance,mob.z,pet.distance=64,0,16
events.load()
tools:configure(wire)
o:configure({'1','1','nexus','global','100','0','0','1','global'})
if size_line then o:configure_overlay_sizes(size_line) end
o:start_skillchain()
o:configure_party_extras('1','1','8','right')
host:command('stats','on')
host:command('bags','on')
for _,line in ipairs{stats_line or false,bags_line or false} do
    if line then
        local kind,opts=tools:configure_stat_overlay(line)
        assert(kind)
        host:configure(kind,opts)
    end
end
tools:configure_parser_board(parser_line or 'parserboard,1,detailed,framed,global,1,18,Segoe UI,100')
if parked then tools:configure_parser_dock('parserdock,1,right,live,instant,0') end
combat.configure(player.name:lower(),1)
collector=assert(combat.collector)
if busy then assert(collector:command('start')) end
wrap(collector,'action','Parser packets')
wrap(combat,'board_frame','Parser board')
wrap(combat,'board_visibility','Parser visibility')
wrap(combat,'dock_frame','Parser dock')
if combat.board then wrap(combat.board,'update','Parser board') end
for key,name in pairs{frame_player='Player',frame_target='Enemy',frame_party='Party',
                     frame_skillchain='Skillchain',frame_info='Info'} do wrap(o,key,name) end
wrap(o,'incoming','Overlay packets')
wrap(o.chain_state,'publish','Skillchain IPC')
wrap(host,'stat_snapshot','Stats')
local draw=host.draw
function host:draw(kind, ...) return timed(kind=='stats' and 'Stats' or 'Bags',draw,self,kind,...) end

local listeners={}
local function observe(event,fn)
    listeners[#listeners+1]={event,fn}
    return function() end
end
local function signal(...)
    for _,row in ipairs(listeners) do if row[1]=='unhandled command' then row[2](...) end end
end
local env={windower=windower,texts=require('texts'),buffactive={}}
local identity,binding={sub='WAR'},{job='NIN',server=1,character=player.name}
local routing={weapon='Test Sword',modes={Idle='Normal',Engaged='Normal'},tier={}}
local state={enabled=true,page='M1',activity=0,labels={}}
for i=1,22 do state.labels[i]={label='Action '..i,category='utility',available=true} end
local controls={overlay_state=function() return state end,overlay_recasts=function() return {} end}
local panel=assert(loadfile(modules..'status_panel.lua'))().new(env,binding,
    assert(loadfile(modules..'../jobs/NIN.lua'))(),routing,observe,os.clock,error,profile,root,
    {schedule=function(fn,delay)
        coroutine.schedule(function() timed('Job Status Panel',fn) end,delay)
    end})
local g13=assert(loadfile(modules..'g13_overlay.lua'))().new(env,binding,controls,routing,
    observe,os.clock,error,profile,function() return false end,root,
    assert(loadfile(modules..'g13_view.lua'))())
local candidate={settings={features={nin={}}}}
if parked then tools:configure_g13_dock('g13dock,1,bottom,live,instant') end
g13.start(identity)
panel.start(candidate,identity)
signal('nexus_overlay','g13_overlay','on')
signal('nexus_overlay','panel_character','on')
if parked then
    signal('nexus_overlay','panel_character','off')
    o.hidden=true
end

"""

DRIVE = """
local party_packet=string.rep('\\0',4)
for slot=1,5 do
    local id=(roster['p'..slot] or roster.p0).mob.id
    party_packet=party_packet..string.char(id%256,math.floor(id/256),0,0)..string.rep('\\0',12)
        ..string.char(3,4,5,10,11,33,40,43)..string.rep(string.char(255),24)
end
local function step(i)
    now=now+1/60
    if not parked and i%60==1 then incoming_chunk(0x076,party_packet) end
    if not parked and i%240==1 then
        incoming_chunk(0x028,{actor_id=roster.p1.mob.id,category=3,param=221,
            targets={{id=mob.id,actions={{message=185,param=200}}}}})
    end
    if busy then
        if i%10==0 then
            equipment.main=i%20==0 and 1 or 2
            incoming_chunk(0x050,string.rep('\\0',8))
            routing.weapon=i%20==0 and 'Test Sword' or 'Test Blade'
            timed('Job Status Panel',panel.change,candidate,identity)
        end
        local actor=allies[i%#allies+1]
        mob.hpp=40+i%60
        for j=1,3 do
            local ws=i%40==0 and j==1
            incoming_chunk(0x028,{actor_id=ws and player.id or actor.id,category=ws and 3 or 1,
                param=ws and 42 or 0,targets={{id=mob.id,actions={{message=ws and 185 or 1,param=100,
                    add_effect_message=ws and 288 or 0,add_effect_param=50}}}}})
        end
    end
    frame()
    timed('G13',g13.tick,identity)
    advance()
end
"""

RUN = SETUP + DRIVE + """
for i=1,240 do step(i) end
assert(not busy or (collector.mode=='running' and #collector.engine:snapshot().players==18))
assert(parked or (o.player_screen.count>0 and o.screen.count>0 and o.party_screen.count>0
    and (o.info_screen or o.info_screens.info).count>0
    and o.chain_screen and combat.board.visible
    and host.views.stats.visible and host.views.bags.visible))
timings,calls={},{}
collectgarbage('collect')
local heap=collectgarbage('count')
local peak=heap
local start=timer()
for i=241,6240 do
    step(i)
    if i%60==0 then peak=math.max(peak,collectgarbage('count')) end
end
local elapsed=timer()-start
local ending=collectgarbage('count')
collectgarbage('collect')
local result={frames=6000, us=elapsed*1e6/6000, lua_kib=ending-heap,
    peak_kib=peak-heap, retained_kib=collectgarbage('count')-heap,
    timings=timings,calls=calls}
if busy and o.configure_party_bars then
    result.party_pieces={}
    o:configure_party_extras('1','0','12','left','empyrean','1','party','C:/fixture','NIN:42')
    roster.p0.hpp,roster.p0.tp=19,2120
    for slot=1,5 do
        roster['p'..slot].main_job='NIN'
        roster['p'..slot].tp=({0,490,1000,1450,3000})[slot]
    end
    battle,selected,pet=nil,nil,nil
    for slot=0,5 do roster['a1'..slot],roster['a2'..slot]=nil,nil end
    for _,layout in ipairs{'stacked','wide','numbers'} do
        for _,style in ipairs{'glass','match','crystal','brass','rune','tactician','nobox'} do
            if layout~='numbers' or style=='glass' then
                if o.party_screen then o.party_screen:destroy(); o.party_screen=nil end
                o:configure_party_bars(layout,style,'1','0','1','auto')
                for _=1,16 do o:frame_party(player,{zone=180},now,tools.settings.party) end
                local row={}
                for kind,pool in pairs(o.party_screen.pools) do
                    local visible=0
                    for _,node in ipairs(pool) do if node.shown then visible=visible+1 end end
                    row[kind],row[kind..'_reserved']=visible,#pool
                end
                result.party_pieces[layout..'/'..style]=row
            end
        end
    end
end
return result
"""


def lua_literal(value):
    if isinstance(value, dict):
        return "{" + ",".join(f"[{json.dumps(k)}]={lua_literal(v)}" for k, v in value.items()) + "}"
    if isinstance(value, bool):
        return str(value).lower()
    return json.dumps(value, ensure_ascii=False)


def load_harness(profile_dir, scene, settings):
    (profile_dir / "data").mkdir()
    lua = _load_addon(addon_path=profile_dir.as_posix() + "/", prepare=(
        "profile = " + json.dumps(profile_dir.as_posix()) + "\n"
        + "function parse_theme() return " + lua_literal(THEMES) + " end\n" + PREPARE))
    lua.globals().timer = perf_counter
    lua.globals().modules = (ROOT / "gearswap/PlayerSystem/modules").as_posix() + "/"
    lua.globals().scene = scene
    lua.globals().wire = wire_values(settings, THEMES)
    return lua


def profile(scene, revision=None):
    with TemporaryDirectory(prefix=".vn-overlay-profile-", dir=ROOT) as tmp:
        assert install_addon(tmp)
        profile_dir = Path(tmp) / "addons/VanadielNexus"
        if revision:
            resource = ROOT / "vanadiel_nexus/resources/nexus_overlay"
            for source in resource.glob("*.lua"):
                name = source.relative_to(ROOT).as_posix()
                (profile_dir / "nexus_overlay" / source.name).write_bytes(
                    subprocess.check_output(["git", "show", f"{revision}:{name}"], cwd=ROOT))
        settings = dict.fromkeys((
            "info_line", "info_zone_time", "info_speed", "info_distance", "player_bars",
            "party_bars", "g13_overlay", "status_panel"), True) | {"party_bars_look": "deck"}
        # Compare the same drawn sizes as the pre-unification profile.
        settings.update(convert(settings))
        lua = load_harness(profile_dir, scene, settings)
        result = dict(lua.execute(RUN))
        if "party_pieces" in result:
            result["party_pieces"] = {name: dict(row) for name, row in result["party_pieces"].items()}
        result["timings"] = {key: value * 1e6 / result["frames"] for key, value in result["timings"].items()}
        result["calls"] = {name: {kind: count / result["frames"] for kind, count in row.items()}
                           for name, row in result["calls"].items()}
        return result


if __name__ == "__main__":
    revision = sys.argv[1] if len(sys.argv) > 1 else None
    print(json.dumps({scene: profile(scene, revision) for scene in ("idle", "busy", "docked / hidden")}, indent=2))
