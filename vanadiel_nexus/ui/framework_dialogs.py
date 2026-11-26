"""Framework 1.1.0 dialogs (contract v1.3): GearSwap settings (Tier 1 switches + Lockstyle & Macros) and
"Use owned item" for the single-item overlays. Neither writes anything: the Sets page plans the result, shows
exactly what changes and saves it in one transaction.

    GearSwap settings · Fictional
    Gear features            [x] Town idle set   [x] Kiting set while engaged too ...
    Lockstyle & Macros       Job [RDM ▾]  Lockstyle [12]  Macro book [3] set [1]
                             Subjob | Book | Set        [Add subjob] [Remove]
                                                   [Cancel]  [Review and save…]
"""
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
                               QSpinBox, QTableWidget, QVBoxLayout)

from ..core import settings_edit
from . import widgets
from .equip_grid import SLOT_LABELS

# (feature path, label, gate) for the switches and numbers shown, in examples/Settings.lua order.
SWITCHES = (
    (('town_idle',), 'Town idle set in towns', 'town_idle'),
    (('kiting', 'engaged'), 'Kiting set while engaged too', 'kiting'),
    (('kiting', 'movement_detect'), 'Kiting set whenever you move (movement detection)', 'kiting'),
    (('sleep_wakeup', 'enabled'), 'Sleep wake-up set', 'sleep_wakeup'),
    (('sleep_wakeup', 'cancel_stoneskin'), 'Cancel Stoneskin first so the wake-up gear works', 'sleep_wakeup'),
    (('received', 'enabled'), 'Received sets while party members cast on you', 'received'),
    (('elemental_belt', ), 'Hachirin-no-Obi / Orpheus\'s Sash choice', 'elemental_belt'),
    (('moonshade', 'enabled'), 'Max-TP earring instead of Moonshade at high TP', 'moonshade'),
    (('lugra', 'enabled'), 'Lugra Earring at night', 'lugra'),
    (('lugra', 'engaged'), 'Lugra Earring while engaged at night too', 'lugra'),
    (('th', 'enabled'), 'Treasure Hunter mode', 'th'),
    (('no_swap_gear', 'enabled'), 'Keep warp, XP and CP rings where you put them', 'no_swap_gear'),
    (('transport_lock', 'enabled'), 'Ask twice before Warp, Escape, Teleport and Recall', 'transport_lock'),
    (('lockstyle', 'enabled'), 'Set your lockstyle when the job loads', 'lockstyle'),
    (('macros', 'enabled'), 'Switch macro book and set on job and subjob change', 'macros'),
)
NUMBERS = (
    (('sleep_wakeup', 'hp_floor'), 'Sleep wake-up only above HP', 'sleep_wakeup'),
    (('moonshade', 'threshold'), 'Max-TP earring from TP', 'moonshade'),
)
UI_MAX = 99999      # spin box cap where the schema has no upper bound (raised to fit a larger saved value)


_get = settings_edit._get     # walk a nested dict by path; None when a key is missing


class FrameworkSettingsDialog(QDialog):
    """`features`: shared effective values; `gate`: installed manifest features; `jobs`: profile jobs;
    `job_values`: {JOB: {'lockstyle': n or None, 'macros': {...} or None}}."""

    def __init__(self, character, features, gate, jobs, job_values, current_job='', parent=None,
                 kiting_now=None):
        super().__init__(parent)
        self.setWindowTitle(f'GearSwap settings · {character}')
        self.setMinimumWidth(560)
        self._features = features or {}
        self._gate = set(gate or ())
        self._jobs = list(jobs or [])
        self._initial_jobs = {j: dict(job_values.get(j) or {}) for j in self._jobs}
        self._job_state = {j: {'lockstyle': (job_values.get(j) or {}).get('lockstyle'),
                               'macros': _copy_macros((job_values.get(j) or {}).get('macros'))} for j in self._jobs}
        self._shown_job = None
        self.switches, self.numbers = {}, {}
        lay = QVBoxLayout(self)

        features_box = QGroupBox('Gear features')
        flay = QVBoxLayout(features_box)
        for path, text, gate_id in SWITCHES:
            if gate_id not in self._gate:
                continue
            check = QCheckBox(text)
            check.setChecked(bool(_get(self._features, path)))
            flay.addWidget(check)
            self.switches[path] = check
        form = QFormLayout()
        for path, text, gate_id in NUMBERS:
            if gate_id not in self._gate:
                continue
            _kind, low, high = settings_edit._leaf_schema(path)
            current = int(_get(self._features, path) or low)
            spin = QSpinBox()
            spin.setRange(low, high if high is not None else max(UI_MAX, current))
            spin.setValue(current)
            form.addRow(text, spin)
            self.numbers[path] = spin
        flay.addLayout(form)
        if kiting_now is not None and 'kiting' in self._gate:
            flay.addWidget(widgets.button('Toggle Kiting now (this session)', 'ghost', kiting_now,
                                          'Sends //gs c ps toggle kiting to the running game. Not saved.'))
        if not self.switches and not self.numbers:
            flay.addWidget(widgets.label('The installed GearSwap framework has no Tier 1 features. Update it from '
                                         'Settings first.', 'Caption', wrap=True))
        lay.addWidget(features_box)

        self.macro_box = QGroupBox('Lockstyle & Macros')
        mlay = QVBoxLayout(self.macro_box)
        top = QHBoxLayout()
        self.job_combo = QComboBox()
        self.job_combo.addItems(self._jobs)
        self.lockstyle_spin = QSpinBox()
        self.lockstyle_spin.setRange(0, settings_edit.LOCKSTYLE_RANGE[1])
        self.lockstyle_spin.setSpecialValueText('None')
        self.book_spin = QSpinBox()
        self.book_spin.setRange(0, settings_edit.BOOK_RANGE[1])
        self.book_spin.setSpecialValueText('None')
        self.set_spin = QSpinBox()
        self.set_spin.setRange(0, settings_edit.SET_RANGE[1])
        self.set_spin.setSpecialValueText('None')
        for caption, widget in (('Job', self.job_combo), ('Lockstyle set', self.lockstyle_spin),
                                ('Macro book', self.book_spin), ('Set', self.set_spin)):
            top.addWidget(widgets.label(caption, 'Caption'))
            top.addWidget(widget)
        top.addStretch(1)
        mlay.addLayout(top)
        self.subjob_table = QTableWidget(0, 3)
        self.subjob_table.setHorizontalHeaderLabels(['Subjob', 'Macro book', 'Set'])
        self.subjob_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.subjob_table.verticalHeader().hide()
        mlay.addWidget(widgets.label('Per subjob (optional): replaces the job\'s macro book and set while that '
                                     'subjob is on.', 'Caption', wrap=True))
        mlay.addWidget(self.subjob_table)
        self.add_sub_btn = widgets.button('Add subjob', 'ghost', self._add_subjob_row)
        self.remove_sub_btn = widgets.button('Remove subjob', 'ghost', self._remove_subjob_row)
        mlay.addLayout(widgets.hbox(self.add_sub_btn, self.remove_sub_btn, None))
        self.macro_note = widgets.label('', 'Caption', wrap=True)
        mlay.addWidget(self.macro_note)
        show_lock, show_macros = 'lockstyle' in self._gate, 'macros' in self._gate
        self.lockstyle_spin.setEnabled(show_lock)
        for widget in (self.book_spin, self.set_spin, self.subjob_table, self.add_sub_btn, self.remove_sub_btn):
            widget.setEnabled(show_macros)
        self.macro_box.setVisible(bool(self._jobs) and (show_lock or show_macros))
        lay.addWidget(self.macro_box)

        self.job_combo.currentTextChanged.connect(self._job_changed)
        if current_job in self._jobs:
            self.job_combo.setCurrentText(current_job)
        self._job_changed(self.job_combo.currentText())

        self.cancel_btn = widgets.button('Cancel', 'ghost', self.reject)
        self.save_btn = widgets.button('Review and save…', 'primary', self.accept)
        lay.addLayout(widgets.hbox(None, self.cancel_btn, self.save_btn))

    # --- per-job editing -------------------------------------------------
    def _store_job(self) -> None:
        job = self._shown_job
        if not job:
            return
        lock = self.lockstyle_spin.value() or None
        book, set_no = self.book_spin.value(), self.set_spin.value()
        subjobs = {}
        for row in range(self.subjob_table.rowCount()):
            combo = self.subjob_table.cellWidget(row, 0)
            book_w, set_w = self.subjob_table.cellWidget(row, 1), self.subjob_table.cellWidget(row, 2)
            sub = combo.currentText() if combo else ''
            if sub and book_w.value() and set_w.value():
                subjobs[sub] = {'book': book_w.value(), 'set': set_w.value()}
        macros = None
        if book and set_no:
            macros = {'book': book, 'set': set_no}
            if subjobs:
                macros['subjobs'] = subjobs
        self._job_state[job] = {'lockstyle': lock, 'macros': macros}

    def _job_changed(self, job) -> None:
        self._store_job()
        self._shown_job = job
        state = self._job_state.get(job) or {}
        self.lockstyle_spin.setValue(int(state.get('lockstyle') or 0))
        macros = state.get('macros') or {}
        self.book_spin.setValue(int(macros.get('book') or 0))
        self.set_spin.setValue(int(macros.get('set') or 0))
        self.subjob_table.setRowCount(0)
        for sub, pair in sorted((macros.get('subjobs') or {}).items()):
            self._add_subjob_row(sub, pair.get('book'), pair.get('set'))
        self.macro_note.setText('A subjob entry needs the job\'s own macro book and set too.')

    def _add_subjob_row(self, sub='', book=None, set_no=None) -> None:
        row = self.subjob_table.rowCount()
        self.subjob_table.insertRow(row)
        combo = QComboBox()
        combo.addItems([j for j in settings_edit.JOB_CODES if j != self._shown_job])
        if sub:
            sub = str(sub).upper()
            if combo.findText(sub) < 0:     # a hand-written entry (e.g. the main job): keep it, never rename it
                combo.addItem(sub)
            combo.setCurrentText(sub)
        book_w, set_w = QSpinBox(), QSpinBox()
        book_w.setRange(1, settings_edit.BOOK_RANGE[1])
        set_w.setRange(1, settings_edit.SET_RANGE[1])
        book_w.setValue(int(book or self.book_spin.value() or 1))
        set_w.setValue(int(set_no or 1))
        self.subjob_table.setCellWidget(row, 0, combo)
        self.subjob_table.setCellWidget(row, 1, book_w)
        self.subjob_table.setCellWidget(row, 2, set_w)

    def _remove_subjob_row(self) -> None:
        row = self.subjob_table.currentRow()
        if row < 0:
            row = self.subjob_table.rowCount() - 1
        if row >= 0:
            self.subjob_table.removeRow(row)

    # --- result ----------------------------------------------------------
    def edits(self) -> list:
        """SettingsEdits for every value the player changed (nothing when unchanged)."""
        self._store_job()
        out = []
        for path, check in self.switches.items():
            if bool(_get(self._features, path)) != check.isChecked():
                out.append(settings_edit.SettingsEdit('feature', path, check.isChecked()))
        for path, spin in self.numbers.items():
            if _get(self._features, path) != spin.value():
                out.append(settings_edit.SettingsEdit('feature', path, spin.value()))
        for job in self._jobs:
            before, after = self._initial_jobs.get(job) or {}, self._job_state.get(job) or {}
            if 'lockstyle' in self._gate and (before.get('lockstyle') or None) != after.get('lockstyle'):
                out.append(settings_edit.SettingsEdit('lockstyle', job=job, value=after.get('lockstyle')))
            if 'macros' in self._gate and _copy_macros(before.get('macros')) != after.get('macros'):
                out.append(settings_edit.SettingsEdit('macros', job=job, value=after.get('macros')))
        return out


def _copy_macros(value):
    if not isinstance(value, dict) or not value.get('book') or not value.get('set'):
        return None
    out = {'book': int(value['book']), 'set': int(value['set'])}
    subs = value.get('subjobs') or {}
    if subs:
        out['subjobs'] = {s: {'book': int(v.get('book')), 'set': int(v.get('set'))} for s, v in subs.items()}
    return out


class OverlayItemDialog(QDialog):
    """Pick an overlay, a slot and an owned piece. `candidates_for(destination, slot)` -> owned rows."""

    def __init__(self, job, destinations, candidates_for, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f'Use an owned item · {job}')
        self.setMinimumWidth(480)
        self._destinations = list(destinations)
        self._candidates_for = candidates_for
        self._rows = []
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.overlay_combo = QComboBox()
        for destination in self._destinations:
            text = destination.label + (' · has a set' if destination.occupied else '')
            self.overlay_combo.addItem(text)
        self.slot_combo = QComboBox()
        self.item_combo = QComboBox()
        form.addRow('Overlay', self.overlay_combo)
        form.addRow('Slot', self.slot_combo)
        form.addRow('Owned piece', self.item_combo)
        lay.addLayout(form)
        self.note = widgets.label('', 'Caption', wrap=True)
        lay.addWidget(self.note)
        self.cancel_btn = widgets.button('Cancel', 'ghost', self.reject)
        self.apply_btn = widgets.button('Review and apply…', 'primary', self.accept)
        lay.addLayout(widgets.hbox(None, self.cancel_btn, self.apply_btn))
        self.overlay_combo.currentIndexChanged.connect(self._overlay_changed)
        self.slot_combo.currentIndexChanged.connect(self._slot_changed)
        self._overlay_changed(0)

    def current(self):
        index = self.overlay_combo.currentIndex()
        return self._destinations[index] if 0 <= index < len(self._destinations) else None

    def _overlay_changed(self, _index) -> None:
        destination = self.current()
        self.slot_combo.blockSignals(True)
        self.slot_combo.clear()
        for slot in (destination.slots if destination else ()):
            self.slot_combo.addItem(SLOT_LABELS.get(slot, slot), slot)
        self.slot_combo.blockSignals(False)
        self.note.setText('Replaces the set with just this one piece.'
                          if destination and destination.occupied else
                          'Creates the set with just this one piece.')
        self._slot_changed(0)

    def _slot_changed(self, _index) -> None:
        destination, slot = self.current(), self.slot_combo.currentData()
        self._rows = list(self._candidates_for(destination, slot)) if destination and slot else []
        self.item_combo.clear()
        for row in self._rows:
            self.item_combo.addItem(row.get('name', ''))
        self.apply_btn.setEnabled(bool(self._rows))
        if not self._rows:
            self.note.setText('You don\'t own a piece for this slot that this job can wear.')

    def choice(self):
        """(OverlayDestination, slot, owned row) or None."""
        index = self.item_combo.currentIndex()
        if not 0 <= index < len(self._rows):
            return None
        return self.current(), self.slot_combo.currentData(), self._rows[index]
