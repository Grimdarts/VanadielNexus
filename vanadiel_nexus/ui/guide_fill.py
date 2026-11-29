"""Fill GearSwap sets from the T7 Guides (contract v1.2 §5): the two dialogs, both nothing-saved-yet previews.

    Fill GearSwap Set from Guide · RDM
    Set  [sets.midcast.Cure ← Midcast: Cure · has a set ▾]
    Guide version: Cure v2 · fallbacks: Cure v1
    [x] Replace the set already at midcast.Cure (slots marked "Keep current" stay)
    Slot   | Guide piece       | You own          | Choice                     | Wishlist
    Body   | Plainweave Coat   | Yes              | [Write Plainweave Coat ▾]  |
    Ring 1 | Menderglass Ring  | Fallback: Quiet… | [Keep current ▾]           | [ ]
                                                   [Cancel]  [Review and apply…]

    Auto-Build Job Sets from My Inventory · RDM
    [x] | Set               | Guide set        | Pieces you own | Note
    [ ] | midcast.Cure      | Midcast: Cure    | 2 of 3         | Already has a set. Tick it to replace that set.
                                                   [Cancel]  [Review and apply 5 sets…]

Neither dialog writes anything: the Sets page plans the result with `framework_edit.plan_destination_fills`, shows
what changes, and saves it in one transaction.
"""
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView, QTableWidget,
                               QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from ..core import guide_destinations as gd, guide_seeding as gs
from . import widgets
from .equip_grid import SLOT_LABELS


def short(path: str) -> str:
    return path[5:] if path.startswith('sets.') else path


def destination_text(destination) -> str:
    text = f'{short(destination.label)} ← {destination.guide_title}'
    return text + ' · has a set' if destination.occupied else text


_LUA_STRING = r"'((?:[^'\\]|\\.)*)'"


def _unquote(body: str) -> str:
    return re.sub(r'\\(.)', r'\1', body)


def record_plain(record_text: str) -> str:
    """'Vanya Hood (Healing magic skill +20, …)' for an Equipment.lua record written as Lua; the text as is otherwise."""
    name = re.search(r'\bname\s*=\s*' + _LUA_STRING, record_text)
    if not name:
        return record_text
    block = re.search(r'\baugments\s*=\s*\{(.*?)\}', record_text, re.S)
    augments = [_unquote(a) for a in re.findall(_LUA_STRING, block.group(1))] if block else []
    augments = [a for a in augments if not re.match(r'^System:\s*\d+\s+ID:\s*\d+\s+Val:\s*\d+$', a.strip(), re.I)]
    return _unquote(name.group(1)) + (f' ({", ".join(augments)})' if augments else '')


def value_plain(value_text: str, records: dict = None) -> str:
    """A slot value as the player reads it: 'Fotia Gorget' → Fotia Gorget; {ref = 'x'} → the record's piece."""
    text = (value_text or '').strip()
    whole = re.fullmatch(_LUA_STRING, text)
    if whole:
        return _unquote(whole.group(1))
    ref = re.fullmatch(r"\{\s*ref\s*=\s*" + _LUA_STRING + r"\s*\}", text)
    if ref:
        record_id = _unquote(ref.group(1))
        known = (records or {}).get(record_id)
        return f'{record_plain(known)}, exact copy' if known else f'the saved copy "{record_id}"'
    return text


def choice_text(proposal, choice) -> str:
    name = getattr(proposal.row, 'get', lambda *_: '')('name') if proposal.row else ''
    if proposal.status == gs.WEAPON_KEPT:
        return 'Not changed (weapon slot)'
    if choice == gs.WRITE:
        return f'Write {name or proposal.guide_name}'
    if choice == gs.FALLBACK:
        return f'Use {name} (fallback from {proposal.fallback_label})'
    if choice == gs.KEEP:
        return 'Keep current'
    return 'Leave unset'


def owned_text(proposal) -> str:
    if proposal.status == 'owned':
        return 'Yes'
    if proposal.status == 'fallback':
        return 'Stand-in'
    if proposal.status == 'missing':
        return 'No'
    if proposal.status == gs.WEAPON_KEPT:
        return '—'  # the Choice column says "Not changed (weapon slot)"; the full sentence was cut off here
    return ''


def _table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().setVisible(False)
    table.setSelectionMode(QTableWidget.NoSelection)
    table.setEditTriggers(QTableWidget.NoEditTriggers)
    table.horizontalHeader().setStretchLastSection(True)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
    return table


def _widths(table, spec):
    """Column sizes: an int is a starting width the player can drag; a QHeaderView mode is used as is. The
    choice controls never get pushed out of view by a long text column."""
    header = table.horizontalHeader()
    header.setStretchLastSection(False)
    for column, value in spec.items():
        if isinstance(value, int) and not isinstance(value, QHeaderView.ResizeMode):
            header.setSectionResizeMode(column, QHeaderView.Interactive)
            table.setColumnWidth(column, value)
        else:
            header.setSectionResizeMode(column, value)


def fit_to_screen(dialog, width, height):
    """Open at width x height, or at 90% of the screen when that is smaller (live check (d) 2026-11-22)."""
    screen = dialog.screen() or QGuiApplication.primaryScreen()
    if screen is not None:
        area = screen.availableGeometry()
        width, height = min(width, int(area.width() * 0.9)), min(height, int(area.height() * 0.9))
    dialog.resize(width, height)


def _cell(table, row, column, text):
    item = QTableWidgetItem(text)
    item.setFlags(Qt.ItemIsEnabled)
    item.setToolTip(text)
    table.setItem(row, column, item)


class FillFromGuideDialog(QDialog):
    """One guide set → one destination. `proposals_for(destination)` returns (revision, fallback labels, proposals).

    After exec() == Accepted: `fill` is the DestinationFill, `wishlist` the (slot, name, item ID) to add."""

    def __init__(self, job, destinations, proposals_for, parent=None, guide_id=None):
        super().__init__(parent)
        self.setWindowTitle(f'Fill GearSwap Set from Guide · {job}')
        self.setMinimumSize(760, 560)
        self.destinations = list(destinations)
        self.proposals_for = proposals_for
        self.proposals, self.combos, self.wish_boxes = [], {}, {}
        self.fill, self.wishlist = None, []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 12)
        outer.setSpacing(8)
        outer.addWidget(widgets.label(f'Fill a GearSwap set from a Guide · {job} · nothing is saved yet', 'SectionTitle'))
        self.picker = QComboBox()
        self.picker.setAccessibleName('GearSwap set to fill')
        for destination in self.destinations:
            self.picker.addItem(destination_text(destination))
        outer.addWidget(widgets.label('Set to fill', 'Caption'))
        outer.addWidget(self.picker)
        self.version = widgets.label('', 'Caption', wrap=True)
        outer.addWidget(self.version)
        self.replace_box = QCheckBox()
        self.replace_box.toggled.connect(self._update)
        outer.addWidget(self.replace_box)
        self.replace_note = widgets.label('Slots marked "Keep current" stay. Everything else comes from the guide or '
                                          'is left unset.', 'Caption', wrap=True)
        outer.addWidget(self.replace_note)
        self.table = _table(['Slot', 'Guide piece', 'You own', 'Choice', 'Wishlist'])
        outer.addWidget(self.table, 1)
        self.summary = widgets.label('', 'Caption', wrap=True)
        outer.addWidget(self.summary)
        self.apply_btn = widgets.button('Review and apply…', 'primary', self._accept)
        outer.addLayout(widgets.hbox(None, widgets.button('Cancel', 'ghost', self.reject), self.apply_btn))
        self.picker.currentIndexChanged.connect(self._load)
        start = next((i for i, d in enumerate(self.destinations) if d.guide_id == guide_id), 0)
        self.picker.setCurrentIndex(start)
        self._load(start)

    def current(self):
        index = self.picker.currentIndex()
        return self.destinations[index] if 0 <= index < len(self.destinations) else None

    def _load(self, _index=None):
        destination = self.current()
        self.table.setRowCount(0)
        self.combos, self.wish_boxes = {}, {}
        if destination is None:
            self.proposals = []
            self._update()
            return
        revision, fallbacks, self.proposals = self.proposals_for(destination)
        extra = f' · fallbacks: {", ".join(fallbacks)}' if fallbacks else ''
        note = f'\n{destination.note}' if getattr(destination, 'note', '') else ''
        self.version.setText(f'Guide version: {revision.get("label", "")}{extra}{note}')
        self.replace_box.setVisible(destination.occupied)
        self.replace_note.setVisible(destination.occupied)
        self.replace_box.setChecked(False)
        self.replace_box.setText(f'Replace the set already at {short(destination.label)}')
        shown = [p for p in self.proposals if p.status != 'not_in_guide' or destination.occupied]
        self.table.setRowCount(len(shown))
        for row, proposal in enumerate(shown):
            _cell(self.table, row, 0, SLOT_LABELS.get(proposal.slot, proposal.slot))
            _cell(self.table, row, 1, proposal.guide_name or 'Not in this guide set')
            _cell(self.table, row, 2, owned_text(proposal))
            combo = QComboBox()
            combo.setAccessibleName(f'{SLOT_LABELS.get(proposal.slot, proposal.slot)} choice')
            for choice in proposal.choices:
                combo.addItem(choice_text(proposal, choice), choice)
            combo.setCurrentIndex(max(0, combo.findData(proposal.choice)))
            combo.setEnabled(len(proposal.choices) > 1)
            combo.currentIndexChanged.connect(lambda _i, p=proposal, c=combo: self._choose(p, c))
            self.table.setCellWidget(row, 3, combo)
            self.combos[proposal.slot] = combo
            if proposal.status in ('missing', 'fallback'):
                box = QCheckBox('Add')
                box.setAccessibleName(f'Add {proposal.guide_name} to Wishlist')
                box.toggled.connect(lambda on, p=proposal: setattr(p, 'wishlist', on))
                self.table.setCellWidget(row, 4, box)
                self.wish_boxes[proposal.slot] = box
        _widths(self.table, {0: QHeaderView.ResizeToContents, 1: 200, 2: QHeaderView.Stretch, 3: 290, 4: 90})
        self._update()

    def _choose(self, proposal, combo):
        proposal.choice = combo.currentData()
        self._update()

    def _update(self, *_):
        destination = self.current()
        for proposal in self.proposals:
            box = self.wish_boxes.get(proposal.slot)
            if box is not None:
                box.setEnabled(proposal.choice == gs.UNSET)
        picks = gs.picks(self.proposals) if self.proposals else []
        unset = sum(1 for p in self.proposals
                    if p.choice == gs.UNSET and p.status not in ('not_in_guide', gs.WEAPON_KEPT))
        parts = [f'{len(picks)} piece{"" if len(picks) == 1 else "s"} to write']
        if destination is not None and destination.occupied:
            parts.append(f'{len(gs.keeps(self.proposals))} kept')
        if unset:
            parts.append(f'{unset} left unset')
        self.summary.setText(' · '.join(parts) + '. Only gear you own is ever written.')
        ok = bool(picks) and destination is not None and (not destination.occupied or self.replace_box.isChecked())
        self.apply_btn.setEnabled(ok)
        if not picks:
            self.apply_btn.setToolTip('You own none of the pieces chosen to write.')
        elif destination is not None and destination.occupied and not self.replace_box.isChecked():
            self.apply_btn.setToolTip('Tick "Replace the set…" first: this set already exists.')
        else:
            self.apply_btn.setToolTip('')

    def _accept(self):
        destination = self.current()
        if destination is None:
            return
        self.fill = gd.fill_for(destination, self.proposals)
        self.wishlist = gs.wishlist_additions(self.proposals)
        self.accept()


class AutoBuildDialog(QDialog):
    """Every mapped destination of one job, free ones ticked (Q2). After Accepted: `fills`."""

    def __init__(self, job, rows, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f'Auto-Build Job Sets from My Inventory · {job}')
        self.setMinimumSize(820, 560)
        fit_to_screen(self, 1240, 760)   # wide enough for the Note column (live check (d) 2026-11-22)
        self.rows = list(rows)
        self.fills = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 12)
        outer.setSpacing(8)
        outer.addWidget(widgets.label(f'Build {job} GearSwap sets from the Guides and your inventory · nothing is '
                                      'saved yet', 'SectionTitle'))
        outer.addWidget(widgets.label(
            'Each set uses the guide piece you own, or the best piece you own from an older version of that guide '
            'set. Slots with nothing owned are left unset. Sets you already have stay unticked; tick one to '
            'replace it. Tick a row marked Create empty set to add a set you can edit later.', 'Caption', wrap=True))
        self.table = _table(['', 'Set', 'Guide set', 'Pieces you own', 'Note'])
        self.table.setRowCount(len(self.rows))
        self.boxes = []
        for index, row in enumerate(self.rows):
            box = QCheckBox()
            box.setAccessibleName(f'Build {short(row.destination.label)}')
            box.setChecked(row.ticked)
            box.setEnabled(row.can_apply)
            box.toggled.connect(lambda on, r=row: self._tick(r, on))
            self.table.setCellWidget(index, 0, box)
            self.boxes.append(box)
            in_guide = sum(1 for p in row.proposals if p.status not in ('not_in_guide', gs.WEAPON_KEPT))
            _cell(self.table, index, 1, short(row.destination.label))
            _cell(self.table, index, 2, 'Create empty set' if row.empty else row.destination.guide_title)
            _cell(self.table, index, 3, '—' if row.empty else f'{row.owned_count} of {in_guide}')
            _cell(self.table, index, 4, row.note)
        _widths(self.table, {0: 44, 1: 220, 2: 230, 3: QHeaderView.ResizeToContents, 4: QHeaderView.Stretch})
        outer.addWidget(self.table, 1)
        self.select_all_btn = widgets.button('Select all', 'ghost', lambda: self._set_all(True))
        self.clear_all_btn = widgets.button('Clear all', 'ghost', lambda: self._set_all(False))
        self.apply_btn = widgets.button('', 'primary', self._accept)
        outer.addLayout(widgets.hbox(self.select_all_btn, self.clear_all_btn, None,
                                     widgets.button('Cancel', 'ghost', self.reject), self.apply_btn))
        self._update()

    def _set_all(self, on: bool):
        for box in self.boxes:
            if box.isEnabled():
                box.setChecked(on)

    def _tick(self, row, on):
        row.ticked = on
        self._update()

    def _update(self):
        count = sum(1 for r in self.rows if r.ticked and r.can_apply)
        replaced = sum(1 for r in self.rows if r.ticked and r.owned_count > 0 and r.destination.occupied)
        text = f'Review and apply {count} set{"" if count == 1 else "s"}…'
        self.apply_btn.setText(text)
        self.apply_btn.setEnabled(count > 0)
        self.apply_btn.setToolTip(f'{replaced} of them replace a set you already have.' if replaced else '')

    def _accept(self):
        self.fills = gd.fills(self.rows)
        if self.fills:
            self.accept()


class ConfirmFillDialog(QDialog):
    """The last step of Fill / Auto-Build: what will be saved, one openable row per set, in a list that scrolls,
    with Apply and Cancel always in view (a message box grew taller than the screen for 30 sets; live check (d)).

    `sections` is a list of (heading, lines); each heading is a row that opens to its lines.
    """

    def __init__(self, title, summary, sections, footer, apply_text='Apply', parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(560, 360)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 12)
        outer.setSpacing(8)
        outer.addWidget(widgets.label(summary, 'SectionTitle', wrap=True))
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setColumnCount(1)
        self.tree.setWordWrap(True)
        self.tree.setUniformRowHeights(False)
        self.tree.setSelectionMode(QTreeWidget.NoSelection)
        for heading, lines in sections:
            top = QTreeWidgetItem([heading])
            top.setToolTip(0, heading)
            font = top.font(0)
            font.setBold(True)
            top.setFont(0, font)
            for line in lines:
                child = QTreeWidgetItem([line])
                child.setToolTip(0, line)
                top.addChild(child)
            self.tree.addTopLevelItem(top)
        if len(sections) <= 3:
            self.tree.expandAll()
        self.tree.setExpandsOnDoubleClick(False)
        self.tree.itemClicked.connect(self._toggle)   # a click on the set's name opens it, not only the arrow
        outer.addWidget(self.tree, 1)
        self.open_all = widgets.button('Open all', 'ghost', self.tree.expandAll)
        self.close_all = widgets.button('Close all', 'ghost', self.tree.collapseAll)
        outer.addLayout(widgets.hbox(self.open_all, self.close_all, None))
        outer.addWidget(widgets.label(footer, 'Caption', wrap=True))
        self.apply_btn = widgets.button(apply_text, 'primary', self.accept)
        self.cancel_btn = widgets.button('Cancel', 'ghost', self.reject)
        outer.addLayout(widgets.hbox(None, self.cancel_btn, self.apply_btn))
        self.cancel_btn.setDefault(True)   # Enter never saves by accident
        rows = len(sections) + (sum(len(lines) for _h, lines in sections) if len(sections) <= 3 else 0)
        fit_to_screen(self, 760, min(220 + 30 * rows, 860))

    @staticmethod
    def _toggle(item, _column=0):
        if item.childCount():
            item.setExpanded(not item.isExpanded())
