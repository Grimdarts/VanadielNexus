"""App-wide keyboard rules (I-36).

- The number-pad Enter (Qt Key_Enter, with the keypad modifier) counts as Return everywhere.
- Enter presses the focused button, like Space. Qt only does that for buttons inside a dialog that are
  auto-default; here it works on any push or tool button, and no button is made a dialog default.
"""
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QAbstractButton, QApplication, QCheckBox, QRadioButton

ENTER_KEYS = (Qt.Key_Return, Qt.Key_Enter)


def is_enter(event) -> bool:
    """Return or the number-pad Enter with no modifier keys held (the keypad flag itself is allowed)."""
    return event.key() in ENTER_KEYS and not (event.modifiers() & ~Qt.KeypadModifier)


class _EnterPressesButtons(QObject):
    def eventFilter(self, obj, event):
        if (event.type() == QEvent.KeyPress and isinstance(obj, QAbstractButton)
                and not isinstance(obj, (QCheckBox, QRadioButton)) and obj is QApplication.focusWidget()
                and is_enter(event) and not event.isAutoRepeat()):
            if obj.isEnabled() and obj.isVisible():
                obj.click()
            return True
        return False


def install(app) -> None:
    """Install once per application (theme.apply runs again when the text size changes)."""
    if getattr(app, '_vn_enter_filter', None) is None:
        app._vn_enter_filter = _EnterPressesButtons(app)
        app.installEventFilter(app._vn_enter_filter)
