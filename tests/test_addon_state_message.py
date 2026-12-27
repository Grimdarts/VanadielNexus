"""Event-driven ADDON_STATE UDP message (addon 1.20.10 + GameBridge) and backward compatibility."""
import json
import time

from PySide6.QtCore import QObject

from tests.conftest import dispose_qobject
from tests.test_addon_characters import make_client
from tests.test_layout_lua import run_prerender
from vanadiel_nexus.bridge.udp import GameBridge
from vanadiel_nexus.core import addon_characters
from vanadiel_nexus.core.settings import Settings
from vanadiel_nexus.core.setup_check import install_addon
from vanadiel_nexus.ui.addon_details_panel import table_chips


def test_lua_emits_addon_state_on_changes_only_and_updates_bridge(qtbot, tmp_path):
    """Addon 1.20.10 sends ADDON_STATE when addon_commands changes (event-driven, no polling)."""
    assert install_addon(str(tmp_path))
    home = tmp_path / "addons/VanadielNexus"
    (home / "data").mkdir(parents=True, exist_ok=True)
    for name in ("gearinfo", "fastfollow"):
        folder = home.parent / name
        folder.mkdir(exist_ok=True)
        (folder / f"{name}.lua").write_text("-- installed\n", encoding="utf-8")

    parent = QObject()
    parent.settings = Settings(str(tmp_path))
    addon_characters.set_enabled(parent.settings, "GearInfo", "Tiny", True)
    addon_characters.set_enabled(parent.settings, "parse", "Tiny", False)

    bridge = GameBridge(parent, listen_port=0)
    sent_to_lua = []
    bridge._send_port = lambda message, port: sent_to_lua.append((message, port))
    state_events = []
    bridge.addon_state_changed.connect(lambda: state_events.append(True))

    def pump_lua_to_bridge(lua):
        packets = [json.loads(p) for p in lua.globals().sent.values()]
        lua.execute("sent={}")
        for pkt in packets:
            bridge._handle_payload(pkt)
        return packets

    def deliver(lua, port):
        messages = [msg for msg, target in sent_to_lua if target == port]
        sent_to_lua.clear()
        for msg in messages:
            lua.execute("now=now+1")
            run_prerender(lua, msg)
        return pump_lua_to_bridge(lua)

    try:
        tiny = make_client(home, "Tiny", 50210)
        tiny.execute("events.load()")
        pump_lua_to_bridge(tiny)
        # Complete challenge handshake
        deliver(tiny, 50210)
        # Bridge now sends ADDON_CHARACTERS; deliver it to Lua
        packets = deliver(tiny, 50210)
        addon_state_packets = [p for p in packets if p.get("type") == "ADDON_STATE"]
        assert len(addon_state_packets) == 1
        assert addon_state_packets[0]["addons"] == {"gearinfo": True, "parse": False}
        assert len(state_events) == 1

        info = bridge.addon_session_info()
        assert len(info) == 1
        assert info[0]["character"] == "Tiny"
        assert info[0]["addon_state"]["gearinfo"][0] is True
        assert info[0]["addon_state"]["parse"][0] is False
        gi_ts = info[0]["addon_state"]["gearinfo"][1]

        # Re-sending identical ADDON_CHARACTERS (or running prerender ticks) emits NO ADDON_STATE.
        session = bridge.find_session("Tiny")
        bridge._send_addon_characters(session, refresh=True)
        dup_packets = deliver(tiny, 50210)
        assert not any(p.get("type") == "ADDON_STATE" for p in dup_packets)
        tiny.execute("now=now+1")
        run_prerender(tiny)
        idle_packets = pump_lua_to_bridge(tiny)
        assert not any(p.get("type") == "ADDON_STATE" for p in idle_packets)

        # Direct ADDON|load (such as Re-apply boxes) sends ADDON_STATE and preserves unchanged timestamps.
        time.sleep(0.01)
        run_prerender(tiny, "ADDON|load|FastFollow")
        load_packets = pump_lua_to_bridge(tiny)
        load_states = [p for p in load_packets if p.get("type") == "ADDON_STATE"]
        assert len(load_states) == 1
        assert load_states[0]["addons"]["fastfollow"] is True
        info = bridge.addon_session_info()
        assert info[0]["addon_state"]["fastfollow"][0] is True
        assert info[0]["addon_state"]["gearinfo"][1] == gi_ts  # unchanged addon keeps its timestamp

        # Direct ADDON|unload updates fastfollow to False.
        run_prerender(tiny, "ADDON|unload|FastFollow")
        unload_packets = pump_lua_to_bridge(tiny)
        assert any(p.get("type") == "ADDON_STATE" and p["addons"]["fastfollow"] is False for p in unload_packets)
        assert bridge.addon_session_info()[0]["addon_state"]["fastfollow"][0] is False

        # Logout clears addon_commands and retires the session.
        tiny.execute("events.logout()")
        pump_lua_to_bridge(tiny)
        assert bridge.addon_session_info() == []
    finally:
        dispose_qobject(parent)


def test_bridge_backward_compatible_with_older_addon_and_rejects_bad_packets(tmp_path):
    """Older addon (no ADDON_STATE) shows ○ / — gracefully; forged/stale ADDON_STATE packets are ignored."""
    parent = QObject()
    parent.settings = Settings(str(tmp_path))
    bridge = GameBridge(parent, listen_port=0)
    sent = []
    bridge._send_port = lambda msg, port: sent.append((msg, port))
    emitted = []
    bridge.addon_state_changed.connect(lambda: emitted.append(True))

    try:
        # Connect an older addon (no addon_state_protocol, never sends ADDON_STATE)
        state = {"player_name": "Smalls", "server": 28, "main_job": "RUN", "snapshot_complete": False}
        pkt = {"type": "STATE_UPDATE", "session_id": "old-1", "listen_port": 55111,
               "challenge": "", "update_seq": 1, "state": state}
        bridge._handle_payload(pkt)
        challenge = sent[-1][0].split("|")[1]
        bridge._handle_payload({**pkt, "challenge": challenge, "update_seq": 2})

        sessions = bridge.addon_session_info()
        assert len(sessions) == 1
        assert sessions[0]["addon_state"] == {}
        # Chips with older addon: VanadielNexus is live, startup addon is ○, non-startup is —.
        assert table_chips({"name": "VanadielNexus", "kind": "addons", "autoload": True}, sessions) == [("Smalls", "live")]
        assert table_chips({"name": "FastFollow", "kind": "addons", "autoload": True}, sessions) == [("Smalls", "startup")]
        assert table_chips({"name": "Omen", "kind": "addons", "autoload": False}, sessions) == []

        # Forged challenge / wrong port / bad payload all rejected
        for bad in (
            {"type": "ADDON_STATE", "session_id": "old-1", "listen_port": 55111, "challenge": "wrong",
             "update_seq": 3, "addons": {"omen": True}},
            {"type": "ADDON_STATE", "session_id": "old-1", "listen_port": 55999, "challenge": challenge,
             "update_seq": 3, "addons": {"omen": True}},
            {"type": "ADDON_STATE", "session_id": "old-1", "listen_port": 55111, "challenge": challenge,
             "update_seq": 3, "addons": {"bad name!": True}},
            {"type": "ADDON_STATE", "session_id": "old-1", "listen_port": 55111, "challenge": challenge,
             "update_seq": 3, "addons": {"omen": "yes"}},
        ):
            bridge._handle_payload(bad)
        assert emitted == []
        assert bridge.addon_session_info()[0]["addon_state"] == {}

        # Valid ADDON_STATE accepted, stale update_seq ignored
        bridge._handle_payload({
            "type": "ADDON_STATE", "session_id": "old-1", "listen_port": 55111,
            "challenge": challenge, "update_seq": 5, "addons": {"omen": True},
        })
        assert len(emitted) == 1
        assert bridge.addon_session_info()[0]["addon_state"]["omen"][0] is True

        bridge._handle_payload({
            "type": "ADDON_STATE", "session_id": "old-1", "listen_port": 55111,
            "challenge": challenge, "update_seq": 4, "addons": {"omen": False},
        })
        assert len(emitted) == 1
        assert bridge.addon_session_info()[0]["addon_state"]["omen"][0] is True
    finally:
        dispose_qobject(parent)
