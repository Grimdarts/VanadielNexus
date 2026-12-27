"""UI tests for Stats Overlay card, Bag Readout card, Layout Editor, and Parser Board scale slider."""
import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from tests.ui.test_layout import ctx, win  # noqa: E402, F401
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QPushButton  # noqa: E402
from vanadiel_nexus.core import (  # noqa: E402
    addon_characters, bag_overlay, overlay_look, small_addons, stats_overlay,
)
from vanadiel_nexus.ui.addon_bar import OVERLAY_FONTS, PerCharacterRow, SEE_THROUGH_BOX_OFF_HINT  # noqa: E402
from vanadiel_nexus.ui.pages.addons import AddonsPage  # noqa: E402


def test_parser_board_scale_uses_overlay_sizes_and_updates_preview(ctx, qtbot):
    from vanadiel_nexus.core import overlay_sizes

    page = AddonsPage(ctx)
    qtbot.addWidget(page)

    assert ctx.settings.get("overlay_size_parser") is None
    assert ctx.settings.get("parser_board_scale") is None
    assert page._parser_scale_slider.minimum() == 60
    assert page._parser_scale_slider.maximum() == 350
    assert page._parser_scale_slider.value() == 100
    assert page._parser_preview.size_pct == overlay_sizes.drawn(ctx.settings, "parser")
    assert "100%" in page._parser_stage.meta_pill.text()

    # Moving the shared slider alone does not change parser size
    page.defaults_strip.text_size.setValue(90)
    assert ctx.settings.get("overlay_size_parser") is None
    assert page._parser_scale_slider.value() == 100

    # Moving the parser scale slider saves overlay_size_parser (never legacy parser_board_scale)
    page._parser_scale_slider.setValue(135)
    assert ctx.settings.get("overlay_size_parser") == 135
    assert ctx.settings.get("parser_board_scale") is None
    assert page._parser_preview.size_pct == overlay_sizes.drawn(ctx.settings, "parser")
    assert "135%" in page._parser_stage.meta_pill.text()

    # Clicking Apply to all replaces individual parser size
    page.defaults_strip.text_size.setValue(110)
    page.defaults_strip.apply_all_sizes_btn.click()
    assert ctx.settings.get("overlay_size_parser") == 110
    assert page._parser_scale_slider.value() == 110


def test_parser_card_update_note_shows_only_for_older_connected_addon(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page._nexus_bars["combat_parser"].set_expanded(True)

    # Disconnected: note hidden
    assert page._parser_update_note.isHidden()

    # Connected without stats_overlays_protocol: note visible
    ctx.bridge.connected = True
    ctx.bridge._sessions = {
        "s1": SimpleNamespace(session_id="s1", key=("kaelen", None), state={"player_name": "Kaelen", "small_addons_protocol": 5}),
    }
    page._on_connection_changed()
    assert not page._parser_update_note.isHidden()

    # Connected with stats_overlays_protocol == 1: note hidden again
    ctx.bridge._sessions["s1"].state["stats_overlays_protocol"] = 1
    page._on_connection_changed()
    assert page._parser_update_note.isHidden()


def test_bag_readout_card_every_bag_switch_thresholds_and_wire_roundtrip(ctx, qtbot, monkeypatch):
    ctx.inventory_snapshot = {"Kaelen": [], "Lyra": []}
    ctx.addon_chars = addon_characters.Store(ctx.settings)
    synced = []
    orig_sync = ctx.sync_small_addons

    def spy_sync():
        synced.append(bag_overlay.wire_line(ctx.settings, overlay_look.themes()))
        orig_sync()

    monkeypatch.setattr(ctx, "sync_small_addons", spy_sync)

    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    assert "bag_overlay" in page._nexus_bars
    bar = page._nexus_bars["bag_overlay"]
    assert not bar.is_expanded()
    assert bar.checkbox.isChecked() is False

    # Every single bag in BAGS has its own switch (not W1-W8 combined)
    assert set(page._bag_switches.keys()) == set(bag_overlay.BAGS.keys())
    assert len(page._bag_switches) == len(bag_overlay.BAGS)
    assert all(cb.isChecked() for cb in page._bag_switches.values())
    assert "wardrobe" in page._bag_switches and "wardrobe8" in page._bag_switches

    # Toggle enable, layout, show, gil, theme, font, size, box, see-through
    bar.set_expanded(True)
    bar.checkbox.setChecked(True)
    assert ctx.settings.get("bag_overlay") is True
    assert bar.status_pill.text() == "Running"

    page._bag_layout_combo.setCurrentIndex(page._bag_layout_combo.findData("column"))
    page._bag_show_combo.setCurrentIndex(page._bag_show_combo.findData("free"))
    page._bag_gil_cb.setChecked(False)
    page._bag_size_slider.setValue(125)
    page._bag_theme.setCurrentIndex(page._bag_theme.findData("parchment"))
    for fname in OVERLAY_FONTS:
        assert page._bag_font.findData(fname) >= 0
    page._bag_font.setCurrentIndex(page._bag_font.findData("Consolas"))

    # Box starts OFF -> see-through greyed out; turning Box ON enables see-through
    assert not page._bag_box_cb.isChecked()
    assert not page._bag_see_through_slider.isEnabled()
    assert page._bag_see_through_slider.toolTip() == SEE_THROUGH_BOX_OFF_HINT
    page._bag_box_cb.setChecked(True)
    assert page._bag_see_through_slider.isEnabled()
    page._bag_see_through_slider.setValue(30)

    # Red cannot exceed orange; lowering orange below red clamps red down
    page._bag_orange_spin.setValue(15)
    page._bag_red_spin.setValue(12)
    assert ctx.settings.get("bag_orange") == 15
    assert ctx.settings.get("bag_red") == 12
    assert page._bag_red_spin.maximum() == 15
    page._bag_orange_spin.setValue(6)
    assert page._bag_red_spin.maximum() == 6
    assert page._bag_red_spin.value() == 6
    assert ctx.settings.get("bag_red") == 6

    # Individual bag switches write bag_hidden in BAGS order
    page._bag_switches["wardrobe3"].setChecked(False)
    page._bag_switches["locker"].setChecked(False)
    assert ctx.settings.get("bag_hidden") == ["locker", "wardrobe3"]
    assert "locker" in page._bag_preview.hidden_bags
    assert "wardrobe3" in page._bag_preview.hidden_bags

    # Per-character row uses nexus.bag_overlay
    char_rows = bar.findChildren(PerCharacterRow)
    assert len(char_rows) == 1
    assert char_rows[0].addon_key == "nexus.bag_overlay"
    char_rows[0].checkboxes["Lyra"].setChecked(False)
    assert ctx.addon_chars.enabled("nexus.bag_overlay", "Lyra") is False

    # Place in Layout button present
    assert any("Place in Layout" in b.text() for b in page._bag_stage.findChildren(QPushButton))

    # Bag size saved to overlay_size_bags (never legacy bag_size) and preview uses drawn()
    from vanadiel_nexus.core import overlay_sizes
    assert ctx.settings.get("overlay_size_bags") == 125
    assert ctx.settings.get("bag_size") is None
    assert page._bag_preview.size_pct == overlay_sizes.drawn(ctx.settings, "bags")
    assert synced[-1] == "bags,1,column,free,6,6,0,parchment,Consolas,106,30,1,locker:wardrobe3"

    # Update-addon note toggles with stats_overlays_protocol
    assert page._bag_update_note.isHidden()
    ctx.bridge.connected = True
    ctx.bridge._sessions = {
        "s1": SimpleNamespace(session_id="s1", key=("kaelen", None), state={"player_name": "Kaelen"}),
    }
    page._on_connection_changed()
    assert not page._bag_update_note.isHidden()
    ctx.bridge._sessions["s1"].state["stats_overlays_protocol"] = 1
    page._on_connection_changed()
    assert page._bag_update_note.isHidden()

    # Fresh page restores all bag readout settings
    page2 = AddonsPage(ctx)
    qtbot.addWidget(page2)
    assert page2._nexus_bars["bag_overlay"].checkbox.isChecked() is True
    assert page2._bag_layout_combo.currentData() == "column"
    assert page2._bag_show_combo.currentData() == "free"
    assert page2._bag_orange_spin.value() == 6
    assert page2._bag_red_spin.value() == 6
    assert page2._bag_gil_cb.isChecked() is False
    assert page2._bag_switches["locker"].isChecked() is False
    assert page2._bag_switches["wardrobe3"].isChecked() is False
    assert page2._bag_switches["wardrobe2"].isChecked() is True


def test_stats_overlay_card_settings_theme_default_colors_and_reset(ctx, qtbot, monkeypatch):
    ctx.inventory_snapshot = {"Kaelen": [], "Lyra": []}
    ctx.addon_chars = addon_characters.Store(ctx.settings)
    synced = []
    orig_sync = ctx.sync_small_addons

    def spy_sync():
        synced.append(stats_overlay.wire_lines(ctx.settings, overlay_look.themes())["NIN"])
        orig_sync()

    monkeypatch.setattr(ctx, "sync_small_addons", spy_sync)

    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    assert "stats_overlay" in page._nexus_bars
    bar = page._nexus_bars["stats_overlay"]
    assert not bar.is_expanded()
    assert bar.checkbox.isChecked() is False
    bar.set_expanded(True)

    # Defaults: plain, short, box off (see-through disabled), no custom colors saved
    assert page._stats_style_combo.currentData() == "plain"
    assert page._stats_labels_combo.currentData() == "short"
    assert page._stats_box_cb.isChecked() is False
    assert not page._stats_see_through_slider.isEnabled()
    assert page._stats_see_through_slider.toolTip() == SEE_THROUGH_BOX_OFF_HINT
    assert not page._stats_color_pickers.reset_btn.isEnabled()

    # Unset colors follow dark vs light overlay theme defaults without saving anything
    assert page._stats_color_pickers.displayed_group_color("offense") == stats_overlay.GROUP_COLORS["offense"]
    assert page._stats_color_pickers.displayed_cap_color() == stats_overlay.CAP_COLOR
    page._stats_theme.setCurrentIndex(page._stats_theme.findData("parchment"))
    assert page._stats_color_pickers.displayed_group_color("offense") == stats_overlay.GROUP_COLORS_LIGHT["offense"]
    assert page._stats_color_pickers.displayed_cap_color() == stats_overlay.CAP_COLOR_LIGHT
    assert ctx.settings.get("stats_group_colors") in (None, {})
    assert ctx.settings.get("stats_cap_color") is None

    # Picking one group color saves ONLY that group, leaving others unset (None)
    page._stats_color_pickers.group_color_picked.emit("magic", "#1188cc")
    assert ctx.settings.get("stats_group_colors") == {"magic": "#1188cc"}
    cfg = stats_overlay.read(ctx.settings, "NIN")
    assert cfg["colors"]["magic"] == "#1188cc"
    assert cfg["colors"]["offense"] is None
    assert page._stats_color_pickers.reset_btn.isEnabled()

    # Picking cap color saves only cap color
    page._stats_color_pickers.cap_color_picked.emit("#ddaa22")
    assert ctx.settings.get("stats_cap_color") == "#ddaa22"

    # Reset removes custom colors cleanly and returns to light theme defaults
    page._stats_color_pickers.reset_btn.click()
    assert ctx.settings.get("stats_group_colors") == {}
    assert ctx.settings.get("stats_cap_color") is None
    assert not page._stats_color_pickers.reset_btn.isEnabled()
    assert page._stats_color_pickers.displayed_group_color("magic") == stats_overlay.GROUP_COLORS_LIGHT["magic"]
    assert page._stats_color_pickers.displayed_cap_color() == stats_overlay.CAP_COLOR_LIGHT

    # Toggle enabled, style, labels, size, font, box, see-through
    bar.checkbox.setChecked(True)
    page._stats_style_combo.setCurrentIndex(page._stats_style_combo.findData("cards"))
    page._stats_labels_combo.setCurrentIndex(page._stats_labels_combo.findData("full"))
    page._stats_size_slider.setValue(130)
    for fname in OVERLAY_FONTS:
        assert page._stats_font.findData(fname) >= 0
    page._stats_font.setCurrentIndex(page._stats_font.findData("Georgia"))
    page._stats_box_cb.setChecked(True)
    assert page._stats_see_through_slider.isEnabled()
    page._stats_see_through_slider.setValue(25)

    from vanadiel_nexus.core import overlay_sizes
    assert ctx.settings.get("overlay_size_stats") == 130
    assert ctx.settings.get("stats_size") is None
    assert page._stats_preview.style_name == "cards"
    assert page._stats_preview.labels_mode == "full"
    assert page._stats_preview.size_pct == overlay_sizes.drawn(ctx.settings, "stats")
    assert page._stats_preview.font_family == "Georgia"
    assert page._stats_preview.show_box is True
    assert any("Place in Layout" in b.text() for b in page._stats_stage.findChildren(QPushButton))

    # Per-character row uses nexus.stats_overlay
    char_rows = bar.findChildren(PerCharacterRow)
    assert len(char_rows) == 1
    assert char_rows[0].addon_key == "nexus.stats_overlay"
    char_rows[0].checkboxes["Lyra"].setChecked(False)
    assert ctx.addon_chars.enabled("nexus.stats_overlay", "Lyra") is False

    # Wire line carries style, labels, theme, font, see, box, unset colors as '-'
    assert synced[-1].startswith("stats,NIN,1,cards,full,2,3,parchment,Georgia,111,25,1,-:-:-:-:-:-,-,")

    # Update-addon note
    assert page._stats_update_note.isHidden()
    ctx.bridge.connected = True
    ctx.bridge._sessions = {
        "s1": SimpleNamespace(session_id="s1", key=("kaelen", None), state={"player_name": "Kaelen"}),
    }
    page._on_connection_changed()
    assert not page._stats_update_note.isHidden()
    ctx.bridge._sessions["s1"].state["stats_overlays_protocol"] = 1
    page._on_connection_changed()
    assert page._stats_update_note.isHidden()


def test_stats_layout_editor_drag_swap_keyboard_shared_empty_and_shrink_guard(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page._nexus_bars["stats_overlay"].set_expanded(True)
    ed = page._stats_layout_editor

    # Default NIN layout is 2x3 with 6 stats; all 48 stats are either in grid or available chips
    assert ed.cols_spin.value() == 2
    assert ed.rows_spin.value() == 3
    assert len(ed._cell_widgets) == 6
    placed_ids = {c.stat_id for c in ed._cell_widgets.values() if c.stat_id}
    avail_ids = set(ed._available_chips.keys())
    assert placed_ids | avail_ids == set(stats_overlay.STATS.keys())
    assert len(placed_ids | avail_ids) == 48

    # Grow to 3x4 (all 8 cols & 20 rows supported)
    assert ed.cols_spin.minimum() == 1 and ed.cols_spin.maximum() == 8
    assert ed.rows_spin.minimum() == 1 and ed.rows_spin.maximum() == 20
    ed.cols_spin.setValue(3)
    ed.rows_spin.setValue(4)
    assert ctx.settings.get("stats_columns") == 3
    assert ctx.settings.get("stats_rows") == 4
    assert len(ed._cell_widgets) == 12

    # Drag/drop a stat onto an empty cell moves it
    orig_1_1 = ed._cell_widgets[(1, 1)].stat_id
    ed._on_drop(orig_1_1, 1, 1, 3, 4)
    assert ed._cell_widgets[(1, 1)].stat_id is None
    assert ed._cell_widgets[(3, 4)].stat_id == orig_1_1

    # Drag/drop onto an occupied cell SWAPS the two stats
    stat_a = ed._cell_widgets[(2, 1)].stat_id
    stat_b = ed._cell_widgets[(3, 4)].stat_id
    ed._on_drop(stat_a, 2, 1, 3, 4)
    assert ed._cell_widgets[(3, 4)].stat_id == stat_a
    assert ed._cell_widgets[(2, 1)].stat_id == stat_b

    # Click an unused stat chip places it into the first empty cell (1, 1)
    assert "dt" in ed._available_chips
    ed._available_chips["dt"].click()
    assert ed._cell_widgets[(1, 1)].stat_id == "dt"
    assert "dt" not in ed._available_chips

    # Keyboard: Space picks up (1, 1), Space on (2, 1) swaps them; Delete removes (2, 1)
    qtbot.keyClick(ed._cell_widgets[(1, 1)], Qt.Key_Space)
    assert ed._picked_coord == (1, 1)
    qtbot.keyClick(ed._cell_widgets[(2, 1)], Qt.Key_Space)
    assert ed._picked_coord is None
    assert ed._cell_widgets[(2, 1)].stat_id == "dt"
    assert ed._cell_widgets[(1, 1)].stat_id == stat_b

    # Shift+Right moves/swaps (2, 1) -> (3, 1)
    qtbot.keyClick(ed._cell_widgets[(2, 1)], Qt.Key_Right, Qt.ShiftModifier)
    assert ed._cell_widgets[(3, 1)].stat_id == "dt"
    assert ed._cell_widgets[(2, 1)].stat_id is None

    # Delete removes (3, 1)
    qtbot.keyClick(ed._cell_widgets[(3, 1)], Qt.Key_Delete)
    assert ed._cell_widgets[(3, 1)].stat_id is None
    assert "dt" in ed._available_chips

    # Shrink guard: stat_a sits at (3, 4). Shrinking columns 3 -> 2 triggers prompt!
    # 1) Cancel keeps columns at 3 and stat_a at (3, 4)
    prompts = []
    ed._shrink_prompt = lambda nc, nr, names, can_move, extra: (prompts.append((nc, nr, names, can_move)), "cancel")[1]
    ed.cols_spin.setValue(2)
    assert len(prompts) == 1
    assert prompts[0][0] == 2 and prompts[0][3] is True
    assert stats_overlay.STATS[stat_a].full in prompts[0][2]
    assert ctx.settings.get("stats_columns") == 3
    assert ed.cols_spin.value() == 3
    assert ed._cell_widgets[(3, 4)].stat_id == stat_a

    # 2) "move" relocates stat_a into a free cell inside 2x4 so ZERO stats are lost
    before_set = {c["id"] for c in stats_overlay.read(ctx.settings, "NIN")["cells"]}
    ed._shrink_prompt = lambda nc, nr, names, can_move, extra: "move"
    ed.cols_spin.setValue(2)
    assert ctx.settings.get("stats_columns") == 2
    after_set = {c["id"] for c in stats_overlay.read(ctx.settings, "NIN")["cells"]}
    assert after_set == before_set
    assert stat_a in after_set

    # Shared "*" layout overrides per-job layouts, and turning it OFF brings per-job layouts back
    ed.job_combo.setCurrentIndex(ed.job_combo.findData("PLD"))
    pld_before = [c["id"] for c in stats_overlay.read(ctx.settings, "PLD")["cells"]]
    ed._remove_at(1, 1)
    pld_custom = [c["id"] for c in stats_overlay.read(ctx.settings, "PLD")["cells"]]
    assert len(pld_custom) == len(pld_before) - 1

    ed.job_combo.setCurrentIndex(ed.job_combo.findData("NIN"))
    nin_custom = [c["id"] for c in stats_overlay.read(ctx.settings, "NIN")["cells"]]
    ed.shared_cb.setChecked(True)
    assert "*" in ctx.settings.get("stats_layouts")
    assert [c["id"] for c in stats_overlay.read(ctx.settings, "PLD")["cells"]] == nin_custom

    # Turn shared OFF -> PLD's own custom layout returns intact!
    ed.shared_cb.setChecked(False)
    assert "*" not in ctx.settings.get("stats_layouts")
    assert [c["id"] for c in stats_overlay.read(ctx.settings, "PLD")["cells"]] == pld_custom
    assert [c["id"] for c in stats_overlay.read(ctx.settings, "NIN")["cells"]] == nin_custom

    # Empty layout is a real choice: removing every stat does NOT revert to default_layout
    ed.job_combo.setCurrentIndex(ed.job_combo.findData("WHM"))
    for cell in list(stats_overlay.read(ctx.settings, "WHM")["cells"]):
        ed._remove_at(cell["col"], cell["row"])
    assert ctx.settings.get("stats_layouts")["WHM"] == []
    assert stats_overlay.read(ctx.settings, "WHM")["cells"] == []

    # Reset for this job restores default_layout("WHM")
    ed.reset_btn.click()
    assert len(stats_overlay.read(ctx.settings, "WHM")["cells"]) == len(stats_overlay.default_layout("WHM"))


def test_stats_and_bag_cards_render_cleanly_across_all_nine_themes_and_130_text(ctx, qtbot):
    from PySide6.QtWidgets import QApplication
    from vanadiel_nexus.ui import theme

    app = QApplication.instance()
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    for key in ("combat_parser", "stats_overlay", "bag_overlay"):
        page._nexus_bars[key].set_expanded(True)

    for theme_id in theme.THEMES:
        theme.apply(app, scale=1.3, name=theme_id)
        page.resize(1280, 800)
        page._refresh_all_previews()
        assert page._stats_preview.grab().width() > 0
        assert page._bag_preview.grab().width() > 0
        assert page._parser_preview.grab().width() > 0

    theme.apply(app, scale=1.0, name=theme.DEFAULT_THEME)


def test_new_sliders_dropdowns_and_spinboxes_keep_scroll_protection(ctx, qtbot):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication
    from vanadiel_nexus.ui import keys

    app = QApplication.instance()
    keys.install(app)
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    for key in ("combat_parser", "stats_overlay", "bag_overlay"):
        page._nexus_bars[key].set_expanded(True)

    # Unfocused wheel turns must NOT change slider, combo, or spinbox values
    wheel = lambda w: QWheelEvent(
        QPointF(4, 4), QPointF(4, 4), QPoint(0, 0), QPoint(0, 120),
        Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False,
    )
    for slider in (page._parser_scale_slider, page._stats_size_slider, page._bag_size_slider):
        slider.clearFocus()
        before = slider.value()
        app.sendEvent(slider, wheel(slider))
        assert slider.value() == before
    for combo in (page._stats_style_combo, page._bag_layout_combo, page._stats_layout_editor.job_combo):
        combo.clearFocus()
        before = combo.currentIndex()
        app.sendEvent(combo, wheel(combo))
        assert combo.currentIndex() == before
    for spin in (page._bag_orange_spin, page._stats_layout_editor.cols_spin, page._stats_layout_editor.rows_spin):
        spin.clearFocus()
        before = spin.value()
        app.sendEvent(spin, wheel(spin))
        assert spin.value() == before


def test_removing_or_adding_a_stat_keeps_the_page_and_the_grid_where_they_were(ctx, qtbot):
    """12-25: each removal sent the grid to its last row, so the layout looked wiped."""
    from PySide6.QtWidgets import QScrollArea

    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1300, 900)
    page.show()
    page.activateWindow()
    page._nexus_bars["stats_overlay"].set_expanded(True)
    ed = page._stats_layout_editor
    ed.cols_spin.setValue(4)
    ed.rows_spin.setValue(20)
    grid = ed._grid_scroll.verticalScrollBar()
    qtbot.waitUntil(lambda: grid.maximum() > 200)
    outer = ed.parentWidget()
    while not isinstance(outer, QScrollArea):
        outer = outer.parentWidget()
    outer.ensureWidgetVisible(ed._grid_scroll)
    qtbot.wait(20)
    grid.setValue(0)
    before = outer.verticalScrollBar().value()
    for _ in range(2):   # the second click starts with the focus inside the grid
        cell = next(c for c in ed._cell_widgets.values() if c.stat_id)
        qtbot.mouseClick(cell.remove_btn, Qt.LeftButton)
        qtbot.wait(40)
        assert (grid.value(), outer.verticalScrollBar().value()) == (0, before)

    outer.ensureWidgetVisible(ed._avail_scroll)
    qtbot.wait(20)
    before = outer.verticalScrollBar().value()
    sid, chip = next(iter(ed._available_chips.items()))
    qtbot.mouseClick(chip, Qt.LeftButton)
    qtbot.wait(40)
    assert sid not in ed._available_chips
    assert (grid.value(), outer.verticalScrollBar().value()) == (0, before)


@pytest.mark.parametrize("text_scale", [1.0, 1.3])
@pytest.mark.parametrize("cols, rows", [(4, 4), (2, 12), (8, 20), (1, 1)])
def test_grid_editor_shows_every_row_up_to_twelve(ctx, qtbot, qapp, cols, rows, text_scale):
    """The page used to squeeze the grid to two rows (owner 2026-12-26)."""
    from vanadiel_nexus.ui import theme
    theme.apply(qapp, text_scale)
    try:
        ctx.settings.set("stats_columns", cols)
        ctx.settings.set("stats_rows", rows)
        page = AddonsPage(ctx)
        qtbot.addWidget(page)
        page.resize(1280, 800)
        page.show()
        page._nexus_bars["stats_overlay"].set_expanded(True)
        qtbot.wait(50)
        ed = page._stats_layout_editor
        view = ed._grid_scroll.viewport()
        whole = [c for c in ed._cell_widgets.values()
                 if view.rect().contains(c.rect().translated(c.mapTo(view, c.rect().topLeft())))]
        assert len({c.row for c in whole}) == min(rows, 12)
        assert (ed._grid_scroll.verticalScrollBar().maximum() > 0) is (rows > 12)
        assert ed._avail_scroll.height() == 180
    finally:
        theme.apply(qapp, 1.0)


def test_each_card_has_its_own_menu_switch(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    boxes = (page._stats_menus_cb, page._bag_menus_cb, page._loot_menus_cb)
    assert [box.isChecked() for box in boxes] == [False, False, True]
    for box in boxes:
        box.toggle()
    assert overlay_look.menus_wire_line(ctx.settings) == "menus,1,1,0"
