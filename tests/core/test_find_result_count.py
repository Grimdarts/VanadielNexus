"""S51: the player picks how many //vn find matches show in chat; older addons still get at most 9 lines."""
from types import SimpleNamespace

from vanadiel_nexus.bridge.udp import GameBridge
from vanadiel_nexus.core import small_addons


def _snapshot(n):
    return {"Smalls": [{"name": f"Ore {i:02d}", "bag": "Safe", "count": 1} for i in range(n)]}


def test_count_defaults_caps_and_fits_the_addon():
    assert small_addons.find_result_count(None) == 8
    assert small_addons.find_result_count("12") == 8
    assert small_addons.find_result_count(0) == 8
    assert small_addons.find_result_count(25) == 8
    assert small_addons.find_result_count(15) == 15
    assert small_addons.find_result_count(20) == 20
    assert small_addons.find_result_count(15, addon_lines=9) == 8    # an older addon takes 9 chat lines


def test_search_lists_the_chosen_count_then_how_many_more():
    lines = small_addons.search(_snapshot(30), {}, "ore", 0, limit=15)
    assert len(lines) == 16
    assert lines[-1] == "15 more. Try a more specific name."


def test_reply_sends_up_to_21_lines_only_to_an_addon_that_takes_them():
    sent = []
    bridge = SimpleNamespace(_send_port=lambda msg, port: sent.append(msg))
    lines = [f"line {i}" for i in range(30)]
    for state, expected in (({}, 9), ({"find_max_lines": 21}, 21)):
        session = SimpleNamespace(session_id="s", _session_challenge="c", port=1, state=state)
        GameBridge.inventory_find_reply(bridge, session, 7, lines)
        assert len(sent[-1].split("|")) - 4 == expected
