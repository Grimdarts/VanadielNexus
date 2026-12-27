"""UI tests for the redesigned Party Bars card, legacy snap preservation, greyed-out rules, and live preview."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtCore import QSize, QTimer
from PySide6.QtGui import QImage

from tests.ui.test_layout import ctx, win  # noqa: F401
from vanadiel_nexus.core import small_addons
from vanadiel_nexus.ui.pages.addons import AddonsPage


def _grab_bytes(widget) -> bytes:
    if widget.width() < 300 or widget.height() < 150:
        widget.resize(QSize(440, 216))
    img = widget.grab().toImage().convertToFormat(QImage.Format_ARGB32)
    ptr = img.constBits()
    return bytes(ptr[: img.sizeInBytes()])


def _connect_party_session(bridge, *, protocol: int | None):
    state = {"player_name": "Aldric", "main_job": "DRG", "sub_job": "SAM", "server": 1}
    if protocol is not None:
        state["party_bars_protocol"] = protocol
    bridge._sessions = {
        "s1": SimpleNamespace(
            session_id="s1",
            _session_challenge="c1",
            port=50101,
            key=("aldric", 1),
            connected_at=0.0,
            addon_state={},
            state=state,
        )
    }
    bridge._active_id = "s1"
    bridge.state = state
    bridge.connected = True


def test_party_bars_card_controls_order_defaults_and_never_writes_legacy_look(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1280, 900)
    page.show()
    page._nexus_bars["party_bars"].set_expanded(True)
    qtbot.wait(10)

    # Layout options and default
    assert [page._party_layout.itemData(i) for i in range(page._party_layout.count())] == [
        "stacked", "wide", "numbers",
    ]
    assert [page._party_layout.itemText(i) for i in range(page._party_layout.count())] == [
        "Stacked", "Wide", "Numbers only",
    ]
    assert page._party_layout.currentData() == "stacked"

    # Style options in exact order (Nexus Glass first)
    assert [page._party_style.itemData(i) for i in range(page._party_style.count())] == [
        "glass", "match", "crystal", "brass", "rune", "tactician", "nobox",
    ]
    assert [page._party_style.itemText(i) for i in range(page._party_style.count())] == [
        "Nexus Glass", "Game Match", "Aether Crystal", "Forged Brass",
        "Carved Runestone", "Vana'diel Tactician", "No Box",
    ]
    assert page._party_style.currentData() == "glass"

    # TP symbol: "Match the style" first, then the six symbols, each with a small picture
    assert [page._party_tp_symbol.itemData(i) for i in range(page._party_tp_symbol.count())] == [
        "auto", "hex", "diamond", "gear", "chevron", "rune", "bar",
    ]
    assert page._party_tp_symbol.itemText(0) == "Match the style"
    for idx in range(1, page._party_tp_symbol.count()):
        assert not page._party_tp_symbol.itemIcon(idx).isNull()

    # Defaults: snap ON, casting OFF, chat2 ON
    assert page._party_snap_cb.isChecked() is True
    assert page._party_casting_cb.isChecked() is False
    assert page._party_chat2_cb.isChecked() is True

    # Plain line under Snap explains coverage and click-through
    note = page._party_snap_note.text().lower()
    assert "party list" in note and "pet bar" in note and "clicks" in note

    # Place in Layout hidden while snapped, visible when free-standing
    assert page._party_stage.place_btn.isHidden()
    page._party_snap_cb.setChecked(False)
    assert not page._party_stage.place_btn.isHidden()

    # Mutating all new controls never writes legacy party_bars_look
    page._party_layout.setCurrentIndex(page._party_layout.findData("wide"))
    page._party_style.setCurrentIndex(page._party_style.findData("brass"))
    page._party_tp_symbol.setCurrentIndex(page._party_tp_symbol.findData("diamond"))
    page._party_casting_cb.setChecked(True)
    page._party_chat2_cb.setChecked(False)
    assert ctx.settings.get("party_bars_look") is None
    assert ctx.settings.get("party_bars_layout") == "wide"
    assert ctx.settings.get("party_bars_style") == "brass"
    assert ctx.settings.get("party_bars_snap") is False
    assert ctx.settings.get("party_bars_tp_symbol") == "diamond"
    assert ctx.settings.get("party_bars_casting") is True
    assert ctx.settings.get("party_bars_chat2") is False


@pytest.mark.parametrize("legacy_look,expected_layout", [("deck", "stacked"), ("stacked", "wide")])
def test_legacy_free_panel_keeps_snap_off_when_layout_saved_first_time(ctx, qtbot, legacy_look, expected_layout):
    """Trap check: old deck/stacked players had a free panel; saving layout for the first time must save snap=False."""
    ctx.settings.set("party_bars_look", legacy_look)
    page = AddonsPage(ctx)
    qtbot.addWidget(page)

    assert page._party_layout.currentData() == expected_layout
    assert page._party_snap_cb.isChecked() is False
    assert ctx.settings.get("party_bars_snap") is None

    new_layout = "wide" if expected_layout == "stacked" else "stacked"
    page._party_layout.setCurrentIndex(page._party_layout.findData(new_layout))

    assert ctx.settings.get("party_bars_layout") == new_layout
    assert ctx.settings.get("party_bars_snap") is False
    assert small_addons.party_bars_settings(ctx.settings)["snap"] is False
    assert page._party_snap_cb.isChecked() is False


def test_legacy_numbers_only_gets_normal_snap_on_default_when_switching_to_panel(ctx, qtbot):
    """Trap check: coming from Numbers only (legacy 'game') gets the normal default snap=True."""
    ctx.settings.set("party_bars_look", "game")
    page = AddonsPage(ctx)
    qtbot.addWidget(page)

    assert page._party_layout.currentData() == "numbers"
    assert page._party_snap_cb.isChecked() is False
    assert ctx.settings.get("party_bars_snap") is None

    page._party_layout.setCurrentIndex(page._party_layout.findData("stacked"))

    assert ctx.settings.get("party_bars_layout") == "stacked"
    assert ctx.settings.get("party_bars_snap") is None
    assert small_addons.party_bars_settings(ctx.settings)["snap"] is True
    assert page._party_snap_cb.isChecked() is True


def test_greyed_out_rules_show_reasons_and_never_mutate_saved_values(ctx, qtbot):
    ctx.settings.set("party_bars_theme", "crimson")
    ctx.settings.set("party_bars_font", "Consolas")
    ctx.settings.set("party_bars_tp_symbol", "gear")
    ctx.settings.set("party_bars_casting", True)
    ctx.settings.set("party_bars_snap", True)
    ctx.settings.set("party_buffs", True)
    ctx.settings.set("party_buffs_side", "right")
    ctx.settings.set("party_bars_chat2", False)

    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1280, 900)
    page.show()
    page._nexus_bars["party_bars"].set_expanded(True)
    qtbot.wait(10)

    # 1. Snapped + Nexus Glass: size, font, buff side greyed with reason; theme & chat2 enabled
    assert not page._party_size_slider.isEnabled()
    assert "snapped" in page._party_size_row.desc_lbl.text().lower()
    assert not page._party_font.isEnabled()
    assert "snapped" in page._party_font_row.desc_lbl.text().lower()
    assert not page._party_buffs_side.isEnabled()
    assert "snapped" in page._party_buffs_side_row.desc_lbl.text().lower()
    assert page._party_theme.isEnabled()
    assert page._party_chat2_cb.isEnabled()
    assert page._party_stage.place_btn.isHidden()

    # 2. Fixed-palette styles grey out Theme with reason without altering saved party_bars_theme
    for fixed_style in ("match", "crystal", "brass", "rune", "tactician"):
        page._party_style.setCurrentIndex(page._party_style.findData(fixed_style))
        assert not page._party_theme.isEnabled(), fixed_style
        assert "own colors" in page._party_theme_row.desc_lbl.text().lower()
        assert ctx.settings.get("party_bars_theme") == "crimson"

    # 3. No Box: Theme enabled, Snap greyed out with reason, Place in Layout visible, saved snap untouched
    page._party_style.setCurrentIndex(page._party_style.findData("nobox"))
    assert page._party_theme.isEnabled()
    assert not page._party_snap_cb.isEnabled()
    assert "no box" in page._party_snap_row.desc_lbl.text().lower()
    assert not page._party_stage.place_btn.isHidden()
    assert page._party_size_slider.isEnabled()
    assert page._party_font.isEnabled()
    assert page._party_buffs_side.isEnabled()
    assert not page._party_chat2_cb.isEnabled()
    assert ctx.settings.get("party_bars_snap") is True
    assert ctx.settings.get("party_bars_chat2") is False

    # 4. Numbers only: Style, Snap, TP symbol, Show casting greyed out; Theme enabled; saved values untouched
    page._party_layout.setCurrentIndex(page._party_layout.findData("numbers"))
    assert page._party_theme.isEnabled()
    assert not page._party_style.isEnabled()
    assert "numbers only" in page._party_style_row.desc_lbl.text().lower()
    assert not page._party_snap_cb.isEnabled()
    assert not page._party_tp_symbol.isEnabled()
    assert not page._party_casting_cb.isEnabled()
    assert ctx.settings.get("party_bars_style") == "nobox"
    assert ctx.settings.get("party_bars_snap") is True
    assert ctx.settings.get("party_bars_tp_symbol") == "gear"
    assert ctx.settings.get("party_bars_casting") is True
    assert ctx.settings.get("party_bars_font") == "Consolas"
    assert ctx.settings.get("party_buffs_side") == "right"


def test_party_bars_protocol_update_note(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page._nexus_bars["party_bars"].set_expanded(True)
    page.show()
    qtbot.wait(10)

    assert page._party_bars_update_note.isHidden()

    _connect_party_session(ctx.bridge, protocol=None)
    page._on_connection_changed()
    assert not page._party_bars_update_note.isHidden()

    _connect_party_session(ctx.bridge, protocol=1)
    page._on_live_addons_changed()
    assert page._party_bars_update_note.isHidden()

    ctx.bridge.connected = False
    ctx.bridge._sessions = {}
    ctx.bridge.state = {}
    page._on_connection_changed()
    assert page._party_bars_update_note.isHidden()


def test_party_preview_covers_styles_symbols_casting_chat2_and_caches_without_timer(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1280, 900)
    page.show()
    page._nexus_bars["party_bars"].set_expanded(True)
    qtbot.wait(10)

    preview = page._party_preview
    assert preview.findChildren(QTimer) == []

    # Paint caching: grabbing twice without state changes does not rebuild the cached pixmap
    first_px = _grab_bytes(preview)
    builds_after_first = preview.paint_builds
    second_px = _grab_bytes(preview)
    assert second_px == first_px
    assert preview.paint_builds == builds_after_first

    # All 7 styles render distinct pixels in Stacked and Wide
    for layout_key in ("stacked", "wide"):
        page._party_layout.setCurrentIndex(page._party_layout.findData(layout_key))
        snaps = set()
        for style_key in ("glass", "match", "crystal", "brass", "rune", "tactician", "nobox"):
            page._party_style.setCurrentIndex(page._party_style.findData(style_key))
            qtbot.wait(5)
            snaps.add(_grab_bytes(preview))
        assert len(snaps) == 7, layout_key

    # All 6 TP symbols render distinct pixels
    page._party_layout.setCurrentIndex(page._party_layout.findData("wide"))
    page._party_style.setCurrentIndex(page._party_style.findData("glass"))
    sym_snaps = set()
    for sym in ("hex", "diamond", "gear", "chevron", "rune", "bar"):
        page._party_tp_symbol.setCurrentIndex(page._party_tp_symbol.findData(sym))
        qtbot.wait(5)
        sym_snaps.add(_grab_bytes(preview))
    assert len(sym_snaps) == 6

    # Casting toggle changes preview
    page._party_casting_cb.setChecked(False)
    qtbot.wait(5)
    no_cast_px = _grab_bytes(preview)
    page._party_casting_cb.setChecked(True)
    qtbot.wait(5)
    with_cast_px = _grab_bytes(preview)
    assert with_cast_px != no_cast_px

    # Snapped + Buffs ON: Keep clear of chat Window 2 visibly lets buffs spread further left
    page._party_snap_cb.setChecked(True)
    page._party_buffs_cb.setChecked(True)
    page._party_chat2_cb.setChecked(True)
    qtbot.wait(5)
    chat2_on_px = _grab_bytes(preview)
    page._party_chat2_cb.setChecked(False)
    qtbot.wait(5)
    chat2_off_px = _grab_bytes(preview)
    assert chat2_off_px != chat2_on_px

    # Snapped ignores shared see-through
    page.defaults_strip.see_through.setValue(0)
    qtbot.wait(5)
    snap_see0 = _grab_bytes(preview)
    page.defaults_strip.see_through.setValue(50)
    qtbot.wait(5)
    snap_see50 = _grab_bytes(preview)
    assert snap_see50 == snap_see0
