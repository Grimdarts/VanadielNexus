"""P6: JSE Necklace & Sortie Earring block and detail panel on the JSE & PREMA page."""
import os

from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import QLabel, QProgressBar

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')


def _make_page(tmp_path, monkeypatch, windower_dir=''):
    monkeypatch.setenv('VN_DATA_DIR', str(tmp_path))
    import json
    (tmp_path / 'settings.json').write_text(
        json.dumps({'setup_dismissed': True, 'windower_dir': str(windower_dir)}),
        encoding='utf-8',
    )
    from tests.conftest import register_for_disposal
    from vanadiel_nexus import __version__
    from vanadiel_nexus.ui.context import AppContext
    from vanadiel_nexus.ui.jse_accessories_block import clear_icon_cache
    from vanadiel_nexus.ui.pages.gear import GearPage
    clear_icon_cache()
    ctx = register_for_disposal(AppContext(__version__))
    return ctx, GearPage


def _panel_texts(panel) -> list[str]:
    return [lab.text() for lab in panel.body.findChildren(QLabel)]


def _save_png(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    pm = QPixmap(32, 32)
    pm.fill(QColor('#22D3EE'))
    assert pm.save(str(path), 'PNG')


def test_neck_rank7_and_plus1_earring_and_character_switching(qtbot, tmp_path, monkeypatch):
    ctx, GearPage = _make_page(tmp_path, monkeypatch)
    ctx.inventory_snapshot = {
        'Smalls': [
            {
                'item_id': 25441, 'name': "Duelist's Torque", 'bag': 'Wardrobe', 'count': 1,
                'jse_neck': {'rank': 7, 'path': 'A', 'rp_earned': 120},
            },
            {
                'item_id': 25445, 'name': 'Leth. Earring +1', 'bag': 'Wardrobe 2', 'count': 1,
                'jse_earring_augments': ['Accuracy+11', 'Mag. Acc.+11', '"Fast Cast"+3'],
            },
            {'item_id': 9875, 'name': 'Heroism Crystal', 'bag': 'Satchel', 'count': 42},
            {'item_id': 9876, 'name': 'Heroism Aggregate', 'bag': 'Satchel', 'count': 8},
        ],
        'Tiny': [],
    }
    ctx.bridge.state = {'player_name': 'Smalls'}
    ctx.set_job('RDM')

    page = GearPage(ctx)
    qtbot.addWidget(page)

    block = page.accessories_block
    assert block.title_label.text() == 'RDM · JSE Necklace & Earring · Smalls'
    assert block.neck_card.name_label.text() == "Duelist's Torque"
    assert block.neck_card.status_pill.text() == 'Normal · R7/15'
    assert block.neck_card.location_label.text() == 'Wardrobe 1'
    assert '220 RP to R8' in block.neck_card.detail_label.text()
    assert '4,910 to cap' in block.neck_card.detail_label.text()

    assert block.earring_card.name_label.text() == 'Leth. Earring +1'
    assert block.earring_card.status_pill.text() == '+1'
    assert block.earring_card.location_label.text() == 'Wardrobe 2'
    assert 'Accuracy+11' in block.earring_card.detail_label.text()

    # Neck is selected by default when a job is picked and no armor row is selected.
    assert page.detail_stack.currentWidget() is page.accessory_panel
    assert block.selected_kind() == 'neck'
    assert page.accessory_panel.tier_pills['NQ'].text() == 'Normal (Owned)'
    assert page.accessory_panel.tier_pills['+1'].text() == '+1'
    assert page.accessory_panel.tier_pills['+2'].text() == '+2'
    texts = _panel_texts(page.accessory_panel)
    assert 'Rank 7 / 15' in texts
    assert any('1,040 / 5,950 RP' in t and '220 RP to Rank 8' in t for t in texts)
    assert '42 owned' in texts and '8 owned' in texts
    assert any('Dls. Torque +1' in t for t in texts)
    bars = page.accessory_panel.body.findChildren(QProgressBar)
    assert len(bars) == 1 and bars[0].value() == 17

    # Click the earring card: detail panel shows exact Windower augment order and +2 next step.
    block.earring_card.clicked.emit('earring')
    assert block.selected_kind() == 'earring'
    assert page.accessory_panel.tier_pills['+1'].text() == '+1 (Owned)'
    ear_texts = _panel_texts(page.accessory_panel)
    idx_acc = ear_texts.index('Accuracy+11')
    idx_macc = ear_texts.index('Mag. Acc.+11')
    idx_fc = ear_texts.index('"Fast Cast"+3')
    assert idx_acc < idx_macc < idx_fc
    assert any('Leth. Earring +2' in t for t in ear_texts)
    assert any('Old Case +2' in t for t in ear_texts)

    # Switch to Tiny (owns nothing): zero bleed from Smalls.
    tiny_idx = page.character_combo.findText('Tiny')
    assert tiny_idx >= 0
    page.character_combo.setCurrentIndex(tiny_idx)
    page._character_picked(tiny_idx)
    assert block.title_label.text() == 'RDM · JSE Necklace & Earring · Tiny'
    assert block.neck_card.status_pill.text() == 'Not owned'
    assert block.earring_card.status_pill.text() == 'Not owned'
    assert block.neck_card.location_label.text() == 'Not in scanned bags'
    tiny_texts = _panel_texts(page.accessory_panel)
    assert any('Not owned on Tiny.' in t for t in tiny_texts)


def test_unknown_rank_rp_and_earring_augments_never_guess(qtbot, tmp_path, monkeypatch):
    ctx, GearPage = _make_page(tmp_path, monkeypatch)
    ctx.inventory_snapshot = {
        'Alice': [
            # Unaugmented / undecoded neck -> rank=None, path=None, rp_to_next=None, rp_to_cap=None
            {'item_id': 25441, 'name': "Duelist's Torque", 'bag': 'Inventory', 'jse_neck': {}},
            # Earring with unresolved diagnostic only -> augment_lines=None
            {
                'item_id': 25444, 'name': 'Lethargy Earring', 'bag': 'Wardrobe 3',
                'jse_earring_augments': ['System: 1 ID: 1676 Val: 0'],
            },
        ],
    }
    ctx.bridge.state = {'player_name': 'Alice'}
    ctx.set_job('RDM')

    page = GearPage(ctx)
    qtbot.addWidget(page)

    block = page.accessories_block
    assert 'unknown' in block.neck_card.status_pill.text().lower()
    assert 'unknown' in block.neck_card.detail_label.text().lower()
    neck_texts = _panel_texts(page.accessory_panel)
    assert any('Rank unknown' in t for t in neck_texts)
    assert any('Path unknown' in t and 'Remaining RP: unknown' in t for t in neck_texts)
    assert any('Oboro' in t for t in neck_texts)
    # Never fake a 0% progress bar when rank/RP is unknown.
    assert page.accessory_panel.body.findChildren(QProgressBar) == []

    # Legacy snapshot with known rank 13 but unknown partial RP: still no faked RP bar.
    ctx.inventory_snapshot['Alice'][0] = {
        'item_id': 25442, 'name': 'Dls. Torque +1', 'bag': 'Wardrobe 4', 'augments': 'Rank 13, Path: A',
    }
    ctx.inventory_changed.emit()
    assert block.neck_card.status_pill.text() == '+1 · R13/20'
    assert 'unknown' in block.neck_card.detail_label.text().lower()
    legacy_texts = _panel_texts(page.accessory_panel)
    assert 'Rank 13 / 20' in legacy_texts
    assert any('Remaining RP: unknown' in t for t in legacy_texts)
    assert page.accessory_panel.body.findChildren(QProgressBar) == []

    # Earring with unresolved lines reports "unknown", never a guess.
    block.earring_card.clicked.emit('earring')
    assert 'unknown' in block.earring_card.detail_label.text().lower()
    ear_texts = _panel_texts(page.accessory_panel)
    assert 'Augments: unknown' in ear_texts


def test_capped_plus2_and_multiple_copies_keep_observations_together(qtbot, tmp_path, monkeypatch):
    ctx, GearPage = _make_page(tmp_path, monkeypatch)
    ctx.inventory_snapshot = {
        'Alice': [
            {
                'item_id': 25443, 'name': 'Dls. Torque +2', 'bag': 'Wardrobe 1',
                'jse_neck': {'rank': 25, 'path': 'A', 'rp_earned': 0},
            },
            {
                'item_id': 25445, 'name': 'Leth. Earring +1', 'bag': 'Mog Safe 2',
                'jse_earring_augments': ['Accuracy+11', 'Mag. Acc.+11'],
            },
            {
                'item_id': 25445, 'name': 'Leth. Earring +1', 'bag': 'Wardrobe 6',
                'jse_earring_augments': ['Accuracy+15', 'Mag. Acc.+15'],
            },
            {
                'item_id': 25444, 'name': 'Lethargy Earring', 'bag': 'Satchel',
                'jse_earring_augments': ['Accuracy+7'],
            },
        ],
    }
    ctx.bridge.state = {'player_name': 'Alice'}
    ctx.set_job('RDM')

    page = GearPage(ctx)
    qtbot.addWidget(page)

    assert page.accessories_block.neck_card.status_pill.text() == '+2 · R25/25'
    bars = page.accessory_panel.body.findChildren(QProgressBar)
    assert len(bars) == 1 and bars[0].value() == 100
    neck_texts = _panel_texts(page.accessory_panel)
    assert any('0 RP remaining' in t for t in neck_texts)
    assert 'Highest tier (+2) owned.' in neck_texts
    assert 'RP & Augment Materials' not in neck_texts

    # Earring has 3 total copies across NQ and +1: both tiers marked and every copy listed.
    assert page.accessories_block.earring_card.copies_label.text() == '3 copies'
    page.accessories_block.earring_card.clicked.emit('earring')
    assert page.accessory_panel.tier_pills['NQ'].text() == 'Normal ✓'
    assert page.accessory_panel.tier_pills['+1'].text() == '+1 (Owned)'
    ear_texts = _panel_texts(page.accessory_panel)
    assert any('Mog Safe 2' in t for t in ear_texts)
    assert any('Wardrobe 6' in t for t in ear_texts)
    assert any('Satchel' in t for t in ear_texts)
    assert 'Accuracy+11' in ear_texts and 'Accuracy+15' in ear_texts and 'Accuracy+7' in ear_texts


def test_icons_load_from_equipviewer_and_refresh_on_inventory_and_windower_changes(qtbot, tmp_path, monkeypatch):
    windower = tmp_path / 'Windower4'
    icons_32 = windower / 'addons' / 'equipviewer' / 'icons' / '32'
    icons_48 = windower / 'addons' / 'equipviewer' / 'icons' / '48'
    _save_png(icons_32 / '25441.png')
    _save_png(icons_48 / '25441.png')
    _save_png(icons_32 / '25445.png')
    _save_png(icons_48 / '25445.png')

    ctx, GearPage = _make_page(tmp_path, monkeypatch, windower_dir=windower)
    ctx.inventory_snapshot = {'Alice': []}
    ctx.bridge.state = {'player_name': 'Alice'}
    ctx.set_job('RDM')

    page = GearPage(ctx)
    qtbot.addWidget(page)

    # Even before owning, catalog NQ neck icon loads while missing NQ earring (25444) falls back to EAR badge.
    assert page.accessories_block.neck_card.has_icon is True
    assert page.accessories_block.earring_card.has_icon is False
    assert page.accessories_block.earring_card.icon_label.text() == 'EAR'
    assert page.accessory_panel.has_icon is True

    # Live inventory_changed signal brings in +1 earring (25445) -> icon loads immediately.
    ctx.inventory_snapshot['Alice'] = [
        {
            'item_id': 25445, 'name': 'Leth. Earring +1', 'bag': 'Wardrobe 1',
            'jse_earring_augments': ['Accuracy+12'],
        },
    ]
    ctx.inventory_changed.emit()
    assert page.accessories_block.earring_card.has_icon is True
    assert page.accessories_block.earring_card.status_pill.text() == '+1'

    # Switching Windower dir to a folder without icons falls back cleanly.
    other = tmp_path / 'OtherWindower'
    other.mkdir()
    ctx.set_windower_dir(str(other))
    assert page.accessories_block.neck_card.has_icon is False
    assert page.accessories_block.neck_card.icon_label.text() == 'NECK'


def test_selection_coordination_all_jobs_weapons_tab_and_item_payload(qtbot, tmp_path, monkeypatch):
    ctx, GearPage = _make_page(tmp_path, monkeypatch)
    ctx.inventory_snapshot = {
        'Alice': [
            {
                'item_id': 25441, 'name': "Duelist's Torque", 'bag': 'Wardrobe 1', 'count': 1,
                'jse_neck': {'rank': 7, 'path': 'A', 'rp_earned': 120},
            },
        ],
    }
    ctx.bridge.state = {'player_name': 'Alice'}
    ctx.set_job('RDM')

    page = GearPage(ctx)
    qtbot.addWidget(page)

    # Clicking an armor row switches right panel back to GuidePanel and deselects accessory cards.
    page.jse.selectRow(0)
    assert page.detail_stack.currentWidget() is page.guide
    assert page.accessories_block.selected_kind() == ''

    # Clicking the neck card switches right panel back to JseAccessoryDetailPanel and clears table selection.
    page.accessories_block.neck_card.clicked.emit('neck')
    assert page.detail_stack.currentWidget() is page.accessory_panel
    assert page.jse.selected_row() is None

    # Accessory item payload works for Item details.
    payload = page._accessory_item_payload('neck')
    assert payload is not None
    assert payload['item_id'] == 25441
    assert payload['observed']['item_id'] == 25441
    assert any('Rank 7 / 15' in msg for _tone, msg in payload['notes'])

    # Switching to All jobs collapses accessory cards to the hint and returns right panel to guide.
    page.job_combo.setCurrentText('All jobs')
    assert page.accessories_block.cards_wrap.isHidden()
    assert not page.accessories_block.empty_hint.isHidden()
    assert page.detail_stack.currentWidget() is page.guide

    # Back to RDM, then Weapons tab hides accessories block (different stack page) and uses guide panel.
    page.job_combo.setCurrentText('RDM')
    assert page.detail_stack.currentWidget() is page.accessory_panel
    page.tabs.setCurrentIndex(1)
    assert page.detail_stack.currentWidget() is page.guide
