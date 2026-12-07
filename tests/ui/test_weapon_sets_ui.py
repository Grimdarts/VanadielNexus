"""S4/S5 (2026-12-07): the Sets page's Weapon Sets ▾ menu (new, rename, delete) and the toolbar at 130%."""
import os
import shutil
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtWidgets import QDialog  # noqa: E402

pytest.importorskip('lupa')

from vanadiel_nexus.core import framework_adapter, framework_install, framework_read, set_manager  # noqa: E402
from vanadiel_nexus.core import weapon_sets  # noqa: E402
from vanadiel_nexus.core.item_res import SLOT_BITS, Item  # noqa: E402
from vanadiel_nexus.ui import guide_fill  # noqa: E402
from vanadiel_nexus.ui.weapon_set_dialogs import NewWeaponSetDialog, RenameWeaponSetDialog  # noqa: E402

TIER1 = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'tier1'
THF = 6
MAIN, SUB = 1 << SLOT_BITS['main'], 1 << SLOT_BITS['sub']
ITEMS = {
    21: Item(21, 'Testknife', category='Weapon', slots=MAIN | SUB, jobs=1 << THF, skill=2),
    22: Item(22, 'Testsword', category='Weapon', slots=MAIN | SUB, jobs=1 << THF, skill=3),
    23: Item(23, 'Testbuckler', category='Armor', slots=SUB, jobs=1 << THF, shield_size=1),
}


def reader(profile_dir, expected=None):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


def row(item_id):
    return {'item_id': item_id, 'name': ITEMS[item_id].en, 'bag': 'Wardrobe', 'bag_id': 8, 'augments': '',
            'count': 1}


GAME = set_manager.GameData(dict(ITEMS), {i.en.casefold(): [i.id] for i in ITEMS.values()}, {'THF': THF},
                            {'inventory': 'Inventory', 'wardrobe': 'Wardrobe'})


@pytest.fixture
def page(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv('VN_DATA_DIR', str(tmp_path / 'data'))
    from tests.conftest import dispose_qobject
    from vanadiel_nexus import __version__
    from vanadiel_nexus.ui.context import AppContext
    from vanadiel_nexus.ui.pages.sets import SetsPage
    ctx = AppContext(__version__)
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    source = tmp_path / 'source'
    (source / 'Sets').mkdir(parents=True)
    for name in ('Equipment.lua', 'Hotkeys.lua', 'Settings.lua', 'Sets/THF.lua', 'Sets/RDM.lua'):
        shutil.copyfile(TIER1 / name, source / name)
    (source / 'Hotkeys.lua').write_text(
        "return { schema = 1, kind = 'hotkeys', shared = { ['^f3'] = {command = 'ps.weapon', args = {'Knife'}} }, "
        "jobs = {} }", encoding='utf-8')
    (tmp_path / 'roaming').mkdir()
    framework_install.install(str(windower), ctx.data_dir, profile_id='tier1', character='Fictional', server=123,
                              jobs=('THF', 'RDM'), source_dir=str(source), appdata=str(tmp_path / 'roaming'),
                              read_profile=reader)
    ctx.windower_dir = str(windower)
    ctx.bridge.state = {}
    ctx.inventory_snapshot = {'Fictional': [row(21), row(22), row(23)]}
    monkeypatch.setattr(ctx, 'snapshot_server', lambda _character: 123)
    monkeypatch.setattr(set_manager.GameData, 'load', classmethod(lambda cls, _w: GAME))
    profile = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'tier1'
    view = SetsPage(ctx)
    qtbot.addWidget(view)

    def reread():
        result = reader(str(profile))
        view.read = framework_adapter.to_job_read(result['response'], 'Fictional', 'THF', 'NIN', str(profile), '',
                                                  result['files'])
    reread()
    view.reread = reread
    view.messages, view.requests = [], []
    view.confirms = []
    monkeypatch.setattr(view, 'info', lambda title, text: view.messages.append((title, text)))
    monkeypatch.setattr(view, 'status', lambda text: view.messages.append(('status', text)))
    monkeypatch.setattr(view, 'request', lambda force=False: view.requests.append(force))
    monkeypatch.setattr(view, '_settle_journal', lambda: True)
    monkeypatch.setattr(view, '_settings_reader', reader)
    view.profile = profile
    yield view
    dispose_qobject(ctx)


def answering(page, *, name='', main=None, sub=None, rename=''):
    def run(dialog):
        if isinstance(dialog, NewWeaponSetDialog):
            dialog.name.setText(name)
            for combo, wanted in ((dialog.main, main), (dialog.sub, sub)):
                if wanted:
                    index = next(i for i in range(combo.count())
                                 if combo.itemData(i) is not None and combo.itemData(i).row['name'] == wanted)
                    combo.setCurrentIndex(index)
            assert dialog.next_btn.isEnabled(), dialog.problem()
        elif isinstance(dialog, RenameWeaponSetDialog):
            dialog.name.setText(rename)
            assert dialog.next_btn.isEnabled()
        elif isinstance(dialog, guide_fill.ConfirmFillDialog):
            page.confirms.append(dialog)
        return QDialog.Accepted
    return run


def test_new_weapon_set_from_the_page(page, monkeypatch):
    sets_file = page.profile / 'Sets' / 'THF.lua'
    monkeypatch.setattr(page, '_run_dialog', answering(page, name='Knife', main='Testknife', sub='Testsword'))
    assert page.open_new_weapon_set()
    text = sets_file.read_bytes()
    assert b"path = {'weapons', 'Knife'}, slots = {main = 'Testknife', sub = 'Testsword'}" in text
    assert page._select_after_read == 'sets.weapons.Knife' and page.requests == [True]
    assert any(t == 'status' and 'Made Weapon Set Knife in Sets/THF.lua' in m for t, m in page.messages)


def test_rename_and_delete_from_the_page_warn_about_a_named_hotkey(page, monkeypatch):
    sets_file = page.profile / 'Sets' / 'THF.lua'
    monkeypatch.setattr(page, '_run_dialog', answering(page, name='Knife', main='Testknife'))
    assert page.open_new_weapon_set()
    page.reread()
    monkeypatch.setattr(page, '_run_dialog', answering(page, rename='Dagger'))
    assert page.open_rename_weapon_set('Knife')
    assert b"path = {'weapons', 'Dagger'}" in sets_file.read_bytes()
    assert b"'Knife'}" not in sets_file.read_bytes().split(b'definitions')[1]
    page.reread()
    assert page.open_delete_weapon_set('Dagger')
    assert b"'weapons', 'Dagger'" not in sets_file.read_bytes()
    assert any(t == 'status' and 'Deleted Weapon Set Dagger' in m for t, m in page.messages)


def test_hotkey_that_picks_a_set_by_name_is_found(page):
    assert weapon_sets.hotkeys_for(str(page.profile), 'THF', 'Knife') == ['Ctrl+F3']
    assert weapon_sets.hotkeys_for(str(page.profile), 'THF', 'Other') == []


def test_rename_without_a_selection_says_so(page):
    assert not page.open_rename_weapon_set()
    assert page.messages[-1] == ('Rename Weapon Set', 'Select a Weapon Set in the list first.')


def test_dialog_checks_the_name_and_shows_dual_wield(qtbot):
    rows = [row(21), row(22), row(23)]
    dialog = NewWeaponSetDialog('THF', rows, GAME, taken=['Knife'])
    qtbot.addWidget(dialog)
    assert not dialog.next_btn.isEnabled()
    dialog.name.setText('knife')
    assert 'already a Weapon Set' in dialog.name_note.text()
    dialog.name.setText('Default')
    assert 'Default is the step' in dialog.name_note.text()
    dialog.name.setText('Swords')
    dialog.main.setCurrentIndex(next(i for i in range(dialog.main.count())
                                     if dialog.main.itemData(i) and dialog.main.itemData(i).row['name'] == 'Testsword'))
    assert dialog.next_btn.isEnabled()
    assert dialog.dual.text().startswith('No: there is no off-hand weapon')
    dialog.sub.setCurrentIndex(next(i for i in range(dialog.sub.count())
                                    if dialog.sub.itemData(i) and dialog.sub.itemData(i).row['name'] == 'Testknife'))
    assert dialog.dual.text().startswith('Yes: this set dual wields')
    dialog.only.setChecked(True)
    assert not dialog.next_btn.isEnabled()      # tick a subjob first
    dialog.subjob_boxes['NIN'].setChecked(True)
    assert dialog.next_btn.isEnabled() and dialog.result_values()[4] == ('NIN',)
    assert 'on /NIN.' in dialog.dual.text()


def test_sets_toolbar_wraps_at_130_percent_in_a_narrow_window(page, qapp):
    from vanadiel_nexus.ui import theme

    theme.apply(qapp, 1.3)
    try:
        for button in (page.fill_btn, page.gs_settings_btn, page.new_set_btn, page.weapon_btn):
            button.show()
        page.resize(640, 700)
        page.show()
        for _ in range(3):
            qapp.processEvents()
        buttons = (page.reload_btn, page.fill_btn, page.gs_settings_btn, page.new_set_btn, page.weapon_btn)
        for button in buttons:
            assert button.isVisible() and button.width() >= button.sizeHint().width(), button.text()
            right = button.mapTo(page.toolbar, button.rect().topRight()).x()
            assert right <= page.toolbar.width(), button.text()
        assert len({b.mapTo(page.toolbar, b.rect().topLeft()).y() for b in buttons}) > 1   # wrapped
    finally:
        theme.apply(qapp, 1.0)
