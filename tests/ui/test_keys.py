"""I-36: Enter (main or number pad) presses a focused button anywhere in the app, without making any
button a dialog default."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QLineEdit, QPushButton, QToolButton, QVBoxLayout, QWidget


@pytest.fixture
def host(qtbot):
    from vanadiel_nexus.ui import keys
    keys.install(QApplication.instance())
    widget = QWidget()
    QVBoxLayout(widget)
    qtbot.addWidget(widget)
    return widget


@pytest.mark.parametrize('key, modifier', [(Qt.Key_Return, Qt.NoModifier), (Qt.Key_Enter, Qt.KeypadModifier)])
@pytest.mark.parametrize('kind', [QPushButton, QToolButton])
def test_enter_presses_the_focused_button(qtbot, host, kind, key, modifier):
    button = kind()
    button.setText('Go')
    host.layout().addWidget(button)
    pressed = []
    button.clicked.connect(lambda: pressed.append(1))
    host.show()
    button.setFocus()
    qtbot.waitUntil(button.hasFocus, timeout=2000)
    qtbot.keyClick(button, key, modifier)
    assert pressed == [1]


def test_install_twice_presses_once(qtbot, host):
    from vanadiel_nexus.ui import keys
    keys.install(QApplication.instance())
    button = QPushButton('Go')
    host.layout().addWidget(button)
    pressed = []
    button.clicked.connect(lambda: pressed.append(1))
    host.show()
    button.setFocus()
    qtbot.waitUntil(button.hasFocus, timeout=2000)
    qtbot.keyClick(button, Qt.Key_Return)
    assert pressed == [1]


def test_in_a_dialog_enter_presses_the_focused_button_not_another_one(qtbot, host):
    dialog = QDialog()
    qtbot.addWidget(dialog)
    layout = QVBoxLayout(dialog)
    first, second = QPushButton('Keep'), QPushButton('Discard')
    for b in (first, second):
        b.setAutoDefault(False)
        b.setDefault(False)
        layout.addWidget(b)
    hits = []
    first.clicked.connect(lambda: hits.append('keep'))
    second.clicked.connect(lambda: hits.append('discard'))
    dialog.show()
    second.setFocus()
    qtbot.waitUntil(second.hasFocus, timeout=2000)
    qtbot.keyClick(second, Qt.Key_Enter, Qt.KeypadModifier)
    assert hits == ['discard'] and not first.isDefault() and not second.isDefault()


def test_enter_in_a_text_box_is_left_alone(qtbot, host):
    box = QLineEdit()
    host.layout().addWidget(box)
    returned = []
    box.returnPressed.connect(lambda: returned.append(1))
    host.show()
    box.setFocus()
    qtbot.waitUntil(box.hasFocus, timeout=2000)
    qtbot.keyClick(box, Qt.Key_Enter, Qt.KeypadModifier)
    assert returned == [1]
