"""Sidebar icons (2026-11-30): every tab has one of our drawn icons, and each renders in every state colour."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _ink(pm):
    """How many pixels are not fully transparent (the icon's ink)."""
    img = pm.toImage()
    return sum(1 for y in range(img.height()) for x in range(img.width()) if img.pixelColor(x, y).alpha() > 0)


def test_every_nav_page_has_an_icon():
    from vanadiel_nexus.ui import main_window, nav_icons

    keys = [k for k, _cls in main_window.NAV] + [main_window.SETTINGS_ICON]
    assert len(keys) == 12
    assert len(set(keys)) == len(keys)
    assert main_window.PANEL_ICON not in keys
    assert set(keys) | {main_window.PANEL_ICON} == set(nav_icons.ICONS)


@pytest.mark.parametrize("ratio", [1.0, 1.5])
def test_every_icon_renders_in_every_state(qapp, ratio):
    from vanadiel_nexus.ui import nav_icons, theme

    states = [(theme.MUTED, theme.SURFACE), (theme.TEXT, theme.SURFACE_2), (theme.ACCENT, theme.NAV_SELECTED_BG)]
    for name in nav_icons.ICONS:
        for color, halo in states:
            pm = nav_icons.pixmap(name, color, 20, ratio, halo)
            assert pm.width() == round(20 * ratio) and pm.devicePixelRatio() == ratio
            assert _ink(pm) > 20, f"{name} drew almost nothing in {color}"


def test_icon_takes_the_requested_colour(qapp):
    from PySide6.QtGui import QColor
    from vanadiel_nexus.ui import nav_icons, theme

    img = nav_icons.pixmap("keyh", theme.ACCENT, 40).toImage()
    solid = [img.pixelColor(x, y) for y in range(40) for x in range(40) if img.pixelColor(x, y).alpha() == 255]
    assert solid and all(c.name() == QColor(theme.ACCENT).name() for c in solid)


def test_chain_gap_uses_the_row_background(qapp):
    from vanadiel_nexus.ui import nav_icons, theme

    assert f'stroke="{theme.NAV_SELECTED_BG}"' in nav_icons.svg("chain", theme.ACCENT, theme.NAV_SELECTED_BG)
    assert "{halo}" not in nav_icons.svg("chain", theme.MUTED, theme.SURFACE)


def test_sidebar_buttons_recolour_on_hover_and_selection(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path))
    from vanadiel_nexus.ui.main_window import NavButton

    btn = NavButton("chain", "Skillchain Calculator")
    qtbot.addWidget(btn)
    normal = btn.icon().pixmap(20).toImage()
    btn._hover = True
    btn._refresh_icon()
    hover = btn.icon().pixmap(20).toImage()
    btn.setChecked(True)
    selected = btn.icon().pixmap(20).toImage()
    assert normal != hover != selected != normal
