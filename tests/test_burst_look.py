"""Offline coverage for the skillchain burst view and its app-to-addon wire path."""
from pathlib import Path

import pytest

from tests.conftest import register_for_disposal
from tests.test_inventory_lua import _load_addon
from tests.test_skillchain_overlay_lua import GAME, game
from tests.test_target_overlay_lua import WORLD
from vanadiel_nexus.bridge.udp import GameBridge
from vanadiel_nexus.core import overlay_look
from vanadiel_nexus.core.setup_check import install_addon


ROOT = Path(__file__).resolve().parents[1] / "vanadiel_nexus/resources/nexus_overlay"
LOOKS = {"veil": 12, "lattice": 12, "astral": 24}

# Model image texture assignments and object lifetime. Retain only live objects so
# the same harness can detect a leak over many consecutive chains.
PRIMITIVES = """
function reset_counts()
    counts = {new=0, loads=0, writes=0, text=0, glow_color=0}
end
reset_counts()
live = {}
local serial = 0
local function primitive(kind, settings)
    serial = serial + 1
    counts.new = counts.new + 1
    local self = {kind=kind, serial=serial, settings=settings, rgb={255,255,255}, a=255,
        w=settings.text and settings.text.size or 11}
    live[serial] = self
    function self:path(p)
        self.file = p
        counts.loads = counts.loads + 1
    end
    function self:pos(x,y) self.x, self.y = x,y end
    function self:size(w,h) self.w, self.h = w,h end
    function self:color(r,g,b)
        self.rgb = {r,g,b}
        if self.file and self.file:find('/burst/') and not self.file:find('/glyph_') then
            counts.glow_color = counts.glow_color + 1
        end
    end
    function self:alpha(a) self.a = a; counts.writes = counts.writes + 1 end
    function self:show() self.visible = true end
    function self:hide() self.visible = false end
    function self:destroy()
        assert(live[self.serial], 'destroyed twice')
        live[self.serial] = nil
    end
    function self:text(value) self.value = value; counts.text = counts.text + 1 end
    function self:extents() return #self.value * self.w * .61, self.w * 1.25 end
    local function noop() end
    self.font,self.italic,self.stroke_width,self.stroke_color,self.stroke_alpha,self.bold =
        noop,noop,noop,noop,noop,noop
    return self
end
package.preload.images = function() return {new=function(s) return primitive('image', s) end} end
package.preload.texts = function() return {new=function(_, s) return primitive('text', s) end} end
function count_live()
    local n = 0
    for _ in pairs(live) do n = n + 1 end
    return n
end
function count_visible()
    local n = 0
    for _, p in pairs(live) do if p.visible == true then n = n + 1 end end
    return n
end
function visible_text(value)
    for _, p in pairs(live) do
        if p.kind == 'text' and p.visible == true and p.value == value then return p end
    end
end
"""

START = "enable(); finish(3,221,185,0,ally,mob); now=104; finish(3,42,185,288,player,mob)"
TERMINAL = START + "; now=108; finish(3,8,185,288,ally,mob)"


def prepare(lua):
    lua.execute(PRIMITIVES)
    lua.globals().theme_json = lua.table_from(overlay_look.themes(), recursive=True)


@pytest.mark.parametrize("theme", overlay_look.themes())
@pytest.mark.parametrize("scale", [1, 1.5])
def test_view_matrix(theme, scale):
    lupa = pytest.importorskip("lupa.lua51")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    prepare(lua)
    lua.globals().root = ROOT.as_posix() + "/"
    lua.globals().theme_key = theme
    lua.globals().scale = scale
    lua.execute("""
        Pieces=assert(loadfile(root .. 'pieces.lua'))()
        View=assert(loadfile(root .. 'skillchain_view.lua'))()
        Glow=assert(loadfile(root .. 'burst_glow.lua'))()
        images, texts=require('images'), require('texts')
        theme=theme_json[theme_key]
        for _, key in ipairs{'panel','header','edge','text','muted','outline','track'} do
            theme[key] = Pieces.color(theme[key])
        end
        function render(look, elements, rows, expected)
            local h = View.height(rows)
            local data = {x=10, y=20, theme=theme, scale=scale, see_through=0, opacity=1,
                hero=true, phase='BURST', seconds=3, remaining=2.1, fill=.5, level=2,
                chain={result='Darkness', name='Sample Mage', move='Sample Move', step=2},
                rows={}, elements=elements}
            for i=1,rows do data.rows[i]={name='Sample Ally', move='Weapon skill', result='Fusion', tp=1000, level=2} end
            local glow = Glow.new(root .. 'burst/', images, look, true, elements, 1, 9)
            assert(#glow.sprites == expected)
            data.glyphs = glow.glyphs
            glow:update(2, 10, 20, 460, h, scale)
            local sprite = glow.sprites[1].image
            assert(sprite.x == math.floor(10 - 58*scale) and sprite.y == math.floor(20 - 58*scale))
            assert(sprite.w == math.floor(314*scale) and sprite.h == math.floor((h/2+84)*scale))
            for _, size in ipairs{.75, 1.25, 1} do
                glow:update(2, 10, 20, 460, h, scale, size)
                assert(sprite.x == math.floor(10 - 58*scale*size))
                assert(sprite.y == math.floor(20 - 58*scale*size))
                assert(sprite.w == math.floor((230+84*size)*scale))
                assert(sprite.h == math.floor((h/2+84*size)*scale))
            end
            local names = look == 'astral' and (function()
                local values = {}
                for _, i in ipairs{1,2,4,3} do values[#values+1] = glow.sprites[i].path:match('aura_(%a+)_') end
                return table.concat(values, ',')
            end)()
            if names then
                local a,b,c,d=unpack(elements)
                local want=#elements==4 and {a,b,c,d} or #elements==2 and {a,a,b,b} or {a,a,a,a}
                assert(names == table.concat(want, ','):lower())
            end
            local box = Pieces.new(root, images, texts)
            View.draw(box,data)
            assert(box.restless)
            for _=1,6 do View.draw(box,data) end
            assert(not box.restless)
            assert(sprite.serial < box.pools.image[1].object.serial)
            assert(box.pools.image[#box.pools.image].object.serial < box.pools.text[1].object.serial)
            local timer = assert(visible_text('BURST 3'))
            assert(math.abs(timer.x + timer.w * .61 * #timer.value / 2 - (10+404*scale)) < 1)
            assert(math.abs(timer.y + timer.w * 1.25 / 2 - (20+19*scale)) < 1)
            assert(visible_text(elements[1]).y < visible_text('Darkness').y)
            if not theme.light then assert(visible_text('Darkness').rgb[1] == 206) end
            View.draw(box,data)  -- a second draw confirms the text sizes
            local before = counts.text
            data.remaining, data.fill = 2.05, .49
            assert(glow:update(2.3, 10, 20, 460, h, scale))
            View.draw(box,data)
            assert(counts.text == before)
            local glow_colors = counts.glow_color
            data.seconds,data.remaining = 2,2
            View.draw(box,data)
            local orange=0
            for _, object in pairs(live) do
                local rgb=object.rgb
                if object.visible == true and rgb[1]==245 and rgb[2]==158 and rgb[3]==11 then
                    assert(object.serial > sprite.serial)
                    orange=orange+1
                end
            end
            assert(orange > 0 and counts.glow_color == glow_colors)
            glow:destroy()
            box:destroy()
            assert(count_live() == 0)
        end
    """)
    render = lua.globals().render
    for name, count in LOOKS.items():
        for elements in (["Water"], ["Fire", "Light"], ["Ice", "Earth", "Water", "Dark"]):
            for rows in range(1, 6):
                render(name, lua.table_from(elements), rows, count)


def test_visibility_switches_drag_and_replacement(game, tmp_path):
    prepare(game)
    game.execute(START + "; player.main_job='RDM'; player.sub_job='WAR'")
    tick = game.globals().tick
    tick(104.1)
    assert game.eval("#overlay.glow.sprites") == 12
    game.execute("now=108; finish(3,8,185,288,ally,mob)")
    tick(108.4)
    assert game.eval("#overlay.glow.sprites") == 12
    assert game.eval("overlay.boxes.skillchain.width") == 460
    assert game.eval("overlay.boxes.skillchain.height") == 203
    assert game.eval("overlay:mouse(1, 8, 276, false)") is None
    game.execute("assert(overlay:mouse(1, 32, 285, false)); overlay:mouse(0, 8, 285, false); overlay:mouse(2, 8, 285, false)")
    tick(108.6)
    assert game.eval("overlay.boxes.skillchain.x") == 0
    assert game.eval("overlay.glow.sprites[1].image.x") == -58
    game.execute("overlay:configure_burst('astral','0','0')")
    assert game.eval("count_live()") == 0
    tick(108.8)
    assert game.eval("#overlay.glow.sprites") == 4
    assert game.eval("overlay.glow:update(109, 0, 280, 460, 195, 1)") is None
    tick(109.1, True)
    assert game.eval("count_visible()") == 0
    tick(109.2)
    assert game.eval("count_visible()") > 0
    game.execute("overlay:key(88,true,false); overlay:key(88,false,false)")
    assert game.eval("count_visible()") == 0
    game.execute("overlay:key(88,true,false); overlay:key(88,false,false); menu=true; selected=nil; battle=nil")
    tick(109.4)
    assert game.eval("overlay.glow") is not None  # skillchain box keeps its target in a menu
    game.execute("selected=mob; now=109.6; finish(3,8,185,767,ally,mob)")
    tick(109.6)
    assert game.eval("overlay.glow_chain.result") == "Radiance"
    game.execute("overlay:reset()")
    assert game.eval("count_live()") == 0
    assert (tmp_path / "addons/VanadielNexus/data/burst-look.txt").read_text().strip() == "astral|0|0"


@pytest.mark.parametrize("job,expected", [(job, True) for job in ("BLM","SCH","GEO","RDM","SMN","BLU","WHM")]
                         + [("WAR", False)])
def test_main_job_controls_hero(game, job, expected):
    game.execute(f"{TERMINAL}; player.main_job='{job}'; player.sub_job='BLM'")
    game.globals().tick(108.5)
    assert (game.eval("overlay.glow") is not None) == expected
    game.execute("overlay:configure_burst('off','1','0')")
    game.globals().tick(108.7)
    assert game.eval("overlay.glow") is None


def test_burst_shows_while_the_chain_can_still_go_on(game):
    """A normal chain can be carried on for longer than it can be burst, so the two share the box."""
    prepare(game)
    game.execute("enable(); player.main_job='RDM'; finish(3,221,185,0,ally,mob)")
    tick = game.globals().tick
    tick(101)
    assert game.eval("overlay.glow") is None   # nothing to burst on an opener
    game.execute("now=104; finish(3,42,185,288,player,mob)")
    tick(104.5)
    assert game.eval("#overlay.glow.sprites") == 12
    for text in ("BURST 8", "WAIT 3"):
        assert game.eval(f"visible_text('{text}')") is not None
    tick(108)
    assert game.eval("visible_text('BURST 4')") is not None and game.eval("visible_text('GO! 5')") is not None
    tick(112.5)   # the burst is over, the chain has half a second left: same layout, no glow
    assert game.eval("overlay.glow.sprites[5].shown") == 0
    assert game.eval("visible_text('GO! 1')") is not None
    assert game.eval("visible_text('BURST 0')") is None
    game.execute("player.main_job='WAR'")
    tick(112.6)
    assert game.eval("overlay.glow") is None


def test_missing_pictures_keep_burst_text(game, tmp_path):
    prepare(game)
    assets = tmp_path / "addons/VanadielNexus/nexus_overlay/burst"
    (assets / "shared/glyph_fire.png").rename(assets / "shared/glyph_fire.test-missing")
    (assets / "veil/veil_glow_tl.png").rename(assets / "veil/veil_glow_tl.test-missing")
    game.execute(TERMINAL + "; player.main_job='BLM'")
    game.globals().tick(108.5)
    game.globals().tick(108.6)
    assert game.eval("overlay.glow.sprites[5].missing") is True
    assert game.eval("overlay.glow.glyphs.Fire") is None
    assert game.eval("visible_text('Fire')") is not None


@pytest.mark.parametrize("look", LOOKS)
def test_no_retained_images_or_lua_growth_over_800_chains(game, look, record_property):
    prepare(game)
    game.globals().look = look
    game.execute("""
        windower.send_ipc_message=function() end
        enable(); player.main_job='SCH'; overlay:configure_burst(look,'1','0')
        function replay(first, last)
            for i=first,last do
                now=100+i*20; finish(3,221,185,0,ally,mob)
                now=now+4; finish(3,42,185,288,player,mob)
                now=now+4; finish(3,8,185,288,ally,mob)
                tick(now+.1)
                assert(overlay.glow)
                tick(now+1)
                tick(now+9)
                assert(not overlay.glow and count_visible()==0)
                made = made or count_live()
                assert(count_live() == made)   -- the same pieces every time
            end
            collectgarbage('collect')
            return collectgarbage('count')
        end
    """)
    replay = game.globals().replay
    warm = replay(1, 100)   # the remembered text sizes have settled by now
    after = replay(101, 900)
    record_property("lua_kib_after_100_chains", warm)
    record_property("lua_kib_after_900_chains", after)
    assert after - warm < 12, (look, warm, after)


@pytest.mark.parametrize(
    ("sound_overrides", "wire_sounds", "expected_cues"),
    [
        ({}, "1|1", ["go", "burst", "go", "burst"]),
        ({"go_sound": False}, "1|0", ["burst", "burst"]),
        ({"burst_sound": False}, "0|1", ["go", "go"]),
    ],
)
def test_app_message_to_addon_draw_and_reload(
    qapp, monkeypatch, tmp_path, sound_overrides, wire_sounds, expected_cues,
):
    # Use the real bridge, addon dispatch, installed assets and packet-driven view.
    # Intercept the datagrams at either end, without opening game ports.
    assert install_addon(str(tmp_path))
    home = tmp_path / "addons/VanadielNexus"
    data = home / "data"
    data.mkdir()
    lua = _load_addon(5555)
    lua.execute("original_windower=windower")
    lua.execute(WORLD + GAME)
    prepare(lua)
    lua.globals().windower.addon_path = home.as_posix() + "/"
    lua.execute("""
        for k,v in pairs(windower) do original_windower[k]=v end
        windower=original_windower
        windower.ffxi.get_items=function() return {} end
        package.loaded.resources=res
        res.items, res.zones = {}, {}
        package.loaded.socket.gettime=function() return now end
        cues={}
        windower.play_sound=function(path) cues[#cues+1]=path:match('/(%a+)%.wav$') end
    """)
    source = (home / "VanadielNexus.lua").read_text(encoding="utf-8")
    lua.execute(source)
    bridge = register_for_disposal(GameBridge(listen_port=0))
    messages = []
    monkeypatch.setattr(bridge, "_send_port", lambda message, port: messages.append((message, port)))
    settings = {
        "skillchain_box": True, "burst_glow": "astral", "burst_motion": False,
        "burst_sounds": True, "burst_glow_size": "large", **sound_overrides,
    }
    bridge.configure_overlay_look(overlay_look.wire_values(settings))
    bridge.configure_burst_look(overlay_look.burst_wire_values(settings))
    lua.execute("sent={}; events.load()")
    bridge._handle_datagram(lua.globals().sent[1].encode())
    challenge, port = messages[-1]
    assert port == 5555 and challenge.startswith("SCAN|")
    lua.globals().queued = challenge
    lua.execute("sent={}; os.clock=function() return now end; events.prerender()")
    for packet in lua.globals().sent.values():
        bridge._handle_datagram(packet.encode())
    wire = {message.split("|")[0]: message for message, port in messages if port == 5555}
    assert bridge.state["burst_look_protocol"] == 2
    assert len(wire["OVERLAY_LOOK"].split("|")) == 15
    burst_values = f"astral|0|{wire_sounds}|large"
    assert wire["BURST_LOOK"].endswith(f"|{burst_values}")
    assert len(wire["BURST_LOOK"].encode()) <= 256
    fields = wire["BURST_LOOK"].split("|")

    def receive(message):
        lua.globals().queued = message
        lua.execute("now=now+1; os.clock=function() return now end; events.prerender()")

    receive("|".join([*fields[:2], "b" * 32, *fields[3:]]))
    assert not (data / "burst-look.txt").exists()
    receive(wire["OVERLAY_LOOK"])
    receive("|".join([*fields[:-1], "oversized"]))
    assert not (data / "burst-look.txt").exists()
    receive(wire["BURST_LOOK"])
    assert (data / "burst-look.txt").read_text().strip() == burst_values
    # Reload without the app sending anything. Both settings files still apply.
    lua.execute("events.unload()")
    lua.globals().theme_json = lua.table_from(overlay_look.themes(), recursive=True)
    lua.execute(source)
    lua.execute("""
        events.load()
        player.main_job='BLM'
        function action(id, result)
            events['incoming chunk'](0x028, {actor_id=player.id, category=3, param=id,
                targets={{id=mob.id, actions={{message=185,add_effect_message=result}}}}})
        end
        selected=mob; player.vitals.tp=1500
        now=200; action(221,0); events.prerender()
        now=203.1; events.prerender()
        now=204; action(42,288); events.prerender()
        now=207.1; events.prerender()
        now=208; action(8,288); events.prerender()
        now=208.1; events.prerender()
    """)
    assert list(lua.globals().cues.values()) == expected_cues
    assert lua.eval("visible_text('Light')") is not None
    astral = [p for p in lua.globals().live.values() if p.file and "/astral/" in p.file]
    assert len(astral) == 4
    assert {sprite.w for sprite in astral} == {335}
    lua.execute("events['zone change']()")
    assert lua.eval("count_live()") == 0

    # Protocol 1 uses one switch. Addons without burst support get only the overlay look.
    messages.clear()
    session = bridge._sessions[bridge._active_id]
    session.state["burst_look_protocol"] = 1
    bridge.configure_burst_look(burst_values)
    legacy_sound = "1" if wire_sounds == "1|1" else "0"
    assert [message.split("|")[3:] for message, _ in messages] == [["astral", "0", legacy_sound]]
    messages.clear()
    session.state.pop("burst_look_protocol")
    session.overlay_look_sent = None
    bridge.configure_overlay_look(overlay_look.wire_values(settings))
    bridge.configure_burst_look("veil|1|0")
    assert [message.split("|")[0] for message, _ in messages] == ["OVERLAY_LOOK"]


def test_burst_text_ignores_a_size_from_the_previous_draw():
    """The game can report the last drawn size right after a text change."""
    lupa = pytest.importorskip("lupa.lua51")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute("""
        texts = {new=function()
            local t = {drawn=0, value=''}
            return setmetatable(t, {__index=function(_, key)
                if key == 'extents' then return function(s) return s.drawn, 12 end end
                if key == 'text' then return function(s, v) s.value = v end end
                if key == 'pos' then return function(s, x) s.x = x end end
                return function() end
            end})
        end}
        function frame(view, value)
            view:begin({alpha=255, outline={0,0,0}}, 1, 0, 1)
            view:text(100, 0, value, 11, {1,1,1}, true, nil, true)
            local t = view.pools.text[1].object
            t.drawn = #t.value * 10
            return t.x
        end
    """)
    pieces = lua.execute((ROOT / "pieces.lua").read_text(encoding="utf-8"))
    view = pieces.new("", None, lua.globals().texts)
    frame = lua.globals().frame
    for _ in range(8):
        frame(view, "BURST 10")
    for _ in range(8):
        x = frame(view, "BURST 9")
    assert x == 30


def _late_sizes():
    """Pieces in a world where a text's size is only known after it has been drawn."""
    lupa = pytest.importorskip("lupa.lua51")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute("""
        made, drawn = 0, {}
        local function new()
            made = made + 1
            local t = {drawn=0, value=''}
            function t:extents() return self.drawn, 12 end
            function t:text(v) self.value = v end
            function t:hide() self.shown = false end
            function t:show() self.shown = true end
            drawn[#drawn + 1] = t
            return setmetatable(t, {__index=function() return function() end end})
        end
        library = {new=new}
        function render() for _, t in ipairs(drawn) do if t.shown then
            t.drawn, t.next = t.next or 0, #t.value * 10   -- the size arrives two draws late
        end end end
        theme = {alpha=255, outline={0,0,0}, muted={1,1,1}, track={2,2,2}}
    """)
    pieces = lua.execute((ROOT / "pieces.lua").read_text(encoding="utf-8"))
    lua.globals().view = pieces.new("", lua.globals().library, lua.globals().library)
    return lua


def test_long_text_is_shortened_once_and_never_blinks():
    lua = _late_sizes()
    lua.execute("""
        function show(value)
            view:begin(theme, 1, 0, 1)
            view:text(0, 0, value, 11, {1,1,1}, true, 100)
            view:finish()
            render()
            return view.pools.text[1].object.value
        end
    """)
    seen = [lua.globals().show("A very long weapon skill") for _ in range(30)]
    assert len(set(seen[15:])) == 1 and seen[-1].endswith("…") and len(seen[-1]) > 4
    assert "…" not in seen[:1] and all(len(value) > 4 for value in seen)
    assert lua.globals().show("Short") == "Short"
    assert lua.globals().show("A very long weapon skill") == seen[-1]   # remembered, right on the first draw


def test_timer_bar_running_out_does_not_remake_the_box():
    lua = _late_sizes()
    lua.execute("""
        function draw(fill)
            view:begin(theme, 1, 0, 1)
            view:bar(0, 0, 400, 4, fill, {1,1,1})
            view:text(0, 10, 'Name', 11, {1,1,1})
            view:pill(0, 30, 50, 20, {1,1,1})
            view:finish()
        end
        draw(1)
        before = made
        for _, fill in ipairs{.5, .004, .001, 0, 1} do draw(fill) end
    """)
    assert lua.eval("made") == lua.eval("before")


def test_extra_pictures_go_behind_the_text():
    lua = _late_sizes()
    lua.execute("""
        view:begin(theme, 1, 0, 1)
        view:text(0, 0, 'a', 11, {1,1,1}); view:text(0, 0, 'b', 11, {1,1,1}); view:finish()
        old = view.pools.text[2].object
        view:begin(theme, 1, 0, 1)
        view:image(0, 0, 5, 5, {1,1,1}, 255); view:text(0, 0, 'b', 11, {1,1,1}); view:finish()
        picture = view.pools.image[1].object
        for i, t in ipairs(drawn) do
            if t == picture then at = i elseif t == view.pools.text[1].object then text_at = i end
        end
    """)
    assert not lua.eval("view.pools.text[2].object == old")
    assert lua.eval("at < text_at") and lua.eval("view.pools.text[1].object.value") == "b"


def test_a_reused_text_never_takes_the_size_of_the_one_before():
    """Jason's 1.18.4 screenshot: "Ice" was cut to "I..." and labels sat beside their badges."""
    lua = _late_sizes()
    lua.execute("""
        function show(value, max_width)
            view:begin(theme, 1, 0, 1)
            local width = view:text(0, 0, value, 11, {1,1,1}, true, max_width)
            view:finish(); render()
            return view.pools.text[1].object.value, width
        end
    """)
    show = lua.globals().show
    for _ in range(20):
        show("Someone · A very long weapon skill", 400)
    for _ in range(20):
        text, width = show("Ice", 60)
        assert text == "Ice"
    assert width == 30
    for _ in range(20):
        text, width = show("MAGIC BURST", None)
    assert (text, width) == ("MAGIC BURST", 110)
    assert show("Ice", 60) == ("Ice", 30)


def test_countdown_is_only_measured_once():
    lua = _late_sizes()
    lua.execute("""
        function show(value)
            view:begin(theme, 1, 0, 1)
            view:text(100, 0, value, 11, {1,1,1}, true, nil, false, nil, {center=true})
            view:finish(); render()
            return view.restless
        end
    """)
    show = lua.globals().show
    for _ in range(6):
        assert show("BURST 8") is True    # never seen before: measured over the next draws
    assert show("BURST 8") is False
    for second in range(7, -1, -1):
        assert show(f"BURST {second}") is False
        assert lua.eval("view.pools.text[1].object.value") == f"BURST {second}"


@pytest.mark.parametrize("look", LOOKS)
def test_nothing_is_made_or_remade_when_the_chain_lands(game, look):
    prepare(game)
    game.globals().look = look
    game.execute("""
        enable(); player.main_job='RDM'; overlay:configure_burst(look,'1','0')
        finish(3,221,185,0,ally,mob); tick(101); tick(103)
        reset_counts()
        now=104; finish(3,42,185,288,player,mob)
    """)
    game.globals().tick(104.05)
    assert game.eval("counts.new") == 0
    assert game.eval("visible_text('BURST 8')") is not None
    loaded = "(function() local n=0; for _,s in ipairs(overlay.glow.sprites) do if s.checked then n=n+1 end end; return n end)()"
    before = game.eval(loaded)
    assert before == 4                      # one layer, not every glow picture at once
    for step in range(2, 30):
        game.globals().tick(104 + step * .05)
        now = game.eval(loaded)
        assert now - before <= 4
        before = now
    assert before == LOOKS[look] and game.eval("counts.new") == 0


def test_astral_dark_extends_outward_on_its_own_quadrants():
    lupa = pytest.importorskip("lupa.lua51")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    prepare(lua)
    lua.globals().root = ROOT.as_posix() + "/"
    lua.execute("""
        local Glow=assert(loadfile(root .. 'burst_glow.lua'))()
        local glow=Glow.new(root .. 'burst/', require('images'), 'astral', false, {'Dark','Water'}, 0, 8)
        glow:update(1, 80, 80, 460, 203, 1, 1)
        local dark, water = glow.sprites[1].image, glow.sprites[3].image
        assert(dark.y == 80-58-9 and dark.w == 314+9)
        assert(water.y == math.floor(80+203+58-(203/2+84)) and water.w == 314)
        glow:start({'Water'}, 8, 16)
        glow:update(9, 80, 80, 460, 203, 1, 1)
        assert(dark.y == 80-58 and dark.w == 314)
        glow:destroy()
        assert(count_live()==0)
    """)


def test_astral_ice_crystals_vary_in_size_and_follow_ice_quadrants():
    lupa = pytest.importorskip("lupa.lua51")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    prepare(lua)
    lua.globals().root = ROOT.as_posix() + "/"
    lua.execute("""
        local Glow=assert(loadfile(root .. 'burst_glow.lua'))()
        local glow=Glow.new(root .. 'burst/', require('images'), 'astral', false, {'Ice','Water'}, 0, 8)
        glow:update(1, 80, 80, 460, 203, 1, 1)
        local a, b, c, d = unpack(glow.crystals)
        assert(a.image.visible and b.image.visible and not c.image.visible and not d.image.visible)
        assert(a.image.w == 42 and b.image.w == 34)
        glow:hide()
        assert(not a.image.visible and not b.image.visible)
        glow:start({'Water','Ice'}, 8, 16)
        glow:update(9, 80, 80, 460, 203, 1, 1.25)
        assert(not a.image.visible and not b.image.visible and c.image.visible and d.image.visible)
        assert(c.image.w == 35 and d.image.w == 47)
        glow:destroy()
        assert(count_live()==0)
    """)


def test_astral_glow_fades_between_pictures_without_dipping():
    lupa = pytest.importorskip("lupa.lua51")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    prepare(lua)
    lua.globals().root = ROOT.as_posix() + "/"
    lua.execute("""
        Glow=assert(loadfile(root .. 'burst_glow.lua'))()
        glow=Glow.new(root .. 'burst/', require('images'), 'astral', true, {'Fire'}, 0, 8)
        function strength(now, art)
            glow.next_tick = 0
            glow:update(now, 0, 0, 460, 200, 1)
            local left = 1
            for _, s in ipairs(glow.sprites) do if s.quadrant == 1 then left = left * (1 - art * s.shown / 255) end end
            return 1 - left
        end
    """)
    for step in range(10):
        lua.globals().strength(.05 * step, .5)   # load every picture
    seen = [lua.globals().strength(.6 + i * .013, .5) for i in range(200)]
    assert max(seen) - min(seen) < .03


@pytest.mark.parametrize("theme,boxed,see_through,outline", [
    ("parchment", True, 0, 0), ("frost", True, 0, 0),   # a pale outline hides small dark letters
    ("nexus", True, 0, 220),
    ("parchment", False, 0, 220),   # words straight over the game still need it
    ("parchment", True, 60, 220),   # so do words on a box the game shows through
])
def test_solid_light_boxes_drop_the_text_outline(theme, boxed, see_through, outline):
    lupa = pytest.importorskip("lupa.lua51")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    prepare(lua)
    lua.globals().root = ROOT.as_posix() + "/"
    lua.globals().theme_key, lua.globals().boxed, lua.globals().see = theme, boxed, see_through
    assert lua.execute("""
        local Pieces = assert(loadfile(root .. 'pieces.lua'))()
        local theme = theme_json[theme_key]
        for _, key in ipairs{'panel','header','edge','text','muted','outline','track'} do
            theme[key] = Pieces.color(theme[key])
        end
        local box = Pieces.new(root, require('images'), require('texts'))
        box:begin(theme, 1, see)
        if boxed then box:panel(0, 0, 200, 80) end
        box:text(5, 5, 'Savage Blade', 11, theme.muted)
        box:finish()
        return box.pools.text[1].set.stroke_alpha[1]
    """) == outline
