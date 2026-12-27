"""The loot pop-ups: real addon Lua with packets built to Windower's field layout."""
import struct
from pathlib import Path
from types import SimpleNamespace

import pytest

from vanadiel_nexus.bridge.udp import GameBridge
from vanadiel_nexus.core import bag_overlay, item_icon_dat, loot_popups, overlay_look, stats_overlay

ROOT = Path("vanadiel_nexus/resources/nexus_overlay").resolve()
ME, OTHER = 10, 77

SETUP = """
    now, asked, saved, menu, bags, treasure, lots = 0, {}, nil, false, {inventory={max=80}}, {}, {}
    local function piece() return setmetatable({}, {__index=function(_, key)
        if key=='extents' then return function() return 40, 12 end end
        return function() end
    end}) end
    package.preload.images = function() return {new=piece} end
    package.preload.texts = function() return {new=piece} end
    windower = {file_exists=function() return false end, dir_exists=function() return true end, ffxi_path='none'}
    local api = {get_windower_settings=function() return {ui_x_res=1920, ui_y_res=1080} end, ffxi={
        get_info=function() return {logged_in=true, menu_open=menu} end,
        get_player=function() return {name='Example', id=10, main_job='NIN'} end,
        get_items=function(kind) if kind=='treasure' then return treasure end; return bags end,
        get_party=function() return {p0={lots=lots}} end,
        lot_item=function(slot) asked[#asked+1]='lot '..slot end,
        pass_item=function(slot) asked[#asked+1]='pass '..slot end,
    }}
    local theme = {alpha=240}
    for _, key in ipairs{'panel','header','edge','text','muted','outline','track'} do theme[key]={1,2,3} end
    overlay = {root=root, data=root, settings={theme='nexus'}, themes={nexus=theme}, positions={},
        res={items={[500]={en='Test Ring', flags={Rare=true}}, [501]={en='Test Hide', flags={}},
            [4103]={en='Dark Crystal', flags={}}}},
        pieces=assert(loadfile(root..'pieces.lua'))(), clock=function() return now end,
        position=function(_, _, _, _, _, _, y, x) return x, y end,
        clamp_parser_position=function(_, x, y) return x, y end,
        save_spot=function(_, id, name, x, y) saved={id, name, x, y} end}
    host = assert(loadfile(root..'stats_host.lua'))().new(overlay, {}, api)
    tools = assert(loadfile(root..'small_addons.lua'))()
    function configure(line)
        local kind, opts = tools:configure_stat_overlay(line)
        assert(kind=='loot'); host:configure(kind, opts)
    end
    function step(seconds) for _=1, math.floor(seconds*10+.5) do now=now+.1; host:frame(false, true) end end
    function press(x, y) return host:mouse(1, x, y, false) end
    function release(x, y) return host:mouse(2, x, y, false) end
    function click(x, y) local a=press(x, y); local b=release(x, y); return a and b end
    function card(i) return host.loot.cards[i] end
    function middle(i) local c=card(i); return c.x+60, c.top+10 end
    function pass_spot(i) local p=card(i).pass; return p.x+5, p.y+5 end
"""


def found(item, slot=0, count=1, old=0):
    return struct.pack("<4sIIIHHBBBBI", b"\xd2\0\0\0", 1, 5, count, item, 0, slot, old, 0, 0, 0).ljust(0x3C, b"\0")


def lot(slot, *, drop=0, winner=0, high=0, lotter=0, value=0, name=b""):
    return struct.pack("<4sIIHHHHBB16s16s6s", b"\xd3\0\0\0", winner, lotter, 0, high, 0, value, slot, drop,
                       name, b"", b"")


def gil(amount, target=ME):
    return struct.pack("<4sIIIIHHHH", b"\x29\0\0\0", 5, target, amount, 0, 0, 0, 565, 0)


@pytest.fixture
def game():
    lua = pytest.importorskip("lupa.lua51").LuaRuntime(encoding="latin-1")
    lua.globals().root = ROOT.as_posix() + "/"
    lua.execute(SETUP)

    def send(id, data):
        lua.globals().packet = data
        lua.execute(f"host:incoming({id}, packet, false)")

    def drop(item, slot=0, **kw):
        lua.execute(f"treasure[{slot}]={{item_id={item}}}")
        send(0x0D2, found(item, slot, **kw))

    def configure(**settings):
        lua.globals().line = loot_popups.wire_line({"loot_popups": True, **settings}, overlay_look.themes())
        lua.execute("configure(line)")

    configure()
    return SimpleNamespace(run=lua.execute, ev=lua.eval, send=send, drop=drop, configure=configure)


def test_a_click_lots_once_and_the_pass_button_passes(game):
    game.drop(501)
    game.drop(500, 3)
    game.run("""
        step(1)
        assert(#host.loot.cards==2 and #asked==0)
        assert(click(middle(1))); assert(asked[1]=='lot 0')
        assert(click(middle(1))); assert(#asked==1)          -- waiting for the game's answer
        assert(click(pass_spot(2))); assert(asked[2]=='pass 3' and #asked==2)
    """)
    game.send(0x0D3, lot(0, lotter=ME, value=612, high=800))
    game.send(0x0D3, lot(3, lotter=ME, value=0xFFFF))
    game.run("""
        assert(card(1).title=='Your lot 612, high 800' and card(2).kind=='gone')
        step(2); assert(#host.loot.cards==1)
        assert(click(middle(1))); assert(#asked==2)          -- no second lot
        assert(click(pass_spot(1))); assert(asked[3]=='pass 0')   -- the game lets you pass after lotting
    """)


def test_nothing_is_lotted_without_a_clean_click(game):
    game.drop(501)
    game.drop(501, 1)
    game.run("""
        step(.1); local x, y = middle(1)
        assert(click(x, y)); assert(#asked==0)               -- it only just appeared under the pointer
        step(1)
        assert(host:mouse(1, x, y, true)==nil)               -- another addon had the click
        assert(not release(x, y))
        press(x, y); assert(release(middle(2))); assert(#asked==0)
        press(x, y); assert(host:mouse(0, x-50, y+30, false)); step(.1); assert(release(x-50, y+30))
        assert(#asked==0 and saved[1]=='loot' and saved[2]=='Example')
        treasure[0]={item_id=500}                            -- the slot now holds something else
        step(1); assert(click(middle(1))); assert(#asked==0 and card(1).kind=='gone')
    """)


def test_a_rare_item_you_own_is_not_lotted(game):
    game.drop(500)
    game.run("""
        bags.inventory[1]={id=500}
        step(1); click(middle(1)); assert(#asked==0 and card(1).title:find('Rare'))
        click(pass_spot(1)); assert(asked[1]=='pass 0')
    """)


def test_results_and_filters(game):
    game.drop(501, count=2)
    game.drop(500, 1)
    game.send(0x0D3, lot(0, drop=1, winner=ME))
    game.send(0x0D3, lot(1, drop=1, winner=OTHER, name=b"Someone"))
    game.run("""
        assert(card(1).kind=='got' and card(1).name=='Test Hide x2')
        assert(card(2).kind=='gone' and card(2).title=='Someone got it')
        step(5); assert(#host.loot.cards==0 and not host.loot.visible)
    """)
    game.drop(501, 2, old=1)
    assert game.ev("#host.loot.cards") == 0
    game.send(0x0D3, lot(2, drop=1, winner=ME))   # won after its pop-up was gone
    assert game.ev("card(1).name") == "Test Hide"
    game.configure(loot_crystals=False)
    game.drop(4103, 4)
    game.send(0x0D3, lot(4, drop=1, winner=ME))
    assert game.ev("#host.loot.cards") == 1


def test_the_high_lotter_and_the_winner_are_named(game):
    game.drop(501)
    game.send(0x0D3, lot(0, lotter=OTHER, value=700, high=700, name=b"Someone"))
    assert game.ev("card(1).title") == "Click to lot, 700 by Someone"
    game.send(0x0D3, lot(0, lotter=ME, value=612, high=700, name=b"Someone"))
    assert game.ev("card(1).title") == "You 612, 700 by Someone"
    game.run("step(20); assert(#host.loot.cards==0)")
    game.send(0x0D3, lot(0, lotter=OTHER, value=900, high=900, name=b"Another"))
    game.run("lots[0]=612; host:command('loot','show')")
    assert game.ev("card(1).title") == "You 612, 900 by Another"
    game.run("step(20); assert(#host.loot.cards==0)")
    game.send(0x0D3, lot(0, drop=1, winner=OTHER, name=b"Another"))   # won after its pop-up was gone
    assert game.ev("card(1).title") == "Another got it" and game.ev("card(1).name") == "Test Hide"
    assert game.ev("card(1).kind") == "gone" and game.ev("#asked") == 0
    game.configure(loot_pool=False)
    game.drop(501, 2)
    game.send(0x0D3, lot(2, drop=1, winner=OTHER, name=b"Another"))
    assert game.ev("#host.loot.cards") == 0


def test_gil_shows_once_with_your_own_share(game):
    game.send(0x0D2, found(65535, count=6000))
    game.send(0x029, gil(1000))
    game.send(0x029, gil(999, OTHER))
    assert game.ev("#host.loot.cards") == 1
    assert game.ev("card(1).name") == "1,000 gil"
    game.run("step(4)")
    game.send(0x029, gil(1258))
    game.send(0x0D2, found(65535, count=1258))
    assert game.ev("#host.loot.cards") == 1
    assert game.ev("card(1).name") == "1,258 gil"


def test_time_waits_in_menus_and_under_the_pointer_and_the_pool_can_come_back(game):
    game.drop(501)
    game.run("""
        step(1); menu=true; step(30); assert(#host.loot.cards==1 and not host.loot.visible)
        menu=false; step(1); local x, y = middle(1)
        host:mouse(0, x, y, false); step(30); assert(#host.loot.cards==1)
        host:mouse(0, 5, 5, false); step(16); assert(#host.loot.cards==0)
        lots[0]=321
        assert(host:command('loot','show')==true and card(1).title=='Your lot: 321')
        treasure={}; host:reset_context(false); assert(#host.loot.cards==0)
        assert(host:command('loot','show')=='empty')
        host:command('loot','off'); assert(host.loot==nil and host:command('loot','show')=='off')
    """)


def test_pop_ups_can_stay_up_in_menus(game):
    game.drop(501)
    game.run("""
        step(1); host:configure('menus', {stats=false, bags=false, loot=false})
        menu=true; step(1); assert(host.loot.visible)
        host:configure('menus', {stats=false, bags=false, loot=true})
        step(1); assert(not host.loot.visible)
    """)


def test_item_icon_matches_the_app(tmp_path):
    lua = pytest.importorskip("lupa.lua51").LuaRuntime(encoding="latin-1")
    turn = bytes(((b >> 3) | (b << 5)) & 0xFF for b in range(256))
    item, plain = 0x1007, bytearray(0x1400)
    plain[:2] = item.to_bytes(2, "little")
    for i in range(256):
        plain[0x2BD + i * 4:0x2C1 + i * 4] = bytes((i, 255 - i, i // 2, i // 2))
    plain[0x6BD:0xABD] = bytes(i % 256 for i in range(1024))
    record = bytes(plain).translate(turn)
    path = tmp_path / "ROM" / "118" / "107.DAT"
    path.parent.mkdir(parents=True)
    path.write_bytes(bytes(0x1400 * 7) + record)
    icons = lua.execute((ROOT / "item_icons.lua").read_text(encoding="utf-8"))
    assert icons.bitmap(record.decode("latin-1"), item).encode("latin-1") == item_icon_dat._read_icon(tmp_path, item)
    assert icons.bitmap(record.decode("latin-1"), item + 1) is None


def test_wire_goes_only_to_an_addon_that_knows_it_and_follows_the_character_switch():
    sent = []
    app = SimpleNamespace(_stats_lines=stats_overlay.wire_lines({}, {}), _bag_line=bag_overlay.wire_line({}, {}),
                          _loot_line=loot_popups.wire_line({}, {}),
                          _addon_settings={"addon_characters": {"loot_popups": {"example": True}}},
                          _send_port=lambda message, port: sent.append(message))
    session = SimpleNamespace(state={"main_job": "NIN", "stats_overlays_protocol": 1}, key=("example",),
                              session_id="session", _session_challenge="challenge", port=5018)
    GameBridge._send_stats_overlays(app, session)
    assert len(sent) == 2
    session.state["loot_popups_protocol"] = 1
    GameBridge._send_stats_overlays(app, session)
    assert sent[-1].startswith("STAT_OVERLAYS|session|challenge|loot,1,1,1,1,1,15,global,Segoe UI,85,0")


def test_menu_line_goes_only_to_an_addon_that_knows_it():
    sent = []
    app = SimpleNamespace(_stats_lines=stats_overlay.wire_lines({}, {}), _bag_line=bag_overlay.wire_line({}, {}),
                          _menus_line=overlay_look.menus_wire_line({"bag_hide_in_menus": True, "loot_hide_in_menus": "x"}),
                          _addon_settings=None, _send_port=lambda message, port: sent.append(message))
    session = SimpleNamespace(state={"main_job": "NIN", "stats_overlays_protocol": 1}, key=("example",),
                              session_id="session", _session_challenge="challenge", port=5018)
    GameBridge._send_stats_overlays(app, session)
    assert len(sent) == 2
    session.state["overlay_menus_protocol"] = 1
    GameBridge._send_stats_overlays(app, session)
    assert sent[-1] == "STAT_OVERLAYS|session|challenge|menus,0,1,1"
    assert overlay_look.menus_wire_line({}) == "menus,0,0,1"
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    tools = lua.execute((ROOT / "small_addons.lua").read_text(encoding="utf-8"))
    kind, opts = tools.configure_stat_overlay(tools, "menus,0,1,1")
    assert kind == "menus" and not opts.stats and opts.bags and opts.loot
    assert not tools.configure_stat_overlay(tools, "menus,0,1")
