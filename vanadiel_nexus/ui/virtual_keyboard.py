"""Virtual keyboard for the Hotkeys page (LC-47 slice H2).

Draws one of the layouts in `core/keyboard_layouts.py`, scaled to the widget's width, and colours each key by what it
does on the layer shown (the modifier keys that are toggled on):

    free      plain key            mine      accent: one of your Nexus hotkeys
    game      dimmed: set by the game / Windower / an addon           conflict  amber
    editing   strong accent: the key being set right now
    unusable  faint, no border: the gear framework can't bind it (e.g. [ ; ,)

The page owns the meaning; the widget just paints states, shows a tooltip per key and reports clicks.
`key_event_parts` turns a real key press into (modifiers, Windower key name) for "press the key you want".
"""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from ..core import hotkey_profile, keyboard_layouts as kl
from . import theme

STATES = ('free', 'mine', 'game', 'conflict', 'editing')
MAX_UNIT = 40.0
MIN_UNIT = 18.0
_GAP = 4.0
_ROW_GAP = 0.3          # extra space (in units) under the F-row


def _rgba(hex_color: str, alpha: int) -> QColor:
    c = QColor(hex_color)
    c.setAlpha(alpha)
    return c


class VirtualKeyboard(QWidget):
    key_clicked = Signal(str)          # Windower key name of a bindable key
    modifier_clicked = Signal(str)     # 'ctrl' / 'alt' / 'shift' / 'win'

    def __init__(self, layout_id: str = kl.DEFAULT_LAYOUT, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._layout = kl.get_layout(layout_id)
        self._layer = frozenset()
        self._states = {}
        self._tips = {}
        self._pressed_mods = frozenset()
        self._pressed_key = None
        self._hover = None
        self._rects = []               # [(QRectF, Key)]
        self._rects_for = None

    # ---- public API ----
    @property
    def layout_id(self) -> str:
        return self._layout.id

    def set_layout(self, layout_id: str) -> None:
        self._layout = kl.get_layout(layout_id)
        self._rects_for = None
        self.updateGeometry()
        self.update()

    def set_layer(self, modifiers) -> None:
        self._layer = frozenset(modifiers or ())
        self.update()

    def layer(self) -> frozenset:
        return self._layer

    def set_states(self, states: dict) -> None:
        """Windower key name -> one of STATES (missing = free) for the layer shown."""
        self._states = dict(states or {})
        self.update()

    def set_tooltips(self, tips: dict) -> None:
        self._tips = dict(tips or {})

    def set_pressed(self, modifiers=(), key: str | None = None) -> None:
        """Light up the keys of a combo being pressed (key capture)."""
        self._pressed_mods = frozenset(modifiers or ())
        self._pressed_key = key
        self.update()

    def state_of(self, name: str) -> str:
        if not hotkey_profile.key_supported(name):
            return 'unusable'
        return self._states.get(name, 'free')

    # ---- geometry ----
    def _unit(self, width: float) -> float:
        units = kl.layout_width(self._layout)
        return max(MIN_UNIT, min(MAX_UNIT, (width - 8) / units))

    def _total_height(self, unit: float) -> float:
        extra = _ROW_GAP if self._layout.row_gap_after >= 0 else 0
        return unit * (len(self._layout.rows) + extra) + 8

    def sizeHint(self) -> QSize:
        width = int(kl.layout_width(self._layout) * 38 + 8)
        return QSize(width, int(self._total_height(38)))

    def minimumSizeHint(self) -> QSize:
        return QSize(int(kl.layout_width(self._layout) * MIN_UNIT + 8), int(self._total_height(MIN_UNIT)))

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return int(self._total_height(self._unit(width)))

    def resizeEvent(self, event):
        # Inside a splitter heightForWidth isn't honoured: hold the height the keys need at this width instead.
        need = self.heightForWidth(self.width())
        if self.minimumHeight() != need:
            self.setMinimumHeight(need)
        super().resizeEvent(event)

    def key_rects(self):
        size = (self.width(), self.height(), self._layout.id)
        if self._rects_for == size:
            return self._rects
        unit = self._unit(self.width())
        x0 = (self.width() - kl.layout_width(self._layout) * unit) / 2
        y = 4.0
        rects = []
        for index, row in enumerate(self._layout.rows):
            x = x0
            for key in row:
                if key.name:
                    rects.append((QRectF(x + _GAP / 2, y + _GAP / 2, key.width * unit - _GAP,
                                         key.rows * unit - _GAP), key))
                x += key.width * unit
            y += unit + (unit * _ROW_GAP if index == self._layout.row_gap_after else 0)
        self._rects, self._rects_for = rects, size
        return rects

    def key_at(self, pos) -> kl.Key | None:
        point = QPointF(pos)
        for rect, key in self.key_rects():
            if rect.contains(point):
                return key
        return None

    def rect_of(self, name: str) -> QRectF | None:
        for rect, key in self.key_rects():
            if key.name == name:
                return rect
        return None

    # ---- painting ----
    def _colors(self, key: kl.Key):
        """(fill, edge, ink, bold) for one key."""
        name = key.name
        if name in kl.MODIFIER_KEYS:
            on = name in self._layer or name in self._pressed_mods
            if on:
                return QColor(theme.ACCENT_STRONG), QColor(theme.ACCENT), QColor(theme.BG), True
            return QColor(theme.SURFACE_2), QColor(theme.BORDER), QColor(theme.MUTED), False
        if name == self._pressed_key:
            return _rgba(theme.ACCENT, 90), QColor(theme.ACCENT), QColor(theme.TEXT), True
        state = self.state_of(name)
        if state == 'editing':
            return _rgba(theme.ACCENT, 90), QColor(theme.ACCENT), QColor(theme.TEXT), True
        if state == 'mine':
            return _rgba(theme.ACCENT, 40), QColor(theme.ACCENT), QColor(theme.ACCENT), False
        if state == 'conflict':
            return _rgba(theme.WARNING, 45), QColor(theme.WARNING), QColor(theme.WARNING), False
        if state == 'game':
            return QColor(theme.BG), QColor(theme.BORDER), QColor(theme.FAINT), False
        if state == 'unusable':
            return QColor(theme.BG), _rgba(theme.BORDER, 90), _rgba(theme.FAINT, 150), False
        return QColor(theme.SURFACE_2), QColor(theme.BORDER), QColor(theme.TEXT), False

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        unit = self._unit(self.width())
        font = QFont(theme.UI_FONT)
        font.setPixelSize(max(theme.MIN_TEXT_PX - 2, round(unit * 0.31)))
        for rect, key in self.key_rects():
            fill, edge, ink, bold = self._colors(key)
            if key.name == self._hover and key.name not in kl.MODIFIER_KEYS:
                edge = QColor(theme.TEXT)
            painter.setPen(QPen(edge, 1.2))
            painter.setBrush(fill)
            painter.drawRoundedRect(rect, 5, 5)
            font.setBold(bold)
            painter.setFont(font)
            painter.setPen(ink)
            painter.drawText(rect, Qt.AlignCenter, key.label)
        painter.end()

    # ---- mouse ----
    def _tip_for(self, key: kl.Key) -> str:
        if key.name in kl.MODIFIER_KEYS:
            return f'Click to show what {key.label}+key does.'
        if key.name in self._tips:
            return self._tips[key.name]
        if self.state_of(key.name) == 'unusable':
            return f'{key.label}: the gear framework can\'t use this key for a hotkey.'
        if self._layout.fn_row and key.name.startswith('f') and key.name[1:].isdigit():
            return f'{key.label} (Fn layer on this keyboard): free.'
        return f'{key.label}: free.'

    def mouseMoveEvent(self, event):
        key = self.key_at(event.position())
        name = key.name if key else None
        if name != self._hover:
            self._hover = name
            self.update()
            if key:
                QToolTip.showText(event.globalPosition().toPoint(), self._tip_for(key), self)
            else:
                QToolTip.hideText()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._hover = None
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        key = self.key_at(event.position()) if event.button() == Qt.LeftButton else None
        if key is None:
            return super().mousePressEvent(event)
        if key.name in kl.MODIFIER_KEYS and key.name != 'apps':
            self.modifier_clicked.emit(key.name)
        elif hotkey_profile.key_supported(key.name):
            self.key_clicked.emit(key.name)
        event.accept()


# ---- real key presses -> Windower names ------------------------------------------------------------------------

_VK = {0x1B: 'escape', 0x09: 'tab', 0x0D: 'enter', 0x20: 'space', 0x08: 'backspace', 0x2D: 'insert', 0x2E: 'delete',
       0x24: 'home', 0x23: 'end', 0x21: 'pageup', 0x22: 'pagedown', 0x26: 'up', 0x28: 'down', 0x25: 'left',
       0x27: 'right', 0xC0: '`', 0xBD: '-', 0xBB: '=', 0xDB: '[', 0xDD: ']', 0xDC: '\\', 0xBA: ';', 0xDE: "'",
       0xBC: ',', 0xBE: '.', 0xBF: '/', 0x6A: 'numpad*', 0x6B: 'numpad+', 0x6D: 'numpad-', 0x6E: 'numpad.',
       0x6F: 'numpad/', 0x14: 'capslock', 0x90: 'numlock', 0x2C: 'printscreen', 0x91: 'scrolllock', 0x13: 'pause'}
_VK.update({0x41 + i: chr(ord('a') + i) for i in range(26)})
_VK.update({0x30 + i: str(i) for i in range(10)})
_VK.update({0x60 + i: f'numpad{i}' for i in range(10)})
_VK.update({0x70 + i: f'f{i + 1}' for i in range(12)})
_MODIFIER_VK = {0x10, 0x11, 0x12, 0x5B, 0x5C, 0x5D, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5}

_QT_KEYS = {Qt.Key_Escape: 'escape', Qt.Key_Tab: 'tab', Qt.Key_Backtab: 'tab', Qt.Key_Return: 'enter',
            Qt.Key_Enter: 'enter', Qt.Key_Space: 'space', Qt.Key_Backspace: 'backspace', Qt.Key_Insert: 'insert',
            Qt.Key_Delete: 'delete', Qt.Key_Home: 'home', Qt.Key_End: 'end', Qt.Key_PageUp: 'pageup',
            Qt.Key_PageDown: 'pagedown', Qt.Key_Up: 'up', Qt.Key_Down: 'down', Qt.Key_Left: 'left',
            Qt.Key_Right: 'right', Qt.Key_QuoteLeft: '`', Qt.Key_Minus: '-', Qt.Key_Equal: '=',
            Qt.Key_BracketLeft: '[', Qt.Key_BracketRight: ']', Qt.Key_Backslash: '\\', Qt.Key_Semicolon: ';',
            Qt.Key_Apostrophe: "'", Qt.Key_Comma: ',', Qt.Key_Period: '.', Qt.Key_Slash: '/',
            Qt.Key_Asterisk: '*', Qt.Key_Plus: '+'}
_QT_KEYPAD = {Qt.Key_Asterisk: 'numpad*', Qt.Key_Plus: 'numpad+', Qt.Key_Minus: 'numpad-', Qt.Key_Period: 'numpad.',
              Qt.Key_Slash: 'numpad/', Qt.Key_Enter: 'numpadenter', Qt.Key_Return: 'numpadenter'}
_QT_MODIFIER_KEYS = {Qt.Key_Control, Qt.Key_Alt, Qt.Key_Shift, Qt.Key_Meta, Qt.Key_Menu, Qt.Key_AltGr}


def event_modifiers(modifiers) -> frozenset:
    mods = set()
    if modifiers & Qt.ControlModifier:
        mods.add('ctrl')
    if modifiers & Qt.AltModifier:
        mods.add('alt')
    if modifiers & Qt.ShiftModifier:
        mods.add('shift')
    if modifiers & Qt.MetaModifier:
        mods.add('win')
    return frozenset(mods)


def key_event_parts(event) -> tuple[frozenset, str | None]:
    """(modifiers, Windower key name) for a QKeyEvent. The name is None while only modifiers are held."""
    mods = event_modifiers(event.modifiers())
    keypad = bool(event.modifiers() & Qt.KeypadModifier)
    vk = event.nativeVirtualKey() if hasattr(event, 'nativeVirtualKey') else 0
    if vk in _MODIFIER_VK or event.key() in _QT_MODIFIER_KEYS:
        return mods, None
    if vk and vk in _VK:
        name = _VK[vk]
        if name == 'enter' and keypad:
            name = 'numpadenter'
        return mods, name
    key = event.key()
    if keypad:
        if Qt.Key_0 <= key <= Qt.Key_9:
            return mods, f'numpad{key - Qt.Key_0}'
        if key in _QT_KEYPAD:
            return mods, _QT_KEYPAD[key]
    if Qt.Key_A <= key <= Qt.Key_Z:
        return mods, chr(ord('a') + key - Qt.Key_A)
    if Qt.Key_0 <= key <= Qt.Key_9:
        return mods, str(key - Qt.Key_0)
    if Qt.Key_F1 <= key <= Qt.Key_F12:
        return mods, f'f{key - Qt.Key_F1 + 1}'
    return mods, _QT_KEYS.get(key)
