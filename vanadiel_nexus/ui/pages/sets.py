"""Sets: every GearSwap set in the character's job file, drawn as the in-game 4×4 equipment grid.

    ┌ [Search sets or items…] [Character ▾] [Job ▾] [Sub ▾] [⟳ Reload files] ─────────────────────────┐
    │ Lua read 2 min ago · Inventory from 1 Nov 14:20              Game is on SMN/WHM · Follow game    │
    ├ From your Lua (read-only) ┬ ⚠ 2 need attention ──────────────────┬ Head ────────────────────────┤
    │ Weapon skill (12)         │ SavageBlade.Attack                   │ Hashishin Kavuk +2 · owned   │
    │   SavageBlade.Attack  ⚠2  │ Weapon skill · BLU.lua · 15/16 set   │ (slides over the grid when   │
    │   ↪ savage                │ [4×4 EquipGrid]                      │  the window is narrow)       │
    │ Idle (4) …                │ Needs attention · 2                  │                              │
    └───────────────────────────┴──────────────────────────────────────┴──────────────────────────────┘

The page only reads: the job file runs in a sandboxed child process (core/gearswap_reader), one read at a time,
latest request wins. Nothing here writes to disk except the sets_character and sets_tree_width settings.
Spec: docs/SET-MANAGER-DESIGN-REVIEW.md (layout, states, keyboard) and SET-MANAGER-ENG-REVIEW.md.
"""
import os
import time
from types import SimpleNamespace

from PySide6.QtCore import (QEasingCurve, QEvent, QObject, QPoint, QPropertyAnimation, QRect, QRunnable, Qt, QThreadPool,
                            QTimer, Signal)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QBoxLayout, QCheckBox, QComboBox, QFrame, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit,
    QDialog, QMenu, QMessageBox,
    QPlainTextEdit, QScrollArea, QSizePolicy, QSplitter, QStackedWidget, QTabWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)
from shiboken6 import isValid

from ...core import (controls_edit, framework_edit, framework_read, framework_writer, gear_guides, gearswap_files,
                     gearswap_reader, guide_destinations, item_res, item_text, overlay_items, set_manager, settings_edit,
                     weapon_sets)
from ...core.equipment_analysis import Selection, declared_selection, observations
from ...core.swap_session import CopyRef, SwapRefused, SwapSession
from ...core.jobs import ALL_FFXI_JOBS
from .. import framework_dialogs, framework_recovery, guide_fill, item_icons as ui_item_icons, keys, theme, weapon_set_dialogs, widgets
from ..equip_grid import SLOT_LABELS, CellData, EquipGrid, describe
from ..item_links import add_open_actions
from ..equipment_analyzer import EquipmentAnalyzer
from ..equipment_details import hover_popups_enabled
from ..swap_review import SwapReview
from .base import Page

JOBS = [job for job in ALL_FFXI_JOBS if job != 'All']
PANEL_WIDTH = 330
TREE_MIN = 200
TREE_CAPTION_LUA = 'From your Lua (read-only)'
TREE_CAPTION_NEXUS = 'From your Nexus GearSwap profile'
PATH_ROLE = Qt.UserRole
ALIAS_ROLE = Qt.UserRole + 1
STAGED_ROLE = Qt.UserRole + 2   # staged swap count on a set's tree row (D11)
MISSING_ROLE = Qt.UserRole + 3  # a set with staged swaps that the latest read no longer has (D34)
TIP_ROLE = Qt.UserRole + 4      # a set row's tooltip before the staged-swap count is added (2026-12-06)
FAMILY_ROLE = Qt.UserRole + 5   # mode family name on a tree group header ('Engaged', 'Idle', 'WS', 'Casting')

MODE_FAMILIES = (
    ('Engaged', 'Engaged', ('engaged',)),
    ('Idle', 'Idle', ('idle',)),
    ('WS', 'Weapon skill', ('precast', 'WS')),
    ('Casting', 'Casting', ('midcast',)),
)
MODE_FAMILY_BY_NAME = {fam: (label, prefix) for fam, label, prefix in MODE_FAMILIES}
MODE_FAMILY_BY_LABEL = {label: (fam, prefix) for fam, label, prefix in MODE_FAMILIES}
CUSTOM_MODES_UPDATE_MSG = 'Update the installed GearSwap framework to use custom modes.'


def _mode_destination_path(family: str, name: str) -> tuple[str, ...]:
    entry = MODE_FAMILY_BY_NAME.get(family)
    if entry is not None:
        return (*entry[1], name)
    return ('utility', family, name)


def _staged_dot() -> QIcon:
    """The cyan dot on sets with staged swaps (D11)."""
    pixmap = QPixmap(10, 10)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(theme.ACCENT))
    painter.drawEllipse(1, 1, 8, 8)
    painter.end()
    return QIcon(pixmap)


def _split_read_warnings(warnings) -> tuple[list[str], list[str]]:
    """Separate gear eligibility warnings from skipped-hotkey warnings, stripping any `Sets/<JOB>.lua:line: ` prefix."""
    gear, hotkeys = [], []
    for raw in warnings or ():
        text = str(raw or '')
        if " can't be worn by " in text or " can't be equipped in " in text:
            if text.startswith('Sets/') and ': ' in text:
                text = text.split(': ', 1)[1]
            gear.append(text)
        else:
            hotkeys.append(text)
    return gear, hotkeys


def staged_text(swaps: int, sets: int) -> str:
    return f"{swaps} staged swap{'' if swaps == 1 else 's'} on {sets} set{'' if sets == 1 else 's'}"


_OVERLAY_HELP = {gearswap_reader.render_path(list(path)): text for path, text in overlay_items.LABELS.items()}


def _overlay_tooltip(path: str) -> str:
    """Plain-language explanation for known overlay/one-piece sets (LC-14); falls back to the set path."""
    return _OVERLAY_HELP.get(path) or path


def short_path(path: str) -> str:
    """'sets.SavageBlade.Attack' → 'SavageBlade.Attack'."""
    return path[5:] if path.startswith('sets.') else path[4:] if path.startswith('sets[') else path


def framework_location(read, path: str, slot: str):
    """I29: where a Nexus set's slot lives: (Sets/<JOB>.lua path, line or None, Ctrl+F text or None).
    The 5-line <Character>_<JOB>.lua only loads the framework; the sets are in the profile's Sets file, as
    `cure = { path = {'midcast', 'Cure'}, slots = {...} }`, so `sets.midcast.Cure` finds nothing there."""
    info = read.framework
    profile_dir = getattr(info, 'profile_dir', None)
    if not profile_dir:
        return read.path, None, None
    sets_file = os.path.join(profile_dir, 'Sets', f'{read.job}.lua')
    def_id = (getattr(info, 'definition_by_path', None) or {}).get(path)
    if def_id is None:
        return sets_file, None, None
    targets = (getattr(info, 'edit_targets', None) or {}).get(def_id) or {}
    span = (((targets.get('slots') or {}).get(slot) or {}).get('value_span')
            or (targets.get('slots_table') or {}).get('table_span') or {})
    if span.get('file'):
        sets_file = os.path.join(profile_dir, *span['file'].split('/'))
    return sets_file, span.get('line'), f'{def_id} = {{'


def framework_location_text(read, path: str, slot: str) -> str:
    """I36: `BLU.lua, line 43 · search for idleRefresh = {`; searching for sets.idle.Refresh finds nothing."""
    sets_file, line, search = framework_location(read, path, slot)
    text = os.path.basename(sets_file) + (f', line {line}' if line else '')
    return f'{text} · search for {search}' if search else text


def relative_time(then: float, now: float = None) -> str:
    seconds = max(0, (now or time.time()) - then)
    if seconds < 60:
        return 'just now'
    if seconds < 3600:
        return f'{int(seconds // 60)} min ago'
    if seconds < 86400:
        return f'{int(seconds // 3600)} h ago'
    return time.strftime('%d %b %H:%M', time.localtime(then))


def attention_sentence(slot: str, status, character: str) -> str:
    label = SLOT_LABELS[slot]
    name = status.piece.name if status.piece else ''
    if status.kind == 'unreachable':
        where = 'on a storage slip' if status.detail == 'on a slip' else f'in {status.bag}'
        return f"{label}: {name} is {where}. GearSwap can't equip it from there."
    if status.kind == 'other_character':
        return f"{label}: {name} is {status.detail[0].lower() + status.detail[1:]}, not {character}."
    if status.kind == 'unknown':
        if status.detail == 'Wrong slot':
            return f"{label}: {name} can't go in this slot."
        return f'{label}: "{name}" isn\'t in the game data. Check the spelling.'
    detail = status.detail if status.detail != 'Not owned' else 'not owned'
    return f'{label}: {name}: {detail}.'


def cell_for(slot: str, status) -> CellData:
    piece = status.piece
    name = piece.name if piece else ''
    kind = status.kind
    caption = ''
    if kind == 'owned':
        caption = status.bag
    elif kind == 'unreachable':
        caption = f'⚠ {status.detail}'
    elif kind == 'missing':
        caption = '✕ Not owned' if status.detail == 'Not owned' else status.detail
    elif kind in ('other_character', 'unknown', 'no_snapshot'):
        caption = status.detail
    tooltip = ''
    if piece and name:
        lines = [name] + list(piece.augments)
        if piece.bag:
            lines.append(f'Must be in {piece.bag}')
        tooltip = '\n'.join(lines)
    cell = CellData(slot, name, kind, caption, tooltip, note=status.note, origin=origin_for(piece))
    help_text = ORIGIN_HELP.get(cell.origin.split(' ')[0], '')
    if cell.origin.startswith('From '):   # the card may shorten the name (I-27); the tooltip gives it whole
        help_text += f' This piece comes from {cell.origin[5:]}.'
    cell.tooltip = '\n'.join(filter(None, [tooltip, help_text]))
    cell.accessible_name = describe(cell)
    return cell


# I27: the two ways "Remove from set…" can take a piece out of a Nexus set, in player words.
REMOVE_CHOICES = {
    'leave': ('Leave the slot alone', "this set stops changing the slot, so whatever you're wearing there stays on."),
    'unequip': ('Take the piece off', 'this set unequips the slot, so it is empty while the set is worn.'),
}

# D13 origin line in player words (sandbox reads: R18's four labels; "Left empty" is framework-only).
ORIGIN_HELP = {
    'Set': 'Set here: this set names the piece itself.',
    'From': 'From another set: this set gets the piece from the set it builds on.',
    'Removes': 'Removes gear: the set unequips this slot on purpose.',
    'Not': "Not set: the set doesn't name this slot, so whatever you're wearing there stays on.",
    'Left': ("Left empty: this Nexus set leaves the slot alone on purpose, even where the set it builds on names a "
             "piece. Not set would take that piece."),
}


def origin_for(piece) -> str:
    if piece is None:
        return 'Not set'
    if piece.empty:
        return 'Removes gear'
    if piece.inherited_from:
        return f'From {short_path(piece.inherited_from)}'
    return 'Set here'


def staged_cell(cell: CellData, swap) -> CellData:
    """The slot card for a staged swap (D13, D8): new name, the baseline struck through, Staged/Planned."""
    if cell.state == 'not_set':
        baseline = 'Not specified'
    elif cell.state == 'empty':
        baseline = 'Unequip'
    else:
        baseline = cell.name
    planned = swap.planning_only
    state = 'missing' if planned or swap.lost else 'owned'
    staged = CellData(cell.slot, swap.name, state, '' if planned else (swap.pin.bag if swap.pin else ''),
                      badge=cell.badge, note=cell.note, origin=cell.origin,
                      staged='planned' if planned else 'staged', baseline_name=baseline,
                      problem='Copy no longer found' if swap.lost else '')
    staged.tooltip = '\n'.join(filter(None, [
        f"{'Planned' if planned else 'Staged'}: {swap.name}", f'In the set now: {baseline}',
        'This copy is no longer in your inventory. Choose another copy or remove the swap.' if swap.lost else '',
        'Nothing is saved yet.']))
    staged.accessible_name = describe(staged)
    return staged


def set_keys(read, path) -> list:
    """The path keys of the set at `path` in `read` (aliases included), or []."""
    if read is None or not path:
        return []
    for set_read in read.sets or ():
        if set_read.path == path or path in (set_read.aliases or ()):
            return [str(k) for k in set_read.keys or []]
    return []


class _ReadSignals(QObject):
    done = Signal(int, object)


class _ReadTask(QRunnable):
    def __init__(self, generation: int, args: dict):
        super().__init__()
        self.generation = generation
        self.args = args
        self.signals = _ReadSignals()

    def run(self):
        try:
            result = gearswap_reader.read_job(**self.args)
        except Exception as error:  # never leave the page waiting
            result = gearswap_reader.JobRead(self.args['character'], self.args['job'], self.args['sub_job'], '',
                                             False, {}, error=f'{type(error).__name__}: {error}')
        self.signals.done.emit(self.generation, result)


class _ClickLabel(QLabel):
    clicked = Signal()

    def __init__(self, text=''):
        super().__init__(text)
        self.setWordWrap(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setTextFormat(Qt.PlainText)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class _Message(QWidget):
    """A centred message for the whole page or for a read error, with an optional button and details."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addStretch(1)
        self.title = widgets.label('', 'SectionTitle', wrap=True)
        self.title.setAlignment(Qt.AlignCenter)
        self.title.setTextFormat(Qt.PlainText)
        self.detail = widgets.label('', 'Caption', wrap=True)
        self.detail.setAlignment(Qt.AlignCenter)
        self.detail.setTextFormat(Qt.PlainText)
        self.action = widgets.button('', on_click=lambda: self._on_action and self._on_action())
        self._on_action = None
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setMaximumWidth(640)
        lay.addWidget(self.title)
        lay.addWidget(self.detail)
        lay.addLayout(widgets.hbox(None, self.action, None))
        lay.addLayout(widgets.hbox(None, self.details, None))
        lay.addStretch(2)

    def show_message(self, title: str, detail: str = '', action: str = '', on_action=None, details: str = ''):
        self.title.setText(title)
        self.detail.setText(detail)
        self.detail.setVisible(bool(detail))
        self._on_action = on_action
        self.action.setText(action)
        self.action.setVisible(bool(action))
        self.details.setPlainText(details)
        self.details.setVisible(bool(details))
        lines = min(8, max(1, details.count('\n') + 1))
        self.details.setFixedHeight(self.details.fontMetrics().lineSpacing() * lines + 16)


class SetsPage(Page):
    title = 'Sets'
    key = 'sets'

    def __init__(self, ctx):
        super().__init__(ctx)
        # Construction does no I/O: the combos fill and the first read starts in on_shown (eng D13).
        self._generation = 0
        self._latest = 0
        self._busy = False
        self._pending = None
        self._fill_after_read = None   # (guide_id,) asked for while a read was running (Guides → Sets)
        self._select_after_read = None  # set path to show once the next read lands (New set…)
        self._focus_choice = None
        self._shown_once = False
        self._filter_installed = False
        self.pinned = False
        self._followed = None  # the last game (character, job, sub) this page tried to follow
        self.read = None
        self.views = []
        self.view_by_path = {}
        self.current_path = ''
        self.current_slot = ''
        self._read_key = None
        self._previous_cells = {}
        self._snapshot_state = 'absent'
        self._items = {}
        self._missing_items = {}
        self._missing_group = None
        self._custom_mode_meta = {}          # set_path -> dict(family, value, state, path, definition_id)
        self._empty_mode_destinations = {}   # set_path -> tuple(path_keys) for undeclared mode slots
        self._empty_mode_base = {}           # set_path -> base short path e.g. 'engaged', 'idle'
        self._family_add_buttons = {}        # family -> '+ Add mode' QPushButton on the tree header
        self.read_count = 0
        # Staged swaps per set while the app runs: a plain dict keyed (Windower folder, character, job, sub job,
        # set path), the read key plus the set path (D27/D33). Sessions on sets a re-read lacks are kept (D34).
        self.sessions = {}
        self.swap_targets = {}   # (session key, slot) -> 'base' when D24's toggle sends the change to the base set
        self._base_cells = ('', {})  # (set path, its slot cards before staged swaps are laid over)

        # Toolbar
        self.toolbar = widgets.SearchToolbar('Search sets or items…', flow=True)   # S5: wraps at 130%
        self.toolbar.search.setAccessibleName('Search sets or items')
        self.character_combo = QComboBox()
        self.character_combo.setAccessibleName('Character')
        self.job_combo = QComboBox()
        self.job_combo.setAccessibleName('Job')
        self.sub_combo = QComboBox()
        self.sub_combo.setAccessibleName('Sub job')
        self.sub_combo.addItems(['None'] + JOBS)
        self.reload_btn = widgets.button('⟳ Reload files', 'ghost', self._reload_files,
                                         'Read the Lua files again (F5)')
        self.selector_labels = {}
        for text, combo in (('Character', self.character_combo), ('Main job', self.job_combo), ('Sub job', self.sub_combo)):
            field = QWidget()
            lay = QVBoxLayout(field)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(4)
            caption = widgets.label(text, 'Caption')
            caption.setBuddy(combo)
            combo.setAccessibleName(text)
            lay.addWidget(caption)
            lay.addWidget(combo)
            self.selector_labels[text] = caption
            self.toolbar.add(field)
        self.toolbar.add(self.reload_btn)
        # Contract v1.2 section 5: fill framework sets from the Guides (Nexus profiles with declared destinations).
        self.fill_btn = widgets.button('Fill from Guides ▾', 'ghost', tooltip='Fill GearSwap sets from the Guides '
                                       'with gear you own (Nexus profiles only)')
        fill_menu = QMenu(self.fill_btn)
        fill_menu.addAction('Fill GearSwap Set from Guide…', lambda: self.open_fill_from_guide())
        fill_menu.addAction('Auto-Build Job Sets from My Inventory…', self.open_auto_build)
        fill_menu.addSeparator()
        fill_menu.addAction('Use an Owned Item for a One-Piece Set…', self.open_overlay_item)
        self.fill_btn.setProperty('ownArrow', True)  # I2: the ▾ in the label is the only arrow
        self.fill_btn.setMenu(fill_menu)
        self.fill_btn.hide()
        self.toolbar.add(self.fill_btn)
        # Contract v1.3: Tier 1 switches and per-job Lockstyle & Macros, saved into the profile's Settings.lua.
        self.gs_settings_btn = widgets.button('GearSwap settings…', 'ghost', self.open_framework_settings,
                                              'Tier 1 gear features, lockstyle and macro books (Nexus profiles only)')
        self.gs_settings_btn.hide()
        self.toolbar.add(self.gs_settings_btn)
        # Contract v1.4: create an empty declared set (idle.Town, utility.Kiting, ...) without a guide row.
        self.new_set_btn = widgets.button('New set…', 'ghost', self.open_new_set,
                                          'Create an empty set this job can use, then fill it here (Nexus profiles '
                                          'only)')
        self.new_set_btn.hide()
        self.toolbar.add(self.new_set_btn)
        # S4 (owner, 2026-12-07): make, rename and delete Weapon Sets without editing Sets/<JOB>.lua by hand.
        self.weapon_btn = widgets.button('Weapon Sets ▾', 'ghost', tooltip='Make, rename or delete the Weapon Sets '
                                         'Win+F8 picks from (Nexus profiles only)')
        self.weapon_menu = QMenu(self.weapon_btn)
        self.weapon_new_action = self.weapon_menu.addAction('New Weapon Set…', lambda: self.open_new_weapon_set())
        self.weapon_rename_action = self.weapon_menu.addAction('Rename Weapon Set…',
                                                               lambda: self.open_rename_weapon_set())
        self.weapon_delete_action = self.weapon_menu.addAction('Delete Weapon Set…',
                                                               lambda: self.open_delete_weapon_set())
        self.weapon_menu.aboutToShow.connect(self._sync_weapon_menu)
        self.weapon_btn.setProperty('ownArrow', True)  # I2: the ▾ in the label is the only arrow
        self.weapon_btn.setMenu(self.weapon_menu)
        self.weapon_btn.hide()
        self.toolbar.add(self.weapon_btn)
        self.character_combo.activated.connect(self._character_picked)
        self.job_combo.activated.connect(lambda _i: self._manual_pick())
        self.sub_combo.activated.connect(lambda _i: self._manual_pick())
        self.toolbar.text_changed.connect(self._filter_tree)

        self.freshness = widgets.label('', 'Caption')
        self.follow_label = widgets.label('', 'Caption')
        self.follow_btn = widgets.button('Follow game', 'ghost', self._follow_game)
        self.follow_label.hide()
        self.follow_btn.hide()

        # Body: a message, or the workspace
        self.body = QStackedWidget()
        self.message = _Message()
        self.workspace = QWidget()
        self.body.addWidget(self.message)
        self.body.addWidget(self.workspace)

        # Tree column
        tree_col = QWidget()
        tree_col.setMinimumWidth(TREE_MIN)
        self._tree_col = tree_col
        tl = QVBoxLayout(tree_col)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(6)
        self.tree_caption = widgets.label(TREE_CAPTION_LUA, 'Caption')
        self.expand_sets_btn = widgets.button('Expand all', 'ghost', lambda: self.tree.expandAll())
        self.collapse_sets_btn = widgets.button('Collapse all', 'ghost', lambda: self.tree.collapseAll())
        tl.addWidget(self.tree_caption)
        tl.addLayout(widgets.hbox(self.expand_sets_btn, self.collapse_sets_btn, None))
        self.shared_note = widgets.label('', 'Caption', wrap=True)
        self.shared_note.hide()
        tl.addWidget(self.shared_note)
        self.custom_modes_update_note = widgets.label(CUSTOM_MODES_UPDATE_MSG, 'Caption', wrap=True)
        theme.set_style(self.custom_modes_update_note, f'color: @WARNING@;')
        self.custom_modes_update_note.hide()
        tl.addWidget(self.custom_modes_update_note)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderHidden(True)
        self.tree.setTextElideMode(Qt.ElideMiddle)
        self.tree.setIndentation(14)
        self.tree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tree.setAccessibleName('Sets')
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tree.header().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tree.currentItemChanged.connect(self._tree_selected)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._tree_context_menu)
        tl.addWidget(self.tree, 1)
        self.no_match = QWidget()
        nm = QVBoxLayout(self.no_match)
        nm.setContentsMargins(0, 8, 0, 0)
        self.no_match_label = widgets.label('', 'Caption', wrap=True)
        self.no_match_label.setTextFormat(Qt.PlainText)
        nm.addWidget(self.no_match_label)
        nm.addLayout(widgets.hbox(widgets.button('Clear', 'ghost', lambda: self.toolbar.search.clear()), None))
        nm.addStretch(1)
        self.no_match.hide()
        tl.addWidget(self.no_match, 1)

        # Centre column (scrolls, so 600 px of height works)
        centre = QWidget()
        cl = QVBoxLayout(centre)
        cl.setContentsMargins(4, 0, 4, 0)
        cl.setSpacing(6)
        self.reading = widgets.label('', 'Caption')
        theme.set_style(self.reading, f'color: @ACCENT@;')
        self.reading.hide()
        self.verdict = QLabel()
        self.verdict.setAccessibleName('Verdict')
        self.path_label = QLabel()
        self.path_label.setTextFormat(Qt.PlainText)
        self.path_label.setWordWrap(True)
        self.mode_state_pill = widgets.pill('', 'accent')
        self.mode_state_pill.hide()
        self.remove_mode_btn = widgets.button('Remove from cycle…', 'danger', self._remove_current_mode)
        self.remove_mode_btn.hide()
        self.path_row = QWidget()
        self.path_row.setStyleSheet('background: transparent;')
        prl = QHBoxLayout(self.path_row)
        prl.setContentsMargins(0, 0, 0, 0)
        prl.setSpacing(8)
        prl.addWidget(self.path_label, 1)
        prl.addWidget(self.mode_state_pill, 0, Qt.AlignVCenter)
        prl.addWidget(self.remove_mode_btn, 0, Qt.AlignVCenter)
        self.set_caption = widgets.label('', 'Caption', wrap=True)
        self.mode_banner = QFrame()
        self.mode_banner.setObjectName('CustomModeBanner')
        mbl = QHBoxLayout(self.mode_banner)
        mbl.setContentsMargins(10, 8, 10, 8)
        mbl.setSpacing(10)
        self.mode_banner_label = widgets.label('', wrap=True)
        self.mode_banner_label.setTextFormat(Qt.PlainText)
        self.restore_mode_btn = widgets.button('Restore to cycle', 'primary', self._restore_current_mode)
        theme.set_style(self.restore_mode_btn,
            f'QPushButton {{ background: @ACCENT@; color: @BG@; '
            f'border: 1px solid @ACCENT@; border-radius: 6px; padding: 6px 14px; font-weight: 600; }} '
            f'QPushButton:hover {{ background: @ACCENT_STRONG@; border-color: @ACCENT_STRONG@; color: @BG@; }} '
            f'QPushButton:focus {{ background: @BG@; color: @ACCENT@; border-color: @ACCENT@; }}'
        )
        self.restore_mode_btn.hide()
        mbl.addWidget(self.mode_banner_label, 1)
        mbl.addWidget(self.restore_mode_btn, 0, Qt.AlignVCenter)
        self.mode_banner.hide()
        self.discard_btn = widgets.button('Discard staged swaps', 'ghost', self._discard_current)
        self.discard_btn.hide()
        self.strip = QFrame()
        sl = QHBoxLayout(self.strip)
        sl.setContentsMargins(10, 6, 6, 6)
        self.strip_label = widgets.label('', wrap=True)
        self.strip_label.setTextFormat(Qt.PlainText)
        self.strip_details_btn = widgets.button('Details', 'ghost', self._toggle_details)
        self.strip_retry_btn = widgets.button('Retry', 'ghost', lambda: self.request(force=True))
        sl.addWidget(self.strip_label, 1)
        sl.addWidget(self.strip_details_btn)
        sl.addWidget(self.strip_retry_btn)
        self.strip.hide()
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.hide()
        self.grid = EquipGrid(self._scale())
        self.grid.cell_clicked.connect(self._cell_clicked)
        self.grid.cell_entered.connect(self._focus_candidates)
        self.grid.cell_context_requested.connect(self._grid_context_menu)
        self.attention_title = QLabel()
        self.attention_rows = []
        self.more_label = widgets.label('', 'Caption')
        for widget in (self.reading, self.verdict, self.path_row, self.set_caption, self.mode_banner, self.strip, self.details):
            cl.addWidget(widget)
        cl.addWidget(self.discard_btn, 0, Qt.AlignLeft)
        cl.addSpacing(4)
        # P10: Compare Swaps sits beside the 4x4 gear grid in wide windows (>= 1360px) and stacks below when narrow.
        self.grid_compare_box = QWidget()
        self.grid_compare_layout = QBoxLayout(QBoxLayout.TopToBottom, self.grid_compare_box)
        self.grid_compare_layout.setContentsMargins(0, 0, 0, 0)
        self.grid_compare_layout.setSpacing(14)
        self.grid_compare_layout.addWidget(self.grid, 0, Qt.AlignTop | Qt.AlignLeft)
        cl.addWidget(self.grid_compare_box, 1)
        cl.addSpacing(8)
        cl.addWidget(self.attention_title)
        for _ in range(4):
            row = _ClickLabel()
            row.clicked.connect(lambda r=row: self._attention_clicked(r))
            row.hide()
            self.attention_rows.append(row)
            cl.addWidget(row)
        cl.addWidget(self.more_label)
        self._analyzer = None
        self.equipment_tabs = None
        self._centre_layout = cl
        cl.addStretch(1)   # the last item; dropped once Compare Swaps fills the space (see analyzer)
        self.centre_scroll = QScrollArea()
        self.centre_scroll.setWidgetResizable(True)
        self.centre_scroll.setFrameShape(QFrame.NoFrame)
        self.centre_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)  # everything wraps; the grid fits
        self.centre_scroll.setWidget(centre)
        theme.set_style(centre, f'background: @BG@;')

        # Footer fixed under the centre column, outside the scroll and the tabs (DT3: D3, D18, D20)
        self.footer = QFrame()
        self.footer.setObjectName('SetsFooter')
        theme.set_style(self.footer, f'#SetsFooter {{ background: @BG@; border-top: 1px solid @BORDER@; }}')
        fl = QHBoxLayout(self.footer)
        fl.setContentsMargins(8, 6, 8, 6)
        fl.setSpacing(8)
        self.footer_idle = widgets.label('No swaps staged')
        theme.set_style(self.footer_idle, f'color: @MUTED@;')
        self.footer_count = QLabel()
        self.footer_summary = _ClickLabel()
        self.footer_summary.setToolTip('Show the Compare swaps tab')
        self.footer_summary.clicked.connect(self.show_compare_swaps)
        self.undo_btn = widgets.button('Undo', 'ghost', self._undo_swap, 'Undo the last staged change (Ctrl+Z)')
        self.review_btn = widgets.button('Review changes…', 'primary', self.review_changes)
        # The page's one primary button keeps its full width; the footer's words wrap instead (DT10).
        self.review_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.undo_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        for widget in (self.footer_idle, self.footer_count, self.footer_summary):
            fl.addWidget(widget)
        fl.addStretch(1)
        fl.addWidget(self.undo_btn)
        fl.addWidget(self.review_btn)
        for widget in (self.footer_count, self.footer_summary, self.undo_btn, self.review_btn):
            widget.hide()   # D20: idle until something is staged
        self.centre_col = QWidget()
        ccl = QVBoxLayout(self.centre_col)
        ccl.setContentsMargins(0, 0, 0, 0)
        ccl.setSpacing(0)
        ccl.addWidget(self.centre_scroll, 1)
        ccl.addWidget(self.footer)

        # Detail panel: docked when there's room, else it slides over the centre (design D3)
        # The workspace owns the hidden panel even before its first resize.
        self.panel = QFrame(self.workspace)
        self.panel.hide()
        self.panel.setObjectName('SetsPanel')
        theme.set_style(self.panel, f'#SetsPanel {{ background: @BG@; border-left: 1px solid @BORDER@; }}')
        self.panel.setMinimumWidth(PANEL_WIDTH)
        self.panel.setMaximumWidth(PANEL_WIDTH + 80)
        pl = QVBoxLayout(self.panel)
        pl.setContentsMargins(16, 4, 12, 8)
        pl.setSpacing(6)
        self.back_btn = widgets.button('← Back', 'ghost', self._close_panel)
        self.back_btn.hide()
        # Shown on the slot a guide's "Compare in Sets" opened (D25).
        self.guide_back_btn = widgets.button('← Back to Guide Upgrades', 'ghost', self._back_to_guides)
        self.guide_back_btn.hide()
        self._guide_entry = None   # a pending "Compare in Sets" until its read arrives
        self._guide_place = None   # (set path, slot) it opened
        self.panel_slot = widgets.label('', 'SectionTitle')
        self.panel_name = widgets.label('', wrap=True)
        self.panel_name.setTextFormat(Qt.PlainText)
        self.panel_info = widgets.label('', 'Caption', wrap=True)
        self.panel_info.setTextFormat(Qt.PlainText)
        self.panel_info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.panel_note = widgets.label('', wrap=True)
        theme.set_style(self.panel_note, f'color: @WARNING@; font-size: {theme.text_px(12, self._scale())}px;')
        self.panel_placeholder = widgets.label('Click a slot to see what you own for it.', 'Caption', wrap=True)
        pl.addWidget(self.back_btn, 0, Qt.AlignLeft)
        pl.addWidget(self.guide_back_btn, 0, Qt.AlignLeft)
        for widget in (self.panel_slot, self.panel_name, self.panel_placeholder):
            pl.addWidget(widget)

        self.item_links_btn = widgets.button('Current item links ↗')
        self.item_links_btn.setAccessibleName('Wiki links for current item')
        self.item_links_btn.setMenu(QMenu(self.item_links_btn))
        self.open_file_btn = widgets.button('Open job file', on_click=self._open_file)
        # I27: take the piece out of a Nexus set (leave the slot alone, or take it off).
        self.remove_piece_btn = widgets.button('Remove from set…', on_click=self._remove_from_set)
        self.remove_piece_btn.setAccessibleName('Remove the piece in this slot from the set')
        self.remove_piece_btn.hide()
        self.panel_actions_wrap = QWidget()
        actions_flow = widgets.FlowLayout(self.panel_actions_wrap, spacing=6)
        actions_flow.addWidget(self.item_links_btn)
        actions_flow.addWidget(self.open_file_btn)
        actions_flow.addWidget(self.remove_piece_btn)
        self.panel_actions_wrap.hide()
        pl.addWidget(self.panel_actions_wrap)

        # P9: Tabbed right-side inspector (Replacements | Slot Details & Lua)
        self.panel_tabs = QTabWidget()
        self.panel_tabs.setObjectName('SetsInspectorTabs')
        self.panel_tabs.setDocumentMode(True)

        # Tab 0: Replacements
        self.replacements = QWidget()
        rl = QVBoxLayout(self.replacements)
        rl.setContentsMargins(0, 8, 4, 8)
        self.planning = False   # D9 Planning mode: the list shows gear you don't own, staged as planned
        title_wrap = QWidget()
        title_flow = widgets.FlowLayout(title_wrap, spacing=6)
        self.replacements_title = widgets.label('Owned replacements', 'SectionTitle')
        self.plan_btn = widgets.button("Plan with gear you don't own", 'ghost', self._toggle_planning,
                                       "Stage a piece you don't own yet; it counts with its listed stats, no augments")
        title_flow.addWidget(self.replacements_title)
        title_flow.addWidget(self.plan_btn)
        rl.addWidget(title_wrap)
        self.replacement_filter = QLineEdit()
        self.replacement_filter.setPlaceholderText('Filter by name, stat, or bag…')
        self.replacement_filter.setAccessibleName('Filter owned replacements')
        self.replacement_filter.textChanged.connect(self._filter_replacements)
        rl.addWidget(self.replacement_filter)
        self.replacement_list = QTreeWidget()
        self.replacement_list.setFrameShape(QFrame.NoFrame)
        self.replacement_list.setColumnCount(2)
        self.replacement_list.setHeaderLabels(['Item', 'Location'])
        self.replacement_list.setHeaderHidden(False)
        self.replacement_list.header().setStretchLastSection(False)
        self.replacement_list.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.replacement_list.header().setSectionResizeMode(1, QHeaderView.Fixed)
        self.replacement_list.setColumnWidth(1, round(100 * self._scale()))
        self.replacement_list.setTextElideMode(Qt.ElideMiddle)
        self.replacement_list.setIndentation(12)
        self.replacement_list.setAccessibleName('Owned replacements')
        self.replacement_list.setMinimumHeight(160)
        self.replacement_list.setMaximumHeight(260)
        self.replacement_list.currentItemChanged.connect(self._replacement_selected)
        self.replacement_list.installEventFilter(self)   # Enter = Swap in (D19)
        self.replacement_list.setMouseTracking(True)
        self.replacement_list.viewport().installEventFilter(self)
        self.replacement_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.replacement_list.customContextMenuRequested.connect(self._replacement_context_menu)
        self._rep_hover_entry = None
        self._rep_hover_timer = QTimer(self, singleShot=True, interval=350)
        self._rep_hover_timer.timeout.connect(self._replacement_hover)
        rl.addWidget(self.replacement_list)
        self.replacement_details = widgets.label('', 'Caption', wrap=True)
        self.replacement_details.setTextFormat(Qt.PlainText)
        self.replacement_name = widgets.label('', wrap=True)
        self.replacement_name.setTextFormat(Qt.PlainText)
        self.replacement_name.setStyleSheet('font-weight: 600;')
        rl.addWidget(self.replacement_name)
        rl.addWidget(self.replacement_details)
        self.replacement_links_btn = widgets.button('Replacement links ↗')
        self.replacement_links_btn.setAccessibleName('Wiki links for selected replacement')
        self.replacement_links_btn.setMenu(QMenu(self.replacement_links_btn))
        rl.addWidget(self.replacement_links_btn, 0, Qt.AlignLeft)
        # Swap-and-compare (D12, D17): what the set has now beside the piece being looked at, then "Swap in".
        self.compare_box = QWidget()
        self.compare_box.setAccessibleName('In the set now and the piece being swapped in')
        self.now_title = widgets.label('In the set now', 'Caption')
        self.now_text = widgets.label('', wrap=True)
        self.swap_title = widgets.label('Swapping in · Preview', 'Caption')
        self.swap_text = widgets.label('', wrap=True)
        columns = QHBoxLayout(self.compare_box)
        columns.setContentsMargins(0, 4, 0, 0)
        columns.setSpacing(12)
        for title, text in ((self.now_title, self.now_text), (self.swap_title, self.swap_text)):
            text.setTextFormat(Qt.PlainText)
            text.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            text.setTextInteractionFlags(Qt.TextSelectableByMouse)
            column = QVBoxLayout()
            column.setSpacing(2)
            column.addWidget(title)
            column.addWidget(text, 1)
            columns.addLayout(column, 1)
        rl.addWidget(self.compare_box)
        self.staged_line = widgets.label('', wrap=True)
        self.staged_line.setTextFormat(Qt.PlainText)
        self.staged_line.setAccessibleName('Staged swap for this slot')
        rl.addWidget(self.staged_line)
        self.swap_btn = widgets.button('Swap in', on_click=self._stage_selected)
        self.remove_swap_btn = widgets.button('Remove swap', on_click=self._remove_current_swap)
        rl.addLayout(widgets.hbox(self.swap_btn, self.remove_swap_btn, None))
        self.swap_note = widgets.label('', 'Caption', wrap=True)
        self.swap_note.setTextFormat(Qt.PlainText)
        self.swap_note.setAccessibleName('Why this piece can or cannot be swapped in')
        rl.addWidget(self.swap_note)
        # D24: an inherited slot's swap goes into this set by default; this switches it to the base set.
        self.base_target = QCheckBox()
        self.base_target.toggled.connect(self._base_target_toggled)
        self.base_target.hide()
        rl.addWidget(self.base_target)
        rl.addStretch(1)

        rep_scroll = QScrollArea()
        rep_scroll.setWidgetResizable(True)
        rep_scroll.setFrameShape(QFrame.NoFrame)
        rep_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        rep_scroll.setWidget(self.replacements)

        # Tab 1: Slot Details & Lua
        details_content = QWidget()
        dl = QVBoxLayout(details_content)
        dl.setContentsMargins(0, 8, 4, 8)
        dl.setSpacing(6)
        dl.addWidget(self.panel_info)
        dl.addWidget(self.panel_note)
        self.source_help = widgets.label('', wrap=True)
        self.source_help.setTextFormat(Qt.PlainText)
        self.source_help.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.source_help.setAccessibleName('Find this slot in your Lua')
        dl.addWidget(self.source_help)
        self.copy_area = QWidget()
        ca = QVBoxLayout(self.copy_area)
        ca.setContentsMargins(0, 4, 0, 0)
        self.copy_scope = widgets.label('', wrap=True)
        self.copy_scope.setTextFormat(Qt.PlainText)
        self.affected_btn = widgets.button('', 'ghost', self._toggle_affected)
        self.affected_sets = widgets.label('', 'Caption', wrap=True)
        self.affected_sets.setTextFormat(Qt.PlainText)
        self.copy_location = widgets.label('', 'Caption', wrap=True)
        self.copy_location.setTextFormat(Qt.PlainText)
        self.copy_warning = widgets.label('', wrap=True)
        self.copy_warning.setTextFormat(Qt.PlainText)
        theme.set_style(self.copy_warning, f'color: @WARNING@;')
        self.copy_warning.setAccessibleName('Copy availability warning')
        self.snippet = QPlainTextEdit()
        self.snippet.setReadOnly(True)
        self.snippet.setAccessibleName('Copy-paste Lua snippet')
        self.snippet.setFont(QFont('Consolas', 10))
        self.snippet.setFixedHeight(100)
        self.copy_btn = widgets.button('Copy slot line', '', self._copy_fix)   # D15: secondary; Review is primary
        self.copy_all_btn = widgets.button('', on_click=lambda: self._copy_fix(all_targets=True))
        self.copy_note = widgets.label('This set is in your own Lua, so the app won’t change it. '
                                       'Paste this in place of the current slot line.', 'Caption', wrap=True)
        for widget in (self.copy_scope, self.affected_btn, self.affected_sets, self.copy_location, self.copy_warning, self.snippet,
                       self.copy_btn, self.copy_all_btn, self.copy_note):
            ca.addWidget(widget)
        dl.addWidget(self.copy_area)
        dl.addStretch(1)

        details_scroll = QScrollArea()
        details_scroll.setWidgetResizable(True)
        details_scroll.setFrameShape(QFrame.NoFrame)
        details_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        details_scroll.setWidget(details_content)

        self.panel_tabs.addTab(rep_scroll, 'Replacements')
        self.panel_tabs.addTab(details_scroll, 'Slot Details && Lua')
        self.panel_tabs.hide()
        pl.addWidget(self.panel_tabs, 1)
        self._copy_plan = None
        self._copy_target = None

        self.split = widgets.Splitter(Qt.Horizontal)
        self.split.setChildrenCollapsible(False)
        self.split.addWidget(tree_col)
        self.split.addWidget(self.centre_col)
        self.split.setStretchFactor(1, 1)
        self.split.splitterMoved.connect(self._save_splitter_sizes)
        wl = QHBoxLayout(self.workspace)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.addWidget(self.split)
        self._wide = None
        self._panel_anim = None
        self.workspace.installEventFilter(self)

        self.layout_.addWidget(self.toolbar)
        self.layout_.addLayout(widgets.hbox(self.freshness, None, self.follow_label, self.follow_btn))
        self.layout_.addWidget(self.body, 1)

        for a, b in ((self.toolbar.search, self.character_combo), (self.character_combo, self.job_combo),
                     (self.job_combo, self.sub_combo), (self.sub_combo, self.reload_btn),
                     (self.reload_btn, self.tree), (self.tree, self.grid)):
            QWidget.setTabOrder(a, b)
        for keys, action in ((QKeySequence.Find, lambda: self.toolbar.search.setFocus(Qt.ShortcutFocusReason)),
                             (QKeySequence(Qt.Key_F5), lambda: self.request(force=True)),
                             (QKeySequence(Qt.Key_Escape), self._close_panel),
                             (QKeySequence.Undo, self._undo_swap)):   # text fields keep their own Ctrl+Z
            shortcut = QShortcut(keys, self)
            shortcut.setContext(Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(action)

        ctx.inventory_changed.connect(self._inventory_changed)
        self.item_details_shortcut = QShortcut(QKeySequence('Alt+I'), self,
                                             activated=self._open_item_details)
        self.card_focus_shortcut = QShortcut(QKeySequence(Qt.Key_F6), self,       # LC-4: into a pinned popup
                                             activated=lambda: self._analyzer is not None
                                             and self._analyzer.card.focus_card())
        self.card_focus_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        ctx.windower_changed.connect(self._windower_changed)
        ctx.bridge.state_received.connect(self._game_state)
        self._clear_panel()
        self._labels_styled = False

    # --- helpers ------------------------------------------------------------
    @property
    def analyzer(self):
        # Construction stays cheap for startup/sidebar enumeration. Materialize
        # this consumer at first actual Sets use, before requesting its source.
        if self._analyzer is None:
            self._analyzer = EquipmentAnalyzer(self.ctx, self)
            self._analyzer.attach_grid(self.grid)
            self._analyzer.swaps_changed.connect(self._tally_removed_swap)
            self._analyzer.published.connect(self._update_footer)
            # Owner 2026-12-18 (F10): no tabs. Needs Attention is a short list, so it sits under the gear grid;
            # Compare Swaps has the side (or the space below, when narrow) to itself and is always showing.
            grid_column = QWidget()
            column = QVBoxLayout(grid_column)
            column.setContentsMargins(0, 0, 0, 0)
            column.setSpacing(4)
            self.grid_compare_layout.removeWidget(self.grid)
            column.addWidget(self.grid, 0, Qt.AlignTop | Qt.AlignLeft)
            column.addSpacing(8)
            for widget in (self.attention_title, *self.attention_rows, self.more_label):
                self._centre_layout.removeWidget(widget)
                column.addWidget(widget)
            column.addStretch(1)
            self.grid_compare_layout.insertWidget(0, grid_column, 0, Qt.AlignTop | Qt.AlignLeft)
            compare = QWidget()
            compare_layout = QVBoxLayout(compare)
            compare_layout.setContentsMargins(0, 0, 0, 0)
            compare_layout.setSpacing(6)
            self.compare_title = widgets.label('Compare Swaps', 'SectionTitle')
            compare_layout.addWidget(self.compare_title)
            compare_layout.addWidget(self._analyzer, 1)
            self.equipment_tabs = compare   # kept as a name: what show_compare_swaps brings forward
            self.grid_compare_layout.addWidget(compare, 1)
            tail = self._centre_layout.itemAt(self._centre_layout.count() - 1)
            if tail is not None and tail.spacerItem() is not None:
                self._centre_layout.takeAt(self._centre_layout.count() - 1)
            self._update_grid_compare_direction()
        return self._analyzer

    def _update_grid_compare_direction(self) -> None:
        """P10: Compare Swaps beside the 4x4 gear grid when centre has room for both, stacking below when narrow."""
        centre_w = self.centre_col.width() if self.centre_col.width() > 0 else self.width()
        side_by_side = centre_w >= self.grid.width() + 360
        direction = QBoxLayout.LeftToRight if side_by_side else QBoxLayout.TopToBottom
        if self.grid_compare_layout.direction() != direction:
            self.grid_compare_layout.setDirection(direction)

    def _scale(self) -> float:
        try:
            return float(self.ctx.settings.get('text_scale') or 1.0)
        except (TypeError, ValueError):
            return 1.0

    def _tree_min(self) -> int:
        return round(TREE_MIN * max(1.0, self._scale()))

    def _panel_width(self) -> int:
        return round(PANEL_WIDTH * max(1.0, self._scale()))

    def _apply_label_styles(self) -> None:
        self._labels_styled = True
        scale = self._scale()
        self._tree_col.setMinimumWidth(self._tree_min())
        # Qt sizes a stylesheet-bold button from the regular font, which cut "Review changes…" at 130%.
        bold = QFont(self.review_btn.font())
        bold.setPixelSize(theme.text_px(14, scale))
        bold.setWeight(QFont.DemiBold)
        self.review_btn.setMinimumWidth(QFontMetrics(bold).horizontalAdvance(self.review_btn.text())
                                        + 2 * round(14 * scale) + 12)
        self.panel.setMinimumWidth(self._panel_width())
        self.panel.setMaximumWidth(self._panel_width() + 80)
        # Keep focus visible even for ghost buttons and trees whose native outline
        # is suppressed by the app theme. Scope this pass to Sets.
        theme.set_style(self,
            f'QPushButton:focus {{ border: 2px solid @ACCENT@; }}'
            f'QTreeWidget:focus {{ border: 2px solid @ACCENT@; }}'
            f'QMenu::item {{ border: 1px solid transparent; }}'
            f'QMenu::item:selected {{ border: 1px solid @ACCENT@; background: @SURFACE@; '
            f'color: @ACCENT@; }}')
        for tree in (self.tree, self.replacement_list):
            theme.set_style(tree,
                f'QTreeWidget::item:selected, QTreeWidget::branch:selected {{ '
                f'background: @ACCENT:0.12@; color: @ACCENT@; }}')
        for label in (self.panel_info, self.panel_placeholder, self.replacement_details, self.source_help,
                      self.affected_sets, self.copy_location, self.copy_note):
            theme.set_style(label, f'color: @TEXT@; font-size: {theme.text_px(14, scale)}px;')
        theme.set_style(self.panel_note, f'color: @WARNING@; font-size: {theme.text_px(14, scale)}px;')
        self.replacement_list.setColumnWidth(1, round(100 * scale))
        theme.set_style(self.snippet,
            f'QPlainTextEdit {{ background: @SURFACE_2@; border: 1px solid @BORDER@; border-radius: 6px; '
            f'font-family: Consolas; font-size: {theme.text_px(14, scale)}px; }}'
            f'QPlainTextEdit:focus {{ border-color: @ACCENT@; }}')
        self.path_label.setStyleSheet(f'font-size: {theme.text_px(14, scale)}px;')
        self.attention_title.setStyleSheet(f'font-size: {theme.text_px(14, scale)}px; font-weight: 600;')
        for row in self.attention_rows:
            theme.set_style(row, f'color: @TEXT@; font-size: {theme.text_px(13, scale)}px;')

    def _set_verdict(self, text: str, colour: str) -> None:
        self.verdict.setText(text)
        theme.set_style(self.verdict, f'font-size: {theme.text_px(16, self._scale())}px; font-weight: 600; color: {colour};')

    def _windower(self) -> str:
        return self.ctx.windower_dir or ''

    def _live(self) -> tuple:
        state = self.ctx.bridge.state or {}
        return state.get('player_name', ''), state.get('main_job', ''), state.get('sub_job', '')

    def _context(self) -> tuple:
        job = self.job_combo.currentData() or ''
        sub = self.sub_combo.currentText()
        return self.character_combo.currentText(), job, '' if sub == 'None' else sub

    # --- staged swap sessions (D11, D27, D33, D34) ------------------------
    def _session_key(self, path: str) -> tuple:
        return (*(self._read_key or ('', '', '', '')), path)

    def session_for(self, path: str, baseline: Selection = None) -> SwapSession:
        """The selected read's session for one set, created on first use."""
        key = self._session_key(path)
        session = self.sessions.get(key)
        if session is None:
            session = SwapSession(baseline or Selection((), (), ()), key[1], None, 0.0, ())
            self.sessions[key] = session
        return session

    def staged_in(self, path: str) -> int:
        session = self.sessions.get(self._session_key(path))
        return len(session.swaps) if session else 0

    def staged_summary(self) -> tuple:
        """(staged swaps, sets with swaps) across every character, job, sub job and set ("unsaved anywhere?")."""
        counts = [len(session.swaps) for session in self.sessions.values() if session.swaps]
        return sum(counts), len(counts)

    def staged_lines(self, limit: int = 8) -> list:
        """I-26: where the staged swaps are, by character, job/sub job and set, so a discard question names them.
        Swaps on a job or sub job not on screen are otherwise invisible (the tree marks only the current read)."""
        lines = []
        for (_windower, character, job, sub, path), session in self.sessions.items():
            if session.swaps:
                jobs = f'{job}/{sub}' if sub else job
                lines.append(f'{character} {jobs} · {short_path(path)} ({len(session.swaps)})')
        lines.sort()
        if len(lines) > limit:
            lines = lines[:limit] + [f'and {len(lines) - limit} more']
        return lines

    def is_missing(self, path: str) -> bool:
        return self.read is not None and self.staged_in(path) > 0 and path not in self.view_by_path

    def copy_allowed(self, path: str) -> bool:
        return self.staged_in(path) > 0 and not self.is_missing(path)

    def sessions_changed(self) -> None:
        """Redraw the tree marks, Discard, the slot cards and the tally after swaps were staged, undone or discarded."""
        self._mark_tree()
        self._show_discard()
        self._draw_cells()
        self._show_tally(self.current_path)
        self._update_footer()

    # --- footer and review (DT3: D3, D15, D18, D20, D23, D40, D41, D48) -----------------------------------------
    def _current_session(self):
        return self.sessions.get(self._session_key(self.current_path)) if self.read is not None else None

    def _update_footer(self) -> None:
        session = self._current_session()
        staged = len(session.swaps) if session else 0
        self.footer_idle.setVisible(not staged)
        self.footer_count.setVisible(bool(staged))
        self.review_btn.setVisible(bool(staged))
        self.undo_btn.setVisible(bool(session and session.can_undo()))
        if not staged:
            self.footer_summary.hide()
            return
        self.footer_count.setText(f'{staged} staged · not saved')
        parts = []
        if self._analyzer is not None and not self._analyzer.loading:
            _swaps, changed, unknown = self._analyzer.summary()
            parts.append(f"{changed} stat{'' if changed == 1 else 's'} changed")
            if unknown:
                parts.append(f'{unknown} unknown')
        self.footer_summary.setText(' · '.join(parts))
        self.footer_summary.setVisible(bool(parts))
        missing = self.is_missing(self.current_path)
        self.review_btn.setEnabled(not missing and not self._busy)
        self.review_btn.setToolTip("This set isn't in your Lua now, so its swaps can't be copied." if missing else
                                   'List every change, then copy it into your Lua.')

    def _undo_swap(self) -> None:
        session = self._current_session()
        if session is None or not session.can_undo():
            return
        session.undo()
        self.sessions_changed()
        self._mark_used()
        entry = self.replacement_list.currentItem()
        self._update_swap_controls(entry.data(0, Qt.UserRole) if entry else None)

    def swap_plan(self):
        """(SwapCopyPlan, excluded [(swap, reason)]) for the current set's staged swaps, or (None, [])."""
        session = self._current_session()
        view = self.view_by_path.get(self.current_path)
        if session is None or not session.swaps or view is None:
            return None, []
        game = set_manager.GameData.load(self._windower())
        server, _updated, _rows = self._inventory_now()
        raw = [r for r in self.ctx.inventory_snapshot.get(self.read.character) or ()]
        changes, excluded = [], []
        self._review_rows = {}   # canonical slot -> (swap, inventory row, target), for Apply (B8)
        for swap in session.swaps.values():
            if swap.lost:
                excluded.append((swap, 'Copy no longer found. Choose another copy or remove the swap.'))
                continue
            if swap.pin is None:
                new_row = {'item_id': swap.item_id, 'name': swap.name, 'augments': ''}
            else:
                new_row = next((r for r in raw if (o := self._observed(r)) is not None and swap.pin.matches(o)), None)
                if new_row is None:
                    excluded.append((swap, 'Copy no longer found. Choose another copy or remove the swap.'))
                    continue
            target = self.swap_targets.get((self._session_key(self.current_path), swap.slot), 'override')
            changes.append(set_manager.SwapChange(swap.slot, new_row, target))
            self._review_rows[swap.slot] = (swap, new_row, target)
        plan = set_manager.swap_copy_plan(self.read, view.set_read, changes, game, raw if server is not None else None)
        return plan, excluded

    def review_changes(self) -> None:
        if (self.read is None or self._busy or self.is_missing(self.current_path)
                or (self._windower(), *self._context()) != self._read_key):
            return
        plan, excluded = self.swap_plan()
        if plan is None:
            return
        framework = self.read.framework is not None
        self.review = SwapReview(plan, excluded, self, apply_change=self._apply_change if framework else None,
                                 apply_all=self._apply_all if framework else None)
        self.review.copied.connect(self.action_status)
        self.review.open()

    def _close_review(self) -> None:
        """Close an open Review when the page moves to another character or job (the game changed job under
        it). Its rows belong to the set that was showing; the staged swaps stay with that job."""
        review = getattr(self, 'review', None)
        if review is not None and review.isVisible():
            review.reject()
            self.status('Review closed because the job changed. Your staged swaps are kept.')

    # --- Apply (B8): one slot of a Nexus framework profile -----------------
    def _journal_dir(self) -> str:
        return framework_recovery.journal_dir(self.ctx.data_dir)

    def _settle_journal(self) -> bool:
        """Settle edits a crash left half done (also done at app start). False while the player has to choose."""
        return framework_recovery.settle(self, self.ctx.data_dir)

    def _apply_change(self, target) -> None:
        row = getattr(self, '_review_rows', {}).get(target.slot)
        session = self._current_session()
        if row is None or session is None or self.read is None or self.read.framework is None or self._busy:
            return
        swap, new_row, choice = row
        if not self._settle_journal():
            return
        server, _updated, _rows = self._inventory_now()
        raw = [r for r in self.ctx.inventory_snapshot.get(self.read.character) or ()]
        game = set_manager.GameData.load(self._windower())
        if (self.current_path in self._empty_mode_destinations
                and (getattr(self.read.framework, 'definition_by_path', None) or {}).get(self.current_path) is None):
            plan = framework_edit.plan_destination_fills(
                self.read,
                [framework_edit.DestinationFill(self._empty_mode_destinations[self.current_path],
                                                [(target.slot, new_row)], sparse=False)],
                owned=raw if server is not None else None, game=game,
                install_dir=self.ctx.data_dir, windower_dir=self._windower(), server=server)
        else:
            plan = framework_edit.plan_slot_edit(
                self.read, self.current_path, target.slot, new_row, target=choice,
                owned=raw if server is not None else None, game=game,
                install_dir=self.ctx.data_dir, windower_dir=self._windower(), server=server)
        if isinstance(plan, framework_edit.Refusal):
            self.info("Can't apply this change", plan.reason)
            return
        plan_slot = plan.slot or target.slot
        plan_target = plan.target_path or self.current_path
        label = SLOT_LABELS.get(plan_slot, plan_slot)
        lines = [f'{short_path(plan_target)} · {label}', '', 'What changes:']
        lines += [f'• {short_path(c.path)}{" (also " + ", ".join(short_path(a) for a in c.aliases) + ")" if c.aliases else ""}'
                  f' · {SLOT_LABELS.get(c.slot, c.slot)}: {c.before} → {c.after}' for c in plan.changes]
        where = 'Sets › ' + short_path(plan_target).replace('.', ' › ')
        _reason, elig_warning = framework_read.check_item_eligibility(
            new_row.get('name', ''), plan_slot, self.read.job,
            game.items, game.by_name, game.job_ids.get(self.read.job), where,
        )
        if elig_warning:
            lines += ['', f'⚠ Warning: {elig_warning} GearSwap in game will refuse it, but you can still save.']
        existing_gear_warnings, _ = _split_read_warnings(self.read.warnings)
        if existing_gear_warnings:
            lines += ['', '⚠ Gear warnings in this job file (saving is still allowed):',
                      *(f'• {w}' for w in existing_gear_warnings)]
        if plan.two_file:
            augments = new_row.get('augments') or ''
            piece = new_row.get('name', 'This piece') + (f' ({augments})' if augments else '')
            lines += ['', 'Equipment.lua gets a new record for this exact copy, so GearSwap equips this one '
                          'and not another:', f'• {piece}',
                      f'Saved as "{plan.new_record_id}". No other set uses it yet.']
            lines += ['', f'Backups of Equipment.lua and {plan.file} are kept in the profile\'s .backups folder. '
                          'Then //gs reload in game.']
            title = f'Apply to Equipment.lua and {plan.file}?'
        else:
            lines += ['', f'A backup of {plan.file} is kept in the profile\'s .backups folder. Then //gs reload in game.']
            title = f'Apply to {plan.file}?'
        answer = QMessageBox.question(self, title, '\n'.join(lines))
        if answer != QMessageBox.Yes:
            return

        def recheck():
            current = [r for r in self.ctx.inventory_snapshot.get(self.read.character) or ()]
            if self.ctx.snapshot_server(self.read.character) != server or not any(r == new_row for r in current):
                raise framework_writer.WriterRefused(f'{new_row.get("name")} is no longer in the inventory scan.')

        try:
            framework_edit.commit(plan, self._journal_dir(), recheck=recheck)
        except (framework_writer.WriterRefused, framework_writer.WriteFailed) as error:
            self.info("Couldn't apply this change", str(error))
            return
        names_bag, written_augments = plan.slot_writes.get(swap.slot, (plan.names_bag, plan.written_augments))
        session.record_copy(swap.slot, written_augments, swap.pin.bag_id if names_bag and swap.pin else None)
        if getattr(self, 'review', None) is not None:
            self.review.accept()
        self.action_status(f'Applied {label} to {plan.file}. //gs reload in game to use it.')
        self.request(force=True)

    def _apply_all(self, targets) -> None:
        """S26: every staged change of this set in one preview, one write and one backup (all or nothing)."""
        rows = getattr(self, '_review_rows', {})
        session = self._current_session()
        if session is None or self.read is None or self.read.framework is None or self._busy:
            return
        picks, own = [], []
        for target in targets:
            row = rows.get(target.slot)
            if row is None:
                continue
            swap, new_row, choice = row
            label = SLOT_LABELS.get(target.slot, target.slot)
            if choice == 'base':
                self.info("Can't apply these together",
                          f'{label} is set to change the base set, not only this one. Apply it on its own first.')
                return
            if swap.pin is None:
                self.info("Can't apply these together",
                          f'{label}: {swap.name} is a planned piece you don\'t own yet, so it can\'t be written.')
                return
            picks.append((target.slot, new_row))
            own.append((swap, new_row))
        if not picks or not self._settle_journal():
            return
        server, _updated, _rows = self._inventory_now()
        raw = [r for r in self.ctx.inventory_snapshot.get(self.read.character) or ()]
        game = set_manager.GameData.load(self._windower())
        if (self.current_path in self._empty_mode_destinations
                and (getattr(self.read.framework, 'definition_by_path', None) or {}).get(self.current_path) is None):
            plan = framework_edit.plan_destination_fills(
                self.read,
                [framework_edit.DestinationFill(self._empty_mode_destinations[self.current_path],
                                                picks, sparse=False)],
                owned=raw if server is not None else None, game=game,
                install_dir=self.ctx.data_dir, windower_dir=self._windower(), server=server)
        else:
            plan = framework_edit.plan_set_fill(
                self.read, self.current_path, picks, owned=raw if server is not None else None, game=game,
                install_dir=self.ctx.data_dir, windower_dir=self._windower(), server=server)
        if isinstance(plan, framework_edit.Refusal):
            self.info("Can't apply these changes", plan.reason)
            return
        plan_target = plan.target_path or self.current_path
        lines = [f"{short_path(plan_target)} · {len(picks)} change{'' if len(picks) == 1 else 's'}", '', 'What changes:']
        lines += [f'• {short_path(c.path)}{" (also " + ", ".join(short_path(a) for a in c.aliases) + ")" if c.aliases else ""}'
                  f' · {SLOT_LABELS.get(c.slot, c.slot)}: {c.before} → {c.after}' for c in plan.changes]
        where = 'Sets › ' + short_path(plan_target).replace('.', ' › ')
        for slot, new_row in picks:
            _reason, warning = framework_read.check_item_eligibility(
                new_row.get('name', ''), slot, self.read.job, game.items, game.by_name,
                game.job_ids.get(self.read.job), where)
            if warning:
                lines += ['', f'⚠ Warning: {warning} GearSwap in game will refuse it, but you can still save.']
        if plan.two_file:
            lines += ['', 'Equipment.lua gets new records for these exact copies, so GearSwap equips them and not '
                          'others:', *(f'• Saved as "{record_id}"' for record_id, _text in plan.new_records)]
            files = f'Equipment.lua and {plan.file}'
            lines += ['', f'Backups of {files} are kept in the profile\'s .backups folder. Then //gs reload in game.']
        else:
            files = plan.file
            lines += ['', f'A backup of {plan.file} is kept in the profile\'s .backups folder. Then //gs reload in game.']
        if QMessageBox.question(self, f'Apply all to {files}?', '\n'.join(lines)) != QMessageBox.Yes:
            return

        def recheck():
            current = [r for r in self.ctx.inventory_snapshot.get(self.read.character) or ()]
            if self.ctx.snapshot_server(self.read.character) != server:
                raise framework_writer.WriterRefused('The server changed since the preview.')
            for _swap, new_row in own:
                if not any(r == new_row for r in current):
                    raise framework_writer.WriterRefused(f'{new_row.get("name")} is no longer in the inventory scan.')

        try:
            framework_edit.commit(plan, self._journal_dir(), recheck=recheck)
        except (framework_writer.WriterRefused, framework_writer.WriteFailed) as error:
            self.info("Couldn't apply these changes", str(error))
            return
        for swap, _new_row in own:
            names_bag, augments = plan.slot_writes.get(swap.slot, (False, ()))
            session.record_copy(swap.slot, augments, swap.pin.bag_id if names_bag else None)
        if getattr(self, 'review', None) is not None:
            self.review.accept()
        count = f"{len(own)} change{'' if len(own) == 1 else 's'}"
        self.action_status(f'Applied {count} to {short_path(plan_target)} ({files}). '
                           f"//gs reload in game to use {'it' if len(own) == 1 else 'them'}.")
        self.request(force=True)

    # --- Fill from Guides (contract v1.2 section 5) ---------------------------
    def _guide_catalog(self):
        catalog = getattr(self, '_fill_catalog', None)
        if catalog is None:
            try:
                catalog = gear_guides.load_catalog(windower_dir=self._windower())
            except (OSError, ValueError) as error:
                self.info('Guides unavailable', f'The Guide catalog could not be read ({error}).')
                return None
            self._fill_catalog = catalog
        return catalog

    def _profile_unready(self, title: str) -> bool:
        """Say why the open job can't be used yet: still reading (I26), or no Nexus profile."""
        if self._busy:
            self.info(title, 'Still reading your GearSwap files. Try again in a moment.')
            return True
        if self.read is None or self.read.framework is None:
            self.info(title, 'Open a job that uses a Nexus GearSwap profile first.')
            return True
        return False

    def _fill_ready(self, title: str = 'Fill from Guides') -> bool:
        """A Nexus profile with declared destinations, a known server and nothing half written."""
        if self._profile_unready(title):
            return False
        if not getattr(self.read.framework, 'destinations', None):
            self.info(title, "This profile's framework doesn't list sets to fill. Update the Nexus "
                      'framework first.')
            return False
        if self.ctx.snapshot_server(self.read.character) is None:
            self.info(title, 'Server unknown: scan your inventory in game first (//vn scan).')
            return False
        return self._settle_journal()

    def _fill_inputs(self):
        """(catalog, raw inventory rows, bags, game data) for the selected character, or None."""
        catalog = self._guide_catalog()
        if catalog is None:
            return None
        raw = [r for r in self.ctx.inventory_snapshot.get(self.read.character) or ()]
        game = set_manager.GameData.load(self._windower())
        return catalog, raw, self.analyzer.service.bags, game

    def open_fill_from_guide(self, guide_id=None) -> bool:
        """"Fill GearSwap Set from Guide…": one guide set into one declared destination."""
        if self._busy and self.read is not None and self.read.framework is not None:
            # Guides' "Fill GearSwap set…" shows this page, which starts a re-read (on_shown): open the fill once
            # that read lands instead of refusing (live check (c) 2026-11-22).
            self._fill_after_read = (guide_id,)
            return True
        if not self._fill_ready():
            return False
        inputs = self._fill_inputs()
        if inputs is None:
            return False
        catalog, raw, bags, game = inputs
        job, info = self.read.job, self.read.framework
        destinations = guide_destinations.mapped_destinations(job, info, catalog)
        if not destinations:
            self.info('Fill from Guides', f'No Guide sets are mapped to {job} GearSwap sets yet.')
            return False
        groups = guide_destinations._groups(catalog, job)

        def proposals_for(destination):
            revisions = groups[destination.guide_id][1]
            proposals = guide_destinations.proposals_for(destination, revisions, raw, self.read.character,
                                                         bags=bags, items=game.items)
            return revisions[0], [r.get('label', '') for r in revisions[1:]], proposals

        dialog = guide_fill.FillFromGuideDialog(job, destinations, proposals_for, self, guide_id=guide_id)
        if dialog.exec() != QDialog.Accepted or dialog.fill is None:
            return False
        destination = dialog.current()
        return self._apply_fills([dialog.fill], raw, game, wishlist=(destination.guide_id, dialog.wishlist))

    def open_auto_build(self) -> bool:
        """"Auto-Build Job Sets from My Inventory": guide fills and optional empty sets in one transaction."""
        if not self._fill_ready():
            return False
        inputs = self._fill_inputs()
        if inputs is None:
            return False
        catalog, raw, bags, game = inputs
        rows = guide_destinations.auto_build(self.read.job, self.read.framework, catalog, raw, self.read.character,
                                             bags=bags, items=game.items)
        if not rows:
            self.info('Auto-Build', f'No sets are available to build for {self.read.job}.')
            return False
        dialog = guide_fill.AutoBuildDialog(self.read.job, rows, self)
        if dialog.exec() != QDialog.Accepted or not dialog.fills:
            return False
        return self._apply_fills(dialog.fills, raw, game, skip_ambiguous=True)

    def fill_preview(self, fills, raw, game, *, skip_ambiguous: bool = False):
        """(EditPlan or Refusal, title, preview) for these fills; preview = (summary, sections, footer, apply text),
        sections = [(heading, lines)], one per set. Nothing is written."""
        server = self.ctx.snapshot_server(self.read.character)
        plan = framework_edit.plan_destination_fills(self.read, fills, owned=raw, game=game,
                                                     install_dir=self.ctx.data_dir, windower_dir=self._windower(),
                                                     server=server, skip_ambiguous=skip_ambiguous)
        if isinstance(plan, framework_edit.Refusal):
            return plan, '', None
        sections = []
        new_records = dict(plan.new_records or ())
        empty_paths = {gearswap_reader.render_path(list(fill.path)) for fill in fills if fill.empty}
        for result in plan.fills:
            verb = 'New set' if result.kind == 'new' else 'Replaces'
            count = len(result.slots)
            lines = [f'{SLOT_LABELS.get(slot, slot)}: {guide_fill.value_plain(text, new_records)}'
                     for slot, text in result.slots]
            if result.stops_inheriting:
                lines.append(f'Stops inheriting from {", ".join(short_path(p) for p in result.stops_inheriting)}.')
            if result.shared_records:
                lines.append(f'Uses copies already saved in Equipment.lua: {", ".join(result.shared_records)}.')
            if result.path in empty_paths:
                lines.append('Add gear to this empty set on the Sets page.')
                heading = f'New empty set {short_path(result.path)}'
            else:
                heading = f'{verb} {short_path(result.path)} · {count} piece{"" if count == 1 else "s"}'
            sections.append((heading, lines))
        heirs = sorted({short_path(c.path) for c in plan.changes} - {short_path(r.path) for r in plan.fills})
        if heirs:
            sections.append((f'Also changes {len(heirs)} set{"" if len(heirs) == 1 else "s"} that inherit from '
                             'these', heirs))
        files = plan.file
        if plan.two_file:
            sections.append((f'Equipment.lua gets {len(plan.new_records)} new record'
                             f'{"" if len(plan.new_records) == 1 else "s"} for exact copies',
                             [f'{guide_fill.record_plain(text)}, saved as "{record_id}"'
                              for record_id, text in plan.new_records]))
            files = f'Equipment.lua and {plan.file}'
        if plan.skipped_slots:
            sections.append((f'Skipped {len(plan.skipped_slots)} ambiguous slot'
                             f'{"" if len(plan.skipped_slots) == 1 else "s"} (pick manually in Sets)',
                             [f'{short_path(lbl)} {SLOT_LABELS.get(sl, sl)}: {nm} — {rsn}'
                              for lbl, sl, nm, rsn in plan.skipped_slots]))
        new = sum(1 for r in plan.fills if r.kind == 'new')
        replaced = len(plan.fills) - new
        parts = [f'{new} new set{"" if new == 1 else "s"}'] if new else []
        parts += [f'{replaced} replaced'] if replaced else []
        parts += [f'{len(plan.new_records)} new Equipment.lua record{"" if len(plan.new_records) == 1 else "s"}']             if plan.two_file else []
        summary = ' · '.join(parts) + ' · nothing is saved until you press Apply'
        footer = f"Open a row to see its pieces. Backups of {files} are kept in the profile's .backups folder. "                  'Then //gs reload in game.'
        count = len(plan.fills)
        title = f'Apply {count} set{"" if count == 1 else "s"} to {files}?'
        return plan, title, (summary, sections, footer, f'Apply {count} set{"" if count == 1 else "s"}')

    def _apply_fills(self, fills, raw, game, wishlist=None, *, skip_ambiguous: bool = False) -> bool:
        """Plan every fill, show exactly what changes, then save it all in one transaction."""
        server = self.ctx.snapshot_server(self.read.character)
        plan, title, preview = self.fill_preview(fills, raw, game, skip_ambiguous=skip_ambiguous)
        if isinstance(plan, framework_edit.Refusal):
            self.info("Can't fill these sets", plan.reason)
            return False
        summary, sections, footer, apply_text = preview
        if guide_fill.ConfirmFillDialog(title, summary, sections, footer, apply_text, self).exec() != QDialog.Accepted:
            return False
        picked = [row for fill in fills for _slot, row in fill.picks]

        def recheck():
            current = [r for r in self.ctx.inventory_snapshot.get(self.read.character) or ()]
            if self.ctx.snapshot_server(self.read.character) != server:
                raise framework_writer.WriterRefused('The inventory scan changed server. Scan again and retry.')
            for row in picked:
                if not any(r == row for r in current):
                    raise framework_writer.WriterRefused(f'{row.get("name")} is no longer in the inventory scan.')

        try:
            framework_edit.commit(plan, self._journal_dir(), recheck=recheck)
        except (framework_writer.WriterRefused, framework_writer.WriteFailed) as error:
            self.info("Couldn't fill these sets", str(error))
            return False
        added = 0
        if wishlist and wishlist[1]:
            added = guide_destinations.add_to_wishlist(self.ctx.db.data, self.read.job, wishlist[0], wishlist[1])
            if added:
                self.ctx.save_db()
        count = len(plan.fills)
        extra = f' {added} piece{"" if added == 1 else "s"} added to Wishlist.' if added else ''
        verb = 'Saved' if any(fill.empty for fill in fills) else 'Filled'
        self.action_status(f'{verb} {count} set{"" if count == 1 else "s"} in {plan.file}. //gs reload in game to use '
                    f'{"it" if count == 1 else "them"}.{extra}')
        self.request(force=True)
        return True

    # --- Contract v1.3: single-item overlays and GearSwap settings ------------
    def open_overlay_item(self) -> bool:
        """"Use an owned item": one piece into a single-item set (overlays; v1.4 CP cape and required items)."""
        if not self._fill_ready('Use an owned item'):
            return False
        features = framework_read.installed_features(self._windower())
        choices = overlay_items.destinations(self.read.framework, features)
        if not choices:
            self.info('Use an owned item', 'The installed GearSwap framework has no overlay sets for this job. '
                      'Update it from Settings first.')
            return False
        raw = [r for r in self.ctx.inventory_snapshot.get(self.read.character) or ()]
        game = set_manager.GameData.load(self._windower())
        dialog = framework_dialogs.OverlayItemDialog(
            self.read.job, choices,
            lambda destination, slot: overlay_items.candidates(destination, slot, raw, game, self.read.job), self)
        if dialog.exec() != QDialog.Accepted or dialog.choice() is None:
            return False
        destination, slot, row = dialog.choice()
        return self._apply_fills([overlay_items.fill(destination, slot, row, self.read.framework)], raw, game)

    def _profile_info(self):
        info = self.read.framework
        profile = info.profile or {}
        return SimpleNamespace(profile_id=profile.get('profile_id', ''), character=profile.get('character', ''),
                               profile_dir=info.profile_dir, jobs=tuple(profile.get('jobs') or ()))

    def open_framework_settings(self) -> bool:
        """GearSwap settings: Tier 1 switches and per-job Lockstyle & Macros (contract v1.3 §5 D5/D10/D11)."""
        if self._profile_unready('GearSwap settings'):
            return False
        server = self.ctx.snapshot_server(self.read.character)
        if server is None:
            self.info('GearSwap settings', 'Server unknown: scan your inventory in game first (//vn scan).')
            return False
        if not self._settle_journal():
            return False
        profile = self._profile_info()
        result = self._settings_reader(profile.profile_dir, {'profile_id': profile.profile_id,
                                                             'character': profile.character, 'server': server})
        response = result.get('response') or {}
        if not response.get('ok') or not isinstance(response.get('features'), dict):
            diagnostic = (response.get('diagnostics') or [{}])[0]
            self.info('GearSwap settings', f'The profile could not be read ({diagnostic.get("message", "")}).')
            return False
        features = framework_read.installed_features(self._windower())
        jobs = list((response.get('profile') or {}).get('jobs') or profile.jobs)
        job_values = {j: {'lockstyle': ((response.get('jobs') or {}).get(j) or {}).get('lockstyle'),
                          'macros': ((response.get('jobs') or {}).get(j) or {}).get('macros')} for j in jobs}
        dialog = framework_dialogs.FrameworkSettingsDialog(
            profile.character, response['features'], features, jobs, job_values, self.read.job, self,
            kiting_now=lambda: self._send_live(profile, 'GS|ps toggle kiting', 'Kiting toggled in game.'),
            view=settings_edit.settings_view(response))
        if self._run_dialog(dialog) != QDialog.Accepted:
            return False
        edits = dialog.edits()
        if not edits:
            self.status('No GearSwap settings changed.')
            return False
        plan = settings_edit.plan_settings_edits(profile, edits, install_dir=self.ctx.data_dir,
                                                 windower_dir=self._windower(), server=server, features=features,
                                                 reader=self._settings_reader)
        if isinstance(plan, framework_edit.Refusal):
            self.info("Can't save these settings", plan.reason)
            return False
        lines = [f'{framework_dialogs.change_label(c.label)}: {c.before} → {c.after}' if c.before else
                 f'{framework_dialogs.change_label(c.label)}: {c.after}' for c in plan.changes]
        if plan.inserted_block:
            lines.append('Settings.lua had no features block yet, so the standard one is added with these values.')
        for setting, jobs in plan.overridden.items():
            lines.append(f'{", ".join(jobs)} {"keeps its" if len(jobs) == 1 else "keep their"} own features.{setting} '
                         "(set in that job's section of Settings.lua), so this change doesn't apply to "
                         f'{"it" if len(jobs) == 1 else "them"}.')
        sections = [(f'{len(plan.changes)} change{"" if len(plan.changes) == 1 else "s"} to Settings.lua', lines)]
        footer = "A backup of Settings.lua is kept in the profile's .backups folder."
        confirm = guide_fill.ConfirmFillDialog('Save GearSwap settings?', 'Nothing is saved until you press Save',
                                               sections, footer, 'Save', self)
        if self._run_dialog(confirm) != QDialog.Accepted:
            return False
        try:
            settings_edit.commit_settings_edit(plan, self._journal_dir(), reader=self._settings_reader)
        except (framework_writer.WriterRefused, framework_writer.WriteFailed) as error:
            self.info("Couldn't save these settings", str(error))
            return False
        self._report_gear_write('Saved GearSwap settings.', self._apply_settings_now(profile, plan))
        self.request(force=True)      # the page's revision must follow the save, like _apply_fills
        return True

    # --- Contract v1.4: New set… (an empty declared set) -------------------------
    def open_new_set(self) -> bool:
        """"New set…": create the checked free destinations as empty sets in one file."""
        title = 'New set'
        if not self._fill_ready(title):
            return False
        info, job = self.read.framework, self.read.job
        choices = set_manager.new_set_choices(framework_edit.free_destinations(info))
        if not choices:
            self.info(title, f'Every set the {job} framework lists already exists. Open one to change its gear.')
            return False
        dialog = framework_dialogs.NewSetDialog(job, choices, self)
        if self._run_dialog(dialog) != QDialog.Accepted:
            return False
        picked_paths = dialog.choices()
        if not picked_paths:
            return False
        server = self.ctx.snapshot_server(self.read.character)
        raw = [r for r in self.ctx.inventory_snapshot.get(self.read.character) or ()]
        plan = framework_edit.plan_destination_fills(
            self.read, [framework_edit.DestinationFill(p, empty=True) for p in picked_paths], owned=raw, game=None,
            install_dir=self.ctx.data_dir, windower_dir=self._windower(), server=server)
        if isinstance(plan, framework_edit.Refusal):
            self.info("Can't create these sets" if len(picked_paths) > 1 else "Can't create this set", plan.reason)
            return False
        sections = []
        for path in picked_paths:
            name = '.'.join(str(p) for p in path)
            applies = set_manager.new_set_applies(path)
            lines = ([f'Used: {applies}'] if applies else []) + [
                'It starts with no gear, so nothing changes in game until you add pieces to it here.']
            sections.append((f'New empty set {name}', lines))
        footer = f"A backup of {plan.file} is kept in the profile's .backups folder."
        first_name = '.'.join(str(p) for p in picked_paths[0])
        title_text = (f'Create {len(picked_paths)} empty sets in {plan.file}?'
                      if len(picked_paths) > 1 else f'Create {first_name} in {plan.file}?')
        confirm = guide_fill.ConfirmFillDialog(title_text, 'Nothing is saved until you press Create',
                                               sections, footer, 'Create', self)
        if self._run_dialog(confirm) != QDialog.Accepted:
            return False
        try:
            framework_edit.commit(plan, self._journal_dir())
        except (framework_writer.WriterRefused, framework_writer.WriteFailed) as error:
            self.info("Couldn't create these sets" if len(picked_paths) > 1 else "Couldn't create this set", str(error))
            return False
        created_label = f'{len(picked_paths)} sets' if len(picked_paths) > 1 else first_name
        self._report_gear_write(f'Created {created_label} in {plan.file}.',
                                self._apply_now_after_write(self._profile_info(), job))
        self._select_after_read = gearswap_reader.render_path(list(picked_paths[0]))
        self.request(force=True)
        return True

    # --- Custom modes: Add / Remove / Restore (framework 1.4.0) -------------------
    def _custom_mode_ready(self, title: str):
        if self._profile_unready(title):
            return None
        server = self.ctx.snapshot_server(self.read.character)
        if server is None:
            self.info(title, 'Server unknown: scan your inventory in game first (//vn scan).')
            return None
        features = framework_read.installed_features(self._windower())
        if settings_edit.CUSTOM_MODES_FEATURE not in features:
            self.info(title, CUSTOM_MODES_UPDATE_MSG)
            return None
        if not self._settle_journal():
            return None
        return self._profile_info(), server, features

    def _mode_family_lists(self, family: str) -> tuple[list[str], list[str], list[str]]:
        info = self.read.framework if self.read is not None else None
        if info is None:
            return [], [], []
        existing = list((getattr(info, 'mode_order', None) or {}).get(family) or ())
        dests = getattr(info, 'custom_mode_destinations', None) or ()
        active = [str(r['value']) for r in dests if r.get('family') == family and r.get('state') == 'custom']
        removed = [str(r['value']) for r in dests if r.get('family') == family and r.get('state') == 'removed']
        return existing, active, removed

    def open_add_custom_mode(self, family: str) -> bool:
        """Add a custom mode to `family` in Settings.lua, then select its new empty slot."""
        ready = self._custom_mode_ready('Add mode')
        if ready is None:
            return False
        profile, server, features = ready
        job = self.read.job
        entry = MODE_FAMILY_BY_NAME.get(family)
        family_label = entry[0] if entry is not None else family
        base_short = '.'.join(entry[1]) if entry is not None else f'utility.{family}'
        existing, active, removed = self._mode_family_lists(family)
        dialog = framework_dialogs.AddCustomModeDialog(
            profile.character, job, family, family_label, base_short, existing, active, removed, self,
        )
        if self._run_dialog(dialog) != QDialog.Accepted:
            return False
        name = dialog.mode_name()
        if not name:
            return False
        plan = settings_edit.plan_add_custom_mode(
            profile, job, family, name, install_dir=self.ctx.data_dir,
            windower_dir=self._windower(), server=server, features=features, reader=self._settings_reader,
        )
        if isinstance(plan, framework_edit.Refusal):
            self.info("Can't add this mode", plan.reason)
            return False
        dest_path = _mode_destination_path(family, name)
        dest_short = '.'.join(dest_path)
        lines = [
            f'{c.label}: {c.before} → {c.after}' if c.before else f'{c.label}: {c.after}'
            for c in plan.changes
        ]
        lines.append(f'Opens empty slot {dest_short}. Falls back to {base_short} until you add gear.')
        footer = "A backup of Settings.lua is kept in the profile's .backups folder."
        confirm = guide_fill.ConfirmFillDialog(
            f'Add {family_label} mode {name}?',
            'Nothing is saved until you press Add mode',
            [(f'{len(plan.changes)} change{"" if len(plan.changes) == 1 else "s"} to Settings.lua', lines)],
            footer, 'Add mode', self,
        )
        if self._run_dialog(confirm) != QDialog.Accepted:
            return False
        try:
            settings_edit.commit_settings_edit(plan, self._journal_dir(), reader=self._settings_reader)
        except (framework_writer.WriterRefused, framework_writer.WriteFailed) as error:
            self.info("Couldn't add this mode", str(error))
            return False
        self._report_gear_write(
            f'Added {family_label} mode {name} to Settings.lua.',
            self._apply_settings_now(profile, plan),
        )
        self._select_after_read = gearswap_reader.render_path(list(dest_path))
        self.request(force=True)
        return True

    def open_remove_custom_mode(self, family: str, name: str) -> bool:
        """Remove a custom mode from `family`'s cycle in Settings.lua (leaves its gear set intact)."""
        ready = self._custom_mode_ready('Remove mode from cycle')
        if ready is None:
            return False
        profile, server, features = ready
        job = self.read.job
        entry = MODE_FAMILY_BY_NAME.get(family)
        family_label = entry[0] if entry is not None else family
        plan = settings_edit.plan_remove_custom_mode(
            profile, job, family, name, install_dir=self.ctx.data_dir,
            windower_dir=self._windower(), server=server, features=features, reader=self._settings_reader,
        )
        if isinstance(plan, framework_edit.Refusal):
            self.info("Can't remove this mode", plan.reason)
            return False
        lines = [
            f'{c.label}: {c.before} → {c.after}' if c.before else f'{c.label}: {c.after}'
            for c in plan.changes
        ]
        lines.append(f'Your saved gear in Sets/{job}.lua stays intact. You can Restore {name} anytime.')
        footer = "A backup of Settings.lua is kept in the profile's .backups folder."
        confirm = guide_fill.ConfirmFillDialog(
            f'Remove {name} from {family_label} cycle?',
            'Nothing is saved until you press Remove from cycle',
            [(f'{len(plan.changes)} change{"" if len(plan.changes) == 1 else "s"} to Settings.lua', lines)],
            footer, 'Remove from cycle', self,
        )
        if self._run_dialog(confirm) != QDialog.Accepted:
            return False
        try:
            settings_edit.commit_settings_edit(plan, self._journal_dir(), reader=self._settings_reader)
        except (framework_writer.WriterRefused, framework_writer.WriteFailed) as error:
            self.info("Couldn't remove this mode", str(error))
            return False
        self._report_gear_write(
            f'Removed {name} from {family_label} cycle.',
            self._apply_settings_now(profile, plan),
        )
        self._select_after_read = gearswap_reader.render_path(list(_mode_destination_path(family, name)))
        self.request(force=True)
        return True

    def open_restore_custom_mode(self, family: str, name: str) -> bool:
        """Restore a removed custom mode back into `family`'s cycle in Settings.lua."""
        ready = self._custom_mode_ready('Restore mode')
        if ready is None:
            return False
        profile, server, features = ready
        job = self.read.job
        entry = MODE_FAMILY_BY_NAME.get(family)
        family_label = entry[0] if entry is not None else family
        plan = settings_edit.plan_restore_custom_mode(
            profile, job, family, name, install_dir=self.ctx.data_dir,
            windower_dir=self._windower(), server=server, features=features, reader=self._settings_reader,
        )
        if isinstance(plan, framework_edit.Refusal):
            self.info("Can't restore this mode", plan.reason)
            return False
        lines = [
            f'{c.label}: {c.before} → {c.after}' if c.before else f'{c.label}: {c.after}'
            for c in plan.changes
        ]
        lines.append(f'Appends {name} to the {family_label} cycle and reconnects any saved gear in Sets/{job}.lua.')
        footer = "A backup of Settings.lua is kept in the profile's .backups folder."
        confirm = guide_fill.ConfirmFillDialog(
            f'Restore {name} to {family_label} cycle?',
            'Nothing is saved until you press Restore',
            [(f'{len(plan.changes)} change{"" if len(plan.changes) == 1 else "s"} to Settings.lua', lines)],
            footer, 'Restore', self,
        )
        if self._run_dialog(confirm) != QDialog.Accepted:
            return False
        try:
            settings_edit.commit_settings_edit(plan, self._journal_dir(), reader=self._settings_reader)
        except (framework_writer.WriterRefused, framework_writer.WriteFailed) as error:
            self.info("Couldn't restore this mode", str(error))
            return False
        self._report_gear_write(
            f'Restored {name} to {family_label} cycle.',
            self._apply_settings_now(profile, plan),
        )
        self._select_after_read = gearswap_reader.render_path(list(_mode_destination_path(family, name)))
        self.request(force=True)
        return True

    def _remove_current_mode(self) -> None:
        meta = self._custom_mode_meta.get(self.current_path)
        if meta and meta.get('state') == 'custom':
            self.open_remove_custom_mode(meta['family'], meta['value'])

    def _restore_current_mode(self) -> None:
        meta = self._custom_mode_meta.get(self.current_path)
        if meta and meta.get('state') == 'removed':
            self.open_restore_custom_mode(meta['family'], meta['value'])

    # --- S4: Weapon Sets (new, rename, delete) ------------------------------------
    def selected_weapon_set(self) -> str:
        """The Weapon Set name selected in the tree, or ''."""
        keys = set_keys(self.read, self.current_path)
        return keys[1] if len(keys) == 2 and keys[0] == 'weapons' else ''

    def _sync_weapon_menu(self) -> None:
        name = self.selected_weapon_set()
        for action, verb in ((self.weapon_rename_action, 'Rename'), (self.weapon_delete_action, 'Delete')):
            action.setEnabled(bool(name))
            action.setText(f'{verb} Weapon Set {name}…' if name else f'{verb} Weapon Set… (select one first)')

    def _tree_context_menu(self, pos) -> None:
        item = self.tree.itemAt(pos)
        if item is None or self.read is None or self.read.framework is None:
            return
        family = item.data(0, FAMILY_ROLE) or ''
        if family:
            features = framework_read.installed_features(self._windower())
            can_add = settings_edit.CUSTOM_MODES_FEATURE in features
            fam_label = MODE_FAMILY_BY_NAME.get(family, (family,))[0]
            menu = QMenu(self.tree)
            act = menu.addAction(f'Add {fam_label} mode…', lambda: self.open_add_custom_mode(family))
            act.setEnabled(can_add)
            if not can_add:
                hint = menu.addAction(CUSTOM_MODES_UPDATE_MSG)
                hint.setEnabled(False)
            menu.exec(self.tree.viewport().mapToGlobal(pos))
            return
        path = item.data(0, PATH_ROLE) or ''
        meta = self._custom_mode_meta.get(path)
        if meta:
            fam_label = MODE_FAMILY_BY_NAME.get(meta['family'], (meta['family'],))[0]
            menu = QMenu(self.tree)
            if meta.get('state') == 'custom':
                menu.addAction(
                    f'Remove {meta["value"]} from {fam_label} cycle…',
                    lambda: self.open_remove_custom_mode(meta['family'], meta['value']),
                )
            elif meta.get('state') == 'removed':
                menu.addAction(
                    f'Restore {meta["value"]} to {fam_label} cycle…',
                    lambda: self.open_restore_custom_mode(meta['family'], meta['value']),
                )
            menu.exec(self.tree.viewport().mapToGlobal(pos))
            return
        keys = set_keys(self.read, path)
        if not (len(keys) == 2 and keys[0] == 'weapons'):
            return
        name = keys[1]
        menu = QMenu(self.tree)
        menu.addAction(f'Rename Weapon Set {name}…', lambda: self.open_rename_weapon_set(name))
        menu.addAction(f'Delete Weapon Set {name}…', lambda: self.open_delete_weapon_set(name))
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def _weapon_owned(self):
        return [r for r in self.ctx.inventory_snapshot.get(self.read.character) or ()]

    def open_new_weapon_set(self) -> bool:
        title = 'New Weapon Set'
        if not self._fill_ready(title):
            return False
        job = self.read.job
        raw = self._weapon_owned()
        game = set_manager.GameData.load(self._windower())
        taken = weapon_sets.existing_names(self.read)
        dialog = weapon_set_dialogs.NewWeaponSetDialog(job, raw, game, taken, self)
        if self._run_dialog(dialog) != QDialog.Accepted:
            return False
        name, main, sub, ranged, subjobs = dialog.result_values()
        server = self.ctx.snapshot_server(self.read.character)
        plan = weapon_sets.plan_new(self.read, name, main, sub, ranged, subjobs, owned=raw, game=game,
                                    install_dir=self.ctx.data_dir, windower_dir=self._windower(), server=server)
        if isinstance(plan, framework_edit.Refusal):
            self.info("Can't make this Weapon Set", plan.reason)
            return False
        lines = [f'Main hand: {main.get("name")}', f'Off-hand: {sub.get("name") if sub else "(none)"}']
        if ranged:
            lines.append(f'Ranged: {ranged.get("name")}')
        choice = next((c for c in weapon_sets.offhand_choices(raw, game, job) if sub is not None and c.row == sub),
                      None)
        lines.append(weapon_sets.dual_wield_line(choice, subjobs))
        if plan.new_records:
            lines.append(f'Equipment.lua gets {len(plan.new_records)} new record'
                         f'{"" if len(plan.new_records) == 1 else "s"} for augmented copies.')
        footer = f"A backup of {plan.file} is kept in the profile's .backups folder."
        confirm = guide_fill.ConfirmFillDialog(f'Make Weapon Set {name} in {plan.file}?',
                                               'Nothing is saved until you press Create',
                                               [(f'New Weapon Set {name}', lines)], footer, 'Create', self)
        if self._run_dialog(confirm) != QDialog.Accepted:
            return False
        try:
            framework_edit.commit(plan, self._journal_dir())
        except (framework_writer.WriterRefused, framework_writer.WriteFailed) as error:
            self.info("Couldn't make this Weapon Set", str(error))
            return False
        self._report_gear_write(f'Made Weapon Set {name} in {plan.file}.',
                                self._apply_now_after_write(self._profile_info(), job))
        self._select_after_read = gearswap_reader.render_path(['weapons', name])
        self.request(force=True)
        return True

    def open_rename_weapon_set(self, name: str = '') -> bool:
        title = 'Rename Weapon Set'
        name = name or self.selected_weapon_set()
        if not name:
            self.info(title, 'Select a Weapon Set in the list first.')
            return False
        if not self._fill_ready(title):
            return False
        dialog = weapon_set_dialogs.RenameWeaponSetDialog(name, weapon_sets.existing_names(self.read), self)
        if self._run_dialog(dialog) != QDialog.Accepted:
            return False
        new_name = dialog.new_name()
        return self._weapon_set_edit(title, name, new_name)

    def open_delete_weapon_set(self, name: str = '') -> bool:
        title = 'Delete Weapon Set'
        name = name or self.selected_weapon_set()
        if not name:
            self.info(title, 'Select a Weapon Set in the list first.')
            return False
        if not self._fill_ready(title):
            return False
        return self._weapon_set_edit(title, name, '')

    def _weapon_set_edit(self, title: str, name: str, new_name: str) -> bool:
        job = self.read.job
        server = self.ctx.snapshot_server(self.read.character)
        kwargs = dict(owned=self._weapon_owned(), install_dir=self.ctx.data_dir, windower_dir=self._windower(),
                      server=server)
        result = (weapon_sets.plan_rename(self.read, name, new_name, **kwargs) if new_name
                  else weapon_sets.plan_delete(self.read, name, **kwargs))
        if isinstance(result, framework_edit.Refusal):
            self.info(f"Can't {title.split()[0].lower()} {name}", result.reason)
            return False
        plan = result.plan
        if new_name:
            heading = f'Rename Weapon Set {name} to {new_name} in {plan.file}?'
            lines = ['Its weapons stay the same.']
        else:
            heading = f'Delete Weapon Set {name} from {plan.file}?'
            lines = ['Its weapons stay in your inventory; only the set goes, and Win+F8 stops offering it.']
        if result.hotkeys:
            keys_text = ', '.join(result.hotkeys)
            lines.append(f'Your {keys_text} key{"" if len(result.hotkeys) == 1 else "s"} pick{"s" if len(result.hotkeys) == 1 else ""} '
                         f'this set by name; change {"it" if len(result.hotkeys) == 1 else "them"} on the Hotkeys page '
                         'afterwards.')
        lines.append('If this set is picked in game, your weapons go back to Default after the reload.')
        footer = f"A backup of {plan.file} is kept in the profile's .backups folder."
        verb = 'Rename' if new_name else 'Delete'
        confirm = guide_fill.ConfirmFillDialog(heading, f'Nothing is saved until you press {verb}',
                                               [(f'Weapon Set {name}', lines)], footer, verb, self)
        if self._run_dialog(confirm) != QDialog.Accepted:
            return False
        try:
            framework_edit.commit(plan, self._journal_dir())
        except (framework_writer.WriterRefused, framework_writer.WriteFailed) as error:
            self.info(f"Couldn't {verb.lower()} {name}", str(error))
            return False
        done = f'Renamed Weapon Set {name} to {new_name}' if new_name else f'Deleted Weapon Set {name}'
        self._report_gear_write(f'{done} in {plan.file}.', self._apply_now_after_write(self._profile_info(), job))
        if new_name:
            self._select_after_read = gearswap_reader.render_path(['weapons', new_name])
        self.request(force=True)
        return True

    def _report_gear_write(self, message, sent):
        if sent:
            self.status(f"{message} Sent to the game (Apply Now).")
        else:
            self.action_status(f"{message} Switch to the edited job or type //gs reload while on that job.")

    def _apply_now_after_write(self, profile, job) -> bool:
        """Apply Now (contract §10) for `job` when the game runs it now, with the revision read after the write."""
        live = self._live_for(profile)
        if not live or live.main.upper() != job.upper():
            return False
        server = self.ctx.snapshot_server(self.read.character) if self.read is not None else None
        result = self._settings_reader(profile.profile_dir, {'profile_id': profile.profile_id,
                                                             'character': profile.character, 'server': server})
        revision = str(((((result.get('response') or {}).get('jobs') or {}).get(job.upper()) or {})
                        .get('revision')) or '')
        return self._apply_settings_now(profile, SimpleNamespace(revisions_after={job.upper(): revision}))

    # Seams for tests: the trusted reader and modal dialogs.
    def _settings_reader(self, profile_dir, expected=None):
        return framework_read.read(profile_dir, expected)

    def _run_dialog(self, dialog):
        return dialog.exec()

    def _live_for(self, profile):
        live = controls_edit.read_live_state(profile.profile_dir)
        if live is None or not live.fresh or live.profile_id != profile.profile_id:
            return None
        return live

    def _send_live(self, profile, message, done) -> None:
        live = self._live_for(profile)
        if live is None:
            self.status("The game isn't running this profile right now.")
            return
        bridge = getattr(self.ctx, 'bridge', None)
        sent = bridge is not None and bridge.send_to(live.character, live.server, message)
        self.status(done if sent else 'Could not reach the game for that character.')

    def _apply_settings_now(self, profile, plan) -> bool:
        """Contract §10 Apply Now for the running job, once; the next //gs reload loads it otherwise."""
        live = self._live_for(profile)
        revision = plan.revisions_after.get(live.main.upper()) if live else ''
        if not live or not revision:
            return False
        return controls_edit.send_apply_now(getattr(self.ctx, 'bridge', None), live,
                                            request_no=controls_edit.next_request_no(),
                                            sub_id=controls_edit.sub_job_id(live.sub), revision=revision)

    def _slot_icon_id(self, name: str, status=None, swap=None) -> int | None:
        """Resolve an item_id for a single visible Sets grid slot (no disk scan of off-screen sets)."""
        if swap is not None:
            pin = getattr(swap, 'pin', None)
            if pin is not None and type(getattr(pin, 'item_id', None)) is int:
                return pin.item_id
        elif status is not None:
            row = getattr(status, 'row', None)
            if isinstance(row, dict) and type(row.get('item_id')) is int:
                return row['item_id']
        if not name:
            return None
        windower = self._windower()
        if not windower:
            return None
        ids = item_res.by_name(windower).get(name.casefold(), ())
        if not ids:
            return None
        if len(ids) == 1:
            return ids[0]
        items = item_res.items(windower)
        return max(ids, key=lambda i: (getattr(items.get(i), 'item_level', 0),
                                       getattr(items.get(i), 'level', 0), i))

    def _draw_cells(self) -> None:
        """The current set's slot cards with its staged swaps and on-screen item icons laid over them (DT4, D13, P27)."""
        path, cells = self._base_cells
        if path != self.current_path:
            return
        view = self.view_by_path.get(path)
        statuses = view.statuses if view is not None else {}
        session = self.sessions.get(self._session_key(path)) if self.read is not None else None
        swaps = session.swaps if session else {}
        windower = self._windower()
        icon_px = max(16, round(32 * self._scale()))
        drawn = {}
        for slot, base_cell in cells.items():
            swap = swaps.get(slot)
            cell = staged_cell(base_cell, swap) if swap is not None else base_cell
            if windower and (swap is not None or cell.state not in ('empty', 'not_set')):
                item_id = self._slot_icon_id(cell.name, statuses.get(slot), swap)
                cell.icon = ui_item_icons.item_pixmap(windower, item_id, icon_px)
            else:
                cell.icon = None
            drawn[slot] = cell
        self.grid.set_cells(drawn)

    def _tally_removed_swap(self) -> None:
        """A chip's ✕ in Compare swaps removed one swap; the tally has already redrawn itself."""
        self._draw_cells()
        self._update_footer()
        self._mark_tree()
        self._show_discard()
        self._mark_used()
        entry = self.replacement_list.currentItem()
        self._update_swap_controls(entry.data(0, Qt.UserRole) if entry else None)

    def _show_tally(self, path: str) -> None:
        if self._analyzer is None:
            return
        if (path in self.view_by_path and self.read is not None and not self._busy
                and (self._windower(), *self._context()) == self._read_key):
            self._analyzer.set_selection(self.read, path, self.sessions.get(self._session_key(path)))
        else:
            self._analyzer.invalidate()

    def show_compare_swaps(self) -> None:
        """Bring the Compare swaps tab to the front (D4: it comes forward when a swap is staged)."""
        self.analyzer
        self.centre_scroll.ensureWidgetVisible(self.compare_title)

    def discard_sessions(self) -> None:
        self.sessions.clear()
        if self.read is not None:
            self.sessions_changed()

    def confirm_discard(self, discard: bool = True) -> bool:
        """Ask before staged swaps would be lost (character change, closing the app). True to go ahead.
        `discard=False` only asks: the caller drops the swaps once every question has said go ahead."""
        swaps, sets = self.staged_summary()
        if not swaps:
            return True
        where = '\n'.join(self.staged_lines())
        # No is the default: Enter or a stray click must never throw staged work away (I-26).
        answer = QMessageBox.question(self, 'Staged swaps', f"{staged_text(swaps, sets)} aren't saved. Discard?\n\n{where}",
                                      QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return False
        if discard:
            self.discard_sessions()
        return True

    def _discard_current(self) -> None:
        self.sessions.pop(self._session_key(self.current_path), None)
        self._recompute(keep=True)

    def _show_discard(self) -> None:
        self.discard_btn.setVisible(self.is_missing(self.current_path))

    def _mark_tree(self) -> None:
        """Cyan dot on sets with staged swaps; a group for staged sets the latest read lacks (D34)."""
        self.tree.blockSignals(True)
        for path, item in self._items.items():
            count = self.staged_in(path)
            item.setData(0, STAGED_ROLE, count)
            item.setIcon(0, _staged_dot() if count else QIcon())
            tip = item.data(0, TIP_ROLE) or _overlay_tooltip(path)
            item.setToolTip(0, tip + (f"\n{count} staged swap{'' if count == 1 else 's'}" if count else ''))
        group = self._missing_group
        if group is not None and self.tree.indexOfTopLevelItem(group) >= 0:
            self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(group))
        self._missing_group, self._missing_items = None, {}
        missing = sorted(key[4] for key, session in self.sessions.items()
                         if session.swaps and key[:4] == self._read_key and key[4] not in self.view_by_path)
        if missing:
            group = QTreeWidgetItem(['Not in your Lua now'])
            group.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)  # LC-39: keep highlight on keyboard nav
            group.setData(0, PATH_ROLE, '')
            self.tree.addTopLevelItem(group)
            for path in missing:
                count = self.staged_in(path)
                item = QTreeWidgetItem([f"{short_path(path)} isn't in your Lua now · {count} staged"])
                item.setData(0, PATH_ROLE, path)
                item.setData(0, MISSING_ROLE, True)
                item.setData(0, STAGED_ROLE, count)
                item.setIcon(0, _staged_dot())
                theme.set_item_color(item, 'WARNING', column=0)
                item.setToolTip(0, f'{path} is no longer in your Lua. Its staged swaps return if the set comes back.')
                group.addChild(item)
                self._missing_items[path] = item
            group.setExpanded(True)
            self._missing_group = group
        self.tree.blockSignals(False)

    # --- showing the page -------------------------------------------------
    def hideEvent(self, event) -> None:
        # Leaving the page closes its popup, pinned or not (a pinned one survives refreshes, LC-5).
        if self._analyzer is not None:
            self._analyzer.card.invalidate()
        super().hideEvent(event)

    def on_shown(self) -> None:
        self.analyzer.activate()
        if not self._filter_installed and self.window() is not self:
            self.window().installEventFilter(self)
            self._filter_installed = True
        scale = self._scale()
        if not self._labels_styled or abs(scale - self.grid.scale) > 0.001:
            self.grid.set_scale(scale)
            self._apply_label_styles()
        if not self._shown_once:
            self._shown_once = True
            if self._fill_contexts():
                self.request()
        elif self.read is not None:
            # Files may have changed; a cache hit costs a few stats. Keep the picked replacement (A10).
            self.request(preserve_replacement=True)

    def eventFilter(self, obj, event):
        # The window can still deliver events while Qt is destroying its child widgets.
        if not isValid(self) or not isValid(self.replacement_list):
            return False
        if obj is self.replacement_list.viewport():
            if event.type() == QEvent.ToolTip and hover_popups_enabled(self.ctx):
                entry = self.replacement_list.itemAt(event.pos())     # LC-1: the item popup replaces it
                if entry is not None and entry.data(0, Qt.UserRole):
                    return True
            if event.type() == QEvent.MouseMove:
                if not hover_popups_enabled(self.ctx):
                    self._rep_hover_timer.stop()
                    self._rep_hover_entry = None
                    return False
                entry = self.replacement_list.itemAt(event.position().toPoint())
                row = entry.data(0, Qt.UserRole) if entry is not None else None
                if entry is not self._rep_hover_entry:
                    self._rep_hover_timer.stop()
                    self._rep_hover_entry = entry if row else None
                    card = self._analyzer.card if self._analyzer is not None else None
                    if not row:
                        if card is not None and card.isVisible() and not card.pinned:
                            card.invalidate()
                    elif not (card is not None and card.isVisible() and card.pinned):
                        self._rep_hover_timer.setInterval(120 if (card is not None and card.isVisible()) else 350)
                        self._rep_hover_timer.start()
            elif event.type() in (QEvent.Leave, QEvent.Hide):
                self._rep_hover_timer.stop()
                self._rep_hover_entry = None
                if event.type() == QEvent.Hide and self._analyzer is not None:
                    self._analyzer.card.close_if_unpinned()
            return False
        if obj is self.replacement_list and event.type() == QEvent.KeyPress and keys.is_enter(event):
            # Enter on a group heading folds it (I-36); on a candidate it is "Swap in" / "Replace staged
            # swap" (D19); a blocked one says why. The number-pad Enter counts too.
            entry = self.replacement_list.currentItem()
            if entry is not None and entry.data(0, Qt.UserRole) is None and entry.childCount():
                entry.setExpanded(not entry.isExpanded())
            elif self.swap_btn.isVisible() and self.swap_btn.isEnabled():
                self._stage_selected()
            return True
        if obj is self.workspace and event.type() == QEvent.Resize:
            self._layout_mode()
        elif obj is self.window() and event.type() == QEvent.ActivationChange:
            # Back from pasting in an editor: re-read quietly; unchanged files are a cache hit (design D11).
            if self.window().isActiveWindow() and self.isVisible() and self.read is not None:
                self.request(preserve_replacement=True)
        return False

    def _fill_contexts(self) -> bool:
        """Fill the character and job pickers; show a message and return False when nothing can be read."""
        windower_dir = self._windower()
        if not windower_dir or not os.path.isdir(windower_dir):
            choose = getattr(self.window(), 'choose_windower', None)
            self.message.show_message('Choose your Windower folder in Settings',
                                      'The Sets page reads your GearSwap files from it.',
                                      'Choose folder…' if choose else '', choose)
            self.body.setCurrentWidget(self.message)
            return False
        if not os.path.isdir(gearswap_files.gearswap_dir(windower_dir)):
            self.message.show_message("GearSwap isn't installed.",
                                      "Install GearSwap in Windower's addon list to see your sets here.")
            self.body.setCurrentWidget(self.message)
            return False
        names = {key for key in self.ctx.inventory_snapshot if not key.startswith('Imported: ')}
        live = self._live()
        if live[0]:
            names.add(live[0])
        with_files = gearswap_files.characters_with_files(windower_dir)
        names = sorted(names | with_files, key=str.casefold)
        self.character_combo.blockSignals(True)
        self.character_combo.clear()
        self.character_combo.addItems(names)
        for preferred in (live[0], self.ctx.settings.get('sets_character') or '',
                          next((n for n in names if n in with_files), '')):
            if preferred in names:
                self.character_combo.setCurrentText(preferred)
                break
        self.character_combo.blockSignals(False)
        if not names:
            self.message.show_message('No GearSwap files yet', 'Log in with the Nexus addon running, or add a job '
                                      'file under addons/GearSwap/data.')
            self.body.setCurrentWidget(self.message)
            return False
        return self._fill_jobs()

    def _fill_jobs(self, prefer: str = '', prefer_sub: str = None) -> bool:
        windower_dir = self._windower()
        character = self.character_combo.currentText()
        live = self._live()
        current = self.job_combo.currentData() or ''
        self.job_combo.blockSignals(True)
        self.job_combo.clear()
        first = ''
        for job in JOBS:
            found = gearswap_files.find_job_file(windower_dir, character, job).path
            self.job_combo.addItem(job if found else f'{job} (no file)', job)
            item = self.job_combo.model().item(self.job_combo.count() - 1)
            item.setEnabled(bool(found))
            if found and not first:
                first = job
        same_player = live[0] and live[0].casefold() == character.casefold()
        wanted = [prefer, live[1] if same_player else '', current, first]
        for job in wanted:
            index = self.job_combo.findData(job) if job else -1
            if index >= 0 and self.job_combo.model().item(index).isEnabled():
                self.job_combo.setCurrentIndex(index)
                break
        self.job_combo.blockSignals(False)
        sub = prefer_sub if prefer_sub is not None else (live[2] if same_player and self.job_combo.currentData() == live[1] else None)
        if sub is not None:
            self.sub_combo.setCurrentText(sub if sub in JOBS else 'None')
        if not first:
            dirs = gearswap_files.search_dirs(windower_dir, character)
            self.message.show_message(f'No GearSwap files for {character}', 'GearSwap looks in these folders:',
                                      details='\n'.join(dirs))
            self.body.setCurrentWidget(self.message)
            return False
        return True

    # --- picking ----------------------------------------------------------
    def _character_picked(self, _index) -> None:
        previous = self._read_key[1] if self._read_key else ''
        if previous and self.character_combo.currentText() != previous and not self.confirm_discard():
            self.character_combo.blockSignals(True)
            self.character_combo.setCurrentText(previous)
            self.character_combo.blockSignals(False)
            return
        self._clear_panel()
        self.ctx.settings.set('sets_character', self.character_combo.currentText())
        self.pinned = True
        if self._fill_jobs():
            self.request()
        self._update_follow()

    def _manual_pick(self) -> None:
        self.pinned = True
        self.request()
        self._update_follow()

    def _game_state(self, _state: dict) -> None:
        """Follow the game's character and job unless a job was picked by hand (design D12)."""
        name, job, sub = self._live()
        # Following the game never discards staged swaps: a different character waits for a manual pick (D11).
        keeps_swaps = self.staged_summary()[0] and name != self.character_combo.currentText()
        if self._shown_once and not self.pinned and self._copy_target is None and name and job and not keeps_swaps:
            # A game job with no file can't be selected, so the context never matches; follow each game
            # state once instead of re-searching every job file on every update from the game.
            if (name, job, sub) != self._context() and (name, job, sub) != self._followed:
                self._followed = (name, job, sub)
                if self.character_combo.findText(name) < 0:
                    self.character_combo.addItem(name)
                self.character_combo.setCurrentText(name)
                if self._fill_jobs(prefer=job, prefer_sub=sub):
                    self.request()
        self._update_follow()

    def _follow_game(self) -> None:
        self._reset_copy()
        self.pinned = False
        self._followed = None
        self._game_state(self.ctx.bridge.state or {})

    def _update_follow(self) -> None:
        name, job, sub = self._live()
        differs = bool(name and job) and (name, job, sub) != self._context()
        # I31 (live test 2026-12-12): an open replacement pick, or staged swaps for another character, pause
        # following too; without the button the page then sat on the old job with no way back but a hand pick.
        paused = self._copy_target is not None or bool(
            self.staged_summary()[0] and name != self.character_combo.currentText())
        show = differs and (self.pinned or paused)
        self.follow_label.setText(f'Game is on {job}/{sub} ·' if sub else f'Game is on {job} ·')
        self.follow_label.setVisible(show)
        self.follow_btn.setVisible(show)

    def _reload_files(self) -> None:
        """LC-43: re-scan available job files (e.g. after Add jobs) and force-read the selected job."""
        self._followed = None
        live = self._live()
        current_job = self.job_combo.currentData() or ''
        prefer = live[1] if (not self.pinned and live[0] and live[0].casefold() == self.character_combo.currentText().casefold() and live[1]) else current_job
        self._fill_jobs(prefer=prefer, prefer_sub=self.sub_combo.currentText())
        self.request(force=True)

    # --- reading ----------------------------------------------------------
    def request(self, force: bool = False, *, preserve_replacement: bool = False) -> None:
        """Read the picked job. One read at a time; requests made meanwhile collapse to the latest (eng D15)."""
        character, job, sub = self._context()
        if not character or not job:
            return
        self.analyzer.invalidate()
        key = (self._windower(), character, job, sub)
        if key != self._read_key:
            self._close_review()
        choice = None
        if preserve_replacement and not force and key == self._read_key and self._current_row():
            # Keep the picked candidate (A10), also when it has no copy fix: a slot the set doesn't write yet,
            # or a blocked fix (I-37, I-40: picking the set in a dialog re-activates the window and re-reads).
            entry = self.replacement_list.currentItem()
            view = self.view_by_path.get(self.current_path)
            row = entry.data(0, Qt.UserRole) if entry is not None else None
            if row and view:
                choice = (key, self.current_path, self.current_slot, view.set_read.pieces.get(self.current_slot),
                          row, dict(self.read.files), self.read.path)
        elif preserve_replacement and not force and self._focus_choice and self._focus_choice[0] == key:
            # An earlier refresh already cleared the copy panel and saved the choice; a second refresh
            # queued behind it (page shown + window activated) must not drop it.
            choice = self._focus_choice
        self._focus_choice = choice
        self._reset_copy()
        self.replacements.setEnabled(False)
        self.open_file_btn.setEnabled(False)
        self.remove_piece_btn.setEnabled(False)
        self._generation += 1
        self._latest = self._generation
        args = {'windower_dir': self._windower(), 'character': character, 'job': job, 'sub_job': sub,
                'force': force, 'install_dir': getattr(self.ctx, 'data_dir', None)}
        same = self.read is not None and key == self._read_key
        found = gearswap_files.find_job_file(self._windower(), character, job).path
        reading = f'Reading {os.path.basename(found or "")}…'
        if same:
            self.grid.set_dimmed(True)
            self.reading.setText(reading)
            self.reading.show()
        else:
            self._clear_panel()
            if self.read is None or self.body.currentWidget() is self.message:
                self.message.show_message(reading)
                self.body.setCurrentWidget(self.message)
            else:
                self.grid.set_dimmed(True)
                self.reading.setText(reading)
                self.reading.show()
        if self._busy:
            self._pending = (self._generation, args)
            return
        self._start(self._generation, args)

    def _start(self, generation: int, args: dict) -> None:
        self._busy = True
        self.read_count += 1
        task = _ReadTask(generation, args)
        task.signals.done.connect(self._read_done)
        QThreadPool.globalInstance().start(task)

    def _read_done(self, generation: int, read) -> None:
        self._busy = False
        if generation == self._latest:  # older answers are dropped (a later pick, a Reload)
            self._apply(read)
        if self._pending:
            generation, args = self._pending
            self._pending = None
            self._start(generation, args)
        if self._fill_after_read is not None and not self._busy:
            (guide_id,), self._fill_after_read = self._fill_after_read, None
            QTimer.singleShot(0, lambda: self.open_fill_from_guide(guide_id))
        if self._select_after_read is not None and not self._busy:
            path, self._select_after_read = self._select_after_read, None
            QTimer.singleShot(0, lambda: self._select_path(path) if path in getattr(self, '_items', {}) else None)

    def _apply(self, read) -> None:
        choice, self._focus_choice = self._focus_choice, None
        self._reset_copy()
        self.reading.hide()
        self.grid.set_dimmed(False)
        key = (self._windower(), read.character, read.job, read.sub_job)
        same_context = key == self._read_key
        self._read_key = key
        self.read = read
        self._update_freshness()
        self.fill_btn.setVisible(bool(getattr(read.framework, 'destinations', None)))
        self.gs_settings_btn.setVisible(read.framework is not None)
        self.new_set_btn.setVisible(bool(getattr(read.framework, 'destinations', None)))
        self.weapon_btn.setVisible(bool(getattr(read.framework, 'destinations', None)))
        self.tree_caption.setText(TREE_CAPTION_NEXUS if read.framework is not None else TREE_CAPTION_LUA)
        entry = self._guide_entry
        if entry and (read.character.casefold(), read.job) != (entry['character'].casefold(), entry['job']):
            entry = None   # an older read; the guide's job is still coming
        if read.error == gearswap_reader.NO_FILE:
            self._guide_entry = None
            self.message.show_message(f"No GearSwap file for {read.character}'s {read.job}",
                                      'GearSwap looks in these folders:',
                                      details='\n'.join(gearswap_files.search_dirs(self._windower(), read.character)))
            self.body.setCurrentWidget(self.message)
            return
        if read.error and not read.partial:
            self._guide_entry = None
            name = os.path.basename(read.path)
            self.message.show_message(f"Couldn't read {name}: {read.error}", 'Other jobs still work.', 'Retry',
                                      lambda: self.request(force=True), read.error_details or read.error)
            self.body.setCurrentWidget(self.message)
            return
        self.body.setCurrentWidget(self.workspace)
        if not same_context:
            self._guide_place = None
            self._previous_cells = {}
            self.current_path = ''
            self.current_slot = ''
        self._recompute(keep=same_context)
        self._update_open_file()
        if entry:
            self._finish_guide_entry()
            return
        if choice and same_context:
            old_key, path, slot, old_piece, row, files, job_file = choice
            view = self.view_by_path.get(path)
            if (old_key == key and read.path == job_file and read.files == files and self.current_path == path
                    and self.current_slot == slot and view and view.set_read.pieces.get(slot) == old_piece):
                if row.get('planned'):
                    if not self.planning:
                        return
                    self.replacement_filter.setText(row['name'])   # Planning lists gear by search
                for i in range(self.replacement_list.topLevelItemCount()):
                    group = self.replacement_list.topLevelItem(i)
                    for j in range(group.childCount()):
                        entry = group.child(j)
                        if entry.data(0, Qt.UserRole) == row:
                            self.replacement_list.setCurrentItem(entry)
                            return

    def _recompute(self, keep: bool = True) -> None:
        """Statuses from the snapshot; no Lua runs here."""
        if self.read is None or self.body.currentWidget() is not self.workspace:
            return
        self.views = set_manager.build_views(self.read, self.ctx.inventory_snapshot, self._windower())
        self.view_by_path = {view.set_read.path: view for view in self.views}
        self._custom_mode_meta = {}
        self._empty_mode_destinations = {}
        self._empty_mode_base = {}
        info = self.read.framework
        if info is not None:
            custom_dests = getattr(info, 'custom_mode_destinations', None) or ()
            mode_order = getattr(info, 'mode_order', None) or {}
            for row in custom_dests:
                path_tuple = tuple(str(p) for p in (row.get('path') or ()))
                if not path_tuple:
                    continue
                set_path = gearswap_reader.render_path(list(path_tuple))
                self._custom_mode_meta[set_path] = {
                    'family': str(row.get('family') or ''),
                    'value': str(row.get('value') or ''),
                    'state': str(row.get('state') or 'custom'),
                    'path': path_tuple,
                    'definition_id': row.get('definition_id'),
                }
            declared = {
                tuple(str(p) for p in (r.get('path') or ())): r
                for r in (getattr(info, 'destinations', None) or ()) if r.get('path')
            }
            for family, label, prefix in MODE_FAMILIES:
                base_short = '.'.join(prefix)
                seen_vals = set()
                ordered_vals = list(mode_order.get(family) or ())
                ordered_vals += [
                    str(r['value']) for r in custom_dests
                    if r.get('family') == family and r.get('value')
                ]
                for val in ordered_vals:
                    key_fold = str(val).casefold()
                    if key_fold in seen_vals:
                        continue
                    seen_vals.add(key_fold)
                    path_tuple = (*prefix, str(val))
                    set_path = gearswap_reader.render_path(list(path_tuple))
                    if path_tuple not in declared and set_path not in self._custom_mode_meta:
                        continue
                    self._empty_mode_base[set_path] = base_short
                    if set_path not in self.view_by_path:
                        sr = gearswap_reader.SetRead(set_path, list(path_tuple), {}, empty_in_file=False)
                        empty_statuses = {slot: set_manager.SlotStatus('not_set') for slot in EquipGrid.SLOT_ORDER}
                        sv = set_manager.SetView(sr, label, empty_statuses, {})
                        self.views.append(sv)
                        self.view_by_path[set_path] = sv
                        self._empty_mode_destinations[set_path] = path_tuple
            for set_path, meta in self._custom_mode_meta.items():
                if set_path not in self.view_by_path:
                    path_tuple = meta['path']
                    sr = gearswap_reader.SetRead(set_path, list(path_tuple), {}, empty_in_file=False)
                    purpose = set_manager.framework_group(path_tuple) or set_manager.UTILITY
                    empty_statuses = {slot: set_manager.SlotStatus('not_set') for slot in EquipGrid.SLOT_ORDER}
                    sv = set_manager.SetView(sr, purpose, empty_statuses, {})
                    self.views.append(sv)
                    self.view_by_path[set_path] = sv
                    self._empty_mode_destinations[set_path] = path_tuple
                    self._empty_mode_base[set_path] = '.'.join(path_tuple[:-1]) or 'base'
        state = set_manager.snapshot_state(self.ctx.inventory_snapshot, self.read.character)
        self._snapshot_state = state
        self._refresh_sessions()
        self.shared_note.setText(f'Uses {os.path.basename(self.read.path)}, shared with other jobs.')
        self.shared_note.setVisible(self.read.shared_file)
        self._fill_tree()
        path = ''
        if self._select_after_read and self._select_after_read in self.view_by_path:
            path, self._select_after_read = self._select_after_read, None
        if not path:
            path = self.current_path if keep and self.current_path in self.view_by_path else ''
        if not path:  # first set needing attention in tree order, else the first set (design D8)
            order = {purpose: i for i, purpose in enumerate(set_manager.PURPOSE_ORDER)}
            ordered = sorted(self.views, key=lambda v: order.get(v.purpose, len(order)))
            real = [v for v in ordered if v.set_read.path not in self._empty_mode_destinations]
            attention = [v for v in real if v.attention and not v.set_read.empty_in_file]
            pool = attention or [v for v in real if not v.set_read.empty_in_file] or real or ordered
            path = pool[0].set_read.path if pool else ''
        self._select_path(path)
        self._update_strip()

    def _inventory_changed(self) -> None:
        entry = self.replacement_list.currentItem()
        row = entry.data(0, Qt.UserRole) if entry is not None else None
        place = (self.current_path, self.current_slot)
        self._recompute(keep=True)
        self._update_freshness()
        if row:
            self._reselect_candidate(place, row)

    def _current_row(self):
        """The candidate row under the list's current item; None for a group heading or no current item."""
        item = self.replacement_list.currentItem()
        return item.data(0, Qt.UserRole) if item is not None else None

    def _reselect_candidate(self, place, row) -> None:
        """I-40: an inventory update rebuilds the candidate list. Keep the picked piece (its Preview and side-by-side)
        when the same copy is still listed for the same set and slot; a copy that is gone stays unselected."""
        if (self.current_path, self.current_slot) != place or self.replacement_list.currentItem() is not None:
            return

        def identity(r):
            return (r.get('item_id'), (r.get('character') or '').casefold(), r.get('bag', ''),
                    r.get('augments', ''), bool(r.get('planned')))
        if row.get('planned'):
            if not self.planning:
                return
            self.replacement_filter.setText(row['name'])   # Planning lists gear by search
        for i in range(self.replacement_list.topLevelItemCount()):
            group = self.replacement_list.topLevelItem(i)
            for j in range(group.childCount()):
                item = group.child(j)
                data = item.data(0, Qt.UserRole)
                if data and identity(data) == identity(row) and not item.isHidden():
                    self.replacement_list.setCurrentItem(item)
                    self.replacement_list.scrollToItem(item)
                    return

    def _windower_changed(self, _path: str) -> None:
        self.analyzer.invalidate('Equipment source changed')
        if self._shown_once:
            self.analyzer.activate()
        self._focus_choice = None
        self._clear_panel()
        self._generation += 1
        self._latest = self._generation
        self._pending = None
        gearswap_reader.clear_cache()
        item_res.clear()
        self.read = None
        self._read_key = None
        if self._shown_once and self._fill_contexts():
            self.request()

    def _update_freshness(self) -> None:
        parts = []
        if self.read is not None and self.read.read_at:
            parts.append(f'Lua read {relative_time(self.read.read_at)}')
        character = self.character_combo.currentText()
        updated = (self.ctx.settings.get('inventory_updated') or {}).get(character)
        if updated:
            text = 'Inventory from ' + time.strftime('%d %b %H:%M', time.localtime(float(updated)))
            if self.ctx.snapshot_server(character) is None:
                text += ' (server unknown)'  # saved by an addon older than 1.6.0; display only, no edits
            parts.append(text)
        else:
            parts.append('No inventory yet')
        self.freshness.setText(' · '.join(parts))

    def _update_strip(self) -> None:
        """One status strip, in priority order: read incomplete > gear warnings > skipped hotkeys > no snapshot > empty snapshot (D9)."""
        details = ''
        gear_warnings, hotkey_warnings = _split_read_warnings(self.read.warnings if self.read is not None else ())
        if self.read is not None and self.read.partial:
            text, colour, tint = 'Read incomplete: some sets may be missing', '@WARNING@', '@WARNING:0.08@'
            details = f'{self.read.error}\n\n{self.read.error_details}'.strip()
        elif gear_warnings:
            colour, tint = '@WARNING@', '@WARNING:0.08@'
            if len(gear_warnings) == 1 and not hotkey_warnings:
                text = f'⚠ {gear_warnings[0]}'
                details = (gear_warnings[0] + '\n\nGearSwap in game will refuse gear this job cannot wear or equip '
                           'in that slot. You can still edit and save this set.')
            else:
                count = len(gear_warnings)
                text = (f'⚠ {count} gear warning{"s" if count != 1 else ""}: GearSwap in game will refuse gear '
                        "this job can't wear.")
                if hotkey_warnings:
                    hk = len(hotkey_warnings)
                    text += f' ({hk} hotkey{"s" if hk != 1 else ""} also skipped.)'
                parts = ['\n'.join(gear_warnings),
                         'GearSwap in game will refuse gear this job cannot wear or equip in that slot. '
                         'You can still edit and save these sets.']
                if hotkey_warnings:
                    parts.append('\n'.join(hotkey_warnings))
                details = '\n\n'.join(parts)
        elif hotkey_warnings:
            count = len(hotkey_warnings)
            text = (f'{count} hotkey{"s" if count != 1 else ""} skipped: this version of Vana\'diel Nexus '
                    'doesn\'t know {}. Your sets are fine.'.format('them' if count != 1 else 'it'))
            colour, tint = '@WARNING@', '@WARNING:0.08@'
            details = ('\n'.join(hotkey_warnings) + '\n\nThe game still uses these keys if your installed '
                       'framework knows them. Updating Vana\'diel Nexus usually clears this.')
        elif self._snapshot_state == 'absent':
            text, colour, tint = 'Log in with the Nexus addon running to see what you own', '@FAINT@', '@SURFACE@'
        elif self._snapshot_state == 'empty':
            text, colour, tint = f'No items recorded for {self.read.character}.', '@FAINT@', '@SURFACE@'
        else:
            self.strip.hide()
            self.details.hide()
            return
        self.strip_label.setText(text)
        theme.set_style(self.strip_label, f'color: {colour}; background: transparent;')
        theme.set_style(self.strip, f'background: {tint}; border-radius: 6px;')
        self.strip_details_btn.setVisible(bool(details))
        self.strip_retry_btn.setVisible(bool(details))
        self.details.setPlainText(details)
        lines = min(8, max(2, details.count('\n') + 1))
        self.details.setFixedHeight(self.details.fontMetrics().lineSpacing() * lines + 16)
        if not details:
            self.details.hide()
        self.strip.show()

    def _toggle_details(self) -> None:
        self.details.setVisible(not self.details.isVisible())

    # --- tree -------------------------------------------------------------
    def _group_for_view(self, view, info) -> str:
        """Display group name for a SetView on a framework profile with mode_order."""
        path = view.set_read.path
        meta = self._custom_mode_meta.get(path)
        if meta and meta.get('family') in MODE_FAMILY_BY_NAME:
            return MODE_FAMILY_BY_NAME[meta['family']][0]
        if view.purpose in (set_manager.OVERLAYS, set_manager.WEAPONS):
            return view.purpose
        keys = [str(k) for k in (view.set_read.keys or ())]
        if keys[:1] == ['engaged']:
            return 'Engaged'
        if keys[:1] == ['idle']:
            return 'Idle'
        if keys[:2] == ['precast', 'WS'] or view.purpose == 'Weapon skill':
            return 'Weapon skill'
        casting_modes = set((getattr(info, 'mode_order', None) or {}).get('Casting') or ())
        if keys == ['midcast'] or (len(keys) == 2 and keys[0] == 'midcast' and keys[1] in casting_modes):
            return 'Casting'
        return view.purpose

    def _sort_key_for_group(self, view, family: str, prefix: tuple, mode_order: dict):
        keys = tuple(str(k) for k in (view.set_read.keys or ()))
        if keys == prefix:
            return (0, 0, ())
        meta = self._custom_mode_meta.get(view.set_read.path)
        if meta and meta.get('state') == 'removed':
            return (2, 0, (str(meta.get('value', '')).casefold(),))
        if len(keys) == len(prefix) + 1 and keys[:len(prefix)] == prefix:
            order_list = list(mode_order.get(family) or ())
            rank = {str(v).casefold(): i for i, v in enumerate(order_list)}
            val_fold = keys[-1].casefold()
            if val_fold in rank:
                return (1, rank[val_fold], (val_fold,))
        return (3, 0, set_manager.list_order(view.set_read))

    def _fill_tree(self) -> None:
        self.tree.blockSignals(True)
        self.tree.clear()
        self._items = {}
        self._family_add_buttons = {}
        self._missing_group, self._missing_items = None, {}  # cleared with the tree
        info = self.read.framework if self.read is not None else None
        mode_order = getattr(info, 'mode_order', None) or {}
        has_mode_families = bool(info is not None and mode_order)
        features = framework_read.installed_features(self._windower()) if has_mode_families else set()
        can_add_custom = settings_edit.CUSTOM_MODES_FEATURE in features
        self.custom_modes_update_note.setVisible(has_mode_families and not can_add_custom)

        groups = {}
        for view in self.views:
            group_name = self._group_for_view(view, info) if has_mode_families else view.purpose
            groups.setdefault(group_name, []).append(view)
        bold = QFont(self.tree.font())
        bold.setWeight(QFont.DemiBold)
        try:
            game = set_manager.GameData.load(self._windower())
        except Exception:   # no Windower folder yet: Weapon Sets just show no subjob badge
            game = None

        if has_mode_families:
            family_labels = [label for fam, label, _pref in MODE_FAMILIES if fam in mode_order]
            group_order = family_labels + [
                p for p in set_manager.PURPOSE_ORDER if p not in ('Idle', 'Melee / TP', 'Weapon skill')
            ]
            # A set outside the four families (sets.midcast.Pet.Idle) keeps its old header instead of vanishing.
            group_order += [name for name in groups if name not in group_order]
        else:
            group_order = list(set_manager.PURPOSE_ORDER)

        for purpose in group_order:
            members = groups.get(purpose, [])
            fam_entry = MODE_FAMILY_BY_LABEL.get(purpose) if has_mode_families else None
            family = fam_entry[0] if (fam_entry and fam_entry[0] in mode_order) else ''
            if not members and not family:
                continue
            active_count = sum(
                1 for v in members
                if (self._custom_mode_meta.get(v.set_read.path) or {}).get('state') != 'removed'
            )
            group = QTreeWidgetItem([f'{purpose} ({active_count})'])
            group.setFont(0, bold)
            group.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)  # LC-39: keep highlight on keyboard nav
            group.setData(0, PATH_ROLE, '')
            if family:
                group.setData(0, FAMILY_ROLE, family)
            self.tree.addTopLevelItem(group)

            if family:
                group.setFirstColumnSpanned(True)
                group.setForeground(0, QColor(Qt.transparent))   # keep group.text(0) for tests/a11y; row widget paints it
                header_row = QWidget()
                header_row.setStyleSheet('background: transparent;')
                hlay = QHBoxLayout(header_row)
                hlay.setContentsMargins(0, 1, 4, 1)
                hlay.setSpacing(6)
                header_lbl = QLabel(f'{purpose} ({active_count})')
                header_lbl.setFont(bold)
                theme.set_style(header_lbl, f'color: @TEXT@; background: transparent;')
                add_btn = widgets.button('+ Add mode', 'ghost', lambda _c=False, fam=family: self.open_add_custom_mode(fam))
                add_btn.setAccessibleName(f'Add {purpose} mode')
                add_btn.setEnabled(can_add_custom)
                add_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
                add_btn.setToolTip(
                    f'Add a custom {purpose} mode to Settings.lua' if can_add_custom else CUSTOM_MODES_UPDATE_MSG
                )
                theme.set_style(add_btn,
                    f'QPushButton {{ padding: 1px 7px; font-size: {theme.text_px(12, self._scale())}px; '
                    f'color: {"@ACCENT@" if can_add_custom else "@FAINT@"}; '
                    f'border: 1px solid @BORDER@; border-radius: 4px; background: @SURFACE_2@; }} '
                    f'QPushButton:hover:enabled {{ background: @CONTROL_HOVER_BG@; border-color: @ACCENT@; }} '
                    f'QPushButton:disabled {{ background: transparent; color: @FAINT@; }}'
                )
                hlay.addWidget(header_lbl, 1)
                hlay.addWidget(add_btn, 0, Qt.AlignRight | Qt.AlignVCenter)
                self.tree.setItemWidget(group, 0, header_row)
                self._family_add_buttons[family] = add_btn

            if family:
                ordered_members = sorted(
                    members,
                    key=lambda v: self._sort_key_for_group(v, family, fam_entry[1], mode_order),
                )
            else:
                ordered_members = sorted(members, key=lambda v: set_manager.list_order(v.set_read))

            for view in ordered_members:
                path = view.set_read.path
                meta = self._custom_mode_meta.get(path)
                is_empty_dest = path in self._empty_mode_destinations
                text = short_path(path) + (' (empty in file)' if view.set_read.empty_in_file else '')
                item = QTreeWidgetItem([text])
                item.setData(0, PATH_ROLE, path)
                when = set_manager.applies_when(view.set_read.keys)
                fit = set_manager.weapon_set_fit(view.set_read, game)
                badge = set_manager.weapon_set_badge(fit)
                if badge:
                    item.setText(0, f'{text}  ·  {badge}')
                extra_tips = [part for part in (when, fit and f'Weapon Set: {fit}.') if part]
                if meta and meta.get('state') == 'removed':
                    extra_tips.append('Not in any cycle. Saved gear is kept — click to inspect or Restore.')
                elif meta and meta.get('state') == 'custom':
                    extra_tips.append(f'Custom {meta["family"]} mode in Settings.lua (//gs c ps cycle {meta["family"]}).')
                if is_empty_dest:
                    base_short = self._empty_mode_base.get(path, 'base')
                    extra_tips.append(f'Empty slot — falls back to {base_short} until you add gear.')
                tip = _overlay_tooltip(path)
                if extra_tips:
                    tip = (tip + '\n' if tip else '') + '\n'.join(extra_tips)
                item.setData(0, TIP_ROLE, tip)
                item.setToolTip(0, tip)
                item.setData(0, Qt.AccessibleTextRole, path)
                group.addChild(item)
                self._items[path] = item

                if meta and meta.get('state') == 'removed':
                    item.setFirstColumnSpanned(True)
                    item.setText(0, f'{text}  ·  not in any cycle')
                    theme.set_item_color(item, 'WARNING', column=0)
                elif view.attention:
                    item.setText(1, f'⚠ {view.attention}')
                    theme.set_item_color(item, 'WARNING', column=1)
                    item.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
                    item.setToolTip(1, f'{view.attention} slots need attention')
                elif meta and meta.get('state') == 'custom':
                    item.setText(1, 'Custom')
                    theme.set_item_color(item, 'ACCENT', column=1)
                    item.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
                elif is_empty_dest:
                    theme.set_item_color(item, 'MUTED', column=0)
                    item.setText(1, 'empty')
                    theme.set_item_color(item, 'FAINT', column=1)
                    item.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)

                upgrades = sum(bool(rows) for rows in view.upgrades.values())
                if upgrades:
                    item.setText(2, f'↑ {upgrades}')
                    theme.set_item_color(item, 'GOLD', column=2)
                    item.setToolTip(2, f'{upgrades} slots have a higher tier owned')
                for alias in view.set_read.aliases:
                    alias_item = QTreeWidgetItem([f'↪ {short_path(alias)}'])
                    alias_item.setData(0, PATH_ROLE, path)
                    alias_item.setData(0, ALIAS_ROLE, alias)
                    alias_item.setToolTip(0, f'{alias} (same as {path})')
                    alias_item.setData(0, Qt.AccessibleTextRole, f'{alias}, same as {path}')
                    theme.set_item_color(alias_item, 'FAINT', column=0)
                    group.addChild(alias_item)
            group.setExpanded(True)
        self.tree.blockSignals(False)
        self._mark_tree()
        self._filter_tree(self.toolbar.search.text())

    def _filter_tree(self, text: str) -> None:
        needle = (text or '').strip().casefold()
        any_visible = False
        for i in range(self.tree.topLevelItemCount()):
            group = self.tree.topLevelItem(i)
            visible = 0
            for j in range(group.childCount()):
                item = group.child(j)
                path = item.data(0, PATH_ROLE)
                view = self.view_by_path.get(path)
                alias = item.data(0, ALIAS_ROLE) or ''
                haystack = [path, alias] + (view.set_read.aliases if view else []) + [
                    piece.name for piece in (view.set_read.pieces.values() if view else [])]
                match = not needle or any(needle in str(h).casefold() for h in haystack)
                item.setHidden(not match)
                visible += match
            keep_empty_family = not needle and bool(group.data(0, FAMILY_ROLE))
            group.setHidden(visible == 0 and not keep_empty_family)
            if needle and visible:
                group.setExpanded(True)
            any_visible = any_visible or visible > 0 or keep_empty_family
        empty = bool(needle) and not any_visible
        self.no_match_label.setText(f'No set or item matches "{text.strip()}"')
        self.no_match.setVisible(empty)
        self.tree.setVisible(not empty)

    def _tree_selected(self, item, _previous=None) -> None:
        if item is None:
            return
        path = item.data(0, PATH_ROLE)
        if not path:
            return
        if item.data(0, ALIAS_ROLE):  # an alias row selects its canonical set
            canonical = self._items.get(path)
            if canonical is not None:
                self.tree.setCurrentItem(canonical)
                return
        self._show_set(path)

    def _select_path(self, path: str) -> None:
        item = self._items.get(path) if hasattr(self, '_items') else None
        if item is not None:
            self.tree.blockSignals(True)
            self.tree.setCurrentItem(item)
            self.tree.blockSignals(False)
            self.tree.scrollToItem(item)
        self._show_set(path)

    # --- centre -----------------------------------------------------------
    def _show_set(self, path: str) -> None:
        view = self.view_by_path.get(path)
        changed_set = path != self.current_path
        self.current_path = path
        self._show_discard()
        self.analyzer
        self._show_tally(path)
        self._update_footer()
        if view is None:
            self._base_cells = (path, {})
            self.grid.set_cells({})
            self.path_label.clear()
            self.set_caption.clear()
            self.mode_state_pill.hide()
            self.remove_mode_btn.hide()
            self.restore_mode_btn.hide()
            self.mode_banner.hide()
            if self.is_missing(path):
                self._set_verdict(f"{short_path(path)} isn't in your Lua now · {self.staged_in(path)} staged",
                                  '@WARNING@')
                self.set_caption.setText('Its staged swaps come back if a later read has the set again. '
                                         "They can't be copied while it's missing.")
            else:
                self._set_verdict('', '@TEXT@')
            return
        meta = self._custom_mode_meta.get(path)
        is_empty_dest = path in self._empty_mode_destinations
        base_short = self._empty_mode_base.get(path, 'base')
        set_read = view.set_read
        cells = {slot: cell_for(slot, status) for slot, status in view.statuses.items()}
        for slot in EquipGrid.SLOT_ORDER:
            if slot not in cells:
                cells[slot] = CellData(slot, origin='Not set', tooltip=ORIGIN_HELP['Not'])
            if is_empty_dest and cells[slot].state == 'not_set':
                cells[slot].origin = f'Falls back to {base_short}'
                cells[slot].tooltip = f'No piece saved here yet. GearSwap falls back to {base_short}.'
                cells[slot].accessible_name = describe(cells[slot])
        for slot in set_read.omitted:   # framework reads only (R18): an explicit omit
            cells[slot].origin, cells[slot].tooltip = 'Left empty', ORIGIN_HELP['Left']
            cells[slot].accessible_name = describe(cells[slot])
        for slot, rows in view.upgrades.items():
            if rows:
                cells[slot].badge = '↑'
                cells[slot].accessible_name = describe(cells[slot])
        previous = self._previous_cells.get(path)
        if previous is not None:
            for slot, cell in cells.items():
                old = previous.get(slot)
                cell.changed = old is not None and old != (cell.name, cell.state, cell.caption)
        self._previous_cells[path] = {slot: (c.name, c.state, c.caption) for slot, c in cells.items()}
        self._base_cells = (path, cells)
        self._draw_cells()

        if self._snapshot_state == 'absent':
            self._set_verdict('No inventory snapshot', '@FAINT@')
        elif set_read.empty_in_file:
            self._set_verdict('No pieces in the file', '@FAINT@')
        elif view.attention:
            self._set_verdict(f'⚠ {view.attention} need attention', '@WARNING@')
        elif not view.filled:   # nothing to own yet: a starter set (LC-13, I-15)
            self._set_verdict('No gear in this set yet', '@FAINT@')
        else:
            self._set_verdict('✓ All pieces owned', '@GOLD@')
        self.verdict.setAccessibleDescription(self.verdict.text())
        aliases = ', '.join(short_path(a) for a in set_read.aliases)
        self.path_label.setText(short_path(set_read.path) + (f' · also called {aliases}' if aliases else ''))
        caption = [view.purpose, os.path.basename(self.read.path), f'{view.filled}/16 set']
        upgrades = sum(bool(rows) for rows in view.upgrades.values())
        if upgrades:
            caption.append(f'{upgrades} upgrade' + ('s' if upgrades != 1 else ''))
        if set_read.empty_in_file:
            caption.append('No pieces in the file. This job may pick gear at runtime.')
        self.set_caption.setText(' · '.join(caption))

        # Custom mode header pills, Remove / Restore actions, and safe-fallback / removed banner
        if meta and meta.get('state') == 'custom':
            self.mode_state_pill.setText('Custom mode')
            widgets.set_tone(self.mode_state_pill, 'accent')
            self.mode_state_pill.show()
            self.remove_mode_btn.show()
            self.restore_mode_btn.hide()
        elif meta and meta.get('state') == 'removed':
            fam_label = MODE_FAMILY_BY_NAME.get(meta['family'], (meta['family'],))[0]
            self.mode_state_pill.setText('Not in any cycle')
            widgets.set_tone(self.mode_state_pill, 'warning')
            self.mode_state_pill.show()
            self.remove_mode_btn.hide()
            self.restore_mode_btn.setText(f'Restore to {fam_label} cycle')
            self.restore_mode_btn.show()
        else:
            self.mode_state_pill.hide()
            self.remove_mode_btn.hide()
            self.restore_mode_btn.hide()

        if meta and meta.get('state') == 'removed':
            fam_label = MODE_FAMILY_BY_NAME.get(meta['family'], (meta['family'],))[0]
            if view.filled:
                msg = (f'⚠ Not in any cycle. Your saved gear below ({view.filled}/16 pieces) is still intact in '
                       f'Sets/{self.read.job}.lua, but cycling {fam_label} in game skips {meta["value"]} until you restore it.')
            else:
                msg = (f'⚠ Not in any cycle. Cycling {fam_label} in game skips {meta["value"]} until you restore it.')
            self.mode_banner_label.setText(msg)
            theme.set_style(self.mode_banner_label, f'color: @WARNING@; background: transparent;')
            theme.set_style(self.mode_banner,
                'QFrame#CustomModeBanner { background: @WARNING:0.10@; '
                'border: 1px solid @WARNING:0.35@; border-radius: 6px; }'
            )
            self.mode_banner.show()
        elif is_empty_dest:
            self.mode_banner_label.setText(
                f'Empty set — safe fallback active. Click any slot below to equip owned gear from your inventory, '
                f'or use Fill from Guides. Until you save pieces here, GearSwap falls back to your base {base_short} set.'
            )
            theme.set_style(self.mode_banner_label, f'color: @TEXT@; background: transparent;')
            theme.set_style(self.mode_banner,
                'QFrame#CustomModeBanner { background: @ACCENT:0.08@; '
                'border: 1px solid @ACCENT:0.28@; border-radius: 6px; }'
            )
            self.mode_banner.show()
        else:
            self.mode_banner.hide()

        attention = [(slot, status) for slot, status in view.statuses.items() if status.kind in set_manager.ATTENTION]
        if attention:
            self.attention_title.setText(f'Needs Attention · {len(attention)}')
        else:
            self.attention_title.setText('Nothing in this set needs attention.')
        # Inside the tab the title says either way; before the tabs exist an empty set shows nothing.
        self.attention_title.setVisible(bool(attention) or self.equipment_tabs is not None)
        for row, entry in zip(self.attention_rows, attention[:4] + [None] * 4):
            if entry is None:
                row.hide()
                continue
            slot, status = entry
            row.slot = slot
            row.setText(attention_sentence(slot, status, self.read.character))
            row.show()
        self.more_label.setText(f'+{len(attention) - 4} more')
        self.more_label.setVisible(len(attention) > 4)

        slot = self.current_slot if not changed_set and self.current_slot else ''
        if slot:
            self.grid.select(slot)
            self._show_slot(slot)
        else:
            self.grid.select('')
            self._clear_panel()

    def _attention_clicked(self, row) -> None:
        slot = getattr(row, 'slot', '')
        if slot:
            self.grid.select(slot)
            self._cell_clicked(slot)

    # --- panel ------------------------------------------------------------
    def _cell_clicked(self, slot: str) -> None:
        self.current_slot = slot
        self.analyzer.selected_slot = slot
        self._show_slot(slot)
        if not self._wide:
            self._open_panel()

    def _item_for_slot(self, slot):
        view = self.view_by_path.get(self.current_path)
        piece = view.set_read.pieces.get(slot) if view else None
        if not piece or piece.empty or not piece.name:
            return None
        game = set_manager.GameData.load(self._windower())
        ids, _problem = set_manager.resolve(piece, game, self.read.job)
        item = game.items[ids[0]] if len(ids) == 1 else None
        return {'name': item.en if item else piece.name, 'item_id': item.id if item else None}

    def _grid_context_menu(self, slot, global_pos):
        if self.read is None or self._busy or (self._windower(), *self._context()) != self._read_key:
            return
        row = self._item_for_slot(slot)
        self.grid.select(slot)
        if slot != self.current_slot:
            self.current_slot = slot
            self._show_slot(slot)
        if row:
            menu = QMenu(self)
            menu.addAction('Item details (Alt+I)', lambda: self.analyzer.show_item(slot, self.grid))
            add_open_actions(menu, self.ctx, row)
            menu.exec(global_pos)
            menu.deleteLater()

    def _clear_panel(self) -> None:
        self._reset_copy()
        self.item_links_btn.hide()
        self.item_links_btn.menu().clear()
        self.replacements.hide()
        self.guide_back_btn.hide()
        self.remove_piece_btn.hide()
        self.current_slot = ''
        for widget in (self.panel_slot, self.panel_name, self.panel_info, self.panel_note):
            widget.clear()
            widget.hide()
        self.source_help.clear()
        self.source_help.hide()
        self.panel_actions_wrap.hide()
        self.panel_tabs.hide()
        self.panel_placeholder.show()
        if self._wide is False and self.panel.isVisible():
            self.panel.hide()

    def _show_slot(self, slot: str) -> None:
        self._reset_copy()
        self.guide_back_btn.setVisible((self.current_path, slot) == self._guide_place)
        view = self.view_by_path.get(self.current_path)
        if view is None:
            return
        if (self.current_path, slot) != getattr(self, '_planning_place', None):
            self.planning = False   # Planning mode belongs to one slot; another slot opens on owned gear
        self._planning_place = (self.current_path, slot)
        status = view.statuses[slot]
        piece = status.piece
        self.panel_placeholder.hide()
        self.panel_actions_wrap.show()
        self.panel_tabs.show()
        self.panel_slot.setText(SLOT_LABELS[slot])
        self.panel_slot.show()
        if status.kind == 'not_set':
            self.panel_name.setText('Not specified in this set')
        elif status.kind == 'empty':
            self.panel_name.setText('Unequip (set to empty)')
        else:
            word = {'owned': 'owned', 'unreachable': 'stored', 'missing': 'missing', 'other_character': 'other character',
                    'unknown': 'not in game data', 'no_snapshot': 'no snapshot'}[status.kind]
            self.panel_name.setText(f'{piece.name} · {word}')
        self.panel_name.show()
        info = []
        if piece and piece.augments:
            info.append('Augments:')
            info.extend(f'  {aug}' for aug in piece.augments)
        if piece and piece.bag:
            info.append(f'Must be in {piece.bag} (bag="{piece.bag}")')
        if piece and piece.priority is not None:
            info.append(f'Priority {piece.priority}')
        if status.kind == 'owned':
            info.append(f'In {status.bag}')
        elif status.kind == 'unreachable':
            info.append(f'Stored {"on a storage slip" if status.detail == "on a slip" else "in " + status.bag}: '
                        "GearSwap can't equip it from there")
        elif status.detail and status.kind not in ('empty', 'not_set'):
            info.append(f'Status: {status.detail}')
        if piece and piece.inherited_from:
            info.append(f'Comes from {piece.inherited_from} through set_combine.')
            if piece.origin_path and piece.origin_path != piece.inherited_from:
                info.append(f'Defined in {piece.origin_path}. Change it there.')
        if piece and piece.shared_count > 1:
            info.append(f'Defined once and reused in {piece.shared_count} slots.')
        if piece:
            info.append(f'Written as {piece.original_key}= in your Lua.')
        elif status.kind == 'not_set':
            # I-37: say why a Preview here changes no line yet (e.g. a grip into a set with no sub=).
            where = 'adds this slot to the profile' if self.read.framework is not None else f'adds a {slot}= line'
            info.append(f"{short_path(self.current_path)} doesn't set {SLOT_LABELS[slot]} yet. Swap in {where}.")
        self.panel_info.setText('\n'.join(info))
        self.panel_info.setVisible(bool(info))
        self.panel_note.setText(f'Requirements unverified: {status.note}' if status.note else '')
        self.panel_note.setVisible(bool(status.note))
        self._set_item_links(self.item_links_btn, self._item_for_slot(slot))
        self._update_remove_piece(slot)
        self._fill_replacements(view, slot)
        self._select_staged(slot)

    # --- I27: Remove from set ------------------------------------------------------
    def _remove_choices(self, slot: str) -> list:
        if not slot or self.read is None or self.read.framework is None or self.is_missing(self.current_path):
            return []
        return framework_edit.clear_choices(self.read, self.current_path, slot)

    def _update_remove_piece(self, slot: str) -> None:
        choices = self._remove_choices(slot)
        self.remove_piece_btn.setVisible(bool(choices))
        self.remove_piece_btn.setEnabled(bool(choices) and not self._busy)

    def _remove_from_set(self) -> None:
        slot, path = self.current_slot, self.current_path
        if self.read is None or self._busy or (self._windower(), *self._context()) != self._read_key:
            return
        choices = self._remove_choices(slot)
        if not choices:
            return
        label = SLOT_LABELS.get(slot, slot)
        box = QMessageBox(self)
        box.setWindowTitle('Remove from set')
        box.setText(f'{short_path(path)} · {label}\n\nWhat should this set do with this slot?')
        box.setInformativeText('\n\n'.join(f'{REMOVE_CHOICES[k][0]}: {REMOVE_CHOICES[k][1]}' for k in choices))
        buttons = {box.addButton(REMOVE_CHOICES[k][0], QMessageBox.AcceptRole): k for k in choices}
        box.addButton(QMessageBox.Cancel)
        theme.fit_buttons(box)
        box.exec()
        kind = buttons.get(box.clickedButton())
        if kind is None or not self._settle_journal():
            return
        server, _updated, _rows = self._inventory_now()
        game = set_manager.GameData.load(self._windower())
        plan = framework_edit.plan_slot_clear(self.read, path, slot, kind, install_dir=self.ctx.data_dir,
                                              windower_dir=self._windower(), server=server, game=game)
        if isinstance(plan, framework_edit.Refusal):
            self.info("Can't remove this piece", plan.reason)
            return
        lines = [f'{short_path(plan.target_path)} · {label}', '', 'What changes:']
        lines += [f'• {short_path(c.path)}{" (also " + ", ".join(short_path(a) for a in c.aliases) + ")" if c.aliases else ""}'
                  f' · {SLOT_LABELS.get(c.slot, c.slot)}: {c.before} → {c.after}' for c in plan.changes]
        def_id = self.read.framework.definition_by_path.get(path)
        left = [k for k, v in (plan.resolved_after or {}).items()
                if k[0] == self.read.job and k[1] == def_id and v[0] != 'omitted']
        if not left:
            lines += ['', f'{short_path(path)} has no gear left after this. Nexus treats an empty set as no set.']
        lines += ['', f'A backup of {plan.file} is kept in the profile\'s .backups folder. Then //gs reload in game.']
        if QMessageBox.question(self, f'Apply to {plan.file}?', '\n'.join(lines)) != QMessageBox.Yes:
            return
        try:
            framework_edit.commit(plan, self._journal_dir())
        except (framework_writer.WriterRefused, framework_writer.WriteFailed) as error:
            self.info("Couldn't remove this piece", str(error))
            return
        session = self.sessions.get(self._session_key(path))
        dropped = session is not None and slot in session.swaps
        if dropped:
            session.unstage(slot)
            self.sessions_changed()
        done = 'Left alone' if kind == 'leave' else 'Took off'
        self.action_status(f'{done}: {label} in {short_path(path)} ({plan.file}).'
                           + (' Its staged swap was dropped.' if dropped else '') + ' //gs reload in game to use it.')
        self.request(force=True)

    def _select_staged(self, slot: str) -> None:
        """I-28: opening a staged slot selects the staged copy, so its side-by-side and copy area show at once."""
        session = self.sessions.get(self._session_key(self.current_path)) if self.read is not None else None
        swap = session.swaps.get(slot) if session else None
        if swap is None or swap.pin is None or swap.lost:
            return
        for i in range(self.replacement_list.topLevelItemCount()):
            group = self.replacement_list.topLevelItem(i)
            for j in range(group.childCount()):
                entry = group.child(j)
                row = entry.data(0, Qt.UserRole) or {}
                if row.get('planned') or str(row.get('character', '')).casefold() != self.read.character.casefold():
                    continue
                observed = self._observed(row)
                if observed is not None and swap.pin.matches(observed):
                    self.replacement_list.setCurrentItem(entry)
                    return

    def _set_item_links(self, button, row):
        button.menu().clear()
        button.setVisible(bool(row and row.get('name')))
        if row and row.get('name'):
            add_open_actions(button.menu(), self.ctx, row)

    def _reset_copy(self):
        self._copy_plan = None
        self._copy_target = None
        self.copy_area.hide()
        self.copy_btn.setEnabled(False)
        self.copy_all_btn.setEnabled(False)
        self._update_open_file()
        self.snippet.clear()
        self.replacement_name.clear()
        self.replacement_name.hide()
        self.copy_warning.clear()
        self.copy_warning.hide()
        self._set_item_links(self.replacement_links_btn, None)
        self._update_swap_controls(None)

    def _fill_replacements(self, view, slot):
        self.replacements.setVisible(self._snapshot_state != 'absent')
        self.replacements.setEnabled(not self._busy and not self.reading.isVisible())
        self.replacement_filter.blockSignals(True)
        self.replacement_filter.clear()
        self.replacement_filter.blockSignals(False)
        self.replacement_list.clear()
        self.replacement_details.clear()
        if self._snapshot_state == 'absent':
            return
        self._show_planning_state()
        if self.planning:
            self.replacement_filter.show()
            self._fill_planned(slot, '')
            return
        game = set_manager.GameData.load(self._windower())
        job_id = game.job_ids.get(self.read.job)
        upgrades = view.upgrades.get(slot, [])
        upgrade_ids = {row['item_id'] for row in upgrades}
        groups = {name: [] for name in ('Higher tier owned', 'In your wardrobes', 'Stored', 'On other characters')}
        for character, rows in self.ctx.inventory_snapshot.items():
            if character.startswith('Imported: '):
                continue
            for raw in rows or []:
                item = game.items.get(raw.get('item_id'))
                if not item or not item_res.fits(item, slot) or (job_id is not None and not item_res.wearable(item, job_id)):
                    continue
                row = {**raw, 'name': item.en, 'character': character}
                own = character.casefold() == self.read.character.casefold()
                group = ('On other characters' if not own else 'Higher tier owned' if row['item_id'] in upgrade_ids else
                         'In your wardrobes' if set_manager.reachable(row.get('bag', '')) else 'Stored')
                groups[group].append(row)
        count = sum(len(rows) for rows in groups.values())
        self.replacement_filter.setVisible(count > 8)
        for name, rows in groups.items():
            if not rows:
                continue
            other = name == 'On other characters'
            group = QTreeWidgetItem([f'{name} ({len(rows)})' if other else name])
            group.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)   # selectable so the highlight shows (I-36)
            self.replacement_list.addTopLevelItem(group)
            group.setFirstColumnSpanned(True)
            group.setExpanded(not other)
            if name == 'Higher tier owned':
                theme.set_item_color(group, 'GOLD', column=0)
            ordered = sorted(rows, key=lambda r: (-set_manager._tier(r['name'])[1] if name == 'Higher tier owned' else 0,
                                                   not set_manager.reachable(r.get('bag', '')),
                                                   r['name'].casefold(), r.get('bag', '')))
            for row in ordered:
                augs = set_manager.split_augments(row.get('augments', ''))
                caption = row.get('bag', '')
                if other:
                    caption = row['character'] + ' · ' + caption
                entry = QTreeWidgetItem([row['name'] + ('  ↑' if name == 'Higher tier owned' else ''), caption])
                item_font = QFont(self.replacement_list.font())
                item_font.setWeight(QFont.DemiBold)
                entry.setFont(0, item_font)
                location_font = QFont(self.replacement_list.font())
                location_font.setPixelSize(theme.text_px(12, self._scale()))
                entry.setFont(1, location_font)
                theme.set_item_color(entry, 'MUTED', column=1)
                entry.setData(0, Qt.UserRole, row)
                source = self._analyzer.service.source if self._analyzer is not None else None
                descriptions = (source.descriptions if source is not None else getattr(game, 'descriptions', None)) or {}
                desc = item_text.readable(descriptions.get(row.get('item_id'))) or ''
                tooltip = '\n'.join([row['name'], caption, *augs])
                entry.setToolTip(0, tooltip)
                entry.setToolTip(1, tooltip)
                entry.setData(0, Qt.UserRole + 1, '\n'.join([tooltip, desc]).casefold())
                entry.setData(0, Qt.AccessibleTextRole, tooltip)
                group.addChild(entry)
        if not count:
            self.replacement_details.setText(f'No items recorded for {self.read.character}.' if self._snapshot_state == 'empty'
                                             else f"You don't own anything else for {SLOT_LABELS[slot]}.")
        self._mark_used()

    # --- Planning mode (D9, D13, D35) -------------------------------------------------------------------------
    PLANNED_LIMIT = 60

    def _show_planning_state(self) -> None:
        self.replacements_title.setText('Plan with any gear' if self.planning else 'Owned replacements')
        self.plan_btn.setText('Back to gear you own' if self.planning else "Plan with gear you don't own")
        self.replacement_filter.setPlaceholderText(
            f'Search all gear for {SLOT_LABELS.get(self.current_slot, "this slot")}…' if self.planning
            else 'Filter by name, stat, or bag…')
        self.replacement_list.setAccessibleName('Gear you could plan' if self.planning else 'Owned replacements')

    def _toggle_planning(self) -> None:
        self.planning = not self.planning
        view = self.view_by_path.get(self.current_path)
        if view is not None and self.current_slot and self.read is not None:
            self._reset_copy()
            self._fill_replacements(view, self.current_slot)
            self._update_swap_controls(None)

    def _fill_planned(self, slot: str, text: str) -> None:
        """Every item that fits the slot and job whose name holds `text`, as planned rows (not owned)."""
        self.replacement_list.clear()
        needle = text.strip().casefold()
        if len(needle) < 2:
            self.replacement_details.setText('Type part of a name to search all gear for this slot.')
            return
        game = set_manager.GameData.load(self._windower())
        job_id = game.job_ids.get(self.read.job)
        found = sorted((item.en, item_id) for item_id, item in game.items.items()
                       if needle in item.en.casefold() and item_res.fits(item, slot)
                       and (job_id is None or item_res.wearable(item, job_id)))
        self.replacement_details.setText(
            '' if found else f'Nothing named like "{text.strip()}" fits {SLOT_LABELS[slot]} on {self.read.job}.')
        if len(found) > self.PLANNED_LIMIT:
            self.replacement_details.setText(f'Showing {self.PLANNED_LIMIT} of {len(found)}. Type more to narrow it.')
        group = QTreeWidgetItem(["Planned (you don't own these)"])
        group.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
        if found:
            self.replacement_list.addTopLevelItem(group)
            group.setFirstColumnSpanned(True)
            group.setExpanded(True)
        for name, item_id in found[:self.PLANNED_LIMIT]:
            row = {'item_id': item_id, 'name': name, 'augments': '', 'bag': '', 'count': 0,
                   'character': self.read.character, 'planned': True}
            entry = QTreeWidgetItem([name, 'Not owned'])
            theme.set_item_color(entry, 'MUTED', column=1)
            entry.setData(0, Qt.UserRole, row)
            entry.setToolTip(0, f'{name}\nPlanned: you don\'t own this. Counts its listed stats, no augments.')
            group.addChild(entry)

    def _filter_replacements(self, text):
        if self.planning:
            self._reset_copy()
            self._fill_planned(self.current_slot, text)
            self._update_swap_controls(None)
            return
        self._reset_copy()
        self.replacement_list.setCurrentItem(None)
        self.replacement_details.clear()
        for i in range(self.replacement_list.topLevelItemCount()):
            group = self.replacement_list.topLevelItem(i)
            visible = 0
            for j in range(group.childCount()):
                entry = group.child(j)
                match = text.casefold() in (entry.data(0, Qt.UserRole + 1) or entry.toolTip(0).casefold())
                entry.setHidden(not match)
                visible += match
            group.setHidden(not visible)
            if text and visible:
                group.setExpanded(True)

    def _open_item_details(self) -> None:
        # LC-3: a popup already on screen is the one Alt+I keeps, not the slot with keyboard focus.
        if self._analyzer is not None and self._analyzer.card.pin_if_showing():
            return
        if self.replacement_list.hasFocus():
            entry = self.replacement_list.currentItem()
            row = entry.data(0, Qt.UserRole) if entry is not None else None
            if row:
                self.show_replacement_compare(row, entry, transient=False)
                return
        self.analyzer.show_item(self.grid.focused_slot(), self.grid)

    def _replacement_hover(self) -> None:
        if not hover_popups_enabled(self.ctx):
            return
        entry = self._rep_hover_entry
        row = entry.data(0, Qt.UserRole) if entry is not None else None
        if row:
            self.show_replacement_compare(row, entry, transient=True)

    def _replacement_context_menu(self, pos) -> None:
        entry = self.replacement_list.itemAt(pos)
        row = entry.data(0, Qt.UserRole) if entry is not None else None
        if not row:
            return
        self.replacement_list.setCurrentItem(entry)
        menu = QMenu(self)
        menu.addAction('Item details (Alt+I)', lambda: self.show_replacement_compare(row, entry, transient=False))
        add_open_actions(menu, self.ctx, row)
        menu.exec(self.replacement_list.viewport().mapToGlobal(pos))

    def show_replacement_compare(self, row: dict, entry=None, *, transient: bool = False) -> None:
        if not row or self.read is None or not self.current_slot:
            return
        analyzer = self.analyzer
        analyzer.activate()
        view = self.view_by_path.get(self.current_path)
        piece = view.set_read.pieces.get(self.current_slot) if view else None
        now_payload = analyzer.card_payload(self.current_slot)
        if now_payload is None:
            msg = 'Slot is unequipped in this set' if (piece is not None and piece.empty) else 'Nothing in this slot'
            now_payload = {'empty_slot': True, 'empty_message': msg}

        planned = bool(row.get('planned'))
        own = not planned and str(row.get('character', '')).casefold() == self.read.character.casefold()
        notes = []
        if planned:
            notes.append(('info', "Planned — you don't own this yet. Counts its listed stats without augments."))
        swap_payload = {
            'item_id': row.get('item_id'),
            'name': row.get('name', ''),
            'observed': row if own else None,
            'observations': [row] if own else [],
            'other_character': (row.get('character', ''), row.get('bag', '')) if (not planned and not own) else None,
            'snapshot_available': True,
            'notes': notes,
        }
        blocker = self._swap_blocker(row)
        vp = self.replacement_list.viewport()
        if entry is not None:
            rect = self.replacement_list.visualItemRect(entry).intersected(vp.rect())
            anchor = QRect(vp.mapToGlobal(rect.topLeft()), rect.size()) if not rect.isNull() else None
        else:
            anchor = QRect(self.panel.mapToGlobal(QPoint(0, 0)), self.panel.size())
        analyzer.card.present_compare(
            now_payload, swap_payload, self.replacement_list,
            transient=transient, anchor_rect=anchor, avoid_right=True,
            blocker=blocker, staged=False, planned=planned,
        )

    def _replacement_selected(self, entry, _previous=None):
        self._reset_copy()
        self.replacement_details.clear()
        if entry is None:
            return
        row = entry.data(0, Qt.UserRole)
        if not row:
            return
        self.replacement_name.setText(row['name'])
        self.replacement_name.show()
        self._set_item_links(self.replacement_links_btn, row)
        game = set_manager.GameData.load(self._windower())
        details = [part for part in [row.get('bag', ''), *set_manager.split_augments(row.get('augments', ''))] if part]
        note = set_manager._requirements_note([row['item_id']], game)
        if note:
            details.append('Requirements unverified: ' + note)
        if row.get('planned'):
            details.append("Planned: you don't own this. It counts its listed stats, no augments.")
        elif not set_manager.reachable(row.get('bag', '')):
            details.append(f'Move from {row.get("bag", "storage")} before use')
        own = row['character'].casefold() == self.read.character.casefold()
        if not own:
            details.append(f'On {row["character"]}; this copy is not available here.')
        self.replacement_details.setText('\n'.join(details))
        self._update_swap_controls(row)
        if not own or self._busy or not self.replacements.isEnabled():
            return
        view = self.view_by_path.get(self.current_path)
        piece = view.set_read.pieces.get(self.current_slot) if view else None
        if piece is None or piece.empty:
            return
        ids, problem = set_manager.resolve(piece, game, self.read.job)
        if problem not in ('', 'unknown') or (not problem and len(ids) != 1):
            self.replacement_details.setText(self.replacement_details.text() + '\nCurrent item is unresolved; no copy fix available.')
            return
        try:
            plan = (set_manager.slot_fix_plan(self.read, view.set_read, piece, row, game) if problem == 'unknown' else
                    set_manager.fix_plan(self.read, ids[0], set_manager.augment_key(piece.augments), row, game))
        except ValueError as error:
            self.replacement_details.setText(self.replacement_details.text() + '\n' + str(error))
            return
        target = next((t for t in plan.targets if self.current_path in t.affected_sets and
                       (t.slot == self.current_slot or t.key == ('table', piece.table_id))), None)
        if target is None:
            return
        if target.blocked_reason:
            self.replacement_details.setText(self.replacement_details.text() + '\n' + target.blocked_reason)
            return
        self._copy_plan, self._copy_target = plan, target
        shared = target.key[0] == 'table'
        override = problem == 'unknown' and bool(piece.inherited_from)
        file = os.path.basename(target.location.file) if target.location.verified else 'your Lua file'
        scope = (f'Add slot override in {short_path(target.path)} · affects {len(target.affected_sets)} sets' if override else
                 f'Replace shared table · affects {len(target.affected_sets)} sets' if shared else
                 f'Fix at root {short_path(target.path)} · fixes {len(target.affected_sets)} sets' if len(target.affected_sets) > 1 else
                 f'Replace 1 slot line in {file}')
        self.copy_scope.setText(scope)
        self.affected_btn.setText(f'Affected sets ({len(target.affected_sets)}) ▸')
        self.affected_btn.setVisible(len(target.affected_sets) > 1)
        self.affected_sets.setText('\n'.join(target.affected_sets))
        self.affected_sets.hide()
        if target.location.verified:
            location = f'{file}, line {target.location.line}'
        elif self.read.framework is not None:
            location = framework_location_text(self.read, target.path or self.current_path, self.current_slot)
        else:
            location = f'Location ambiguous · search for {target.path or piece.name}'
            for filename, line in target.location.candidates[:5]:
                location += f'\n{os.path.basename(filename)}:{line}'
        self.copy_location.setText(location)
        self.snippet.setPlainText(target.snippet)
        self.copy_btn.setText('Copy table' if shared else 'Copy slot line')
        self.copy_btn.setEnabled(True)
        self._update_open_file()
        count = len(plan.copyable_targets)
        self.copy_all_btn.setText(f'Copy {count} snippets')
        self.copy_all_btn.setVisible(count > 1)
        self.copy_all_btn.setEnabled(count > 1)
        self.copy_note.setText('This set is in your own Lua, so the app won’t change it. ' +
                               (f'Add this field to {target.path}’s table or set_combine override table. '
                                'Leave the shared root unchanged.' if override else
                                'Replace the whole table after the shared definition’s =.' if shared else
                                'Replace the entire current slot entry, including any multiline item table.'))
        blocked = len(plan.targets) - count
        if blocked:
            self.copy_note.setText(self.copy_note.text() + f' {blocked} other edit location(s) need a reachable copy.')
        rows = [r for character, inventory in self.ctx.inventory_snapshot.items()
                if character.casefold() == self.read.character.casefold() for r in inventory or []]
        single_shortages = set_manager.copy_shortages(self.read, [target], row, rows, game)
        bulk_shortages = set_manager.copy_shortages(self.read, plan.copyable_targets, row, rows, game)
        warnings = []
        if single_shortages:
            warnings.append('Copy warning: ' + '\n'.join(single_shortages))
        extra = [message for message in bulk_shortages if message not in single_shortages]
        if extra:
            warnings.append('Copy all warning: ' + '\n'.join(extra))
        self.copy_warning.setText('\n'.join(warnings))
        self.copy_warning.setVisible(bool(warnings))
        self.copy_area.show()

    # --- staging a swap from the slot panel (D8, D12, D22, D48) ---------------
    def _slot_swap(self):
        session = self.sessions.get(self._session_key(self.current_path))
        return session.swaps.get(self.current_slot) if session and self.current_slot else None

    def _inventory_now(self) -> tuple:
        """(server, snapshot time, this character's inventory rows) as the swap session needs them."""
        character = self.read.character
        updated = (self.ctx.settings.get('inventory_updated') or {}).get(character) or 0.0
        try:
            rows, _available = observations(self.ctx.inventory_snapshot, character, self.analyzer.service.bags)
        except ValueError:
            rows = ()
        return self.ctx.snapshot_server(character), updated, rows

    def _observed(self, row):
        """The candidate row in the shape the swap session pins (bag ID, normalized augments)."""
        try:
            rows, _available = observations({self.read.character: [row]}, self.read.character,
                                            self.analyzer.service.bags)
        except ValueError:
            return None
        return rows[0] if rows else None

    def _used_in(self, row) -> str:
        """The other slot of this set whose staged swap already holds this physical copy, or ''."""
        session = self.sessions.get(self._session_key(self.current_path))
        observed = self._observed(row) if session and session.swaps else None
        if observed is None or observed.get('count', 1) != 1:
            return ''
        return next((s.slot for s in session.swaps.values() if s.slot != self.current_slot and s.pin is not None
                     and not s.lost and s.pin.matches(observed)), '')

    def _mark_used(self) -> None:
        """D8: a copy another slot's swap holds stays in the list, greyed, as "Used in Ring 1"."""
        if self.read is None:
            return
        for i in range(self.replacement_list.topLevelItemCount()):
            group = self.replacement_list.topLevelItem(i)
            for j in range(group.childCount()):
                entry = group.child(j)
                row = entry.data(0, Qt.UserRole) or {}
                if row.get('planned'):
                    continue
                own = str(row.get('character', '')).casefold() == self.read.character.casefold()
                used = self._used_in(row) if own else ''
                caption = row.get('bag', '') if own else f"{row.get('character', '')} · {row.get('bag', '')}"
                entry.setText(1, f'Used in {SLOT_LABELS[used]}' if used else caption)
                theme.set_item_color(entry, 'MUTED' if used else 'TEXT', column=0)

    def _swap_blocker(self, row) -> str:
        """Why this candidate can't be swapped in, in the player's words; '' when it can."""
        if row.get('planned'):
            return ''   # D48: planned staging works even while the server is unknown
        if row['character'].casefold() != self.read.character.casefold():
            return f"On {row['character']}; this copy isn't available here."
        if not set_manager.reachable(row.get('bag', '')):
            return f"Move it from {row.get('bag') or 'storage'} to a wardrobe first."
        if self.ctx.snapshot_server(self.read.character) is None:
            return 'Refresh inventory in game: the app needs to know which server these copies are on.'
        used = self._used_in(row)
        if used:
            return f'Used in {SLOT_LABELS[used]}.'
        return ''

    def _describe(self, item_id, augments) -> str:
        source = self._analyzer.service.source if self._analyzer is not None else None
        lines = []
        if item_id is not None and source is not None:
            lines += (item_text.readable(source.descriptions.get(item_id)) or 'No description.').splitlines()
        elif item_id is not None:
            lines.append('Description shows once item data has loaded.')
        lines += [f'Augment: {a}' for a in set_manager.split_augments(augments or '')]
        return '\n'.join(lines)

    def _base_place(self):
        """(base set path, sets the change would reach) when the current slot is inherited, else None (D24)."""
        view = self.view_by_path.get(self.current_path) if self.read is not None else None
        piece = view.set_read.pieces.get(self.current_slot) if view and self.current_slot else None
        base = piece and (piece.origin_path or piece.inherited_from)
        root = self.view_by_path.get(base) if base else None
        if not base or root is None or self.current_slot not in root.set_read.pieces:
            return None
        return base, set_manager._slot_heirs(self.read, base, self.current_slot)

    def _show_base_target(self) -> None:
        place = self._base_place()
        self.base_target.setVisible(place is not None)
        if place is None:
            return
        base, reach = place
        others = len(reach) - 1
        self.base_target.blockSignals(True)
        self.base_target.setText(f"Change it in {short_path(base)} instead (also changes {others} "
                                 f"set{'' if others == 1 else 's'})")
        self.base_target.setToolTip('\n'.join(short_path(p) for p in reach))
        self.base_target.setChecked(
            self.swap_targets.get((self._session_key(self.current_path), self.current_slot)) == 'base')
        self.base_target.blockSignals(False)

    def _base_target_toggled(self, checked: bool) -> None:
        key = (self._session_key(self.current_path), self.current_slot)
        if checked:
            self.swap_targets[key] = 'base'
        else:
            self.swap_targets.pop(key, None)

    def _update_swap_controls(self, row) -> None:
        """Selecting a candidate only previews it (D12); the tally changes when "Swap in" is pressed."""
        self._show_base_target()
        swap = self._slot_swap() if self.read is not None else None
        self.staged_line.setText(f'Staged: {swap.name}' if swap else '')
        self.staged_line.setVisible(bool(swap))
        self.remove_swap_btn.setVisible(bool(swap))
        self.swap_btn.setText('Replace staged swap' if swap else 'Swap in')
        blocker = self._swap_blocker(row) if row else ''
        ready = bool(row) and not blocker and not self._busy and self.replacements.isEnabled()
        self.swap_btn.setVisible(bool(row))
        self.swap_btn.setEnabled(ready)
        self.swap_note.setText(blocker)
        self.swap_note.setVisible(bool(blocker))
        self.compare_box.setVisible(bool(row))
        if row:
            current = self._item_for_slot(self.current_slot)
            view = self.view_by_path.get(self.current_path)
            piece = view.set_read.pieces.get(self.current_slot) if view else None
            now = (f"{current['name']}\n" + self._describe(current['item_id'], piece.augments if piece else '')
                   if current else 'Nothing in this slot.')
            self.now_text.setText(now)
            self.swap_text.setText(f"{row['name']}\n" + self._describe(row.get('item_id'), row.get('augments', '')))

    def _sync_session(self, session) -> None:
        """Give a session the inventory snapshot it pins copies against, and its set as last read."""
        server, updated, rows = self._inventory_now()
        if not session.swaps or session.server is None:
            session.server, session.snapshot_time, session.inventory = server, updated, list(rows)
        else:
            session.revalidate(self.read.character, server, updated, rows)
        selection = self.analyzer.selections.get(self.current_path)
        if selection is not None and not session.swaps:
            session.baseline = selection

    def _stage_selected(self) -> None:
        entry = self.replacement_list.currentItem()
        row = entry.data(0, Qt.UserRole) if entry else None
        if (not row or self.read is None or self._busy or self._swap_blocker(row)
                or (self._windower(), *self._context()) != self._read_key):
            return
        session = self.session_for(self.current_path)
        self._sync_session(session)
        if row.get('planned'):
            session.stage(self.current_slot, row['item_id'], row['name'])   # no copy to pin (D9)
            self.sessions_changed()
            self.show_compare_swaps()
            self._update_swap_controls(row)
            self.status(f"Planned {row['name']} in {SLOT_LABELS[self.current_slot]}. Nothing is saved yet.")
            return
        observed = self._observed(row)
        try:
            if observed is None:
                raise SwapRefused("That copy couldn't be read from the inventory snapshot. Refresh inventory in game.")
            pin = CopyRef.from_row(observed, self.read.character, session.server, session.snapshot_time)
            session.stage(self.current_slot, row['item_id'], row['name'], pin)
        except SwapRefused as refused:
            self.swap_note.setText(str(refused))
            self.swap_note.show()
            return
        self.sessions_changed()
        self.show_compare_swaps()
        self._mark_used()
        self._update_swap_controls(row)
        self.status(f"Staged {row['name']} in {SLOT_LABELS[self.current_slot]}. Nothing is saved yet.")

    def _remove_current_swap(self) -> None:
        session = self.sessions.get(self._session_key(self.current_path))
        if session is None or self.current_slot not in session.swaps:
            return
        session.unstage(self.current_slot)
        self.sessions_changed()
        self._mark_used()
        entry = self.replacement_list.currentItem()
        self._update_swap_controls(entry.data(0, Qt.UserRole) if entry else None)

    def _refresh_sessions(self) -> None:
        """After every re-read or inventory change: re-find pinned copies and drop swaps now in the Lua (D38)."""
        mine = [(key[4], session) for key, session in self.sessions.items()
                if key[:4] == self._read_key and session.swaps and key[4] in self.view_by_path]
        if not mine or self._analyzer is None:
            return
        server, updated, rows = self._inventory_now()
        service, dropped = self._analyzer.service, 0
        for path, session in mine:
            if service.source is not None:
                selection = declared_selection(self.view_by_path[path].set_read, service.source, service.names,
                                               self.read.job, service.bags)
                dropped += len(session.rebaseline(selection, updated, rows))
            if service.source is None or server != session.server:
                session.revalidate(self.read.character, server, updated, rows)
        if dropped:
            self.status(f"{dropped} swap{'' if dropped == 1 else 's'} now in your Lua.")

    def _toggle_affected(self):
        self.affected_sets.setVisible(self.affected_sets.isHidden())

    def _copy_fix(self, all_targets=False):
        if (self._copy_target is None or self._busy or not self.replacements.isEnabled()
                or (self._windower(), *self._context()) != self._read_key):
            return
        QApplication.clipboard().setText(self._copy_plan.text() if all_targets else self._copy_target.snippet)
        targets = self._copy_plan.copyable_targets if all_targets else [self._copy_target]
        files = list(dict.fromkeys(os.path.basename(t.location.file) for t in targets if t.location.verified))
        destination = ', '.join(files) if all(t.location.verified for t in targets) else 'your Lua file (search the locations shown)'
        self.action_status(f'Copied: paste each snippet at its listed location in {destination}, then //gs reload' if all_targets else
                    f'Copied: paste into {destination}, then //gs reload')

    def _open_file_path(self):
        if self.read is None or (self._windower(), *self._context()) != self._read_key:
            return ''
        if self._copy_target and self._copy_target.location.verified:
            path = self._copy_target.location.file
        elif self.read.framework is not None:
            path = framework_location(self.read, self.current_path, self.current_slot)[0]
        else:
            path = self.read.path
        return path if path and os.path.isfile(path) else ''

    def _update_open_file(self):
        path = self._open_file_path()
        source = bool(self._copy_target and self._copy_target.location.verified)
        self.open_file_btn.setText('Open source file' if source else 'Open job file')
        self.open_file_btn.setToolTip(path or 'No readable job file for the current selection')
        self.open_file_btn.setEnabled(bool(path) and not self._busy and not self.reading.isVisible())
        # File associations cannot promise a jump to a line. Keep the search
        # instructions in the inspector so they remain available beside an editor.
        view = self.view_by_path.get(self.current_path)
        piece = view.set_read.pieces.get(self.current_slot) if view else None
        help_text = ''
        if piece is not None and self.read.framework is not None and not (
                self._copy_target and self._copy_target.location.verified):
            owner = piece.origin_path or piece.inherited_from or self.current_path
            sets_file, line, search = framework_location(self.read, owner, self.current_slot)
            name = os.path.basename(sets_file)
            if search:
                help_text = f'In {name}, press Ctrl+F and search for:\n{search}'
                help_text += f'\nThat is {short_path(owner)}; its {SLOT_LABELS.get(self.current_slot, self.current_slot)}'
                help_text += f' is on line {line}.' if line else ' is in its slots list.'
            else:
                help_text = f'{short_path(owner)} is not written in {name}.'
        elif piece is not None:
            target = self._copy_target
            shared = target and target.key[0] == 'table'
            search_path = ((target.path or piece.name) if target else
                           (piece.origin_path or piece.inherited_from or self.current_path))
            help_text = f'In your editor, press Ctrl+F and search for:\n{search_path}'
            if shared:
                help_text += '\nFind the shared item table definition.'
            else:
                help_text += f'\nThen find {piece.original_key}= '
                help_text += f'({piece.name}).' if piece.name else 'in that table.'
            if target and target.location.verified:
                help_text += f'\nSource: {os.path.basename(target.location.file)}, line {target.location.line}.'
            elif target:
                help_text += '\nLocation ambiguous: check the candidate locations below before pasting.'
        self.source_help.setText(help_text)
        self.source_help.setVisible(bool(help_text))

    def _open_file(self):
        path = self._open_file_path()
        if path and not self._busy:
            try:
                self.ctx.edit_file(path)  # never 'open': that can run the Lua (see AppContext.edit_file)
            except OSError as error:
                self.status(f'Couldn’t open file: {error}')

    # --- wide / narrow layout ---------------------------------------------
    def _save_splitter_sizes(self, *_args) -> None:
        sizes = self.split.sizes()
        if sizes:
            self.ctx.settings.set('sets_tree_width', sizes[0])
        if len(sizes) >= 3 and sizes[2] >= self._panel_width():
            self.ctx.settings.set('sets_panel_width', sizes[2])

    def _layout_mode(self) -> None:
        saved = self.ctx.settings.get('sets_tree_width')
        saved_panel = self.ctx.settings.get('sets_panel_width')
        tree_min, panel_min = self._tree_min(), self._panel_width()
        saved = int(saved) if isinstance(saved, (int, float)) and saved >= tree_min else 0
        panel_width = int(saved_panel) if isinstance(saved_panel, (int, float)) and saved_panel >= panel_min else panel_min
        tree_width = saved or tree_min
        wide = self.workspace.width() >= tree_width + self.grid.width() + panel_min + 48
        if wide != self._wide:
            self._wide = wide
            if wide:
                self.back_btn.hide()
                self.panel.setParent(None)
                self.split.addWidget(self.panel)
                self.split.setStretchFactor(2, 0)
                self.panel.show()
            else:
                self.panel.setParent(self.workspace)
                self.back_btn.show()
                self.panel.hide()
        if not wide:
            self._place_overlay()
        # Clamp saved right-panel width so the centre grid always keeps room.
        max_panel = max(panel_min, self.workspace.width() - tree_width - self.grid.width() - 48)
        panel_width = min(panel_width, max_panel) if wide else panel_min
        # Until the splitter is dragged (sets_tree_width), the tree takes the room the grid doesn't need.
        room = self.workspace.width() - self.grid.width() - 48 - (panel_width if wide else 0)
        width = saved or max(tree_min, min(round(320 * max(1.0, self._scale())), room))
        rest = max(100, self.workspace.width() - width - (panel_width if wide else 0))
        self.split.blockSignals(True)
        self.split.setSizes([width, rest] + ([panel_width] if wide else []))
        self.split.blockSignals(False)
        self._update_grid_compare_direction()

    def _place_overlay(self) -> None:
        """The narrow-window panel slides over the grid, not over the footer (D18: the footer stays usable)."""
        width = min(self._panel_width() + 40, self.workspace.width())
        height = self.workspace.height()
        if self.footer.isVisibleTo(self.workspace):
            top = self.footer.mapTo(self.workspace, QPoint(0, 0)).y()
            if 0 < top < height:
                height = top
        self.panel.setGeometry(self.workspace.width() - width, 0, width, height)

    def _open_panel(self) -> None:
        self._place_overlay()
        end = self.panel.pos()
        self.panel.move(end + QPoint(self.panel.width(), 0))
        self.panel.show()
        self.panel.raise_()
        self._panel_anim = QPropertyAnimation(self.panel, b'pos', self)
        self._panel_anim.setDuration(160)
        self._panel_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._panel_anim.setStartValue(self.panel.pos())
        self._panel_anim.setEndValue(end)
        self._panel_anim.start()

    # --- Guide entry (D25, D47) ------------------------------------------------
    def compare_from_guide(self, character: str, job: str, slot: str, item_id, name: str) -> bool:
        """"Compare in Sets" from Guides: pin Sets to the guide's character and job, ask which set, then show the
        piece in that slot as a Preview. False, with both pages unchanged, when there is no GearSwap file for that
        character and job or the player keeps staged swaps of another character."""
        windower_dir = self._windower()
        if not character:   # a guide with no character uses the Sets page's
            character = (self.character_combo.currentText() or self.ctx.settings.get('sets_character')
                         or self._live()[0] or '')
        found = bool(character and windower_dir and os.path.isdir(windower_dir)
                     and gearswap_files.find_job_file(windower_dir, character, job).path)
        if not found:
            QMessageBox.information(self, 'Compare in Sets',
                                    f'No GearSwap file for {character or "this character"} {job}.')
            return False
        previous = self._read_key[1] if self._read_key else ''
        if previous and character.casefold() != previous.casefold() and not self.confirm_discard():
            return False
        if not self._shown_once:
            self._shown_once = True
            self._fill_contexts()   # fills the pickers; the guide's pick below replaces their default
        if self.character_combo.findText(character) < 0:
            self.character_combo.addItem(character)
        self.character_combo.blockSignals(True)
        self.character_combo.setCurrentText(character)
        self.character_combo.blockSignals(False)
        self.ctx.settings.set('sets_character', character)
        self.pinned = True
        self._fill_jobs(prefer=job)
        self._update_follow()
        self._guide_entry = {'character': character, 'job': job, 'slot': slot, 'item_id': item_id, 'name': name}
        self.request()
        return True

    def _finish_guide_entry(self) -> None:
        entry, self._guide_entry = self._guide_entry, None
        if entry is None or self.read is None or entry['slot'] not in SLOT_LABELS:
            return
        paths = [view.set_read.path for view in self.views]
        path = self._pick_guide_set(paths, entry) if paths else ''
        if not path or path not in self.view_by_path:
            return
        self._select_path(path)
        self._guide_place = (path, entry['slot'])
        self.grid.select(entry['slot'])
        self._cell_clicked(entry['slot'])
        self._preview_guide_piece(entry)

    def _pick_guide_set(self, paths: list, entry: dict) -> str:
        """The set to try the guide's piece in; '' when cancelled."""
        current = paths.index(self.current_path) if self.current_path in paths else 0
        path, ok = QInputDialog.getItem(
            self, 'Compare in Sets',
            f"Which {entry['job']} set should {entry['name']} go in? It goes in {SLOT_LABELS[entry['slot']]}.",
            paths, current, False)
        return path if ok else ''

    def _preview_guide_piece(self, entry: dict) -> None:
        """Select the guide's piece as a Preview (D12): owned copies first, else Planning mode. Nothing is staged."""
        def find():
            for i in range(self.replacement_list.topLevelItemCount()):
                group = self.replacement_list.topLevelItem(i)
                for j in range(group.childCount()):
                    item = group.child(j)
                    row = item.data(0, Qt.UserRole)
                    if row and row.get('item_id') == entry['item_id'] and not item.isHidden():
                        return item
            return None

        if self.replacements.isHidden():
            return   # no inventory snapshot: the slot panel already says so
        item = find()
        if item is None:
            if not self.planning:
                self._toggle_planning()
            self.replacement_filter.setText(entry['name'])
            item = find()
        if item is None:
            self.status(f"{entry['name']} doesn't fit {SLOT_LABELS[entry['slot']]} on {entry['job']} in the game data.")
            return
        self.replacement_list.setCurrentItem(item)
        self.replacement_list.scrollToItem(item)

    def _back_to_guides(self) -> None:
        show = getattr(self.window(), 'show_page', None)
        if show:
            show('guides')

    def _focus_candidates(self, _slot: str) -> None:
        """Enter on a slot card: Up/Down then move through its candidates (D19)."""
        if self.replacement_list.isVisibleTo(self.panel) and self.replacement_list.isEnabled():
            self.replacement_list.setFocus(Qt.ShortcutFocusReason)

    def _close_panel(self) -> None:
        """Esc: close the slot panel (or leave it, when docked) and go back to the grid. Staged swaps stay."""
        if self._wide is False and self.panel.isVisible():
            self.panel.hide()
            self.grid.setFocus(Qt.ShortcutFocusReason)
        elif self._wide and QApplication.focusWidget() and self.panel.isAncestorOf(QApplication.focusWidget()):
            self.grid.setFocus(Qt.ShortcutFocusReason)
