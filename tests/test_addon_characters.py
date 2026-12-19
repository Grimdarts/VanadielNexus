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
    for name in ("gearinfo", "treasury"):
        addon = home.parent / name
        addon.mkdir()
        (addon / f"{name}.lua").write_text("-- installed", encoding="utf-8")
    parent = QObject()
    parent.settings = Settings(str(tmp_path))
    for name, on in (("GearInfo", True), ("parse", False), ("Treasury", True),
                     ("missing", True), ("absent", False), ("info_line", False)):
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

    def login(lua, port, event="load"):
        lua.execute(f"events.{event}()")
        for packet in lua.globals().sent.values():
            bridge._handle_payload(json.loads(packet))
        lua.execute("sent={}")
        assert any(message.startswith("SCAN|") for message in deliver(lua, port))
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
        sent_at_login = login(tiny, 50124)
        assert tiny.eval("windower.addon_loaded == nil")
        assert sorted(tiny.globals().commands.values()) == [
            "lua load gearinfo", "lua load treasury", "lua unload absent", "lua unload parse",
        ]
        assert tiny.eval("loaded.gearinfo and loaded.treasury and not loaded.parse and not loaded.absent")
        assert tiny.eval("count_visible()") == 0
        assert (data / "small-addons.txt").read_text().strip() == tools

        assert bridge.set_active(bridge.find_session("Tiny").session_id)
        deliver(tiny, 50124)
        assert tiny.eval("#commands") == 4
        choices = next(message for message in sent_at_login if message.startswith("ADDON_CHARACTERS|"))
        run_prerender(tiny, choices)
        assert tiny.eval("#commands") == 4
        assert tiny.eval("count_visible()") == 0
        assert bridge.set_active(bridge.find_session("Smalls").session_id)

        addon_characters.set_enabled(parent.settings, "info_line", "Tiny", True)
        addon_characters.set_enabled(parent.settings, "GearInfo", "Tiny", False)
        qtbot.waitUntil(lambda: bool(sent))
        assert {target for _, target in sent} == {50124}
        deliver(tiny, 50124)
        assert tiny.eval("commands[5]") == "lua unload gearinfo"
        assert tiny.eval("count_visible()") > 0

        # F15: an app-sent unload updates the memory, so unticking the box after it sends nothing twice.
        run_prerender(tiny, "ADDON|unload|Treasury")
        assert tiny.eval("commands[6]") == "lua unload Treasury"
        addon_characters.set_enabled(parent.settings, "Treasury", "Tiny", False)
        qtbot.waitUntil(lambda: bool(sent))
        deliver(tiny, 50124)
        assert tiny.eval("#commands") == 6
        addon_characters.set_enabled(parent.settings, "Treasury", "Tiny", True)
        qtbot.waitUntil(lambda: bool(sent))
        deliver(tiny, 50124)
        assert tiny.eval("commands[7]") == "lua load treasury"

        addon_characters.set_enabled(parent.settings, "info_line", "Tiny", False)
        qtbot.waitUntil(lambda: bool(sent))
        deliver(tiny, 50124)
        assert tiny.eval("count_visible()") == 0
        assert smalls.eval("count_visible()") > 0
        assert (data / "small-addons.txt").read_text().strip() == tools

        # The same Lua addon stays loaded while Windower logs out and logs back in.
        tiny.execute("events.logout()")
        for packet in tiny.globals().sent.values():
            bridge._handle_payload(json.loads(packet))
        sent.clear()
        tiny.execute("sent={}; commands={}")
        assert any(message.startswith("ADDON_CHARACTERS|") for message in login(tiny, 50124, "login"))
        assert sorted(tiny.globals().commands.values()) == [
            "lua load treasury", "lua unload absent", "lua unload gearinfo", "lua unload parse",
        ]
        assert tiny.eval("count_visible()") == 0
        assert bridge.state["player_name"] == "Smalls"
    finally:
        dispose_qobject(parent)


def test_addons_page_store_maps_page_names_to_saved_choices(tmp_path):
    settings = Settings(tmp_path)
    store = addon_characters.Store(settings)
    store.set_enabled("windower.gearinfo", "Tiny", False)
    store.set_enabled("nexus.in_game_tools", "Tiny", False)
    assert addon_characters.enabled(settings, "GearInfo", "TINY") is False
    for name in ("azure_by_job", "accept_invites", "find_in_chat"):
        assert addon_characters.enabled(settings, name, "Tiny") is False
    assert store.enabled("nexus.in_game_tools", "tiny") is False
    assert store.enabled("nexus.enemy_target_bar", "Tiny") is True
    assert store.characters_for("windower.gearinfo") == ["Tiny"]


def test_a_windower_addon_that_does_not_start_with_the_game_defaults_off(tmp_path):
    """F20: with no saved choice, the box shows the addon's startup state."""
    settings = Settings(str(tmp_path))
    store = addon_characters.Store(settings)
    assert not store.enabled("windower.homepoints", "Tiny", False)
    assert store.enabled("windower.homepoints", "Tiny", True)
    store.set_enabled("windower.homepoints", "Tiny", True)
    assert store.enabled("windower.homepoints", "Tiny", False)
    assert not store.enabled("windower.homepoints", "Smalls", False)
