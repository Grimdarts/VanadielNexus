"""Tests for Combat Parser page (4A, 5A+B), sidebar placement, and Addons & Plugins Combat Parser card (1A, 6A)."""
import csv
import io
import json
from pathlib import Path

from PySide6.QtWidgets import QApplication, QPushButton

from tests.ui.test_layout import ctx, win  # noqa: F401 (pytest fixtures)
from vanadiel_nexus.core.parser_store import ParserStore
from vanadiel_nexus.ui.main_window import NAV, MainWindow
from vanadiel_nexus.ui.pages.addons import AddonsPage
from vanadiel_nexus.ui.pages.parser import ParserPage


def _fake_snapshot(mode="running", active_seconds=374, run_id=1):
    return {
        "version": 1,
        "run_id": run_id,
        "mode": mode,
        "state": mode,
        "active_seconds": active_seconds,
        "players": [
            {
                "id": 10, "name": "Smalls", "total_damage": 2283580, "dps": 6106.0,
                "hits": 412, "misses": 19, "crits": 98, "melee_rounds": 184,
                "melee_hits_per_round": [
                    {"strikes": 0, "rounds": 4}, {"strikes": 1, "rounds": 52},
                    {"strikes": 2, "rounds": 74}, {"strikes": 3, "rounds": 38},
                    {"strikes": 4, "rounds": 16},
                ],
                "melee_attempts_per_round": [
                    {"strikes": 1, "rounds": 48}, {"strikes": 2, "rounds": 78},
                    {"strikes": 3, "rounds": 42}, {"strikes": 4, "rounds": 16},
                ],
                "damage": {
                    "melee": 568220, "ranged": 0, "weapon_skills": 1382400,
                    "spells": 0, "abilities": 48300, "skillchains": 284660, "magic_bursts": 0,
                },
                "abilities": {
                    "weapon_skills": [
                        {"id": 42, "count": 36, "total": 1094400, "average": 30400, "min": 18410, "max": 44980},
                        {"id": 118, "count": 8, "total": 206400, "average": 25800, "min": 17920, "max": 36240},
                    ],
                    "spells": [],
                },
                "defense": {
                    "total_damage": 14280,
                    "damage": {"melee": 10000, "ranged": 0, "weapon_skills": 4280, "spells": 0,
                               "abilities": 0, "skillchains": 0, "magic_bursts": 0},
                    "hits": 42, "crits": 2, "evades": 9, "parries": 6,
                    "blocks": 0, "guards": 0, "blocks_or_guards": 3, "shadows_absorbed": 12,
                },
            },
            {
                "id": 12, "name": "Aelira", "total_damage": 1103005, "dps": 2949.2,
                "hits": 51, "misses": 1, "crits": 6, "melee_rounds": 0,
                "melee_hits_per_round": [], "melee_attempts_per_round": [],
                "damage": {
                    "melee": 0, "ranged": 0, "weapon_skills": 0,
                    "spells": 380005, "abilities": 0, "skillchains": 0, "magic_bursts": 723000,
                },
                "abilities": {
                    "weapon_skills": [],
                    "spells": [
                        {"id": 168, "count": 14, "total": 492800, "average": 35200, "min": 24100, "max": 52400},
                    ],
                },
                "defense": {
                    "total_damage": 28410,
                    "damage": {"melee": 14820, "ranged": 0, "weapon_skills": 9140, "spells": 4450,
                               "abilities": 0, "skillchains": 0, "magic_bursts": 0},
                    "hits": 94, "crits": 4, "evades": 18, "parries": 14,
                    "blocks": 31, "guards": 0, "blocks_or_guards": 12, "shadows_absorbed": 24,
                },
            },
        ],
    }


def _seed_res_files(windower_dir: str):
    res_dir = Path(windower_dir) / "res"
    res_dir.mkdir(parents=True, exist_ok=True)
    (res_dir / "weapon_skills.lua").write_text(
        'return {\n'
        '    [42] = {id=42,en="Savage Blade"},\n'
        '    [118] = {id=118,en="Impulse Drive"},\n'
        '}\n',
        encoding="utf-8",
    )
    (res_dir / "spells.lua").write_text(
        'return {\n'
        '    [168] = {id=168,en="Thunder VI"},\n'
        '}\n',
        encoding="utf-8",
    )


def _wire_fake_collector(ctx, monkeypatch):
    commands = []
    store = ParserStore()
    store.update(_fake_snapshot(active_seconds=180))
    store.update(_fake_snapshot(active_seconds=374))
    ctx.bridge.parser_store = store
    monkeypatch.setattr(type(ctx.bridge), "parser_character", property(lambda _self: "Smalls"))
    monkeypatch.setattr(ctx.bridge, "sessions", lambda: [
        {"session_id": "s1", "character": "Smalls", "main_job": "WAR", "sub_job": "SAM", "active": True},
        {"session_id": "s2", "character": "Tiny", "main_job": "COR", "sub_job": "NIN", "active": False},
    ])

    def fake_cmd(action, channel=None):
        commands.append((action, channel))
        return True

    monkeypatch.setattr(ctx.bridge, "parser_command", fake_cmd)
    return commands


def test_sidebar_places_combat_parser_below_skillchains():
    classes = [cls.__name__ for _icon, cls in NAV]
    assert classes.index("ParserPage") == classes.index("SkillchainsPage") + 1


def test_parser_page_renders_live_data_tabs_controls_and_exports(ctx, qtbot, monkeypatch):
    _seed_res_files(ctx.windower_dir)
    commands = _wire_fake_collector(ctx, monkeypatch)

    page = ParserPage(ctx)
    qtbot.addWidget(page)
    page.resize(1360, 820)
    page.show()

    # Live status & KPIs
    assert "Running" in page.status_pill.text()
    assert "06:14" in page.status_pill.text()
    assert page.player_table.rowCount() == 2
    assert page.player_table.item(0, 1).text() == "Smalls"
    assert "Smalls" in page.kpi_top_val.text()

    # Ability table resolves WS names from Windower res/
    assert page.ability_table.rowCount() == 2
    assert page.ability_table.item(0, 0).text() == "Savage Blade"

    # Switch to Multi-Hit & Acc tab and Defense tab
    page.detail_tabs.setCurrentIndex(1)
    assert page.detail_stack.currentIndex() == 1
    assert page.mh_rounds_val.text() == "184"
    page._set_hist_mode("attempts")
    assert page.hist_attempts_btn.isChecked()

    # Select second player (Aelira) -> spell list + honest Block/Guard defense card
    page.player_table.selectRow(1)
    assert page.detail_name.text() == "Aelira"
    page.detail_tabs.setCurrentIndex(0)
    assert page.ability_table.item(0, 0).text() == "Thunder VI"
    page.detail_tabs.setCurrentIndex(2)
    assert page.def_block_val.text() == "31"
    assert page.def_ambig_val.text() == "12"
    assert page.def_shadow_val.text() == "24"

    # Filter narrows table cleanly
    page.filter_input.setText("ael")
    assert page.player_table.rowCount() == 1
    page.filter_input.clear()
    assert page.player_table.rowCount() == 2

    # Pause & Reset buttons dispatch commands; NO report sent automatically
    assert commands == []
    page.start_pause_btn.click()
    page.reset_btn.click()
    assert commands == [("pause", None), ("reset", None)]

    # Explicit-click Send to Party / LS (Decision 5B)
    page.report_party_action.trigger()
    page.report_ls1_action.trigger()
    page.report_ls2_action.trigger()
    assert commands[2:] == [("report", "p"), ("report", "l"), ("report", "l2")]

    # Clipboard Export menu (Decision 5A: Discord, FFXI, CSV, JSON v1)
    cb = QApplication.clipboard()
    page.export_discord_action.trigger()
    assert "Smalls: 2,283,580 damage" in cb.text()
    page.export_ffxi_action.trigger()
    assert cb.text().startswith("Nexus parse |") and len(cb.text()) <= 120
    page.export_csv_action.trigger()
    rows = list(csv.DictReader(io.StringIO(cb.text())))
    assert rows[0]["name"] == "Smalls" and rows[0]["weapon_skills"] == "1382400"
    page.export_json_action.trigger()
    parsed = json.loads(cb.text())
    assert parsed["version"] == 1 and len(parsed["players"]) == 2

    # Collector quick-picker saves parser_collector & syncs small addons
    synced = []
    monkeypatch.setattr(ctx, "sync_small_addons", lambda: synced.append(ctx.settings.get("parser_collector")))
    tiny_idx = page.collector_combo.findData("tiny")
    assert tiny_idx >= 0
    page.collector_combo.setCurrentIndex(tiny_idx)
    assert ctx.settings.get("parser_collector") == "tiny"
    assert synced == ["tiny"]


def test_addons_combat_parser_card_single_collector_and_live_preview(ctx, qtbot, monkeypatch):
    _wire_fake_collector(ctx, monkeypatch)
    synced = []
    monkeypatch.setattr(ctx, "sync_small_addons", lambda: synced.append(ctx.settings.get("parser_collector")))

    page = AddonsPage(ctx)
    qtbot.addWidget(page)

    assert "combat_parser" in page._nexus_bars
    bar = page._nexus_bars["combat_parser"]
    assert not bar.is_expanded()
    assert bar.reload_btn.text() == "Reload in game"
    assert not any(b.text() == "Edit settings" for b in bar.findChildren(QPushButton))

    bar.toggle()
    assert bar.is_expanded()

    # Decision 1A: exclusive single-character radio selector
    radios = page._parser_collector_row.radios
    assert {"smalls", "tiny", "auto"} <= set(radios)
    radios["tiny"].setChecked(True)
    assert ctx.settings.get("parser_collector") == "tiny"
    assert synced[-1] == "tiny"
    assert not radios["auto"].isChecked()

    # Decision 6A: Size, all 5 looks + Same as Player bar, materials, Box ON/OFF, max rows
    page._parser_size.setCurrentIndex(page._parser_size.findData("detailed"))
    assert ctx.settings.get("parser_board_size") == "detailed"
    assert page._parser_preview.board_size == "detailed"
    assert "472 px" in page._parser_stage.meta_pill.text()

    page._parser_look.setCurrentIndex(page._parser_look.findData("framed"))
    assert page._parser_theme.findData("crystal") >= 0
    page._parser_theme.setCurrentIndex(page._parser_theme.findData("crystal"))
    assert page._parser_preview.material_mark == 1

    # Classic look disables custom theme combo
    page._parser_look.setCurrentIndex(page._parser_look.findData("ffxiv"))
    assert not page._parser_theme.isEnabled()
    assert page._parser_preview.board_look == "ffxiv"

    # "Same as Player bar" follows player_bars_look
    ctx.settings.set("player_bars_look", "ffxi")
    page._parser_look.setCurrentIndex(page._parser_look.findData("same"))
    assert page._parser_preview.board_look == "ffxi"

    # Box ON/OFF
    page._parser_box_cb.setChecked(False)
    assert ctx.settings.get("parser_board_box") is False
    assert page._parser_preview.show_box is False

    # Max rows cap
    page._parser_max_rows.setCurrentIndex(page._parser_max_rows.findData(12))
    assert ctx.settings.get("parser_board_max_rows") == 12
    assert page._parser_preview.max_rows == 12


def test_board_settings_button_opens_combat_parser_card_in_addons(ctx, qtbot, monkeypatch):
    _wire_fake_collector(ctx, monkeypatch)
    ctx.settings.set("setup_dismissed", True)
    win = MainWindow(ctx)
    qtbot.addWidget(win)
    win.show_page("parser")

    parser_page = next(p for p in win.pages if p.key == "parser")
    addons_page = next(p for p in win.pages if p.key == "addons")
    assert not addons_page._nexus_bars["combat_parser"].is_expanded()

    parser_page.board_settings_btn.click()
    assert win.stack.currentWidget() is addons_page
    assert addons_page.tabs.currentIndex() == 0
    assert addons_page._nexus_bars["combat_parser"].is_expanded()
