"""Combat parser exports and the real Lua-to-app multibox path."""
import csv
import io
import json

from PySide6.QtCore import QObject

from tests.conftest import register_for_disposal
from tests.test_inventory_lua import _load_addon
from tests.test_layout_lua import LIBS
from vanadiel_nexus.bridge.udp import GameBridge
from vanadiel_nexus.core import parser_exports, small_addons
from vanadiel_nexus.core.parser_store import ParserStore
from vanadiel_nexus.core.settings import Settings
from vanadiel_nexus.core.setup_check import install_addon


def test_exports_and_sample_intervals():
    row = dict(id=10, name="Alice", total_damage=3600, dps=1800, hits=4, misses=1, crits=2,
               damage=dict.fromkeys(("melee", "ranged", "weapon_skills", "spells", "abilities",
                                     "skillchains", "magic_bursts"), 0))
    row["damage"]["melee"] = 3600
    snapshot = dict(version=1, run_id=0, mode="running", active_seconds=2, players=[row])
    assert "Alice: 3,600 damage | 1,800.0 DPS" in parser_exports.discord_text(snapshot)
    assert parser_exports.ffxi_chat_line(snapshot) == "Nexus parse | 3.6k damage | 1,800/s | 00:02 | Top: Alice"
    assert len(parser_exports.ffxi_chat_line(dict(snapshot, active_seconds=1e-100))) <= 120
    assert json.loads(parser_exports.json_v1(snapshot)) == snapshot
    records = list(csv.DictReader(io.StringIO(parser_exports.csv_text(snapshot))))
    assert records[0]["name"] == "Alice" and records[0]["melee"] == "3600"

    store = ParserStore(max_samples=2)
    assert store.update(snapshot)
    assert not store.update(snapshot)
    more = dict(snapshot, active_seconds=4, players=[dict(row, total_damage=4200, dps=1050)])
    assert store.update(more)
    assert store.update(dict(more, mode="auto_paused"))
    assert [point.party_dps for point in store.samples] == [1800, 300]
    assert store.samples[-1].player_dps == ((10, 300),)
    assert store.update(dict(more, active_seconds=5))
    assert [point.party_dps for point in store.samples] == [300, 0]
    assert store.update(dict(snapshot, run_id=1, active_seconds=0, players=[]))
    assert not store.samples


def test_collector_settings_actions_and_commands_over_the_real_wires(qapp, tmp_path):
    parent = register_for_disposal(QObject())
    parent.settings = Settings(tmp_path)
    bridge = GameBridge(parent, listen_port=0)
    bridge._sweep.stop()
    messages = []
    bridge._send_port = lambda message, port: messages.append((message, port))
    bridge.configure_small_addons(small_addons.wire_values({}, {}))

    assert install_addon(str(tmp_path))
    root = tmp_path / "addons/VanadielNexus"
    (root / "data").mkdir()

    def connect(port, player_name):
        lua = _load_addon(port, root.as_posix() + "/", prepare=f"test_name = '{player_name}'\n" + LUA_SETUP)
        lua.execute("events.load()")
        upstream(lua)
        settings(lua, port, "SCAN")
        upstream(lua)
        settings(lua, port, "SMALL_ADDONS")
        upstream(lua)
        return lua

    def upstream(lua):
        for data in lua.globals().sent.values():
            bridge._handle_datagram(data.encode())
        lua.execute("sent = {}")

    def settings(lua, port, command):
        message = next(value for value, target in reversed(messages)
                       if target == port and value.startswith(command + "|"))
        lua.globals().queued = message
        lua.execute("now = now + 0.5; events.prerender()")

    alice = connect(5051, "Alice")
    bob = connect(5052, "Bob")
    assert alice.eval("parser_loads") == 1 and alice.eval("get_combat().collector ~= nil")
    assert bob.eval("parser_loads") == 0 and bob.eval("get_combat().collector == nil")
    assert alice.eval("board_loads") == bob.eval("board_loads") == 0
    assert bridge.parser_character == "Alice"
    assert bridge.parser_store.latest["players"] == []
    assert bridge.set_active(bridge.sessions()[1]["session_id"])

    # Each consumer sees the same decoded action, including the parser collector.
    alice.execute("""
        local callback = events['incoming chunk']
        local overlay, parses
        for i=1,100 do
            local name,value=debug.getupvalue(callback,i)
            if name=='overlay' then overlay=value end
        end
        local target_seen, chain_seen, stats_seen = 0,0,0
        local old_target,old_chain=overlay.start_target,overlay.start_skillchain
        local old_host,old_parse=overlay.stats_host.incoming,windower.packets.parse_action
        overlay.start_target=function() end
        overlay.start_skillchain=function() end
        overlay.state={action=function() target_seen=target_seen+1 end}
        overlay.chain_state={action=function() chain_seen=chain_seen+1 end}
        overlay.settings.enabled,overlay.settings.skillchain=true,true
        overlay.stats_host.incoming=function(self,id,data,blocked,get_action)
            assert(get_action()==data); stats_seen=stats_seen+1
        end
        local party=overlay.small_addons.settings.party
        party.enabled=true
        overlay:configure_party_bars('stacked','glass','1','1','1','hex')
        parses=0
        windower.packets.parse_action=function(data) parses=parses+1; return data end
        attack(10,99,1)
        assert(parses==1 and target_seen==1 and chain_seen==1 and stats_seen==1)
        windower.packets.parse_action=old_parse
        overlay.stats_host.incoming=old_host
        overlay.start_target,overlay.start_skillchain=old_target,old_chain
        overlay.settings.enabled,overlay.settings.skillchain=false,false
        overlay.state,overlay.chain_state=nil,nil
        party.enabled=false
    """)

    parent.settings.set("parser_board_enabled", True)
    parent.settings.set("overlay_size_parser", 111)
    parent.settings.set("parser_board_size", "detailed")
    parent.settings.set("parser_board_look", "same")
    parent.settings.set("parser_board_theme", "crystal")
    parent.settings.set("parser_board_font", "Cascadia Code")
    parent.settings.set("parser_board_box", False)
    parent.settings.set("parser_board_max_rows", 12)
    parent.settings.set("player_bars_look", "ffxiv-legacy")
    parent.settings.set("player_bars_theme", "brass")
    bridge.configure_small_addons(small_addons.wire_values(parent.settings, {}))
    settings(alice, 5051, "SMALL_ADDONS")
    settings(bob, 5052, "SMALL_ADDONS")
    assert alice.eval("board_loads") == 1 and bob.eval("board_loads") == 0
    assert alice.eval("board.visible and board.width == 524")
    assert dict(alice.globals().board_opts.items()) == dict(
        size="detailed", look="same", player_look="ffxiv-legacy", theme="brass", global_theme="nexus",
        font="Cascadia Code", box=False, max_rows=12, scale=1, see_through=0, collector="Alice",
        player_id=10, draggable=True, force=True)

    # 6-font OVERLAY_FONTS updates the live parser board font and redraws it immediately.
    from vanadiel_nexus.core import overlay_look as _ol
    bridge.configure_overlay_fonts(_ol.font_wire_values({
        "enemy_overlay_font": "Consolas", "parser_board_font": "Georgia",
    }))
    settings(alice, 5051, "OVERLAY_FONTS")
    assert alice.globals().board_opts["font"] == "Georgia"
    assert alice.eval("board.view.font_override") == "Georgia"

    alice.execute("overlay:configure({'0','1','nexus','global','100','0','59','0','global','1','1'})")
    alice.execute("menu = true; events.prerender(); assert(not board.visible)")
    alice.execute("menu = false; events.prerender(); assert(board.visible)")
    alice.execute("events.keyboard(59,true,0,false); assert(not board.visible)")
    alice.execute("events.keyboard(59,false,0,false); events.keyboard(59,true,0,false); assert(board.visible)")
    alice.execute("events.keyboard(59,false,0,false)")

    alice.execute("""
        local count = board_updates
        now=now+0.2; tick(); assert(board_updates == count)
        now=now+1; tick(); assert(board_updates == count + 1)
        local last_snapshot = board_snapshot
        assert(events.mouse(1, 29, 265, 0, false))
        assert(events.mouse(0, 129, 305, 0, false))
        assert(events.mouse(2, 129, 305, 0, false))
        local x, y = board:get_position()
        assert(x == 124 and y == 300 and board_snapshot == last_snapshot)
    """)
    position = root / "data/parser-position-Alice.lua"
    assert position.read_text() == "return {x=124, y=300}\n"
    assert "parserboard" not in (root / "data/small-addons.txt").read_text()

    for command in ("cancel", "save"):
        alice.globals().queued = "LAYOUT_SHOW"
        alice.execute("now=now+0.5; events.prerender(); assert(not board.visible)")
        assert alice.eval("created[#created-3].label") == "Combat Parser"
        alice.execute(f"""
            events.keyboard(0xCD,true,0,false)
            events.keyboard(0xCD,false,0,false)
            events['addon command']('layout', '{command}')
            assert(board.visible)
        """)
    assert position.read_text() == "return {x=125, y=300}\n"

    assert bridge.parser_command("start")
    settings(alice, 5051, "PARSER_COMMAND")
    assert alice.eval("board_snapshot.mode") == "auto_paused"
    upstream(alice)
    assert bridge.parser_store.latest["mode"] == "auto_paused"
    alice.execute("""
        anchor = now
        attack(10, 99, 200); attack(12, 99, 70); attack(13, 99, 30); attack(99, 10, 20)
        now=anchor+4; tick()
    """)
    upstream(alice)
    parse = bridge.parser_store.latest
    assert parse["mode"] == "running"
    assert [(r["id"], r["total_damage"]) for r in parse["players"]] == [(10, 230), (11, 70)]
    assert parse["players"][0]["defense"]["total_damage"] == 20
    assert parse["players"][0]["abilities"]["spells"] == []
    assert bridge.parser_store.samples[-1].party_dps > 0

    alice.execute("now=anchor+14; tick()")
    upstream(alice)
    assert bridge.parser_store.latest["mode"] == "auto_paused"
    idle_elapsed = bridge.parser_store.latest["active_seconds"]
    alice.execute("now=anchor+16; tick(); assert(#sent == 0); attack(10, 99, 50); now=anchor+18; tick()")
    upstream(alice)
    assert bridge.parser_store.latest["active_seconds"] == idle_elapsed + 2

    assert bridge.parser_command("pause")
    settings(alice, 5051, "PARSER_COMMAND")
    assert alice.eval("board_snapshot.mode") == "paused"
    upstream(alice)
    alice.execute("attack(10, 99, 500); now=anchor+21; tick(); assert(#sent == 0)")
    assert bridge.parser_store.latest["mode"] == "paused"
    assert bridge.parser_store.latest["players"][0]["total_damage"] == 280

    stale = [data.encode() for data in alice.globals().sent.values()]
    alice.execute("events['addon command']('parse', 'start')")
    stale.extend(data.encode() for data in alice.globals().sent.values())
    upstream(alice)
    assert not bridge.parser_command("report", "say")
    assert bridge.parser_command("report", "l2")
    settings(alice, 5051, "PARSER_COMMAND")
    alice.execute("""
        events['addon command']('parse', 'report', 'p')
        now=now+1.5; events['addon command']('parse', 'report', 'l')
    """)
    assert [line.split(" ")[1] for line in alice.globals().reports.values()] == ["/l2", "/l"]
    assert all(len(line.split(" ", 2)[2]) <= 120 for line in alice.globals().reports.values())
    assert bob.eval("#reports") == 0

    assert bridge.parser_command("reset")
    settings(alice, 5051, "PARSER_COMMAND")
    assert alice.eval("board_snapshot.run_id") == 1 and alice.eval("#board_snapshot.players") == 2
    upstream(alice)
    assert [(r["id"], r["total_damage"]) for r in bridge.parser_store.latest["players"]] == [(10, 0), (11, 0)]
    assert not bridge.parser_store.samples

    parent.settings.set("parser_collector", " BOB ")
    bridge.configure_small_addons(small_addons.wire_values(parent.settings, {}))
    settings(alice, 5051, "SMALL_ADDONS")
    settings(bob, 5052, "SMALL_ADDONS")
    assert alice.eval("get_combat().collector == nil")
    assert bob.eval("parser_loads") == 1 and bob.eval("get_combat().collector ~= nil")
    assert alice.eval("board.view == nil") and bob.eval("board.visible")
    assert bob.eval("board:get_position()") == (24, 260)
    assert bridge.parser_character == "Bob"
    upstream(bob)
    assert bridge.parser_store.latest["mode"] == "stopped"
    parent.settings.set("parser_collector", "auto")
    bridge.configure_small_addons(small_addons.wire_values(parent.settings, {}))
    assert bridge.parser_character == "Alice"
    for packet in stale:
        bridge._handle_datagram(packet)
    assert bridge.parser_store.latest is None
    settings(alice, 5051, "SMALL_ADDONS")
    settings(bob, 5052, "SMALL_ADDONS")
    assert alice.eval("board:get_position()") == (125, 300)
    assert bob.eval("board.view == nil")
    upstream(alice)
    assert bridge.parser_store.latest["mode"] == "stopped"
    parent.settings.set("parser_collector", "Bob")
    bridge.configure_small_addons(small_addons.wire_values(parent.settings, {}))
    settings(alice, 5051, "SMALL_ADDONS")
    settings(bob, 5052, "SMALL_ADDONS")
    parent.settings.set("parser_dock", True)
    parent.settings.set("parser_dock_slide", "instant")
    bridge.configure_small_addons(small_addons.wire_values(parent.settings, {}))
    settings(bob, 5052, "SMALL_ADDONS")
    assert bob.eval("not board.visible")
    bob.execute("events['addon command']('dock', 'parser'); assert(board.visible)")
    assert (root / "data/parser-dock-Bob.txt").read_text() == "open\n"
    assert not (root / "data/parser-dock-Alice.txt").exists()
    bob.execute("""
        events['addon command']('dock', 'parser', 'close'); assert(not board.visible)
        events['unhandled command']('nexus_overlay', 'g13_rail', 'right', '520', '38')
        assert(not events.mouse(1, 1900, 525, 0, false))
        assert(events.mouse(1, 1900, 570, 0, false))
        assert(events.mouse(0, 1900, 2000, 0, false))
        assert(events.mouse(2, 1900, 2000, 0, false))
        events.prerender()
    """)
    assert (root / "data/parser-dock-Bob.txt").read_text() == "docked\nright 1030\n"
    # T9: in-game Reset button on collector board (two-step guard: click -> Sure? -> confirm resets collector)
    bob.execute("""
        events['addon command']('dock', 'parser', 'open'); assert(board.visible)
        events['addon command']('parse', 'start')
        attack(10, 99, 450); now = now + 2; tick()
        local before_run = board_snapshot.run_id
        local r = assert(board.reset_hit)
        local cx, cy = r.x + 4, r.y + 4
        -- Stray single click arms Sure? without resetting the collector
        assert(events.mouse(1, cx, cy, 0, false))
        assert(events.mouse(2, cx, cy, 0, false))
        events.prerender()
        assert(board:is_reset_armed(now) and board_snapshot.run_id == before_run)
        -- Second click within 3s confirms and runs Collector:command('reset')
        now = now + 0.5
        assert(events.mouse(1, cx, cy, 0, false))
        assert(events.mouse(2, cx, cy, 0, false))
        events.prerender()
        assert(not board:is_reset_armed(now))
        -- T8: a reset keeps the known roster on the board, every count at zero
        assert(board_snapshot.run_id == before_run + 1 and #board_snapshot.players > 0)
        for _, row in ipairs(board_snapshot.players) do assert(row.total_damage == 0) end
    """)
    # S72: the board's Pause / Start button drives the same collector commands as the app
    bob.execute("""
        local function press()
            local r = assert(board.run_hit)
            assert(events.mouse(1, r.x + 4, r.y + 4, 0, false))
            assert(events.mouse(2, r.x + 4, r.y + 4, 0, false))
            events.prerender()
        end
        assert(board.run_action == 'pause')
        press(); assert(board_snapshot.mode == 'paused' and board.run_action == 'start')
        press(); assert(board_snapshot.mode == 'auto_paused' and board.run_action == 'pause')
    """)
    bob.execute("events.logout()")
    assert bob.eval("board.view == nil")
    upstream(bob)
    assert bridge.parser_character is None and bridge.parser_store.latest is None
    assert not bridge.parser_command("start")


LUA_SETUP = LIBS + """
now, parser_loads, board_loads, board_updates, reports = 0, 0, 0, 0, {}
os.clock = function() return now end
coroutine.schedule = function(fn) tick=fn end
local function drawable(o)
    function o:size(w, h) self.w, self.h = w, h end
    function o:hide() self.visible = false end
    for _, name in ipairs{'path', 'font', 'bold', 'italic', 'stroke_width', 'stroke_color', 'stroke_alpha'} do
        o[name] = function() end
    end
    return o
end
local images, texts = require('images'), require('texts')
local new_image, new_text = images.new, texts.new
images.new = function(s) return drawable(new_image(s)) end
texts.new = function(value, s)
    local o = drawable(new_text(value, s))
    o.label, o.value = value, value
    function o:text(text) self.value = text end
    function o:extents() return #self.value * 8, 16 end
    return o
end
package.preload.json = function()
    return {parse=function()
        local theme = {alpha=255}
        for _, key in ipairs{'panel','header','edge','text','muted','outline','track'} do theme[key] = 'AABBCC' end
        return {nexus=theme}
    end}
end
local load_lua = loadfile
loadfile = function(path)
    if path:find('overlays.lua', 1, true) then
        return function()
            local Overlay = load_lua(path)()
            local new = Overlay.new
            Overlay.new = function(...)
                overlay = new(...)
                return overlay
            end
            return Overlay
        end
    end
    if path:find('parser_board.lua', 1, true) then
        board_loads = board_loads + 1
        return function()
            local Board = load_lua(path)()
            local new, update = Board.new, Board.update
            Board.new = function(config)
                board = new(config)
                return board
            end
            Board.update = function(self, snapshot, opts)
                board_updates = board_updates + 1
                board_snapshot, board_opts = snapshot, opts
                return update(self, snapshot, opts)
            end
            return Board
        end
    end
    if path:find('parser.lua', 1, true) then parser_loads = parser_loads + 1 end
    return load_lua(path)
end
windower.send_command = function(command)
    if command:match('^input /') then reports[#reports+1]=command end
end
windower.packets = {parse_action=function(data) return data end}
windower.ffxi.get_player = function() return {id=10, name=test_name, status=0} end
windower.ffxi.get_info = function() return {logged_in=true, menu_open=menu} end
local mobs = {
    [10]={id=10, name=test_name}, [11]={id=11, name='Other', pet_index=4},
    [12]={id=12, name='Pet', spawn_type=16}, [13]={id=13, name='Trust', is_npc=true},
    [99]={id=99, name='Enemy', spawn_type=16},
}
windower.ffxi.get_party = function()
    return {p0={mob=mobs[10]}, a10={mob=mobs[11]}, p1={mob=mobs[13]}}
end
windower.ffxi.get_mob_by_target = function() end
windower.ffxi.get_mob_by_index = function(index) if index==4 then return mobs[12] end end
windower.ffxi.get_mob_by_id = function(id) return mobs[id] end
function attack(actor, target, damage)
    events['incoming chunk'](0x028, {actor_id=actor, category=1,
        targets={{id=target, actions={{message=1, param=damage}}}}})
end
function get_combat()
    local callback = events['incoming chunk']
    for i=1,100 do
        local name,value = debug.getupvalue(callback,i)
        if name=='combat' then return value end
    end
end
"""
