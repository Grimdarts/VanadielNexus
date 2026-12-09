"""Contract v1.3 dialogs: GearSwap settings (Tier 1 switches + Lockstyle & Macros) and Use owned item."""
from pathlib import Path
import re
import shutil
from types import SimpleNamespace

from vanadiel_nexus.core import framework_read
from vanadiel_nexus.core import settings_edit as se
from vanadiel_nexus.ui.framework_dialogs import LABELS, RECORD_TITLES, FrameworkSettingsDialog, OverlayItemDialog

FEATURES = {'town_idle': True, 'kiting': {'movement_detect': False, 'engaged': False},
            'sleep_wakeup': {'enabled': False, 'hp_floor': 300, 'cancel_stoneskin': True},
            'transport_lock': {'enabled': False, 'window': 180}, 'moonshade': {'enabled': True, 'threshold': 2750}}

# Batch 4 fields added to the reader in 1.2.25. Their labels belong to the follow-up app work.
BATCH_4_FIELDS = {
    ('pld', 'latch_seconds'), ('pld', 'rampart_sird_merits'), ('run', 'rayke_gambit_timers'),
    ('war', 'stance_cancel'), ('drk', 'drain_aspir_downgrade'), ('sam', 'meikyo_hold'),
    ('sam', 'meikyo_cancel_low_tp'), ('drg', 'dismiss_guard'), ('drg', 'spirit_bond_cancel'),
    ('drg', 'breath_hpp', 'mage'), ('drg', 'breath_hpp', 'hybrid'),
    ('drg', 'breath_hpp', 'mage_armet'), ('drg', 'breath_hpp', 'hybrid_armet'),
    ('mnk', 'boost_grace'), ('mnk', 'boost_warcry_guard'),
}


def test_framework_setting_names_have_dialog_labels(tmp_path, qtbot):
    gearswap = Path(__file__).resolve().parents[2] / 'gearswap'
    wording = gearswap / 'PlayerSystem/core/wording.lua'
    table = wording.read_text(encoding='utf-8').split('local setting_names={', 1)[1].split('}', 1)[0]
    keys = set(re.findall(r"^\s*(\w+)=", table, flags=re.MULTILINE))
    assert 'unpack' in keys
    assert keys <= ({path[-1] for path in LABELS.keys() | BATCH_4_FIELDS} | RECORD_TITLES.keys())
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
    assert shown - BATCH_4_FIELDS <= LABELS.keys(), sorted(shown - BATCH_4_FIELDS - LABELS.keys())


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
