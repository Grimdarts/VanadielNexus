"""UI tests for the unified 60%–350% overlay size sliders, shared Set-every-overlay control, LayoutManager, and previews."""
from __future__ import annotations

import os
import re
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, QSize, Qt
from PySide6.QtGui import QImage, QWheelEvent
from PySide6.QtWidgets import QApplication, QLineEdit, QScrollArea, QVBoxLayout, QWidget

from tests.ui.test_layout import ctx, game, win  # noqa: F401
from vanadiel_nexus.core import overlay_sizes
from vanadiel_nexus.ui import keys, overlay_look as overlay_look_ui, theme, widgets
from vanadiel_nexus.ui.addon_bar import SettingRow
from vanadiel_nexus.ui.pages.addons import AddonsPage
from vanadiel_nexus.ui.pages.g13 import G13Page
from vanadiel_nexus.ui.pages.layout import LayoutPage


_OLD_SIZE_KEYS = (
    "overlay_text_size",
    "skillchain_box_size",
    "info_line_size",
    "player_bars_scale",
    "party_bars_size",
    "parser_board_scale",
    "stats_size",
    "bag_size",
    "status_panel_size",
    "g13_overlay_size",
)


def _grab_bytes(widget: QWidget) -> bytes:
    if widget.width() < 260 or widget.height() < 100:
        widget.resize(QSize(max(360, widget.minimumWidth()), max(150, widget.minimumHeight())))
    img = widget.grab().toImage().convertToFormat(QImage.Format_ARGB32)
    ptr = img.constBits()
    return bytes(ptr[: img.sizeInBytes()])


def test_no_old_size_keys_or_follows_shared_hints_in_ui():
    ui_root = Path(__file__).resolve().parents[2] / "vanadiel_nexus" / "ui"
    key_rx = re.compile(r"""['"](?:""" + "|".join(_OLD_SIZE_KEYS) + r""")['"]""")
    follows_rx = re.compile(r"follows the shared", re.IGNORECASE)
    hits = []
    for path in sorted(ui_root.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        for line_no, line in enumerate(text.splitlines(), 1):
            if key_rx.search(line) or follows_rx.search(line):
                hits.append(f"{path.relative_to(ui_root).as_posix()}:{line_no}: {line.strip()}")
    assert not hits, hits


def test_all_ten_overlays_use_overlay_sizes_with_single_hint_and_independent_target(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    g13 = G13Page(ctx)
    qtbot.addWidget(g13)

    all_sliders = {
        "target": page._target_size_slider,
        "skillchain": page._sc_size_slider,
        "info": page._info_size_slider,
        "player": page._pb_scale_slider,
        "party": page._party_size_slider,
        "parser": page._parser_scale_slider,
        "stats": page._stats_size_slider,
        "bags": page._bag_size_slider,
        "loot": page._loot_size_slider,
        "panel": page._status_panel_size_slider,
        "g13": g13.overlay_size_slider,
    }
    assert set(all_sliders.keys()) == set(overlay_sizes.KEYS.keys())

    # Unsnap party so its size row shows the standard hint instead of the snapped reason
    page._party_snap_cb.setChecked(False)

    for idx, (kind, slider) in enumerate(all_sliders.items()):
        assert isinstance(slider, widgets.OverlaySizeSlider)
        assert slider.minimum() == 60
        assert slider.maximum() == 350
        assert slider.value() == 100
        assert slider.singleStep() == 1
        assert slider.pageStep() == 10

        val = 110 + idx * 15
        slider.setValue(val)
        assert ctx.settings.get(overlay_sizes.KEYS[kind]) == val
        for old_key in _OLD_SIZE_KEYS:
            assert ctx.settings.get(old_key) is None

    # Every size row uses the exact single hint and never mentions "follows the shared"
    checked_hints = 0
    for root in (page, g13.overlay_scroll.widget()):
        for row in root.findChildren(SettingRow):
            if any(isinstance(w, widgets.OverlaySizeSlider) for w in row.findChildren(widgets.OverlaySizeSlider)):
                desc = row.desc_lbl.text()
                assert widgets.OVERLAY_SIZE_HINT in desc, (row.title_lbl.text(), desc)
                assert "follows the shared" not in desc.lower()
                checked_hints += 1
    assert checked_hints >= 11  # 10 individual cards + shared Set every overlay to


def test_shared_set_every_overlay_to_writes_all_ten_only_on_apply_button(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.defaults_strip.set_expanded(True)

    # Pre-set a custom individual size
    page._target_size_slider.setValue(185)
    assert ctx.settings.get("overlay_size_target") == 185

    # Moving the shared slider writes NOTHING
    page.defaults_strip.text_size.setValue(240)
    assert ctx.settings.get("overlay_size_target") == 185
    assert ctx.settings.get("overlay_size_skillchain") is None
    assert ctx.settings.get("overlay_size_g13") is None

    # Clicking Apply to all replaces all ten at once
    page.defaults_strip.apply_all_sizes_btn.click()
    for kind, key in overlay_sizes.KEYS.items():
        assert ctx.settings.get(key) == 240, kind
    assert page._target_size_slider.value() == 240
    assert page._sc_size_slider.value() == 240
    assert "240% size" in page.defaults_strip.summary_label.text()

    # Legacy OverlayControls also has "Set every overlay to" slider + Apply button
    controls = overlay_look_ui.OverlayControls(ctx)
    qtbot.addWidget(controls)
    controls.text_size.setValue(160)
    assert ctx.settings.get("overlay_size_target") == 240  # untouched until button clicked
    controls.apply_all_sizes_btn.click()
    for kind, key in overlay_sizes.KEYS.items():
        assert ctx.settings.get(key) == 160, kind


def test_size_slider_keyboard_steps_double_click_reset_and_scroll_protection(qtbot):
    keys.install(QApplication.instance())
    scroll = QScrollArea()
    host = QWidget()
    host.setFixedSize(260, 420)
    vlay = QVBoxLayout(host)
    focus_sink = QLineEdit()
    slider = widgets.OverlaySizeSlider()
    vlay.addWidget(focus_sink)
    vlay.addWidget(slider)
    vlay.addStretch(1)
    scroll.setWidget(host)
    scroll.resize(280, 120)
    qtbot.addWidget(scroll)
    scroll.show()
    focus_sink.setFocus()
    qtbot.waitUntil(focus_sink.hasFocus, timeout=2000)

    # Scroll protection: wheel while unfocused does NOT change slider
    assert slider.focusPolicy() == Qt.StrongFocus
    assert not slider.hasFocus()
    slider.setValue(140)
    pos = slider.rect().center()
    wheel = QWheelEvent(
        QPointF(pos), QPointF(slider.mapToGlobal(pos)), QPoint(), QPoint(0, -120),
        Qt.NoButton, Qt.NoModifier, Qt.ScrollUpdate, False,
    )
    QApplication.sendEvent(slider, wheel)
    assert slider.value() == 140
    assert scroll.verticalScrollBar().value() > 0

    # Keyboard: arrows step by 1, Page Up / Page Down step by 10
    slider.setFocus()
    qtbot.waitUntil(slider.hasFocus, timeout=2000)
    qtbot.keyClick(slider, Qt.Key_Right)
    assert slider.value() == 141
    qtbot.keyClick(slider, Qt.Key_Left)
    assert slider.value() == 140
    qtbot.keyClick(slider, Qt.Key_PageUp)
    assert slider.value() == 150
    qtbot.keyClick(slider, Qt.Key_PageDown)
    assert slider.value() == 140

    # Double-click resets straight back to 100%
    qtbot.mouseDClick(slider, Qt.LeftButton, pos=slider.rect().center())
    assert slider.value() == 100


def test_layout_manager_uses_drawn_sizes_and_excludes_snapped_party_bars(ctx, win, qtbot):
    os.makedirs(os.path.join(win, "addons", "VanadielNexus"), exist_ok=True)
    ctx.settings.set("overlay_size_target", 200)
    ctx.settings.set("overlay_size_skillchain", 200)
    ctx.settings.set("overlay_size_info", 150)
    ctx.settings.set("overlay_size_player", 150)
    ctx.settings.set("overlay_size_g13", 200)
    ctx.settings.set("overlay_size_party", 180)
    # Default party_bars is snapped -> excluded from Layout overlays & in-game frames
    ctx.layouts.refresh()
    assert "nexus.party" not in {ov.id for ov in ctx.layouts.overlays()}

    scr = ctx.layouts.screen()
    assert "nexus.party" not in scr.sizes
    t_scale = overlay_sizes.drawn(ctx.settings, "target") / 100.0
    sc_scale = overlay_sizes.drawn(ctx.settings, "skillchain") / 100.0
    p_scale = overlay_sizes.drawn(ctx.settings, "player") / 100.0
    assert scr.sizes["nexus.target"] == (int(390 * t_scale), int(151 * t_scale))
    # Skillchain uses its own drawn scale, NOT multiplied by target/shared size
    assert scr.sizes["nexus.skillchain"] == (int(460 * sc_scale), int(227 * sc_scale))
    assert scr.sizes["nexus.player"] == (int(472 * p_scale), int(50 * p_scale))

    game(ctx, "SMN")
    ctx.bridge.sent.clear()
    ctx.layouts.send_frames()
    assert not any("nexus.party" in msg for msg in ctx.bridge.sent)

    # Unsnapping Party Bars adds it back to Layout with its drawn size
    ctx.settings.set("party_bars_snap", False)
    assert "nexus.party" in {ov.id for ov in ctx.layouts.overlays()}
    scr2 = ctx.layouts.screen()
    pt_scale = overlay_sizes.drawn(ctx.settings, "party") / 100.0
    assert scr2.sizes["nexus.party"] == (int(148 * pt_scale), int(137 * pt_scale))

    page = LayoutPage(ctx)
    qtbot.addWidget(page)
    page.on_shown()
    assert "nexus.party" in page.scene.boxes


def test_previews_scale_across_60_to_350_and_report_shrunk_to_fit(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1280, 900)
    page.show()
    page._nexus_bars["enemy_target_bar"].set_expanded(True)
    page._nexus_bars["party_bars"].set_expanded(True)
    page._party_snap_cb.setChecked(False)
    qtbot.wait(10)

    # Target bar: distinct snapshots across 60..350% and shrunk-to-fit caption appears when large
    target_snaps = []
    for pct in (60, 100, 150, 220, 300, 350):
        page._target_size_slider.setValue(pct)
        qtbot.wait(5)
        target_snaps.append(_grab_bytes(page._target_preview))
    assert len(set(target_snaps)) == 6
    assert page._target_preview.shrunk_to_fit is True
    assert "shrunk to fit" in page._target_stage.fit_note.text().lower()

    page._target_size_slider.setValue(60)
    qtbot.wait(5)
    _grab_bytes(page._target_preview)
    assert page._target_preview.shrunk_to_fit is False
    assert page._target_stage.fit_note.text() == ""

    # Free-standing Party Bars: distinct across 60..350% and shrunk-to-fit caption appears at 350%
    party_snaps = []
    for pct in (60, 100, 150, 220, 300, 350):
        page._party_size_slider.setValue(pct)
        qtbot.wait(5)
        party_snaps.append(_grab_bytes(page._party_preview))
    assert len(set(party_snaps)) == 6
    assert page._party_preview.shrunk_to_fit is True
    assert "shrunk to fit" in page._party_stage.fit_note.text().lower()


def test_party_and_shared_cards_clean_at_resolutions_130_text_and_four_themes(ctx, qtbot):
    app = QApplication.instance()
    orig_theme = theme.active_name()
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.defaults_strip.set_expanded(True)
    page._nexus_bars["party_bars"].set_expanded(True)
    try:
        for tname in ("nexus", "crimson", "parchment", "frost"):
            theme.apply(app, scale=1.3, name=tname)
            for w, h in ((1280, 800), (1920, 1080)):
                page.resize(w, h)
                page.show()
                qtbot.wait(10)
                assert page._nexus_bars["party_bars"].isVisible()
                assert page.defaults_strip.apply_all_sizes_btn.isVisible()
                assert page._party_preview.width() >= 240
                assert page._party_preview.height() >= 190
                assert _grab_bytes(page._party_preview)
                assert page._party_stage.meta_pill.text()
    finally:
        theme.apply(app, scale=1.0, name=orig_theme)


def test_size_can_be_typed(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    slider = page._target_size_slider
    field = slider.readout
    slider.setValue(77)
    assert field.text() == "77%"
    for typed, size in (("100", 100), ("85%", 85), ("5", 60), ("999", 350), ("abc", 350), ("", 350)):
        field.setText(typed)
        qtbot.keyClick(field, Qt.Key_Return)
        assert (slider.value(), field.text()) == (size, f"{size}%")
        assert ctx.settings.get("overlay_size_target") == size
    field.setText("12")
    qtbot.keyClick(field, Qt.Key_Escape)
    assert field.text() == "350%" and slider.value() == 350
