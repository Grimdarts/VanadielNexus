"""Tests for the redesigned five-zone ItemCard, Compare mode, TableItemDetails, and hover setting."""
import os
import re
from types import MappingProxyType

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QSize, Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QPushButton, QWidget

from vanadiel_nexus.core.equipment_analysis import name_index
from vanadiel_nexus.core.equipment_effects import SourceSnapshot
from vanadiel_nexus.core.item_res import EX_FLAG, Item, RARE_FLAG
from vanadiel_nexus.ui import theme
from vanadiel_nexus.ui.equipment_details import (
    ALL_JOBS_MASK, ItemCard, TableItemDetails, compute_stat_deltas, equipment_service,
    format_jobs, hover_popups_enabled, normalize_bag_name, parse_augments_and_meta,
    place_card, resolve_item_id,
)
from vanadiel_nexus.ui.widgets import Column, DataTable


class FakeSettings:
    def __init__(self, initial=None):
        self._data = dict(initial or {})

    def get(self, key, default=None):
        return self._data.get(key, default)

    def set(self, key, value):
        self._data[key] = value


class FakeContext(QObject):
    windower_changed = Signal(str)
    inventory_changed = Signal()

    def __init__(self, root, settings=None):
        super().__init__()
        self.windower_dir = str(root)
        self.settings = FakeSettings(settings)
        self.inventory_snapshot = {}
        self.opened_urls = []

    def open_url(self, url):
        self.opened_urls.append(url)


TURMS_DESC = 'DEF:95 HP+76 STR+14 DEX+39\nAccuracy+48 Evasion+119\nHaste+3%'
HERC_DESC = 'DEF:79 HP+9 STR+16 DEX+24\nAccuracy+10 Attack+10'
NIRVANA_75_DESC = 'DMG:52 Delay:402\nAvatar: Lv.75'
NIRVANA_119_DESC = 'DMG:217 Delay:402\nAvatar: Lv.119'


@pytest.fixture
def env(qtbot, tmp_path):
    ctx = FakeContext(tmp_path)
    service = equipment_service(ctx)
    items = {
        19005: Item(19005, 'Nirvana', slots=1, jobs=1 << 15, level=75, flags=RARE_FLAG | EX_FLAG, item_level=0),
        21142: Item(21142, 'Nirvana', slots=1, jobs=1 << 15, level=99, flags=RARE_FLAG | EX_FLAG, item_level=119),
        27488: Item(27488, 'Turms Leggings +1', slots=256, jobs=(1 << 6) | (1 << 19) | (1 << 22),
                    level=99, superior_level=3, item_level=119),
        27496: Item(27496, 'Herculean Boots', slots=256, jobs=ALL_JOBS_MASK, level=99,
                    flags=EX_FLAG, item_level=119),
    }
    descs = {
        19005: NIRVANA_75_DESC,
        21142: NIRVANA_119_DESC,
        27488: TURMS_DESC,
        27496: HERC_DESC,
    }
    service.source = SourceSnapshot(str(tmp_path), (), 'fictional-fingerprint-0123456789abcdef',
                                    MappingProxyType(items), MappingProxyType(descs))
    service.names = name_index(service.source.items)
    service.bags = (
        {'id': 0, 'en': 'Inventory', 'equippable': True},
        {'id': 8, 'en': 'Wardrobe', 'equippable': True},
        {'id': 11, 'en': 'Wardrobe 4', 'equippable': True},
    )
    host = QWidget()
    host.resize(900, 600)
    qtbot.addWidget(host)
    host.show()
    yield ctx, service, host
    service.close()


def test_hover_setting_disables_hover_while_explicit_show_still_works(qtbot, env):
    ctx, service, host = env
    table = DataTable([Column('Item', 'name', 200)], name='test-popup')
    table.setParent(host)
    table.resize(400, 200)
    table.set_rows([{'name': 'Nirvana', 'stage': 'iLvl 119 III'}])
    table.show()
    details = TableItemDetails(host, ctx, (table,))

    assert hover_popups_enabled(ctx) is True
    ctx.settings.set('hover_item_popups', False)
    assert hover_popups_enabled(ctx) is False

    # Hovering over row 0 must not start the timer or open the card when disabled.
    rect = table.visualRect(table.model().index(0, 0))
    pos = QPointF(rect.center())
    move = QMouseEvent(QEvent.MouseMove, pos, table.viewport().mapToGlobal(pos.toPoint()),
                       Qt.NoButton, Qt.NoButton, Qt.NoModifier)
    details.eventFilter(table.viewport(), move)
    assert not details.timer.isActive()
    assert not details.card.isVisible()

    # Explicit trigger (button / Alt+I) still opens pinned.
    table.selectRow(0)
    details.show(table)
    assert details.card.isVisible()
    assert details.card.pinned is True
    assert details.card.name.text() == 'Nirvana'
    assert 'DMG:217' in details.card.plain_text()


def test_multi_id_rema_nirvana_resolves_owned_or_ilvl_119(env):
    ctx, service, _host = env
    # Without owned IDs, prefers highest iLvl (119).
    assert resolve_item_id(service, 'Nirvana') == 21142
    # When player owns the Lv 75 stage, prefers the owned ID.
    assert resolve_item_id(service, 'Nirvana', owned_ids=[19005]) == 19005
    # With both owned, prefers the higher iLvl copy.
    assert resolve_item_id(service, 'Nirvana', owned_ids=[19005, 21142]) == 21142


def test_copy_dropdown_hidden_for_zero_or_one_and_shown_for_two_or_more(qtbot, env):
    ctx, service, host = env
    card = ItemCard(host, service)
    qtbot.addWidget(card)
    btn = QPushButton('Open', host)
    btn.show()

    # 0 copies -> hidden
    card.present({'item_id': 27496, 'name': 'Herculean Boots', 'observations': [], 'snapshot_available': True}, btn)
    assert not card.left_col.copies_wrap.isVisible()
    assert 'Not owned' in card.plain_text()

    # 1 copy -> hidden, Wardrobe normalized to Wardrobe 1
    one = {'item_id': 27496, 'bag': 'Wardrobe', 'augments': 'STR+10, Attack+5'}
    card.present({'item_id': 27496, 'name': 'Herculean Boots', 'observed': one, 'observations': [one]}, btn)
    assert not card.left_col.copies_wrap.isVisible()
    assert 'Owned · Wardrobe 1' in card.plain_text()
    assert 'STR+10' in card.plain_text()

    # 2 copies -> visible, switching updates Zone 3
    c1 = {'item_id': 27496, 'bag': 'Wardrobe 4', 'augments': 'Weapon skill damage +4%, STR+10'}
    c2 = {'item_id': 27496, 'bag': 'Storage Slip 09', 'augments': 'Fast Cast+6%'}
    card.present({'item_id': 27496, 'name': 'Herculean Boots', 'observed': c1, 'observations': [c1, c2]}, btn)
    assert card.left_col.copies_wrap.isVisible()
    assert card.copies.count() == 2
    assert 'Weapon skill damage +4%' in card.plain_text()

    card.copies.setCurrentIndex(1)
    assert 'Fast Cast+6%' in card.plain_text()
    assert 'Stored · Storage Slip 09' in card.plain_text()


def test_compare_mode_both_columns_neutral_deltas_and_empty_slot(qtbot, env):
    ctx, service, host = env
    card = ItemCard(host, service)
    qtbot.addWidget(card)
    btn = QPushButton('Compare', host)
    btn.show()

    now_p = {'item_id': 27488, 'name': 'Turms Leggings +1',
             'observed': {'item_id': 27488, 'bag': 'Wardrobe 4'}, 'observations': []}
    swap_p = {'item_id': 27496, 'name': 'Herculean Boots',
              'observed': {'item_id': 27496, 'bag': 'Wardrobe 4', 'augments': 'Attack+1, STR+10'}, 'observations': []}
    card.present_compare(now_p, swap_p, btn, blocker='Used in Ring 1.')

    assert card.isVisible()
    assert card.left_col.isVisible() and card.right_col.isVisible()
    assert card.left_col.banner.text() == 'IN THE SET NOW'
    assert card.right_col.banner.text() == 'SWAPPING IN'
    assert card.delta_strip.isVisible()
    delta_text = card.delta_values.text()
    assert 'DEF' in delta_text and 'Attack' in delta_text
    # Neutral colors only: no red or green in the delta strip stylesheet.
    delta_css = card.delta_values.styleSheet()
    assert theme.SUCCESS not in delta_css and theme.DANGER not in delta_css
    assert theme.TEXT in delta_css
    assert card.blocker_strip.isVisible() and 'Used in Ring 1.' in card.blocker_strip.text()

    # Empty current slot + Planned swap
    card.present_compare({'empty_slot': True, 'empty_message': 'Nothing in this slot'}, swap_p, btn, planned=True)
    assert 'Nothing in this slot' in card.left_col.plain_text()
    assert 'PLANNED' in card.right_col.banner.text()
    assert 'dashed' in card.right_col.styleSheet()
    assert not card.delta_strip.isVisible()


def test_positioning_flips_left_near_right_edge_and_stays_on_secondary_screen():
    available = QRect(1920, 0, 1280, 800)  # secondary monitor to the right
    card_size = QSize(380, 420)

    # Normal anchor on left side -> opens to the right of anchor
    left_anchor = QRect(2020, 150, 140, 32)
    pos = place_card(card_size, left_anchor, available, avoid_right=False)
    assert pos.x() == left_anchor.right() + 12
    assert available.left() + 8 <= pos.x() <= available.right() - card_size.width() - 8

    # Anchor near right edge -> flips to the left of anchor and stays inside available
    right_anchor = QRect(3000, 700, 150, 32)
    pos_flip = place_card(card_size, right_anchor, available, avoid_right=False)
    assert pos_flip.x() == right_anchor.left() - card_size.width() - 12
    assert pos_flip.y() + card_size.height() <= available.bottom() - 8
    assert pos_flip.x() >= available.left() + 8

    # avoid_right=True (Sets right inspector) -> flips left even when room exists on right
    mid_anchor = QRect(2500, 200, 120, 32)
    pos_avoid = place_card(card_size, mid_anchor, available, avoid_right=True)
    assert pos_avoid.x() == mid_anchor.left() - card_size.width() - 12


def test_text_stays_12px_or_larger_at_90_percent_scale(qtbot, env):
    ctx, service, host = env
    ctx.settings.set('text_scale', 0.9)
    card = ItemCard(host, service)
    qtbot.addWidget(card)
    btn = QPushButton('Open', host)
    btn.show()
    card.present({'item_id': 27488, 'name': 'Turms Leggings +1',
                  'observed': {'item_id': 27488, 'bag': 'Wardrobe 4', 'augments': 'STR+5', 'rank': 15}}, btn)

    font_sizes = []
    for widget in card.findChildren(QWidget):
        for match in re.findall(r'font-size:\s*(\d+)px', widget.styleSheet()):
            font_sizes.append(int(match))
    assert font_sizes
    assert min(font_sizes) >= 12


def test_escape_closes_card_and_restores_focus_to_invoker(qtbot, env):
    ctx, service, host = env
    btn = QPushButton('Invoker', host)
    btn.show()
    card = ItemCard(host, service)
    qtbot.addWidget(card)
    card.present({'item_id': 27496, 'name': 'Herculean Boots'}, btn)
    assert card.isVisible()
    qtbot.keyClick(card, Qt.Key_Escape)
    assert not card.isVisible()
    assert btn.hasFocus()


def test_plain_english_no_jargon_and_no_scan_state(qtbot, env):
    ctx, service, host = env
    card = ItemCard(host, service)
    qtbot.addWidget(card)
    btn = QPushButton('Open', host)
    btn.show()

    card.present({'item_id': 27496, 'name': 'Herculean Boots', 'snapshot_available': False}, btn)
    text = card.plain_text()
    assert 'All Jobs' in text
    assert 'No inventory scan yet' in text
    for forbidden in ('Item 27496', 'SOURCE-DESCRIBED', 'Resource fingerprint', 'unreported', "['"):
        assert forbidden not in text

    # Helper sanity checks
    assert normalize_bag_name('Wardrobe') == 'Wardrobe 1'
    assert format_jobs(ALL_JOBS_MASK) == 'All Jobs'
    hdr, lines = parse_augments_and_meta('Path: B, Rank: 20, Accuracy+20', rank='unreported', path=None)
    assert hdr == 'Augments · Path B · Rank 20' and lines == ['Accuracy+20']


def test_settings_hover_toggle_updates_immediately(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv('VN_DATA_DIR', str(tmp_path))
    (tmp_path / 'settings.json').write_text('{"setup_dismissed": true}')
    from tests.conftest import register_for_disposal
    from vanadiel_nexus import __version__
    from vanadiel_nexus.ui.context import AppContext
    from vanadiel_nexus.ui.pages.settings import SettingsPage

    ctx = register_for_disposal(AppContext(__version__))
    page = SettingsPage(ctx)
    qtbot.addWidget(page)
    assert page.hover_popups.isChecked() is True
    assert hover_popups_enabled(ctx) is True

    page.hover_popups.setChecked(False)
    assert ctx.settings.get('hover_item_popups') is False
    assert hover_popups_enabled(ctx) is False

    page.hover_popups.setChecked(True)
    assert ctx.settings.get('hover_item_popups') is True
    assert hover_popups_enabled(ctx) is True


def test_gear_and_guides_payload_builders_skip_non_item_rows(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv('VN_DATA_DIR', str(tmp_path))
    (tmp_path / 'settings.json').write_text('{"setup_dismissed": true}')
    from tests.conftest import register_for_disposal
    from vanadiel_nexus import __version__
    from vanadiel_nexus.ui.context import AppContext
    from vanadiel_nexus.ui.pages.gear import GearPage
    from vanadiel_nexus.ui.pages.guides import GuidesPage

    ctx = register_for_disposal(AppContext(__version__))
    ctx.inventory_snapshot = {
        'Alice': [
            {'item_id': 21142, 'name': 'Nirvana', 'bag': 'Wardrobe', 'count': 1, 'augments': 'Rank: 15'},
        ]
    }
    gear = GearPage(ctx)
    qtbot.addWidget(gear)
    # Rows without an item name or ID have no popup.
    assert gear._item_payload(gear.jse, {'set': 'Artifact'}) is None
    # Weapons row includes owned copy and tracker stage
    wp = gear._item_payload(gear.weapons, {'name': 'Nirvana', 'stage': 'iLvl 119 III', 'progressPct': 100})
    assert wp is not None and wp['observed']['item_id'] == 21142
    assert any('Stage: iLvl 119 III' in msg for _tone, msg in wp['notes'])

    guides = GuidesPage(ctx)
    qtbot.addWidget(guides)
    for bad_state in ('omitted', 'empty', 'unknown'):
        assert guides._item_payload(guides.table, {'state': bad_state, 'item_id': 21142, 'name': 'Nirvana'}) is None
    gp = guides._item_payload(guides.table, {
        'state': 'selected', 'item_id': 21142, 'name': 'Nirvana',
        'status': 'Owned', 'detail': 'In Wardrobe',
    })
    assert gp is not None and gp['observed']['item_id'] == 21142



# --- live checks 2026-11-24 (LC-1 to LC-5) -------------------------------------------------------

def _nirvana_table(host):
    table = DataTable([Column('Item', 'name', 200)], name='lc-popup')
    table.setParent(host)
    table.resize(400, 200)
    table.set_rows([{'name': 'Nirvana'}, {'name': 'Herculean Boots'}])
    table.show()
    return table


def _tooltip_event(table, row):
    from PySide6.QtGui import QHelpEvent
    rect = table.visualRect(table.model().index(row, 0))
    return QHelpEvent(QEvent.ToolTip, rect.center(), table.viewport().mapToGlobal(rect.center()))


def test_lc1_plain_tooltip_skipped_while_item_popups_are_on(qtbot, env):
    """The plain Qt tooltip opened on top of the item popup; with popups on it must not fire on item rows."""
    ctx, service, host = env
    table = _nirvana_table(host)
    details = TableItemDetails(host, ctx, (table,))
    assert details.eventFilter(table.viewport(), _tooltip_event(table, 0)) is True
    ctx.settings.set('hover_item_popups', False)
    assert details.eventFilter(table.viewport(), _tooltip_event(table, 0)) is False


def test_lc2_copy_picker_says_which_copy_and_has_a_visible_switch(qtbot, env):
    ctx, service, host = env
    card = ItemCard(host, service)
    qtbot.addWidget(card)
    btn = QPushButton('Open', host)
    btn.show()
    c1 = {'item_id': 27496, 'bag': 'Wardrobe 4', 'augments': 'STR+10'}
    c2 = {'item_id': 27496, 'bag': 'Wardrobe 4', 'augments': 'Fast Cast+6%'}
    card.present({'item_id': 27496, 'name': 'Herculean Boots', 'observed': c1, 'observations': [c1, c2]}, btn)
    col = card.left_col
    assert col.copies_switch.isVisible() and col.copies_switch.text() == '▾'
    assert '1 of 2' in col.copies_label.text()
    col.copies.setCurrentIndex(1)
    assert '2 of 2' in col.copies_label.text()


def test_lc3_alt_i_pins_the_popup_on_screen_not_the_selected_row(qtbot, env):
    ctx, service, host = env
    table = _nirvana_table(host)
    details = TableItemDetails(host, ctx, (table,))
    table.selectRow(1)                                   # keyboard selection: Herculean Boots
    details.show(table, table._row_at(table.model().index(0, 0)), transient=True)   # hover: Nirvana
    assert details.card.isVisible() and not details.card.pinned
    details.alt_i(table)
    assert details.card.pinned and details.card.name.text() == 'Nirvana'
    details.card.invalidate()
    details.alt_i(table)                                 # no popup showing: opens the selected row, as before
    assert details.card.pinned and details.card.name.text() == 'Herculean Boots'


def test_lc4_f6_switches_between_pinned_popup_and_page(qtbot, env):
    ctx, service, host = env
    btn = QPushButton('Invoker', host)
    btn.show()
    card = ItemCard(host, service)
    qtbot.addWidget(card)
    card.present({'item_id': 27496, 'name': 'Herculean Boots'}, btn)
    assert card.pinned and 'F6' in card.hint.text()
    card.focus_page()
    assert card.isVisible() and btn.hasFocus()
    assert card.focus_card() is True
    card.invalidate()
    assert card.focus_card() is False                    # nothing pinned: F6 on the page does nothing


def test_lc5_pinned_popup_survives_page_refreshes_and_hover_one_does_not(qtbot, env):
    ctx, service, host = env
    table = _nirvana_table(host)
    details = TableItemDetails(host, ctx, (table,))
    table.selectRow(0)
    details.show(table)
    assert details.card.pinned
    table.selectRow(1)
    table.set_rows([{'name': 'Nirvana'}])                # model reset
    ctx.inventory_changed.emit()
    ctx.windower_changed.emit('x')
    assert details.card.isVisible()
    details.card.invalidate()
    details.show(table, table._row_at(table.model().index(0, 0)), transient=True)
    table.set_rows([{'name': 'Nirvana'}])
    assert not details.card.isVisible()


def test_p1_item_card_2x2_stat_grid_set_bonus_and_inventory_popup(qtbot, env):
    from vanadiel_nexus.ui.equipment_details import group_item_stats

    desc = (
        'DEF:157 HP+87 MP+91 STR+34 DEX+34\n'
        'Accuracy+64 Attack+64 Haste+3%\n'
        'Magic Accuracy+64 "Magic Atk. Bonus"+54\n'
        '"Refresh"+4 Damage taken -14%\n'
        'Set: Increases Accuracy,\n'
        'Ranged Accuracy, and Magic Accuracy'
    )
    groups = group_item_stats(desc)
    assert any(k == 'DEF' and v == '157' for k, v in groups['base'])
    assert any(k == 'Accuracy' and v == '+64' for k, v in groups['combat'])
    assert any('Magic' in k for k, _v in groups['magic'])
    assert any('Refresh' in k or 'Damage taken' in k for k, _v in groups['utility'])
    assert groups['set_bonus'] == ['Set: Increases Accuracy, Ranged Accuracy, and Magic Accuracy']

    ctx, service, host = env
    card = ItemCard(host, service)
    qtbot.addWidget(card)
    btn = QPushButton('Open', host)
    btn.show()
    card.present({'item_id': 27488, 'name': 'Turms Leggings +1',
                  'observed': {'item_id': 27488, 'bag': 'Wardrobe 4'}}, btn)
    assert card.left_col.stat_grid_wrap.isVisible()
    assert 'base' in card.left_col.stat_cards
    assert 'combat' in card.left_col.stat_cards
    assert card.left_col.icon_box.isVisible()
    assert card.left_col.icon_box.text() == 'FEET'


def test_p1_inventory_page_wires_item_popup(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv('VN_DATA_DIR', str(tmp_path))
    (tmp_path / 'settings.json').write_text('{"setup_dismissed": true}')
    from tests.conftest import register_for_disposal
    from vanadiel_nexus import __version__
    from vanadiel_nexus.ui.context import AppContext
    from vanadiel_nexus.ui.pages.inventory import InventoryPage

    ctx = register_for_disposal(AppContext(__version__))
    ctx.inventory_snapshot = {
        'Smalls': [
            {'item_id': 27488, 'name': 'Turms Leggings +1', 'bag': 'Wardrobe 2', 'count': 1, 'augments': ''},
        ]
    }
    page = InventoryPage(ctx)
    qtbot.addWidget(page)
    assert hasattr(page, 'item_details')
    page.table.selectRow(0)
    payload = page._item_payload(page.table, page.table.selected_row())
    assert payload is not None
    assert payload['name'] == 'Turms Leggings +1'
    assert payload['observed']['bag'] == 'Wardrobe 2'

