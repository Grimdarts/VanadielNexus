"""Visual theme swatch card picker for Settings -> Appearance."""
from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QApplication, QButtonGroup, QPushButton, QSizePolicy, QWidget

from . import theme, widgets


class ThemeCard(QPushButton):
    """One theme preview card: a painted mini-window and label, built from theme.THEMES data."""

    PREVIEW_H = 58
    MIN_WIDTH = 128

    def __init__(self, theme_key: str, entry: dict, parent=None):
        super().__init__(parent)
        self.theme_key = theme_key
        self._entry = entry
        self._hover = False
        self._card_width = self.MIN_WIDTH
        name = theme.display_name(theme_key)
        self._is_light = not bool(entry["dark_caption"])
        self.display_label = f"{name} · Light" if self._is_light else name
        accessible = f"{name} (Light)" if self._is_light else name
        self.setCheckable(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(accessible)
        self.setToolTip(f"Switch app theme to {accessible}")
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def set_card_width(self, width: int) -> None:
        width = max(self.MIN_WIDTH, int(width))
        if width != self._card_width:
            self._card_width = width
            self.updateGeometry()

    def _label_font(self) -> QFont:
        font = QFont(self.font())
        app = QApplication.instance()
        scale = float(getattr(app, "_theme_scale", 1.0)) if app is not None else 1.0
        font.setPixelSize(theme.text_px(12, scale))
        font.setWeight(QFont.DemiBold if self.isChecked() else QFont.Normal)
        return font

    def ideal_width(self) -> int:
        font = self._label_font()
        font.setWeight(QFont.DemiBold)
        metrics = QFontMetrics(font)
        return max(self.MIN_WIDTH, metrics.horizontalAdvance(self.display_label) + 22)

    def sizeHint(self) -> QSize:
        metrics = QFontMetrics(self._label_font())
        height = 8 + self.PREVIEW_H + 6 + metrics.height() + 8
        return QSize(self._card_width, height)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def _refresh_theme(self) -> None:
        self.update()

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.FontChange, QEvent.StyleChange):
            self.updateGeometry()
            self.update()

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.click()
            event.accept()
            return
        if key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
            picker = self.parent()
            if isinstance(picker, ThemePicker) and picker.move_focus(self, key):
                event.accept()
                return
        super().keyPressEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        outer = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        checked = self.isChecked()
        focused = self.hasFocus()

        # Card shell follows the active app theme.
        if checked:
            bg = QColor(theme.NAV_SELECTED_BG)
            border = QColor(theme.ACCENT)
            border_w = 2.0
        elif self._hover:
            bg = QColor(theme.CONTROL_HOVER_BG)
            border = QColor(theme.CONTROL_HOVER_BORDER)
            border_w = 1.2
        else:
            bg = QColor(theme.SURFACE)
            border = QColor(theme.BORDER)
            border_w = 1.0

        p.setBrush(bg)
        p.setPen(QPen(border, border_w))
        p.drawRoundedRect(outer, 8.0, 8.0)

        # Visible keyboard focus ring on both unchecked and checked cards.
        if focused:
            if checked:
                ring_pen = QPen(QColor(theme.TEXT), 1.5, Qt.DotLine)
                p.setBrush(Qt.NoBrush)
                p.setPen(ring_pen)
                p.drawRoundedRect(outer.adjusted(3.0, 3.0, -3.0, -3.0), 6.0, 6.0)
            else:
                ring_pen = QPen(QColor(theme.ACCENT), 2.0)
                p.setBrush(Qt.NoBrush)
                p.setPen(ring_pen)
                p.drawRoundedRect(outer, 8.0, 8.0)

        # Mini painted window preview in this card's own palette.
        c = self._entry["colors"]
        pad = 8.0
        preview = QRectF(outer.left() + pad, outer.top() + pad, outer.width() - pad * 2, self.PREVIEW_H)
        p.setBrush(QColor(c["BG"]))
        p.setPen(QPen(QColor(c["BORDER"]), 1.0))
        p.drawRoundedRect(preview, 5.0, 5.0)

        # Mini sidebar
        sb_w = round(preview.width() * 0.25)
        sidebar = QRectF(preview.left() + 1.0, preview.top() + 1.0, sb_w, preview.height() - 2.0)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["SURFACE"]))
        p.drawRoundedRect(sidebar, 4.0, 4.0)
        p.drawRect(QRectF(sidebar.right() - 4.0, sidebar.top(), 4.0, sidebar.height()))
        p.setPen(QPen(QColor(c["BORDER"]), 1.0))
        p.drawLine(sidebar.topRight(), sidebar.bottomRight())

        # Sidebar bars: gold brand, active accent row, two muted rows
        sx = sidebar.left() + 5.0
        sw = max(8.0, sidebar.width() - 10.0)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["GOLD"]))
        p.drawRoundedRect(QRectF(sx, sidebar.top() + 6.0, sw * 0.85, 3.2), 1.5, 1.5)

        nav_y = sidebar.top() + 16.0
        p.setBrush(QColor(c["NAV_SELECTED_BG"]))
        p.drawRoundedRect(QRectF(sx - 2.0, nav_y - 2.0, sw + 4.0, 8.0), 2.0, 2.0)
        p.setBrush(QColor(c["ACCENT"]))
        p.drawRoundedRect(QRectF(sx - 2.0, nav_y - 2.0, 2.2, 8.0), 1.0, 1.0)
        p.drawRoundedRect(QRectF(sx + 2.5, nav_y + 0.5, sw * 0.65, 3.0), 1.4, 1.4)

        p.setBrush(QColor(c["MUTED"]))
        p.drawRoundedRect(QRectF(sx, nav_y + 12.0, sw * 0.72, 2.8), 1.2, 1.2)
        p.drawRoundedRect(QRectF(sx, nav_y + 19.0, sw * 0.56, 2.8), 1.2, 1.2)

        # Mini top bar: title + primary accent pill
        main_x = sidebar.right() + 6.0
        main_w = max(24.0, preview.right() - main_x - 6.0)
        top_y = preview.top() + 6.0
        p.setBrush(QColor(c["TEXT"]))
        p.drawRoundedRect(QRectF(main_x, top_y + 1.0, main_w * 0.42, 3.5), 1.5, 1.5)
        btn_w = max(14.0, main_w * 0.28)
        p.setBrush(QColor(c["ACCENT"]))
        p.drawRoundedRect(QRectF(main_x + main_w - btn_w, top_y, btn_w, 6.0), 2.5, 2.5)

        # Mini content card: gold bar, text bar, muted bar, and 3 semantic dots
        card = QRectF(main_x, top_y + 11.0, main_w, preview.bottom() - (top_y + 11.0) - 5.0)
        p.setBrush(QColor(c["SURFACE"]))
        p.setPen(QPen(QColor(c["BORDER"]), 0.9))
        p.drawRoundedRect(card, 3.5, 3.5)

        cx = card.left() + 5.0
        cw = max(12.0, card.width() - 10.0)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["GOLD"]))
        p.drawRoundedRect(QRectF(cx, card.top() + 6.0, cw * 0.46, 3.0), 1.4, 1.4)
        p.setBrush(QColor(c["TEXT"]))
        p.drawRoundedRect(QRectF(cx, card.top() + 13.5, cw * 0.62, 2.8), 1.3, 1.3)
        p.setBrush(QColor(c["MUTED"]))
        p.drawRoundedRect(QRectF(cx, card.top() + 20.5, cw * 0.40, 2.6), 1.2, 1.2)

        dot_sz = 3.8
        dot_y = card.top() + 6.0
        for idx, role in enumerate(("SUCCESS", "WARNING", "DANGER")):
            dx = card.right() - 5.0 - (3 - idx) * (dot_sz + 2.5) + 2.5
            p.setBrush(QColor(c[role]))
            p.drawEllipse(QRectF(dx, dot_y, dot_sz, dot_sz))

        # Theme name label below preview
        font = self._label_font()
        p.setFont(font)
        label_color = QColor(theme.ACCENT if checked else (theme.TEXT if self._hover else theme.MUTED))
        p.setPen(label_color)
        label_rect = QRectF(outer.left() + 6.0, preview.bottom() + 4.0,
                            outer.width() - 12.0, outer.bottom() - preview.bottom() - 8.0)
        p.drawText(label_rect, Qt.AlignCenter, self.display_label)


class ThemePicker(QWidget):
    """Wrapping grid of ThemeCards generated dynamically from theme.THEMES."""

    theme_picked = Signal(str)

    def __init__(self, current: str | None = None, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.flow = widgets.FlowLayout(self, spacing=8)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.cards: dict[str, ThemeCard] = {}
        self._ordered: list[ThemeCard] = []

        selected = current if current in theme.THEMES else theme.active_name()
        for key, entry in theme.THEMES.items():
            card = ThemeCard(key, entry, self)
            card.setChecked(key == selected)
            card.clicked.connect(lambda _c=False, k=key: self.theme_picked.emit(k))
            self.group.addButton(card)
            self.flow.addWidget(card)
            self.cards[key] = card
            self._ordered.append(card)
        self._sync_card_widths()

    def _sync_card_widths(self) -> None:
        if not self._ordered:
            return
        width = max(card.ideal_width() for card in self._ordered)
        for card in self._ordered:
            card.set_card_width(width)
        self.updateGeometry()

    def set_current(self, key: str) -> None:
        card = self.cards.get(key)
        if card is not None and not card.isChecked():
            blocked_group = self.group.blockSignals(True)
            blocked_card = card.blockSignals(True)
            card.setChecked(True)
            card.blockSignals(blocked_card)
            self.group.blockSignals(blocked_group)
        for item in self._ordered:
            item.update()

    def _refresh_theme(self) -> None:
        self.set_current(theme.active_name())
        self._sync_card_widths()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.FontChange, QEvent.StyleChange, QEvent.PolishRequest):
            self._sync_card_widths()

    def move_focus(self, current: ThemeCard, key: int) -> bool:
        if current not in self._ordered:
            return False
        idx = self._ordered.index(current)
        if key == Qt.Key_Left:
            target = self._ordered[(idx - 1) % len(self._ordered)]
        elif key == Qt.Key_Right:
            target = self._ordered[(idx + 1) % len(self._ordered)]
        elif key in (Qt.Key_Up, Qt.Key_Down):
            cur_geo = current.geometry()
            cur_cx, cur_y = cur_geo.center().x(), cur_geo.y()
            if key == Qt.Key_Down:
                candidates = [c for c in self._ordered if c.geometry().y() > cur_y + 2]
                if not candidates:
                    return False
                next_y = min(c.geometry().y() for c in candidates)
                row = [c for c in candidates if abs(c.geometry().y() - next_y) <= 2]
            else:
                candidates = [c for c in self._ordered if c.geometry().y() < cur_y - 2]
                if not candidates:
                    return False
                prev_y = max(c.geometry().y() for c in candidates)
                row = [c for c in candidates if abs(c.geometry().y() - prev_y) <= 2]
            target = min(row, key=lambda c: abs(c.geometry().center().x() - cur_cx))
        else:
            return False
        target.setFocus(Qt.OtherFocusReason)
        return True
