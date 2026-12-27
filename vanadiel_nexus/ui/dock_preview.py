"""Shared interactive edge-docking preview wrapper for Combat Parser and G13 overlays (S66).

Mirrors vanadiel_nexus/resources/nexus_overlay/dock.lua:
- Tab sits on the chosen edge (left / right / top / bottom) in the chosen style (arrow / label / live).
- Clicking the tab or pressing Space / Enter slides the preview board out and back:
  - Smooth: 0.25 s cubic ease-out (`1 - (1 - t)^3`), identical to dock.lua:step().
  - Instant: immediate jump with no animation timer.
- When open, the tab shrinks to a slim tuck handle flush on the board's inner edge.
- Stops its timer whenever hidden or when docking is turned off; does nothing when docking is off.
"""
from __future__ import annotations

import time

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..core import overlay_look
from . import theme


_INWARD_DIR = {"left": "right", "right": "left", "top": "down", "bottom": "up"}
_OUTWARD_DIR = {"left": "left", "right": "right", "top": "up", "bottom": "down"}
_VALID_EDGES = ("left", "right", "top", "bottom")
_VALID_TABS = ("arrow", "label", "live")
_SLIDE_SECONDS = 0.25


def _theme_color(look: dict, token: str, see_through: int = 0) -> QColor:
    c = QColor("#" + look[token])
    if token in ("panel", "header"):
        c.setAlpha(round(look["alpha"] * (1 - see_through / 100)))
    return c


def _draw_arrow(p: QPainter, direction: str, cx: float, cy: float, depth: float, color: QColor) -> None:
    """Draw a crisp filled directional arrow matching dock.lua:draw_arrow."""
    d = max(4.0, float(depth))
    half = d / 2.0
    if direction == "left":
        pts = (QPointF(cx - half, cy), QPointF(cx + half, cy - d + 1), QPointF(cx + half, cy + d - 1))
    elif direction == "right":
        pts = (QPointF(cx + half, cy), QPointF(cx - half, cy - d + 1), QPointF(cx - half, cy + d - 1))
    elif direction == "up":
        pts = (QPointF(cx, cy - half), QPointF(cx - d + 1, cy + half), QPointF(cx + d - 1, cy + half))
    else:
        pts = (QPointF(cx, cy + half), QPointF(cx - d + 1, cy - half), QPointF(cx + d - 1, cy - half))
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawPolygon(QPolygonF(pts))


class _DockTabButton(QWidget):
    """Focusable, clickable edge tab mirroring dock.lua:draw."""

    activated = Signal()

    def __init__(self, wrapper: "DockPreviewWrapper"):
        super().__init__(wrapper)
        self._wrapper = wrapper
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.StrongFocus)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.setFocus(Qt.MouseFocusReason)
            self.activated.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.activated.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self.update()

    def paintEvent(self, _event) -> None:
        w = self._wrapper
        if not w.dock_enabled:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        t = w.look
        is_light = bool(t.get("light"))
        rect = QRectF(0.5, 0.5, max(1.0, self.width() - 1.0), max(1.0, self.height() - 1.0))

        panel_col = _theme_color(t, "panel", w.see_through)
        if not w.show_box:
            panel_col.setAlpha(185)
        edge_col = _theme_color(t, "edge")
        rim_alpha = min(255, panel_col.alpha() + 38) if w.show_box else 155
        edge_rim = QColor(edge_col)
        edge_rim.setAlpha(rim_alpha)
        text_col = _theme_color(t, "text")

        p.setPen(QPen(edge_rim, 1.0))
        p.setBrush(panel_col)
        p.drawRoundedRect(rect, 4.0, 4.0)

        # 2px accent strip along the edge facing the board (mirrors dock.lua:draw).
        vertical = w.edge in ("left", "right")
        inset = min(4.0, min(rect.width(), rect.height()) / 4.0)
        accent_bar = QColor(edge_col)
        accent_bar.setAlpha(210)
        p.setPen(Qt.NoPen)
        p.setBrush(accent_bar)
        if vertical:
            ax = rect.right() - 2.0 if w.edge == "left" else rect.left()
            p.drawRect(QRectF(ax, rect.top() + inset, 2.0, max(1.0, rect.height() - 2 * inset)))
        else:
            ay = rect.bottom() - 2.0 if w.edge == "top" else rect.top()
            p.drawRect(QRectF(rect.left() + inset, ay, max(1.0, rect.width() - 2 * inset), 2.0))

        # Keyboard focus ring using active desktop theme ACCENT role.
        if self.hasFocus():
            p.setPen(QPen(QColor(theme.ACCENT), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rect.adjusted(0.75, 0.75, -0.75, -0.75), 4.0, 4.0)

        direction = (_INWARD_DIR if w.docked else _OUTWARD_DIR)[w.edge]
        arrow_d = 4.5 if w.docked else 4.0
        cy = rect.center().y()
        label = w.tab_text()

        if not label:
            _draw_arrow(p, direction, rect.center().x(), cy, arrow_d, text_col)
            return

        cursor = rect.left() + 7.0
        arrow_w = (2.0 * arrow_d - 1.0) if direction in ("up", "down") else arrow_d
        _draw_arrow(p, direction, cursor + arrow_w / 2.0, cy, arrow_d, text_col)
        cursor += arrow_w + 5.0

        if w.show_status_dot and w.docked and w.tab_style == "live":
            dot_d = 6.0
            dot_hex = theme.THEMES["parchment" if is_light else "nexus"]["colors"]["SUCCESS"]
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(dot_hex))
            p.drawEllipse(QRectF(cursor, cy - dot_d / 2.0, dot_d, dot_d))
            cursor += dot_d + 5.0

        font = QFont(w.font_family)
        font.setPixelSize(10)
        font.setBold(True)
        p.setFont(font)
        p.setPen(text_col)
        text_rect = QRectF(cursor, rect.top(), max(8.0, rect.right() - cursor - 5.0), rect.height())
        elided = p.fontMetrics().elidedText(label, Qt.ElideRight, max(8, int(text_rect.width())))
        p.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, elided)


class DockPreviewWrapper(QWidget):
    """Wraps a live overlay preview widget (ParserBoardPreview or G13Preview) with interactive edge docking."""

    state_changed = Signal(bool)  # True = docked, False = open

    def __init__(
        self,
        preview: QWidget,
        *,
        label: str,
        default_edge: str = "right",
        show_status_dot: bool = False,
        clock=None,
        parent=None,
    ):
        super().__init__(parent)
        self.preview = preview
        self.label = label
        self.show_status_dot = bool(show_status_dot)
        self._clock = clock or time.monotonic

        self.dock_enabled = False
        self.edge = default_edge if default_edge in _VALID_EDGES else "right"
        self.tab_style = "live"
        self.smooth = True
        self.readout = label
        self.look = overlay_look.themes()["nexus"]
        self.show_box = True
        self.see_through = 0
        self.font_family = "Segoe UI"

        self.docked = True
        self._progress = 0.0
        self._anim: tuple[float, float, float] | None = None  # (start_time, from_val, target_val)

        self.preview.setParent(self)
        self.tab_button = _DockTabButton(self)
        self.tab_button.activated.connect(self.toggle)
        self.tab_button.hide()

        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._step_animation)

        self.setMinimumSize(preview.minimumWidth(), preview.minimumHeight())
        if preview.maximumHeight() < 16777215:
            self.setFixedHeight(preview.maximumHeight())
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # The wrapper holds the size limits now; the preview must be free to shrink around its board when docked.
        preview.setMinimumSize(0, 0)
        preview.setMaximumHeight(16777215)
        self._layout_children()

    @property
    def progress(self) -> float:
        return self._progress

    @property
    def is_animating(self) -> bool:
        return self._timer.isActive() and self._anim is not None

    def tab_text(self) -> str | None:
        if not self.docked:
            return None
        if self.tab_style == "arrow":
            return None
        if self.tab_style == "label":
            return self.label
        return self.readout or self.label

    def configure_dock(
        self,
        *,
        enabled: bool,
        edge: str,
        tab: str,
        slide: str,
        look: dict,
        show_box: bool = True,
        see_through: int = 0,
        font_family: str = "Segoe UI",
        readout: str | None = None,
    ) -> None:
        was_enabled = self.dock_enabled
        new_enabled = bool(enabled)
        new_edge = edge if edge in _VALID_EDGES else self.edge
        new_tab = tab if tab in _VALID_TABS else "live"
        new_smooth = slide != "instant"

        self.dock_enabled = new_enabled
        self.edge = new_edge
        self.tab_style = new_tab
        self.smooth = new_smooth
        self.look = look
        self.show_box = bool(show_box)
        self.see_through = max(0, min(60, int(see_through)))
        self.font_family = font_family or "Segoe UI"
        if readout is not None:
            self.readout = readout

        if not new_enabled:
            self._stop_animation(snap=False)
            self.tab_button.setFocusPolicy(Qt.NoFocus)
            self.tab_button.hide()
            self.preview.show()
        else:
            if not was_enabled:
                # Entering dock mode starts tucked on the edge (matching dock.lua:70) so the tab is immediately visible.
                self._stop_animation(snap=False)
                self.docked = True
                self._progress = 0.0
            self.tab_button.setFocusPolicy(Qt.StrongFocus)
            self.tab_button.show()
            self.tab_button.raise_()

        self._update_tab_accessibility()
        self._layout_children()
        self.tab_button.update()
        self.update()

    def toggle(self, intent: str | None = None) -> None:
        """Slide the preview open or back into the edge. Does nothing when docking is off."""
        if not self.dock_enabled:
            return
        want_docked = (intent == "close") or (intent != "open" and not self.docked)
        if want_docked == self.docked:
            return
        start_progress = self._progress
        target = 0.0 if want_docked else 1.0
        self.docked = want_docked
        self._update_tab_accessibility()
        if self.smooth and self.isVisible() and start_progress != target:
            self._anim = (self._clock(), start_progress, target)
            self._timer.start()
        else:
            self._stop_animation(snap=False)
            self._progress = target
        self._layout_children()
        self.tab_button.update()
        self.state_changed.emit(self.docked)

    def _stop_animation(self, *, snap: bool = True) -> None:
        if self._timer.isActive():
            self._timer.stop()
        if self._anim is not None:
            if snap:
                self._progress = self._anim[2]
            self._anim = None

    def _step_animation(self) -> None:
        if self._anim is None or not self.dock_enabled:
            self._stop_animation(snap=False)
            return
        start_time, from_val, target_val = self._anim
        elapsed = max(0.0, self._clock() - start_time)
        t = min(1.0, elapsed / _SLIDE_SECONDS)
        # Cubic ease-out matching dock.lua:106 (`1 - (1 - t)^3`).
        eased = 1.0 - (1.0 - t) ** 3
        self._progress = from_val + (target_val - from_val) * eased
        if t >= 1.0:
            self._progress = target_val
            self._anim = None
            self._timer.stop()
        self._layout_children()
        self.tab_button.update()

    def _tab_size(self) -> tuple[int, int]:
        vertical = self.edge in ("left", "right")
        if not self.docked:
            return (18, 42) if vertical else (48, 18)
        is_g13 = self.label == "G13"
        if vertical:
            if self.tab_style == "arrow":
                return 22, 26
            if self.tab_style == "label":
                return (56 if is_g13 else 68), 26
            return (118 if is_g13 else 84), 26
        if self.tab_style == "arrow":
            return 40, 22
        if self.tab_style == "label":
            return (58 if is_g13 else 70), 22
        return (122 if is_g13 else 88), 22

    def _layout_children(self) -> None:
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return
        if not self.dock_enabled:
            self.preview.setGeometry(QRect(0, 0, w, h))
            if self.preview.isHidden():
                self.preview.show()
            return

        tw, th = self._tab_size()
        tw = min(tw, max(18, w - 4))
        th = min(th, max(18, h - 4))
        vertical = self.edge in ("left", "right")
        reverse = self.edge in ("right", "bottom")

        # Leave room for the slim tuck handle inside the viewport when fully open.
        open_tw, open_th = (18, 42) if vertical else (48, 18)
        board_w = max(80, w - open_tw) if vertical else w
        board_h = h if vertical else max(80, h - open_th)
        fitted = getattr(self.preview, "docked_size", None)
        if fitted is not None:  # hug the board, or the open tab sits far from it on a wide card
            fit_w, fit_h = fitted(board_w, board_h)
            board_w, board_h = (fit_w, board_h) if vertical else (board_w, fit_h)

        progress = max(0.0, min(1.0, self._progress))
        across = w if vertical else h
        depth = board_w if vertical else board_h
        tab_depth = tw if vertical else th
        distance = round(depth * progress)
        panel_cross = (across - distance) if reverse else (distance - depth)
        tab_cross = max(0, min(across - tab_depth, (across - distance - tab_depth) if reverse else distance))

        if vertical:
            board_x, board_y = panel_cross, 0
            tab_x = tab_cross
            tab_y = max(0, (h - th) // 2)
        else:
            board_x, board_y = 0, panel_cross
            tab_x = max(0, (w - tw) // 2)
            tab_y = tab_cross

        if progress <= 0.0:
            self.preview.hide()
        else:
            self.preview.setGeometry(QRect(board_x, board_y, board_w, board_h))
            if self.preview.isHidden():
                self.preview.show()

        self.tab_button.setGeometry(QRect(tab_x, tab_y, tw, th))
        self.tab_button.raise_()

    def _update_tab_accessibility(self) -> None:
        state = "docked" if self.docked else "open"
        action = "open" if self.docked else "tuck"
        self.tab_button.setAccessibleName(f"{self.label} dock tab ({state} on {self.edge} edge)")
        self.tab_button.setToolTip(f"Click or press Space/Enter to {action} the {self.label} preview.")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._layout_children()

    def hideEvent(self, event) -> None:
        self._stop_animation(snap=True)
        self._layout_children()
        super().hideEvent(event)
