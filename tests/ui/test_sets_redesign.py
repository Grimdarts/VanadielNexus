"""Tests for S40 Sets right side redesign (P9 tabbed inspector, P10 4-column Compare Swaps)."""
from PySide6.QtWidgets import QBoxLayout

from tests.ui.test_sets_page import setup  # noqa: F401 (pytest fixture)
from vanadiel_nexus.ui.equipment_analyzer import stat_group_for
from vanadiel_nexus.ui.pages.sets import SetsPage


def test_stat_group_for_categorizes_into_four_columns():
    assert stat_group_for(('master', 'defense', 'flat')) == 'base'
    assert stat_group_for(('master', 'hp', 'flat')) == 'base'
    assert stat_group_for(('master', 'accuracy', 'flat')) == 'combat'
    assert stat_group_for(('master', 'haste', 'percent')) == 'combat'
    assert stat_group_for(('master', 'magic_accuracy', 'flat')) == 'magic'
    assert stat_group_for(('master', 'fast_cast', 'percent')) == 'magic'
    assert stat_group_for(('pet', 'accuracy', 'flat')) == 'magic'
    assert stat_group_for(('master', 'refresh', 'flat')) == 'utility'
    assert stat_group_for(('master', 'dt', 'percent')) == 'utility'


def test_p9_p10_tabbed_inspector_and_responsive_compare_layout(qtbot, setup):
    ctx, _reader = setup
    page = SetsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1920, 1080)
    page.show()
    page.on_shown()
    qtbot.waitUntil(lambda: not page._busy and page.read is not None, timeout=5000)

    # Materialize analyzer + equipment_tabs
    _ = page.analyzer
    page._layout_mode()

    # P10: wide window (1920x1080) places Compare Swaps beside the gear grid
    assert page.grid_compare_layout.direction() == QBoxLayout.LeftToRight

    # Narrow window (1280x800) stacks Compare Swaps under the gear grid
    page.resize(1280, 800)
    qtbot.waitUntil(lambda: page.grid_compare_layout.direction() == QBoxLayout.TopToBottom, timeout=2000)

    # P9: Tabbed inspector hidden until a slot is selected, then shows Replacements | Slot Details & Lua
    assert page.panel_tabs.count() == 2
    assert page.panel_tabs.tabText(0) == 'Replacements'
    assert page.panel_tabs.tabText(1).replace('&&', '&') == 'Slot Details & Lua'
    assert page.panel_tabs.isHidden()

    page._cell_clicked('head')
    assert not page.panel_tabs.isHidden()
    assert page.panel_slot.text() == 'Head'
    assert not page.replacement_list.isHidden()
    assert not page.open_file_btn.isHidden()
