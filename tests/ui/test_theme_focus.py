"""A8: keyboard focus must be visible on every button kind, including cyan primary buttons."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture
def themed(qtbot):
    from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout
    from vanadiel_nexus.ui import theme, widgets
    app = QApplication.instance()
    previous = app.styleSheet()
    theme.apply(app)
    host = QWidget()
    layout = QVBoxLayout(host)
    qtbot.addWidget(host)
    yield host, layout, widgets
    app.setStyleSheet(previous)


def fill_colour(button):
    image = button.grab().toImage()
    middle = image.height() // 2
    # The border at the left edge and the fill just inside it, both left of the text.
    return image.pixelColor(0, middle).name(), image.pixelColor(4, middle).name()


@pytest.mark.parametrize('kind', ['primary', 'danger-fill', None])
def test_focused_button_looks_different_from_unfocused(qtbot, themed, kind):
    host, layout, widgets = themed
    focused = widgets.button('Copy slot line', kind) if kind else widgets.button('Copy slot line')
    other = widgets.button('Other')
    layout.addWidget(focused)
    layout.addWidget(other)
    host.show()
    host.activateWindow()
    other.setFocus()
    qtbot.waitUntil(other.hasFocus, timeout=2000)
    before = fill_colour(focused)
    focused.setFocus()
    qtbot.waitUntil(focused.hasFocus, timeout=2000)
    assert fill_colour(focused) != before
