from pathlib import Path
from types import SimpleNamespace

import pytest

from vanadiel_nexus.bridge.udp import GameBridge
from vanadiel_nexus.core import bag_overlay, small_addons, stats_overlay


def test_overlay_settings_keep_empty_shared_layout_and_reject_invalid_cells():
    settings = {"stats_layouts": {"*": [["att_main", 2, 1], ["defense", 2, 1],
                                       ["att_main", 1, 1], ["dt", True, 2], ["unknown", 1, 2]]},
                "stats_group_colors": {"magic": "#AABBCC"}, "overlay_size_stats": 900}
    result = stats_overlay.read(settings, "NIN", themes={})
    assert result["cells"] == [{"id": "att_main", "col": 2, "row": 1}]
    assert result["colors"]["magic"] == "#aabbcc"
    assert result["scale"] == 298 and result["enabled"] is False
    assert stats_overlay.read({"stats_layouts": {"NIN": []}}, "NIN")["cells"] == []
    assert stats_overlay.default_layout("PLD") != stats_overlay.default_layout("NIN")
    assert bag_overlay.read({"bag_hidden": ["wardrobe8", [], "unknown"], "bag_red": 20})["hidden"] == ["wardrobe8"]
    assert bag_overlay.read({"bag_red": 20})["red"] == 10


def test_largest_layout_round_trips_within_datagram_and_part_limits():
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    source = Path("vanadiel_nexus/resources/nexus_overlay/small_addons.lua").read_text(encoding="utf-8")
    tools = lua.execute(source)
    settings = {"stats_overlay": True, "stats_columns": 8, "stats_rows": 20, "stats_font": "A" * 32,
                "stats_layouts": {"*": [[id, i % 8 + 1, 20 - i // 8]
                                        for i, id in enumerate(stats_overlay.STATS)]}}
    stats = stats_overlay.wire_lines(settings, {})["NIN"]
    bags = bag_overlay.wire_line({"bag_hidden": list(bag_overlay.BAGS)}, {})
    for line in (stats, bags):
        message = f"STAT_OVERLAYS|{'a' * 32}|{'b' * 32}|{line}"
        assert len(message.encode("ascii")) <= 1300
        assert len(message.split("|")) == 4
        assert tools.configure_stat_overlay(tools, line)
    assert len(tools.stats_options.cells) == len(stats_overlay.STATS)
    assert tools.bags_options.hidden.wardrobe8
    old = small_addons.parser_board_values(settings, {})
    new = small_addons.parser_board_values({"overlay_size_parser": 150}, {}, with_scale=True)
    assert tools.configure_parser_board(tools, old) and tools.parser_board.scale is None
    assert tools.configure_parser_board(tools, new) and tools.parser_board.scale == 135


def test_udp_overlay_wire_is_capability_and_character_gated():
    sent = []
    app = SimpleNamespace(_stats_lines=stats_overlay.wire_lines({}, {}), _bag_line=bag_overlay.wire_line({}, {}),
                          _addon_settings={"addon_characters": {"stats_overlay": {"example": True}}},
                          _send_port=lambda message, port: sent.append(message))
    session = SimpleNamespace(state={"main_job": "NIN"}, key=("example",), session_id="session",
                              _session_challenge="challenge", port=5018)
    GameBridge._send_stats_overlays(app, session)
    assert not sent
    session.state["stats_overlays_protocol"] = 1
    GameBridge._send_stats_overlays(app, session)
    GameBridge._send_stats_overlays(app, session)
    assert len(sent) == 2
    assert sent[0].startswith("STAT_OVERLAYS|session|challenge|stats,NIN,1,")
    assert sent[1].startswith("STAT_OVERLAYS|session|challenge|bags,0,")
    session.state["main_job"] = "WHM"
    GameBridge._send_stats_overlays(app, session)
    assert sent[2].startswith("STAT_OVERLAYS|session|challenge|stats,WHM,1,")


def test_parser_board_scale_is_independent_of_the_legacy_shared_size():
    def scale(settings):
        return small_addons.parser_board_values(settings, {}, with_scale=True).rsplit(",", 1)[1]

    assert scale({}) == "90"
    assert scale({"overlay_text_size": 130}) == "90"
    assert scale({"overlay_text_size": 130, "overlay_size_parser": 78}) == "70"


def test_unset_colors_leave_the_choice_to_the_overlay_theme():
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    tools = lua.execute(Path("vanadiel_nexus/resources/nexus_overlay/small_addons.lua").read_text(encoding="utf-8"))
    assert tools.configure_stat_overlay(tools, stats_overlay.wire_lines({}, {})["NIN"])
    assert tools.stats_options.colors.offense is None and tools.stats_options.cap_color is None
    mine = {"stats_group_colors": {"magic": "#aabbcc"}, "stats_cap_color": "#010203"}
    assert tools.configure_stat_overlay(tools, stats_overlay.wire_lines(mine, {})["NIN"])
    assert list(tools.stats_options.colors.magic.values()) == [170, 187, 204]
    assert tools.stats_options.colors.offense is None
    assert list(tools.stats_options.cap_color.values()) == [1, 2, 3]


def test_app_and_overlay_use_the_same_stat_names():
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    view = lua.execute(Path("vanadiel_nexus/resources/nexus_overlay/stats_view.lua").read_text(encoding="utf-8"))
    shown = {id: (m.group, m.short, m.full, m.unit) for id, m in view.STAT_META.items()}
    assert shown == {s.id: (s.group, s.short, s.full, s.unit) for s in stats_overlay.STATS.values()}
