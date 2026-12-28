"""Contract v1.3 dialogs: GearSwap settings (Tier 1 switches + Lockstyle & Macros) and Use owned item."""
from pathlib import Path
import re
import shutil
from types import SimpleNamespace

from vanadiel_nexus.core import framework_read
from vanadiel_nexus.core import settings_edit as se
from vanadiel_nexus.ui import theme
from vanadiel_nexus.ui.framework_dialogs import LABELS, RECORD_TITLES, FrameworkSettingsDialog, OverlayItemDialog

FEATURES = {'town_idle': True, 'kiting': {'movement_detect': False, 'engaged': False},
            'sleep_wakeup': {'enabled': False, 'hp_floor': 300, 'cancel_stoneskin': True},
            'transport_lock': {'enabled': False, 'window': 180}, 'moonshade': {'enabled': True, 'threshold': 2750}}



def test_framework_setting_names_have_dialog_labels(tmp_path, qtbot):
    gearswap = Path(__file__).resolve().parents[2] / 'gearswap'
    wording = gearswap / 'PlayerSystem/core/wording.lua'
    table = wording.read_text(encoding='utf-8').split('local setting_names={', 1)[1].split('}', 1)[0]
    keys = set(re.findall(r"^\s*(\w+)=", table, flags=re.MULTILINE))
    assert 'unpack' in keys
    assert keys <= ({path[-1] for path in LABELS.keys()} | RECORD_TITLES.keys())
    for path in (('unpack', 'enabled'), ('rdm', 'quick_magic'), ('blm', 'quick_magic')):
        assert path in LABELS

    profile = tmp_path / 'profile'
    shutil.copytree(gearswap / 'examples', profile)
    jobs = se.JOB_CODES
    (profile / 'Profile.lua').write_text(
        "return {kind='profile',schema=1,profile_id='wording',character='Testchar',server=28,"
        f"created_by='nexus',framework_version='1.2.24',jobs={{{','.join(repr(job) for job in jobs)}}}}}",
        encoding='utf-8',
    )
    response = framework_read.run({'profile_dir': str(profile)})['response']
    assert response['ok'], response['diagnostics']
    gate = framework_read.manifest_features((gearswap / 'PlayerSystem/manifest.lua').read_bytes())
    view = se.settings_view(response)
    dialog = FrameworkSettingsDialog('Testchar', response['features'], gate, jobs, {}, current_job='BLM', view=view)
    qtbot.addWidget(dialog)
    shown = set()
    for job in jobs:
        dialog.job_combo.setCurrentText(job)
        shown.update(path for path in dialog.job_fields if path[0] == job.lower())
        assert dialog.job_box.title() == f'{job} settings'
    assert {('blm', 'spaekona_mpp'), ('drg', 'high_tp')} <= shown
    assert shown <= LABELS.keys(), sorted(shown - LABELS.keys())


def test_emergency_hp_ws_fields_follow_job_and_installed_manifest(tmp_path, qtbot):
    gearswap = Path(__file__).resolve().parents[2] / 'gearswap'
    profile = tmp_path / 'profile'
    shutil.copytree(gearswap / 'examples', profile)
    jobs = se.JOB_CODES
    (profile / 'Profile.lua').write_text(
        "return {kind='profile',schema=1,profile_id='fictional',character='Testchar',server=28,"
        f"created_by='nexus',framework_version='1.4.7',jobs={{{','.join(repr(job) for job in jobs)}}}}}",
        encoding='utf-8',
    )
    response = framework_read.run({'profile_dir': str(profile)})['response']
    assert response['ok'], response['diagnostics']
    gate = framework_read.manifest_features((gearswap / 'PlayerSystem/manifest.lua').read_bytes())
    view = se.settings_view(response)
    enabled, hpp = ('emergency_hp_ws', 'enabled'), ('emergency_hp_ws', 'hpp')
    dialog = FrameworkSettingsDialog('Testchar', response['features'], gate, jobs, {}, current_job='RDM', view=view)
    qtbot.addWidget(dialog)
    eligible = set('WAR RDM PLD DRK BLU RUN THF BST BRD RNG SAM NIN DRG COR DNC'.split())
    for job in jobs:
        dialog.job_combo.setCurrentText(job)
        assert (enabled in dialog.job_fields) == (job in eligible), job
        assert (hpp in dialog.job_fields) == (job in eligible), job
    dialog.job_combo.setCurrentText('DRK')
    drk_switch = dialog.job_fields[enabled][1]
    assert not drk_switch.isChecked()
    assert 'Sanguine Blade or Catastrophe' in drk_switch.text()
    assert all(term in drk_switch.toolTip() for term in ('Apocalypse', 'Bec de Faucon', 'Crisis Scythe', 'Undead'))
    dialog.job_combo.setCurrentText('RDM')
    check, spin = dialog.job_fields[enabled][1], dialog.job_fields[hpp][1]
    assert 'Catastrophe' not in check.toolTip()
    assert not check.isChecked() and (spin.minimum(), spin.value(), spin.maximum()) == (1, 40, 100)
    check.setChecked(True)
    spin.setValue(42)
    assert se.SettingsEdit('job_feature', enabled, True, 'RDM') in dialog.edits()
    assert se.SettingsEdit('job_feature', hpp, 42, 'RDM') in dialog.edits()
    old = FrameworkSettingsDialog('Testchar', response['features'], gate - {'emergency_hp_ws'},
                                  jobs, {}, current_job='RDM', view=view)
    qtbot.addWidget(old)
    assert enabled not in old.job_fields and hpp not in old.job_fields


def test_settings_dialog_shows_only_installed_features_and_reports_changes(qtbot):
    dialog = FrameworkSettingsDialog('Fictional', FEATURES, {'kiting', 'sleep_wakeup', 'lockstyle', 'macros'},
                                     ['THF', 'RDM'], {'THF': {'lockstyle': 12, 'macros': {'book': 3, 'set': 1}}},
                                     current_job='THF')
    qtbot.addWidget(dialog)
    assert ('town_idle',) not in dialog.switches and ('moonshade', 'threshold') not in dialog.numbers
    assert dialog.edits() == []
    dialog.switches[('kiting', 'engaged')].setChecked(True)
    dialog.numbers[('sleep_wakeup', 'hp_floor')].setValue(500)
    dialog.lockstyle_spin.setValue(0)                      # clear THF lockstyle
    dialog._add_subjob_row('NIN', 4, 2)
    dialog.job_combo.setCurrentText('RDM')
    dialog.lockstyle_spin.setValue(7)
    dialog.book_spin.setValue(5)
    dialog.set_spin.setValue(2)
    edits = dialog.edits()
    assert se.SettingsEdit('feature', ('kiting', 'engaged'), True) in edits
    assert se.SettingsEdit('feature', ('sleep_wakeup', 'hp_floor'), 500) in edits
    assert se.SettingsEdit('lockstyle', job='THF', value=None) in edits
    assert se.SettingsEdit('macros', job='THF', value={'book': 3, 'set': 1,
                                                       'subjobs': {'NIN': {'book': 4, 'set': 2}}}) in edits
    assert se.SettingsEdit('lockstyle', job='RDM', value=7) in edits
    assert se.SettingsEdit('macros', job='RDM', value={'book': 5, 'set': 2}) in edits


def test_a_hand_written_main_job_subjob_entry_is_kept_unchanged(qtbot):
    macros = {'book': 3, 'set': 1, 'subjobs': {'THF': {'book': 4, 'set': 2}}}
    dialog = FrameworkSettingsDialog('Fictional', FEATURES, {'kiting', 'macros'}, ['THF'],
                                     {'THF': {'macros': macros}}, current_job='THF')
    qtbot.addWidget(dialog)
    dialog.switches[('kiting', 'engaged')].setChecked(True)
    assert dialog.edits() == [se.SettingsEdit('feature', ('kiting', 'engaged'), True)]


def test_settings_dialog_without_tier1_features_says_so(qtbot):
    dialog = FrameworkSettingsDialog('Fictional', FEATURES, set(), ['RDM'], {})
    qtbot.addWidget(dialog)
    assert not dialog.switches and dialog.macro_box.isHidden()


def test_overlay_dialog_offers_slots_and_owned_pieces(qtbot):
    destination = SimpleNamespace(label='Lugra Earring (night weapon skills)', occupied=False, slots=('ear1', 'ear2'))
    rows = {'ear1': [{'name': 'Lugra Earring +1'}], 'ear2': []}
    dialog = OverlayItemDialog('NIN', [destination], lambda d, slot: rows[slot])
    qtbot.addWidget(dialog)
    assert dialog.choice() == (destination, 'ear1', rows['ear1'][0])
    dialog.slot_combo.setCurrentIndex(1)
    assert dialog.choice() is None and not dialog.apply_btn.isEnabled()


def test_job_tab_scrolls_escapes_ampersand_and_guards_unfocused_wheel(qtbot):
    """LC-18, LC-19, and wheel-guard regression checks."""
    from PySide6.QtCore import QCoreApplication, QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QScrollArea

    dialog = FrameworkSettingsDialog('Fictional', FEATURES, {'kiting', 'sleep_wakeup', 'lockstyle', 'macros'},
                                     ['RDM', 'COR'], {'RDM': {'lockstyle': 12, 'macros': {'book': 3, 'set': 1}}},
                                     current_job='RDM')
    qtbot.addWidget(dialog)
    assert dialog.macro_box.title() == 'Lockstyle && Macros'
    job_tab = dialog.tabs.widget(dialog.job_tab_index)
    assert job_tab.findChild(QScrollArea) is not None
    assert dialog.subjob_table.minimumHeight() >= 100

    # The handler consumes the original event so the spin box keeps its value.
    dialog.lockstyle_spin.clearFocus()
    ev = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, 120),
                     Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    QCoreApplication.sendEvent(dialog.lockstyle_spin, ev)
    assert ev.isAccepted()
    assert dialog.lockstyle_spin.value() == 12


def _blu_smn_response(tmp_path, blu_macros=None, smn_macros=None):
    gearswap = Path(__file__).resolve().parents[2] / 'gearswap'
    profile = tmp_path / 'profile'
    shutil.copytree(gearswap / 'examples', profile)
    (profile / 'Profile.lua').write_text(
        "return {kind='profile',schema=1,profile_id='macroui',character='Testchar',server=28,"
        "created_by='nexus',framework_version='1.2.28',jobs={'BLU','SMN','RDM'}}",
        encoding='utf-8',
    )
    blu_entries = ', '.join(
        f"[{se._lua_string(k)}] = {{ book = {v['book']}, set = {v['set']} }}"
        for k, v in (blu_macros or {}).items()
    )
    smn_entries = ', '.join(
        f"[{se._lua_string(k)}] = {{ book = {v['book']}, set = {v['set']} }}"
        for k, v in (smn_macros or {}).items()
    )
    (profile / 'Settings.lua').write_text(
        "return {\n"
        "    schema = 1, kind = 'settings', shared = {},\n"
        "    jobs = {\n"
        f"        BLU = {{ features = {{ blu = {{ spellset_macros = {{ {blu_entries} }} }} }} }},\n"
        f"        SMN = {{ features = {{ smn = {{ avatar_macros = {{ {smn_entries} }} }} }} }},\n"
        "    },\n"
        "}\n",
        encoding='utf-8',
    )
    resp = framework_read.run({'profile_dir': str(profile)})['response']
    assert resp['ok'], resp['diagnostics']
    gate = framework_read.manifest_features((gearswap / 'PlayerSystem/manifest.lua').read_bytes())
    return resp, gate


def test_macro_map_table_loads_edits_validates_and_checks_130_percent(tmp_path, qtbot):
    from PySide6.QtWidgets import QComboBox, QLineEdit

    resp, gate = _blu_smn_response(
        tmp_path,
        blu_macros={'AOE': {'book': 3, 'set': 2}},
        smn_macros={'Ifrit': {'book': 6, 'set': 1}},
    )
    view = se.settings_view(resp)
    dialog = FrameworkSettingsDialog(
        'Testchar', resp['features'], gate, ['BLU', 'SMN', 'RDM'], {}, current_job='BLU', view=view,
    )
    qtbot.addWidget(dialog)
    dialog.show()
    qtbot.waitExposed(dialog)

    # BLU tab shows Spell set macros table with plain headers and existing row loaded.
    assert not dialog.macro_map_box.isHidden()
    assert dialog.macro_map_box.title() == 'Spell set macros'
    assert [dialog.macro_map_table.horizontalHeaderItem(i).text() for i in range(3)] == [
        'Spell set', 'Macro book', 'Macro set',
    ]
    assert dialog.macro_map_table.rowCount() == 1
    assert isinstance(dialog.macro_map_table.cellWidget(0, 0), QLineEdit)
    assert dialog.macro_map_table.cellWidget(0, 0).text() == 'AOE'
    assert dialog.macro_map_table.cellWidget(0, 1).value() == 3
    assert dialog.macro_map_table.cellWidget(0, 2).value() == 2

    # Edit existing BLU row and add a second row.
    dialog.macro_map_table.cellWidget(0, 1).setValue(5)
    dialog.add_macro_map_btn.click()
    assert dialog.macro_map_table.rowCount() == 2
    dialog.macro_map_table.cellWidget(1, 0).setText('Cleave')
    dialog.macro_map_table.cellWidget(1, 1).setValue(4)
    dialog.macro_map_table.cellWidget(1, 2).setValue(7)

    # Switch to SMN: Avatar macros table offers known avatars and accepts free text.
    dialog.job_combo.setCurrentText('SMN')
    assert not dialog.macro_map_box.isHidden()
    assert dialog.macro_map_box.title() == 'Avatar macros'
    assert [dialog.macro_map_table.horizontalHeaderItem(i).text() for i in range(3)] == [
        'Avatar', 'Macro book', 'Macro set',
    ]
    assert dialog.macro_map_table.rowCount() == 1
    combo = dialog.macro_map_table.cellWidget(0, 0)
    assert isinstance(combo, QComboBox) and combo.isEditable()
    assert combo.currentText() == 'Ifrit'
    assert combo.findText('Carbuncle') >= 0 and combo.findText('Cait Sith') >= 0

    # Remove Ifrit and add a custom free-text avatar entry.
    dialog.macro_map_table.selectRow(0)
    dialog.remove_macro_map_btn.click()
    assert dialog.macro_map_table.rowCount() == 0
    dialog.add_macro_map_btn.click()
    dialog.macro_map_table.cellWidget(0, 0).setCurrentText('Air Spirit')
    dialog.macro_map_table.cellWidget(0, 1).setValue(8)
    dialog.macro_map_table.cellWidget(0, 2).setValue(3)

    # RDM tab hides the macro map box.
    dialog.job_combo.setCurrentText('RDM')
    assert dialog.macro_map_box.isHidden()

    # Check 130% text size on BLU: headers stay visible and wider than their text.
    dialog.job_combo.setCurrentText('BLU')
    dialog.setStyleSheet(theme.stylesheet(1.3))
    dialog.resize(660, 620)
    qtbot.wait(20)
    header = dialog.macro_map_table.horizontalHeader()
    for col, label in enumerate(('Spell set', 'Macro book', 'Macro set')):
        assert header.sectionSize(col) >= header.sectionSizeHint(col) > 0, (col, label)
        assert header.sectionViewportPosition(col) + header.sectionSize(col) <= header.viewport().width(), label

    # Duplicate name is refused on accept() with a plain message and dialog stays open.
    dialog.add_macro_map_btn.click()
    dialog.macro_map_table.cellWidget(2, 0).setText('aoe')
    dialog.accept()
    assert dialog.result() == 0
    assert 'twice' in dialog.macro_map_note.text().lower()

    # Remove the duplicate row and confirm edits() emits both BLU and SMN changes.
    dialog.macro_map_table.selectRow(2)
    dialog.remove_macro_map_btn.click()
    edits = dialog.edits()
    assert se.SettingsEdit('job_feature', ('blu', 'spellset_macros'), {
        'AOE': {'book': 5, 'set': 2},
        'Cleave': {'book': 4, 'set': 7},
    }, 'BLU') in edits
    assert se.SettingsEdit('job_feature', ('smn', 'avatar_macros'), {
        'Air Spirit': {'book': 8, 'set': 3},
    }, 'SMN') in edits


def test_macro_map_editor_shows_update_message_on_older_framework(tmp_path, qtbot):
    resp, gate = _blu_smn_response(tmp_path, blu_macros={'AOE': {'book': 3, 'set': 2}})
    older_gate = set(gate) - {se.MACRO_MAP_GATE}
    view = se.settings_view(resp)
    dialog = FrameworkSettingsDialog(
        'Testchar', resp['features'], older_gate, ['BLU', 'SMN'], {}, current_job='BLU', view=view,
    )
    qtbot.addWidget(dialog)
    assert not dialog.macro_map_box.isHidden()
    assert dialog.macro_map_table.isHidden()
    assert 'update' in dialog.macro_map_note.text().lower()
    assert dialog.edits() == []
