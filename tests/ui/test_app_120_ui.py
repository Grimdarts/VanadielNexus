"""Contract v1.4 UI: the schema-driven two-tab GearSwap settings dialog, "New set…" and the Sets page wiring
(mock v1.4 reader for settings; the real 1.1.0 reader for New set…)."""
import os
import shutil
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QListWidget, QSpinBox  # noqa: E402

pytest.importorskip('lupa')

from vanadiel_nexus.core import (controls_edit, framework_adapter, framework_install, framework_read,  # noqa: E402
                                 settings_edit as se)
from vanadiel_nexus.ui import framework_dialogs  # noqa: E402
from vanadiel_nexus.ui.framework_dialogs import FrameworkSettingsDialog, NewSetDialog  # noqa: E402
from tests.core import v14_mock  # noqa: E402

TIER1 = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'tier1'


def reader(profile_dir, expected=None):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


@pytest.fixture
def v14_profile(tmp_path):
    folder = tmp_path / 'profile'
    folder.mkdir()
    (folder / 'Settings.lua').write_bytes(v14_mock.V14_SETTINGS.replace(
        b'THF = {lockstyle = 12}', b'THF = {lockstyle = 12, features = {kiting = {engaged = true}}}'))
    return v14_mock.make_reader(stale=('WAR',))(str(folder))['response']


def dialog_for(qtbot, response, gate=v14_mock.FEATURES, job='RDM'):
    jobs = response['profile']['jobs']
    values = {j: {'lockstyle': response['jobs'][j].get('lockstyle'), 'macros': response['jobs'][j].get('macros')}
              for j in jobs}
    dialog = FrameworkSettingsDialog('Fictional', response['features'], gate, jobs, values, job,
                                     view=se.settings_view(response))
    qtbot.addWidget(dialog)
    return dialog


def test_the_shared_tab_is_generated_from_the_schema(qtbot, v14_profile):
    dialog = dialog_for(qtbot, v14_profile)
    assert dialog.tabs.count() == 2 and dialog.tabs.tabText(0) == 'Shared' and dialog.tabs.tabText(1) == 'RDM'
    spec, source = dialog.fields[('dw_receiver', 'source')]
    assert isinstance(source, QComboBox) and [source.itemText(i) for i in range(source.count())] == \
        ['Off', 'GearInfo', 'HasteInfo']
    assert isinstance(dialog.fields[('dw_receiver', 'timeout')][1], QDoubleSpinBox)
    assert isinstance(dialog.fields[('enchantment', 'allowed_items')][1], QListWidget)
    assert ('moonshade', 'tp_bonus') not in dialog.fields                     # maps stay in Settings.lua
    assert isinstance(dialog.switches[('kiting', 'engaged')], QCheckBox)
    assert dialog.switches[('kiting', 'engaged')].text() == 'Kiting set while engaged too'
    assert dialog.fields[('dw_receiver', 'source')][1].toolTip().startswith('Off uses your manual DW tier')
    assert dialog.edits() == []


def test_shared_and_job_changes_become_settings_edits(qtbot, v14_profile):
    dialog = dialog_for(qtbot, v14_profile)
    dialog.fields[('dw_receiver', 'source')][1].setCurrentText('HasteInfo')
    items = dialog.fields[('enchantment', 'allowed_items')][1]
    items.item(1).setCheckState(Qt.Checked)                                      # adds 26164
    rdm = dialog.job_fields
    assert isinstance(rdm[('rdm', 'enspell_tp_ceiling')][1], QSpinBox)
    rdm[('rdm', 'enspell_tp_ceiling')][1].setValue(700)
    rdm[('aftermath', 'weapon_ids')][1].setText('20515, 21001')
    sleep = dialog.mode_combos['SleepMode']
    assert sleep.itemText(0) == 'Framework default (Normal)' and sleep.currentData() == 'Normal'
    sleep.setCurrentIndex(sleep.findData('Duration'))
    dialog.mode_combos['EnspellMode'].setCurrentIndex(dialog.mode_combos['EnspellMode'].findData('Fencer'))
    dialog.job_combo.setCurrentText('THF')                                        # state is kept per job
    assert dialog.tabs.tabText(1) == 'THF' and ('thf', 'sata_feint') in dialog.job_fields
    dialog.job_fields[('thf', 'sata_feint')][1].setChecked(True)
    dialog.mode_combos['TH'].setCurrentIndex(dialog.mode_combos['TH'].findData('SATA'))
    dialog.job_combo.setCurrentText('RDM')
    assert dialog.job_fields[('rdm', 'enspell_tp_ceiling')][1].value() == 700
    edits = dialog.edits()
    assert se.SettingsEdit('feature', ('dw_receiver', 'source'), 'HasteInfo') in edits
    assert se.SettingsEdit('feature', ('enchantment', 'allowed_items'), [28540, 26164]) in edits
    assert se.SettingsEdit('job_feature', ('rdm', 'enspell_tp_ceiling'), 700, 'RDM') in edits
    assert se.SettingsEdit('job_feature', ('aftermath', 'weapon_ids'), [20515, 21001], 'RDM') in edits
    assert se.SettingsEdit('default_mode', ('SleepMode',), 'Duration', 'RDM') in edits
    assert se.SettingsEdit('default_mode', ('EnspellMode',), 'Fencer', 'RDM') in edits
    assert se.SettingsEdit('job_feature', ('thf', 'sata_feint'), True, 'THF') in edits
    assert se.SettingsEdit('default_mode', ('TH',), 'SATA', 'THF') in edits
    sleep = dialog.mode_combos['SleepMode']          # the RDM form was rebuilt when the job changed back
    sleep.setCurrentIndex(0)                                                      # back to the framework default
    assert se.SettingsEdit('default_mode', ('SleepMode',), None, 'RDM') in dialog.edits()


def test_a_job_that_overrides_a_shared_setting_is_marked(qtbot, v14_profile):
    dialog = dialog_for(qtbot, v14_profile, job='THF')
    note = dialog.override_notes[('kiting', 'engaged')]
    assert not note.isHidden() and 'THF sets its own value' in note.text()
    dialog.job_combo.setCurrentText('RDM')
    assert note.isHidden()


def test_ungated_records_job_tabs_and_modes_are_hidden(qtbot, v14_profile):
    dialog = dialog_for(qtbot, v14_profile, gate={'kiting', 'lockstyle'})
    assert set(dialog.fields) == {('kiting', 'movement_detect'), ('kiting', 'engaged')}
    assert dialog.job_box.isHidden() and dialog.modes_box.isHidden()
    assert not dialog.macro_box.isHidden() and not dialog.book_spin.isEnabled()


def test_stale_jobs_are_named_in_plain_words(qtbot, v14_profile):
    dialog = dialog_for(qtbot, v14_profile)
    texts = [w.text() for w in dialog.features_box.findChildren(type(dialog.macro_note))]
    assert any('also has settings for WAR' in t and 'skips them' in t for t in texts)


def test_change_labels_read_as_player_words():
    assert framework_dialogs.change_label('features.dw_receiver.source') == 'Dual Wield tier from'
    assert framework_dialogs.change_label('COR default RollMode') == 'COR: default roll mode'
    assert framework_dialogs.change_label('RDM features.rdm.enspell_tp_ceiling') == (
        'RDM: Swap Enspell weapons at or below this TP')
    assert framework_dialogs.change_label('THF lockstyle') == 'THF lockstyle'


# ---- New set dialog -----------------------------------------------------------------------------------------

def test_new_set_dialog_groups_filters_and_returns_the_path(qtbot):
    choices = [('Idle', ('idle', 'Town'), 'idle.Town', 'Idle in a town.'),
               ('Utility', ('utility', 'Kiting'), 'utility.Kiting', 'Kiting toggle on.'),
               ('Utility', ('utility', 'PhalanxReceived'), 'utility.PhalanxReceived', 'While a party member…')]
    dialog = NewSetDialog('RDM', choices)
    qtbot.addWidget(dialog)
    assert dialog.tree.topLevelItemCount() == 2 and dialog.choice() is None and not dialog.create_btn.isEnabled()
    assert dialog.select_path(('utility', 'Kiting'))
    assert dialog.choice() == ('utility', 'Kiting') and dialog.create_btn.isEnabled()
    assert dialog.applies.text() == 'Used: Kiting toggle on.'
    dialog.search.setText('phalanx')
    assert dialog.tree.topLevelItem(0).isHidden() and not dialog.tree.topLevelItem(1).isHidden()
    dialog.select_all_btn.click()
    assert dialog.choices() == [('utility', 'Kiting'), ('utility', 'PhalanxReceived')]
    dialog.clear_all_btn.click()
    assert dialog.choices() == [] and not dialog.create_btn.isEnabled()
    dialog.search.clear()
    dialog.select_all_btn.click()
    assert dialog.choices() == [path for _group, path, _name, _applies in choices]
    assert dialog.create_btn.text() == 'Review 3 sets…'


# ---- Sets page ----------------------------------------------------------------------------------------------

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
    (tmp_path / 'roaming').mkdir()
    framework_install.install(str(windower), ctx.data_dir, profile_id='tier1', character='Fictional', server=123,
                              jobs=('THF', 'RDM'), source_dir=str(source), appdata=str(tmp_path / 'roaming'),
                              read_profile=reader)
    ctx.windower_dir = str(windower)
    ctx.bridge.state = {}
    ctx.inventory_snapshot = {'Fictional': []}
    monkeypatch.setattr(ctx, 'snapshot_server', lambda _character: 123)
    profile = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'tier1'
    result = reader(str(profile))
    view = SetsPage(ctx)
    qtbot.addWidget(view)
    view.read = framework_adapter.to_job_read(result['response'], 'Fictional', 'THF', 'NIN', str(profile), '',
                                              result['files'])
    view.messages, view.requests = [], []
    monkeypatch.setattr(view, 'info', lambda title, text: view.messages.append((title, text)))
    monkeypatch.setattr(view, 'status', lambda text: view.messages.append(('status', text)))
    monkeypatch.setattr(view, 'request', lambda force=False: view.requests.append(force))
    monkeypatch.setattr(view, '_settle_journal', lambda: True)
    monkeypatch.setattr(view, '_settings_reader', reader)
    view.profile = profile
    yield view
    dispose_qobject(ctx)


def picking(path):
    def run(dialog):
        if isinstance(dialog, NewSetDialog):
            assert dialog.select_path(path)
        return QDialog.Accepted
    return run


def test_new_set_creates_an_empty_set_reloads_and_selects_it(page, monkeypatch):
    sets_file = page.profile / 'Sets' / 'THF.lua'
    before = sets_file.read_bytes()
    monkeypatch.setattr(page, '_run_dialog', picking(('utility', 'Doom')))
    assert page.open_new_set()
    assert b"path = {'utility', 'Doom'}, slots = {}" in sets_file.read_bytes() and sets_file.read_bytes() != before
    assert page.requests == [True] and page._select_after_read == 'sets.utility.Doom'
    message = page._action_notice.text()
    assert 'Created utility.Doom in Sets/THF.lua' in message and '//gs reload' in message
    response = reader(str(page.profile))['response']
    assert any(tuple(r['path']) == ('utility', 'Doom') and r.get('definition_id')
               for r in response['jobs']['THF']['destinations'])


def test_new_set_sends_apply_now_to_a_running_game_on_that_job(page, monkeypatch):
    sent = []
    live = SimpleNamespace(main='THF', sub='NIN', profile_id='tier1', character='Fictional', server=123,
                           session_nonce='n1', fresh=True)
    monkeypatch.setattr(page, '_live_for', lambda _profile: live)
    monkeypatch.setattr(controls_edit, 'send_apply_now', lambda bridge, l, **kw: sent.append(kw) or True)
    monkeypatch.setattr(page, '_run_dialog', picking(('idle', 'Defensive')))
    assert page.open_new_set()
    [request] = sent
    assert request['revision'].startswith('ps-rev-1:')
    assert any('Sent to the game (Apply Now)' in m for _t, m in page.messages)


def test_new_set_cancel_and_refusal_write_nothing(page, monkeypatch):
    sets_file = page.profile / 'Sets' / 'THF.lua'
    before = sets_file.read_bytes()
    monkeypatch.setattr(page, '_run_dialog', lambda dialog: QDialog.Rejected)
    assert not page.open_new_set()
    from vanadiel_nexus.core import framework_edit
    monkeypatch.setattr(framework_edit, 'plan_destination_fills', lambda *a, **k: framework_edit.Refusal('Not now.'))
    monkeypatch.setattr(page, '_run_dialog', picking(('utility', 'Doom')))
    assert not page.open_new_set()
    assert ("Can't create this set", 'Not now.') in page.messages and sets_file.read_bytes() == before


def test_new_set_says_so_when_every_declared_set_exists(page, monkeypatch):
    from vanadiel_nexus.core import framework_edit
    monkeypatch.setattr(framework_edit, 'free_destinations', lambda info: [])
    assert not page.open_new_set()
    assert page.messages[-1][0] == 'New set' and 'already exists' in page.messages[-1][1]


def test_settings_save_through_the_page_with_a_v14_reader(page, monkeypatch):
    settings = page.profile / 'Settings.lua'
    settings.write_bytes(v14_mock.V14_SETTINGS)
    mock = v14_mock.make_reader()
    monkeypatch.setattr(page, '_settings_reader', mock)
    monkeypatch.setattr(framework_read, 'installed_features', lambda _w: set(v14_mock.FEATURES))
    shown = []

    def run(dialog):
        if isinstance(dialog, FrameworkSettingsDialog):
            dialog.job_combo.setCurrentText('RDM')
            combo = dialog.mode_combos['SleepMode']
            combo.setCurrentIndex(combo.findData('Duration'))
            dialog.fields[('dw_receiver', 'source')][1].setCurrentText('GearInfo')
        else:
            shown.append(dialog)
        return QDialog.Accepted
    monkeypatch.setattr(page, '_run_dialog', run)
    assert page.open_framework_settings(), page.messages
    text = settings.read_bytes()
    assert b"SleepMode = 'Duration'" in text and b"source = 'GearInfo'" in text
    after = mock(str(page.profile))['response']
    assert after['jobs']['RDM']['default_modes'] == {'SleepMode': 'Duration'}


def test_protections_show_without_a_gate_and_only_written_ones_can_change(qtbot, tmp_path):
    folder = tmp_path / 'protected'
    folder.mkdir()
    (folder / 'Settings.lua').write_bytes(v14_mock.V14_SETTINGS.replace(
        b'    shared = {\n', b'    shared = {\n        protections = {doom_hold = true},\n'))
    response = v14_mock.make_reader()(str(folder))['response']
    dialog = dialog_for(qtbot, response, gate={'kiting'})                # protections need no manifest feature
    boxes = dialog.protection_fields
    assert set(boxes) == {('ammo_guard',), ('buff_cancel',), ('crisis_defense',), ('doom_hold',),
                          ('buff_cancel', 'monomi')}
    assert boxes[('doom_hold',)].isEnabled() and boxes[('doom_hold',)].text() == 'Hold your Doom set while doomed'
    assert not boxes[('crisis_defense',)].isEnabled() and boxes[('crisis_defense',)].isChecked()
    assert not boxes[('buff_cancel', 'monomi')].isChecked()                  # its schema default
    assert dialog.edits() == []
    boxes[('doom_hold',)].setChecked(False)
    assert dialog.edits() == [se.SettingsEdit('protection', ('doom_hold',), False)]
    assert framework_dialogs.change_label('protections.buff_cancel.monomi') == 'Also cancel Sneak before Monomi: Ichi'


def test_a_110_view_shows_no_protections_group(qtbot):
    dialog = FrameworkSettingsDialog('Fictional', {'kiting': {'engaged': False}}, {'kiting'}, ['THF'], {})
    qtbot.addWidget(dialog)
    assert dialog.protection_fields == {}


def test_new_set_dialog_fits_narrow_at_130_percent(qtbot, qapp):
    from vanadiel_nexus.ui import theme

    theme.apply(qapp, 1.3)
    try:
        dialog = NewSetDialog('RDM', [('Utility', ('utility', 'RefreshReceived'),
                                       'Refresh Received', 'While a party member casts Refresh on you.')])
        qtbot.addWidget(dialog)
        dialog.resize(380, 430)
        dialog.show()
        qapp.processEvents()
        assert dialog.width() == 380
        for button in (dialog.select_all_btn, dialog.clear_all_btn, dialog.create_btn, dialog.cancel_btn):
            assert button.isVisible() and button.width() >= button.sizeHint().width()
        dialog.close()
    finally:
        theme.apply(qapp, 1.0)


def test_new_set_creates_multiple_guide_less_sets_in_one_write(page, monkeypatch):
    paths = [('idle', 'Town'), ('utility', 'Kiting'), ('utility', 'RefreshReceived')]
    result = reader(str(page.profile))
    page.read = framework_adapter.to_job_read(result['response'], 'Fictional', 'RDM', 'NIN', str(page.profile), '',
                                              result['files'])

    def run(dialog):
        if isinstance(dialog, NewSetDialog):
            for path in paths:
                assert dialog.select_path(path)
        return QDialog.Accepted

    monkeypatch.setattr(page, '_run_dialog', run)
    assert page.open_new_set()
    response = reader(str(page.profile))['response']
    job = response['jobs']['RDM']
    assert set(paths) <= {tuple(row['path']) for row in job['destinations'] if row.get('definition_id')}
    assert page.requests == [True]
    assert page._select_after_read == 'sets.idle.Town'


def test_auto_build_preview_identifies_an_empty_set(page):
    from vanadiel_nexus.core.framework_edit import DestinationFill

    fill = DestinationFill(('utility', 'Weakness'), empty=True)
    _, _, preview = page.fill_preview([fill], [], None, skip_ambiguous=True)
    assert preview[1] == [('New empty set utility.Weakness', ['Add gear to this empty set on the Sets page.'])]


def test_open_job_file_and_search_hint_point_at_the_sets_file(page):
    # I29 (live test 2026-12-12): a Nexus set opened the 5-line starter and the hint searched for sets.<path>.
    from vanadiel_nexus.ui.pages.sets import framework_location
    info = page.read.framework
    path = info.path_by_definition['maxTP']
    sets_file, line, search = framework_location(page.read, path, 'ear2')
    assert Path(sets_file) == page.profile / 'Sets' / 'THF.lua' and Path(sets_file).is_file()
    assert line == 18 and search == 'maxTP = {'
    assert search in Path(sets_file).read_text(encoding='utf-8').splitlines()[line - 1]
    # I36: the staged swap's line under Owned replacements names the same place.
    from vanadiel_nexus.ui.pages.sets import framework_location_text
    assert framework_location_text(page.read, path, 'ear2') == 'THF.lua, line 18 · search for maxTP = {'
    assert framework_location_text(page.read, 'sets.nothing.Here', 'head') == 'THF.lua'
    # A slot the set doesn't name points at the set's own line; an unknown set still opens the Sets file.
    assert framework_location(page.read, path, 'feet')[1] == 18
    assert framework_location(page.read, 'sets.nothing.Here', 'head') == (str(page.profile / 'Sets' / 'THF.lua'),
                                                                          None, None)
