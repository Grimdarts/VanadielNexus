"""Desktop theme parity, contrast, picker, overlay sync, live refresh and Windows caption attributes."""

from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QLabel, QTreeWidget, QTreeWidgetItem

from tests.ui.test_layout import ctx, win  # noqa: F401 - real AppContext in isolated temp dir
from tests.ui.test_smoke import window  # noqa: F401 - real window with an isolated game fixture
from vanadiel_nexus.core import overlay_look
from vanadiel_nexus.core.settings import Settings
from vanadiel_nexus.ui import overlay_look as overlay_look_ui
from vanadiel_nexus.ui import theme
from vanadiel_nexus.ui.main_window import NavButton
from vanadiel_nexus.ui.pages.addon_panel import _Switch
from vanadiel_nexus.ui.pages.addons import AddonsPage
from vanadiel_nexus.ui.pages.settings import SettingsPage
from vanadiel_nexus.ui.pages.skillchains import _make_pill
from vanadiel_nexus.ui.setup_dialog import SetupDialog
from vanadiel_nexus.ui.theme_picker import ThemePicker


def _relative_luminance(hex_color: str) -> float:
    color = QColor(hex_color)
    channels = []
    for raw in (color.red(), color.green(), color.blue()):
        s = raw / 255.0
        channels.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _contrast_ratio(fg: str, bg: str) -> float:
    l1, l2 = _relative_luminance(fg), _relative_luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


@pytest.fixture
def light_theme(monkeypatch):
    colors = theme.THEMES[theme.DEFAULT_THEME]["colors"] | {
        "BG": "#F9F5EB", "ACCENT": "#6830AD", "TEXT": "#292035", "INSET_BG": "#FFF9EE",
        "G13_HEADER_BG": "#E8DBF0", "LAYOUT_CANVAS_BG": "#DCEEFF",
    }
    monkeypatch.setitem(theme.THEMES, "test-light", {"dark_caption": False, "colors": colors})
    yield colors


def test_theme_color_sets_match():
    expected = theme.THEMES[theme.DEFAULT_THEME]["colors"].keys()
    for name, entry in theme.THEMES.items():
        assert entry["colors"].keys() == expected, name
        assert isinstance(entry["dark_caption"], bool), name
        for key, value in entry["colors"].items():
            assert value.startswith("rgba(") or QColor(value).isValid(), (name, key)


@pytest.mark.parametrize("name", [None, "", "unknown", []])
def test_missing_and_unknown_themes_fall_back(qapp, light_theme, name):
    theme.apply(qapp, name="test-light")
    try:
        assert theme.switch(qapp, name) == theme.DEFAULT_THEME
        assert qapp.palette().color(QPalette.Window) == QColor(theme.THEMES["nexus"]["colors"]["BG"])
    finally:
        theme.switch(qapp, None)


def test_open_pages_and_new_dialog_follow_theme(window, qapp, qtbot, light_theme):
    from vanadiel_nexus.ui.pages.world_map import WorldMapPage

    window.show_page("g13")
    g13 = window.stack.currentWidget()
    nav = next(button for button in window.nav_buttons if button.isChecked())
    assert isinstance(nav, NavButton)
    before_icon = nav.icon().pixmap(nav.iconSize()).toImage()
    assert theme.G13_HEADER_BG in g13.styleSheet()
    map_page = next(page for page in window.pages if isinstance(page, WorldMapPage))
    layout = next(page for page in window.pages if page.key == "layout")
    assert map_page.view.backgroundBrush().color() == QColor(theme.BG)
    assert layout.view.backgroundBrush().color() == QColor(theme.LAYOUT_CANVAS_BG)

    switch = _Switch()
    qtbot.addWidget(switch)
    switch.resize(42, 26)
    switch.setChecked(True)
    switch.show()
    assert switch.grab().toImage().pixelColor(17, 13) == QColor(theme.ACCENT)
    try:
        assert theme.switch(qapp, "test-light") == "test-light"
        qapp.processEvents()
        assert window.stack.currentWidget() is g13
        assert window.nav_buttons[window.pages.index(g13)] is nav
        assert nav.icon().pixmap(nav.iconSize()).toImage() != before_icon
        assert light_theme["G13_HEADER_BG"] in g13.styleSheet()
        assert switch.grab().toImage().pixelColor(17, 13) == QColor(light_theme["ACCENT"])
        assert map_page.view.backgroundBrush().color() == QColor(light_theme["BG"])
        assert layout.view.backgroundBrush().color() == QColor(light_theme["LAYOUT_CANVAS_BG"])

        dialog = SetupDialog(window)
        qtbot.addWidget(dialog)
        dialog.show()
        assert dialog.palette().color(QPalette.Window) == QColor(light_theme["BG"])

        window.apply_text_scale(1.3)
        assert theme.active_name() == "test-light"
        assert light_theme["BG"] in theme.current_sheet(qapp)
        assert "font-size: 18px" in theme.current_sheet(qapp)
        assert theme.switch(qapp, "unknown") == "nexus"
        assert "font-size: 18px" in theme.current_sheet(qapp)
        assert nav.icon().pixmap(nav.iconSize()).toImage() == before_icon
    finally:
        theme.switch(qapp, None)
        window.apply_text_scale(1.0)


def test_local_templates_and_item_brushes_follow_theme(qapp, qtbot, light_theme):
    tree = QTreeWidget()
    item = QTreeWidgetItem(tree, ["Selected"])
    label = QLabel(tree)
    qtbot.addWidget(tree)
    theme.set_style(label, "color: @TEXT@; background: @ACCENT:0.10@;")
    theme.set_color_text(label, '<b style="color: @ACCENT@">Selected</b>')
    theme.set_item_color(item, "ACCENT", column=0)
    theme.set_item_color(item, "ACCENT", column=0, background=True, alpha=64)
    try:
        theme.switch(qapp, "test-light")
        assert label.styleSheet() == "color: #292035; background: rgba(104, 48, 173, 0.10);"
        assert "#6830AD" in label.text()
        assert item.foreground(0).color() == QColor(light_theme["ACCENT"])
        assert item.background(0).color() == QColor(104, 48, 173, 64)
        label.setStyleSheet("")
        theme.switch(qapp, None)
        assert label.styleSheet() == ""
    finally:
        theme.switch(qapp, None)


def test_native_caption_recolors_existing_and_new_windows(qapp, qtbot, monkeypatch, light_theme):
    recorded = []

    def set_window_attribute(hwnd, attr, pointer, size):
        recorded.append((hwnd, attr, pointer._obj.value))

    monkeypatch.setattr(theme, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(theme.ctypes, "windll",
                        SimpleNamespace(dwmapi=SimpleNamespace(DwmSetWindowAttribute=set_window_attribute)),
                        raising=False)
    old = QLabel()
    qtbot.addWidget(old)
    theme.title_bar(old)
    try:
        assert recorded[-2:] == [(int(old.winId()), 20, 1), (int(old.winId()), 35, 0x20100B)]
        theme.switch(qapp, "test-light")
        assert recorded[-2:] == [(int(old.winId()), 20, 0), (int(old.winId()), 35, 0xEBF5F9)]
        new = QLabel()
        qtbot.addWidget(new)
        theme.title_bar(new)
        assert recorded[-2:] == [(int(new.winId()), 20, 0), (int(new.winId()), 35, 0xEBF5F9)]
    finally:
        theme.switch(qapp, None)


def test_all_nine_themes_match_overlay_ids_and_caption_modes():
    expected_ids = ("nexus", "vanadiel", "gunmetal", "crimson", "emerald", "amethyst", "midnight", "parchment", "frost")
    assert tuple(theme.THEMES.keys()) == expected_ids
    assert set(expected_ids) == set(overlay_look.themes().keys())
    for key in expected_ids:
        assert theme.THEMES[key]["dark_caption"] is (key not in ("parchment", "frost"))
        assert theme.display_name(key)


def test_all_themes_meet_wcag_aa_contrast():
    fg_roles = ("TEXT", "MUTED", "FAINT", "ACCENT", "GOLD", "SUCCESS", "WARNING", "DANGER")
    bg_roles = ("BG", "SURFACE", "SURFACE_2")
    button_fills = ("ACCENT", "ACCENT_STRONG", "DANGER")
    failures = []
    for name, entry in theme.THEMES.items():
        colors = entry["colors"]
        for fg in fg_roles:
            for bg in bg_roles:
                ratio = _contrast_ratio(colors[fg], colors[bg])
                if ratio < 4.5:
                    failures.append(f"{name}: {fg} on {bg} = {ratio:.2f}")
        for fill in button_fills:
            ratio = _contrast_ratio(colors["BG"], colors[fill])
            if ratio < 4.5:
                failures.append(f"{name}: BG on {fill} = {ratio:.2f}")
    assert not failures, failures


def test_picker_builds_from_themes_switches_saves_wraps_and_supports_keyboard(ctx, qapp, qtbot, monkeypatch):
    theme.apply(qapp, scale=1.0, name="nexus")
    try:
        # Adding a theme entry to theme.THEMES automatically creates a picker card with no new code.
        extra_colors = dict(theme.THEMES["parchment"]["colors"])
        monkeypatch.setitem(theme.THEMES, "sample-extra", {"name": "Sample Extra", "dark_caption": False, "colors": extra_colors})
        extra_picker = ThemePicker("nexus")
        qtbot.addWidget(extra_picker)
        assert "sample-extra" in extra_picker.cards
        assert extra_picker.cards["sample-extra"].accessibleName() == "Sample Extra (Light)"
        monkeypatch.delitem(theme.THEMES, "sample-extra")

        page = SettingsPage(ctx)
        qtbot.addWidget(page)
        page.resize(960, 720)
        page.show()
        qapp.processEvents()

        # Every built-in theme gets a card with an accessible name.
        assert list(page.theme_picker.cards.keys()) == list(theme.THEMES.keys())
        for key, card in page.theme_picker.cards.items():
            assert card.accessibleName()

        # Keep text scale across a live switch and persist app_theme for next launch.
        theme.set_text_scale(qapp, 1.3)
        page.theme_picker.cards["parchment"].click()
        assert theme.active_name() == "parchment"
        assert page.theme_picker.cards["parchment"].isChecked()
        assert "font-size: 18px" in theme.current_sheet(qapp)
        assert Settings(ctx.data_dir).get("app_theme") == "parchment"

        # Next startup reads app_theme from disk and applies it.
        reloaded = Settings(ctx.data_dir)
        theme.apply(qapp, scale=1.0, name=reloaded.get("app_theme"))
        assert theme.active_name() == "parchment"
        assert qapp.palette().color(QPalette.Window) == QColor(theme.THEMES["parchment"]["colors"]["BG"])

        # Keyboard navigation: arrows move focus, Space/Enter activate the focused card.
        nexus_card = page.theme_picker.cards["nexus"]
        nexus_card.setFocus()
        qtbot.keyClick(nexus_card, Qt.Key_Right)
        vanadiel_card = page.theme_picker.cards["vanadiel"]
        assert qapp.focusWidget() is vanadiel_card
        qtbot.keyClick(vanadiel_card, Qt.Key_Space)
        assert theme.active_name() == "vanadiel"
        qtbot.keyClick(vanadiel_card, Qt.Key_Right)
        gunmetal_card = page.theme_picker.cards["gunmetal"]
        assert qapp.focusWidget() is gunmetal_card
        qtbot.keyClick(gunmetal_card, Qt.Key_Return)
        assert theme.active_name() == "gunmetal"

        # Cards wrap into multiple rows when narrow and at 130% text scale.
        theme.set_text_scale(qapp, 1.3)
        page.resize(520, 700)
        qapp.processEvents()
        row_ys = {card.geometry().y() for card in page.theme_picker.cards.values()}
        assert len(row_ys) >= 2
    finally:
        theme.apply(qapp, scale=1.0, name="nexus")


def test_app_and_overlay_theme_sync_rules(ctx, qapp, qtbot, monkeypatch):
    theme.apply(qapp, scale=1.0, name="nexus")
    try:
        # Pre-set a non-default overlay theme plus a per-overlay override and a Framed material override.
        ctx.settings.set("overlay_theme", "vanadiel")
        ctx.settings.set("skillchain_overlay_theme", "crimson")
        ctx.settings.set("enemy_overlay_look", "framed")
        ctx.settings.set("enemy_overlay_theme", "brass")

        settings_page = SettingsPage(ctx)
        addons_page = AddonsPage(ctx)
        legacy_controls = overlay_look_ui.OverlayControls(ctx)
        for w in (settings_page, addons_page, legacy_controls):
            qtbot.addWidget(w)

        # Missing app_theme_sync means OFF by default.
        assert ctx.settings.get("app_theme_sync") is None
        assert not settings_page.theme_sync.isChecked()

        # Track saves and overlay sync calls.
        writes = []
        orig_set = ctx.settings.set

        def spy_set(key, value):
            writes.append((key, value))
            return orig_set(key, value)

        sync_calls = []
        orig_sync = ctx.sync_overlay_look

        def spy_sync():
            sync_calls.append(ctx.settings.get("overlay_theme"))
            return orig_sync()

        monkeypatch.setattr(ctx.settings, "set", spy_set)
        monkeypatch.setattr(ctx, "sync_overlay_look", spy_sync)

        # While OFF: picking app theme does not change overlay_theme or call sync_overlay_look.
        settings_page.theme_picker.cards["emerald"].click()
        assert theme.active_name() == "emerald"
        assert ctx.settings.get("overlay_theme") == "vanadiel"
        assert not sync_calls

        # Ticking sync makes the APP take the overlays' current theme, without touching overlay_theme or game sync.
        writes.clear()
        sync_calls.clear()
        settings_page.theme_sync.setChecked(True)
        assert ctx.settings.get("app_theme_sync") is True
        assert theme.active_name() == "vanadiel"
        assert ctx.settings.get("app_theme") == "vanadiel"
        assert ctx.settings.get("overlay_theme") == "vanadiel"
        assert settings_page.theme_picker.cards["vanadiel"].isChecked()
        assert not sync_calls
        assert not any(k == "overlay_theme" for k, _v in writes)

        # Sync ON, Settings -> Overlays: updates both pages live, one save per key, one game sync, preserves overrides.
        writes.clear()
        sync_calls.clear()
        settings_page.theme_picker.cards["parchment"].click()
        assert theme.active_name() == "parchment"
        assert ctx.settings.get("app_theme") == "parchment"
        assert ctx.settings.get("overlay_theme") == "parchment"
        assert [k for k, _v in writes] == ["app_theme", "overlay_theme"]
        assert sync_calls == ["parchment"]
        assert addons_page.defaults_strip._theme_buttons_by_key["parchment"].isChecked()
        assert "Parchment theme" in addons_page.defaults_strip.summary_label.text()
        assert legacy_controls._theme_buttons_by_key["parchment"].isChecked()
        # Per-overlay custom theme & Framed material stay untouched.
        assert ctx.settings.get("skillchain_overlay_theme") == "crimson"
        assert ctx.settings.get("enemy_overlay_theme") == "brass"

        # Sync ON, Addons SharedOverlayDefaultsStrip -> Settings: updates both pages live, one save per key.
        writes.clear()
        sync_calls.clear()
        addons_page.defaults_strip._theme_buttons_by_key["frost"].click()
        assert theme.active_name() == "frost"
        assert ctx.settings.get("overlay_theme") == "frost"
        assert ctx.settings.get("app_theme") == "frost"
        assert [k for k, _v in writes] == ["overlay_theme", "app_theme"]
        assert sync_calls == ["frost"]
        assert settings_page.theme_picker.cards["frost"].isChecked()
        assert legacy_controls._theme_buttons_by_key["frost"].isChecked()

        # Sync ON, OverlayControls -> Settings: also syncs cleanly with one save per key.
        writes.clear()
        sync_calls.clear()
        legacy_controls._theme_buttons_by_key["amethyst"].click()
        assert theme.active_name() == "amethyst"
        assert ctx.settings.get("overlay_theme") == "amethyst"
        assert ctx.settings.get("app_theme") == "amethyst"
        assert [k for k, _v in writes] == ["overlay_theme", "app_theme"]
        assert sync_calls == ["amethyst"]
        assert settings_page.theme_picker.cards["amethyst"].isChecked()
        assert addons_page.defaults_strip._theme_buttons_by_key["amethyst"].isChecked()

        # Unticking changes nothing.
        writes.clear()
        sync_calls.clear()
        settings_page.theme_sync.setChecked(False)
        assert ctx.settings.get("app_theme_sync") is False
        assert theme.active_name() == "amethyst"
        assert ctx.settings.get("app_theme") == "amethyst"
        assert ctx.settings.get("overlay_theme") == "amethyst"
        assert not sync_calls
    finally:
        theme.apply(qapp, scale=1.0, name="nexus")


def test_skillchain_element_pill_uses_dark_backing_on_light_themes(qapp, qtbot):
    theme.apply(qapp, scale=1.0, name="parchment")
    try:
        pill = _make_pill("Light", "#FDE68A")
        qtbot.addWidget(pill)
        assert theme.THEMES["parchment"]["colors"]["TEXT"] in pill.styleSheet()
        theme.switch(qapp, "nexus")
        assert "rgba(253, 230, 138, 0.14)" in pill.styleSheet()
    finally:
        theme.apply(qapp, scale=1.0, name="nexus")


def test_switch_restyles_open_windows_without_the_slow_app_wide_call(qapp, qtbot, monkeypatch):
    from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

    theme.apply(qapp, scale=1.0, name="nexus")
    host = QWidget()
    QVBoxLayout(host).addWidget(QLabel("inside"))
    host.setStyleSheet("QLabel { margin: 3px; }")
    qtbot.addWidget(host)
    host.show()
    monkeypatch.setattr(QApplication, "setStyleSheet", lambda *_a: pytest.fail("app-wide restyle: about 15 s"))
    try:
        theme.switch(qapp, "parchment")
        theme.switch(qapp, "frost")
        assert host.styleSheet() == theme.stylesheet(1.0) + "QLabel { margin: 3px; }"
        assert theme.THEMES["frost"]["colors"]["BG"] in theme.current_sheet(qapp)

        later = QWidget()   # no parent, opened after the switch
        qtbot.addWidget(later)
        later.show()
        assert later.styleSheet() == theme.stylesheet(1.0)
        child = QWidget(host, Qt.Dialog)   # inherits, so it needs no copy
        child.show()
        assert child.styleSheet() == ""
    finally:
        monkeypatch.undo()
        theme.apply(qapp, scale=1.0, name="nexus")
    assert host.styleSheet() == "QLabel { margin: 3px; }"


def test_parser_chart_legend_uses_blocks_on_light_themes(ctx, qapp, qtbot):
    from vanadiel_nexus.ui.pages.parser import ParserPage

    theme.apply(qapp, scale=1.0, name="nexus")
    page = ParserPage(ctx)
    qtbot.addWidget(page)
    page._legend_names = ["Adventurer"]
    page._render_chart_legend()
    dark = page.chart_legend.text()
    try:
        theme.switch(qapp, "parchment")
        assert "\u25a0" in page.chart_legend.text() and "\u2014" not in page.chart_legend.text()
    finally:
        theme.apply(qapp, scale=1.0, name="nexus")
        page._refresh_theme()
    assert page.chart_legend.text() == dark and "\u2014" in dark
