"""I28 (live test 2026-12-12): long custom QMessageBox buttons showed `e the slot a` until fitted."""
from PySide6.QtWidgets import QMessageBox

from vanadiel_nexus.ui import theme
from vanadiel_nexus.ui.pages.sets import REMOVE_CHOICES


def test_fit_buttons_keeps_every_remove_choice_readable(qtbot):
    box = QMessageBox()
    qtbot.addWidget(box)
    box.setText('midcast.Cure · Ring 1')
    buttons = [box.addButton(label, QMessageBox.AcceptRole) for label, _ in REMOVE_CHOICES.values()]
    box.addButton(QMessageBox.Cancel)
    theme.fit_buttons(box)
    box.show()
    qtbot.waitExposed(box)
    for button in buttons:
        assert button.width() >= button.fontMetrics().horizontalAdvance(button.text()) + 8, button.text()


def test_every_popup_gets_the_theme_title_bar_once(qtbot, qapp, monkeypatch):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QMessageBox
    from vanadiel_nexus.ui import keys, theme
    keys.install(qapp)
    asked = []
    monkeypatch.setattr(theme, "_set_caption", asked.append)

    def close():
        box = qapp.activeModalWidget()
        assert asked == [box] and box._theme_caption
        box.done(0)

    QTimer.singleShot(50, close)
    QMessageBox.information(None, "Framework updated", "Done")      # the static helpers never call title_bar
    assert len(asked) == 1
