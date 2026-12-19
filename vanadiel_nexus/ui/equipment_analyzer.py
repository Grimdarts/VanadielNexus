"""Compare swaps: one set's equipment totals, and what its staged swaps change (design D5–D7, D10, D14,
D21, D22, D37, D42–D44). Equipment contributions only, in one offline scenario."""
from PySide6.QtCore import QEvent, QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
                               QPlainTextEdit, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from ..core.equipment_analysis import (allocated_copy, comparable_rows, declared_selection, observations,
                                       verified_zero)
from ..core.equipment_effects import INYANGA, RULES
from ..core.equipment_matching import SLOTS, allocate_requirements, units
from . import theme, widgets
from .equip_grid import SLOT_LABELS
from .equipment_details import (ItemCard, equipment_service, hover_popups_enabled,
                                normalize_bag_name)

HOW_TO = ('Click a slot, pick a piece and choose Swap in. What you gain and lose shows here before anything '
          'is saved.')
READING = 'Reading item descriptions…'
BEFORE_SWAPS = 'This set before swaps'
COUNTED, CONDITIONAL, UNREAD = 'Counted Changes', 'Only Under Conditions (Not Counted)', "Couldn't Read"
NOT_A_STAT = 'Not a counted stat'
DUAL_WIELD_JOBS = ('NIN', 'DNC')
# Bonuses no single slot owns (D42): rule id -> (name shown, item IDs whose membership changes it).
WHOLE_SET = {'refresh.inyanga.loadout.v1': ('Inyanga set bonus', INYANGA)}
MINUS = '−'
KEY_ROLE, SLOTS_ROLE, UNSURE_ROLE = Qt.UserRole + 1, Qt.UserRole + 2, Qt.UserRole + 3
# I-32 option 4 (owner 2026-11-22): no "*" on every row. A number unread text might still change is shown in a
# muted colour with this tip, and one note under the table says how many lines couldn't be read.
UNSURE_TIP = "Some text on these items couldn't be read, so this may not be the whole amount."


def unread_note(count: int) -> str:
    if count == 1:
        return "1 line couldn't be read, so these totals may be missing its effect. See \"Couldn't Read\" below."
    return (f"{count} lines couldn't be read, so these totals may be missing their effects. "
            "See \"Couldn't Read\" below.")


def touches_no_stat(unresolved) -> bool:
    """Option 2: understood text that changes no counted stat (crafting, on-hit effects, weapon damage...)."""
    return bool(unresolved.keys) and all(recipient == 'none' for recipient, _stat in unresolved.keys)


def signed(value: int) -> str:
    """D14: a sign, never a colour, says which way a stat moved."""
    return '0' if value == 0 else f'+{value}' if value > 0 else f'{MINUS}{-value}'


def stat_label(key) -> str:
    recipient, stat, _unit = key
    name = stat.replace('_', ' ')
    name = name.upper() if len(name) <= 3 else name[:1].upper() + name[1:]
    return name if recipient == 'master' else f'{recipient.title()}: {name}'


_BASE_STATS = {'defense', 'def', 'hp', 'mp', 'str', 'dex', 'vit', 'agi', 'int', 'mnd', 'chr', 'dmg', 'delay'}
_COMBAT_STATS = {
    'accuracy', 'attack', 'ranged_accuracy', 'ranged_attack', 'evasion', 'haste',
    'double_attack', 'triple_attack', 'quadruple_attack', 'store_tp', 'weapon_skill_damage',
    'dual_wield', 'subtle_blow', 'critical_hit_rate', 'critical_hit_damage', 'snapshot',
    'rapid_shot', 'parrying', 'guard', 'shield', 'counter', 'zanshin', 'martial_arts',
}
_MAGIC_KEYWORDS = (
    'magic', 'mab', 'mdb', 'fast_cast', 'cure', 'enfeeb', 'enhanc', 'elemental',
    'dark_magic', 'divine', 'healing', 'singing', 'ninjutsu', 'summoning', 'blue_magic',
    'geomancy', 'conserve_mp', 'blood_pact', 'spell_interruption', 'avatar', 'pet',
)


def stat_group_for(key) -> str:
    """Group a counted stat key (recipient, stat, unit) into Base / Combat / Magic / Utility (P10)."""
    recipient, stat, _unit = key
    s = str(stat or '').lower()
    if recipient != 'master':
        return 'magic'
    if s in _BASE_STATS:
        return 'base'
    if s in _COMBAT_STATS or any(k in s for k in ('accuracy', 'attack', 'evasion', 'haste', 'weapon_skill', 'dual_wield', 'store_tp', 'critical')):
        if 'magic' not in s:
            return 'combat'
    if any(k in s for k in _MAGIC_KEYWORDS):
        return 'magic'
    return 'utility'


class EquipmentAnalyzer(QWidget):
    swaps_changed = Signal()    # a chip's ✕ removed a staged swap
    published = Signal()        # the tally was redrawn (the Sets footer reads summary())

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.service = equipment_service(ctx)
        self.read = None
        self.path = ''
        self.session = None
        self.sets = {}
        self.selections = {}
        self.inventory = ()
        self.snapshot_available = False
        self.card = ItemCard(parent or self, self.service)
        self._closed = False
        self._context_key = None
        self._shown_key = None      # (character, job, sub job, set) the rows on screen belong to
        self._after_selection = None
        self._dual_local = {}       # "I can dual wield" when no session was given
        self.loading = False
        self.selected_chip = ''
        self.chips = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        self.status = widgets.label('Select a set to see its totals.', wrap=True)
        self.status.setTextFormat(Qt.PlainText)
        self.status.setAccessibleName('Compare swaps status')
        layout.addWidget(self.status)
        # I-31: when the totals fail, say so where the eye lands (warning strip, section-title size) in plain
        # words; the raw reason is for a bug report, so it sits in the tooltip and behind Show details.
        self.problem = widgets.label('', 'SectionTitle', wrap=True)
        self.problem.setTextFormat(Qt.PlainText)
        self.problem.setProperty('tone', 'warning')
        self.problem.setStyleSheet('border-width: 1px; border-style: solid; border-radius: 6px; padding: 8px 12px;')
        self.problem.setAccessibleName('Compare swaps problem')
        self.problem.hide()
        layout.addWidget(self.problem)
        self.problem_details_btn = widgets.button('Show details', 'ghost', self._toggle_problem_details)
        self.problem_details_btn.hide()
        self.problem_details = widgets.label('', 'Caption', wrap=True)
        self.problem_details.setTextFormat(Qt.PlainText)
        self.problem_details.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.problem_details.hide()
        layout.addLayout(widgets.hbox(self.problem_details_btn, None))
        layout.addWidget(self.problem_details)
        self.chip_row = QWidget()
        self.chip_row.setAccessibleName('Staged swaps')
        self.chip_flow = widgets.FlowLayout(self.chip_row)
        self.chip_row.hide()
        layout.addWidget(self.chip_row)
        self.baseline = QComboBox()
        self.baseline.setAccessibleName('Compare against')
        self.baseline.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.baseline.setMinimumContentsLength(12)
        self.unity = QComboBox()
        self.unity.setAccessibleName('Your Unity membership and standing')
        self.unity.addItems(['Unknown affiliation / standing', 'Verified member · first place',
                             'Verified member · another valid standing'])
        self.unity.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.unity.setMinimumContentsLength(12)
        self.dual = QCheckBox('I can dual wield')
        self.dual.setAccessibleName('I can dual wield')
        self.dual.setToolTip('Counts a one-handed weapon in Sub. Sets with NIN or DNC as main or sub job '
                             'are counted without this.')
        self.refresh = widgets.button('Refresh item data', on_click=lambda: self.service.request(force=True))
        self.details_button = widgets.button('Item details', on_click=self.show_selected_item)
        layout.addLayout(widgets.hbox(self.details_button, self.refresh, self.dual, None))
        for caption, control in (('Compare against', self.baseline), ('Unity standing', self.unity)):
            label = widgets.label(caption, 'Caption')
            label.setBuddy(control)
            layout.addWidget(label)
            layout.addWidget(control)
        # P10: 4-column stat group summary (Base | Combat | Magic | Utility), collapses to 2x2 when narrow
        self.stat_columns_wrap = QWidget()
        self.stat_columns_wrap.setAccessibleName('Stat changes by category')
        self.stat_columns_grid = QGridLayout(self.stat_columns_wrap)
        self.stat_columns_grid.setContentsMargins(0, 4, 0, 4)
        self.stat_columns_grid.setHorizontalSpacing(8)
        self.stat_columns_grid.setVerticalSpacing(8)
        self.stat_column_cards: dict[str, QFrame] = {}
        self._last_grouped_entries: dict[str, list] = {}
        self.stat_columns_wrap.hide()
        layout.addWidget(self.stat_columns_wrap)

        self.table = QTreeWidget()
        self.table.setColumnCount(4)
        self.table.setHeaderLabels(['Stat', 'Now', 'After', 'Change'])
        self.table.setMinimumHeight(170)
        # The stat name takes the spare width, so Now, After and Change sit together on the right.
        header = self.table.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for column in (1, 2, 3):
            self.table.setColumnWidth(column, 96)
        self.table.setAccessibleName('Stat totals and what the staged swaps change')
        self.table.setWordWrap(True)
        layout.addWidget(self.table, 1)   # the stat list takes the spare height (owner 2026-12-18, F11)
        self.unread_note = widgets.label('', 'Caption', wrap=True)
        self.unread_note.setTextFormat(Qt.PlainText)
        self.unread_note.setAccessibleName("Lines that couldn't be read")
        self.unread_note.hide()
        layout.addWidget(self.unread_note)
        self.trace_toggle = widgets.button('How stats were counted', on_click=self._toggle_trace)
        layout.addWidget(self.trace_toggle)
        self.trace = QPlainTextEdit()
        self.trace.setReadOnly(True)
        self.trace.setAccessibleName('Where each counted stat came from')
        self.trace.setMinimumHeight(160)
        self.trace.hide()
        layout.addWidget(self.trace)
        layout.addWidget(widgets.label('Counts gear in the slots this set names. No caps, buffs or food. '
                                       'A grey number may not be the whole amount.', 'Caption', wrap=True))
        self.baseline.currentIndexChanged.connect(self.recalculate)
        self.unity.currentIndexChanged.connect(self.recalculate)
        self.dual.toggled.connect(self._dual_toggled)
        self.service.changed.connect(self._source_changed)
        self.selected_slot = ''
        self.result = None          # this set with its staged swaps (the After column)
        self.comparison = None      # the Now column: the set before swaps, or the set picked in Compare against
        self.current = None         # this set before swaps
        self.hover_timer = QTimer(self, singleShot=True, interval=350)
        self.hover_timer.timeout.connect(self._hover)
        self.hover_cell = None

    def attach_grid(self, grid):
        self.grid = grid
        for cell in grid.cells.values():
            cell.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.ToolTip:
            # LC-1: the slot card's plain tooltip opened on top of the item popup; with popups on, skip it.
            slot = getattr(obj, 'slot', '')
            return (hover_popups_enabled(self.ctx) and bool(slot)
                    and (slot in self.swaps() or self.card_payload(slot) is not None))
        if event.type() == QEvent.Enter:
            if not hover_popups_enabled(self.ctx):
                self.hover_timer.stop()
                self.hover_cell = None
                return False
            self.hover_cell = obj
            slot = getattr(obj, 'slot', '')
            has_content = bool(slot) and (slot in self.swaps() or self.card_payload(slot) is not None)
            if not has_content:
                self.hover_timer.stop()
                if self.card.isVisible() and not self.card.pinned:
                    self.card.invalidate()
            elif not (self.card.isVisible() and self.card.pinned):
                self.hover_timer.setInterval(120 if self.card.isVisible() else 350)
                self.hover_timer.start()
        elif event.type() in (QEvent.Leave, QEvent.Hide):
            self.hover_timer.stop()
            self.hover_cell = None
            if event.type() == QEvent.Hide:
                self.card.close_if_unpinned()
        return False

    def _hover(self):
        if not hover_popups_enabled(self.ctx):
            return
        if self.hover_cell is not None:
            self.show_item(self.hover_cell.slot, self.hover_cell, transient=True)

    def _toggle_trace(self):
        self.trace.setVisible(not self.trace.isVisible())

    def activate(self):
        if not self._closed:
            self.service.request()

    def _clear_stat_columns(self):
        while self.stat_columns_grid.count():
            item = self.stat_columns_grid.takeAt(0)
            if item.widget() is not None:
                w = item.widget()
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.stat_column_cards.clear()
        self._last_grouped_entries = {}
        self.stat_columns_wrap.hide()

    def _populate_stat_columns(self, grouped: dict[str, list], comparing: bool):
        while self.stat_columns_grid.count():
            item = self.stat_columns_grid.takeAt(0)
            if item.widget() is not None:
                w = item.widget()
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.stat_column_cards.clear()
        self._last_grouped_entries = grouped
        categories = [
            ('base', 'Base Stats', theme.ACCENT),
            ('combat', 'Combat Stats', theme.GOLD),
            ('magic', 'Magic Stats', '#A78BFA'),
            ('utility', 'Utility Stats', theme.SUCCESS),
        ]
        if not any(grouped.get(k) for k, _, _ in categories):
            self.stat_columns_wrap.hide()
            return
        cols = 4 if self.width() >= 540 else 2
        for idx, (key, title, accent_color) in enumerate(categories):
            card = QFrame()
            card.setObjectName(f'CompareCol_{key}')
            card.setStyleSheet(
                f'QFrame#CompareCol_{key} {{ background: #0E1528; border: 1px solid {theme.BORDER}; border-radius: 8px; }}'
            )
            cl = QVBoxLayout(card)
            cl.setContentsMargins(10, 8, 10, 8)
            cl.setSpacing(4)
            hdr = QLabel(title)
            hdr.setTextFormat(Qt.PlainText)
            hdr.setStyleSheet(f'font-size: 12px; font-weight: 700; color: {accent_color}; background: transparent;')
            cl.addWidget(hdr)
            entries = grouped.get(key) or []
            if not entries:
                empty = QLabel('—')
                empty.setTextFormat(Qt.PlainText)
                empty.setStyleSheet(f'font-size: 12px; color: {theme.FAINT}; background: transparent;')
                cl.addWidget(empty)
            else:
                for label_text, val_text, chg_text, unsure in entries:
                    row = QHBoxLayout()
                    row.setContentsMargins(0, 0, 0, 0)
                    row.setSpacing(6)
                    nl = QLabel(label_text)
                    nl.setTextFormat(Qt.PlainText)
                    nl.setStyleSheet(f'font-size: 12px; color: {theme.MUTED}; background: transparent;')
                    vl = QLabel(val_text)
                    vl.setTextFormat(Qt.PlainText)
                    vl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    v_col = theme.MUTED if unsure else theme.TEXT
                    vl.setStyleSheet(f'font-size: 12px; font-weight: 600; color: {v_col}; background: transparent;')
                    row.addWidget(nl, 1)
                    row.addWidget(vl, 0)
                    if comparing and chg_text:
                        dl = QLabel(chg_text)
                        dl.setTextFormat(Qt.PlainText)
                        dl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                        d_col = theme.MUTED if unsure else theme.ACCENT if chg_text != '0' else theme.FAINT
                        dl.setStyleSheet(f'font-size: 12px; font-weight: 600; color: {d_col}; background: transparent;')
                        row.addWidget(dl, 0)
                    cl.addLayout(row)
            cl.addStretch(1)
            r, c = divmod(idx, cols)
            self.stat_columns_grid.addWidget(card, r, c)
            self.stat_columns_grid.setColumnStretch(c, 1)
            self.stat_column_cards[key] = card
        self.stat_columns_wrap.show()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._last_grouped_entries:
            self._populate_stat_columns(self._last_grouped_entries, self.comparison is not None)

    def _clear_rows(self):
        self.loading = False
        self._shown_key = None
        self._clear_stat_columns()
        self.table.clear()
        self.unread_note.hide()
        self.table.setEnabled(True)
        self.chip_row.setEnabled(True)
        self.trace.clear()
        self._fill_chips(())

    def invalidate(self, message='Selection changed; waiting for the current read'):
        self.hover_timer.stop()
        self.read = None
        self.path = ''
        self.session = None
        self.inventory = ()
        self.snapshot_available = False
        self.selections = {}
        self.result = self.comparison = self.current = None
        self._clear_rows()
        self.card.close_if_unpinned()   # a re-read (e.g. clicking back on the window) keeps a pinned popup (LC-5)
        self._show_problem()
        self.status.setText(message)
        self.details_button.setEnabled(False)

    def set_selection(self, read, path, session=None):
        self.card.close_if_unpinned()
        old_key = self._context_key
        key = (read.character, read.job, read.sub_job)
        self._context_key = key
        # A Compare against choice belongs to the set it was made on: another set starts from "before swaps",
        # or its Now column silently shows the old comparison and Change moves with nothing staged.
        old_baseline = self.baseline.currentData() if old_key == key and path == self.path else None
        self.read, self.path, self.session = read, path, session
        self.sets = {s.path: s for s in read.sets}
        self.baseline.blockSignals(True)
        self.baseline.clear()
        self.baseline.addItem(BEFORE_SWAPS, None)
        for other in read.sets:
            if other.path != path:
                self.baseline.addItem(other.path, other.path)
        if old_baseline in self.sets and old_baseline != path:
            self.baseline.setCurrentIndex(self.baseline.findData(old_baseline))
        self.baseline.blockSignals(False)
        self.dual.blockSignals(True)
        self.dual.setVisible(not self.auto_dual_wield())
        self.dual.setChecked(self._dual_state())
        self.dual.blockSignals(False)
        self.recalculate()

    def _source_changed(self):
        self.card.close_if_unpinned()
        self.recalculate()

    # --- scenario -----------------------------------------------------------
    def scenario(self):
        index = self.unity.currentIndex()
        return {} if index == 0 else {'unity_member': True, 'unity_verified': True,
                                     'unity_rank': 1 if index == 1 else 2}

    def auto_dual_wield(self) -> bool:
        """Dual Wield is certain when the main or sub job is NIN or DNC (D37)."""
        return self.read is not None and bool({self.read.job, self.read.sub_job} & set(DUAL_WIELD_JOBS))

    def _dual_key(self):
        return (*(self._context_key or ()), self.path)

    def _dual_state(self) -> bool:
        if self.session is not None:
            return bool(self.session.dual_wield)
        return self._dual_local.get(self._dual_key(), False)

    def _dual_toggled(self, on):
        if self.session is not None:
            self.session.dual_wield = bool(on)
        else:
            self._dual_local[self._dual_key()] = bool(on)
        self.recalculate()

    def context(self) -> dict:
        return {'dual_wield': True} if self.auto_dual_wield() or self._dual_state() else {}

    # --- staged swaps -------------------------------------------------------
    def swaps(self) -> dict:
        return dict(self.session.swaps) if self.session is not None else {}

    def _staged_list(self) -> list:
        staged = self.swaps()
        return [staged[s] for s in SLOTS if s in staged]

    def _item_name(self, item_id) -> str:
        source = self.service.source
        item = source.items.get(item_id) if source is not None else None
        return item.en if item is not None else f'item {item_id}'

    def _baseline_name(self, slot) -> str:
        piece = self.sets[self.path].pieces.get(slot) if self.path in self.sets else None
        return 'not set' if piece is None else 'no gear' if piece.empty else piece.name

    def swap_text(self, swap) -> str:
        """"Body: Old Robe → New Robe": the same words on the chip and in a row's per-swap lines (D21)."""
        return (f'{SLOT_LABELS.get(swap.slot, swap.slot)}: {self._baseline_name(swap.slot)} → {swap.name}'
                + (' (planned)' if swap.planning_only else ''))

    def remove_swap(self, slot):
        """A chip's ✕: remove just that swap and restore the set's own piece (D22). Undo brings it back."""
        if self.session is None or slot not in self.session.swaps:
            return
        self.session.unstage(slot)
        if self.selected_chip == slot:
            self.selected_chip = ''
        self.recalculate()
        self.swaps_changed.emit()

    def select_chip(self, slot):
        """Highlight the rows this swap changed; picking the same chip again clears it."""
        self.selected_chip = '' if slot == self.selected_chip else slot
        for name, (chip, _remove) in self.chips.items():
            chip.setChecked(name == self.selected_chip)
        self._highlight()

    def _fill_chips(self, swaps):
        while self.chip_flow.count():
            holder = self.chip_flow.takeAt(0).widget()
            if holder is not None:
                holder.setParent(None)
                holder.deleteLater()
        self.chips = {}
        if self.selected_chip not in {s.slot for s in swaps}:
            self.selected_chip = ''
        for swap in swaps:
            text = self.swap_text(swap) + (' · Copy no longer found' if swap.lost else '')
            chip = QPushButton(text)
            chip.setCheckable(True)
            chip.setChecked(swap.slot == self.selected_chip)
            chip.setAccessibleName('Staged swap ' + text)
            chip.setToolTip('Select to highlight the stats this swap changes.')
            colour = theme.WARNING if swap.lost else theme.TEXT
            chip.setStyleSheet(f'QPushButton {{ border: 1px solid {theme.BORDER}; border-radius: 10px; '
                               f'padding: 3px 10px; color: {colour}; }}'
                               f'QPushButton:checked {{ border: 2px solid {theme.ACCENT}; }}'
                               f'QPushButton:focus {{ border: 2px solid {theme.TEXT}; }}')
            chip.clicked.connect(lambda _checked=False, slot=swap.slot: self.select_chip(slot))
            remove = QPushButton('✕')
            remove.setAccessibleName('Remove swap ' + text)
            remove.setToolTip('Remove this swap')
            remove.setFixedWidth(30)
            remove.setStyleSheet(f'QPushButton {{ padding: 0; border: 1px solid {theme.BORDER}; border-radius: 10px; }}'
                                 f'QPushButton:focus {{ border: 2px solid {theme.TEXT}; }}')
            remove.clicked.connect(lambda _checked=False, slot=swap.slot: self.remove_swap(slot))
            holder = QWidget()
            holder.setLayout(widgets.hbox(chip, remove, spacing=2))
            self.chip_flow.addWidget(holder)
            self.chips[swap.slot] = (chip, remove)
        self.chip_row.setVisible(bool(self.chips))

    # --- calculation --------------------------------------------------------
    def _show_problem(self, reason: str = '') -> None:
        """I-31: the totals failed (reason given) or work again ('')."""
        self.problem.setVisible(bool(reason))
        self.status.setVisible(not reason)   # the strip replaces the status line while it shows
        self.problem_details_btn.setVisible(bool(reason))
        self.problem_details_btn.setText('Show details')
        self.problem_details.hide()
        if not reason:
            self.problem.clear()
            self.problem.setToolTip('')
            self.problem_details.clear()
            return
        self.problem.setText("Couldn't work out the totals for this set. Your staged swaps are kept; "
                             'try Refresh item data. If it keeps happening, Show details has the reason '
                             'to include in a bug report.')
        self.problem.setToolTip('Reason: ' + reason)
        self.problem_details.setText('Reason (for a bug report): ' + reason)

    def _toggle_problem_details(self) -> None:
        show = self.problem_details.isHidden()
        self.problem_details.setVisible(show)
        self.problem_details_btn.setText('Hide details' if show else 'Show details')

    def recalculate(self, *_args):
        self._show_problem()
        self.details_button.setEnabled(False)
        self.card.close_if_unpinned()
        self.result = self.comparison = self.current = None
        self.selections = {}
        self.inventory = ()
        self.snapshot_available = False
        if self._closed or self.read is None or self.path not in self.sets:
            self._clear_rows()
            return
        self.details_button.setEnabled(True)
        source = self.service.source
        shown_key = (*self._context_key, self.path)
        if source is None:
            if self.service.preparation.loading:
                # D10: the last tally and the staged swaps stay on screen, dimmed, while descriptions load.
                if self._shown_key != shown_key:
                    self._clear_rows()
                self.loading = True
                self.table.setEnabled(False)
                self.chip_row.setEnabled(False)
                self.status.setText(READING)
            else:
                self._clear_rows()
                self._fill_chips(self._staged_list())   # staged swaps stay visible and removable
                self.status.setText('Item data unavailable. ' + (self.service.error or 'Refresh item data to retry.'))
            return
        self._clear_rows()
        self._fill_chips(self._staged_list())
        try:
            self.inventory, self.snapshot_available = observations(self.ctx.inventory_snapshot, self.read.character,
                                                                   self.service.bags)
            other = self.baseline.currentData()
            paths = {self.path, other} - {None}
            self.selections = {p: declared_selection(self.sets[p], source, self.service.names,
                                                     self.read.job, self.service.bags) for p in paths}
            staged = self.swaps()
            own = self.selections[self.path]
            after = self.session.effective_slots(own) if staged else own
            # Only requested equipment can affect either side. Material stacks and unrelated equipment
            # must not expand into physical units on every recalculation. Staged pieces count (R20).
            wanted_ids = {s['item_id'] for selection in (*self.selections.values(), after)
                          for s in selection.slots if s['state'] == 'selected'}
            self.inventory = tuple(row for row in self.inventory if row['item_id'] in wanted_ids)
            if not self.snapshot_available:
                self.status.setText('No inventory snapshot yet, so nothing can be counted. '
                                    'Item details still work. Refresh inventory in game.')
                return
            ready = tuple(b['id'] for b in self.service.bags if b.get('equippable') is True)

            def evaluate(selection, planned=()):
                return self.service.cache.evaluate(list(selection.slots), source, job=self.read.job, mode='owned',
                                                   scenario=self.scenario(), inventory=self.inventory,
                                                   character=self.read.character, bindings=selection.bindings,
                                                   snapshot_available=True, equippable_bag_ids=ready,
                                                   context=self.context(), planned=tuple(planned),
                                                   slot_scoped_legality=True)
            self.current = evaluate(own)
            planned = [s.slot for s in staged.values() if s.planning_only and not s.lost]
            self.result = evaluate(after, planned) if staged else self.current
            self.comparison = evaluate(self.selections[other]) if other else self.current if staged else None
            self._after_selection = after
            self._publish()
            self._shown_key = shown_key
        except (ValueError, KeyError, TypeError) as error:
            self.result = self.comparison = self.current = None
            self._clear_rows()
            self._fill_chips(self._staged_list())
            self.status.setText('')
            self._show_problem(str(error) or type(error).__name__)

    # --- display --------------------------------------------------------------
    def _cell(self, contribution, result, key) -> tuple:
        """(text, unsure). D6 with I-32 option 4: "?" only for an effect whose amount is unknown (Unity standing);
        a number, or 0 when nothing read touches the stat, is unsure when unread text could still change it."""
        if contribution is None:
            return '0', not verified_zero(result, key)
        unknown = [e for e in contribution.trace if e.value is None]
        if unknown and len(unknown) == len(contribution.trace):
            return '?', False
        if unknown:
            return f'{contribution.known} + ?', False
        return f'{contribution.known}', not contribution.complete

    def _swap_lines(self, key, staged):
        """Per-swap amounts for one counted stat, plus a "Whole set" line for bonuses no slot owns (D21, D42)."""
        def traces(result):
            c = next((c for c in result.contributions if (c.recipient, c.stat, c.unit) == key), None)
            return c.trace if c else ()
        before, after = traces(self.current), traces(self.result)
        lines = []
        for slot in SLOTS:
            swap = staged.get(slot)
            if swap is None:
                continue
            old = [e for e in before if e.slot == slot]
            new = [e for e in after if e.slot == slot]
            if not old and not new:
                continue
            if any(e.value is None for e in old + new):
                lines.append((self.swap_text(swap), '?', (slot,)))
                continue
            amount = sum(e.value for e in new) - sum(e.value for e in old)
            if amount:
                lines.append((self.swap_text(swap), signed(amount), (slot,)))
        for rule_id in sorted({e.rule_id for e in (*before, *after) if not e.slot}):
            old = sum(e.value or 0 for e in before if not e.slot and e.rule_id == rule_id)
            new = sum(e.value or 0 for e in after if not e.slot and e.rule_id == rule_id)
            if old == new:
                continue
            name, members = WHOLE_SET.get(rule_id, ('Set bonus', None))
            baseline_ids = {r['slot']: r.get('item_id') for r in self.selections[self.path].slots}
            involved = tuple(slot for slot in SLOTS if slot in staged and (
                members is None or (baseline_ids.get(slot) in members) != (staged[slot].item_id in members)))
            names = ', '.join(SLOT_LABELS.get(s, s) for s in involved)
            lines.append((f'Whole set · {name}: {signed(old)} → {signed(new)}' + (f' ({names})' if names else ''),
                          signed(new - old), involved))
        return lines

    def _conditional_text(self, marker, key):
        item_id, raw, condition = key
        return f'{marker}{raw} · {condition or "conditional"} · {self._item_name(item_id)}'

    def _conditional_lines(self, comparing):
        def entries(result):
            return {(item_id, entry.raw, entry.condition): slot for slot, item_id, entry in result.conditional}
        after = entries(self.result)
        if not comparing:
            return [self._conditional_text('', k) for k in after]
        now = entries(self.comparison)
        return ([self._conditional_text('+ ', k) for k in after if k not in now]
                + [self._conditional_text(MINUS + ' ', k) for k in now if k not in after])

    def _unread_lines(self, comparing, no_stat=False):
        """Couldn't read (text that could change a total), or with no_stat the understood lines that change no
        counted stat (option 2: listed once, never a reason to doubt a total)."""
        def entries(result):
            found = {}
            for u in result.unresolved:
                if touches_no_stat(u) == no_stat:
                    found.setdefault((u.item_id, u.raw, u.reason), None)
            if not no_stat:
                for slot, reason in result.not_counted:
                    found.setdefault((None, SLOT_LABELS.get(slot, slot), 'not counted: ' + reason.split(': ', 1)[-1]),
                                     None)
            return found
        after = entries(self.result)
        now = entries(self.comparison) if comparing else {}
        lines = []
        for key in list(after) + [k for k in now if k not in after]:
            item_id, raw, reason = key
            where = '' if not comparing else (' · in both' if key in after and key in now else
                                              ' · swapping in' if key in after else ' · in the set now')
            item = f' · {self._item_name(item_id)}' if item_id is not None else ''
            lines.append(f'{raw} · {reason}{item}{where}')
        return lines

    def _section(self, title):
        item = QTreeWidgetItem([title])
        font = item.font(0)
        font.setBold(True)
        item.setFont(0, font)
        item.setFlags(Qt.ItemIsEnabled)
        self.table.addTopLevelItem(item)
        item.setFirstColumnSpanned(True)
        item.setExpanded(True)
        return item

    def section(self, title):
        """The section's top-level row, or None when it has nothing to show (D6: empty sections are left out)."""
        for i in range(self.table.topLevelItemCount()):
            if self.table.topLevelItem(i).text(0) == title:
                return self.table.topLevelItem(i)
        return None

    def rows(self, title):
        section = self.section(title)
        return [section.child(i) for i in range(section.childCount())] if section else []

    def summary(self) -> tuple:
        """(staged swaps, stats changed, unknown changes) for the footer line (D18)."""
        changes = [row.text(3) for row in self.rows(COUNTED)]
        return (len(self.swaps()), sum(1 for c in changes if c and c != '?' and c != '0'),
                sum(1 for c in changes if c == '?'))

    def _publish(self):
        staged = self.swaps()
        after, now = self.result, self.comparison
        comparing = now is not None
        same_set = self.baseline.currentData() is None
        if after.diagnostics:
            self.status.setText("Can't total this set: " + '; '.join(after.diagnostics))
        elif staged:
            planned = sum(1 for s in staged.values() if s.planning_only)
            self.status.setText(f"{len(staged)} swap{'' if len(staged) == 1 else 's'} staged · not saved"
                                + (f' · includes {planned} planned (base stats, augments unknown)' if planned else '')
                                + (' · the Lua read was incomplete' if self.read.partial else ''))
        else:
            self.status.setText(HOW_TO + ('\nThe Lua read was incomplete.' if self.read.partial else ''))
        counted = []
        grouped_cols: dict[str, list] = {'base': [], 'combat': [], 'magic': [], 'utility': []}
        muted = QBrush(QColor(theme.MUTED))
        for key, a, b, delta in comparable_rows(after, now):
            if comparing:
                # Slots neither set names are the same on both sides of a before/after of one set.
                sure = ((a is None or a.complete) and (b is None or b.complete) and not self.read.partial
                        and (same_set or not (after.partial or now.partial)))
                amounts_known = all(e.value is not None for c in (a, b) if c for e in c.trace)
                if delta is None and amounts_known:
                    # Option 4: a side nothing read touches counts as 0, shown unsure, never "?".
                    delta, sure = (a.known if a else 0) - (b.known if b else 0), False
                change = ('?', False) if delta is None else (signed(delta), not sure)
                cells = (self._cell(b, now, key), self._cell(a, after, key), change)
            else:
                cells = (self._cell(a, after, key), ('', False), ('', False))
            label = stat_label(key)
            val_shown = cells[1][0] if comparing else cells[0][0]
            chg_shown = cells[2][0] if comparing else ''
            unsure_shown = cells[2][1] if comparing else cells[0][1]
            grouped_cols[stat_group_for(key)].append((label, val_shown, chg_shown, unsure_shown))
            row = QTreeWidgetItem([label] + [text for text, _unsure in cells])
            row.setData(0, KEY_ROLE, key)
            row.setToolTip(0, key[2])
            for column, (_text, unsure) in zip((1, 2, 3), cells):
                row.setTextAlignment(column, Qt.AlignRight | Qt.AlignVCenter)
                row.setData(column, UNSURE_ROLE, unsure)
                if unsure:
                    row.setForeground(column, muted)
                    row.setToolTip(column, UNSURE_TIP)
            touched, spanned = set(), []
            for text, amount, slots in (self._swap_lines(key, staged) if staged else ()):
                # One spanned line, amount first, so a long item name is never cut to fit the Stat column.
                child = QTreeWidgetItem([f'{amount}  {text}', '', '', amount])
                child.setData(0, SLOTS_ROLE, list(slots))
                child.setToolTip(0, text)
                row.addChild(child)
                spanned.append(child)
                touched.update(slots)
            row.setData(0, SLOTS_ROLE, sorted(touched))
            counted.append((row, spanned))
        if counted:
            self._populate_stat_columns(grouped_cols, comparing)
            self._section(COUNTED).addChildren([row for row, _spanned in counted])
            for _row, spanned in counted:
                for child in spanned:
                    child.setFirstColumnSpanned(True)
        unread = self._unread_lines(comparing)
        for title, lines in ((CONDITIONAL, self._conditional_lines(comparing)), (UNREAD, unread),
                             (NOT_A_STAT, self._unread_lines(comparing, no_stat=True))):
            if lines:
                section = self._section(title)
                for text in lines:
                    child = QTreeWidgetItem([text])
                    child.setToolTip(0, text)
                    section.addChild(child)
                    child.setFirstColumnSpanned(True)
                if title == NOT_A_STAT:
                    section.setExpanded(False)   # weapon damage, on-hit effects...: there, but out of the way
        self.unread_note.setText(unread_note(len(unread)) if unread else '')
        self.unread_note.setVisible(bool(unread))
        self._highlight()
        self._publish_trace()
        self.published.emit()

    def _highlight(self):
        """D21: the selected chip's rows stand out by weight, a cyan tint and cyan text (the accent, never a
        good/bad colour). I-25: bold and a 12% tint alone were too subtle to spot on the dark table."""
        tint, clear, accent = QBrush(QColor(34, 211, 238, 64)), QBrush(), QColor(theme.ACCENT)
        for row in self.rows(COUNTED):
            for item in (row, *(row.child(i) for i in range(row.childCount()))):
                on = bool(self.selected_chip) and self.selected_chip in (item.data(0, SLOTS_ROLE) or ())
                font = item.font(0)
                font.setBold(on)
                for column in range(4):
                    item.setFont(column, font)
                    item.setBackground(column, tint if on else clear)
                    item.setData(column, Qt.ForegroundRole, accent if on else None)

    def highlighted(self) -> list:
        return [row.text(0) for row in self.rows(COUNTED) if row.font(0).bold()]

    def _publish_trace(self):
        from ..core.equipment_hands import EVIDENCE_REVISION, hand_evidence
        other = self.baseline.currentData()
        sides = [('AFTER' if self.comparison is not None else 'THIS SET', self.result, self._after_selection, self.path)]
        if self.comparison is not None:
            sides.append(('NOW', self.comparison, self.selections[other or self.path], other or self.path))
        ready = tuple(b['id'] for b in self.service.bags if b.get('equippable') is True)
        trace = []
        for label, result, selection, path in sides:
            trace += [f'{label}: {path}', 'Scenario: ' + str(self.scenario() or 'unknown Unity'),
                      'Dual wield: ' + ('yes' if self.context() else 'unconfirmed'),
                      'Resource: ' + self.service.source.fingerprint,
                      'Saved snapshot character: ' + self.read.character,
                      'Snapshot timestamp: ' + str((self.ctx.settings.get('inventory_updated') or {}).get(self.read.character, 'unavailable'))]
            trace += [f'{slot}: {state}' for slot, state in result.slot_states]
            trace += [f'{slot}: omitted' for slot in SLOTS if slot not in dict(result.slot_states)]
            trace += [f'{slot}: planned (base stats only)' for slot in result.planned]
            trace += [f'{slot}: not counted: {reason}' for slot, reason in result.not_counted]
            for slot in selection.slots:
                if slot['slot'] in ('main', 'sub') and slot['state'] == 'selected':
                    item = self.service.source.items.get(slot['item_id'])
                    evidence = hand_evidence(item) if item else None
                    if evidence:
                        trace.append(f'{slot["slot"]}: hand evidence {EVIDENCE_REVISION} / '
                                     f'{evidence.item_id} / {evidence.hand_type} / '
                                     f'{evidence.url} / {evidence.locator}')
                    else:
                        trace.append(f'{slot["slot"]}: hand type evidence unavailable')
            owned = [s for s in selection.slots if s['slot'] not in result.planned]
            allocation = allocate_requirements(owned, self.inventory, self.read.character,
                                               selection.bindings, equippable_bag_ids=ready)
            copies = list(units(self.inventory))
            for slot, match in allocation.items():
                if not match['owned']:
                    trace.append(f'{slot}: distinct copy unavailable')
                elif match['ambiguous']:
                    trace.append(f'{slot}: matching observations ambiguous; no unique copy assertion')
                else:
                    copy = copies[match['unit']]
                    trace.append(f"{slot}: observed {copy.get('bag') or 'bag unavailable'} · "
                                 f"augments/rank/path {copy.get('augments') or 'none recorded'} · "
                                 + ('ready in saved snapshot' if match['ready'] else 'bag readiness unconfirmed'))
            for contribution in result.contributions:
                trace += [f'{contribution.recipient} / {contribution.stat}: known {contribution.known} {contribution.unit}']
                for effect in contribution.trace:
                    rule = RULES[effect.rule_id]
                    trace += [f'  {effect.slot or "loadout (once)"} · item {effect.item_id or "qualifying membership"} · '
                              f'{effect.value if effect.value is not None else effect.bounds} · {effect.condition} · '
                              f'{effect.rule_id} · evidence {", ".join(rule.evidence)} · {effect.raw}']
            trace += ['UNCALCULATED: ' + u.reason + ': ' + u.raw for u in result.unresolved]
            trace += list(result.diagnostics) + list(selection.diagnostics) + ['']
        self.trace.setPlainText('\n'.join(trace))

    def card_payload(self, slot):
        if not self.read or self.path not in self.sets:
            return None
        piece = self.sets[self.path].pieces.get(slot)
        if piece is None or piece.empty:
            return None
        selection = self.selections.get(self.path)
        record = next((r for r in selection.slots if r['slot'] == slot and r['state'] == 'selected'), None) if selection else None
        observed, status = None, ''
        if record:
            observed, status = allocated_copy(selection, self.inventory, self.read.character, slot,
                                               tuple(b['id'] for b in self.service.bags if b.get('equippable') is True))
        obs = [r for r in self.inventory if record and r.get('item_id') == record['item_id']]
        other_char = None
        if record and not obs:
            for ch, rows in (self.ctx.inventory_snapshot or {}).items():
                if ch.startswith('Imported: ') or ch.casefold() == self.read.character.casefold():
                    continue
                hit = next((r for r in (rows or ()) if r.get('item_id') == record['item_id']), None)
                if hit is not None:
                    other_char = (ch, hit.get('bag', ''))
                    break
        notes = []
        if piece.inherited_from:
            notes.append(('info', f'From {piece.inherited_from}'))
        if piece.bag:
            notes.append(('info', f'Set expects this in {normalize_bag_name(piece.bag)}.'))
        if record and self.snapshot_available:
            low = str(status or '').casefold()
            if 'ambiguous' in low and len(obs) > 1:
                notes.append(('info', f'You own {len(obs)} copies — pick one above to inspect its augments.'))
            elif observed is None and obs:
                notes.append(('warning', 'Set asks for different augments or bag.'))
            elif 'distinct copy' in low or low.startswith('only '):
                notes.append(('warning', 'Not enough copies in your bags for every slot in this set.'))
        return {
            'item_id': record['item_id'] if record else None,
            'name': piece.name,
            'observed': observed,
            'observations': obs,
            'other_character': other_char,
            'snapshot_available': self.snapshot_available,
            'target_augments': piece.augments if not observed else (),
            'notes': notes,
        }

    def staged_compare_payloads(self, slot):
        swap = self.swaps().get(slot)
        if swap is None:
            return None
        piece = self.sets[self.path].pieces.get(slot) if self.path in self.sets else None
        now_payload = self.card_payload(slot)
        if now_payload is None:
            msg = 'Slot is unequipped in this set' if (piece is not None and piece.empty) else 'Nothing in this slot'
            now_payload = {'empty_slot': True, 'empty_message': msg}
        obs = [r for r in self.inventory if r.get('item_id') == swap.item_id]
        observed = None
        if not swap.planning_only:
            if swap.pin is not None:
                observed = next((r for r in obs if swap.pin.matches(r)), None)
            if observed is None and obs:
                observed = obs[0]
        notes = []
        if swap.planning_only:
            notes.append(('info', "Planned — you don't own this yet. Counts its listed stats without augments."))
        else:
            notes.append(('info', f'Staged for {SLOT_LABELS.get(slot, slot)}.'))
        swap_payload = {
            'item_id': swap.item_id,
            'name': swap.name,
            'observed': observed,
            'observations': [] if swap.planning_only else obs,
            'snapshot_available': self.snapshot_available,
            'notes': notes,
        }
        return now_payload, swap_payload, bool(swap.planning_only)

    def _slot_anchor(self, slot, invoker):
        target = invoker
        if hasattr(self, 'grid') and invoker is self.grid and slot in self.grid.cells:
            target = self.grid.cells[slot]
        if target is None:
            return None
        return QRect(target.mapToGlobal(QPoint(0, 0)), target.size())

    def show_item(self, slot, invoker, *, transient=False, anchor_rect=None, avoid_right=False):
        if not transient:
            self.selected_slot = slot
        anchor = anchor_rect or self._slot_anchor(slot, invoker)
        staged = self.staged_compare_payloads(slot) if slot else None
        if staged is not None:
            now_p, swap_p, planned = staged
            self.card.present_compare(now_p, swap_p, invoker, transient=transient, anchor_rect=anchor,
                                      avoid_right=avoid_right, staged=True, planned=planned)
            return
        payload = self.card_payload(slot)
        if payload:
            self.card.present(payload, invoker, transient=transient, anchor_rect=anchor, avoid_right=avoid_right)
        elif not transient:
            self.status.setText(self.status.text().split('\n')[0] + '\nChoose a declared item in the grid to inspect.')

    def show_selected_item(self):
        slot = self.grid.focused_slot() if hasattr(self, 'grid') else self.selected_slot
        self.show_item(slot, self.details_button)

    def closeEvent(self, event):
        self._closed = True
        self.invalidate('Analysis closed')
        self.card.invalidate()
        super().closeEvent(event)
