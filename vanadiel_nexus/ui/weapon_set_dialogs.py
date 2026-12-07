"""S4 (Jason, 2026-12-07): "New Weapon Set…" and "Rename Weapon Set…" on the Sets page. Neither writes anything:
the page plans the change with core.weapon_sets, shows the usual confirm screen and saves with a backup.

    New Weapon Set · RDM
    Name        [ Club                ]
                Letters and numbers only, e.g. Naegling, Magic.
    Main hand   [ Maxentius        ▾ ]
    Off-hand    [ Genmei Shield    ▾ ]
    Ranged      [ (none)           ▾ ]
    Dual wield  No: the off-hand is a shield, so Win+F8 offers this set on every subjob.
    Subjobs     (•) Every subjob it fits   ( ) Only on: [ ] NIN [ ] DNC ...
                                                   [Cancel]  [Next]
"""
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QFormLayout, QLineEdit, QRadioButton,
                               QVBoxLayout, QWidget)

from ..core import weapon_sets
from . import widgets

NAME_HINT = 'Letters and numbers only, e.g. Naegling, Magic.'
SUBJOB_CODES = ('NIN', 'DNC', 'WAR', 'SAM', 'DRK', 'THF', 'RDM', 'WHM', 'BLM', 'SCH', 'RUN', 'BLU', 'PLD', 'DRG',
                'BST', 'RNG', 'COR', 'BRD', 'SMN', 'PUP', 'GEO', 'MNK')


def _fill_combo(combo: QComboBox, choices, none_text: str = '') -> None:
    combo.blockSignals(True)
    combo.clear()
    if none_text:
        combo.addItem(none_text, None)
    for choice in choices:
        combo.addItem(choice.label, choice)
        if not choice.usable:
            item = combo.model().item(combo.count() - 1)
            item.setEnabled(False)
    combo.blockSignals(False)


class NewWeaponSetDialog(QDialog):
    """Name, main hand, off-hand, ranged and an optional subjob limit. `rows` = the character's inventory scan."""

    def __init__(self, job: str, rows, game, taken=(), parent=None):
        super().__init__(parent)
        self.setWindowTitle(f'New Weapon Set · {job}')
        self.resize(540, 420)
        self._rows, self._game, self._job, self._taken = list(rows or ()), game, job, list(taken)
        lay = QVBoxLayout(self)
        lay.addWidget(widgets.label('Pick weapons you own. Win+F8 (or Win+Shift+F8 for dual wield) then offers '
                                    'this set in game.', 'Caption', wrap=True))
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.name = QLineEdit()
        self.name.setAccessibleName('Weapon Set name')
        self.name.setMaxLength(weapon_sets.NAME_MAX)
        self.name_note = widgets.label(NAME_HINT, 'Caption', wrap=True)
        name_box = QWidget()
        name_lay = QVBoxLayout(name_box)
        name_lay.setContentsMargins(0, 0, 0, 0)
        name_lay.setSpacing(2)
        name_lay.addWidget(self.name)
        name_lay.addWidget(self.name_note)
        form.addRow('Name', name_box)
        self.main = QComboBox()
        self.main.setAccessibleName('Main hand')
        self.sub = QComboBox()
        self.sub.setAccessibleName('Off-hand')
        self.ranged = QComboBox()
        self.ranged.setAccessibleName('Ranged')
        for combo in (self.main, self.sub, self.ranged):
            combo.setMinimumContentsLength(18)
            combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        form.addRow('Main hand', self.main)
        form.addRow('Off-hand', self.sub)
        form.addRow('Ranged', self.ranged)
        self.dual = widgets.label('', 'Caption', wrap=True)
        form.addRow('Dual wield', self.dual)
        self.every = QRadioButton('Every subjob it fits')
        self.only = QRadioButton('Only on:')
        self.every.setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.every)
        group.addButton(self.only)
        self.subjob_boxes = {}
        codes = widgets.FlowLayout()
        for code in SUBJOB_CODES:
            if code == job:
                continue
            box = QCheckBox(code)
            box.setEnabled(False)
            box.toggled.connect(self._sync)
            self.subjob_boxes[code] = box
            codes.addWidget(box)
        sub_box = QWidget()
        sub_lay = QVBoxLayout(sub_box)
        sub_lay.setContentsMargins(0, 0, 0, 0)
        sub_lay.addWidget(self.every)
        sub_lay.addWidget(self.only)
        sub_lay.addLayout(codes)
        form.addRow('Subjobs', sub_box)
        lay.addLayout(form)
        lay.addStretch(1)
        self.cancel_btn = widgets.button('Cancel', 'ghost', self.reject)
        self.next_btn = widgets.button('Next', 'primary', self.accept)
        actions = widgets.FlowLayout()
        actions.addWidget(self.cancel_btn)
        actions.addWidget(self.next_btn)
        lay.addLayout(actions)

        mains = weapon_sets.main_choices(self._rows, game, job)
        _fill_combo(self.main, mains, '(pick a weapon)')
        _fill_combo(self.ranged, weapon_sets.ranged_choices(self._rows, game, job), '(none)')
        self._refill_offhand()
        self.name.textChanged.connect(self._sync)
        self.main.currentIndexChanged.connect(lambda _i: (self._refill_offhand(), self._sync()))
        self.sub.currentIndexChanged.connect(lambda _i: self._sync())
        self.ranged.currentIndexChanged.connect(lambda _i: self._sync())
        self.only.toggled.connect(self._only_toggled)
        if not mains:
            self.dual.setText('No weapons this job can use were found in your last inventory scan (//vn scan).')
        self._sync()

    def _refill_offhand(self) -> None:
        current = self.sub.currentData()
        main = self.main.currentData()
        choices = weapon_sets.offhand_choices(self._rows, self._game, self._job, main.item if main else None)
        none = '(none: hand-to-hand)' if main and main.item.skill == weapon_sets.HAND_TO_HAND else '(none)'
        _fill_combo(self.sub, choices, none)
        if current is not None:
            for i in range(self.sub.count()):
                if self.sub.itemData(i) is current:
                    self.sub.setCurrentIndex(i)
                    break

    def _only_toggled(self, on: bool) -> None:
        for box in self.subjob_boxes.values():
            box.setEnabled(on)
        self._sync()

    def subjobs(self) -> tuple:
        if not self.only.isChecked():
            return ()
        return tuple(code for code, box in self.subjob_boxes.items() if box.isChecked())

    def problem(self) -> str:
        problem = weapon_sets.name_problem(self.name.text(), self._taken)
        if problem:
            return problem
        if self.main.currentData() is None:
            return 'Pick a main hand weapon.'
        if self.only.isChecked() and not self.subjobs():
            return 'Tick at least one subjob, or choose Every subjob it fits.'
        return ''

    def _sync(self, *_args) -> None:
        text = self.name.text().strip()
        name_problem = weapon_sets.name_problem(text, self._taken) if text else ''
        self.name_note.setText(name_problem or NAME_HINT)
        if self.main.count() > 1:
            self.dual.setText(weapon_sets.dual_wield_line(self.sub.currentData(), self.subjobs()))
        self.next_btn.setEnabled(not self.problem())

    def result_values(self):
        """(name, main row, off-hand row or None, ranged row or None, subjobs)."""
        rows = [c.row if c is not None else None for c in (self.main.currentData(), self.sub.currentData(),
                                                            self.ranged.currentData())]
        return (self.name.text().strip(), *rows, self.subjobs())


class RenameWeaponSetDialog(QDialog):
    def __init__(self, name: str, taken=(), parent=None):
        super().__init__(parent)
        self.setWindowTitle('Rename Weapon Set')
        self.resize(420, 180)
        self._old, self._taken = name, list(taken)
        lay = QVBoxLayout(self)
        lay.addWidget(widgets.label(f'New name for {name}:', '', wrap=True))
        self.name = QLineEdit(name)
        self.name.setAccessibleName('New Weapon Set name')
        self.name.setMaxLength(weapon_sets.NAME_MAX)
        self.name.selectAll()
        lay.addWidget(self.name)
        self.note = widgets.label(NAME_HINT, 'Caption', wrap=True)
        lay.addWidget(self.note)
        lay.addStretch(1)
        self.cancel_btn = widgets.button('Cancel', 'ghost', self.reject)
        self.next_btn = widgets.button('Next', 'primary', self.accept)
        actions = widgets.FlowLayout()
        actions.addWidget(self.cancel_btn)
        actions.addWidget(self.next_btn)
        lay.addLayout(actions)
        self.name.textChanged.connect(self._sync)
        self._sync()

    def new_name(self) -> str:
        return self.name.text().strip()

    def _sync(self, *_args) -> None:
        text = self.new_name()
        problem = weapon_sets.name_problem(text, self._taken, current=self._old)
        if not problem and text == self._old:
            problem = 'Type a different name.'
        self.note.setText(problem if text else NAME_HINT)
        self.next_btn.setEnabled(not problem)
