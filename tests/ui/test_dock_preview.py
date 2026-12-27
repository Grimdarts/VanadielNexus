"""Tests for S66 shared docking preview wrapper on Combat Parser and G13 overlay cards."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from tests.ui.test_layout import ctx, win  # noqa: F401 (pytest fixture)
from vanadiel_nexus.core import overlay_look
from vanadiel_nexus.ui.addon_bar import G13Preview, ParserBoardPreview
from vanadiel_nexus.ui.dock_preview import DockPreviewWrapper
from vanadiel_nexus.ui.pages.addons import AddonsPage
from vanadiel_nexus.ui.pages.g13 import G13Page


def _img_bytes(widget) -> bytes:
    img = widget.grab().toImage().convertToFormat(QImage.Format_ARGB32)
    ptr = img.constBits()
    return bytes(ptr[: img.sizeInBytes()])


def test_shared_wrapper_used_on_parser_and_g13_cards(ctx, qtbot):
    addons = AddonsPage(ctx)
    qtbot.addWidget(addons)
    g13 = G13Page(ctx)
    qtbot.addWidget(g13)

    assert isinstance(addons._parser_dock_wrap, DockPreviewWrapper)
    assert addons._parser_dock_wrap.preview is addons._parser_preview
    assert isinstance(g13.overlay_dock_wrap, DockPreviewWrapper)
    assert g13.overlay_dock_wrap.preview is g13.overlay_preview
    assert "<bound method" not in g13.overlay_dock_wrap.readout
    assert g13.overlay_dock_wrap.readout.startswith("G13 · M1 · ")


def test_dock_off_does_nothing_and_hides_tab(ctx, qtbot):
    preview = ParserBoardPreview()
    wrap = DockPreviewWrapper(preview, label="Parser", default_edge="right", show_status_dot=True)
    qtbot.addWidget(wrap)
    wrap.resize(340, 192)
    wrap.show()

    wrap.configure_dock(
        enabled=False, edge="right", tab="live", slide="smooth",
        look=overlay_look.themes()["nexus"],
    )
    assert wrap.tab_button.isHidden()
    assert not wrap.preview.isHidden()
    assert wrap.preview.geometry().size() == wrap.size()
    assert not wrap.is_animating

    # Toggling while docking is off must do nothing.
    wrap.toggle()
    assert wrap.tab_button.isHidden()
    assert not wrap.is_animating
    assert wrap.tab_button.focusPolicy() == Qt.NoFocus


def test_edges_and_tab_styles_position_and_render_distinctly(ctx, qtbot):
    addons = AddonsPage(ctx)
    qtbot.addWidget(addons)
    addons.resize(1280, 900)
    addons.show()
    addons._nexus_bars["combat_parser"].set_expanded(True)
    qtbot.wait(10)

    wrap = addons._parser_dock_wrap
    ctx.settings.set("parser_dock", True)
    addons._refresh_all_previews()
    qtbot.wait(5)
    assert wrap.dock_enabled is True
    assert wrap.docked is True
    assert not wrap.tab_button.isHidden()
    assert wrap.preview.isHidden()

    # Check all 4 edges place the tab flush against the chosen edge.
    w, h = wrap.width(), wrap.height()
    for edge in ("left", "right", "top", "bottom"):
        ctx.settings.set("parser_dock_edge", edge)
        addons._refresh_all_previews()
        qtbot.wait(5)
        r = wrap.tab_button.geometry()
        if edge == "left":
            assert r.left() == 0
        elif edge == "right":
            assert r.right() >= w - 2
        elif edge == "top":
            assert r.top() == 0
        else:
            assert r.bottom() >= h - 2

    # Check all 3 tab styles render distinct widths/pixels.
    ctx.settings.set("parser_dock_edge", "right")
    captures = {}
    for style in ("arrow", "label", "live"):
        ctx.settings.set("parser_dock_tab", style)
        addons._refresh_all_previews()
        qtbot.wait(5)
        captures[style] = (wrap.tab_button.width(), _img_bytes(wrap))
    assert captures["arrow"][0] < captures["label"][0] < captures["live"][0]
    assert len({px for _w, px in captures.values()}) == 3


def test_instant_and_smooth_slide_plus_keyboard_and_hide_stops_timer(qtbot):
    now = [10.0]
    preview = G13Preview()
    wrap = DockPreviewWrapper(preview, label="G13", default_edge="bottom", clock=lambda: now[0])
    qtbot.addWidget(wrap)
    wrap.resize(360, 204)
    wrap.show()

    look = overlay_look.themes()["nexus"]

    # Instant mode: click jumps immediately without starting timer.
    wrap.configure_dock(enabled=True, edge="bottom", tab="live", slide="instant", look=look, readout="G13 · M1 · DRG")
    assert wrap.docked is True and wrap.progress == 0.0
    qtbot.mouseClick(wrap.tab_button, Qt.LeftButton)
    assert wrap.docked is False
    assert wrap.progress == 1.0
    assert not wrap.is_animating
    assert not wrap.preview.isHidden()

    # Keyboard Space and Enter toggle back and forth.
    wrap.tab_button.setFocus()
    qtbot.keyClick(wrap.tab_button, Qt.Key_Space)
    assert wrap.docked is True and wrap.progress == 0.0
    qtbot.keyClick(wrap.tab_button, Qt.Key_Return)
    assert wrap.docked is False and wrap.progress == 1.0

    # Smooth mode: starts timer and follows 0.25 s cubic ease-out, matching dock.lua.
    wrap.configure_dock(enabled=True, edge="bottom", tab="live", slide="smooth", look=look, readout="G13 · M1 · DRG")
    qtbot.keyClick(wrap.tab_button, Qt.Key_Space)  # open -> docked
    assert wrap.docked is True
    assert wrap.is_animating

    now[0] += 0.125  # halfway through 0.25 s: 1 - (1 - 0.5)^3 = 0.875 -> progress = 1.0 + (0.0 - 1.0)*0.875 = 0.125
    wrap._step_animation()
    assert 0.10 < wrap.progress < 0.15
    assert wrap.is_animating

    now[0] += 0.15  # past 0.25 s -> finishes and stops timer
    wrap._step_animation()
    assert wrap.progress == 0.0
    assert not wrap.is_animating

    # Hiding mid-animation immediately stops timer and snaps cleanly.
    qtbot.mouseClick(wrap.tab_button, Qt.LeftButton)
    assert wrap.docked is False and wrap.is_animating
    wrap.hide()
    assert not wrap.is_animating
    assert wrap.progress == 1.0

    # Turning docking off mid-animation stops timer and restores normal preview.
    wrap.show()
    qtbot.mouseClick(wrap.tab_button, Qt.LeftButton)
    assert wrap.is_animating
    wrap.configure_dock(enabled=False, edge="bottom", tab="live", slide="smooth", look=look)
    assert not wrap.is_animating
    assert wrap.tab_button.isHidden()
    assert not wrap.preview.isHidden()


@pytest.mark.parametrize("make, label", [(ParserBoardPreview, "Parser"), (G13Preview, "G13")])
@pytest.mark.parametrize("edge", ["left", "right", "top", "bottom"])
@pytest.mark.parametrize("size_pct", [60, 100, 200])
def test_open_tab_sits_beside_the_board_on_a_wide_card(qtbot, make, label, edge, size_pct):
    preview = make()
    preview.set_style(overlay_look.themes()["nexus"], size_pct)
    wrap = DockPreviewWrapper(preview, label=label, default_edge=edge)
    qtbot.addWidget(wrap)
    wrap.resize(900, wrap.height())
    wrap.show()
    wrap.configure_dock(enabled=True, edge=edge, tab="live", slide="instant", look=overlay_look.themes()["nexus"])
    wrap.toggle("open")
    board, tab = preview.geometry(), wrap.tab_button.geometry()
    base_w, base_h, pad_x, pad_y = preview._board_frame()
    fit = min(1.0, (board.width() - pad_x) / (base_w * size_pct / 100), (board.height() - pad_y) / (base_h * size_pct / 100))
    drawn = base_w if edge in ("left", "right") else base_h
    room = board.width() if edge in ("left", "right") else board.height()
    assert room - drawn * size_pct / 100 * fit <= 14      # only the preview's own margin around the board
    assert {"left": tab.left() == board.right() + 1, "right": tab.right() + 1 == board.left(),
            "top": tab.top() == board.bottom() + 1, "bottom": tab.bottom() + 1 == board.top()}[edge]
    assert {"left": board.left() == 0, "right": board.right() == wrap.width() - 1,
            "top": board.top() == 0, "bottom": board.bottom() == wrap.height() - 1}[edge]
