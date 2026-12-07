"""App-wide keyboard and wheel rules (I-36, LC-40).

- The number-pad Enter (Qt Key_Enter, with the keypad modifier) counts as Return everywhere.
- Enter presses the focused button, like Space. Qt only does that for buttons inside a dialog that are
  auto-default; here it works on any push or tool button, and no button is made a dialog default.
- The wheel over a dropdown or number box you haven't clicked scrolls the page; dropdown lists scroll after
  POPUP_ROWS rows (the theme sets combobox-popup: 0 so Qt honours that).
"""
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import (QAbstractButton, QAbstractScrollArea, QAbstractSpinBox, QApplication, QCheckBox,
                               QComboBox, QRadioButton)

ENTER_KEYS = (Qt.Key_Return, Qt.Key_Enter)


def is_enter(event) -> bool:
    """Return or the number-pad Enter with no modifier keys held (the keypad flag itself is allowed)."""
    return event.key() in ENTER_KEYS and not (event.modifiers() & ~Qt.KeypadModifier)


def forward_unfocused_wheel(widget, event) -> bool:
    """Send wheel input over an unfocused field to the nearest scroll area's viewport."""
    if event.type() != QEvent.Wheel or widget.hasFocus():
        return False
    parent = widget.parentWidget()
    while parent is not None and not isinstance(parent, QAbstractScrollArea):
        parent = parent.parentWidget()
    if parent is not None:
        viewport = parent.viewport()
        global_pos = event.globalPosition()
        forwarded = QWheelEvent(viewport.mapFromGlobal(global_pos), global_pos, event.pixelDelta(),
                                event.angleDelta(), event.buttons(), event.modifiers(), event.phase(),
                                event.inverted(), event.source(), event.pointingDevice())
        QApplication.sendEvent(viewport, forwarded)
    event.accept()
    return True


POPUP_ROWS = 16     # dropdown lists show this many rows, then scroll (Jason 2026-12-07: Compare against filled the screen)


def tame_field(widget) -> None:
    """Dropdowns and number boxes take focus only from a click or Tab, never from the wheel.

    Qt's default WheelFocus hands a field focus when a real wheel turn reaches it, before any event filter runs,
    so forward_unfocused_wheel saw a focused field and let the wheel change it (live check G1, 2026-12-07).
    """
    if widget.focusPolicy() == Qt.WheelFocus:
        widget.setFocusPolicy(Qt.StrongFocus)
    if isinstance(widget, QComboBox) and widget.maxVisibleItems() == 10:     # 10 = Qt's default; keep custom values
        widget.setMaxVisibleItems(POPUP_ROWS)


class _EnterPressesButtons(QObject):
    def eventFilter(self, obj, event):
        if event.type() == QEvent.Polish and isinstance(obj, (QComboBox, QAbstractSpinBox)):
            tame_field(obj)
            return False
        if (event.type() == QEvent.Wheel and isinstance(obj, (QComboBox, QAbstractSpinBox))
                and forward_unfocused_wheel(obj, event)):
            return True
        if (event.type() == QEvent.KeyPress and isinstance(obj, QAbstractButton)
                and not isinstance(obj, (QCheckBox, QRadioButton)) and obj is QApplication.focusWidget()
                and not getattr(obj, 'armed', False)          # a key-capture button takes Enter as a key
                and is_enter(event)):
            # One click per press. Repeats from a held key are swallowed too: let through, a plain button
            # ignores them and they would reach a dialog, which presses its default button.
            if not event.isAutoRepeat() and obj.isEnabled() and obj.isVisible():
                obj.click()
            return True
        return False


def install(app) -> None:
    """Install once per application (theme.apply runs again when the text size changes)."""
    if getattr(app, '_vn_enter_filter', None) is None:
        app._vn_enter_filter = _EnterPressesButtons(app)
        app.installEventFilter(app._vn_enter_filter)
