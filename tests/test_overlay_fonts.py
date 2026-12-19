"""F22: each overlay's font choice reaches the game (app wire, bridge, addon pieces)."""
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject

from vanadiel_nexus.bridge.udp import GameBridge
from vanadiel_nexus.core import overlay_look

ROOT = Path(__file__).resolve().parents[1] / "vanadiel_nexus" / "resources" / "nexus_overlay"


def test_font_wire_follows_each_choice_then_the_shared_default():
    assert overlay_look.font_wire_values({}) == "|".join(["Segoe UI"] * 5)
    settings = {"overlay_font": "Georgia", "enemy_overlay_font": "Consolas", "info_font": "global",
                "player_bars_font": "Cascadia Code", "party_bars_font": "bad;font|x"}
    assert overlay_look.font_wire_values(settings) == "Consolas|Georgia|Georgia|Cascadia Code|Georgia"


def test_bridge_sends_fonts_once_and_only_to_an_addon_that_knows_them(qtbot):
    parent = QObject()
    bridge = GameBridge(parent, listen_port=0)
    sent = []
    bridge._send_port = lambda message, port: sent.append((message, port))
    new = SimpleNamespace(session_id="s1", _session_challenge="c" * 32, port=6001,
                          state={"overlay_fonts_protocol": 1}, overlay_fonts_sent=None)
    old = SimpleNamespace(session_id="s2", _session_challenge="d" * 32, port=6002,
                          state={"overlay_protocol": 5}, overlay_fonts_sent=None)
    bridge._sessions = {"s1": new, "s2": old}
    bridge.configure_overlay_fonts("Georgia|Segoe UI|Segoe UI|Segoe UI|Segoe UI")
    bridge.configure_overlay_fonts("Georgia|Segoe UI|Segoe UI|Segoe UI|Segoe UI")
    assert sent == [(f"OVERLAY_FONTS|s1|{'c' * 32}|Georgia|Segoe UI|Segoe UI|Segoe UI|Segoe UI", 6001)]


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
