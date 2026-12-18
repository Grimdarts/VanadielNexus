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


@pytest.mark.parametrize('kind', ['primary', 'danger-fill', 'ghost', None])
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


def test_ghost_button_looks_pressable_against_background(qtbot, themed):
    """S43: text-only (ghost) buttons share a visible button surface and border across the app."""
    from vanadiel_nexus.ui import theme

    host, layout, widgets = themed
    host.setObjectName('Content')
    btn = widgets.button('Add action…', 'ghost')
    layout.addWidget(btn)
    host.show()
    qtbot.wait(20)
    edge, interior = fill_colour(btn)
    assert edge != theme.BG.lower()
    assert interior != theme.BG.lower()
    assert edge != interior


def test_tooltips_wake_up_in_under_half_a_second(qtbot, themed):
    """I-35: Qt's default wake-up delay (700 ms) felt like no tooltip; the app sets about 450 ms once at start."""
    from PySide6.QtWidgets import QApplication, QStyle
    from vanadiel_nexus.ui import theme
    delay = QApplication.instance().style().styleHint(QStyle.SH_ToolTip_WakeUpDelay)
    assert 400 <= delay <= 500 and delay == theme.TOOLTIP_DELAY_MS
    theme.apply(QApplication.instance(), 1.3)   # changing the text size keeps it
    assert QApplication.instance().style().styleHint(QStyle.SH_ToolTip_WakeUpDelay) == theme.TOOLTIP_DELAY_MS
