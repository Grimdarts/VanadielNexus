from pathlib import Path

import pytest

from tests.test_inventory_lua import _load_addon


ROOT = Path("vanadiel_nexus/resources/nexus_overlay").resolve()


def test_host_gates_reads_and_lazy_views_and_owns_position(tmp_path):
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    for name in ("stats_host", "bag_state", "gear_stats", "game_stats", "buff_estimates",
                 "buff_estimate_data", "gear_bonus_data"):
        (tmp_path / f"{name}.lua").write_bytes((ROOT / f"{name}.lua").read_bytes())
    # The real views belong to the screen-side lane.
    stand_in = """
        return {new=function()
            loads=loads+1
            return {
                set_position=function(self,x,y) self.x,self.y=x,y end,
                get_position=function(self) return self.x,self.y end,
                layout_bounds=function() return {w=120,h=60} end,
                bounds=function(self) return {x=self.x,y=self.y,w=120,h=60} end,
                hide=function(self) self.visible=false end,
                destroy=function(self) self.visible=false; destroyed=destroyed+1 end,
                update=function(self,snapshot,opts) self.visible=true; self.sample=snapshot; self.opts=opts end,
            }
        end}
    """
    for kind in ("bag", "stats"):
        (tmp_path / f"{kind}_view.lua").write_text(stand_in, encoding="utf-8")
    lua.globals().root = tmp_path.as_posix() + "/"
    lua.execute("""
        loads, destroyed, reads, now = 0, 0, 0, 0
        local info = {logged_in=true}
        local p = {name='Example', id=10, main_job='NIN', sub_job='WAR', buffs={}}
        local api = {ffxi={
            get_info=function() return info end, get_player=function() return p end,
            get_items=function(kind) reads=reads+1; return kind=='equipment' and {} or {gil=123} end,
            get_bag_info=function(id) if id==0 then return {max=80,count=62} end end,
        }, send_command=function() end}
        local overlay = {root=root, settings={theme='nexus'}, positions={}, res={items={}},
            clock=function() return now end,
            position=function(_, kind) return 20, kind=='stats' and 50 or 200 end,
            clamp_parser_position=function(_,x,y) return math.max(0,x), math.max(0,y) end,
            save_spot=function(_,kind,name,x,y) saved={kind,name,x,y} end,
        }
        local host=assert(loadfile(root..'stats_host.lua'))().new(overlay,{},api)
        host:frame(false,true)
        assert(loads==0 and reads==0)
        host:command('stats','on'); host:command('bags','on')
        host:frame(false,false)
        assert(loads==2 and reads==0)
        now=1; host:frame(false,true)
        local stats, bags = host.views.stats, host.views.bags
        assert(stats.sample.job=='NIN' and stats.sample.stats.acc_main.value==nil)
        assert(bags.sample.bags[1].used==62 and bags.sample.gil==123)
        assert(stats.opts.scale==100 and bags.opts.global_theme=='nexus' and reads==2)
        now=1.5; host:frame(false,true); assert(reads==2)
        host.gear.snapshot.complete = true
        host.gear.snapshot.values = {magic_burst=55, magic_burst_ii=45, cure_potency=45, cure_potency_ii=40}
        local combined=host:stat_snapshot(p, {cells={{id='magic_burst'}, {id='cure_potency'}}}, true).stats
        assert(combined.magic_burst.value==85 and combined.magic_burst.cap==nil)
        assert(combined.cure_potency.value==75 and combined.cure_potency.cap==80)

        local items={}; host:layout_items(items)
        assert(#items==2 and items[1].id=='nexus.stats' and items[2].id=='nexus.bags')
        assert(host:mouse(1,25,205,false) and host:mouse(0,45,235,false) and host:mouse(2,45,235,false))
        assert(saved[1]=='bags' and saved[2]=='Example' and saved[3]==40 and saved[4]==230)
        host:command('bags','reset')
        assert(saved[1]=='bags' and saved[3]==24 and saved[4]==490)

        -- Found 33: a fight counts as an open menu, so both stay up unless the player says otherwise.
        info.menu_open=true; now=1.8; host:frame(false,true); assert(stats.visible and bags.visible)
        host:configure('menus', {stats=true, bags=false, loot=true})
        host:frame(false,true); assert(not stats.visible and bags.visible)
        now=1.9; host.next_frame=0; host:frame(false,true); assert(not stats.visible and bags.visible)
        host:configure('menus', {stats=false, bags=true, loot=true})
        host.next_frame=0; host:frame(false,true); assert(stats.visible and not bags.visible)
        local asked, tick = 0, host.game.tick
        host.game.tick=function() asked=asked+1 end
        host.next_frame=0; host:frame(false,true); assert(asked==0)      -- a menu outside a fight
        p.status=4; host.next_frame=0; host:frame(false,true); assert(asked==0)
        p.status=1; host.next_frame=0; host:frame(false,true); assert(asked==1)
        p.status, host.game.tick = nil, tick
        info.menu_open=false; now=2.2; host:frame(false,true); assert(stats.visible and bags.visible)
        overlay.hidden=true; host:frame(false,true); assert(not stats.visible and not bags.visible)
        overlay.hidden=false; now=2.8; host:frame(false,true)
        host:frame(true,true); assert(not stats.visible and not bags.visible)

        p.buffs={33,321}
        host.estimate:action({category=4,param=511,targets={{id=10,actions={{message=230}}}}},10)
        host.estimate:action({category=6,param=109,targets={{id=10,actions={{message=420,param=11}}}}},10)
        local haste_opts={cells={{id='haste_magic'}}}
        assert(host:stat_snapshot(p,haste_opts,true).stats.haste_magic.value==30700/1024)
        host.game.values.acc_main=123
        host:incoming(0x00B,'',false)
        p.buffs={}; now=10
        assert(host:stat_snapshot(p,haste_opts,true).stats.haste_magic.value==30700/1024)
        p.buffs={33,321}; now=11
        assert(host:stat_snapshot(p,haste_opts,true).stats.haste_magic.value==30700/1024)
        assert(host.estimate.roll_totals[321]==11 and host.game.values.acc_main==123)
        host:reset_context(false)
        p.buffs={}; now=12; host:stat_snapshot(p,haste_opts,true)
        now=14
        assert(host:stat_snapshot(p,haste_opts,true).stats.haste_magic.value==0)
        assert(next(host.estimate.seen)==nil and next(host.estimate.roll_totals)==nil)
        host:reset_context(false,true)
        assert(next(host.game.values)==nil)
        host:command('stats','off'); assert(host.gear==nil and destroyed==1)
        host:reset_context(true); assert(host.bags==nil and destroyed==2)
    """)


def test_missing_view_leaves_addon_commands_working(tmp_path):
    root = tmp_path / "nexus_overlay"
    root.mkdir()
    for name in ("stats_host.lua", "small_addons.lua", "overlays.lua", "pieces.lua", "themes.json"):
        (root / name).write_bytes((ROOT / name).read_bytes())
    lua = _load_addon(addon_path=tmp_path.as_posix() + "/", prepare="""
        local stock_load = loadfile
        loadfile = function(path)
            if path:match('overlays%.lua$') then return function() return {new=function(_,res,clock)
                return {root=windower.addon_path..'nexus_overlay/', res=res, clock=clock,
                    frame=function() end, settings={theme='nexus'}}
            end} end end
            return stock_load(path)
        end
    """)
    assert lua.eval("events['addon command'] ~= nil")
    lua.execute("""
        events['addon command']('stats','on')
        events['addon command']('bags','on')
        events.prerender()
        events['addon command']('scan')
        assert(#sent>0)
    """)


def test_host_draws_the_real_views():
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    lua.globals().root = ROOT.as_posix() + "/"
    lua.execute("""
        now, nodes, windower = 0, {}, nil
        local function node(kind)
            local o = {kind=kind, txt='', shown=false}
            for _, name in ipairs{'size','path','font','bold','italic','stroke_width','stroke_color',
                    'stroke_alpha','bg_alpha'} do o[name] = function() end end
            function o:pos(x, y) self.x, self.y = x, y end
            function o:color(r, g, b) self.rgb = r..','..g..','..b end
            function o:alpha(a) self.a = a end
            function o:text(t) self.txt = t end
            function o:extents() return #self.txt * 6, 14 end
            function o:show() self.shown = true end
            function o:hide() self.shown = false end
            o.destroy = o.hide
            nodes[#nodes + 1] = o
            return o
        end
        package.preload.images = function() return {new=function() return node('image') end} end
        package.preload.texts = function() return {new=function() return node('text') end} end
        function shown(text)
            for _, o in ipairs(nodes) do if o.shown and o.txt == text then return o end end
        end

        local info, slots = {logged_in=true}, 62
        local p = {name='Example', id=10, main_job='NIN', sub_job='WAR', buffs={}}
        local api = {ffxi={get_info=function() return info end, get_player=function() return p end,
            get_items=function(kind) return kind == 'equipment' and {} or {gil=1234567} end,
            get_bag_info=function(id) if id == 0 then return {max=80, count=slots} end end,
        }, send_command=function() end}
        local pieces = assert(loadfile(root..'pieces.lua'))()
        local theme = {id='nexus', panel={17,25,41}, header={32,48,74}, edge={39,204,226}, text={244,247,255},
            muted={184,199,221}, outline={7,11,21}, track={53,68,92}, alpha=238, light=false}
        local overlay = {root=root, pieces=pieces, themes={nexus=theme}, settings={theme='nexus'}, positions={},
            res={items={}}, clock=function() return now end, position=function() return 20, 50 end,
            clamp_parser_position=function(_, x, y, area)
                return math.max(0, math.min(x, 1920 - area.w)), math.max(0, math.min(y, 1080 - area.h))
            end}
        host = assert(loadfile(root..'stats_host.lua'))().new(overlay, {}, api)

        -- The app has both off. The player turns them on in game.
        host:configure('stats', {enabled=false, job='*', style='plain', labels='short', columns=2, rows=1,
            theme='global', font='Segoe UI', scale=100, see_through=0, box=false, colors={},
            cells={{id='acc_main', col=1, row=1}, {id='haste_total', col=2, row=1}}})
        host:configure('bags', {enabled=false, layout='column', show='both', orange=10, red=0, gil=true, hidden={},
            theme='global', font='Segoe UI', scale=100, see_through=0, box=false})
        host:frame(false, true)
        assert(#nodes == 0)
        host:command('stats', 'on'); host:command('bags', 'on')
        host:frame(false, true)
        local stats, bags = host.views.stats, host.views.bags
        assert(stats.visible and bags.visible)
        assert(stats.view.catcher and bags.view.catcher)
        assert(shown('Acc').rgb == '244,184,96', 'default color comes from the view')

        -- Right-aligned numbers settle on the next draws, then nothing is drawn until something changes.
        assert(shown('62/80 (18)').a == 1)
        local draws, update = 0, bags.update
        bags.update = function(...) draws = draws + 1; return update(...) end
        for i = 1, 14 do now = now + .01; host:frame(false, true) end
        assert(draws > 2 and shown('62/80 (18)').a == 255 and shown('1,234,567').a == 255)
        assert(not bags.view.restless and not stats.view.restless)
        draws = 0
        for i = 1, 5 do now = now + .001; host:frame(false, true) end
        assert(draws == 0)

        slots = 75; host:inventory(); now = now + 5; host:frame(false, true)
        assert(shown('75/80 (5)').rgb == '245,158,11')

        host.game.values.acc_main = 1284; now = now + 1; host:frame(false, true)
        assert(shown('1284'))
        host:configure('menus', {stats=true, bags=true, loot=true})
        info.menu_open = true; now = now + 1; host:frame(false, true)
        assert(not shown('1284') and not shown('75/80 (5)'))
        info.menu_open = false; now = now + 1; host:frame(false, true)
        assert(shown('1284') and shown('75/80 (5)'))
        host:command('stats', 'off')
        assert(host.views.stats == nil and host.drawn.stats == nil and bags.visible)
    """)
