from types import SimpleNamespace

import pytest

from vanadiel_nexus.bridge.udp import GameBridge
from vanadiel_nexus.core import small_addons


@pytest.mark.parametrize(("saved", "layout", "snap", "legacy"), [
    ({}, "stacked", True, "game"),
    ({"party_bars_look": "game"}, "numbers", False, "game"),
    ({"party_bars_look": "stacked"}, "wide", False, "stacked"),
    ({"party_bars_look": "deck"}, "stacked", False, "deck"),
    ({"party_bars_look": "deck", "party_bars_layout": "wide"}, "wide", True, "game"),
    ({"party_bars_layout": "wide", "party_bars_style": "nobox"}, "wide", False, "stacked"),
])
def test_effective_settings_and_legacy_message(saved, layout, snap, legacy):
    before = saved.copy()
    assert small_addons.party_bars_settings(saved) == {
        "layout": layout, "style": saved.get("party_bars_style", "glass"),
        "snap": snap, "casting": False, "chat2": True,
        "tp_symbol": "bar" if saved.get("party_bars_style") == "nobox" else "hex",
    }
    assert f"|party,0,{legacy},global|" in small_addons.wire_values(saved, {})
    assert saved == before


def test_party_bars_message_is_capability_gated_and_refreshable():
    sent = []
    bridge = SimpleNamespace(
        _addon_settings={"party_bars_layout": "wide", "party_bars_casting": True,
                         "party_bars_chat2": False},
        _send_port=lambda message, port: sent.append((message, port)),
    )
    addon = SimpleNamespace(state={}, session_id="session", _session_challenge="challenge", port=5018)
    GameBridge._send_party_bars(bridge, addon)
    assert sent == []
    addon.state["party_bars_protocol"] = 1
    GameBridge._send_party_bars(bridge, addon)
    GameBridge._send_party_bars(bridge, addon)
    assert sent == [("PARTY_BARS|session|challenge|wide|glass|1|1|0|hex", 5018)]
    GameBridge._send_party_bars(bridge, addon, refresh=True)
    assert sent == sent[:1] * 2
    bridge._addon_settings["party_bars_tp_symbol"] = "rune"
    GameBridge._send_party_bars(bridge, addon)
    assert sent[-1][0].endswith("|rune")


@pytest.mark.parametrize(("style", "default"), [
    ("glass", "hex"), ("match", "bar"), ("crystal", "diamond"), ("brass", "gear"),
    ("rune", "rune"), ("tactician", "chevron"), ("nobox", "bar"),
])
def test_every_symbol_can_override_each_style(style, default):
    settings = {"party_bars_style": style}
    assert small_addons.party_bars_settings(settings)["tp_symbol"] == default
    for symbol in ("hex", "diamond", "gear", "chevron", "rune", "bar"):
        settings["party_bars_tp_symbol"] = symbol
        assert small_addons.party_bars_settings(settings)["tp_symbol"] == symbol
