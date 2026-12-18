"""Interactive Logitech G13 Controls Editor, live-state view, and Apply Now page."""
import json
import os
import time

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFrame, QRadioButton, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox,
    QInputDialog, QPushButton, QScrollArea, QSizePolicy, QSlider, QSplitter, QStackedWidget, QStyle, QTabBar,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ...core import (controls_edit, framework_read, framework_writer, g13_actions, g13_keys, lgs_profile,
                     overlay_look, settings_edit, small_addons, windower)
from ...core.framework_edit import Refusal
from ...core.framework_writer import WriteFailed, WriterRefused
from ...core.jobs import ALL_FFXI_JOBS
from .. import theme, widgets
from ..addon_bar import OVERLAY_FONTS, G13Preview, LiveOverlayStage, SettingRow
from .base import Page

# Decision CLAUDE-20261122-03: single switch for Send multibox controls (hidden by default for this release).
SHOW_MULTIBOX_CONTROLS = False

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
_ACTION_TYPE_COLORS = {
    'ws': theme.GOLD,
    'spell': theme.ACCENT,
    'ja': theme.SUCCESS,
    'mode': '#A78BFA',
    'item': theme.WARNING,
}


def _action_kind(entry: dict | None, lgs_text: str | None = None) -> str:
    """Classify a G13 key entry into its action-type stripe color bucket (P23/S49)."""
    if entry and not entry.get('remove'):
        cmd = str(entry.get('command') or '').strip().lower()
        if cmd == 'ws':
            return 'ws'
        if cmd == 'ma':
            return 'spell'
        if cmd in ('ja', 'pet'):
            return 'ja'
        if cmd in ('mode', 'cycle', 'gs') or cmd.startswith('ps.'):
            return 'mode'
        if cmd in ('item', 'addon', 'input'):
            return 'item'
    if lgs_text is not None:
        return 'item'
    return ''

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
    padding: 1px 6px;
    min-height: 17px;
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


def layout_elided_lines(text: str, fm: QFontMetrics, max_width: int, max_lines: int = 2) -> list[str]:
    """Wrap `text` at word boundaries up to `max_lines` and elide any overflow cleanly with '…'."""
    raw = ' '.join(str(text or '').split())
    if not raw:
        return ['']
    if max_width <= 6:
        return [raw]
    if max_lines <= 1 or ' ' not in raw:
        return [fm.elidedText(raw, Qt.ElideRight, max_width)]
    if fm.horizontalAdvance(raw) <= max_width:
        return [raw]

    words = raw.split(' ')
    lines: list[str] = []
    idx = 0
    while idx < len(words) and len(lines) < max_lines:
        if len(lines) == max_lines - 1:
            tail = ' '.join(words[idx:])
            lines.append(fm.elidedText(tail, Qt.ElideRight, max_width))
            break
        line = words[idx]
        idx += 1
        if fm.horizontalAdvance(line) > max_width:
            lines.append(fm.elidedText(line, Qt.ElideRight, max_width))
            continue
        while idx < len(words):
            cand = f'{line} {words[idx]}'
            if fm.horizontalAdvance(cand) <= max_width:
                line = cand
                idx += 1
            else:
                break
        lines.append(line)
    return lines or [raw]


class _ElidedLabel(QLabel):
    """QLabel that keeps the full string in `.text()` while painting clean wrapped/elided lines."""

    def __init__(self, text: str = '', *, max_lines: int = 2, align=Qt.AlignLeft | Qt.AlignVCenter, parent=None):
        super().__init__(text, parent)
        self._max_lines = max_lines
        self._paint_align = align
        self.setTextFormat(Qt.PlainText)

    def sizeHint(self) -> QSize:
        fm = self.fontMetrics()
        h = fm.lineSpacing() * self._max_lines + 2
        return QSize(32, h)

    def minimumSizeHint(self) -> QSize:
        fm = self.fontMetrics()
        return QSize(24, fm.lineSpacing() + 2)

    def paintEvent(self, _event) -> None:
        rect = self.contentsRect()
        if rect.width() <= 0 or rect.height() <= 0:
            return
        fm = self.fontMetrics()
        lines = layout_elided_lines(self.text(), fm, rect.width(), self._max_lines)
        painter = QPainter(self)
        line_h = fm.lineSpacing()
        total_h = line_h * len(lines)
        if self._paint_align & Qt.AlignVCenter:
            y = rect.y() + max(0, (rect.height() - total_h) // 2)
        elif self._paint_align & Qt.AlignBottom:
            y = rect.bottom() - total_h + 1
        else:
            y = rect.y()
        pal = self.palette()
        enabled = self.isEnabled()
        h_align = int(self._paint_align & Qt.AlignHorizontal_Mask) or Qt.AlignLeft
        for i, line in enumerate(lines):
            line_rect = QRect(rect.x(), y + i * line_h, rect.width(), line_h)
            self.style().drawItemText(
                painter,
                line_rect,
                h_align | Qt.AlignVCenter,
                pal,
                enabled,
                line,
                self.foregroundRole(),
            )


_NO_MAX_HEIGHT = 16777215  # Qt's QWIDGETSIZE_MAX

# M-bank pill names. Framework 1.2.3 (LC-46) will let players name their pages; pass those in here.
_DEFAULT_BANK_NAMES = {'M1': 'Combat', 'M2': 'Utility', 'M3': 'Modes'}


def _laid_out_size(w: QWidget) -> QSize:
    """The size a widget really takes: its sizeHint, clamped to its minimum and maximum size.

    A pill has a fixed height that can be larger than its sizeHint; sizing the row by the hint alone cut off the
    pill's bottom edge (LC-45).
    """
    return w.sizeHint().expandedTo(w.minimumSize()).boundedTo(w.maximumSize())


class _FlowContainer(QWidget):
    """Host widget for wrapped FlowLayout items that ignores hidden widgets and preserves wrapped height."""

    def __init__(self, spacing: int = 6, margins: tuple[int, int, int, int] = (0, 0, 0, 0), parent=None):
        super().__init__(parent)
        self._spacing = spacing
        self._margins = margins
        self._items: list[QWidget] = []
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def addWidget(self, w: QWidget) -> None:
        w.setParent(self)
        self._items.append(w)
        self.updateGeometry()

    def hasHeightForWidth(self) -> bool:
        return True

    def _arrange_items(self, width: int, *, move: bool) -> int:
        left, top, right, bottom = self._margins
        avail = max(1, width - left - right)
        x, y, line_h = 0, 0, 0
        for w in self._items:
            if w.isHidden():
                continue
            hint = _laid_out_size(w)
            if x > 0 and x + hint.width() > avail:
                x = 0
                y += line_h + self._spacing
                line_h = 0
            if move:
                w.setGeometry(QRect(QPoint(left + x, top + y), hint))
            x += hint.width() + self._spacing
            line_h = max(line_h, hint.height())
        return top + y + line_h + bottom

    def heightForWidth(self, width: int) -> int:
        return self._arrange_items(max(1, width), move=False)

    def sizeHint(self) -> QSize:
        w = self.width() if self.width() > 24 else 320
        min_w = max((item.minimumSizeHint().width() for item in self._items if not item.isHidden()), default=80)
        return QSize(min_w + self._margins[0] + self._margins[2], self.heightForWidth(w))

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._arrange_items(self.width(), move=True)
        self.updateGeometry()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._arrange_items(self.width(), move=True)
        self.updateGeometry()

    def event(self, ev) -> bool:
        res = super().event(ev)
        if ev.type() in (QEvent.LayoutRequest, QEvent.ChildAdded, QEvent.ChildRemoved):
            if self.width() > 0:
                self._arrange_items(self.width(), move=True)
            self.updateGeometry()
        return res


class _ActionTree(QTreeWidget):
    """QTreeWidget tall enough to display all collapsed top-level groups cleanly."""

    def sizeHint(self) -> QSize:
        return QSize(200, 156)


class _InspectorBody(QWidget):
    """Scrollable inspector body that reports its full wrapped height for any viewport width."""

    def sizeHint(self) -> QSize:
        lay = self.layout()
        if lay is not None and lay.hasHeightForWidth():
            w = self.width() if self.width() > 100 else 320
            return QSize(super().sizeHint().width(), lay.totalHeightForWidth(w))
        return super().sizeHint()

    def minimumSizeHint(self) -> QSize:
        lay = self.layout()
        if lay is not None and lay.hasHeightForWidth():
            w = self.width() if self.width() > 100 else 320
            return QSize(super().minimumSizeHint().width(), lay.totalHeightForWidth(w))
        return super().minimumSizeHint()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.updateGeometry()


class GKeyButton(QPushButton):
    """Single physical Logitech G13 keycap (G1..G22) with top G#/badge, center action, and bottom origin."""

    def __init__(self, key_number: int, row_index: int, col_index: int, parent=None):
        super().__init__(parent)
        self.key_number = key_number
        self.row_index = row_index
        self.col_index = col_index
        self._action_kind = ''
        self.setObjectName('G13Key')
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(48, 76)
        self.setMaximumHeight(86)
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

        self.action_label = _ElidedLabel('—', max_lines=2, align=Qt.AlignLeft | Qt.AlignVCenter)
        self.action_label.setObjectName('G13KeyAction')
        self.action_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)

        self.origin_label = _ElidedLabel('Empty', max_lines=1, align=Qt.AlignLeft | Qt.AlignVCenter)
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
        action_kind: str = '',
    ) -> None:
        self._action_kind = '' if (empty or removed) else action_kind
        self.action_label.setText(text)
        self.action_label.setProperty('empty', 'true' if empty else 'false')
        self.origin_label.setText(origin_text)
        self.origin_label.setProperty('originTone', origin_tone)
        self.badge_label.setText(badge)
        self.badge_label.setProperty('badgeTone', badge_tone)
        self.setToolTip(f'G{self.key_number}: {text} ({origin_text})' if not empty else f'G{self.key_number}: Empty')
        self.setProperty('selected', 'true' if selected else 'false')
        self.setProperty('staged', 'true' if staged else 'false')
        self.setProperty('unavailable', 'true' if unavailable else 'false')
        self.setProperty('removed', 'true' if removed else 'false')
        for w in (self, self.action_label, self.origin_label, self.badge_label):
            _repolish(w)
        self.action_label.update()
        self.origin_label.update()
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        stripe = _ACTION_TYPE_COLORS.get(self._action_kind)
        if stripe:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(stripe))
            p.drawRoundedRect(QRect(3, 1, max(0, self.width() - 6), 3), 1, 1)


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


class PageNameDialog(QDialog):
    """Rename one M-page for every job, or for one main job only (framework 1.2.3 `pages`)."""

    def __init__(self, parent, bank: str, main_job: str, shared_name: str, job_name: str):
        super().__init__(parent)
        self.setWindowTitle(f'Rename {bank}')
        self.setMinimumWidth(420)
        self.bank, self.main_job = bank, main_job
        self._names = {'shared': shared_name or '', 'all': job_name or ''}
        self.result_edit: controls_edit.PageNameEdit | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(12)
        lay.addWidget(widgets.label(f'Rename {bank}', 'SectionTitle'))
        lay.addWidget(widgets.label(
            'The name shows on the G13 overlay and in the chat line when you change page. Up to 12 characters.',
            'Caption', wrap=True))

        self.every_radio = QRadioButton('Every job')
        self.job_radio = QRadioButton(f'Only {main_job} (all subjobs)')
        group = QButtonGroup(self)
        group.addButton(self.every_radio)
        group.addButton(self.job_radio)
        lay.addWidget(self.every_radio)
        lay.addWidget(self.job_radio)

        self.name_input = QLineEdit()
        self.name_input.setMaxLength(controls_edit.PAGE_NAME_MAX)
        self.name_input.setPlaceholderText(f'e.g. {_DEFAULT_BANK_NAMES.get(bank, "Combat")}')
        lay.addWidget(self.name_input)
        self.hint = widgets.label('', 'Caption', wrap=True)
        lay.addWidget(self.hint)
        self.error = widgets.label('', 'Caption', wrap=True)
        self.error.setStyleSheet(f'color: {theme.WARNING};')
        self.error.hide()
        lay.addWidget(self.error)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setProperty('kind', 'primary')
        self.reset_btn = buttons.addButton('Remove name', QDialogButtonBox.ResetRole)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        self.reset_btn.clicked.connect(self._remove)
        lay.addWidget(buttons)

        (self.job_radio if job_name else self.every_radio).setChecked(True)
        group.buttonToggled.connect(lambda *_: self._sync())
        self._sync()

    def showEvent(self, event):
        theme.dark_title_bar(self)
        super().showEvent(event)

    def scope(self) -> str:
        return 'all' if self.job_radio.isChecked() else 'shared'

    def _sync(self) -> None:
        scope = self.scope()
        self.name_input.setText(self._names[scope])
        self.reset_btn.setEnabled(bool(self._names[scope]))
        if scope == 'all':
            shared = self._names['shared']
            self.hint.setText(f'Without a name here, {self.main_job} uses the every-job name'
                              + (f' ({shared}).' if shared else ' (none yet, so it shows just ' + self.bank + ').'))
        else:
            job = self._names['all']
            self.hint.setText(f'{self.main_job} has its own name ({job}), which keeps winning on {self.main_job}.'
                              if job else 'Jobs with their own name for this page keep it.')
        self.error.hide()

    def _save(self) -> None:
        name = controls_edit.validate_page_name(self.name_input.text())
        if isinstance(name, Refusal):
            self.error.setText(name.reason)
            self.error.show()
            return
        self.result_edit = controls_edit.PageNameEdit(self.scope(), self.main_job if self.scope() == 'all' else '',
                                                      self.bank, name)
        self.accept()

    def _remove(self) -> None:
        self.result_edit = controls_edit.PageNameEdit(self.scope(), self.main_job if self.scope() == 'all' else '',
                                                      self.bank, None)
        self.accept()


class G13Page(Page):
    title = 'G13 Controls'
    key = 'g13'

    def __init__(
        self,
        ctx,
        *,
        reader=None,
        poll_interval_ms: int = 1000,
        show_multibox: bool | None = None,
        lgs_profiles_dir: str | None = None,
    ):
        super().__init__(ctx)
        self._reader = reader or framework_read.read
        self._show_multibox = SHOW_MULTIBOX_CONTROLS if show_multibox is None else bool(show_multibox)
        self._lgs_profiles_dir = lgs_profiles_dir
        self._profiles: list[controls_edit.ProfileInfo] = []
        self._active_profile: controls_edit.ProfileInfo | None = None
        self._lgs_profiles: list[lgs_profile.LgsProfileInfo] = []
        self._active_lgs_profile: lgs_profile.LgsProfileInfo | None = None
        self._committed_controls: dict = {'shared': {}, 'jobs': {}}
        self._staged_edits: dict[tuple[str, str, str, str, int], controls_edit.KeyEdit] = {}
        self._staged_lgs_edits: dict[tuple[str, int], str | None] = {}
        self._committed_page_names: dict = {'shared': {}, 'jobs': {}}   # framework 1.2.3 M-page names
        self._staged_page_names: dict[tuple[str, str, str], controls_edit.PageNameEdit] = {}
        self._page_names_ok = False      # installed framework reads `pages` and Nexus owns Controls.lua
        # LC-46 part 2: saved "Controls start on" (Settings.lua, framework 1.2.4 reader). None = not offered.
        self._startup: dict | None = None
        self._legacy_live: dict | None = None
        self._supported_addon_ops: set[str] = set()
        self._supported_features: set[str] = set()   # contract v1.3: Tier 1 IDs the installed framework runs
        self._mode_orders: dict = {}                 # contract v1.4: {JOB: {Mode: [values]}} from the reader
        self._enchant_items: tuple = ()              # contract v1.4: names from enchantment.allowed_items
        self._bank = 'M1'
        self._selected_key: int | None = 1
        self._manual_job_pick = False
        self._syncing_combos = False
        self._syncing_picked_combo = False
        self._tree_categories: list[g13_actions.ActionCategory] = []
        self._pending_apply: dict | None = None
        self._request_counter = 0
        self._last_saved_revision = ''
        self._last_commit_backup = ''
        self._load_error = ''
        self._lgs_save_notice = ''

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

        self.setup_keys_btn = widgets.button('Set up G13 keys…', on_click=self._setup_g13_keys,
                                             tooltip='Write the Windower keys that send G-key presses to GearSwap')
        self.controls_switch_btn = widgets.button('Turn Controls on', on_click=self._toggle_controls_live)
        self.controls_switch_btn.setEnabled(False)
        self.startup_check = QCheckBox('Controls start on')
        self.startup_check.setToolTip('Saved in Settings.lua. Controls starts on (or off) each time you log in, '
                                      'change main job or reload GearSwap.')
        self.startup_check.clicked.connect(self._on_startup_clicked)
        self.startup_check.hide()
        self.job_startup_label = widgets.label('', 'Caption')
        self.use_shared_startup_btn = widgets.button('Use the every-job setting', 'ghost', self._clear_job_startup)
        self.job_startup_box = _inline_pair(self.job_startup_label, self.use_shared_startup_btn)
        self.job_startup_box.hide()

        top_row = _FlowContainer(spacing=8)
        self.top_row = top_row
        top_row.addWidget(_inline_pair(widgets.label('Profile', 'Caption'), self.profile_combo))
        top_row.addWidget(self.enable_controls_btn)
        top_row.addWidget(_inline_pair(widgets.label('Main', 'Caption'), self.main_job_combo))
        top_row.addWidget(_inline_pair(widgets.label('Sub', 'Caption'), self.sub_job_combo))
        top_row.addWidget(self.reload_btn)
        top_row.addWidget(self.setup_keys_btn)
        top_row.addWidget(self.controls_switch_btn)
        top_row.addWidget(self.startup_check)
        top_row.addWidget(self.job_startup_box)
        top_row.addWidget(self.live_pill)
        self.layout_.addWidget(top_row)

        splitter = widgets.Splitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._build_board_pane())
        splitter.addWidget(self._build_inspector_pane())
        splitter.setStretchFactor(0, 13)
        splitter.setStretchFactor(1, 10)
        splitter.setSizes([560, 440])
        splitter.remember(self.ctx.settings, 'g13')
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
        card.setMinimumWidth(400)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(12, 12, 12, 12)
        cl.setSpacing(8)

        self.bank_buttons: dict[str, QPushButton] = {}
        bank_row = _FlowContainer(spacing=6)
        for bank in ('M1', 'M2', 'M3'):
            btn = widgets.pill(self._bank_label(bank), clickable=True)
            # Grow with the text size instead of a fixed 26 px, so 130% text isn't squeezed.
            btn.setMinimumHeight(26)
            btn.setMaximumHeight(_NO_MAX_HEIGHT)
            btn.setCheckable(True)
            btn.setChecked(bank == self._bank)
            btn.clicked.connect(lambda _c=False, b=bank: self.select_bank(b))
            self.bank_buttons[bank] = btn
            bank_row.addWidget(btn)
        self.rename_page_btn = widgets.button('Rename page…', 'ghost', self._rename_page)
        self.rename_page_btn.setEnabled(False)
        bank_row.addWidget(self.rename_page_btn)
        self.follow_live_check = QCheckBox('Follow live M-bank')
        self.follow_live_check.setChecked(True)
        bank_row.addWidget(self.follow_live_check)
        self.bank_row = bank_row
        cl.addWidget(bank_row)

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
        chl.setContentsMargins(6, 8, 6, 8)
        chl.setSpacing(8)

        grid = QGridLayout()
        grid.setHorizontalSpacing(4)
        grid.setVerticalSpacing(5)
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
        thumb_lay = QVBoxLayout(thumb)
        thumb_lay.setContentsMargins(0, 0, 0, 0)
        tl = _FlowContainer(spacing=6, margins=(8, 6, 8, 6))
        for chip_text in ('Stick', 'G23', 'G24'):
            chip = QLabel(chip_text)
            chip.setObjectName('G13ThumbChip')
            tl.addWidget(chip)
        tl.addWidget(widgets.label('Managed in Logitech Gaming Software', 'Caption'))
        thumb_lay.addWidget(tl)
        chl.addWidget(thumb)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet('QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }')
        scroll.setWidget(chassis)
        cl.addWidget(scroll, 1)

        legend = _FlowContainer(spacing=10)
        for color, caption in (
            (theme.GOLD, 'Weapon Skill'),
            (theme.ACCENT, 'Spell'),
            (theme.SUCCESS, 'Job Ability'),
            ('#A78BFA', 'GearSwap Mode'),
            (theme.WARNING, 'Item / Addon'),
            (theme.DANGER, 'Blocked override'),
        ):
            swatch = QFrame()
            swatch.setFixedSize(10, 10)
            swatch.setStyleSheet(f'background: {color}; border-radius: 2px;')
            legend.addWidget(_inline_pair(swatch, widgets.label(caption, 'Caption'), spacing=5))
        cl.addWidget(legend)

        self.board_hint = widgets.label(
            'Your Logitech profile sends g13_m1g1 to g13_m3g22 for the G-keys. Windower needs matching keys '
            '(Set up G13 keys… at the top).',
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

        tab_header = QWidget()
        tab_header.setStyleSheet(f'border-bottom: 1px solid {theme.BORDER}; background: transparent;')
        th_lay = QHBoxLayout(tab_header)
        th_lay.setContentsMargins(12, 8, 12, 8)
        th_lay.setSpacing(8)
        self.right_tabs = QTabBar()
        self.right_tabs.setExpanding(False)
        self.right_tabs.setDrawBase(False)
        self.right_tabs.addTab('Key Editor')
        self.right_tabs.addTab('In-Game Overlay')
        self.overlay_status_pill = widgets.pill('Overlay Off', '', clickable=True)
        self.overlay_status_pill.setToolTip('Open In-Game G13 Overlay settings')
        self.overlay_status_pill.clicked.connect(self.show_overlay_tab)
        th_lay.addWidget(self.right_tabs)
        th_lay.addStretch(1)
        th_lay.addWidget(self.overlay_status_pill)
        outer.addWidget(tab_header)

        self.right_stack = QStackedWidget()
        outer.addWidget(self.right_stack, 1)

        self.inspector_scroll = QScrollArea()
        self.inspector_scroll.setWidgetResizable(True)
        self.inspector_scroll.setFrameShape(QFrame.NoFrame)
        self.inspector_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.inspector_scroll.setStyleSheet('QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }')
        self.right_stack.addWidget(self.inspector_scroll)

        self._inspector_body = _InspectorBody()
        cl = QVBoxLayout(self._inspector_body)
        cl.setContentsMargins(12, 8, 12, 8)
        cl.setSpacing(4)
        self.inspector_scroll.setWidget(self._inspector_body)
        self.inspector_scroll.viewport().installEventFilter(self)

        self.drawer_title = widgets.label('M1 · G1', 'SectionTitle')
        self.drawer_sub = widgets.label('Select a key on the left to inspect or assign an action.', 'Caption', wrap=True)
        self.deselect_btn = widgets.button('Esc', 'ghost', lambda: self.select_key(None), tooltip='Deselect key (Esc)')
        self.deselect_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        head_text = QVBoxLayout()
        head_text.setSpacing(1)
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
        form.setVerticalSpacing(2)
        form.setColumnStretch(0, 1)
        form.setColumnStretch(1, 1)
        self.scope_combo = QComboBox()
        self.label_input = QLineEdit()
        self.label_input.setMaxLength(32)
        self.label_input.setMinimumWidth(70)
        self.label_input.setPlaceholderText('Auto from action')
        self.target_combo = QComboBox()
        for val, text in _TARGET_OPTIONS:
            self.target_combo.addItem(text, val)
        self.multibox_label = widgets.label('Character target (local or Send multibox)', 'Caption')
        self.multibox_combo = QComboBox()
        self.multibox_combo.setEditable(True)
        self.multibox_combo.addItem('This character (local)', '')
        self.multibox_combo.addItem('@others (all other boxes)', '@others')
        self.multibox_combo.addItem('@all (this character + others)', '@all')
        self.picked_value_label = widgets.label('Saved value', 'Caption')
        self.picked_value_combo = QComboBox()
        self.picked_value_combo.setEditable(False)
        self.lgs_profile_label = widgets.label('Logitech G13 profile', 'Caption')
        self.lgs_profile_combo = QComboBox()
        self.lgs_profile_combo.setEditable(False)
        for combo in (
            self.scope_combo, self.target_combo, self.multibox_combo,
            self.picked_value_combo, self.lgs_profile_combo,
        ):
            combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(8)
        for field_widget in (
            self.scope_combo, self.label_input, self.target_combo,
            self.multibox_combo, self.picked_value_combo, self.lgs_profile_combo,
        ):
            field_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            field_widget.setMinimumHeight(26)
            field_widget.setMinimumWidth(70)
        self.multibox_hint = widgets.label('Addon keys run on this character only.', 'Caption', wrap=True)
        self.multibox_hint.hide()
        self.lgs_hint = widgets.label(
            'Stored in your Logitech Gaming Software profile (not Controls.lua). Types "//findall " and stops — never presses Enter.',
            'Caption',
            wrap=True,
        )
        for w in (
            self.picked_value_label, self.picked_value_combo,
            self.lgs_profile_label, self.lgs_profile_combo, self.lgs_hint,
        ):
            w.hide()

        form.addWidget(widgets.label('Save scope', 'Caption'), 0, 0, 1, 2)
        form.addWidget(self.scope_combo, 1, 0, 1, 2)
        form.addWidget(widgets.label('Keycap label', 'Caption'), 2, 0)
        form.addWidget(widgets.label('In-game target', 'Caption'), 2, 1)
        form.addWidget(self.label_input, 3, 0)
        form.addWidget(self.target_combo, 3, 1)
        form.addWidget(self.multibox_label, 4, 0, 1, 2)
        form.addWidget(self.multibox_combo, 5, 0, 1, 2)
        form.addWidget(self.multibox_hint, 6, 0, 1, 2)
        form.addWidget(self.picked_value_label, 7, 0, 1, 2)
        form.addWidget(self.picked_value_combo, 8, 0, 1, 2)
        form.addWidget(self.lgs_profile_label, 9, 0, 1, 2)
        form.addWidget(self.lgs_profile_combo, 10, 0, 1, 2)
        form.addWidget(self.lgs_hint, 11, 0, 1, 2)
        cl.addLayout(form)

        self.multibox_label.setVisible(self._show_multibox)
        self.multibox_combo.setVisible(self._show_multibox)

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
        self.btn_flow = _FlowContainer(spacing=6)
        self.btn_flow.addWidget(self.update_meta_btn)
        self.btn_flow.addWidget(self.clear_key_btn)
        self.btn_flow.addWidget(self.block_btn)
        cl.addWidget(self.btn_flow)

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
        shl.setContentsMargins(10, 4, 10, 4)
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
        self.action_tree.setMinimumHeight(152)
        self.action_tree.setColumnCount(2)
        self.action_tree.setHeaderHidden(True)
        self.action_tree.setAlternatingRowColors(False)
        self.action_tree.setRootIsDecorated(True)
        self.action_tree.setIndentation(16)
        self.action_tree.header().setStretchLastSection(False)
        self.action_tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.action_tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        cl.addWidget(self.action_tree, 1)

        self.action_detail_box = QFrame()
        self.action_detail_box.setObjectName('G13ActionDetail')
        dbl = QVBoxLayout(self.action_detail_box)
        dbl.setContentsMargins(10, 4, 10, 4)
        dbl.setSpacing(2)
        self.action_detail_title = widgets.label('Action details', 'Caption', wrap=True)
        self.action_detail_title.setStyleSheet(f'color: {theme.TEXT}; font-weight: 600;')
        self.action_detail_desc = widgets.label(
            'Pick an action above to see what it does and assign it to the selected key.',
            'Caption',
            wrap=True,
        )
        dbl.addWidget(self.action_detail_title)
        dbl.addWidget(self.action_detail_desc)
        cl.addWidget(self.action_detail_box)

        self.overlay_scroll = self._build_overlay_pane()
        self.right_stack.addWidget(self.overlay_scroll)
        self.right_tabs.currentChanged.connect(self.right_stack.setCurrentIndex)
        self._sync_overlay_controls_from_settings()
        self._refresh_overlay_preview()

        return card

    def _build_overlay_pane(self) -> QScrollArea:
        """P23: Dedicated In-Game G13 Overlay settings & live unclipped preview panel."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet('QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }')

        body = QWidget()
        body.setMinimumWidth(0)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(14, 12, 14, 14)
        lay.setSpacing(10)

        self.overlay_enabled_cb = QCheckBox('Show overlay')
        self.overlay_enabled_cb.toggled.connect(lambda on: self._save_overlay_setting('g13_overlay', on))
        lay.addWidget(widgets.label('In-Game G13 Overlay', 'SectionTitle'))
        sub = widgets.label('All G13 overlay settings live here; drag position in Layout.', 'Caption', wrap=True)
        sub.setStyleSheet(f'color: {theme.MUTED}; background: transparent;')
        lay.addWidget(sub)
        lay.addWidget(self.overlay_enabled_cb)

        self.overlay_preview = G13Preview()
        self.overlay_stage = LiveOverlayStage(
            self.overlay_preview,
            title='Live Preview',
            on_place_in_layout=self._open_layout,
        )
        self.overlay_stage.setMinimumWidth(0)
        lay.addWidget(self.overlay_stage)

        # Size slider (70% to 150%)
        size_host = QWidget()
        size_host.setStyleSheet('background: transparent;')
        self.overlay_size_slider = QSlider(Qt.Horizontal)
        self.overlay_size_slider.setAccessibleName('G13 overlay size')
        self.overlay_size_slider.setRange(70, 150)
        self.overlay_size_slider.setMinimumWidth(90)
        self.overlay_size_readout = widgets.label('100%', 'Caption')
        self.overlay_size_readout.setFixedWidth(44)
        self.overlay_size_readout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.overlay_size_slider.valueChanged.connect(self._on_overlay_size_changed)
        size_lay = QHBoxLayout(size_host)
        size_lay.setContentsMargins(0, 0, 0, 0)
        size_lay.setSpacing(6)
        size_lay.addWidget(self.overlay_size_slider, 1)
        size_lay.addWidget(self.overlay_size_readout)
        lay.addWidget(SettingRow(
            'Overlay size',
            'Scales the in-game keypad and header cleanly with no clipped title.',
            size_host,
        ))

        # Style combo
        self.overlay_look_combo = QComboBox()
        self.overlay_look_combo.setAccessibleName('G13 overlay style')
        for val, text in small_addons.G13_LOOKS.items():
            self.overlay_look_combo.addItem(text, val)
        self.overlay_look_combo.currentIndexChanged.connect(
            lambda _i: self._save_overlay_setting('g13_overlay_look', self.overlay_look_combo.currentData()))
        lay.addWidget(SettingRow(
            'Style',
            'Draw 3D keycaps or a compact flat tile grid.',
            self.overlay_look_combo,
        ))

        # Theme combo
        self.overlay_theme_combo = QComboBox()
        self.overlay_theme_combo.setAccessibleName('G13 overlay theme')
        self.overlay_theme_combo.addItem('Follow app default', 'global')
        for tkey, look in overlay_look.themes().items():
            self.overlay_theme_combo.addItem(look['name'], tkey)
        self.overlay_theme_combo.currentIndexChanged.connect(
            lambda _i: self._save_overlay_setting('g13_overlay_theme', self.overlay_theme_combo.currentData()))
        lay.addWidget(SettingRow(
            'Theme',
            'Follow the app default or pick a custom look for the G13 overlay.',
            self.overlay_theme_combo,
        ))

        # Font combo
        self.overlay_font_combo = QComboBox()
        self.overlay_font_combo.setAccessibleName('G13 overlay font')
        self.overlay_font_combo.addItem('Follow app default', 'global')
        for fname in OVERLAY_FONTS:
            self.overlay_font_combo.addItem(fname, fname)
        self.overlay_font_combo.currentIndexChanged.connect(
            lambda _i: self._save_overlay_setting('g13_overlay_font', self.overlay_font_combo.currentData()))
        lay.addWidget(SettingRow(
            'Font',
            'Follow the app default or pick a font for keycap labels.',
            self.overlay_font_combo,
        ))

        # Color keys by action type
        self.overlay_stripes_cb = QCheckBox()
        self.overlay_stripes_cb.setAccessibleName('Color keys by action type')
        self.overlay_stripes_cb.toggled.connect(
            lambda on: self._save_overlay_setting('g13_overlay_stripes', on))
        lay.addWidget(SettingRow(
            'Color keys by action type',
            'Top color bar distinguishes WS, Spells, JAs, Modes, and Items.',
            self.overlay_stripes_cb,
        ))

        # Show recast countdowns
        self.overlay_recasts_cb = QCheckBox()
        self.overlay_recasts_cb.setAccessibleName('Show recast countdowns')
        self.overlay_recasts_cb.toggled.connect(
            lambda on: self._save_overlay_setting('g13_overlay_recasts', on))
        lay.addWidget(SettingRow(
            'Show recast countdowns',
            'Displays live remaining timers on cooling-down abilities and spells.',
            self.overlay_recasts_cb,
        ))

        # See-through slider (0% to 60%)
        see_host = QWidget()
        see_host.setStyleSheet('background: transparent;')
        self.overlay_see_through_slider = QSlider(Qt.Horizontal)
        self.overlay_see_through_slider.setAccessibleName('G13 overlay see-through')
        self.overlay_see_through_slider.setRange(0, 60)
        self.overlay_see_through_slider.setMinimumWidth(90)
        self.overlay_see_through_readout = widgets.label('0%', 'Caption')
        self.overlay_see_through_readout.setFixedWidth(44)
        self.overlay_see_through_readout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.overlay_see_through_slider.valueChanged.connect(self._on_overlay_see_through_changed)
        see_lay = QHBoxLayout(see_host)
        see_lay.setContentsMargins(0, 0, 0, 0)
        see_lay.setSpacing(6)
        see_lay.addWidget(self.overlay_see_through_slider, 1)
        see_lay.addWidget(self.overlay_see_through_readout)
        lay.addWidget(SettingRow(
            'See-through',
            'Adjusts overlay background opacity over the game screen.',
            see_host,
            divider=False,
        ))

        for ov_combo in (self.overlay_look_combo, self.overlay_theme_combo, self.overlay_font_combo):
            ov_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            ov_combo.setMinimumContentsLength(10)
            ov_combo.setMaximumWidth(175)

        self.overlay_reload_btn = widgets.button('Reload in game', on_click=self._reload_nexus_overlay)
        self._sync_overlay_reload_btn()
        lay.addLayout(widgets.hbox(None, self.overlay_reload_btn))
        lay.addStretch(1)
        scroll.setWidget(body)
        return scroll

    def show_overlay_tab(self) -> None:
        self.right_tabs.setCurrentIndex(1)

    def show_key_editor_tab(self) -> None:
        self.right_tabs.setCurrentIndex(0)

    def on_shown(self) -> None:
        self._sync_overlay_controls_from_settings()
        self._refresh_overlay_preview()

    def _open_layout(self) -> None:
        win = self.window()
        if hasattr(win, 'show_page'):
            win.show_page('layout')

    def _reload_nexus_overlay(self) -> None:
        self.ctx.bridge.addon('reload', windower.ADDON_NAME)
        self.status('Reloading VanadielNexus in game.')

    def _sync_overlay_reload_btn(self) -> None:
        if not hasattr(self, 'overlay_reload_btn'):
            return
        live = bool(getattr(self.ctx.bridge, 'connected', False))
        self.overlay_reload_btn.setEnabled(live)
        self.overlay_reload_btn.setToolTip('' if live else 'Needs the game running with the Nexus addon loaded')

    def _sync_overlay_controls_from_settings(self) -> None:
        s = self.ctx.settings
        values = overlay_look.read(s)

        on = s.get('g13_overlay') is True
        b = self.overlay_enabled_cb.blockSignals(True)
        self.overlay_enabled_cb.setChecked(on)
        self.overlay_enabled_cb.blockSignals(b)

        raw_size = s.get('g13_overlay_size')
        size_val = max(70, min(150, int(raw_size) if isinstance(raw_size, (int, float)) else 100))
        b = self.overlay_size_slider.blockSignals(True)
        self.overlay_size_slider.setValue(size_val)
        self.overlay_size_slider.blockSignals(b)
        self.overlay_size_readout.setText(f'{size_val}%')

        look_val = small_addons.choice(s, 'g13_overlay_look', small_addons.G13_LOOKS, 'keycaps')
        b = self.overlay_look_combo.blockSignals(True)
        self.overlay_look_combo.setCurrentIndex(max(0, self.overlay_look_combo.findData(look_val)))
        self.overlay_look_combo.blockSignals(b)

        theme_val = s.get('g13_overlay_theme') or 'global'
        b = self.overlay_theme_combo.blockSignals(True)
        self.overlay_theme_combo.setCurrentIndex(max(0, self.overlay_theme_combo.findData(theme_val)))
        self.overlay_theme_combo.blockSignals(b)

        font_val = s.get('g13_overlay_font') or 'global'
        b = self.overlay_font_combo.blockSignals(True)
        self.overlay_font_combo.setCurrentIndex(max(0, self.overlay_font_combo.findData(font_val)))
        self.overlay_font_combo.blockSignals(b)

        stripes = s.get('g13_overlay_stripes') is not False
        b = self.overlay_stripes_cb.blockSignals(True)
        self.overlay_stripes_cb.setChecked(stripes)
        self.overlay_stripes_cb.blockSignals(b)

        recasts = s.get('g13_overlay_recasts') is not False
        b = self.overlay_recasts_cb.blockSignals(True)
        self.overlay_recasts_cb.setChecked(recasts)
        self.overlay_recasts_cb.blockSignals(b)

        raw_see = s.get('g13_overlay_see_through')
        see_val = max(0, min(60, int(raw_see) if isinstance(raw_see, (int, float)) else values['overlay_see_through']))
        b = self.overlay_see_through_slider.blockSignals(True)
        self.overlay_see_through_slider.setValue(see_val)
        self.overlay_see_through_slider.blockSignals(b)
        self.overlay_see_through_readout.setText(f'{see_val}%')

    def _on_overlay_size_changed(self, value: int) -> None:
        self.overlay_size_readout.setText(f'{value}%')
        self._save_overlay_setting('g13_overlay_size', int(value))

    def _on_overlay_see_through_changed(self, value: int) -> None:
        self.overlay_see_through_readout.setText(f'{value}%')
        self._save_overlay_setting('g13_overlay_see_through', int(value))

    def _save_overlay_setting(self, key: str, value) -> None:
        self.ctx.settings.set(key, value)
        if hasattr(self.ctx, 'sync_small_addons'):
            self.ctx.sync_small_addons()
        if key in ('g13_overlay_size', 'g13_overlay_look') and hasattr(self.ctx, 'layouts') and self.ctx.layouts is not None:
            self.ctx.layouts.changed.emit()
        self._refresh_overlay_preview()

    def _refresh_overlay_preview(self) -> None:
        if not hasattr(self, 'overlay_preview'):
            return
        s = self.ctx.settings
        values = overlay_look.read(s)
        themes = overlay_look.themes()
        on = s.get('g13_overlay') is True
        self.overlay_status_pill.setText('Overlay ON' if on else 'Overlay Off')
        widgets.set_tone(self.overlay_status_pill, 'success' if on else '')

        tkey = s.get('g13_overlay_theme') or 'global'
        if tkey == 'global' or tkey not in themes:
            tkey = values['overlay_theme']
        look = themes.get(tkey, themes['nexus'])

        fkey = s.get('g13_overlay_font') or 'global'
        font_name = (s.get('overlay_font') or OVERLAY_FONTS[0]) if fkey == 'global' else fkey

        size_pct = self.overlay_size_slider.value()
        see_pct = self.overlay_see_through_slider.value()
        self.overlay_preview.g13_look = small_addons.choice(s, 'g13_overlay_look', small_addons.G13_LOOKS, 'keycaps')
        self.overlay_preview.stripes = s.get('g13_overlay_stripes') is not False
        self.overlay_preview.show_recasts = s.get('g13_overlay_recasts') is not False
        self.overlay_preview.set_style(look, size_pct, see_pct, font_name)
        self.overlay_stage.meta_pill.setText(f'{size_pct}% · {look["name"]}')

    def _wire_signals(self) -> None:
        self.profile_combo.currentIndexChanged.connect(self._on_profile_changed)
        self.main_job_combo.currentTextChanged.connect(self._on_job_combo_changed)
        self.sub_job_combo.currentIndexChanged.connect(self._on_job_combo_changed)
        self.scope_combo.currentIndexChanged.connect(self._on_scope_changed)
        self.picked_value_combo.currentIndexChanged.connect(self._on_picked_value_changed)
        self.lgs_profile_combo.currentIndexChanged.connect(self._on_lgs_profile_changed)
        self.installed_only_check.toggled.connect(self._rebuild_action_tree)
        self.search_input.textChanged.connect(self._on_search_changed)
        self.action_tree.itemClicked.connect(self._on_tree_item_clicked)
        self.action_tree.currentItemChanged.connect(self._on_tree_current_changed)
        self.ctx.windower_changed.connect(lambda _p: self.refresh())
        self.ctx.job_changed.connect(self._on_ctx_job_changed)
        self.ctx.inventory_changed.connect(self._refresh_unpack_actions)
        self.ctx.bridge.state_received.connect(self._on_game_state)
        self.ctx.bridge.connection_changed.connect(lambda _c: self._sync_overlay_reload_btn())
        QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self._on_escape)

    def eventFilter(self, obj, ev) -> bool:
        if hasattr(self, 'inspector_scroll') and obj is self.inspector_scroll.viewport():
            if ev.type() == QEvent.Resize:
                self.btn_flow.updateGeometry()
                self._inspector_body.updateGeometry()
        return super().eventFilter(obj, ev)

    def set_multibox_visible(self, visible: bool) -> None:
        """Toggle all Send multibox UI controls via one switch (CLAUDE-20261122-03)."""
        self._show_multibox = bool(visible)
        self._rebuild_action_tree()
        self._render_inspector()

    # ------------------------------------------------------------------
    # Refresh & Data Model
    # ------------------------------------------------------------------
    def refresh(self) -> None:
        """Reload installed profiles, Controls.lua, Logitech profiles, capabilities, and refresh UI."""
        self._profiles = controls_edit.discover_profiles(self.ctx.data_dir, self.ctx.windower_dir)
        self._refresh_lgs_profiles()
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

    def _refresh_lgs_profiles(self) -> None:
        self._lgs_profiles = lgs_profile.discover_lgs_profiles(self._lgs_profiles_dir)
        prev_path = self._active_lgs_profile.path if self._active_lgs_profile else ''
        self._syncing_combos = True
        try:
            self.lgs_profile_combo.clear()
            if not self._lgs_profiles:
                self.lgs_profile_combo.addItem('No Logitech G13 profile found', '')
                self._active_lgs_profile = None
            else:
                for prof in self._lgs_profiles:
                    suffix = ' (FFXI)' if prof.is_ffxi else ''
                    self.lgs_profile_combo.addItem(f'{prof.name}{suffix}', prof.path)
                idx = self.lgs_profile_combo.findData(prev_path) if prev_path else 0
                if idx < 0:
                    idx = 0
                self.lgs_profile_combo.setCurrentIndex(idx)
                sel_path = self.lgs_profile_combo.currentData()
                self._active_lgs_profile = next(
                    (p for p in self._lgs_profiles if p.path == sel_path),
                    self._lgs_profiles[0],
                )
        finally:
            self._syncing_combos = False

    def _on_lgs_profile_changed(self) -> None:
        if self._syncing_combos:
            return
        sel_path = self.lgs_profile_combo.currentData()
        self._active_lgs_profile = next((p for p in self._lgs_profiles if p.path == sel_path), None)
        self._render_all()

    def _on_profile_changed(self) -> None:
        if self._syncing_combos:
            return
        sel_id = self.profile_combo.currentData()
        self._active_profile = next((p for p in self._profiles if p.profile_id == sel_id), None)
        self._staged_edits.clear()
        self._staged_page_names.clear()
        self._pending_apply = None
        self._last_saved_revision = ''
        self._load_active_profile()

    def _load_active_profile(self) -> None:
        self._supported_addon_ops = controls_edit.installed_addon_ops_support(self.ctx.windower_dir)
        self._supported_features = framework_read.installed_features(self.ctx.windower_dir)
        self._committed_controls = {'shared': {}, 'jobs': {}}
        self._load_error = ''
        self._mode_orders, self._enchant_items = {}, ()
        self._committed_page_names = {'shared': {}, 'jobs': {}}
        self._page_names_ok = False
        self._startup = None
        self.enable_controls_btn.hide()

        prof = self._active_profile
        if prof is not None:
            if not prof.has_controls:
                self.enable_controls_btn.show()
            else:
                expected = {'profile_id': prof.profile_id, 'character': prof.character, 'server': prof.server}
                result = self._reader(prof.profile_dir, expected)
                resp = result.get('response') or {}
                if resp.get('ok'):
                    self._mode_orders = {job: dict((data or {}).get('mode_order') or {})
                                         for job, data in (resp.get('jobs') or {}).items()}
                    self._enchant_items = self._enchant_names(resp)
                if resp.get('ok') and 'controls' in resp:
                    self._committed_controls = controls_edit.controls_from_response(resp)
                    self._committed_page_names = controls_edit.page_names_from_response(resp)
                    self._page_names_ok = (prof.has_controls_provenance
                                           and controls_edit.page_names_supported(self.ctx.windower_dir))
                    self._supported_addon_ops = controls_edit.installed_addon_ops_support(self.ctx.windower_dir, resp)
                if resp.get('ok'):
                    self._startup = self._startup_from_response(resp)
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

    def _effective_lgs_keys(self) -> dict[tuple[str, int], str]:
        """Overlay staged Logitech typed-text edits atop the active LGS profile's assignments."""
        out = {
            bk: info['text']
            for bk, info in (self._active_lgs_profile.typed_text_keys if self._active_lgs_profile else {}).items()
        }
        for bk, text in self._staged_lgs_edits.items():
            if text is None:
                out.pop(bk, None)
            else:
                out[bk] = text
        return out

    def _legacy_label_for_key(self, key: int | None) -> str | None:
        if key is None or self._legacy_live is None:
            return None
        keys_list = (self._legacy_live.get('keys') or {}).get(self._bank, [])
        raw_lbl = str(keys_list[key - 1]) if 1 <= key <= len(keys_list) else ''
        return None if raw_lbl in ('--', '—', '') else raw_lbl

    def _refresh_unpack_actions(self) -> None:
        if 'unpack' in self._supported_features:
            self._rebuild_action_tree()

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
            include_multibox=self._show_multibox,
            supported_features=self._supported_features,
            mode_order=self._mode_orders.get((self._main_job() or '').upper()),
            enchant_items=self._enchant_items,
            inventory=self.ctx.character_inventory(char) if char else (),
        )
        self._populate_tree()

    def _enchant_names(self, response) -> tuple:
        """Item names for the closed `enchantment.allowed_items` list (IDs resolved through the item res)."""
        allowed = ((response.get('features') or {}).get('enchantment') or {}).get('allowed_items') or ()
        names = []
        items = None
        for entry in allowed:
            if isinstance(entry, str):
                names.append(entry)
                continue
            if items is None:
                try:
                    from ...core import item_res
                    items = item_res.items(self.ctx.windower_dir) or {}
                except (OSError, ValueError):
                    items = {}
            item = items.get(entry)
            if item is not None and getattr(item, 'en', ''):
                names.append(item.en)
        return tuple(dict.fromkeys(names))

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
                f'Showing {main} and /{sub} actions (grouped under Subjob (/{sub})). '
                f'Switch Save scope to {main}/{sub} to keep a key for /{sub} only.'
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
        self._sync_startup_switch()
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
        relabelled = False
        for bank, btn in self.bank_buttons.items():
            btn.setChecked(bank == self._bank)
            text = self._bank_label(bank)
            if btn.text() != text:
                btn.setText(text)
                relabelled = True
        if relabelled and hasattr(self, 'bank_row'):
            self.bank_row.updateGeometry()
        self.rename_page_btn.setEnabled(self._page_names_ok)
        if self._page_names_ok:
            self.rename_page_btn.setToolTip(f'Give {self._bank} a name for every job or just {self._main_job()}')
        elif self._active_profile is not None and self._active_profile.has_controls:
            self.rename_page_btn.setToolTip('Update the GearSwap framework (1.2.3 or newer) to rename pages')
        else:
            self.rename_page_btn.setToolTip('Pick a profile with a Nexus Controls.lua to rename pages')

        eff = self._effective_controls()
        lgs_keys = self._effective_lgs_keys()
        main = self._main_job()
        sub = self._sub_job()
        char = self._active_profile.character if self._active_profile else ''
        has_managed_keys = bool(eff.get('shared') or eff.get('jobs'))
        legacy = None if has_managed_keys or self._active_profile or self._staged_lgs_edits else self._legacy_live_keys()
        self._legacy_live = legacy

        if legacy is not None:
            keys_list = (legacy.get('keys') or {}).get(self._bank, [])
            preview_keys = {}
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
                if not is_empty:
                    preview_keys[k] = (raw_lbl, '')
            if hasattr(self, 'overlay_preview'):
                who = str(legacy.get('character') or char or 'Preview')
                job_txt = str(legacy.get('job') or main)
                self.overlay_preview.set_board_context(self._bank_label(self._bank), f'{who} · {job_txt}', preview_keys)
            return

        preview_keys = {}
        for k, btn in self.key_buttons.items():
            res = controls_edit.resolve_controls_key(eff, main, sub, self._bank, k)
            is_ctrl_staged = any(
                ed.bank == self._bank and ed.key == k for ed in self._staged_edits.values()
            )
            lgs_text = lgs_keys.get((self._bank, k))
            is_lgs_staged = (self._bank, k) in self._staged_lgs_edits
            is_staged = is_ctrl_staged or is_lgs_staged
            entry = res.entry
            if entry is None:
                if lgs_text is not None:
                    lgs_lbl = 'FindAll…' if lgs_text == g13_actions.FINDALL_TYPED_TEXT else lgs_text.strip()
                    btn.set_display(
                        text=lgs_lbl,
                        origin_text='Logitech G13',
                        origin_tone='shared',
                        selected=(self._selected_key == k),
                        staged=is_staged,
                        badge='●' if is_staged else '⌨',
                        badge_tone='gold' if is_staged else 'accent',
                        action_kind=_action_kind(None, lgs_text),
                    )
                    preview_keys[k] = (lgs_lbl, _action_kind(None, lgs_text))
                    continue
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

            ok, reason = g13_actions.check_action_eligibility(
                entry,
                self.ctx.windower_dir,
                main_job=main,
                sub_job=sub,
                supported_addon_ops=self._supported_addon_ops,
                character_name=char,
            )
            args = entry.get('args') or []
            label = entry.get('label')
            op_id = str(args[0]) if entry.get('command') == 'addon' and args else ''
            if not label and entry.get('command') == 'addon' and args:
                if op_id in g13_actions.PICKED_ADDON_OPS and len(args) >= 2:
                    label = g13_actions.default_picked_label(op_id, str(args[1]))
                else:
                    info = g13_actions.addon_operation_info(op_id)
                    if info:
                        label = info['label']
            label = label or (args[0] if args else entry.get('command', ''))
            target_char = entry.get('target_character') or ''
            is_missing_picked = (
                not ok
                and entry.get('command') == 'addon'
                and op_id in g13_actions.PICKED_ADDON_OPS
                and 'not found' in reason.lower()
            )
            origin_tone = 'warning' if not ok else ('subjob' if res.origin == 'subjob' else ('shared' if res.origin == 'shared' else ''))
            if is_missing_picked:
                origin_text = 'Not found'
            elif not ok:
                origin_text = 'Unavailable'
            elif target_char:
                origin_text = f'{res.origin_label} → {target_char}'
            else:
                origin_text = res.origin_label
            badge = '●' if is_staged else ('!' if not ok else ('→' if target_char else ''))
            badge_tone = 'gold' if is_staged else ('warning' if not ok else ('accent' if target_char else ''))
            kind = _action_kind(entry)

            btn.set_display(
                text=str(label),
                origin_text=origin_text,
                origin_tone=origin_tone,
                selected=(self._selected_key == k),
                staged=is_staged,
                unavailable=not ok,
                badge=badge,
                badge_tone=badge_tone,
                action_kind=kind,
            )
            preview_keys[k] = (str(label), kind)

        if hasattr(self, 'overlay_preview'):
            who = char or ((getattr(self.ctx.bridge, 'state', {}) or {}).get('player_name') or 'Preview')
            job_txt = f'{main}/{sub}' if sub else main
            self.overlay_preview.set_board_context(self._bank_label(self._bank), f'{who} · {job_txt}', preview_keys)

    def _sync_picked_value_ui(self, entry: dict | None, char: str) -> None:
        is_picked = bool(
            entry
            and not entry.get('remove')
            and entry.get('command') == 'addon'
            and entry.get('args')
            and str(entry['args'][0]) in g13_actions.PICKED_ADDON_OPS
        )
        if not is_picked:
            self.picked_value_label.hide()
            self.picked_value_combo.hide()
            self._syncing_picked_combo = True
            try:
                self.picked_value_combo.clear()
            finally:
                self._syncing_picked_combo = False
            return

        op_id = str(entry['args'][0])
        info = g13_actions.addon_operation_info(op_id)
        value_label = info['value_label'] if info and info.get('value_label') else 'Saved value'
        self.picked_value_label.setText(value_label)

        saved_val = str(entry['args'][1]) if len(entry['args']) >= 2 else ''
        # Contract §11: re-read the list fresh each time a key is inspected/edited.
        found, live_values, _reason = g13_actions.picked_addon_value_status(
            op_id, saved_val, self.ctx.windower_dir, character_name=char,
        )

        self._syncing_picked_combo = True
        try:
            self.picked_value_combo.clear()
            if saved_val and not found:
                self.picked_value_combo.addItem(f'{saved_val} (not found)', ('missing', saved_val))
            for val in live_values:
                self.picked_value_combo.addItem(val, ('live', val))
            if not live_values and not saved_val:
                self.picked_value_combo.addItem('No saved entries found', ('empty', ''))

            if saved_val:
                target_idx = 0
                if found:
                    for i in range(self.picked_value_combo.count()):
                        data = self.picked_value_combo.itemData(i)
                        if isinstance(data, tuple) and data[0] == 'live' and data[1].casefold() == saved_val.casefold():
                            target_idx = i
                            break
                self.picked_value_combo.setCurrentIndex(target_idx)
        finally:
            self._syncing_picked_combo = False

        self.picked_value_label.show()
        self.picked_value_combo.show()

    def _on_picked_value_changed(self) -> None:
        if self._syncing_picked_combo or self._selected_key is None:
            return
        data = self.picked_value_combo.currentData()
        if not isinstance(data, tuple) or data[0] != 'live' or not data[1]:
            return
        val = str(data[1])
        eff = self._effective_controls()
        scope = self._scope()
        main = self._main_job()
        sub = self._sub_job()
        scoped = self._scoped_entry(eff, scope, main, sub, self._bank, self._selected_key)
        base = scoped or controls_edit.resolve_controls_key(eff, main, sub, self._bank, self._selected_key).entry
        if not base or base.get('command') != 'addon' or not base.get('args'):
            return
        op_id = str(base['args'][0])
        if op_id not in g13_actions.PICKED_ADDON_OPS:
            return
        old_val = str(base['args'][1]) if len(base['args']) >= 2 else ''
        old_default = g13_actions.default_picked_label(op_id, old_val)
        cur_label = str(base.get('label') or '')
        new_label = g13_actions.default_picked_label(op_id, val) if (not cur_label or cur_label == old_default) else cur_label
        updated = {
            'command': 'addon',
            'args': [op_id, val],
            'label': new_label,
        }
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

    def _render_inspector(self) -> None:
        k = self._selected_key
        eff = self._effective_controls()
        lgs_keys = self._effective_lgs_keys()
        main = self._main_job()
        sub = self._sub_job()
        scope = self._scope()
        char = self._active_profile.character if self._active_profile else ''
        self.block_btn.setEnabled(scope != 'shared' and k is not None)
        self.clear_key_btn.setEnabled(k is not None)

        self.multibox_label.setVisible(self._show_multibox)
        self.multibox_combo.setVisible(self._show_multibox)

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
            self.label_input.setEnabled(True)
            self.target_combo.setCurrentIndex(0)
            self.target_combo.setEnabled(True)
            self.multibox_combo.setCurrentIndex(0)
            self.multibox_combo.setEnabled(True)
            self.multibox_hint.hide()
            self._sync_picked_value_ui(None, char)
            self.lgs_profile_label.hide()
            self.lgs_profile_combo.hide()
            self.lgs_hint.hide()
            self.update_meta_btn.setEnabled(False)
            self._update_action_detail()
            return

        alias_name = f'g13_{self._bank.lower()}g{k}'
        self.drawer_title.setText(f'{self._bank} · G{k}')

        legacy_lbl = self._legacy_label_for_key(k)
        lgs_text = lgs_keys.get((self._bank, k))
        res = controls_edit.resolve_controls_key(eff, main, sub, self._bank, k)
        entry = res.entry

        if legacy_lbl is not None:
            self.drawer_sub.setText(f'Legacy live (read-only): {legacy_lbl} · alias {alias_name}')
        elif res.is_tombstone:
            self.drawer_sub.setText(f'Explicitly disabled in {res.origin_label} (alias {alias_name})')
        elif entry is not None:
            cmd = entry.get('command', '')
            args_list = list(entry.get('args') or ())
            lbl = entry.get('label') or (args_list[0] if args_list else cmd)
            if cmd == 'addon':
                op_id = str(args_list[0]) if args_list else ''
                info = g13_actions.addon_operation_info(op_id)
                if info and info.get('requires_value') and len(args_list) >= 2:
                    cmd_line = f"{info['title']}: {args_list[1]} ({info['addon_name']})"
                elif info:
                    cmd_line = f"{info['title']} ({info['addon_name']})"
                else:
                    cmd_line = op_id or 'Addon action'
            else:
                args_txt = ' '.join(str(a) for a in args_list)
                cmd_line = f'{cmd} {args_txt}'.strip()
            self.drawer_sub.setText(f'Active: {lbl} ({cmd_line}) · from {res.origin_label} · alias {alias_name}')
        elif lgs_text is not None:
            prof_name = self._active_lgs_profile.name if self._active_lgs_profile else 'No Logitech profile'
            self.drawer_sub.setText(f'Logitech G13 typed text: "{lgs_text}" (no Enter) · {prof_name}')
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
                character_name=char,
            )
            if not ok:
                warn_msg = reason
        if lgs_text is not None and entry is not None and not res.is_tombstone:
            overlap_note = 'This key also has a GearSwap Controls action; Logitech macro keys do not send the GearSwap alias unless cleared.'
            warn_msg = f'{warn_msg} {overlap_note}'.strip() if warn_msg else overlap_note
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
        is_lgs_only = bool(lgs_text is not None and (entry is None or res.is_tombstone))
        is_addon = bool(scoped and not scoped.get('remove') and scoped.get('command') == 'addon')
        has_action = bool(scoped and not scoped.get('remove'))
        self.update_meta_btn.setEnabled(has_action and not is_lgs_only)
        self.block_btn.setEnabled(scope != 'shared' and not is_lgs_only)

        self.label_input.setEnabled(not is_lgs_only)
        self.label_input.setText(str(scoped.get('label') or '') if has_action else '')
        args = list(scoped.get('args') or ()) if has_action else []
        tgt_val = args[1] if len(args) >= 2 and scoped.get('command') in ('ma', 'ja', 'ws', 'item', 'pet') else ''
        t_idx = self.target_combo.findData(tgt_val)
        self.target_combo.setCurrentIndex(max(0, t_idx))
        self.target_combo.setEnabled(
            not is_lgs_only and not is_addon and (not has_action or scoped.get('command') in ('ma', 'ja', 'ws', 'item', 'pet'))
        )

        mc_val = '' if is_addon else (str(scoped.get('target_character') or '') if has_action else '')
        show_readonly_existing = (not self._show_multibox) and bool(mc_val) and (not is_lgs_only)
        show_mc_row = self._show_multibox or show_readonly_existing
        self.multibox_label.setVisible(show_mc_row)
        self.multibox_combo.setVisible(show_mc_row)
        m_idx = self.multibox_combo.findData(mc_val)
        if m_idx >= 0:
            self.multibox_combo.setCurrentIndex(m_idx)
        else:
            self.multibox_combo.setEditText(mc_val)
        self.multibox_combo.setEnabled(self._show_multibox and not is_addon and not is_lgs_only)
        if show_readonly_existing:
            self.multibox_hint.setText(
                f'Kept from Controls.lua (read-only): targets {mc_val}. '
                'Editing label or target preserves it; assign a new action or Clear scope to make this key local.'
            )
            self.multibox_hint.show()
        elif self._show_multibox and is_addon:
            self.multibox_hint.setText('Addon keys run on this character only.')
            self.multibox_hint.show()
        else:
            self.multibox_hint.hide()

        self._sync_picked_value_ui(scoped if has_action else None, char)
        show_lgs = lgs_text is not None
        self.lgs_profile_label.setVisible(show_lgs)
        self.lgs_profile_combo.setVisible(show_lgs)
        self.lgs_hint.setVisible(show_lgs)

        self._update_action_detail()
        self.btn_flow.updateGeometry()
        self._inspector_body.updateGeometry()

    def _scoped_entry(self, controls_map: dict, scope: str, main: str, sub: str, bank: str, key: int) -> dict | None:
        if scope == 'shared':
            return (controls_map.get('shared') or {}).get(bank, {}).get(key)
        jnode = (controls_map.get('jobs') or {}).get(main) or {}
        if scope == 'all':
            return (jnode.get('all') or {}).get(bank, {}).get(key)
        return ((jnode.get('subjobs') or {}).get(sub) or {}).get(bank, {}).get(key)

    def _render_footer(self) -> None:
        prof = self._active_profile
        ctrl_staged = len(self._staged_edits) + len(self._staged_page_names)
        lgs_staged = len(self._staged_lgs_edits)
        staged_count = ctrl_staged + lgs_staged
        self.revert_btn.setEnabled(staged_count > 0)

        if staged_count > 0 and ctrl_staged == 0 and lgs_staged > 0:
            plural = '' if lgs_staged == 1 else 's'
            can_save_lgs = self._active_lgs_profile is not None
            self.save_btn.setEnabled(can_save_lgs)
            if can_save_lgs:
                self.footer_status.setText(
                    f'{lgs_staged} Logitech key change{plural} staged · saves to {self._active_lgs_profile.name}'
                )
                self.footer_status.setStyleSheet(f'color: {theme.GOLD}; font-weight: 600;')
            else:
                self.footer_status.setText('No Logitech G13 profile XML found to save FindAll key.')
                self.footer_status.setStyleSheet(f'color: {theme.WARNING};')
            return

        if prof is None:
            self.footer_status.setStyleSheet('')
            self.footer_status.setText(
                self._lgs_save_notice or 'Preview mode — install a PlayerSystem profile to save Controls edits live.'
            )
            self.save_btn.setEnabled(False)
            return
        if not prof.has_controls:
            self.footer_status.setStyleSheet('')
            self.footer_status.setText(
                self._lgs_save_notice or "Click 'Create Controls.lua' above to enable G13 key editing for this profile."
            )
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
            self.footer_status.setText(f'{staged_count} change{plural} staged · not saved yet')
            self.footer_status.setStyleSheet(f'color: {theme.GOLD}; font-weight: 600;')
        else:
            self.footer_status.setStyleSheet('')
            if self._lgs_save_notice:
                self.footer_status.setText(self._lgs_save_notice)
                self.undo_reject_btn.hide()
                return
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
        if self.controls_switch_btn.text() != 'Switching…' or not (live and live.fresh):
            self._sync_controls_switch(live if live and live.fresh else None)
        elif live.controls != getattr(self, '_last_live_controls', None):
            self._sync_controls_switch(live)
        self._last_live_controls = bool(live.controls) if live and live.fresh else None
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

        total_staged = len(self._staged_edits) + len(self._staged_page_names) + len(self._staged_lgs_edits)
        if total_staged:
            self.live_pill.setText(f'{total_staged} Staged · Unsaved')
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
    def _bank_label(self, bank: str) -> str:
        """Text on an M-bank pill, e.g. 'M1 · Combat' (just 'M1' when the page has no name)."""
        if getattr(self, '_page_names_ok', False):
            name = controls_edit.resolve_page_name(self._effective_page_names(), self._main_job(), bank)
        else:
            name = (getattr(self, '_bank_names', None) or _DEFAULT_BANK_NAMES).get(bank, '')
        return f'{bank} · {name}' if name else bank

    def _effective_page_names(self) -> dict:
        """Saved page names with the staged renames laid over them."""
        names = {'shared': dict(self._committed_page_names.get('shared') or {}),
                 'jobs': {j: dict(v) for j, v in (self._committed_page_names.get('jobs') or {}).items()}}
        for edit in self._staged_page_names.values():
            bucket = names['shared'] if edit.scope == 'shared' else names['jobs'].setdefault(edit.main_job, {})
            if edit.name is None:
                bucket.pop(edit.bank, None)
            else:
                bucket[edit.bank] = edit.name
        return names

    def _rename_page(self) -> None:
        if not self._page_names_ok:
            return
        names = self._effective_page_names()
        main = self._main_job()
        dlg = PageNameDialog(self, self._bank, main, (names.get('shared') or {}).get(self._bank, ''),
                             ((names.get('jobs') or {}).get(main) or {}).get(self._bank, ''))
        if dlg.exec() != QDialog.Accepted or dlg.result_edit is None:
            return
        edit = dlg.result_edit
        key = (edit.scope, edit.main_job, edit.bank)
        committed = (self._committed_page_names.get('shared') or {}).get(edit.bank) if edit.scope == 'shared' else (
            (self._committed_page_names.get('jobs') or {}).get(edit.main_job) or {}).get(edit.bank)
        if committed == edit.name:
            self._staged_page_names.pop(key, None)   # back to what is saved: nothing to stage
        else:
            self._staged_page_names[key] = edit
        self._lgs_save_notice = ''
        self._render_all()

    def _live_for_profile(self):
        prof = self._active_profile
        live = controls_edit.read_live_state(prof.profile_dir) if prof else None
        return live if live and live.fresh else None

    def _sync_controls_switch(self, live) -> None:
        btn = self.controls_switch_btn
        if live is None:
            btn.setEnabled(False)
            btn.setText('Turn Controls on')
            btn.setToolTip('Log in on this character to switch Controls on or off from here.')
            return
        btn.setEnabled(True)
        btn.setText('Turn Controls off' if live.controls else 'Turn Controls on')
        btn.setToolTip('Switches the G-keys on or off in game right now. It lasts until you change main job '
                       'or reload GearSwap.')

    def _toggle_controls_live(self) -> None:
        live = self._live_for_profile()
        if live is None:
            self._sync_controls_switch(None)
            return
        turn_on = not live.controls
        if controls_edit.send_controls_switch(self.ctx.bridge, live, turn_on):
            self.controls_switch_btn.setText('Switching…')
            self.controls_switch_btn.setEnabled(False)
        else:
            self.warn_label.setText('Could not reach the game for this character.')
            self.warn_banner.show()

    # --- LC-46 part 2: saved "Controls start on" -------------------------------
    def _startup_from_response(self, resp: dict) -> dict | None:
        """The saved switch as the 1.2.4 reader reports it, or None when it can't be offered: the bundled reader
        is older, or the installed framework (before 1.2.3) doesn't read the setting at startup."""
        if not isinstance(resp.get('controls_enabled'), bool):
            return None
        if not controls_edit.page_names_supported(self.ctx.windower_dir):
            return None
        targets = (resp.get('settings_edit_targets') or {}).get('jobs') or {}
        return {'shared': resp['controls_enabled'],
                'jobs': {job: bool((d or {}).get('controls_enabled')) for job, d in (resp.get('jobs') or {}).items()},
                'own': {job for job, d in targets.items() if (d or {}).get('controls_span')}}

    def _sync_startup_switch(self) -> None:
        startup = self._startup
        self.startup_check.setVisible(startup is not None)
        if startup is None:
            self.job_startup_box.hide()
            return
        self.startup_check.setChecked(startup['shared'])
        job = self._main_job()
        if job in startup['own'] and job in startup['jobs']:
            state = 'on' if startup['jobs'][job] else 'off'
            self.job_startup_label.setText(f'{job} has its own setting: starts {state}.')
            self.use_shared_startup_btn.setToolTip(f"Remove {job}'s own setting from Settings.lua, so {job} "
                                                   'follows Controls start on like every other job.')
            self.job_startup_box.show()
        else:
            self.job_startup_box.hide()

    def _on_startup_clicked(self, checked: bool) -> None:
        self._save_startup(settings_edit.SettingsEdit('controls_enabled', value=bool(checked)),
                           f'Saved: Controls starts {"on" if checked else "off"} when you log in or reload GearSwap.')

    def _clear_job_startup(self) -> None:
        job = self._main_job()
        self._save_startup(settings_edit.SettingsEdit('controls_enabled', job=job, value=None),
                           f'Saved: {job} now follows Controls start on.')

    def _save_startup(self, edit, done_text: str) -> bool:
        prof = self._active_profile
        if prof is None or self._startup is None:
            return False
        plan = settings_edit.plan_settings_edits(prof, [edit], install_dir=self.ctx.data_dir,
                                                 windower_dir=self.ctx.windower_dir, server=prof.server,
                                                 reader=self._reader)
        if isinstance(plan, Refusal):
            self.warn_label.setText(plan.reason)
            self.warn_banner.show()
            self._sync_startup_switch()
            return False
        try:
            settings_edit.commit_settings_edit(plan, os.path.join(self.ctx.data_dir, 'framework_journal'),
                                               reader=self._reader)
        except (WriterRefused, WriteFailed) as error:
            self.warn_label.setText(str(error))
            self.warn_banner.show()
            self._sync_startup_switch()
            return False
        self._load_active_profile()
        self.status(done_text + ' Turn Controls on/off above still changes it for now only.')
        return True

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
        self.action_tree.setCurrentItem(None)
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
            if main in _ALL_JOBS and (not sub or sub in _ALL_JOBS) and self._sub_job() != sub:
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
        self._lgs_save_notice = ''
        if self._staged_lgs_edits.get((self._bank, self._selected_key)) is not None:
            self._staged_lgs_edits.pop((self._bank, self._selected_key), None)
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

    def _stage_lgs_edit(self, text: str | None) -> None:
        if self._selected_key is None:
            self._selected_key = 1
        self._lgs_save_notice = ''
        if text is not None:
            dedupe_key = (self._scope(), self._main_job(), self._sub_job(), self._bank, self._selected_key)
            self._staged_edits.pop(dedupe_key, None)
        self._staged_lgs_edits[(self._bank, self._selected_key)] = text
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
            legacy_lbl = self._legacy_label_for_key(self._selected_key)
            if legacy_lbl is not None:
                self.action_detail_title.setText(legacy_lbl)
                self.action_detail_desc.setText(
                    f'Full label for {self._bank} · G{self._selected_key} from legacy live controls (read-only).'
                )
                return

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
                custom_lbl = str(entry.get('label') or '').strip()
                if cmd == 'addon':
                    op_id = str(args[0]) if args else ''
                    info = g13_actions.addon_operation_info(op_id)
                    if info and info.get('requires_value') and len(args) >= 2:
                        val = str(args[1])
                        title = f"{info['title']}: {val}"
                        desc = f"{info['desc']} Selected: {val}."
                        if custom_lbl:
                            desc = f'Keycap label: "{custom_lbl}". {desc}'
                        self.action_detail_title.setText(title)
                        self.action_detail_desc.setText(desc)
                        return
                    if info:
                        title = custom_lbl if custom_lbl and custom_lbl != info['title'] else info['title']
                        desc = info['desc'] if title == info['title'] else f"{info['title']} — {info['desc']}"
                        self.action_detail_title.setText(title)
                        self.action_detail_desc.setText(desc)
                        return
                    self.action_detail_title.setText(custom_lbl or op_id or 'Addon action')
                    self.action_detail_desc.setText('Runs an addon command declared by the GearSwap framework.')
                    return
                match = self._find_spec_for_entry(cmd, args)
                if match is not None:
                    title = custom_lbl if custom_lbl and custom_lbl != match.title else match.title
                    desc = match.description if title == match.title else f'{match.title} · {match.description}'
                    self.action_detail_title.setText(title)
                    self.action_detail_desc.setText(desc)
                    return
                if custom_lbl or args or cmd:
                    self.action_detail_title.setText(custom_lbl or (str(args[0]) if args else cmd))
                    self.action_detail_desc.setText(f"{cmd} {' '.join(str(a) for a in args)}".strip())
                    return

            lgs_text = self._effective_lgs_keys().get((self._bank, self._selected_key))
            if lgs_text is not None:
                self.action_detail_title.setText(f'Typed Text: "{lgs_text}"')
                self.action_detail_desc.setText(
                    'Typed directly by Logitech Gaming Software (never presses Enter) so you can finish typing in FFXI chat.'
                )
                return

        self.action_detail_title.setText('Action details')
        self.action_detail_desc.setText('Pick an action above to see what it does and assign it to the selected key.')

    def _find_spec_for_entry(self, cmd: str, args: list) -> g13_actions.ActionSpec | None:
        arg0 = str(args[0]) if args else ''
        if cmd == 'ps.unpack' and arg0:
            return g13_actions.unpack_spec(arg0)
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
        if spec.kind == 'lgs_typed_text':
            text = spec.args[0] if spec.args else g13_actions.FINDALL_TYPED_TEXT
            self._stage_lgs_edit(text)
            return
        if spec.kind == 'unpack_input':
            name, accepted = QInputDialog.getText(self, 'Unpack', 'Pouch, quiver, or toolbag name')
            if not accepted:
                return
            name = name.strip()
            if not g13_actions.unpack_item_valid(name):
                self.warn_label.setText('Enter a valid pouch, quiver, or toolbag name.')
                self.warn_banner.show()
                return
            spec = g13_actions.unpack_spec(name)
        if spec.requires_value and len(spec.args) < 2:
            self.warn_label.setText(spec.description)
            self.warn_banner.show()
            return
        args = list(spec.args)
        if spec.supports_target and spec.default_target:
            args = [args[0], spec.default_target]
        action = {
            'command': spec.command,
            'args': args,
            'label': spec.label,
        }
        if spec.target_character and spec.supports_multibox and self._show_multibox:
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
            if self._show_multibox:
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
        k = self._selected_key
        eff = self._effective_controls()
        scoped = self._scoped_entry(eff, self._scope(), self._main_job(), self._sub_job(), self._bank, k)
        lgs_val = self._effective_lgs_keys().get((self._bank, k))
        if scoped is not None:
            self._stage_edit(None)
        elif lgs_val is not None:
            self._stage_lgs_edit(None)
        else:
            self._stage_edit(None)

    def _block_inherited_key(self) -> None:
        if self._selected_key is None or self._scope() == 'shared':
            return
        self._stage_edit({'remove': True})

    def revert_staged(self) -> None:
        self._staged_edits.clear()
        self._staged_page_names.clear()
        self._staged_lgs_edits.clear()
        self._lgs_save_notice = ''
        self._render_all()

    def _setup_g13_keys(self) -> None:
        windower = self.ctx.windower_dir or ''
        st = g13_keys.status(windower)
        if st['state'] == 'current' and st['exec_line']:
            QMessageBox.information(self, 'G13 keys', 'Your G13 keys are already set up in Windower.')
            return
        parts = ['Nexus will write scripts\\nexus-g13.txt in your Windower folder and load it from init.txt. '
                 'It sets the 66 G-key commands and the M1–M3 page keys for GearSwap Controls. '
                 'Your current files are backed up first, and the file is yours to edit afterwards.']
        if st['state'] == 'changed':
            parts.append('You edited nexus-g13.txt since Nexus wrote it. It will be replaced (a backup is kept).')
        if st['conflicts']:
            parts.append('These files also set G13 keys. Whichever loads last wins, so keep only one:\n  '
                         + '\n  '.join(st['conflicts']))
        parts.append('Set up G13 keys now?')
        if QMessageBox.question(self, 'Set up G13 keys', '\n\n'.join(parts)) != QMessageBox.Yes:
            return
        try:
            g13_keys.install(windower)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, 'G13 keys not set up', str(error))
            return
        QMessageBox.information(
            self, 'G13 keys set up',
            'Done. To use them now, type //exec nexus-g13.txt in game (or restart Windower). '
            'Turn on Controls with //gs c ps controls on.')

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
        has_ctrl = bool(self._staged_edits) or bool(self._staged_page_names)
        has_lgs = bool(self._staged_lgs_edits)
        if not has_ctrl and not has_lgs:
            return

        if has_ctrl:
            if prof is None:
                return
            self._supported_addon_ops = controls_edit.installed_addon_ops_support(self.ctx.windower_dir)
            plan = controls_edit.plan_controls_edits(
                prof,
                list(self._staged_edits.values()),
                install_dir=self.ctx.data_dir,
                windower_dir=self.ctx.windower_dir,
                server=prof.server,
                clear_subjob_overrides=self.clear_overrides_check.isChecked(),
                supported_addon_ops=self._supported_addon_ops,
                reader=self._reader,
                page_names=list(self._staged_page_names.values()) if self._page_names_ok else [],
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
            self._staged_page_names.clear()
            main = self._main_job()
            self._last_saved_revision = plan.revisions_after.get(main, '')

        if has_lgs:
            lgs_prof = self._active_lgs_profile
            if lgs_prof is None:
                if has_ctrl:
                    self._load_active_profile()
                self.warn_label.setText('No Logitech Gaming Software G13 profile was found.')
                self.warn_banner.show()
                return
            lgs_backup_dir = os.path.join(self.ctx.data_dir, 'lgs_backups')
            for (bank, key_num), text in list(self._staged_lgs_edits.items()):
                if text is None:
                    res = lgs_profile.clear_typed_text_key(
                        lgs_prof.path, bank, key_num, backup_dir=lgs_backup_dir,
                    )
                else:
                    res = lgs_profile.set_typed_text_key(
                        lgs_prof.path, bank, key_num, text, backup_dir=lgs_backup_dir,
                    )
                if isinstance(res, Refusal):
                    if has_ctrl:
                        self._load_active_profile()
                    self.warn_label.setText(res.reason)
                    self.warn_banner.show()
                    return
                self._staged_lgs_edits.pop((bank, key_num), None)
            self._refresh_lgs_profiles()
            if not has_ctrl:
                self._lgs_save_notice = f'Saved to Logitech G13 profile ({lgs_prof.name})'
                self._render_all()
                return

        self._load_active_profile()

        main = self._main_job()
        live = controls_edit.read_live_state(prof.profile_dir) if prof else None
        if live and live.fresh and live.main.upper() == main and self._last_saved_revision:
            self._request_counter = controls_edit.next_request_no()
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
