"""General audit tests: every visual setting on every Nexus overlay card saves and visibly updates its preview.

Rather than one hand-written test per setting, these tests walk every overlay card's SettingRow controls
automatically (checkboxes, dropdowns, sliders, spinboxes), mutate each control, and assert both:
  1. The saved settings dictionary changes.
  2. The live preview widget renders different pixels (or, for font controls under headless offscreen Qt
     where QFontDatabase has zero system fonts, actually passes the new font family to QPainter.setFont
     during paintEvent).

Only genuinely non-visual settings (in-game behavior flags, audio cues, hotkeys) are exempted by exact title.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QCheckBox, QComboBox, QSlider, QSpinBox, QWidget

from tests.ui.test_layout import ctx, win  # noqa: F401 (pytest fixture)
from vanadiel_nexus.core import party_extras
from vanadiel_nexus.ui.addon_bar import LiveOverlayStage, SettingRow
from vanadiel_nexus.ui.pages.addons import AddonsPage
from vanadiel_nexus.ui.pages.g13 import G13Page


# Settings whose effect is purely in-game behavior, motion timing, audio, or a keybinding
# (no static preview pixel representation while idle).
_NON_VISUAL_TITLES: dict[str, set[str]] = {
    "enemy_target_bar": {
        "Show on players and NPCs too",
        "Hide while a game menu is open",
    },
    "stats_overlay": {"Hide while a game menu is open"},
    "bag_overlay": {"Hide while a game menu is open"},
    "loot_popups": {"Hide while a game menu is open"},
    "burst_glow": {
        "BURST sound",
        "GO! sound",
    },
    "combat_parser": {
        "Slide animation",
        "Open after a fight",
    },
    "g13_overlay": {
        "Slide animation",
    },
}


def _render_snapshot(widget: QWidget) -> tuple[bytes, tuple[str, ...]]:
    """Render widget to ARGB32 bytes and record every font family passed to QPainter.setFont in paintEvent."""
    if widget.width() < 260 or widget.height() < 90:
        widget.resize(QSize(max(320, widget.minimumWidth()), max(150, widget.minimumHeight())))
    seen_fonts: list[str] = []
    orig_set_font = QPainter.setFont

    def _recording_set_font(self, font):
        seen_fonts.append(font.family())
        return orig_set_font(self, font)

    QPainter.setFont = _recording_set_font
    try:
        img = widget.grab().toImage().convertToFormat(QImage.Format_ARGB32)
    finally:
        QPainter.setFont = orig_set_font
    ptr = img.constBits()
    return bytes(ptr[: img.sizeInBytes()]), tuple(dict.fromkeys(seen_fonts))


def _saved_snapshot(ctx) -> str:
    path = Path(ctx.data_dir) / "settings.json"
    if not path.is_file():
        return "{}"
    return path.read_text(encoding="utf-8")


def _setting_controls(root: QWidget) -> list[tuple[str, QWidget, SettingRow]]:
    """Discover every interactive control inside SettingRow widgets under `root`."""
    found: list[tuple[str, QWidget, SettingRow]] = []
    for row in root.findChildren(SettingRow):
        title = row.title_lbl.text().strip()
        controls = [
            w for w in row.findChildren(QWidget)
            if isinstance(w, (QCheckBox, QComboBox, QSlider, QSpinBox))
        ]
        for ctrl in controls:
            found.append((title, ctrl, row))
    return found


def _ensure_prerequisites(card_root: QWidget, ctrl: QWidget, title: str, row: SettingRow | None = None) -> list[tuple[QCheckBox, bool]]:
    """Temporarily enable prerequisite checkbox (reading / Show box / Dock / Buffs / Job icons) when disabled."""
    restored: list[tuple[QCheckBox, bool]] = []
    if ctrl.isEnabled():
        return restored
    if row is not None:
        for cb in row.findChildren(QCheckBox):
            if cb is not ctrl and cb.isEnabled() and not cb.isChecked():
                restored.append((cb, cb.isChecked()))
                cb.setChecked(True)
        if ctrl.isEnabled():
            return restored
    lower = title.lower()
    want_unchecked: tuple[str, ...] = ()
    if "dock" in lower or "tab content" in lower:
        want_prefixes = ("dock to screen edge",)
    elif "chat window 2" in lower:
        want_prefixes = ("buffs",)
    elif "buff side" in lower:
        want_prefixes = ("buffs",)
        want_unchecked = ("snap to the game's party list",)
    elif "buff" in lower and lower != "buffs":
        want_prefixes = ("buffs",)
    elif lower in ("headpiece", "box behind icons", "box theme"):
        want_prefixes = ("job icons", "box behind icons") if lower == "box theme" else ("job icons",)
    elif lower in ("overlay size", "font"):
        want_prefixes = ()
        want_unchecked = ("snap to the game's party list",)
    else:
        want_prefixes = ("show box",)
    for want_prefix in want_prefixes:
        for candidate_row in card_root.findChildren(SettingRow):
            rtitle = candidate_row.title_lbl.text().strip().lower()
            exact = want_prefix in ("buffs", "job icons", "box behind icons")
            if (exact and rtitle == want_prefix) or (not exact and want_prefix in rtitle):
                for cb in candidate_row.findChildren(QCheckBox):
                    if not cb.isChecked():
                        restored.append((cb, cb.isChecked()))
                        cb.setChecked(True)
    for want_off in want_unchecked:
        for candidate_row in card_root.findChildren(SettingRow):
            rtitle = candidate_row.title_lbl.text().strip().lower()
            if rtitle == want_off:
                for cb in candidate_row.findChildren(QCheckBox):
                    if cb.isChecked():
                        restored.append((cb, cb.isChecked()))
                        cb.setChecked(False)
    return restored


def _exercise_control(title: str, ctrl: QWidget, preview: QWidget, ctx, qtbot) -> tuple[bool, bool]:
    """Mutate a single control through alternate valid values and return (saved_changed, preview_changed)."""
    is_font = "font" in title.lower()
    # Warm-up grab settles any deferred layout resize before we take the baseline snapshot.
    _render_snapshot(preview)
    before_saved = _saved_snapshot(ctx)
    before_px, before_fonts = _render_snapshot(preview)
    saved_changed = False
    preview_changed = False

    def _check_changed() -> bool:
        nonlocal saved_changed, preview_changed
        if _saved_snapshot(ctx) != before_saved:
            saved_changed = True
        after_px, after_fonts = _render_snapshot(preview)
        if after_px != before_px or (is_font and after_fonts != before_fonts):
            preview_changed = True
        return saved_changed and preview_changed

    if isinstance(ctrl, QCheckBox):
        orig = ctrl.isChecked()
        ctrl.setChecked(not orig)
        qtbot.wait(5)
        _check_changed()
        ctrl.setChecked(orig)
        qtbot.wait(5)
    elif isinstance(ctrl, QComboBox):
        orig = ctrl.currentIndex()
        candidates = [i for i in reversed(range(ctrl.count())) if i != orig]
        for idx in candidates:
            ctrl.setCurrentIndex(idx)
            qtbot.wait(5)
            if _check_changed():
                break
        ctrl.setCurrentIndex(orig)
        qtbot.wait(5)
    elif isinstance(ctrl, QSlider):
        orig = ctrl.value()
        candidates = [ctrl.maximum(), ctrl.minimum()]
        if orig == ctrl.maximum():
            candidates = [ctrl.minimum(), (ctrl.minimum() + ctrl.maximum()) // 2]
        elif orig == ctrl.minimum():
            candidates = [ctrl.maximum(), (ctrl.minimum() + ctrl.maximum()) // 2]
        for target in candidates:
            if target == orig:
                continue
            ctrl.setValue(target)
            qtbot.wait(5)
            if _check_changed():
                break
        ctrl.setValue(orig)
        qtbot.wait(5)
    elif isinstance(ctrl, QSpinBox):
        orig = ctrl.value()
        candidates = [v for v in (ctrl.maximum(), ctrl.minimum(), 25, 15, 5, 1)
                      if ctrl.minimum() <= v <= ctrl.maximum() and v != orig]
        for target in candidates:
            ctrl.setValue(target)
            qtbot.wait(5)
            if _check_changed():
                break
        ctrl.setValue(orig)
        qtbot.wait(5)
    return saved_changed, preview_changed


def _make_synthetic_headpiece_png(tmp_path: Path, job: str, icon_set: str) -> Path:
    """Create a tiny synthetic 32x32 transparent PNG (no game art) distinct per job and set."""
    out = tmp_path / f"hp_{icon_set}_{job}.png"
    if out.is_file():
        return out
    img = QImage(32, 32, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    palette = {"empyrean": "#38BDF8", "artifact": "#E0B04A", "relic": "#F472B6"}
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(palette.get(icon_set, "#FFFFFF")))
    inset = {"empyrean": 6, "artifact": 8, "relic": 5}.get(icon_set, 6)
    p.drawEllipse(inset, inset, 32 - 2 * inset, 32 - 2 * inset)
    p.end()
    img.save(str(out))
    return out


def test_every_addons_overlay_card_setting_saves_and_updates_preview(ctx, qtbot, monkeypatch, tmp_path):
    """Automatically walk every Nexus overlay card on AddonsPage and assert no setting is ignored by its preview."""
    monkeypatch.setattr(
        party_extras, "headpiece_path",
        lambda job, icon_set="empyrean": _make_synthetic_headpiece_png(tmp_path, job, icon_set),
    )
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1280, 900)
    page.show()
    qtbot.wait(10)

    checked_cards = 0
    failures: list[str] = []

    for card_key, bar in page._nexus_bars.items():
        stages = bar.drawer.findChildren(LiveOverlayStage)
        if not stages:
            continue  # Non-preview cards (G13 link card, In-Game Tools)
        checked_cards += 1
        bar.set_expanded(True)
        qtbot.wait(5)
        stage = stages[0]
        viewport = stage.findChild(QWidget, "SimViewport")
        assert viewport is not None, f"{card_key}: missing SimViewport"
        preview = viewport.layout().itemAt(0).widget()
        assert preview is not None, f"{card_key}: missing preview widget"

        exempt = _NON_VISUAL_TITLES.get(card_key, set())
        controls = _setting_controls(bar.drawer)
        assert controls, f"{card_key}: no SettingRow controls discovered"

        for title, ctrl, row in controls:
            if title in exempt:
                continue
            restored = _ensure_prerequisites(bar.drawer, ctrl, title, row)
            try:
                assert ctrl.isEnabled(), f"{card_key} / {title}: control remained disabled"
                saved_ok, preview_ok = _exercise_control(title, ctrl, preview, ctx, qtbot)
                if not saved_ok:
                    failures.append(f"{card_key} / {title} ({ctrl.accessibleName() or type(ctrl).__name__}): did not save")
                if not preview_ok:
                    failures.append(f"{card_key} / {title} ({ctrl.accessibleName() or type(ctrl).__name__}): preview ignored change")
            finally:
                for cb, prev in restored:
                    cb.setChecked(prev)
        bar.set_expanded(False)

    assert checked_cards == 11, f"Expected 11 Nexus overlay preview cards on AddonsPage, found {checked_cards}"
    assert not failures, "Overlay settings audit failures:\n" + "\n".join(failures)


def test_g13_overlay_pane_every_setting_saves_and_updates_preview(ctx, qtbot):
    """Automatically walk every SettingRow on the G13 Controls overlay pane."""
    page = G13Page(ctx)
    qtbot.addWidget(page)
    page.resize(1280, 900)
    page.show()
    page.show_overlay_tab()
    qtbot.wait(10)

    pane = page.overlay_scroll.widget()
    preview = page.overlay_dock_wrap
    exempt = _NON_VISUAL_TITLES.get("g13_overlay", set())
    controls = _setting_controls(pane)
    assert controls, "No SettingRow controls discovered on G13 overlay pane"

    failures: list[str] = []
    for title, ctrl, _row in controls:
        if title in exempt:
            continue
        restored = _ensure_prerequisites(pane, ctrl, title)
        try:
            assert ctrl.isEnabled(), f"g13_overlay / {title}: control remained disabled"
            saved_ok, preview_ok = _exercise_control(title, ctrl, preview, ctx, qtbot)
            if not saved_ok:
                failures.append(f"g13_overlay / {title}: did not save")
            if not preview_ok:
                failures.append(f"g13_overlay / {title}: preview ignored change")
        finally:
            for cb, prev in restored:
                cb.setChecked(prev)

    assert not failures, "G13 overlay settings audit failures:\n" + "\n".join(failures)


def test_shared_overlay_defaults_update_live_previews(ctx, qtbot):
    """Shared Overlay Defaults controls save and update previews that follow app default."""
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1280, 900)
    page.show()
    page.defaults_strip.set_expanded(True)
    page._nexus_bars["enemy_target_bar"].set_expanded(True)
    qtbot.wait(10)

    preview = page._target_preview
    _render_snapshot(preview)
    before_px, _ = _render_snapshot(preview)
    before_saved = _saved_snapshot(ctx)
    crimson_btn = next(b for b in page.defaults_strip.theme_buttons.buttons() if b.text() == "Crimson")
    crimson_btn.click()
    qtbot.wait(5)
    assert _saved_snapshot(ctx) != before_saved
    after_px, _ = _render_snapshot(preview)
    assert after_px != before_px

    for title, ctrl, _row in _setting_controls(page.defaults_strip.drawer):
        if title == "Clean screen key":
            continue
        if title == "Set every overlay to":
            # Slider alone writes nothing; Apply to all writes all ten sizes and updates preview.
            _render_snapshot(preview)
            before_saved = _saved_snapshot(ctx)
            before_px, _ = _render_snapshot(preview)
            ctrl.setValue(220)
            qtbot.wait(5)
            assert _saved_snapshot(ctx) == before_saved
            page.defaults_strip.apply_all_sizes_btn.click()
            qtbot.wait(5)
            assert _saved_snapshot(ctx) != before_saved
            after_px, _ = _render_snapshot(preview)
            assert after_px != before_px
            ctrl.setValue(100)
            page.defaults_strip.apply_all_sizes_btn.click()
            qtbot.wait(5)
            continue
        saved_ok, preview_ok = _exercise_control(title, ctrl, preview, ctx, qtbot)
        assert saved_ok, f"Shared defaults / {title}: did not save"
        assert preview_ok, f"Shared defaults / {title}: preview ignored change"


def test_player_bars_material_theme_renders_in_preview(ctx, qtbot):
    """Material themes on Framed Player Bars update the live preview instead of falling back to Nexus."""
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1280, 900)
    page.show()
    page._nexus_bars["player_bars"].set_expanded(True)
    qtbot.wait(10)

    page._pb_look.setCurrentIndex(page._pb_look.findData("framed"))
    qtbot.wait(5)
    before_px, _ = _render_snapshot(page._pb_preview)
    page._pb_theme.setCurrentIndex(page._pb_theme.findData("brass"))
    qtbot.wait(5)
    assert page._pb_preview.material_mark == 2
    assert page._pb_preview.look["id"] == "brass"
    assert "Forged Brass" in page._pb_stage.meta_pill.text()
    after_px, _ = _render_snapshot(page._pb_preview)
    assert after_px != before_px
