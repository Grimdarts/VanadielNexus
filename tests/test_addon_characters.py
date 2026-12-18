"""Exercise saved choices through the bridge and two isolated Windower Lua sessions."""
import json

from PySide6.QtCore import QObject

from tests.conftest import dispose_qobject
from tests.test_burst_look import prepare
from tests.test_inventory_lua import _load_addon
from tests.test_layout_lua import run_prerender
from tests.test_skillchain_overlay_lua import GAME
from tests.test_target_overlay_lua import WORLD
from vanadiel_nexus.bridge.udp import GameBridge
from vanadiel_nexus.core import addon_characters, overlay_look, small_addons
from vanadiel_nexus.core.settings import Settings
from vanadiel_nexus.core.setup_check import install_addon


def test_choices_are_case_insensitive_and_persisted(tmp_path):
    settings = Settings(str(tmp_path))
    assert addon_characters.enabled(settings, "GearInfo", "Tiny")
    assert addon_characters.characters_for(settings, "GearInfo") == {}
    addon_characters.set_enabled(settings, "GearInfo", "Tiny", False)
    addon_characters.set_enabled(settings, "gearinfo", "Smalls", True)
    settings = Settings(str(tmp_path))
    saved = addon_characters.characters_for(settings, "GEARINFO")
    assert saved == {"tiny": False, "smalls": True}
    saved["tiny"] = True
    assert not addon_characters.enabled(settings, "gearinfo", "TINY")
    assert addon_characters.enabled(settings, "gearinfo", "Unseen")
    addon_characters.set_enabled(settings, "GEARINFO", "tiny", True)
    assert addon_characters.enabled(Settings(str(tmp_path)), "GearInfo", "Tiny")


def make_client(home, name, port):
    lua = _load_addon(port)
    lua.execute("original_windower=windower")
    lua.execute(WORLD + GAME)
    prepare(lua)
    lua.globals().character = name
    lua.globals().windower.addon_path = home.as_posix() + "/"
    lua.execute("""
        player.name = character
        player.main_job = 'RDM'
        game.get_items = function() return {} end
        game.get_mob_by_target = function() end
        res.items, res.zones = {}, {}
        package.loaded.resources = res
        package.loaded.socket.gettime = function() return now end

        loaded, commands = {parse=true, treasury=true}, {}
        windower.addon_loaded = function(addon) return loaded[addon] == true end
        windower.file_exists = function(path)
            local file = io.open(path, 'r')
            if file then file:close(); return true end
            return false
        end
        windower.send_command = function(command)
            local verb, addon = command:match('^lua (%a+) ([%w_]+)$')
            if not verb then return end
            commands[#commands + 1] = command
            loaded[addon] = verb == 'load'
        end

        for key, value in pairs(windower) do original_windower[key] = value end
        windower = original_windower
    """)
    lua.execute((home / "VanadielNexus.lua").read_text(encoding="utf-8"))
    return lua


def test_login_and_live_changes_apply_only_to_the_target_character(qtbot, tmp_path):
    assert install_addon(str(tmp_path))
    home = tmp_path / "addons/VanadielNexus"
    data = home / "data"
    data.mkdir()
    addon = home.parent / "gearinfo"
    addon.mkdir()
    (addon / "gearinfo.lua").write_text("-- installed", encoding="utf-8")
    parent = QObject()
    parent.settings = Settings(str(tmp_path))
    for name, on in (("GearInfo", True), ("parse", False), ("Treasury", True),
                     ("missing", True), ("info_line", False)):
        addon_characters.set_enabled(parent.settings, name, "Tiny", on)
    bridge = GameBridge(parent, listen_port=0)
    sent = []
    bridge._send_port = lambda message, port: sent.append((message, port))
    tools = small_addons.wire_values({"info_line": True, "info_zone_time": True}, overlay_look.themes())
    bridge.configure_small_addons(tools)

    def deliver(lua, port):
        messages = [message for message, target in sent if target == port]
        sent.clear()
        for message in messages:
            lua.execute("now=now+1")
            run_prerender(lua, message)
        lua.execute("now=now+1")
        run_prerender(lua)
        return messages

    def login(lua, port):
        lua.execute("events.load()")
        for packet in lua.globals().sent.values():
            bridge._handle_payload(json.loads(packet))
        lua.execute("sent={}")
        assert deliver(lua, port)[0].startswith("SCAN|")
        for packet in lua.globals().sent.values():
            bridge._handle_payload(json.loads(packet))
        lua.execute("sent={}")
        return deliver(lua, port)

    try:
        smalls = make_client(home, "Smalls", 50123)
        assert not any(message.startswith("ADDON_CHARACTERS|") for message in login(smalls, 50123))
        assert smalls.eval("#commands") == 0
        assert smalls.eval("count_visible()") > 0

        tiny = make_client(home, "Tiny", 50124)
        assert any(message.startswith("ADDON_CHARACTERS|") for message in login(tiny, 50124))
        assert sorted(tiny.globals().commands.values()) == ["lua load gearinfo", "lua unload parse"]
        assert tiny.eval("count_visible()") == 0
        assert (data / "small-addons.txt").read_text().strip() == tools

        assert bridge.set_active(bridge.find_session("Tiny").session_id)
        deliver(tiny, 50124)
        assert tiny.eval("#commands") == 2
        assert tiny.eval("count_visible()") == 0
        assert bridge.set_active(bridge.find_session("Smalls").session_id)

        addon_characters.set_enabled(parent.settings, "info_line", "Tiny", True)
        addon_characters.set_enabled(parent.settings, "GearInfo", "Tiny", False)
        qtbot.waitUntil(lambda: bool(sent))
        assert {target for _, target in sent} == {50124}
        deliver(tiny, 50124)
        assert tiny.eval("commands[3]") == "lua unload gearinfo"
        assert tiny.eval("count_visible()") > 0

        addon_characters.set_enabled(parent.settings, "info_line", "Tiny", False)
        qtbot.waitUntil(lambda: bool(sent))
        deliver(tiny, 50124)
        assert tiny.eval("count_visible()") == 0
        assert smalls.eval("count_visible()") > 0
        assert (data / "small-addons.txt").read_text().strip() == tools

        # A fresh login reads the same shared overlay look and receives Tiny's saved choice again.
        relog = make_client(home, "Tiny", 50125)
        assert any(message.startswith("ADDON_CHARACTERS|") for message in login(relog, 50125))
        assert list(relog.globals().commands.values()) == ["lua unload parse"]
        assert relog.eval("count_visible()") == 0
        assert bridge.state["player_name"] == "Smalls"
    finally:
        dispose_qobject(parent)
