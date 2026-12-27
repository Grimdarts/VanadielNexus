"""F22: each overlay's font choice reaches the game (app wire, bridge, addon pieces)."""
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject

from vanadiel_nexus.bridge.udp import GameBridge
from vanadiel_nexus.core import overlay_look

ROOT = Path(__file__).resolve().parents[1] / "vanadiel_nexus" / "resources" / "nexus_overlay"


def test_font_wire_follows_each_choice_then_the_shared_default():
    assert overlay_look.font_wire_values({}) == "|".join(["Segoe UI"] * 6)
    settings = {"overlay_font": "Georgia", "enemy_overlay_font": "Consolas", "info_font": "global",
                "player_bars_font": "Cascadia Code", "party_bars_font": "bad;font|x",
                "parser_board_font": "Cambria"}
    assert overlay_look.font_wire_values(settings) == "Consolas|Georgia|Georgia|Cascadia Code|Georgia|Cambria"
    settings["parser_board_font"] = "global"
    assert overlay_look.font_wire_values(settings) == "Consolas|Georgia|Georgia|Cascadia Code|Georgia|Georgia"


def test_bridge_sends_fonts_once_and_only_to_an_addon_that_knows_them(qtbot):
    parent = QObject()
    bridge = GameBridge(parent, listen_port=0)
    sent = []
    bridge._send_port = lambda message, port: sent.append((message, port))
    v1 = SimpleNamespace(session_id="s1", _session_challenge="c" * 32, port=6001,
                         state={"overlay_fonts_protocol": 1}, overlay_fonts_sent=None)
    v2 = SimpleNamespace(session_id="s2", _session_challenge="e" * 32, port=6003,
                         state={"overlay_fonts_protocol": 2}, overlay_fonts_sent=None)
    old = SimpleNamespace(session_id="s3", _session_challenge="d" * 32, port=6002,
                          state={"overlay_protocol": 5}, overlay_fonts_sent=None)
    bridge._sessions = {"s1": v1, "s2": v2, "s3": old}
    wire = "Georgia|Segoe UI|Segoe UI|Segoe UI|Segoe UI|Cambria"
    bridge.configure_overlay_fonts(wire)
    bridge.configure_overlay_fonts(wire)
    assert sent == [
        (f"OVERLAY_FONTS|s1|{'c' * 32}|Georgia|Segoe UI|Segoe UI|Segoe UI|Segoe UI", 6001),
        (f"OVERLAY_FONTS|s2|{'e' * 32}|Georgia|Segoe UI|Segoe UI|Segoe UI|Segoe UI|Cambria", 6003),
    ]


def test_addon_accepts_6_font_and_5_font_messages_and_refuses_bad_font(tmp_path):
    from tests.test_inventory_lua import _load_addon, decode_sent
    from vanadiel_nexus.core.setup_check import install_addon
    import json

    assert install_addon(str(tmp_path))
    home = tmp_path / "addons/VanadielNexus"
    (home / "data").mkdir()
    lua = _load_addon(5560)
    g = lua.globals()
    g.windower.addon_path = home.as_posix() + "/"
    g.theme_json = lua.table_from(json.loads((ROOT / "themes.json").read_text(encoding="utf-8")), recursive=True)
    lua.execute("""
        package.preload.json = function() return {parse=function() return theme_json end} end
        windower.ffxi.get_player = function() return {id=5, name='Smalls'} end
        windower.ffxi.get_party = function() return {} end
        windower.ffxi.get_abilities = function() return {} end
        windower.send_ipc_message = function() end
        windower.ffxi.get_mob_by_target = function() end
        windower.add_to_chat = function(_, text) error(text) end
        windower.send_command = function() end
        local orig_load = loadfile
        loadfile = function(path)
            if path:find('overlays.lua', 1, true) then
                return function()
                    local Overlay = orig_load(path)()
                    local orig_new = Overlay.new
                    Overlay.new = function(...)
                        captured_overlay = orig_new(...)
                        return captured_overlay
                    end
                    return Overlay
                end
            end
            return orig_load(path)
        end
    """)
    lua.execute((home / "VanadielNexus.lua").read_text(encoding="utf-8"))
    lua.execute("events['load']()")
    packets, _ = decode_sent(lua)
    session, nonce = packets[0]["session_id"], "f" * 32
    g.queued = f"SCAN|{nonce}|{session}"
    lua.execute("""
        sent={}; t=100; os.clock=function() return t end; events['prerender']()
        if sent[1]:find('HEARTBEAT', 1, true) then table.remove(sent, 1) end
    """)
    _, state = decode_sent(lua)
    assert state["overlay_fonts_protocol"] == 2

    def send_fonts(payload):
        g.queued = f"OVERLAY_FONTS|{session}|{nonce}|{payload}"
        lua.execute("t=t+1; events['prerender']()")

    # 6-font message accepted (including parser board font)
    send_fonts("Georgia|Consolas|Calibri|Cascadia Code|Trebuchet MS|Cambria")
    assert lua.eval("captured_overlay:font_override('target')") == "Georgia"
    assert lua.eval("captured_overlay:font_override('parser')") == "Cambria"

    # Bad 6th font refused; previous fonts stay intact
    send_fonts("Georgia|Consolas|Calibri|Cascadia Code|Trebuchet MS|bad;font")
    assert lua.eval("captured_overlay:font_override('parser')") == "Cambria"

    # Segoe UI leaves a look's own font alone (nil override)
    send_fonts("Segoe UI|Segoe UI|Segoe UI|Segoe UI|Segoe UI|Segoe UI")
    assert lua.eval("captured_overlay:font_override('parser')") is None
    assert lua.eval("captured_overlay:font_override('target')") is None

    # 5-font message (protocol 1 app) is still accepted
    send_fonts("Georgia|Consolas|Calibri|Cascadia Code|Trebuchet MS")
    assert lua.eval("captured_overlay:font_override('target')") == "Georgia"
    assert lua.eval("captured_overlay:font_override('parser')") is None


def test_pieces_draw_text_in_the_chosen_font_and_back():
    lupa = pytest.importorskip("lupa.lua51")
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.globals().root = ROOT.as_posix() + "/"
    lua.execute("""
        Pieces = assert(loadfile(root .. 'pieces.lua'))()
        txts = {}
        local function make()
            local obj = {fonts = {}}
            setmetatable(obj, {__index = function(self, k)
                if k == 'font' then return function(_, f) self.fonts[#self.fonts + 1] = f end end
                if k == 'extents' then return function() return 40, 14 end end
                return function() end
            end})
            txts[#txts + 1] = obj
            return obj
        end
        screen = Pieces.new(root, {new = function() return setmetatable({}, {__index = function()
            return function() end end}) end}, {new = make})
        theme = {outline = {0, 0, 0}, text = {255, 255, 255}, alpha = 255}
        function draw(style)
            screen:begin(theme, 1, 0)
            screen:text(0, 0, 'Apex Bat', 11, theme.text, true, nil, nil, nil, style)
            screen:finish()
            local fonts = txts[1].fonts
            return fonts[#fonts]
        end
    """)
    assert lua.eval("draw(nil)") is None            # default font: nothing to change
    lua.execute("screen.font_override = 'Georgia'")
    assert lua.eval("draw(nil)") == "Georgia"
    assert lua.eval("draw({font = 'Arial'})") == "Georgia"   # the owner's choice beats a look's own font
    lua.execute("screen.font_override = nil")
    assert lua.eval("draw({font = 'Arial'})") == "Arial"
