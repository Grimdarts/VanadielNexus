"""S11: the JSE armor tab lists every piece with the tier from the scan; the player's notes survive."""
import os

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
