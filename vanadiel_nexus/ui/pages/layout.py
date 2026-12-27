"""Layout: position-only overlay placement on a picture of the game screen, one layout per job.

    ┌ Job [SMN ▾] [Copy from ▾] ☑ Switch with my job ............ [Arrange in game] [Save] ┐
    │ ┌────────── game screen (drag boxes) ──────────┐  NEXUS OVERLAYS               (6)   │
    │ │  ┌Enemy target bar┐    ┌Info line┐           │   Enemy target bar       690, 54    │
    │ │  ┌Party Bars┐          ┌GearInfo┐            │  WINDOWER ADDONS             (14)   │
    │ │                                              │   ☑ GearInfo            1440, 690   │
    │ └──────── [Capture current] [Background…] ─────┘  X [   ] Y [   ]                    │
"""
from PySide6.QtCore import QRect, QRectF, QSize, Qt, Signal, QObject
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFrame, QGraphicsItem, QGraphicsRectItem, QGraphicsScene,
    QGraphicsSimpleTextItem, QGraphicsView, QHBoxLayout, QListWidget, QListWidgetItem, QMessageBox,
    QSizePolicy, QSpinBox, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QVBoxLayout, QWidget,
)

from ...core import overlays
from ...core.jobs import ALL_FFXI_JOBS
from .. import theme, widgets
from .base import Page

JOBS = [j for j in ALL_FFXI_JOBS if j != "All"]
SNAP = 8
COORDS_ROLE = Qt.UserRole + 1
GRID_STEP = 96

_LAYOUT_QSS = f"""
QListWidget#LayoutList {{
    background: transparent;
    border: none;
    outline: none;
}}
QListWidget#LayoutList::item {{
    padding: 5px 8px;
    border-radius: 6px;
    border: 1px solid transparent;
    color: @TEXT@;
}}
QListWidget#LayoutList::item:hover {{
    background: @SURFACE_2@;
}}
QListWidget#LayoutList::item:selected {{
    background: @ACCENT:0.12@;
    border: 1px solid @ACCENT:0.45@;
    color: @ACCENT@;
}}
QFrame#LayoutDivider {{
    background: @BORDER@;
    max-height: 1px;
}}
"""


def is_nexus_overlay(ov) -> bool:
    """True when an overlay belongs to Vana'diel Nexus rather than a third-party Windower addon."""
    return bool(ov and (ov.id.startswith("nexus.") or ov.addon.lower() == "vanadielnexus"))


class _Relay(QObject):
    moved = Signal(str)


class _OverlayRowDelegate(QStyledItemDelegate):
    """Paints a layout list row with its overlay name on the left and tabular X, Y coordinates on the right."""

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        coords = index.data(COORDS_ROLE) or ""
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        widget = opt.widget
        style = widget.style() if widget else None
        if not coords or style is None:
            super().paint(painter, option, index)
            return

        fm = opt.fontMetrics
        coord_w = fm.horizontalAdvance(coords) + 12
        full_text = opt.text
        opt.text = ""
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, widget)

        text_rect = style.subElementRect(QStyle.SE_ItemViewItemText, opt, widget)
        left_rect = QRect(text_rect.left(), text_rect.top(),
                          max(20, text_rect.width() - coord_w), text_rect.height())
        coord_rect = QRect(left_rect.right() + 4, text_rect.top(),
                           max(0, text_rect.right() - left_rect.right() - 4), text_rect.height())

        selected = bool(opt.state & QStyle.State_Selected)
        unchecked = index.data(Qt.CheckStateRole) == Qt.Unchecked
        painter.save()
        painter.setFont(opt.font)
        if selected:
            name_color = QColor(theme.ACCENT)
            coord_color = QColor(theme.ACCENT)
        elif unchecked:
            name_color = QColor(theme.MUTED)
            coord_color = QColor(theme.FAINT)
        else:
            name_color = QColor(theme.TEXT)
            coord_color = QColor(theme.FAINT)

        painter.setPen(name_color)
        elided = fm.elidedText(full_text, Qt.ElideRight, left_rect.width())
        painter.drawText(left_rect, Qt.AlignLeft | Qt.AlignVCenter, elided)

        painter.setPen(coord_color)
        painter.drawText(coord_rect, Qt.AlignRight | Qt.AlignVCenter, coords)
        painter.restore()

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:
        hint = super().sizeHint(option, index)
        return QSize(hint.width(), max(hint.height(), option.fontMetrics.height() + 12))


class OverlayBox(QGraphicsRectItem):
    """A draggable stand-in for one overlay window; its scene position is the window's top-left."""

    def __init__(self, oid: str, label: str, w: float, h: float, relay: _Relay, is_nexus: bool = False):
        super().__init__(0, 0, w, h)
        self.oid, self.label, self.relay, self.is_nexus = oid, label, relay, bool(is_nexus)
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable
                      | QGraphicsItem.ItemSendsGeometryChanges)
        self.text = QGraphicsSimpleTextItem(label, self)
        self.text.setBrush(QBrush(QColor(theme.TEXT)))
        font = QFont(theme.UI_FONT)
        font.setPixelSize(12)
        font.setWeight(QFont.DemiBold)
        self.text.setFont(font)
        self.text.setPos(6, 4)
        # The screen picture is scaled down to fit; keep the names readable at any zoom.
        self.text.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.shown = True
        self.restyle()

    def restyle(self) -> None:
        selected = self.isSelected()
        if self.is_nexus:
            if not self.shown:
                color = QColor(theme.ACCENT)
                color.setAlpha(110)
                fill = QColor(Qt.transparent)
                width, style = 1, Qt.DashLine
                text_color = QColor(theme.FAINT)
            elif selected:
                color = QColor(theme.ACCENT)
                fill = theme.tint(theme.ACCENT, 72)
                width, style = 2, Qt.SolidLine
                text_color = QColor(theme.TEXT)
            else:
                color = QColor(theme.ACCENT)
                fill = theme.tint(theme.ACCENT, 41)
                width, style = 1.5, Qt.SolidLine
                text_color = QColor(theme.TEXT)
            self.text.setText(self.label if self.shown else f"{self.label} (off)")
        else:
            if not self.shown:
                color = QColor(theme.LAYOUT_HIDDEN_OUTLINE)
                fill = QColor(Qt.transparent)
                width, style = 1, Qt.DashLine
                text_color = QColor(theme.FAINT)
            elif selected:
                color = QColor(theme.ACCENT)
                fill = theme.tint(theme.ACCENT, 56)
                width, style = 2, Qt.SolidLine
                text_color = QColor(theme.TEXT)
            else:
                color = QColor(theme.LAYOUT_OTHER_OUTLINE)
                fill = theme.tint(theme.MUTED, 31)
                width, style = 1, Qt.SolidLine
                text_color = QColor(theme.MUTED)
            self.text.setText(self.label if self.shown else f"{self.label} (off)")
        pen = QPen(color, width)
        pen.setCosmetic(True)
        pen.setStyle(style)
        self.setPen(pen)
        self.setBrush(QBrush(fill))
        self.text.setBrush(QBrush(text_color))
        self.setZValue(3 if selected else (1 if self.is_nexus else (0 if self.shown else -1)))

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemSelectedHasChanged:
            self.restyle()
        elif change == QGraphicsItem.ItemPositionHasChanged:
            self.relay.moved.emit(self.oid)
        return super().itemChange(change, value)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.scene().snap(self)


class ScreenScene(QGraphicsScene):
    def __init__(self):
        super().__init__()
        self.boxes = {}
        self.background = None
        self.screen_rect = None
        self.grid_lines = []
        self.center_lines = []

    def set_screen(self, w: int, h: int, pixmap_path: str = "") -> None:
        for item in list(self.items()):
            if not isinstance(item, (OverlayBox, QGraphicsSimpleTextItem)):
                self.removeItem(item)
        self.grid_lines.clear()
        self.center_lines.clear()
        self.setSceneRect(QRectF(0, 0, w, h))
        pix = QPixmap(pixmap_path) if pixmap_path else QPixmap()
        if not pix.isNull():
            self.background = self.addPixmap(pix.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
            self.background.setOpacity(0.55)
        else:
            self.background = None
        frame = QPen(QColor(theme.LAYOUT_SCREEN_BORDER), 1.5)
        frame.setCosmetic(True)
        self.screen_rect = self.addRect(0, 0, w, h, frame, QBrush(QColor(theme.LAYOUT_CANVAS_BG) if pix.isNull() else Qt.NoBrush))
        for z, item in enumerate((self.background, self.screen_rect)):
            if item is not None:
                item.setZValue(-10 + z)
        if pix.isNull():
            grid_pen = QPen(theme.tint(theme.BORDER, 72), 1)
            grid_pen.setCosmetic(True)
            for gx in range(GRID_STEP, int(w), GRID_STEP):
                self.grid_lines.append(self.addLine(gx, 0, gx, h, grid_pen))
            for gy in range(GRID_STEP, int(h), GRID_STEP):
                self.grid_lines.append(self.addLine(0, gy, w, gy, grid_pen))
        center = QPen(theme.tint(theme.MUTED, 56), 1, Qt.DashLine)
        center.setCosmetic(True)
        self.center_lines = [self.addLine(w / 2, 0, w / 2, h, center), self.addLine(0, h / 2, w, h / 2, center)]
        for line in self.grid_lines:
            line.setZValue(-8)
        for line in self.center_lines:
            line.setZValue(-5)

    def refresh_colors(self) -> None:
        if self.screen_rect is not None:
            pen = self.screen_rect.pen()
            pen.setColor(QColor(theme.LAYOUT_SCREEN_BORDER))
            self.screen_rect.setPen(pen)
            if self.background is None:
                self.screen_rect.setBrush(QColor(theme.LAYOUT_CANVAS_BG))
        for lines, color in ((self.grid_lines, theme.tint(theme.BORDER, 72)),
                             (self.center_lines, theme.tint(theme.MUTED, 56))):
            for line in lines:
                pen = line.pen()
                pen.setColor(color)
                line.setPen(pen)
        for box in self.boxes.values():
            box.restyle()

    def snap(self, box: OverlayBox) -> None:
        """Pull a dropped box onto a nearby screen edge, the center lines or another box's edge."""
        r = box.sceneBoundingRect()
        w, h = self.sceneRect().width(), self.sceneRect().height()
        xs, ys = [0, w, w / 2], [0, h, h / 2]
        for other in self.boxes.values():
            if other is not box:
                o = other.sceneBoundingRect()
                xs += [o.left(), o.right()]
                ys += [o.top(), o.bottom()]
        dx = min(((t - e) for t in xs for e in (r.left(), r.right(), r.center().x())), key=abs, default=0)
        dy = min(((t - e) for t in ys for e in (r.top(), r.bottom(), r.center().y())), key=abs, default=0)
        box.moveBy(dx if abs(dx) <= SNAP else 0, dy if abs(dy) <= SNAP else 0)


class ScreenView(QGraphicsView):
    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setBackgroundBrush(QBrush(QColor(theme.LAYOUT_CANVAS_BG)))
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setMinimumSize(420, 260)

    def _refresh_theme(self) -> None:
        self.setBackgroundBrush(QBrush(QColor(theme.LAYOUT_CANVAS_BG)))
        self.scene().refresh_colors()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)

    def keyPressEvent(self, event):
        step = 10 if event.modifiers() & Qt.ShiftModifier else 1
        delta = {Qt.Key_Left: (-step, 0), Qt.Key_Right: (step, 0), Qt.Key_Up: (0, -step), Qt.Key_Down: (0, step)}
        if event.key() in delta and self.scene().selectedItems():
            for item in self.scene().selectedItems():
                item.moveBy(*delta[event.key()])
            return
        super().keyPressEvent(event)


def _swatch(color: str) -> QFrame:
    box = QFrame()
    box.setFixedSize(10, 10)
    theme.set_style(box, f"background: {color}; border-radius: 2px;")
    return box


def _divider() -> QFrame:
    line = QFrame()
    line.setObjectName("LayoutDivider")
    line.setFixedHeight(1)
    return line


def _section_header(title: str, color: str, badge_tone: str = "") -> tuple[QHBoxLayout, QWidget]:
    lbl = widgets.label(title)
    theme.set_style(lbl,
        f"color: {color}; font-size: 12px; font-weight: 700; letter-spacing: 0.6px; background: transparent;"
    )
    badge = widgets.pill("0", badge_tone)
    return widgets.hbox(lbl, None, badge, spacing=8), badge


class LayoutPage(Page):
    title = "Layout"
    key = "layout"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.mgr = ctx.layouts
        self.job = ""
        self.layout = {"positions": {}, "shown": {}}
        self.dirty = False
        self._syncing = False
        theme.set_style(self, _LAYOUT_QSS)

        self.job_combo = QComboBox()
        self.job_combo.addItems([overlays.DEFAULT] + JOBS)
        self.job_combo.currentTextChanged.connect(self._job_picked)
        self.copy_combo = QComboBox()
        self.copy_combo.setToolTip("Start this job's layout from another one")
        self.copy_combo.activated.connect(self._copy_from)
        self.switch = QCheckBox("Switch with my job")
        self.switch.setToolTip("When you change job in game, your windows move to that job's layout.")
        self.switch.setChecked(ctx.settings.get("layout_switch_with_job") is not False)
        self.switch.toggled.connect(lambda on: ctx.settings.set("layout_switch_with_job", on))
        self.uses_default = widgets.label("", "Caption")
        self.save_btn = widgets.button("Save", "primary", self.save)
        self.game_btn = widgets.button("Arrange in game", on_click=self.arrange_in_game,
                                       tooltip="Shows every window as a frame in FFXI to drag there (same as //vn layout)")
        self.layout_.addLayout(widgets.hbox(
            widgets.label("Job", "Caption"), self.job_combo, self.copy_combo, self.switch, self.uses_default,
            None, self.game_btn, self.save_btn))

        # Left card: position-only canvas + legend + capture/background actions
        self.canvas_card = QFrame()
        self.canvas_card.setObjectName("Card")
        cv = QVBoxLayout(self.canvas_card)
        cv.setContentsMargins(14, 12, 14, 12)
        cv.setSpacing(10)

        self.position_note = widgets.label(
            "Position only — drag boxes or nudge with arrow keys (Shift = 10 px). Look & size live on Addons & Plugins.",
            "Caption", wrap=True,
        )
        theme.set_style(self.position_note, f"color: @MUTED@; background: transparent;")
        nexus_leg = widgets.label("Nexus overlays", "Caption")
        theme.set_style(nexus_leg, f"color: @ACCENT@; background: transparent;")
        win_leg = widgets.label("Windower addons", "Caption")
        theme.set_style(win_leg, f"color: @MUTED@; background: transparent;")
        legend = QWidget()
        legend.setStyleSheet("background: transparent;")
        legend.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        leg_lay = QHBoxLayout(legend)
        leg_lay.setContentsMargins(0, 0, 0, 0)
        leg_lay.setSpacing(6)
        leg_lay.addWidget(_swatch('@ACCENT@'))
        leg_lay.addWidget(nexus_leg)
        leg_lay.addSpacing(8)
        leg_lay.addWidget(_swatch("@LAYOUT_OTHER_OUTLINE@"))
        leg_lay.addWidget(win_leg)

        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(0, 0, 0, 0)
        top_bar.setSpacing(12)
        top_bar.addWidget(self.position_note, 1)
        top_bar.addWidget(legend, 0, Qt.AlignRight | Qt.AlignVCenter)
        cv.addLayout(top_bar)

        self.relay = _Relay()
        self.relay.moved.connect(self._box_moved)
        self.scene = ScreenScene()
        self.scene.selectionChanged.connect(self._selection_changed)
        self.view = ScreenView(self.scene)
        cv.addWidget(self.view, 1)

        self.hint = widgets.label(
            "Boxes show estimated window sizes and snap to edges, center lines, and neighboring boxes.",
            "Caption", wrap=True,
        )
        theme.set_style(self.hint, f"color: @FAINT@; background: transparent;")
        self.capture_btn = widgets.button(
            "Capture current", on_click=self.capture,
            tooltip="Use where your windows are right now (e.g. after dragging them in game)",
        )
        self.background_btn = widgets.button(
            "Background…", on_click=self.pick_background,
            tooltip="Show one of your FFXI screenshots behind the boxes",
        )
        foot = QHBoxLayout()
        foot.setContentsMargins(0, 0, 0, 0)
        foot.setSpacing(8)
        foot.addWidget(self.hint, 1)
        foot.addWidget(self.capture_btn)
        foot.addWidget(self.background_btn)
        cv.addLayout(foot)

        # Right card: separate NEXUS OVERLAYS and WINDOWER ADDONS sections + X/Y coordinate bar
        self.side_card = QFrame()
        self.side_card.setObjectName("Card")
        self.side_card.setMinimumWidth(260)
        sv = QVBoxLayout(self.side_card)
        sv.setContentsMargins(14, 12, 14, 12)
        sv.setSpacing(8)

        nexus_head, self.nexus_count_badge = _section_header("NEXUS OVERLAYS", '@ACCENT@', "accent")
        sv.addLayout(nexus_head)
        sv.addWidget(_divider())
        self.nexus_list = QListWidget()
        self.nexus_list.setObjectName("LayoutList")
        self.nexus_list.setItemDelegate(_OverlayRowDelegate(self.nexus_list))
        self.nexus_list.setUniformItemSizes(True)
        self.nexus_list.currentItemChanged.connect(
            lambda cur, _prev: self._list_selected(cur, self.nexus_list))
        self.nexus_empty = widgets.label("No Nexus overlays found.", "Caption", wrap=True)
        theme.set_style(self.nexus_empty, f"color: @FAINT@; background: transparent;")
        self.nexus_empty.hide()
        sv.addWidget(self.nexus_list, 2)
        sv.addWidget(self.nexus_empty)

        win_head, self.windower_count_badge = _section_header("WINDOWER ADDONS", '@MUTED@')
        sv.addSpacing(4)
        sv.addLayout(win_head)
        sv.addWidget(_divider())
        self.windower_list = QListWidget()
        self.windower_list.setObjectName("LayoutList")
        self.windower_list.setItemDelegate(_OverlayRowDelegate(self.windower_list))
        self.windower_list.setUniformItemSizes(True)
        self.windower_list.itemChanged.connect(self._shown_toggled)
        self.windower_list.currentItemChanged.connect(
            lambda cur, _prev: self._list_selected(cur, self.windower_list))
        self.windower_empty = widgets.label("No Windower addon windows found.", "Caption", wrap=True)
        theme.set_style(self.windower_empty, f"color: @FAINT@; background: transparent;")
        self.windower_empty.hide()
        sv.addWidget(self.windower_list, 3)
        sv.addWidget(self.windower_empty)

        # Compatibility alias for any caller inspecting the Windower list
        self.list = self.windower_list

        sv.addWidget(_divider())
        self.x_spin, self.y_spin = QSpinBox(), QSpinBox()
        for s in (self.x_spin, self.y_spin):
            s.setRange(-8000, 8000)
            s.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            s.valueChanged.connect(self._spin_changed)
        x_lbl = widgets.label("X", "Caption")
        y_lbl = widgets.label("Y", "Caption")
        sv.addLayout(widgets.hbox(x_lbl, self.x_spin, y_lbl, self.y_spin, spacing=6))
        self.size_note = widgets.label("", "Caption", wrap=True)
        theme.set_style(self.size_note, f"color: @FAINT@; background: transparent;")
        sv.addWidget(self.size_note)
        self.reset_btn = widgets.button("Use Default for this job", "ghost", self.use_default)
        sv.addWidget(self.reset_btn)

        split = widgets.Splitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        split.addWidget(self.canvas_card)
        split.addWidget(self.side_card)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 0)
        split.setSizes([760, 310])
        split.remember(self.ctx.settings, 'layout')
        self.layout_.addWidget(split, 1)

        self.mgr.changed.connect(self._external_change)
        self.mgr.message.connect(self.status)

    # --- loading ----------------------------------------------------------------------------
    def on_shown(self) -> None:
        if not self.dirty:
            want = self.mgr.game_job() or overlays.DEFAULT
            if self.job_combo.currentText() != want:
                self.job_combo.setCurrentText(want)  # loads via _job_picked
                return
            self.load(self.job_combo.currentText())

    def _external_change(self) -> None:
        if not self.dirty and self.isVisible():
            self.load(self.job_combo.currentText())

    def _job_picked(self, job: str) -> None:
        if job == self.job:
            return
        if self.dirty and not self._discard_ok():
            self.job_combo.blockSignals(True)
            self.job_combo.setCurrentText(self.job)
            self.job_combo.blockSignals(False)
            return
        self.load(job)

    def _discard_ok(self) -> bool:
        answer = QMessageBox.question(self, "Unsaved layout", f"Save your changes to the {self.job} layout first?",
                                      QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if answer == QMessageBox.Save:
            self.save()
            return True
        return answer == QMessageBox.Discard

    def load(self, job: str) -> None:
        self.clear_action_status()
        self.job = job
        char = self.mgr.character()
        self.layout = self.mgr.layout_for(job) if char else {"positions": {}, "shown": {}}
        own = job == overlays.DEFAULT or self.mgr.store.has(char, job)
        self.uses_default.setText("" if own else "Uses Default until you save")
        if not self.ctx.windower_dir or not char:
            self.uses_default.setText("Log in once with the Nexus addon loaded to set up layouts.")
        self.reset_btn.setVisible(job != overlays.DEFAULT and self.mgr.store.has(char, job))
        self.copy_combo.blockSignals(True)
        self.copy_combo.clear()
        self.copy_combo.addItem("Copy from…")
        self.copy_combo.addItems([j for j in [overlays.DEFAULT] + self.mgr.store.jobs(char) if j != job])
        self.copy_combo.blockSignals(False)
        self._build()
        self.dirty = False

    def _format_coords(self, oid: str, shown: bool) -> str:
        if not shown:
            return "—"
        raw = self.layout["positions"].get(oid)
        if not raw or len(raw) < 2:
            return "—"
        return f"{int(round(raw[0]))}, {int(round(raw[1]))}"

    def _build(self) -> None:
        self._syncing = True
        self.scr = self.mgr.screen()
        w, h = self.scr.width, self.scr.height
        self.scene.clear()
        self.scene.boxes = {}
        self.scene.set_screen(w, h, self.ctx.settings.get("layout_background") or "")
        self.nexus_list.clear()
        self.windower_list.clear()
        positions = self.layout["positions"]
        for ov in self.mgr.overlays():
            raw = positions.get(ov.id)
            if raw is None:
                continue
            nexus = is_nexus_overlay(ov)
            bw, bh = self.scr.sizes[ov.id]
            box = OverlayBox(ov.id, ov.label, bw, bh, self.relay, is_nexus=nexus)
            box.shown = True if nexus else self.layout["shown"].get(ov.addon, True)
            box.restyle()
            box.setPos(*self.scr.to_screen(ov.id, raw, positions))
            self.scene.addItem(box)
            self.scene.boxes[ov.id] = box

            item = QListWidgetItem(ov.label + ("  (found automatically)" if ov.discovered else ""))
            item.setData(Qt.UserRole, ov.id)
            item.setData(COORDS_ROLE, self._format_coords(ov.id, box.shown))
            if nexus:
                item.setFlags(item.flags() & ~Qt.ItemIsUserCheckable)
                self.nexus_list.addItem(item)
            else:
                if self.mgr.toggleable(ov.addon):
                    item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                    item.setCheckState(Qt.Checked if box.shown else Qt.Unchecked)
                else:
                    item.setFlags(item.flags() & ~Qt.ItemIsUserCheckable)
                self.windower_list.addItem(item)

        n_count = self.nexus_list.count()
        w_count = self.windower_list.count()
        self.nexus_count_badge.setText(str(n_count))
        self.windower_count_badge.setText(str(w_count))
        self.nexus_list.setVisible(n_count > 0)
        self.nexus_empty.setVisible(n_count == 0)
        self.windower_list.setVisible(w_count > 0)
        self.windower_empty.setVisible(w_count == 0)

        self.view.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)
        if not self.scene.boxes:
            self.size_note.setText("No addon windows found. Check your Windower folder in Settings.")
        else:
            self.size_note.setText("")
        self._syncing = False

    # --- editing ----------------------------------------------------------------------------
    def _overlay(self, oid: str):
        return self.scr.by_id.get(oid)

    def _find_list_item(self, oid: str) -> tuple[QListWidget | None, QListWidgetItem | None]:
        for lw in (self.nexus_list, self.windower_list):
            for i in range(lw.count()):
                item = lw.item(i)
                if item.data(Qt.UserRole) == oid:
                    return lw, item
        return None, None

    def _update_row_coords(self, oid: str) -> None:
        lw, item = self._find_list_item(oid)
        if item is None:
            return
        box = self.scene.boxes.get(oid)
        shown = box.shown if box is not None else True
        item.setData(COORDS_ROLE, self._format_coords(oid, shown))
        if lw is not None:
            lw.viewport().update()

    def _box_moved(self, oid: str) -> None:
        if self._syncing:
            return
        box = self.scene.boxes[oid]
        positions = self.layout["positions"]
        positions[oid] = self.scr.from_screen(oid, (box.pos().x(), box.pos().y()), positions)
        self._syncing = True
        self._update_row_coords(oid)
        for other_id, other in self.scene.boxes.items():  # e.g. the pet bar rides along under xivbar
            ov = self._overlay(other_id)
            if ov and ov.follows == oid and other_id in positions:
                other.setPos(*self.scr.to_screen(other_id, positions[other_id], positions))
                self._update_row_coords(other_id)
        self._syncing = False
        self.dirty = True
        if self.scene.selectedItems() and self.scene.selectedItems()[0] is box:
            self._show_spins(oid)

    def _selection_changed(self) -> None:
        sel = self.scene.selectedItems()
        if not sel:
            return
        oid = sel[0].oid
        for lw in (self.nexus_list, self.windower_list):
            lw.blockSignals(True)
            matched = -1
            for i in range(lw.count()):
                if lw.item(i).data(Qt.UserRole) == oid:
                    matched = i
                    break
            if matched >= 0:
                lw.setCurrentRow(matched)
            else:
                lw.clearSelection()
                lw.setCurrentRow(-1)
            lw.blockSignals(False)
        self._show_spins(oid)

    def _list_selected(self, item, source_list: QListWidget | None = None) -> None:
        if item is None:
            return
        other_list = self.windower_list if source_list is self.nexus_list else self.nexus_list
        other_list.blockSignals(True)
        other_list.clearSelection()
        other_list.setCurrentRow(-1)
        other_list.blockSignals(False)
        oid = item.data(Qt.UserRole)
        box = self.scene.boxes.get(oid)
        if box:
            self.scene.clearSelection()
            box.setSelected(True)
            self.view.setFocus()

    def _show_spins(self, oid: str) -> None:
        raw = self.layout["positions"].get(oid, [0, 0])
        self._syncing = True
        self.x_spin.setValue(int(raw[0]))
        self.y_spin.setValue(int(raw[1]))
        self._syncing = False
        ov = self._overlay(oid)
        anchor = {"bottom-center": "offset from the bottom center of the screen",
                  "follow": f"offset from {ov.follows}" if ov else ""}.get(ov.anchor if ov else "", "")
        if ov and self.scr.flags.get(oid, {}).get("right"):
            anchor = "measured from the right edge"
        self.size_note.setText(f"{ov.label}: X and Y as {ov.addon} stores them"
                               + (f" ({anchor})" if anchor else "") + "." if ov else "")

    def _spin_changed(self) -> None:
        if self._syncing:
            return
        sel = self.scene.selectedItems()
        if not sel:
            return
        oid = sel[0].oid
        positions = self.layout["positions"]
        positions[oid] = [self.x_spin.value(), self.y_spin.value()]
        self._syncing = True
        sel[0].setPos(*self.scr.to_screen(oid, positions[oid], positions))
        self._syncing = False
        self._box_moved(oid)

    def _shown_toggled(self, item) -> None:
        if self._syncing:
            return
        ov = self._overlay(item.data(Qt.UserRole))
        if ov is None or is_nexus_overlay(ov):
            return
        on = item.checkState() == Qt.Checked
        self.layout["shown"][ov.addon] = on
        self._syncing = True
        for i in range(self.windower_list.count()):  # every window of the same addon follows
            other = self.windower_list.item(i)
            other_ov = self._overlay(other.data(Qt.UserRole))
            if other_ov and other_ov.addon == ov.addon:
                other.setCheckState(Qt.Checked if on else Qt.Unchecked)
                box = self.scene.boxes.get(other_ov.id)
                if box:
                    box.shown = on
                    box.restyle()
                other.setData(COORDS_ROLE, self._format_coords(other_ov.id, on))
        self.windower_list.viewport().update()
        self._syncing = False
        self.dirty = True

    def _copy_from(self, index: int) -> None:
        if index <= 0:
            return
        source = self.copy_combo.itemText(index)
        self.layout = self.mgr.layout_for(source)
        self._build()
        self.dirty = True
        self.copy_combo.setCurrentIndex(0)
        self.action_status(f"Copied the {source} layout. Save to keep it for {self.job}.")

    def capture(self) -> None:
        current = self.mgr.current_positions()
        self.layout["positions"].update(current)
        self._build()
        self.dirty = True
        self.action_status("Took the windows' current spots. Save to keep them.")

    def pick_background(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Pick an FFXI screenshot", "",
                                              "Images (*.png *.jpg *.jpeg *.bmp)")
        if not path:  # Cancel keeps the current background unless the player chooses to remove it
            if not self.ctx.settings.get("layout_background") or not self.confirm(
                    "Background", "Remove the current background picture?"):
                return
        self.ctx.settings.set("layout_background", path)
        self._build()

    def use_default(self) -> None:
        if self.confirm("Use Default", f"Remove the {self.job} layout? {self.job} goes back to using Default.",
                        "Remove"):
            self.mgr.store.remove(self.mgr.character(), self.job)
            self.load(self.job)

    def save(self) -> None:
        if not self.mgr.character():
            self.info("No character yet", "Log in with the Nexus addon loaded once, so the app knows whose layout this is.")
            return
        self.dirty = False
        self.mgr.save_layout(self.job, self.layout)
        self.load(self.job)
        self.status(f"Saved the {self.job} layout.")

    def arrange_in_game(self) -> None:
        if not self.ctx.bridge.connected:
            self.info("Game not connected", "Log in with the Nexus addon loaded, then try again.")
            return
        if self.dirty:
            self.save()
        self.mgr.send_frames()
        self.action_status("Frames are up in FFXI. Drag them, then click Save layout there.")
