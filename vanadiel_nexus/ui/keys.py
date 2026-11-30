"""App-wide keyboard and wheel rules (I-36, LC-40).

- The number-pad Enter (Qt Key_Enter, with the keypad modifier) counts as Return everywhere.
- Enter presses the focused button, like Space. Qt only does that for buttons inside a dialog that are
  auto-default; here it works on any push or tool button, and no button is made a dialog default.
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


class _EnterPressesButtons(QObject):
    def eventFilter(self, obj, event):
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
