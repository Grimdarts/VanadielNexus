import json
import subprocess
from types import SimpleNamespace

import pytest

from tests.test_inventory_lua import _load_addon
from tools.profile_overlays import DRIVE, SETUP, THEMES, load_harness
from vanadiel_nexus.bridge.udp import GameBridge
from vanadiel_nexus.core import bag_overlay, overlay_look, overlay_sizes, settings, small_addons, stats_overlay
from vanadiel_nexus.core.setup_check import install_addon


@pytest.mark.parametrize(("slider", "drawn"), [
    (60, (42, 39, 42, 42, 60, 54, 51, 51, 54, 54)),
    (100, (70, 65, 70, 70, 100, 90, 85, 85, 90, 90)),
    (350, (245, 228, 245, 245, 350, 315, 298, 298, 315, 315)),
])
def test_overlay_size_wire_units_and_renderers_agree(tmp_path, slider, drawn):
    keys = ("target", "skillchain", "info", "player", "party", "parser", "stats", "bags", "panel", "g13")
    saved = dict.fromkeys((overlay_sizes.KEYS[kind] for kind in keys), slider)
    target, chain, info, player, party, parser, stats, bags, panel, g13 = drawn
    expected = ",".join(map(str, (info, player, party, target, chain)))
    assert small_addons.overlay_sizes_values(saved, protocol=2) == f"overlaysizes,{expected}"
    assert small_addons.parser_board_values(saved, {}, with_scale=True).split(",")[-1] == str(parser)
    assert stats_overlay.wire_lines(saved, {})["*"].split(",")[9] == str(stats)
    assert bag_overlay.wire_line(saved, {}).split(",")[9] == str(bags)
    wire = small_addons.wire_values(saved, {}).split("|")
    assert next(part for part in wire if part.startswith("panel,")).split(",")[3] == str(panel)
    assert next(part for part in wire if part.startswith("g13,")).split(",")[5] == str(g13)
    fallback = max(80, min(150, target))
    assert overlay_look.read(saved)["overlay_text_size"] == fallback
    assert int(overlay_look.wire_values(saved).split("|")[11]) == max(50, min(150, int(chain*100/fallback + .5)))

    for key in ("info_line", "info_zone_time", "player_bars", "party_bars",
                "g13_overlay", "status_panel", "parser_board_enabled"):
        saved[key] = True
    saved["party_bars_look"] = "stacked"
    assert install_addon(str(tmp_path))
    lua = load_harness(tmp_path / "addons/VanadielNexus", "busy", saved)
    lua.globals().size_line = small_addons.overlay_sizes_values(saved, protocol=2)
    lua.globals().parser_line = small_addons.parser_board_values(saved, THEMES, with_scale=True)
    lua.globals().stats_line = stats_overlay.wire_lines(saved, THEMES)["NIN"]
    lua.globals().bags_line = bag_overlay.wire_line(saved, THEMES)
    actual = lua.execute(SETUP + DRIVE + """
        o.settings.scale, o.settings.skillchain_size = 1.2, .7
        windower.get_windower_settings=function() return {ui_x_res=640,ui_y_res=480} end
        local begin=o.pieces.begin
        function o.pieces:begin(theme,scale,...)
            self.initial_scale=scale
            return begin(self,theme,scale,...)
        end
        for i=1,180 do step(i) end
        local g13_layer=assert(upvalue(g13.tick,'layer'))
        local repaint=assert(upvalue(upvalue(panel.change,'queue'),'repaint'))
        local panel_layer=assert(upvalue(repaint,'layer'))
        for _,kind in ipairs{'target','skillchain','player','party','info'} do
            local box=assert(o.boxes[kind])
            assert(box.x+box.width>0 and box.y+box.height>0 and box.x<640 and box.y<480)
        end
        return {o.screen.scale,o.chain_screen.scale,o.info_screens.info.scale,o.player_screen.initial_scale,
            o.party_screen.scale,combat.board.view.scale,host.views.stats.view.scale,host.views.bags.view.scale,
            panel_layer.scale,g13_layer.scale}
    """)
    assert list(actual.values()) == pytest.approx([value / 100 for value in drawn])


def test_old_app_wire_still_uses_the_shared_size_and_skillchain_product(tmp_path):
    assert install_addon(str(tmp_path))
    lua = load_harness(tmp_path / "addons/VanadielNexus", "busy", {"player_bars": True})
    actual = lua.execute(SETUP + DRIVE + """
        o.settings.scale, o.settings.skillchain_size = 1.2, .7
        o:configure_overlay_sizes('overlaysizes,110,130,90')
        for i=1,180 do step(i) end
        assert(o.info_scale==1.1 and o.player_scale==1.3 and o.party_scale==.9)
        assert(not o.target_scale and not o.skillchain_scale)
        return {o.screen.scale,o.chain_screen.scale}
    """)
    assert list(actual.values()) == pytest.approx([1.2, .84])


def test_existing_settings_convert_once_and_keep_both_sets(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    old = {"overlay_text_size": 120, "skillchain_box_size": 75, "bag_size": 65,
           "party_bars_look": "game", "party_bars_size": 80, "unknown_setting": "keep"}
    path.write_text(json.dumps(old))
    writes = []
    write_json = settings.write_json

    def capture(path, data):
        writes.append(dict(data))
        write_json(path, data)

    monkeypatch.setattr(settings, "write_json", capture)
    loaded = settings.Settings(tmp_path)
    assert len(writes) == 1
    assert overlay_sizes.drawn(loaded, "target") == 120
    assert overlay_sizes.drawn(loaded, "skillchain") == 90
    assert overlay_sizes.drawn(loaded, "party") == 80
    assert {key: writes[0][key] for key in old} == old
    saved = json.loads(path.read_text())
    saved["overlay_text_size"] = 140
    path.write_text(json.dumps(saved))
    reopened = settings.Settings(tmp_path)
    assert overlay_sizes.drawn(reopened, "target") == 120
    assert len(writes) == 1


def test_new_settings_and_failed_migration_save(tmp_path, monkeypatch):
    player = settings.Settings(tmp_path)
    assert all(overlay_sizes.size(player, kind) == 100 for kind in overlay_sizes.FACTORS)
    assert not (tmp_path / "settings.json").exists()
    player.set("last_page", "setup")
    saved = json.loads((tmp_path / "settings.json").read_text())
    assert saved[overlay_sizes.UNITS_KEY] == overlay_sizes.UNITS
    assert not (saved.keys() & overlay_sizes.KEYS.values())

    (tmp_path / "settings.json").write_text('{"overlay_text_size": 135}')
    def denied(*_):
        raise PermissionError("test")

    monkeypatch.setattr(settings, "write_json", denied)
    assert overlay_sizes.drawn(settings.Settings(tmp_path), "target") == 135


@pytest.mark.parametrize(("line", "preserved"), [
    ("overlaysizes,42,245,350,42,228", (0.42, 2.45, 3.5, 0.42, 2.28)),
    ("overlaysizes,150,0,70", (1.5, False, .7, False, False)),
    ("overlaysizes,42,245,350,0,228", (False, False, False, False, False)),
])
def test_restart_uses_valid_saved_drawing_units(tmp_path, line, preserved):
    from tests.test_layout_lua import LIBS
    from tools.profile_overlays import lua_literal

    assert install_addon(str(tmp_path))
    root = tmp_path / "addons/VanadielNexus"
    path = root / "data/overlay-sizes.txt"
    path.parent.mkdir()
    path.write_text(line + "\n")
    lua = _load_addon(addon_path=root.as_posix() + "/", prepare=LIBS + """
        package.preload.json=function() return {parse=function() return
    """ + lua_literal(THEMES) + """ end} end
    """)
    actual = lua.execute("""
        for i=1,100 do
            local name,o=debug.getupvalue(events.prerender,i)
            if name=='overlay' then
                return {o.info_scale or false,o.player_scale or false,o.party_scale or false,
                    o.target_scale or false,o.skillchain_scale or false}
            end
        end
    """)
    assert tuple(actual.values()) == preserved


@pytest.mark.parametrize(("slider", "legacy"), [(60, 70), (350, 150)])
def test_old_addon_checks_accept_new_app_fallback_messages(slider, legacy):
    lua = pytest.importorskip("lupa.lua51").LuaRuntime(unpack_returned_tuples=True)

    def previous(name):
        try:
            source = subprocess.check_output(
                ["git", "show", f"d014ed3:vanadiel_nexus/resources/nexus_overlay/{name}.lua"],
                text=True, encoding="utf-8", stderr=subprocess.DEVNULL,
            )
        except (OSError, subprocess.CalledProcessError):
            pytest.skip("old addon compatibility needs Git revision d014ed3")
        return lua.execute(source)

    lua.globals().legacy_addons = previous("small_addons")
    lua.globals().legacy_overlay = previous("overlays")
    saved = dict.fromkeys(overlay_sizes.KEYS.values(), slider)
    saved.update(info_line=True, g13_overlay=True, status_panel=True, stats_overlay=True, bag_overlay=True)
    sent = []
    session = SimpleNamespace(
        key=("example",), session_id="session", _session_challenge="challenge", port=5018, overlay_look_sent=None,
        state={"overlay_protocol": 6, "small_addons_protocol": 5, "overlay_sizes_protocol": 1,
               "stats_overlays_protocol": 1, "status_panel_protocol": 1, "parser_protocol": 1,
               "parser_board_protocol": 1, "g13_overlay_font": True, "g13_overlay_recasts": True,
               "g13_overlay_polish": True, "enemy_bar_debuff_timers": True},
    )
    bridge = SimpleNamespace(
        _addon_settings=saved, _small_addons=small_addons.wire_values(saved, THEMES),
        _overlay_look=overlay_look.wire_values(saved), _parser_session=session, _parser_generation=1,
        _parser_board=small_addons.parser_board_values(saved, THEMES),
        _parser_board_scaled=small_addons.parser_board_values(saved, THEMES, with_scale=True),
        _stats_lines=stats_overlay.wire_lines(saved, THEMES), _bag_line=bag_overlay.wire_line(saved, THEMES),
        _send_port=lambda line, port: sent.append(line),
    )
    bridge._send_stats_overlays = lambda session, **kw: GameBridge._send_stats_overlays(bridge, session, **kw)
    GameBridge._send_overlay_look(bridge, session)
    GameBridge._send_small_addons(bridge, session)
    look, stats, bags, small = (line.split("|", 3)[3] for line in sent)
    lua.globals().legacy = legacy
    lua.globals().look, lua.globals().stat_line, lua.globals().bag_line, lua.globals().small = look, stats, bags, small
    lua.execute("""
        local tools=setmetatable({},legacy_addons)
        local overlay=setmetatable({themes={nexus=true},bar_materials={}},legacy_overlay)
        local decode
        for i=1,20 do
            local key,value=debug.getupvalue(legacy_addons.configure,i)
            if key=='decode' then decode=value end
        end
        local function split(s)
            local parts={}
            for word in s:gmatch('[^|]+') do parts[#parts+1]=word end
            return parts
        end
        assert(overlay:decode(split(look)))
        assert(tools:configure_stat_overlay(stat_line)=='stats')
        assert(tools:configure_stat_overlay(bag_line)=='bags')
        assert(tools.stats_options.scale==legacy and tools.bags_options.scale==legacy)
        local parts=split(small)
        overlay:configure_overlay_sizes(table.remove(parts))
        assert(overlay.info_scale==legacy/100 and overlay.player_scale==legacy/100 and overlay.party_scale==legacy/100)
        assert(tools:configure_parser_board(table.remove(parts)) and tools.parser_board.scale==legacy)
        assert(table.remove(parts)=='parser,example,1')
        local options=assert(decode(table.concat(parts,'|')))
        assert(options.info and options.panel.enabled and options.panel.size==legacy)
        assert(table.concat(parts,'|'):find(',keycaps,nexus,1,'..legacy..',0',1,true))
    """)
