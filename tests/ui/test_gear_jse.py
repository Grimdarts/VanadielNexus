"""S11: the JSE armor tab lists every piece with the tier from the scan; the player's notes survive."""
import os

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')


def make_page(tmp_path, monkeypatch):
    monkeypatch.setenv('VN_DATA_DIR', str(tmp_path))
    (tmp_path / 'settings.json').write_text('{"setup_dismissed": true}')
    from tests.conftest import register_for_disposal
    from vanadiel_nexus import __version__
    from vanadiel_nexus.ui.context import AppContext
    from vanadiel_nexus.ui.pages.gear import GearPage
    ctx = register_for_disposal(AppContext(__version__))
    return ctx, GearPage


def test_every_piece_listed_with_the_scanned_tier_and_old_notes_kept(qtbot, tmp_path, monkeypatch):
    from vanadiel_nexus.core.jse_armor import catalog
    ctx, GearPage = make_page(tmp_path, monkeypatch)
    fuseau = catalog()['RDM']['Empyrean']['Legs']['ids']
    ctx.inventory_snapshot = {'Main': [{'character': 'Main', 'item_id': fuseau['+2'][0], 'name': 'Leth. Fuseau +2',
                                        'bag': 'Wardrobe 7', 'count': 1}]}
    ctx.bridge.state = {'player_name': 'Main'}
    # Early hand-typed record: says +3 (wrong) and has a note; and one record that names no piece
    ctx.db.data['jse_by_job']['RDM'] = [
        {'id': 'old1', 'set': 'Empy', 'slot': 'Legs', 'name': 'Lethargy Fuseau +3', 'tier': '+3', 'mats': 'Done?'},
        {'id': 'old2', 'set': 'Odyssey', 'slot': 'Head', 'name': 'Something', 'tier': '', 'mats': 'keep me'}]
    ctx.set_job('RDM')
    page = GearPage(ctx)
    qtbot.addWidget(page)
    rows = {r['id']: r for r in page.jse.model_.rows}
    assert len(rows) == 16                                   # 15 pieces + the typed record that names no piece
    legs = rows['rdm-empyrean-legs']
    assert (legs['tier'], legs['location'], legs['mats']) == ('+2', 'Wardrobe 7', 'Done?')   # the scan wins
    assert rows['rdm-af-head']['tier'] == 'None'
    assert rows['old2']['mats'] == 'keep me'
    assert page.jse_source.text() == "Tiers come from Main's last inventory scan."
    assert page.add_btn.isHidden()
    assert '1 owned' in page.count.text()
    # Editing notes on a game piece saves them by piece; the old record is left as it was
    page._note(legs).update(mats='Need 25 Gallimaufry')
    ctx.save_db()
    page.refresh()
    assert {r['id']: r for r in page.jse.model_.rows}['rdm-empyrean-legs']['mats'] == 'Need 25 Gallimaufry'
    assert ctx.db.data['jse_by_job']['RDM'][0]['tier'] == '+3'


def test_no_scan_says_how_to_get_one(qtbot, tmp_path, monkeypatch):
    ctx, GearPage = make_page(tmp_path, monkeypatch)
    ctx.inventory_snapshot = {}
    page = GearPage(ctx)
    qtbot.addWidget(page)
    assert '//vn scan' in page.jse_source.text()
    assert len(page.jse.model_.rows) == 330                  # All jobs: 22 jobs x 15 pieces


def test_armor_item_column_uses_disk_cached_icon_without_repaint_io(qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    from vanadiel_nexus.core import item_icon_dat, item_icons
    from vanadiel_nexus.core.jse_armor import catalog

    ctx, GearPage = make_page(tmp_path, monkeypatch)
    ctx.windower_dir = str(tmp_path / 'Windower')
    ctx.set_job('RDM')
    item_id = catalog()['RDM']['Empyrean']['Legs']['ids']['+2'][0]
    ctx.inventory_snapshot = {'Aster': [
        {'character': 'Aster', 'item_id': item_id, 'bag': 'Wardrobe', 'count': 1},
    ]}
    ctx.bridge.state = {'player_name': 'Aster'}
    cache = tmp_path / 'item-icons'
    cache.mkdir()
    image = QImage(32, 32, QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.cyan)
    assert image.save(str(cache / f'{item_id}.bmp'))
    monkeypatch.setattr(item_icon_dat, '_cache_dir', lambda: cache)
    monkeypatch.setattr(item_icon_dat, '_find_install', lambda: None)
    page = GearPage(ctx)
    qtbot.addWidget(page)

    def unexpected_io(*_args):
        pytest.fail('a table role lookup tried to resolve an icon again')

    monkeypatch.setattr(item_icons, 'icon_path', unexpected_io)
    model = page.jse.model_
    row = next(i for i, r in enumerate(model.rows) if r['item_id'] == item_id)
    col = next(i for i, c in enumerate(model.columns) if c.title == 'Item')
    index = model.index(row, col)
    for _ in range(2):
        icon = model.data(index, Qt.DecorationRole)
        assert not icon.isNull() and icon.width() == 24
    assert model.data(index, Qt.DisplayRole) == model.rows[row]['name']
    assert model.data(model.index((row + 1) % model.rowCount(), col), Qt.DecorationRole) is None


def test_weapons_tab_shows_owned_weapons_and_your_plans(qtbot, tmp_path, monkeypatch):
    from vanadiel_nexus.core.prema_weapons import find
    from vanadiel_nexus.ui.forms import FormDialog
    ctx, GearPage = make_page(tmp_path, monkeypatch)
    nirvana = find('Nirvana')['stages'][-1][0]
    ctx.inventory_snapshot = {'Main': [{'character': 'Main', 'item_id': nirvana, 'name': 'Nirvana',
                                        'bag': 'Wardrobe', 'count': 1}]}
    ctx.bridge.state = {'player_name': 'Main'}
    ctx.db.data['rema_weapons'] = [
        {'id': 'r1', 'name': 'Nirvana', 'type': 'Mythic', 'job': 'SMN', 'stage': 'iLvl 119 III', 'progressPct': 100,
         'detail': 'Garland of Bliss'},
        {'id': 'r2', 'name': 'Tizona', 'type': 'Mythic', 'job': 'BLU', 'stage': 'iLvl 119 III', 'detail': 'x'}]
    page = GearPage(ctx)
    qtbot.addWidget(page)
    page.tabs.setCurrentIndex(1)
    rows = {r['name']: r for r in page.weapons.model_.rows}
    assert rows['Nirvana']['stage'] == 'Owned · iLvl 119 III' and rows['Nirvana']['detail'] == 'Garland of Bliss'
    assert rows['Tizona']['stage'] == 'Not owned · iLvl 119 III'
    assert page.add_btn.text() == 'Add weapon' and not page.add_btn.isHidden()
    # Only the job's weapons when a job is picked
    ctx.set_job('SMN')
    assert [r['name'] for r in page.weapons.model_.rows] == ['Nirvana']
    # Add weapon: picks from the game's list for this job and saves it as a plan
    monkeypatch.setattr(FormDialog, 'ask', staticmethod(
        lambda _parent, _title, fields, _defaults: {'pick': next(o for o in fields[0].options if o.startswith('Claustrum')),
                                                    'detail': 'Someday'}))
    page._add()
    rows = {r['name']: r for r in page.weapons.model_.rows}
    assert rows['Claustrum']['stage'] == 'Not owned' and rows['Claustrum']['detail'] == 'Someday'
    assert ctx.db.data['rema_weapons'][-1]['job'] == 'SMN'


def test_a_damaged_notes_entry_doesnt_break_the_page(qtbot, tmp_path, monkeypatch):
    ctx, GearPage = make_page(tmp_path, monkeypatch)
    ctx.db.data['jse_notes'] = ['not', 'a', 'dict']
    page = GearPage(ctx)
    qtbot.addWidget(page)
    assert len(page.jse.model_.rows) == 330 and ctx.db.data['jse_notes'] == {}

def test_owned_weapon_edit_opens_the_notes_dialog(qtbot, tmp_path, monkeypatch):
    from vanadiel_nexus.core.prema_weapons import find
    from vanadiel_nexus.ui.forms import FormDialog

    ctx, GearPage = make_page(tmp_path, monkeypatch)
    weapon_id = find('Excalibur')['stages'][-1][0]
    ctx.inventory_snapshot = {'Adventurer': [
        {'character': 'Adventurer', 'item_id': weapon_id, 'name': 'Excalibur', 'bag': 'Wardrobe 1'},
    ]}
    ctx.bridge.state = {'player_name': 'Adventurer'}
    page = GearPage(ctx)
    qtbot.addWidget(page)
    page.tabs.setCurrentIndex(1)
    page.weapons.selectRow(0)
    assert page.weapons.selected_row()['name'] == 'Excalibur'

    dialogs = []
    monkeypatch.setattr(FormDialog, 'ask', staticmethod(
        lambda _parent, title, fields, _defaults: dialogs.append((title, [field.key for field in fields]))))

    page._edit()
    assert dialogs == [('Notes for Excalibur', ['detail', 'progressPct', 'materials', 'rp'])]


def test_scanned_level_99_weapon_does_not_inherit_an_item_level_119_label(qtbot, tmp_path, monkeypatch):
    from vanadiel_nexus.core.prema_weapons import find

    ctx, GearPage = make_page(tmp_path, monkeypatch)
    weapon_id = next(item_id for item_id, stage in find('Excalibur')['stages'] if stage == 'Level 99')
    ctx.inventory_snapshot = {'Adventurer': [
        {'character': 'Adventurer', 'item_id': weapon_id, 'name': 'Excalibur', 'bag': 'Safe'},
    ]}
    ctx.bridge.state = {'player_name': 'Adventurer'}
    ctx.db.data['rema_weapons'] = [
        {'id': 'plan', 'name': 'Excalibur', 'type': 'Relic', 'job': 'RDM',
         'stage': 'iLvl 119 III', 'detail': 'Complete the upgrade'},
    ]
    page = GearPage(ctx)
    qtbot.addWidget(page)
    page.tabs.setCurrentIndex(1)
    row, = page.weapons.model_.rows
    assert row['item_id'] == weapon_id
    assert row['detail'] == 'Complete the upgrade'
    assert row['stage'] == 'Owned · Level 99'


def test_armor_wardrobe_number_is_readable_at_130_percent(qtbot, qapp, tmp_path, monkeypatch):
    from PySide6.QtCore import QRect
    from PySide6.QtWidgets import QStyle, QStyleOptionViewItem
    from vanadiel_nexus.core.jse_armor import catalog
    from vanadiel_nexus.ui import theme

    ctx, GearPage = make_page(tmp_path, monkeypatch)
    item_id = catalog()['RDM']['AF']['Head']['ids']['+3'][0]
    ctx.inventory_snapshot = {'Adventurer': [
        {'character': 'Adventurer', 'item_id': item_id, 'name': 'Atrophy Chapeau +3', 'bag': 'Wardrobe 3'},
    ]}
    ctx.bridge.state = {'player_name': 'Adventurer'}
    ctx.set_job('RDM')
    original_style, original_font = qapp.styleSheet(), qapp.font()
    try:
        theme.apply(qapp, 1.3)
        page = GearPage(ctx)
        qtbot.addWidget(page)
        page.resize(1300, 900)
        page.show()
        qapp.processEvents()
        table = page.jse
        row = next(i for i in range(table.proxy.rowCount()) if table.proxy.index(i, 5).data() == 'Wardrobe 3')
        index = table.proxy.index(row, 5)
        option = QStyleOptionViewItem()
        option.initFrom(table)
        table.itemDelegateForIndex(index).initStyleOption(option, index)
        option.rect = QRect(0, 0, table.columnWidth(index.column()), table.rowHeight(row))
        text_rect = table.style().subElementRect(QStyle.SE_ItemViewItemText, option, table)
        assert option.fontMetrics.horizontalAdvance('Wardrobe 3') <= text_rect.width()
    finally:
        qapp.setStyleSheet(original_style)
        qapp.setFont(original_font)


def test_s14_next_step_and_materials_come_from_the_upgrade_guide(qtbot, tmp_path, monkeypatch):
    from vanadiel_nexus.core import jse_upgrades
    ctx, GearPage = make_page(tmp_path, monkeypatch)
    stages = jse_upgrades.piece('RDM', 'Empyrean', 'Legs')['stages']
    old = next(s for s in stages if s['result']['name'] == "Estoqueur's Fuseau +1")['result']['item_id']
    ctx.inventory_snapshot = {'Main': [
        {'character': 'Main', 'item_id': old, 'name': "Estq. Fuseau +1", 'bag': 'Mog Safe', 'count': 1},
        {'character': 'Main', 'item_id': 4067, 'name': "Rem's Tale Ch.4", 'bag': 'Satchel', 'count': 4}]}
    ctx.bridge.state = {'player_name': 'Main'}
    ctx.db.data['jse_notes'] = {'rdm-empyrean-legs': {'mats': 'Complete (Sortie +3 Unlocked)', 'materials': []}}
    ctx.set_job('RDM')
    page = GearPage(ctx)
    qtbot.addWidget(page)
    rows = {r['id']: r for r in page.jse.model_.rows}
    legs = rows['rdm-empyrean-legs']
    assert (legs['tier'], legs['name']) == ('Old', "Estoqueur's Fuseau +1")
    assert legs['next_step'].startswith('Reforge to Lethargy Fuseau')
    assert legs['mats'] == 'Complete (Sortie +3 Unlocked)'              # the old note is kept, as a note
    tale = next(m for m in legs['materials'] if m['name'] == "Rem's Tale Ch.4")
    assert tale['need'] == 10
    # the table shows the guide's step, not the old note
    from PySide6.QtCore import Qt
    model = page.jse.model_
    col = [c for c in range(model.columnCount()) if model.headerData(c, Qt.Horizontal, Qt.DisplayRole) == 'Next step'][0]
    index = page.jse.model_.index(page.jse.model_.rows.index(legs), col)
    assert page.jse.model_.data(index).startswith('Reforge to Lethargy Fuseau')
    # the side panel shows the step, the old note under Your notes, and a clickable material
    page.guide.show_row(legs)
    texts = [w.text() for w in page.guide.body.findChildren(type(page.count))]
    assert 'Your notes' in texts and 'Complete (Sortie +3 Unlocked)' in texts
    assert any('Lethargy Fuseau' in t for t in texts) and 'Or instead' in texts
    assert page.guide.source_btn.isVisibleTo(page.guide)
    menu = page.guide._material_menu(tale)
    labels = [a.text() for a in menu.actions()]
    assert '4 in Main · Satchel' in labels
    assert any(t.startswith('Open on') for t in labels)
    # Edit on a piece with a guide stage only asks for your notes
    dialogs = []
    monkeypatch.setattr('vanadiel_nexus.ui.pages.gear.FormDialog.ask',
                        lambda _p, title, fields, _row: dialogs.append([f.key for f in fields]))
    monkeypatch.setattr(page.jse, 'selected_row', lambda: legs)
    page._edit()
    assert dialogs == [['mats']]
