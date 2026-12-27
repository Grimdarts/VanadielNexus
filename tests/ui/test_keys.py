"""I-36: Enter (main or number pad) presses a focused button anywhere in the app, without making any
button a dialog default."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QLineEdit, QPushButton, QScrollArea,
                               QSlider, QSpinBox, QTabBar, QToolButton, QVBoxLayout, QWidget)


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


def test_holding_enter_on_a_button_never_reaches_a_dialog_default(qtbot, host):
    """Review of I-36: held-down Enter repeats. They must not travel up to a dialog and press its default button."""
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    dialog = QDialog()
    qtbot.addWidget(dialog)
    layout = QVBoxLayout(dialog)
    focused, default = QPushButton('Keep'), QPushButton('Discard')
    focused.setAutoDefault(False)
    default.setDefault(True)
    layout.addWidget(focused)
    layout.addWidget(default)
    hits = []
    focused.clicked.connect(lambda: hits.append('keep'))
    default.clicked.connect(lambda: hits.append('discard'))
    dialog.show()
    focused.setFocus()
    qtbot.waitUntil(focused.hasFocus, timeout=2000)
    QApplication.sendEvent(focused, QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.NoModifier, '\r', True))
    assert hits == []


@pytest.mark.parametrize('kind', [QComboBox, QSpinBox, QSlider, QTabBar])
def test_wheel_over_unfocused_field_scrolls_nearest_area(qtbot, host, kind):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent

    outer = QScrollArea()
    host.layout().addWidget(outer)
    outer_panel = QWidget()
    outer_panel.setFixedSize(280, 500)
    outer.setWidget(outer_panel)
    inner = QScrollArea(outer_panel)
    inner.setGeometry(0, 0, 240, 100)
    panel = QWidget()
    panel.setFixedSize(210, 400)
    inner.setWidget(panel)
    field = kind(panel)
    if isinstance(field, QComboBox):
        field.addItems(['First', 'Second'])
        value = field.currentIndex
    elif isinstance(field, QTabBar):
        field.addTab('First')
        field.addTab('Second')
        value = field.currentIndex
    else:
        field.setRange(0, 10)
        field.setValue(5)
        value = field.value
    initial = value()
    focus = QLineEdit(panel)
    focus.move(0, 40)
    host.resize(340, 220)
    host.show()
    focus.setFocus()
    qtbot.waitUntil(focus.hasFocus, timeout=2000)

    def wheel():
        pos = field.rect().center()
        return QWheelEvent(QPointF(pos), QPointF(field.mapToGlobal(pos)), QPoint(), QPoint(0, -120),
                           Qt.NoButton, Qt.NoModifier, Qt.ScrollUpdate, False)

    QApplication.sendEvent(field, wheel())
    assert value() == initial
    scroll = inner.verticalScrollBar()
    assert scroll.value() > 0
    assert outer.verticalScrollBar().value() == 0

    field.setFocus()
    qtbot.waitUntil(field.hasFocus, timeout=2000)
    scroll.setValue(0)
    QApplication.sendEvent(field, wheel())
    if kind is QTabBar:             # the wheel never switches tabs
        assert value() == initial
        assert scroll.value() > 0
        return
    assert value() != initial       # selected: the wheel is for the field
    assert scroll.value() == 0
    if kind is QSpinBox:
        return

    # Scrolling the page somewhere else lets go of it, so it can't change as it slides under the mouse.
    changed, pos = value(), QPointF(200, 90)
    viewport = inner.viewport()
    QApplication.sendEvent(viewport, QWheelEvent(pos, QPointF(viewport.mapToGlobal(pos)), QPoint(), QPoint(0, 120),
                                                 Qt.NoButton, Qt.NoModifier, Qt.ScrollUpdate, False))
    assert not field.hasFocus()
    QApplication.sendEvent(field, wheel())
    assert value() == changed


@pytest.mark.parametrize('key, modifier', [(Qt.Key_Return, Qt.NoModifier), (Qt.Key_Enter, Qt.KeypadModifier)])
def test_an_armed_key_capture_button_takes_enter_as_a_key(qtbot, host, key, modifier):
    """Hotkeys page: 'Set a key' waiting for a key gets Enter / Num Enter instead of being clicked again."""
    from vanadiel_nexus.ui.pages.hotkeys import CaptureButton
    button = CaptureButton('Set a key')
    host.layout().addWidget(button)
    pressed, captured = [], []
    button.clicked.connect(lambda: pressed.append(1))
    button.captured.connect(lambda mods, name: captured.append(name))
    host.show()
    button.arm(True)
    qtbot.waitUntil(button.hasFocus, timeout=2000)
    qtbot.keyClick(button, key, modifier)
    assert pressed == [] and len(captured) == 1 and captured[0] in ('enter', 'numpadenter')


@pytest.mark.parametrize('kind', [QComboBox, QSpinBox])
def test_a_wheel_turn_never_gives_a_field_focus(qtbot, host, kind):
    """Live check G1 (2026-12-07): Qt's WheelFocus focused the field on a real wheel turn before the app filter
    ran, so the wheel changed Compare against. Fields must take focus from a click or Tab only."""
    field = kind()
    host.layout().addWidget(field)
    host.show()
    qtbot.waitExposed(host)
    assert field.focusPolicy() == Qt.StrongFocus


def test_long_dropdowns_scroll_after_a_screenful(qtbot, host):
    from vanadiel_nexus.ui import keys
    field = QComboBox()
    field.addItems([f'sets.item{i}' for i in range(60)])
    custom = QComboBox()
    custom.setMaxVisibleItems(5)
    host.layout().addWidget(field)
    host.layout().addWidget(custom)
    host.show()
    qtbot.waitExposed(host)
    assert field.maxVisibleItems() == keys.POPUP_ROWS
    assert custom.maxVisibleItems() == 5


def test_theme_lets_dropdowns_honour_the_row_limit():
    from vanadiel_nexus.ui import theme
    assert 'combobox-popup: 0' in theme.stylesheet()
