"""Interactive Logitech G13 Controls Editor, live-state view, and Apply Now page."""
import json
import os
import time

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QPushButton, QScrollArea, QSizePolicy, QSplitter, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from ...core import controls_edit, framework_read, framework_writer, g13_actions
from ...core.framework_edit import Refusal
from ...core.framework_writer import WriteFailed, WriterRefused
from ...core.jobs import ALL_FFXI_JOBS
from .. import theme, widgets
from .base import Page

_ALL_JOBS = [j for j in ALL_FFXI_JOBS if j != 'All']
_TARGET_OPTIONS = [
    ('', 'Auto (default)'),
    ('<me>', '<me> (Self)'),
    ('<t>', '<t> (Target)'),
    ('<bt>', '<bt> (Battle Target)'),
    ('<st>', '<st> (Sub-target)'),
    ('<stpc>', '<stpc> (Sub-target PC)'),
    ('<stnpc>', '<stnpc> (Sub-target NPC)'),
    ('<stpt>', '<stpt> (Sub-target Party)'),
    ('<stal>', '<stal> (Sub-target Alliance)'),
]
_G13_ROWS = (
    (1, 2, 3, 4, 5, 6, 7),
    (8, 9, 10, 11, 12, 13, 14),
    (None, 15, 16, 17, 18, 19, None),
    (None, None, 20, 21, 22, None, None),
)

_PAGE_QSS = f"""
#G13Lcd {{
    background: #08121E;
    border: 1px solid #1E3A5F;
    border-radius: 8px;
}}
#G13LcdText {{
    font-family: Consolas, "Cascadia Mono", monospace;
    font-size: 12px;
    color: #7DD3FC;
}}
#G13Chassis {{
    background: #0E1528;
    border: 1px solid {theme.BORDER};
    border-radius: 10px;
}}
#G13Thumb {{
    background: rgba(18, 26, 46, 0.55);
    border: 1px dashed {theme.BORDER};
    border-radius: 8px;
}}
#G13ThumbChip {{
    background: {theme.SURFACE};
    border: 1px dashed {theme.BORDER};
    border-radius: 6px;
    padding: 4px 10px;
    color: {theme.FAINT};
    font-size: 12px;
}}
QPushButton#G13Key {{
    background: {theme.SURFACE_2};
    border: 1px solid {theme.BORDER};
    border-radius: 8px;
    padding: 0px;
    text-align: left;
}}
QPushButton#G13Key:hover {{
    background: #1E2A47;
    border-color: #38496E;
}}
QPushButton#G13Key[selected="true"] {{
    border: 2px solid {theme.ACCENT};
    background: rgba(34, 211, 238, 0.10);
}}
QPushButton#G13Key[selected="false"]:focus {{
    border: 1px dotted {theme.ACCENT};
}}
QPushButton#G13Key[staged="true"][selected="false"] {{
    border: 1px solid {theme.GOLD};
}}
QPushButton#G13Key[unavailable="true"][selected="false"] {{
    border: 1px solid {theme.WARNING};
}}
QPushButton#G13Key[removed="true"] {{
    border-style: dashed;
    background: #10172A;
}}
QLabel#G13KeyNum {{
    font-size: 12px;
    font-weight: 600;
    color: {theme.MUTED};
    background: transparent;
}}
QLabel#G13KeyBadge {{
    font-size: 12px;
    font-weight: 700;
    background: transparent;
}}
QLabel#G13KeyBadge[badgeTone="gold"] {{ color: {theme.GOLD}; }}
QLabel#G13KeyBadge[badgeTone="warning"] {{ color: {theme.WARNING}; }}
QLabel#G13KeyBadge[badgeTone="accent"] {{ color: {theme.ACCENT}; }}
QLabel#G13KeyAction {{
    font-size: 12px;
    font-weight: 600;
    color: {theme.TEXT};
    background: transparent;
}}
QLabel#G13KeyAction[empty="true"] {{
    color: {theme.FAINT};
    font-weight: 400;
}}
QLabel#G13KeyOrigin {{
    font-size: 12px;
    color: {theme.MUTED};
    background: transparent;
}}
QLabel#G13KeyOrigin[originTone="subjob"] {{ color: #93C5FD; }}
QLabel#G13KeyOrigin[originTone="shared"] {{ color: {theme.FAINT}; }}
QLabel#G13KeyOrigin[originTone="warning"] {{ color: {theme.WARNING}; }}
QLabel#G13KeyOrigin[originTone="danger"] {{ color: {theme.DANGER}; }}
QFrame#G13WarnBanner {{
    background: rgba(245, 158, 11, 0.10);
    border: 1px solid rgba(245, 158, 11, 0.45);
    border-radius: 8px;
}}
QFrame#G13InfoBanner {{
    background: rgba(34, 211, 238, 0.08);
    border: 1px solid rgba(34, 211, 238, 0.30);
    border-radius: 8px;
}}
QTreeWidget#G13Tree {{
    background: {theme.BG};
    border: 1px solid {theme.BORDER};
    border-radius: 8px;
    font-size: 13px;
}}
QTreeWidget#G13Tree::item {{
    padding: 3px 6px;
    min-height: 21px;
}}
QTreeWidget#G13Tree::item:hover {{
    background: {theme.SURFACE_2};
}}
QTreeWidget#G13Tree::item:selected {{
    background: rgba(34, 211, 238, 0.14);
    color: {theme.TEXT};
}}
QFrame#G13ActionDetail {{
    background: {theme.BG};
    border: 1px solid {theme.BORDER};
    border-radius: 6px;
}}
"""


def _repolish(widget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def _inline_pair(*items: QWidget, spacing: int = 6) -> QWidget:
    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(spacing)
    for item in items:
        lay.addWidget(item)
    return box


class _ActionTree(QTreeWidget):
    """QTreeWidget with a compact sizeHint so the inspector fits cleanly without unwanted scrolling."""

    def sizeHint(self) -> QSize:
        return QSize(180, 120)


class GKeyButton(QPushButton):
    """Single physical Logitech G13 keycap (G1..G22) with top G#/badge, center action, and bottom origin."""

    def __init__(self, key_number: int, row_index: int, col_index: int, parent=None):
        super().__init__(parent)
        self.key_number = key_number
        self.row_index = row_index
        self.col_index = col_index
        self.setObjectName('G13Key')
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(48, 66)
        self.setMaximumHeight(82)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setProperty('selected', 'false')
        self.setProperty('staged', 'false')
        self.setProperty('unavailable', 'false')
        self.setProperty('removed', 'false')

        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(2)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(2)
        self.num_label = QLabel(f'G{key_number}')
        self.num_label.setObjectName('G13KeyNum')
        self.badge_label = QLabel('')
        self.badge_label.setObjectName('G13KeyBadge')
        self.badge_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        top.addWidget(self.num_label)
        top.addStretch(1)
        top.addWidget(self.badge_label)

        self.action_label = QLabel('—')
        self.action_label.setObjectName('G13KeyAction')
        self.action_label.setWordWrap(True)
        self.action_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.action_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.origin_label = QLabel('Empty')
        self.origin_label.setObjectName('G13KeyOrigin')
        self.origin_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

        for lbl in (self.num_label, self.badge_label, self.action_label, self.origin_label):
            lbl.setAttribute(Qt.WA_TransparentForMouseEvents)

        lay.addLayout(top)
        lay.addWidget(self.action_label, 1)
        lay.addWidget(self.origin_label)

    def set_display(
        self,
        *,
        text: str,
        origin_text: str,
        origin_tone: str = '',
        selected: bool = False,
        staged: bool = False,
        unavailable: bool = False,
        removed: bool = False,
        badge: str = '',
        badge_tone: str = '',
        empty: bool = False,
    ) -> None:
        self.action_label.setText(text)
        self.action_label.setProperty('empty', 'true' if empty else 'false')
        self.origin_label.setText(origin_text)
        self.origin_label.setProperty('originTone', origin_tone)
        self.badge_label.setText(badge)
        self.badge_label.setProperty('badgeTone', badge_tone)
        self.setProperty('selected', 'true' if selected else 'false')
        self.setProperty('staged', 'true' if staged else 'false')
        self.setProperty('unavailable', 'true' if unavailable else 'false')
        self.setProperty('removed', 'true' if removed else 'false')
        for w in (self, self.action_label, self.origin_label, self.badge_label):
            _repolish(w)


class _LegacyLayerProxy:
    """Compatibility facade exposing the v1 `layer` bank selector API."""

    def __init__(self, page: 'G13Page') -> None:
        self._page = page

    def currentText(self) -> str:
        return 'Follow last G-key' if self._page.follow_live_check.isChecked() else self._page._bank

    def setCurrentText(self, text: str) -> None:
        token = str(text or '').strip()
        if token in controls_edit.PAGES:
            self._page.follow_live_check.setChecked(False)
            self._page.select_bank(token)
        elif token == 'Follow last G-key':
            self._page.follow_live_check.setChecked(True)
            self._page._poll_live_state()


class G13Page(Page):
    title = 'G13 controls'
    key = 'g13'

    def __init__(self, ctx, *, reader=None, poll_interval_ms: int = 1000):
        super().__init__(ctx)
        self._reader = reader or framework_read.read
        self._profiles: list[controls_edit.ProfileInfo] = []
        self._active_profile: controls_edit.ProfileInfo | None = None
        self._committed_controls: dict = {'shared': {}, 'jobs': {}}
        self._staged_edits: dict[tuple[str, str, str, str, int], controls_edit.KeyEdit] = {}
        self._supported_addon_ops: set[str] = set()
        self._bank = 'M1'
        self._selected_key: int | None = 1
        self._manual_job_pick = False
        self._syncing_combos = False
        self._tree_categories: list[g13_actions.ActionCategory] = []
        self._pending_apply: dict | None = None
        self._request_counter = 0
        self._last_saved_revision = ''
        self._last_commit_backup = ''
        self._load_error = ''

        self.setStyleSheet(_PAGE_QSS)
        self._build_ui()
        self.layer = _LegacyLayerProxy(self)
        self._wire_signals()

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(poll_interval_ms)
        self._poll_timer.timeout.connect(self._poll_live_state)
        self._poll_timer.start()

        self._apply_retry_timer = QTimer(self)
        self._apply_retry_timer.setInterval(2000)
        self._apply_retry_timer.timeout.connect(self._retry_apply_now)

        self.refresh()

    @property
    def labels(self) -> list[QLabel]:
        """Expose G1..G22 action labels in 0-based order for legacy callers/tests."""
        return [self.key_buttons[k].action_label for k in range(1, 23)]

    @property
    def state_label(self) -> QLabel:
        """Expose the LCD readout label as `state_label` for legacy callers/tests."""
        return self.lcd_text

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self.profile_combo = QComboBox()
        self.profile_combo.setMinimumWidth(160)
        self.profile_combo.setMaximumWidth(260)
        self.profile_combo.setMinimumHeight(30)
        self.enable_controls_btn = widgets.button('Create Controls.lua', on_click=self._create_controls_file)
        self.enable_controls_btn.hide()

        self.main_job_combo = QComboBox()
        self.main_job_combo.setMinimumHeight(30)
        self.main_job_combo.addItems(_ALL_JOBS)
        initial_main = (getattr(self.ctx, 'job', '') or 'RUN').upper()
        self.main_job_combo.setCurrentText(initial_main if initial_main in _ALL_JOBS else 'RUN')

        self.sub_job_combo = QComboBox()
        self.sub_job_combo.setMinimumHeight(30)
        self.sub_job_combo.addItem('None', '')
        for j in _ALL_JOBS:
            self.sub_job_combo.addItem(f'/{j}', j)
        self.sub_job_combo.setCurrentIndex(max(0, self.sub_job_combo.findData('WAR')))

        self.live_pill = widgets.pill('Offline · editing profile')
        self.reload_btn = widgets.button('Refresh', 'ghost', self.refresh, tooltip='Reload Controls.lua and Windower data')

        top_row = widgets.FlowLayout(spacing=8)
        top_row.addWidget(_inline_pair(widgets.label('Profile', 'Caption'), self.profile_combo))
        top_row.addWidget(self.enable_controls_btn)
        top_row.addWidget(_inline_pair(widgets.label('Main', 'Caption'), self.main_job_combo))
        top_row.addWidget(_inline_pair(widgets.label('Sub', 'Caption'), self.sub_job_combo))
        top_row.addWidget(self.reload_btn)
        top_row.addWidget(self.live_pill)
        self.layout_.addLayout(top_row)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._build_board_pane())
        splitter.addWidget(self._build_inspector_pane())
        splitter.setStretchFactor(0, 13)
        splitter.setStretchFactor(1, 10)
        splitter.setSizes([560, 440])
        self.layout_.addWidget(splitter, 1)

        footer = QFrame()
        footer.setObjectName('Panel')
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(16, 10, 16, 10)
        fl.setSpacing(10)
        self.footer_status = widgets.label('No changes staged', 'Caption')
        self.undo_reject_btn = widgets.button('Restore backup', on_click=self._restore_rejected_backup)
        self.undo_reject_btn.hide()
        self.revert_btn = widgets.button('Revert staged', 'ghost', self.revert_staged)
        self.revert_btn.setEnabled(False)
        self.save_btn = widgets.button('Save && Apply', 'primary', self.save_and_apply)
        self.save_btn.setEnabled(False)
        fl.addWidget(self.footer_status, 1)
        fl.addWidget(self.undo_reject_btn)
        fl.addWidget(self.revert_btn)
        fl.addWidget(self.save_btn)
        self.layout_.addWidget(footer)

    def _build_board_pane(self) -> QWidget:
        card = QFrame()
        card.setObjectName('Card')
        card.setMinimumWidth(410)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 14, 14, 14)
        cl.setSpacing(10)

        self.bank_buttons: dict[str, QPushButton] = {}
        bank_labels = {'M1': 'M1 · Combat', 'M2': 'M2 · Utility', 'M3': 'M3 · Modes'}
        bank_row = widgets.FlowLayout(spacing=6)
        for bank, text in bank_labels.items():
            btn = widgets.pill(text, clickable=True)
            btn.setCheckable(True)
            btn.setChecked(bank == self._bank)
            btn.clicked.connect(lambda _c=False, b=bank: self.select_bank(b))
            self.bank_buttons[bank] = btn
            bank_row.addWidget(btn)
        self.follow_live_check = QCheckBox('Follow live M-bank')
        self.follow_live_check.setChecked(True)
        bank_row.addWidget(self.follow_live_check)
        cl.addLayout(bank_row)

        lcd = QFrame()
        lcd.setObjectName('G13Lcd')
        ll = QHBoxLayout(lcd)
        ll.setContentsMargins(12, 8, 12, 8)
        ll.setSpacing(12)
        self.lcd_text = QLabel('')
        self.lcd_text.setObjectName('G13LcdText')
        self.lcd_text.setTextFormat(Qt.PlainText)
        self.lcd_text.setWordWrap(True)
        ll.addWidget(self.lcd_text, 1)
        cl.addWidget(lcd)

        chassis = QFrame()
        chassis.setObjectName('G13Chassis')
        chl = QVBoxLayout(chassis)
        chl.setContentsMargins(6, 10, 6, 10)
        chl.setSpacing(10)

        grid = QGridLayout()
        grid.setHorizontalSpacing(5)
        grid.setVerticalSpacing(6)
        self.key_buttons: dict[int, GKeyButton] = {}
        for col in range(7):
            grid.setColumnStretch(col, 1)
        for r_idx, row_keys in enumerate(_G13_ROWS):
            for c_idx, key_num in enumerate(row_keys):
                if key_num is None:
                    continue
                btn = GKeyButton(key_num, r_idx, c_idx)
                btn.clicked.connect(lambda _c=False, k=key_num: self.select_key(k))
                grid.addWidget(btn, r_idx, c_idx)
                self.key_buttons[key_num] = btn
        chl.addLayout(grid)

        thumb = QFrame()
        thumb.setObjectName('G13Thumb')
        tl = widgets.FlowLayout(thumb, spacing=6)
        tl.setContentsMargins(8, 6, 8, 6)
        for chip_text in ('Stick', 'G23', 'G24'):
            chip = QLabel(chip_text)
            chip.setObjectName('G13ThumbChip')
            tl.addWidget(chip)
        tl.addWidget(widgets.label('Managed in Logitech Gaming Software', 'Caption'))
        chl.addWidget(thumb)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet('QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }')
        scroll.setWidget(chassis)
        cl.addWidget(scroll, 1)

        legend = widgets.FlowLayout(spacing=10)
        for color, caption in (
            (theme.ACCENT, 'Selected'),
            (theme.GOLD, 'Staged'),
            (theme.WARNING, 'Unavailable on job'),
            (theme.DANGER, 'Blocked override'),
        ):
            swatch = QFrame()
            swatch.setFixedSize(10, 10)
            swatch.setStyleSheet(f'background: {color}; border-radius: 2px;')
            legend.addWidget(_inline_pair(swatch, widgets.label(caption, 'Caption'), spacing=5))
        cl.addLayout(legend)

        self.board_hint = widgets.label(
            'LGS binds G1–G22 to g13_m1g1..m3g22.',
            'Caption',
            wrap=True,
        )
        cl.addWidget(self.board_hint)
        return card

    def _build_inspector_pane(self) -> QWidget:
        card = QFrame()
        card.setObjectName('Card')
        card.setMinimumWidth(290)
        outer = QVBoxLayout(card)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet('QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }')
        outer.addWidget(scroll, 1)

        body = QWidget()
        cl = QVBoxLayout(body)
        cl.setContentsMargins(12, 10, 12, 8)
        cl.setSpacing(6)
        scroll.setWidget(body)

        self.drawer_title = widgets.label('M1 · G1', 'SectionTitle')
        self.drawer_sub = widgets.label('Select a key on the left to inspect or assign an action.', 'Caption', wrap=True)
        self.deselect_btn = widgets.button('Esc', 'ghost', lambda: self.select_key(None), tooltip='Deselect key (Esc)')
        self.deselect_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        head_text = QVBoxLayout()
        head_text.setSpacing(2)
        head_text.addWidget(self.drawer_title)
        head_text.addWidget(self.drawer_sub)
        head_row = QHBoxLayout()
        head_row.setContentsMargins(0, 0, 0, 0)
        head_row.setSpacing(6)
        head_row.addLayout(head_text, 1)
        head_row.addWidget(self.deselect_btn, 0, Qt.AlignTop)
        cl.addLayout(head_row)

        self.warn_banner = QFrame()
        self.warn_banner.setObjectName('G13WarnBanner')
        wbl = QVBoxLayout(self.warn_banner)
        wbl.setContentsMargins(10, 6, 10, 6)
        self.warn_label = widgets.label('', 'Caption', wrap=True)
        self.warn_label.setStyleSheet(f'color: {theme.WARNING};')
        wbl.addWidget(self.warn_label)
        self.warn_banner.hide()
        cl.addWidget(self.warn_banner)

        self.override_banner = QFrame()
        self.override_banner.setObjectName('G13InfoBanner')
        obl = QVBoxLayout(self.override_banner)
        obl.setContentsMargins(10, 6, 10, 6)
        obl.setSpacing(4)
        self.override_label = widgets.label('', 'Caption', wrap=True)
        self.clear_overrides_check = QCheckBox('Also clear subjob overrides for this key on Save')
        self.clear_overrides_check.hide()
        obl.addWidget(self.override_label)
        obl.addWidget(self.clear_overrides_check)
        self.override_banner.hide()
        cl.addWidget(self.override_banner)

        form = QGridLayout()
        form.setHorizontalSpacing(8)
        form.setVerticalSpacing(4)
        form.setColumnStretch(0, 1)
        form.setColumnStretch(1, 1)
        self.scope_combo = QComboBox()
        self.label_input = QLineEdit()
        self.label_input.setMaxLength(20)
        self.label_input.setMinimumWidth(70)
        self.label_input.setPlaceholderText('Auto from action')
        self.target_combo = QComboBox()
        for val, text in _TARGET_OPTIONS:
            self.target_combo.addItem(text, val)
        self.multibox_combo = QComboBox()
        self.multibox_combo.setEditable(True)
        self.multibox_combo.addItem('This character (local)', '')
        self.multibox_combo.addItem('@others (all other boxes)', '@others')
        self.multibox_combo.addItem('@all (this character + others)', '@all')
        for combo in (self.scope_combo, self.target_combo, self.multibox_combo):
            combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(8)
        for field_widget in (self.scope_combo, self.label_input, self.target_combo, self.multibox_combo):
            field_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            field_widget.setMinimumHeight(28)
            field_widget.setMinimumWidth(70)
        self.multibox_hint = widgets.label('Addon keys run on this character only.', 'Caption', wrap=True)
        self.multibox_hint.hide()

        form.addWidget(widgets.label('Save scope', 'Caption'), 0, 0, 1, 2)
        form.addWidget(self.scope_combo, 1, 0, 1, 2)
        form.addWidget(widgets.label('Keycap label', 'Caption'), 2, 0)
        form.addWidget(widgets.label('In-game target', 'Caption'), 2, 1)
        form.addWidget(self.label_input, 3, 0)
        form.addWidget(self.target_combo, 3, 1)
        form.addWidget(widgets.label('Character target (local or Send multibox)', 'Caption'), 4, 0, 1, 2)
        form.addWidget(self.multibox_combo, 5, 0, 1, 2)
        form.addWidget(self.multibox_hint, 6, 0, 1, 2)
        cl.addLayout(form)

        self.update_meta_btn = widgets.button(
            'Update key',
            on_click=self._apply_metadata_to_key,
            tooltip='Apply edited keycap label, target, and multibox character to this key',
        )
        self.clear_key_btn = widgets.button(
            'Clear scope',
            'danger',
            self._clear_selected_key,
            tooltip='Delete the entry in the selected scope, falling back to any lower scope',
        )
        self.block_btn = widgets.button(
            'Disable here',
            on_click=self._block_inherited_key,
            tooltip='Write { remove = true } in this scope so inherited Shared/Main actions stop here',
        )
        btn_flow = widgets.FlowLayout(spacing=6)
        btn_flow.addWidget(self.update_meta_btn)
        btn_flow.addWidget(self.clear_key_btn)
        btn_flow.addWidget(self.block_btn)
        cl.addLayout(btn_flow)

        cl.addWidget(widgets.label('Assign Action', 'SectionTitle'))

        self.search_input = QLineEdit()
        self.search_input.setMinimumHeight(28)
        self.search_input.setMinimumWidth(70)
        self.search_input.setPlaceholderText('Search spells, abilities, weapon skills, items, or addons…')
        self.search_input.setClearButtonEnabled(True)
        cl.addWidget(self.search_input)

        self.installed_only_check = QCheckBox('Installed addons only')
        self.installed_only_check.hide()
        cl.addWidget(self.installed_only_check)

        self.scope_hint = QFrame()
        self.scope_hint.setObjectName('G13InfoBanner')
        shl = QVBoxLayout(self.scope_hint)
        shl.setContentsMargins(10, 6, 10, 6)
        self.scope_hint_label = widgets.label(
            'Shared scope hides job-specific Spells, Job Abilities, and Weapon Skills so shared keys stay valid on every job.',
            'Caption',
            wrap=True,
        )
        shl.addWidget(self.scope_hint_label)
        self.scope_hint.hide()
        cl.addWidget(self.scope_hint)

        self.action_tree = _ActionTree()
        self.action_tree.setObjectName('G13Tree')
        self.action_tree.setMinimumHeight(105)
        self.action_tree.setColumnCount(2)
        self.action_tree.setHeaderHidden(True)
        self.action_tree.setAlternatingRowColors(False)
        self.action_tree.setRootIsDecorated(True)
        self.action_tree.setIndentation(16)
        self.action_tree.header().setStretchLastSection(False)
        self.action_tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.action_tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        cl.addWidget(self.action_tree, 1)

        detail_wrap = QWidget()
        dwl = QVBoxLayout(detail_wrap)
        dwl.setContentsMargins(12, 4, 12, 10)
        detail_box = QFrame()
        detail_box.setObjectName('G13ActionDetail')
        dbl = QVBoxLayout(detail_box)
        dbl.setContentsMargins(10, 7, 10, 7)
        dbl.setSpacing(2)
        self.action_detail_title = widgets.label('Action details', 'Caption')
        self.action_detail_title.setStyleSheet(f'color: {theme.TEXT}; font-weight: 600;')
        self.action_detail_desc = widgets.label(
            'Pick an action above to see what it does and assign it to the selected key.',
            'Caption',
            wrap=True,
        )
        dbl.addWidget(self.action_detail_title)
        dbl.addWidget(self.action_detail_desc)
        dwl.addWidget(detail_box)
        outer.addWidget(detail_wrap)

        return card

    def _wire_signals(self) -> None:
        self.profile_combo.currentIndexChanged.connect(self._on_profile_changed)
        self.main_job_combo.currentTextChanged.connect(self._on_job_combo_changed)
        self.sub_job_combo.currentIndexChanged.connect(self._on_job_combo_changed)
        self.scope_combo.currentIndexChanged.connect(self._on_scope_changed)
        self.installed_only_check.toggled.connect(self._rebuild_action_tree)
        self.search_input.textChanged.connect(self._on_search_changed)
        self.action_tree.itemClicked.connect(self._on_tree_item_clicked)
        self.action_tree.currentItemChanged.connect(self._on_tree_current_changed)
        self.ctx.windower_changed.connect(lambda _p: self.refresh())
        self.ctx.job_changed.connect(self._on_ctx_job_changed)
        self.ctx.bridge.state_received.connect(self._on_game_state)
        QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self._on_escape)

    # ------------------------------------------------------------------
    # Refresh & Data Model
    # ------------------------------------------------------------------
    def refresh(self) -> None:
        """Reload installed profiles, Controls.lua, capabilities, and refresh UI."""
        self._profiles = controls_edit.discover_profiles(self.ctx.data_dir, self.ctx.windower_dir)
        self._syncing_combos = True
        try:
            prev_id = self._active_profile.profile_id if self._active_profile else ''
            self.profile_combo.clear()
            if not self._profiles:
                self.profile_combo.addItem('Preview mode (no Nexus profile)', '')
                self._active_profile = None
            else:
                for p in self._profiles:
                    self.profile_combo.addItem(f'{p.character} · {p.profile_id}', p.profile_id)
                idx = self.profile_combo.findData(prev_id)
                if idx < 0:
                    active_char = (getattr(self.ctx.bridge, 'state', {}) or {}).get('player_name', '')
                    if active_char:
                        for i, p in enumerate(self._profiles):
                            if p.character.casefold() == active_char.casefold():
                                idx = i
                                break
                self.profile_combo.setCurrentIndex(max(0, idx))
                sel_id = self.profile_combo.currentData()
                self._active_profile = next((p for p in self._profiles if p.profile_id == sel_id), self._profiles[0])
        finally:
            self._syncing_combos = False

        self._load_active_profile()

    def _on_profile_changed(self) -> None:
        if self._syncing_combos:
            return
        sel_id = self.profile_combo.currentData()
        self._active_profile = next((p for p in self._profiles if p.profile_id == sel_id), None)
        self._staged_edits.clear()
        self._pending_apply = None
        self._last_saved_revision = ''
        self._load_active_profile()

    def _load_active_profile(self) -> None:
        self._supported_addon_ops = controls_edit.installed_addon_ops_support(self.ctx.windower_dir)
        self._committed_controls = {'shared': {}, 'jobs': {}}
        self._load_error = ''
        self.enable_controls_btn.hide()

        prof = self._active_profile
        if prof is not None:
            if not prof.has_controls:
                self.enable_controls_btn.show()
            else:
                expected = {'profile_id': prof.profile_id, 'character': prof.character, 'server': prof.server}
                result = self._reader(prof.profile_dir, expected)
                resp = result.get('response') or {}
                if resp.get('ok') and 'controls' in resp:
                    self._committed_controls = controls_edit.controls_from_response(resp)
                    self._supported_addon_ops = controls_edit.installed_addon_ops_support(self.ctx.windower_dir, resp)
                elif not resp.get('ok'):
                    diag = (resp.get('diagnostics') or [{}])[0]
                    self._load_error = str(diag.get('message') or 'Could not read Controls.lua')

        self._rebuild_scope_combo()
        self.installed_only_check.setVisible(bool(self._supported_addon_ops))
        self._rebuild_action_tree()
        self._render_all()

    def _effective_controls(self) -> dict:
        """Overlay staged edits atop `_committed_controls` without mutating `_committed_controls`."""
        merged = {
            'shared': {b: {k: dict(v) for k, v in keys.items()} for b, keys in self._committed_controls.get('shared', {}).items()},
            'jobs': {},
        }
        for job, jnode in self._committed_controls.get('jobs', {}).items():
            merged['jobs'][job] = {
                'all': {b: {k: dict(v) for k, v in keys.items()} for b, keys in jnode.get('all', {}).items()},
                'subjobs': {
                    sub: {b: {k: dict(v) for k, v in keys.items()} for b, keys in spages.items()}
                    for sub, spages in jnode.get('subjobs', {}).items()
                },
            }
        for edit in self._staged_edits.values():
            if edit.scope == 'shared':
                bucket = merged['shared'].setdefault(edit.bank, {})
            else:
                jnode = merged['jobs'].setdefault(edit.main_job, {'all': {}, 'subjobs': {}})
                if edit.scope == 'all':
                    bucket = jnode['all'].setdefault(edit.bank, {})
                else:
                    bucket = jnode['subjobs'].setdefault(edit.sub_job, {}).setdefault(edit.bank, {})
            if edit.action is None:
                bucket.pop(edit.key, None)
            else:
                bucket[edit.key] = dict(edit.action)
        return merged

    def _main_job(self) -> str:
        return (self.main_job_combo.currentText() or 'RUN').strip().upper()

    def _sub_job(self) -> str:
        return str(self.sub_job_combo.currentData() or '').strip().upper()

    def _scope(self) -> str:
        return str(self.scope_combo.currentData() or 'all')

    def _rebuild_scope_combo(self) -> None:
        prev = self.scope_combo.currentData() or ('shared' if self._bank == 'M3' else 'all')
        main = self._main_job()
        sub = self._sub_job()
        self._syncing_combos = True
        try:
            self.scope_combo.clear()
            self.scope_combo.addItem('Shared (all jobs)', 'shared')
            self.scope_combo.addItem(f'{main} (all subjobs)', 'all')
            if sub:
                self.scope_combo.addItem(f'{main}/{sub} (this job + subjob)', 'sub')
            idx = self.scope_combo.findData(prev)
            if idx < 0:
                idx = self.scope_combo.findData('all')
            self.scope_combo.setCurrentIndex(max(0, idx))
        finally:
            self._syncing_combos = False

    def _rebuild_action_tree(self) -> None:
        char = self._active_profile.character if self._active_profile else ''
        self._tree_categories = g13_actions.build_action_tree(
            self.ctx.windower_dir,
            main_job=self._main_job(),
            sub_job=self._sub_job(),
            scope=self._scope(),
            installed_addons_only=self.installed_only_check.isChecked(),
            supported_addon_ops=self._supported_addon_ops,
            character_name=char,
        )
        self._populate_tree()

    def _populate_tree(self) -> None:
        query = self.search_input.text().strip()
        visible = g13_actions.filter_action_tree(self._tree_categories, query)
        self.action_tree.clear()
        scope = self._scope()
        main = self._main_job()
        sub = self._sub_job()
        if scope == 'shared':
            self.scope_hint_label.setText(
                'Shared scope hides job-specific Spells, Job Abilities, and Weapon Skills so shared keys stay valid on every job.'
            )
            self.scope_hint.show()
        elif scope == 'all' and sub:
            self.scope_hint_label.setText(
                f'Showing {main} actions valid on all subjobs. Switch Save scope to {main}/{sub} to also assign {sub} subjob actions.'
            )
            self.scope_hint.show()
        else:
            self.scope_hint.hide()

        if not visible:
            empty = QTreeWidgetItem(self.action_tree, ['No eligible actions match your search.', ''])
            empty.setFlags(Qt.NoItemFlags)
            self._update_action_detail()
            return

        for cat in visible:
            total = sum(len(s.items) for s in cat.subgroups)
            grp_word = 'group' if len(cat.subgroups) == 1 else 'groups'
            cat_item = QTreeWidgetItem(self.action_tree, [cat.title, f'{len(cat.subgroups)} {grp_word} · {total}'])
            cat_item.setFlags(Qt.ItemIsEnabled)
            cat_item.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
            for sub in cat.subgroups:
                sub_badge = f'{sub.badge} · {len(sub.items)}' if sub.badge else str(len(sub.items))
                sub_item = QTreeWidgetItem(cat_item, [sub.title, sub_badge])
                sub_item.setFlags(Qt.ItemIsEnabled)
                sub_item.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
                for spec in sub.items:
                    leaf = QTreeWidgetItem(sub_item, [spec.title, spec.tag])
                    leaf.setData(0, Qt.UserRole, spec)
                    leaf.setToolTip(0, spec.description)
                    leaf.setToolTip(1, spec.description)
                    leaf.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
                    if spec.addon_status == 'supported':
                        leaf.setForeground(1, QColor(theme.SUCCESS))
                    elif not spec.addon_installed:
                        leaf.setForeground(1, QColor(theme.WARNING))

        if query:
            self.action_tree.expandAll()
        else:
            # Start 100% collapsed so players see category headers first.
            self.action_tree.collapseAll()
        self._update_action_detail()

    # ------------------------------------------------------------------
    # Rendering & Live Sync
    # ------------------------------------------------------------------
    def _render_all(self) -> None:
        self._render_board()
        self._render_inspector()
        self._render_footer()
        self._poll_live_state()

    def _legacy_live_keys(self) -> dict | None:
        path = os.path.join(self.ctx.windower_dir or '', 'addons', 'GearSwap', 'data', 'Nova-controls-live.json')
        try:
            if os.path.getsize(path) > 65536:
                return None
            with open(path, 'r', encoding='utf-8') as src:
                data = json.load(src)
            age = time.time() - float(data['updated_at'])
            if -5 <= age <= 6:
                return data
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def _render_board(self) -> None:
        for bank, btn in self.bank_buttons.items():
            btn.setChecked(bank == self._bank)

        eff = self._effective_controls()
        main = self._main_job()
        sub = self._sub_job()
        has_managed_keys = bool(eff.get('shared') or eff.get('jobs'))
        legacy = None if has_managed_keys or self._active_profile else self._legacy_live_keys()

        if legacy is not None:
            keys_list = (legacy.get('keys') or {}).get(self._bank, [])
            for k, btn in self.key_buttons.items():
                raw_lbl = str(keys_list[k - 1]) if k - 1 < len(keys_list) else '—'
                is_empty = raw_lbl in ('--', '—', '')
                btn.set_display(
                    text='—' if is_empty else raw_lbl,
                    origin_text='Legacy live' if not is_empty else 'Empty',
                    origin_tone='shared' if not is_empty else '',
                    selected=(self._selected_key == k),
                    empty=is_empty,
                )
            return

        for k, btn in self.key_buttons.items():
            res = controls_edit.resolve_controls_key(eff, main, sub, self._bank, k)
            is_staged = any(
                ed.bank == self._bank and ed.key == k for ed in self._staged_edits.values()
            )
            entry = res.entry
            if entry is None:
                btn.set_display(
                    text='—',
                    origin_text='Empty',
                    selected=(self._selected_key == k),
                    staged=is_staged,
                    badge='●' if is_staged else '',
                    badge_tone='gold' if is_staged else '',
                    empty=True,
                )
                continue

            if res.is_tombstone:
                btn.set_display(
                    text='Disabled',
                    origin_text=f'Blocked ({res.origin_label})',
                    origin_tone='danger',
                    selected=(self._selected_key == k),
                    staged=is_staged,
                    removed=True,
                    badge='●' if is_staged else '',
                    badge_tone='gold' if is_staged else '',
                )
                continue

            ok, _reason = g13_actions.check_action_eligibility(
                entry,
                self.ctx.windower_dir,
                main_job=main,
                sub_job=sub,
                supported_addon_ops=self._supported_addon_ops,
            )
            args = entry.get('args') or []
            label = entry.get('label')
            if not label and entry.get('command') == 'addon' and args:
                info = g13_actions.addon_operation_info(str(args[0]))
                if info:
                    label = info['label']
            label = label or (args[0] if args else entry.get('command', ''))
            target_char = entry.get('target_character') or ''
            origin_tone = 'warning' if not ok else ('subjob' if res.origin == 'subjob' else ('shared' if res.origin == 'shared' else ''))
            origin_text = 'Unavailable' if not ok else (f'{res.origin_label} → {target_char}' if target_char else res.origin_label)
            badge = '●' if is_staged else ('!' if not ok else ('→' if target_char else ''))
            badge_tone = 'gold' if is_staged else ('warning' if not ok else ('accent' if target_char else ''))

            btn.set_display(
                text=str(label),
                origin_text=origin_text,
                origin_tone=origin_tone,
                selected=(self._selected_key == k),
                staged=is_staged,
                unavailable=not ok,
                badge=badge,
                badge_tone=badge_tone,
            )

    def _render_inspector(self) -> None:
        k = self._selected_key
        eff = self._effective_controls()
        main = self._main_job()
        sub = self._sub_job()
        scope = self._scope()
        self.block_btn.setEnabled(scope != 'shared' and k is not None)
        self.clear_key_btn.setEnabled(k is not None)

        if k is None:
            self.drawer_title.setText('Select a key')
            self.drawer_sub.setText('Click any G1–G22 button on the left to inspect or assign an action.')
            if self._load_error:
                self.warn_label.setText(self._load_error)
                self.warn_banner.show()
            else:
                self.warn_banner.hide()
            self.override_banner.hide()
            self.label_input.clear()
            self.target_combo.setCurrentIndex(0)
            self.target_combo.setEnabled(True)
            self.multibox_combo.setCurrentIndex(0)
            self.multibox_combo.setEnabled(True)
            self.multibox_hint.hide()
            self.update_meta_btn.setEnabled(False)
            self._update_action_detail()
            return

        alias_name = f'g13_{self._bank.lower()}g{k}'
        self.drawer_title.setText(f'{self._bank} · G{k}')
        res = controls_edit.resolve_controls_key(eff, main, sub, self._bank, k)
        entry = res.entry

        if res.is_tombstone:
            self.drawer_sub.setText(f'Explicitly disabled in {res.origin_label} (alias {alias_name})')
        elif entry is not None:
            cmd = entry.get('command', '')
            args_list = list(entry.get('args') or ())
            lbl = entry.get('label') or (args_list[0] if args_list else cmd)
            if cmd == 'addon':
                op_id = str(args_list[0]) if args_list else ''
                info = g13_actions.addon_operation_info(op_id)
                cmd_line = f"{info['title']} ({info['addon_name']})" if info else (op_id or 'Addon action')
            else:
                args_txt = ' '.join(str(a) for a in args_list)
                cmd_line = f'{cmd} {args_txt}'.strip()
            self.drawer_sub.setText(f'Active: {lbl} ({cmd_line}) · from {res.origin_label} · alias {alias_name}')
        else:
            self.drawer_sub.setText(f'Unassigned · alias {alias_name}')

        warn_msg = self._load_error
        if entry and not res.is_tombstone:
            ok, reason = g13_actions.check_action_eligibility(
                entry,
                self.ctx.windower_dir,
                main_job=main,
                sub_job=sub,
                supported_addon_ops=self._supported_addon_ops,
            )
            if not ok:
                warn_msg = reason
        if warn_msg:
            self.warn_label.setText(warn_msg)
            self.warn_banner.show()
        else:
            self.warn_banner.hide()

        overrides = controls_edit.find_higher_scope_overrides(eff, scope, main, self._bank, k)
        if overrides:
            names = ', '.join(o.scope_label for o in overrides)
            self.override_label.setText(f'Higher-priority overrides keep winning for this key: {names}.')
            sub_count = sum(1 for o in overrides if o.subjob)
            if scope == 'all' and sub_count:
                self.clear_overrides_check.setText(f'Also clear {sub_count} subjob override(s) on Save')
                self.clear_overrides_check.show()
            else:
                self.clear_overrides_check.setChecked(False)
                self.clear_overrides_check.hide()
            self.override_banner.show()
        else:
            self.clear_overrides_check.setChecked(False)
            self.clear_overrides_check.hide()
            self.override_banner.hide()

        scoped = self._scoped_entry(eff, scope, main, sub, self._bank, k) or entry
        is_addon = bool(scoped and not scoped.get('remove') and scoped.get('command') == 'addon')
        has_action = bool(scoped and not scoped.get('remove'))
        self.update_meta_btn.setEnabled(has_action)

        self.label_input.setText(str(scoped.get('label') or '') if has_action else '')
        args = list(scoped.get('args') or ()) if has_action else []
        tgt_val = args[1] if len(args) >= 2 and scoped.get('command') in ('ma', 'ja', 'ws', 'item', 'pet') else ''
        t_idx = self.target_combo.findData(tgt_val)
        self.target_combo.setCurrentIndex(max(0, t_idx))
        self.target_combo.setEnabled(not is_addon and (not has_action or scoped.get('command') in ('ma', 'ja', 'ws', 'item', 'pet')))

        mc_val = '' if is_addon else (str(scoped.get('target_character') or '') if has_action else '')
        m_idx = self.multibox_combo.findData(mc_val)
        if m_idx >= 0:
            self.multibox_combo.setCurrentIndex(m_idx)
        else:
            self.multibox_combo.setEditText(mc_val)
        self.multibox_combo.setEnabled(not is_addon)
        self.multibox_hint.setVisible(is_addon)
        self._update_action_detail()

    def _scoped_entry(self, controls_map: dict, scope: str, main: str, sub: str, bank: str, key: int) -> dict | None:
        if scope == 'shared':
            return (controls_map.get('shared') or {}).get(bank, {}).get(key)
        jnode = (controls_map.get('jobs') or {}).get(main) or {}
        if scope == 'all':
            return (jnode.get('all') or {}).get(bank, {}).get(key)
        return ((jnode.get('subjobs') or {}).get(sub) or {}).get(bank, {}).get(key)

    def _render_footer(self) -> None:
        prof = self._active_profile
        staged_count = len(self._staged_edits)
        self.revert_btn.setEnabled(staged_count > 0)

        if prof is None:
            self.footer_status.setStyleSheet('')
            self.footer_status.setText('Preview mode — install a PlayerSystem profile to save edits live.')
            self.save_btn.setEnabled(False)
            return
        if not prof.has_controls:
            self.footer_status.setStyleSheet('')
            self.footer_status.setText("Click 'Create Controls.lua' above to enable G13 key editing for this profile.")
            self.save_btn.setEnabled(False)
            return
        if not prof.has_controls_provenance:
            self.footer_status.setStyleSheet('')
            self.footer_status.setText('Controls.lua was not created by Nexus (read-only).')
            self.save_btn.setEnabled(False)
            return

        self.save_btn.setEnabled(staged_count > 0)
        if staged_count > 0:
            plural = '' if staged_count == 1 else 's'
            self.footer_status.setText(f'{staged_count} key change{plural} staged · not saved to Controls.lua')
            self.footer_status.setStyleSheet(f'color: {theme.GOLD}; font-weight: 600;')
        else:
            self.footer_status.setStyleSheet('')
            if self._last_saved_revision:
                live = controls_edit.read_live_state(prof.profile_dir)
                code, msg = controls_edit.evaluate_apply_status(
                    live,
                    profile_id=prof.profile_id,
                    character=prof.character,
                    server=prof.server,
                    main_job=self._main_job(),
                    sub_job=self._sub_job(),
                    saved_revision=self._last_saved_revision,
                    pending_nonce=(self._pending_apply or {}).get('nonce', ''),
                    pending_req_no=(self._pending_apply or {}).get('req_no', 0),
                )
                self.footer_status.setText(msg)
                self.undo_reject_btn.setVisible(code == 'rejected' and bool(self._last_commit_backup))
            else:
                self.footer_status.setText('No changes staged')
                self.undo_reject_btn.hide()

    # ------------------------------------------------------------------
    # Live Polling & Apply Now
    # ------------------------------------------------------------------
    def _poll_live_state(self) -> None:
        prof = self._active_profile
        main = self._main_job()
        sub = self._sub_job()
        char = prof.character if prof else ((getattr(self.ctx.bridge, 'state', {}) or {}).get('player_name') or 'Preview')

        live = controls_edit.read_live_state(prof.profile_dir) if prof else None
        if live and live.fresh and live.controls:
            if self.follow_live_check.isChecked():
                live_bank = str(live.controls.get('page') or '').upper()
                if live_bank in controls_edit.PAGES and live_bank != self._bank:
                    self._bank = live_bank
                    self._render_board()
                    self._render_inspector()

        if prof is None:
            legacy = self._legacy_live_keys()
            if legacy is not None:
                if self.follow_live_check.isChecked():
                    legacy_bank = str(legacy.get('layer') or '').upper()
                    if legacy_bank in controls_edit.PAGES and legacy_bank != self._bank:
                        self._bank = legacy_bank
                        self._render_board()
                        self._render_inspector()
                self.live_pill.setText('Legacy Live (read-only)')
                widgets.set_tone(self.live_pill, 'accent')
                modes = '\n'.join(str(m) for m in (legacy.get('modes') or [])[:2])
                self.lcd_text.setText(f"{legacy.get('character', char)} · {legacy.get('job', main)} · {self._bank}\n{modes}")
            else:
                self.live_pill.setText('Preview mode')
                widgets.set_tone(self.live_pill, '')
                self.lcd_text.setText(f'{char} · {main}/{sub or "—"} · {self._bank}\nWaiting for live GearSwap controls (Preview mode)')
            return

        pending_nonce = (self._pending_apply or {}).get('nonce', '')
        pending_req = (self._pending_apply or {}).get('req_no', 0)
        code, _msg = controls_edit.evaluate_apply_status(
            live,
            profile_id=prof.profile_id,
            character=prof.character,
            server=prof.server,
            main_job=main,
            sub_job=sub,
            saved_revision=self._last_saved_revision,
            pending_nonce=pending_nonce,
            pending_req_no=pending_req,
        )

        if self._staged_edits:
            self.live_pill.setText(f'{len(self._staged_edits)} Staged · Unsaved')
            widgets.set_tone(self.live_pill, 'gold')
        elif code == 'live':
            self.live_pill.setText('Live · Controls On' if (live and live.controls) else 'Live')
            widgets.set_tone(self.live_pill, 'success')
            if self._pending_apply:
                self._pending_apply = None
                self._apply_retry_timer.stop()
                self._render_footer()
        elif code == 'pending':
            self.live_pill.setText('Applying…')
            widgets.set_tone(self.live_pill, 'accent')
        elif code == 'rejected':
            self.live_pill.setText('Save not live')
            widgets.set_tone(self.live_pill, 'warning')
            self._pending_apply = None
            self._apply_retry_timer.stop()
            self._render_footer()
        elif code == 'live_off':
            self.live_pill.setText('Controls Off in Game')
            widgets.set_tone(self.live_pill, 'warning')
        elif code == 'other_job':
            self.live_pill.setText(f'In game: {live.main}/{live.sub or "—"}')
            widgets.set_tone(self.live_pill, '')
        else:
            self.live_pill.setText('Offline · editing profile')
            widgets.set_tone(self.live_pill, '')

        if live and live.fresh:
            ctrl_state = 'Controls On' if live.controls else 'Controls Off'
            rev_short = (live.active_revision or '')[:16]
            self.lcd_text.setText(
                f'{live.character} · {live.main}/{live.sub or "—"} · {self._bank}\n'
                f'{ctrl_state} · {rev_short}'
            )
        else:
            self.lcd_text.setText(
                f'{prof.character} · {main}/{sub or "—"} · {self._bank}\n'
                'Waiting for live PlayerSystem state'
            )

    def _retry_apply_now(self) -> None:
        pending = self._pending_apply
        if not pending or time.monotonic() >= pending['deadline']:
            self._pending_apply = None
            self._apply_retry_timer.stop()
            self._poll_live_state()
            return
        prof = self._active_profile
        if prof is None:
            self._apply_retry_timer.stop()
            return
        live = controls_edit.read_live_state(prof.profile_dir)
        if live and live.fresh and live.session_nonce == pending['nonce']:
            if live.active_revision == pending['revision']:
                self._pending_apply = None
                self._apply_retry_timer.stop()
                self._render_footer()
                self._poll_live_state()
                return
            controls_edit.send_apply_now(
                self.ctx.bridge,
                live,
                request_no=pending['req_no'],
                sub_id=pending['sub_id'],
                revision=pending['revision'],
            )

    # ------------------------------------------------------------------
    # Slots & Editing Actions
    # ------------------------------------------------------------------
    def select_bank(self, bank: str) -> None:
        if bank not in controls_edit.PAGES:
            return
        self._bank = bank
        if bank == 'M3' and self._scope() != 'shared':
            idx = self.scope_combo.findData('shared')
            if idx >= 0:
                self.scope_combo.setCurrentIndex(idx)
        elif bank in ('M1', 'M2') and self._scope() == 'shared':
            idx = self.scope_combo.findData('all')
            if idx >= 0:
                self.scope_combo.setCurrentIndex(idx)
        self._render_all()

    def select_key(self, key_num: int | None) -> None:
        self._selected_key = key_num
        self._render_board()
        self._render_inspector()

    def _on_escape(self) -> None:
        if self.search_input.text():
            self.search_input.clear()
        elif self._selected_key is not None:
            self.select_key(None)

    def _on_job_combo_changed(self) -> None:
        if self._syncing_combos:
            return
        self._manual_job_pick = True
        self._rebuild_scope_combo()
        self.installed_only_check.setVisible(bool(self._supported_addon_ops))
        self._rebuild_action_tree()
        self._render_all()

    def _on_scope_changed(self) -> None:
        if self._syncing_combos:
            return
        self._rebuild_action_tree()
        self._render_inspector()

    def _on_search_changed(self, _text: str) -> None:
        self._populate_tree()

    def _on_ctx_job_changed(self, job: str) -> None:
        if self._manual_job_pick or not job or job.upper() not in _ALL_JOBS:
            return
        self._syncing_combos = True
        try:
            self.main_job_combo.setCurrentText(job.upper())
        finally:
            self._syncing_combos = False
        self._rebuild_scope_combo()
        self.installed_only_check.setVisible(bool(self._supported_addon_ops))
        self._rebuild_action_tree()
        self._render_all()

    def _on_game_state(self, state: dict) -> None:
        if self._manual_job_pick:
            return
        main = str(state.get('main_job') or '').upper()
        sub = str(state.get('sub_job') or '').upper()
        changed = False
        self._syncing_combos = True
        try:
            if main in _ALL_JOBS and self.main_job_combo.currentText() != main:
                self.main_job_combo.setCurrentText(main)
                changed = True
            if sub in _ALL_JOBS and self._sub_job() != sub:
                idx = self.sub_job_combo.findData(sub)
                if idx >= 0:
                    self.sub_job_combo.setCurrentIndex(idx)
                    changed = True
        finally:
            self._syncing_combos = False
        if changed:
            self._rebuild_scope_combo()
            self._rebuild_action_tree()
            self._render_all()
        else:
            self._poll_live_state()

    def _stage_edit(self, action: dict | None) -> None:
        if self._selected_key is None:
            self._selected_key = 1
        edit = controls_edit.KeyEdit(
            scope=self._scope(),
            main_job=self._main_job(),
            sub_job=self._sub_job(),
            bank=self._bank,
            key=self._selected_key,
            action=action,
        )
        dedupe_key = (edit.scope, edit.main_job, edit.sub_job, edit.bank, edit.key)
        self._staged_edits[dedupe_key] = edit
        self._render_all()

    def _on_tree_current_changed(self, current: QTreeWidgetItem | None, _previous: QTreeWidgetItem | None) -> None:
        self._update_action_detail(current)

    def _update_action_detail(self, item: QTreeWidgetItem | None = None) -> None:
        target_item = item if item is not None else self.action_tree.currentItem()
        spec = target_item.data(0, Qt.UserRole) if target_item is not None else None
        if isinstance(spec, g13_actions.ActionSpec):
            self.action_detail_title.setText(spec.title)
            self.action_detail_desc.setText(spec.description)
            return

        if self._selected_key is not None:
            eff = self._effective_controls()
            res = controls_edit.resolve_controls_key(eff, self._main_job(), self._sub_job(), self._bank, self._selected_key)
            if res.is_tombstone:
                self.action_detail_title.setText('Blocked here')
                self.action_detail_desc.setText('Inherited action from a lower scope is disabled on this key.')
                return
            entry = res.entry
            if entry is not None:
                cmd = entry.get('command', '')
                args = list(entry.get('args') or ())
                if cmd == 'addon':
                    op_id = str(args[0]) if args else ''
                    info = g13_actions.addon_operation_info(op_id)
                    if info:
                        self.action_detail_title.setText(info['title'])
                        self.action_detail_desc.setText(info['desc'])
                        return
                    self.action_detail_title.setText(str(entry.get('label') or op_id or 'Addon action'))
                    self.action_detail_desc.setText('Runs an addon command declared by the GearSwap framework.')
                    return
                match = self._find_spec_for_entry(cmd, args)
                if match is not None:
                    self.action_detail_title.setText(match.title)
                    self.action_detail_desc.setText(match.description)
                    return

        self.action_detail_title.setText('Action details')
        self.action_detail_desc.setText('Pick an action above to see what it does and assign it to the selected key.')

    def _find_spec_for_entry(self, cmd: str, args: list) -> g13_actions.ActionSpec | None:
        arg0 = str(args[0]) if args else ''
        for cat in self._tree_categories:
            for sub in cat.subgroups:
                for spec in sub.items:
                    if spec.command != cmd:
                        continue
                    if not spec.args or (arg0 and spec.args[0] == arg0):
                        return spec
        return None

    def _on_tree_item_clicked(self, item: QTreeWidgetItem, _column: int) -> None:
        spec = item.data(0, Qt.UserRole)
        if not isinstance(spec, g13_actions.ActionSpec):
            item.setExpanded(not item.isExpanded())
            return
        self._update_action_detail(item)
        args = list(spec.args)
        if spec.supports_target and spec.default_target:
            args = [args[0], spec.default_target]
        action = {
            'command': spec.command,
            'args': args,
            'label': spec.label,
        }
        if spec.target_character and spec.supports_multibox:
            action['target_character'] = spec.target_character
        self._stage_edit(action)

    def _apply_metadata_to_key(self) -> None:
        if self._selected_key is None:
            return
        eff = self._effective_controls()
        scope = self._scope()
        main = self._main_job()
        sub = self._sub_job()
        scoped = self._scoped_entry(eff, scope, main, sub, self._bank, self._selected_key)
        base = scoped or controls_edit.resolve_controls_key(eff, main, sub, self._bank, self._selected_key).entry
        if not base or base.get('remove'):
            return
        updated = dict(base)
        updated['args'] = list(base.get('args') or ())

        lbl = self.label_input.text().strip()
        if lbl:
            updated['label'] = lbl
        else:
            updated.pop('label', None)

        if updated.get('command') in ('ma', 'ja', 'ws', 'item', 'pet') and updated['args']:
            tgt = str(self.target_combo.currentData() or '')
            if tgt:
                updated['args'] = [updated['args'][0], tgt]
            else:
                updated['args'] = [updated['args'][0]]

        if updated.get('command') != 'addon':
            mc_idx = self.multibox_combo.currentIndex()
            mc_data = (
                self.multibox_combo.itemData(mc_idx)
                if mc_idx >= 0 and self.multibox_combo.itemText(mc_idx) == self.multibox_combo.currentText()
                else None
            )
            mc = (mc_data if mc_data is not None else self.multibox_combo.currentText()).strip()
            if mc:
                updated['target_character'] = mc
            else:
                updated.pop('target_character', None)
        else:
            updated.pop('target_character', None)

        res = controls_edit.validate_and_render_action(
            updated,
            scope=scope,
            supported_addon_ops=self._supported_addon_ops,
        )
        if isinstance(res, Refusal):
            self.warn_label.setText(res.reason)
            self.warn_banner.show()
            return
        self._stage_edit(updated)

    def _clear_selected_key(self) -> None:
        if self._selected_key is None:
            return
        self._stage_edit(None)

    def _block_inherited_key(self) -> None:
        if self._selected_key is None or self._scope() == 'shared':
            return
        self._stage_edit({'remove': True})

    def revert_staged(self) -> None:
        self._staged_edits.clear()
        self._render_all()

    def _create_controls_file(self) -> None:
        prof = self._active_profile
        if prof is None:
            return
        res = controls_edit.enable_controls_file(
            self.ctx.windower_dir,
            self.ctx.data_dir,
            prof.profile_dir,
            reader=self._reader,
        )
        if isinstance(res, Refusal):
            self.warn_label.setText(res.reason)
            self.warn_banner.show()
            return
        self.refresh()

    def save_and_apply(self) -> None:
        prof = self._active_profile
        if prof is None or not self._staged_edits:
            return
        plan = controls_edit.plan_controls_edits(
            prof,
            list(self._staged_edits.values()),
            install_dir=self.ctx.data_dir,
            windower_dir=self.ctx.windower_dir,
            server=prof.server,
            clear_subjob_overrides=self.clear_overrides_check.isChecked(),
            supported_addon_ops=self._supported_addon_ops,
            reader=self._reader,
        )
        if isinstance(plan, Refusal):
            self.warn_label.setText(plan.reason)
            self.warn_banner.show()
            return

        journal_dir = os.path.join(self.ctx.data_dir, 'framework_journal')
        try:
            commit = controls_edit.commit_controls_edit(plan, journal_dir, reader=self._reader)
        except (WriterRefused, WriteFailed) as error:
            self.warn_label.setText(str(error))
            self.warn_banner.show()
            return

        self._last_commit_backup = str(commit.backup)
        self._staged_edits.clear()
        main = self._main_job()
        self._last_saved_revision = plan.revisions_after.get(main, '')
        self._load_active_profile()

        live = controls_edit.read_live_state(prof.profile_dir)
        if live and live.fresh and live.main.upper() == main and self._last_saved_revision:
            self._request_counter += 1
            sub_id = controls_edit.sub_job_id(live.sub)
            self._pending_apply = {
                'nonce': live.session_nonce,
                'req_no': self._request_counter,
                'sub_id': sub_id,
                'revision': self._last_saved_revision,
                'deadline': time.monotonic() + 30.0,
            }
            controls_edit.send_apply_now(
                self.ctx.bridge,
                live,
                request_no=self._request_counter,
                sub_id=sub_id,
                revision=self._last_saved_revision,
            )
            self._apply_retry_timer.start()
        self._render_footer()
        self._poll_live_state()

    def _restore_rejected_backup(self) -> None:
        prof = self._active_profile
        backup_path = self._last_commit_backup
        if prof is None or not backup_path or not os.path.isfile(backup_path):
            return
        dest = os.path.join(prof.profile_dir, controls_edit.CONTROLS_FILE)
        try:
            with open(backup_path, 'rb') as src:
                backup_bytes = src.read()
            with open(dest, 'rb') as cur:
                current_bytes = cur.read()
        except OSError as error:
            self.warn_label.setText(f'Could not read backup ({error}).')
            self.warn_banner.show()
            return
        try:
            framework_writer.commit_bytes(
                root=prof.data_root,
                destination=dest,
                expected_preimage=current_bytes,
                new_bytes=backup_bytes,
                backup_dir=os.path.join(prof.profile_dir, '.backups'),
                journal_dir=os.path.join(self.ctx.data_dir, 'framework_journal'),
            )
        except (WriterRefused, WriteFailed) as error:
            self.warn_label.setText(str(error))
            self.warn_banner.show()
            return
        self._last_saved_revision = ''
        self._last_commit_backup = ''
        self.undo_reject_btn.hide()
        self._load_active_profile()
