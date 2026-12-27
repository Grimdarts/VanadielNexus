"""Small building blocks shared by every page: buttons, pills, cards, toolbars and the dict-backed table."""
from PySide6.QtCore import QAbstractTableModel, QEvent, QModelIndex, QPoint, QRect, QSize, QSortFilterProxyModel, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLayout, QLineEdit, QProgressBar,
    QPushButton, QSlider, QSplitter, QSplitterHandle, QTableView, QVBoxLayout, QWidget,
)

from ..core import overlay_sizes
from . import theme

OVERLAY_SIZE_HINT = "100% matches the game's chat text."


class OverlaySizeSlider(QSlider):
    """60%–350% overlay size slider: arrows step 1, Page Up/Down step 10, double-click resets to 100%."""

    def __init__(self, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self.setRange(overlay_sizes.LOWEST, overlay_sizes.HIGHEST)
        self.setSingleStep(1)
        self.setPageStep(10)
        self.setValue(overlay_sizes.DEFAULT)
        self.setFocusPolicy(Qt.StrongFocus)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self.isEnabled():
            self.setValue(overlay_sizes.DEFAULT)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, event) -> None:
        lo, hi = self.minimum(), self.maximum()
        if lo < overlay_sizes.DEFAULT < hi and self.width() > 20:
            p = QPainter(self)
            frac = (overlay_sizes.DEFAULT - lo) / (hi - lo)
            tx = round(7 + frac * (self.width() - 14))
            cy = self.height() // 2
            p.setPen(QPen(QColor(theme.MUTED if self.isEnabled() else theme.FAINT), 1.5))
            p.drawLine(tx, cy - 6, tx, cy + 6)
            p.end()
        super().paintEvent(event)


class SizeReadout(QLineEdit):
    """The number beside an overlay size slider: click it, type a size and press Enter (Found 23)."""

    def __init__(self, slider: OverlaySizeSlider, parent=None):
        super().__init__(parent)
        self._slider = slider
        self.setAccessibleName(f"{slider.accessibleName() or 'Overlay size'}, percent")
        self.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.setMaxLength(5)
        self.setFixedSize(64, 30)
        self.setStyleSheet("padding: 0 5px;")     # "350%" has to fit at the largest text size
        self.setToolTip(f"Type a size from {slider.minimum()} to {slider.maximum()} and press Enter.")
        self._show(slider.value())
        slider.valueChanged.connect(self._show)
        self.editingFinished.connect(self._commit)
        slider.readout = self

    def _show(self, value: int) -> None:
        self.setText(f"{value}%")

    def _commit(self) -> None:
        typed = self.text().strip().rstrip("%").strip()
        if typed.isascii() and typed.isdigit():
            self._slider.setValue(max(self._slider.minimum(), min(self._slider.maximum(), int(typed))))
        self._show(self._slider.value())

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        QTimer.singleShot(0, self, self.selectAll)     # after the click has placed its cursor

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape:
            self._show(self._slider.value())
            self.selectAll()
            return
        super().keyPressEvent(event)


def button(text: str, kind: str = "", on_click=None, tooltip: str = "") -> QPushButton:
    """kind: '' (secondary), 'primary', 'ghost', 'danger'. DESIGN.md: one primary per screen."""
    b = QPushButton(text)
    if kind:
        b.setProperty("kind", kind)
    if tooltip:
        b.setToolTip(tooltip)
    if on_click:
        b.clicked.connect(on_click)
    b.setCursor(Qt.PointingHandCursor)
    return b


class FlowLayout(QLayout):
    """Lays widgets left to right and wraps onto new lines, so a long row of pills never widens the window."""

    def __init__(self, parent=None, spacing: int = 6):
        super().__init__(parent)
        self._items = []
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(spacing)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._arrange(QRect(0, 0, width, 0), move=False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._arrange(rect, move=True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            if not item.isEmpty():
                size = size.expandedTo(item.minimumSize())
        return size

    def line_width(self) -> int:
        """The width every visible item needs on one line."""
        widths = [item.sizeHint().width() for item in self._items if not item.isEmpty()]
        return sum(widths) + self.spacing() * max(0, len(widths) - 1)

    def _arrange(self, rect, move: bool) -> int:
        x, y, line = rect.x(), rect.y(), 0
        for item in self._items:
            if item.isEmpty():          # a hidden widget takes no room (and no spacing)
                continue
            hint = item.sizeHint()
            if x + hint.width() > rect.right() + 1 and line:
                x, y, line = rect.x(), y + line + self.spacing(), 0
            if move:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self.spacing()
            line = max(line, hint.height())
        return y + line - rect.y()


def pill(text: str, tone: str = "", clickable: bool = False):
    w = QPushButton(text) if clickable else QLabel(text)
    w.setProperty("pill", "true")
    set_tone(w, tone)
    if clickable:
        w.setCursor(Qt.PointingHandCursor)
    w.setFixedHeight(26)
    return w


def set_tone(widget, tone: str) -> None:
    widget.setProperty("tone", tone)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def label(text: str = "", role: str = "", wrap: bool = False) -> QLabel:
    lab = QLabel(text)
    if role:
        lab.setObjectName(role)  # PageTitle, SectionTitle, Caption
    lab.setWordWrap(wrap)
    return lab


def hbox(*widgets, spacing: int = 8, margins=(0, 0, 0, 0), stretch_at=None) -> QHBoxLayout:
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(*margins)
    for i, w in enumerate(widgets):
        if i == stretch_at:
            lay.addStretch(1)
        if w is None:
            lay.addStretch(1)
        elif isinstance(w, QWidget):
            lay.addWidget(w)
        else:
            lay.addLayout(w)
    return lay


class _GripHandle(QSplitterHandle):
    """A wide splitter handle with a visible grip bar that lights up on hover, so it is easy to find and drag."""

    def __init__(self, orientation, parent):
        super().__init__(orientation, parent)
        self.setAttribute(Qt.WA_Hover, True)
        self.setCursor(Qt.SplitVCursor if orientation == Qt.Vertical else Qt.SplitHCursor)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.ACCENT if self.underMouse() else theme.BORDER))
        r = self.rect()
        if self.orientation() == Qt.Vertical:
            bar = QRect(0, 0, min(64, r.width()), 4)
        else:
            bar = QRect(0, 0, 4, min(64, r.height()))
        bar.moveCenter(r.center())
        p.drawRoundedRect(bar, 2, 2)


class Splitter(QSplitter):
    """QSplitter with a 12 px handle and a grip bar (owner 2026-12-06: the default 5 px handle was hard to grab)."""

    HANDLE_PX = 12

    def __init__(self, orientation, parent=None):
        super().__init__(orientation, parent)
        self.setHandleWidth(self.HANDLE_PX)

    def createHandle(self):
        return _GripHandle(self.orientation(), self)

    # --- remembered divider (owner 2026-12-18: every divider keeps where the player left it) ---------------
    MIN_REST_PX = 120   # the other panes always keep at least this much room

    def remember(self, settings, key: str) -> "Splitter":
        """Save the last pane's size when the player drags a divider; put it back the first time it's shown.
        The last pane is the side panel (or the Hotkeys keyboard), so its size holds when the window size changes."""
        self._memory = (settings, f"divider_{key}")
        self._memory_restored = False
        self.splitterMoved.connect(self._save_divider)
        return self

    def _save_divider(self, *_args) -> None:
        sizes = self.sizes()
        if len(sizes) >= 2 and sizes[-1] > 0:
            settings, key = self._memory
            settings.set(key, sizes[-1])

    def restore_divider(self) -> None:
        memory = getattr(self, "_memory", None)
        sizes = self.sizes()
        total = sum(sizes)
        if memory is None or self._memory_restored or len(sizes) < 2 or total <= 0:
            return
        self._memory_restored = True
        settings, key = memory
        saved = settings.get(key)
        if not isinstance(saved, (int, float)) or saved <= 0:
            return
        last = int(min(saved, total - self.MIN_REST_PX))
        rest = sizes[:-1]
        rest_total = sum(rest) or 1
        room = total - last
        new = [max(1, round(room * s / rest_total)) for s in rest]
        new[-1] += room - sum(new)
        self.setSizes(new + [last])

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if getattr(self, "_memory", None) is not None and not self._memory_restored:
            # Wait one turn of the event loop so the splitter has its real size.
            QTimer.singleShot(0, self.restore_divider)


class ProgressCard(QFrame):
    """A gold progress bar with a label, a big value and a caption (REMA stage, JSE set, goals)."""

    def __init__(self, title: str, value: str, pct: float, caption: str = ""):
        super().__init__()
        self.setObjectName("Card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(6)
        lay.addWidget(label(title, "Caption"))
        big = label(value, "CardValue")
        if pct >= 100:
            theme.set_style(big, f"color: @GOLD@;")
        lay.addWidget(big)
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(int(max(0, min(100, pct))))
        bar.setTextVisible(False)
        lay.addWidget(bar)
        if caption:
            cap = label(caption, "Caption", wrap=True)
            lay.addWidget(cap)


class SearchToolbar(QWidget):
    """Search box with filters and actions beside it; in a narrow window the controls drop to a second line."""

    text_changed = Signal(str)

    def __init__(self, placeholder: str = "Search…", flow: bool = False, below: bool = False):
        """flow=True (Sets page, S5 2026-12-07): on their own line the controls also wrap, so at 130% text in a
        narrow window no button is cut off. below=True (Guide Upgrades, S40 P11): the controls always sit on their
        own line under the search box, left-aligned."""
        super().__init__()
        self.search = QLineEdit()
        self.search.setPlaceholderText(placeholder)
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(200)
        self.search.textChanged.connect(self.text_changed)
        self.controls = QWidget()
        self._flow = flow
        self.row = FlowLayout(self.controls, spacing=8) if flow else QHBoxLayout(self.controls)
        self.row.setContentsMargins(0, 0, 0, 0)
        self.row.setSpacing(8)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(8)
        self.grid.setVerticalSpacing(8)
        self.grid.addWidget(self.search, 0, 0)
        self._below = below
        if below:
            if not flow:
                self.row.addStretch(1)
            self.grid.addWidget(self.controls, 1, 0)
        else:
            self.grid.addWidget(self.controls, 0, 1)
        self.grid.setColumnStretch(0, 1)
        self._wrapped = False
        if flow:
            self.controls.installEventFilter(self)

    def add(self, *widgets) -> None:
        for w in widgets:
            if self._below and not self._flow:
                self.row.insertWidget(self.row.count() - 1, w)  # before the stretch that keeps them left
            else:
                self.row.addWidget(w)

    def eventFilter(self, obj, event):
        if obj is self.controls and event.type() == QEvent.LayoutRequest:
            self._place()      # a button was shown or hidden: the one-line width changed
        return False

    def resizeEvent(self, event):
        self._place()
        super().resizeEvent(event)

    def _place(self) -> None:
        if self._below:
            return
        needed = self.row.line_width() if self._flow else self.controls.sizeHint().width()
        wrap = self.width() < self.search.minimumWidth() + needed + 8
        if self._flow:
            # Beside the search box the controls keep one line; on their own line they may wrap.
            self.controls.setMinimumWidth(0 if wrap else needed)
        if wrap != self._wrapped:
            self._wrapped = wrap
            self.grid.removeWidget(self.controls)
            if wrap and self._flow:
                self.grid.addWidget(self.controls, 1, 0, 1, 2)
            elif wrap:
                self.grid.addWidget(self.controls, 1, 0, 1, 2, Qt.AlignRight)
            else:
                self.grid.addWidget(self.controls, 0, 1)


class EmptyState(QWidget):
    def __init__(self, title: str, detail: str = "", action: QPushButton = None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addStretch(1)
        t = label(title, "SectionTitle")
        t.setAlignment(Qt.AlignCenter)
        lay.addWidget(t)
        if detail:
            d = label(detail, "Caption", wrap=True)
            d.setAlignment(Qt.AlignCenter)
            lay.addWidget(d)
        if action:
            lay.addLayout(hbox(None, action, None))
        lay.addStretch(2)


# --- Tables -------------------------------------------------------------------
class Column:
    """key: dict key or callable(row) -> value. tone: callable(row) -> color hex for the text."""

    def __init__(self, title, key, width=None, align=Qt.AlignLeft, tone=None, stretch=False, tooltip=None, fit=None, fit_contents=False, icon=None):
        """fit: sample text the column is always wide enough to show in full at the current text size."""
        self.title, self.key, self.width, self.align = title, key, width, align
        self.tone, self.stretch, self.tooltip, self.fit = tone, stretch, tooltip, fit
        self.fit_contents = fit_contents
        self.icon = icon

    def value(self, row):
        v = self.key(row) if callable(self.key) else row.get(self.key, "")
        return "" if v is None else v


class DictTableModel(QAbstractTableModel):
    def __init__(self, columns):
        super().__init__()
        self.columns = columns
        self.rows = []

    def set_rows(self, rows) -> None:
        self.beginResetModel()
        self.rows = list(rows)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.columns)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        row, col = self.rows[index.row()], self.columns[index.column()]
        if role == Qt.DisplayRole:
            v = col.value(row)
            return f"{v:,}" if isinstance(v, int) and not isinstance(v, bool) else str(v)
        if role == Qt.UserRole:  # raw value for sorting
            return col.value(row)
        if role == Qt.TextAlignmentRole:
            return int(col.align | Qt.AlignVCenter)
        if role == Qt.ForegroundRole and col.tone:
            color = col.tone(row)
            return QColor(color) if color else None
        if role == Qt.DecorationRole and col.icon:
            return col.icon(row)
        if role == Qt.ToolTipRole:
            return col.tooltip(row) if col.tooltip else str(col.value(row)) or None
        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.columns[section].title
        if orientation == Qt.Horizontal and role == Qt.TextAlignmentRole:
            return int(self.columns[section].align | Qt.AlignVCenter)
        return None


class RowFilter(QSortFilterProxyModel):
    """Case-insensitive search across every column, plus an optional extra predicate."""

    def __init__(self):
        super().__init__()
        self.needle = ""
        self.predicate = None
        self.setSortRole(Qt.UserRole)

    def set_needle(self, text: str) -> None:
        self.needle = text.lower().strip()
        self.invalidate()

    def set_predicate(self, fn) -> None:
        self.predicate = fn
        self.invalidate()

    def filterAcceptsRow(self, source_row, source_parent):
        model = self.sourceModel()
        row = model.rows[source_row]
        if self.predicate and not self.predicate(row):
            return False
        if not self.needle:
            return True
        return any(self.needle in str(c.value(row)).lower() for c in model.columns)

    def lessThan(self, left, right):
        a, b = left.data(Qt.UserRole), right.data(Qt.UserRole)
        try:
            return a < b
        except TypeError:
            return str(a).lower() < str(b).lower()


class DataTable(QTableView):
    """A themed, sortable, searchable table of dicts. selected_row() returns the dict (or None).

    Every column divider can be dragged; the last column fills the rest of the window. When the table
    has a name and DataTable.store is set (the app's Settings), column widths are remembered.
    """

    row_activated = Signal(dict)
    store = None  # object with get(key) / set(key, value); set by the app at startup

    def __init__(self, columns, sort_column=None, name: str = ""):
        """sort_column: index to sort ascending by default; None keeps the order rows are given in."""
        super().__init__()
        self.name = name
        self.model_ = DictTableModel(columns)
        self.proxy = RowFilter()
        self.proxy.setSourceModel(self.model_)
        self.setModel(self.proxy)
        self.setSortingEnabled(True)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(36)
        hdr = self.horizontalHeader()
        hdr.setHighlightSections(False)
        hdr.setSectionResizeMode(QHeaderView.Interactive)
        hdr.setStretchLastSection(True)
        hdr.setMinimumSectionSize(48)
        for i, c in enumerate(columns):
            self.setColumnWidth(i, self._fit_width(c, c.width or (320 if c.stretch else 140)))
        if sort_column is None:
            hdr.setSortIndicator(-1, Qt.AscendingOrder)
        else:
            self.sortByColumn(sort_column, Qt.AscendingOrder)
        self.doubleClicked.connect(lambda idx: self.row_activated.emit(self._row_at(idx)))
        self._restore_widths()
        for i, column in enumerate(columns):
            if column.fit_contents:
                hdr.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        self._save_timer = QTimer(self, singleShot=True, interval=600)
        self._save_timer.timeout.connect(self._save_widths)
        hdr.sectionResized.connect(lambda *_a: self._save_timer.start())

    def _key(self) -> str:
        return f"columns:{self.name}"

    def _restore_widths(self) -> None:
        if not (self.name and DataTable.store):
            return
        widths = DataTable.store.get(self._key())
        if isinstance(widths, list) and len(widths) == self.model_.columnCount():
            for i, w in enumerate(widths[:-1]):  # the last column always fills the remaining space
                self.setColumnWidth(i, self._fit_width(self.model_.columns[i], int(w)))

    def _fit_width(self, column, width: int) -> int:
        if not column.fit:
            return width
        self.ensurePolished()  # the text size comes from the style sheet, applied at polish time
        # The text area is narrower than the column by the cell padding (scaled with text size) and frame.
        return max(width, self.fontMetrics().horizontalAdvance(column.fit) + self.fontMetrics().height() * 2 + 8)

    def _save_widths(self) -> None:
        if self.name and DataTable.store:
            DataTable.store.set(self._key(), [self.columnWidth(i) for i in range(self.model_.columnCount())])

    def set_rows(self, rows) -> None:
        keep = self.selected_row()
        self.model_.set_rows(rows)
        if keep is not None:
            self.select_row(keep)

    def _row_at(self, proxy_index):
        return self.model_.rows[self.proxy.mapToSource(proxy_index).row()]

    def selected_row(self):
        idx = self.selectionModel().selectedRows()
        return self._row_at(idx[0]) if idx else None

    def select_row(self, row) -> None:
        for i, r in enumerate(self.model_.rows):
            if r is row or (row.get("id") and r.get("id") == row.get("id")):
                proxy_idx = self.proxy.mapFromSource(self.model_.index(i, 0))
                if proxy_idx.isValid():
                    self.selectRow(proxy_idx.row())
                return

    def visible_count(self) -> int:
        return self.proxy.rowCount()
