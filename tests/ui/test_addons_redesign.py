"""Tests for S40 Addons & Plugins redesign (P16-P20, P24) and Settings cleanup (P20)."""
from pathlib import Path

from PySide6.QtWidgets import QCheckBox, QPushButton, QSpinBox

from tests.ui.test_layout import ctx, win  # noqa: F401 (pytest fixtures)
from vanadiel_nexus.ui.pages.addons import AddonsPage
from vanadiel_nexus.ui.pages.settings import SettingsPage


class _StandInAddonCharStore:
    """Stand-in for Nova's per-character addon store (enabled / set_enabled / characters_for)."""

    def __init__(self, chars=("Smalls", "Tiny")):
        self._chars = list(chars)
        self._state: dict[tuple[str, str], bool] = {}

    def characters_for(self, _addon_key: str) -> list[str]:
        return list(self._chars)

    def enabled(self, addon_key: str, character: str, default: bool = True) -> bool:
        return self._state.get((addon_key, character), default)

    def set_enabled(self, addon_key: str, character: str, on: bool) -> None:
        self._state[(addon_key, character)] = bool(on)


def test_addons_tabs_and_closed_by_default(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)

    # Nexus Addons + Windower Addons + Treasury
    assert page.tabs.count() == 3
    assert page.tabs.tabText(0).startswith("Nexus Addons")
    assert page.tabs.tabText(1).startswith("Windower Addons")
    assert page.tabs.tabText(2) == "Treasury"

    # Look B folded defaults strip is closed by default
    assert not page.defaults_strip.is_expanded()
    page.defaults_strip.toggle()
    assert page.defaults_strip.is_expanded()

    # P17: all Nexus addon bars closed by default, no Edit settings button, Reload in game kept
    assert len(page._nexus_bars) >= 7
    for bar in page._nexus_bars.values():
        assert not bar.is_expanded()
        assert bar.reload_btn.text() == "Reload in game"
        assert not any(b.text() == "Edit settings" for b in bar.findChildren(QPushButton))

    # Clicking/toggling a bar opens and closes its settings drawer
    target_bar = page._nexus_bars["enemy_target_bar"]
    target_bar.toggle()
    assert target_bar.is_expanded()
    target_bar.toggle()
    assert not target_bar.is_expanded()


def test_overlay_live_preview_updates_with_theme_font_and_size(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)

    page._target_theme.setCurrentIndex(page._target_theme.findData("crimson"))
    assert page._target_preview.look["id"] == "crimson"

    page._target_font.setCurrentIndex(page._target_font.findData("Consolas"))
    assert page._target_preview.font_family == "Consolas"

    page._target_size_slider.setValue(130)
    assert page._target_preview.size_pct == 91   # drawn at 70% of the slider
    assert "130%" in page._target_stage.meta_pill.text()


def test_settings_page_keeps_only_app_settings(ctx, qtbot):
    page = SettingsPage(ctx)
    qtbot.addWidget(page)

    assert not hasattr(page, "overlay_controls")
    assert not hasattr(page, "overlay_frame")
    assert not hasattr(page, "info_line_frame")
    assert not hasattr(page, "player_bars_frame")
    assert not hasattr(page, "party_bars_frame")
    assert not hasattr(page, "g13_overlay_frame")
    # App settings remain
    assert hasattr(page, "windower_label")
    assert hasattr(page, "field_items")
    assert hasattr(page, "scale")


def test_windower_editable_addon_opens_details_panel_xml_and_saves_with_backup(ctx, qtbot):
    root = Path(ctx.windower_dir)
    folder = root / "addons" / "GearInfo"
    (folder / "data").mkdir(parents=True)
    (folder / "GearInfo.lua").write_text("-- gearinfo\n", encoding="utf-8")
    xml = folder / "data" / "settings.xml"
    xml.write_text(
        '<?xml version="1.1" ?>\n'
        '<settings><global><pos><x>100</x></pos><show>true</show></global></settings>\n',
        encoding="utf-8",
    )

    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    assert page.details_panel.isHidden()

    row = next(r for r in page.table.model_.rows if r["name"] == "GearInfo")
    page.table.select_row(row)
    assert not page.details_panel.isHidden()
    assert page.details_panel.tabs.currentIndex() == 0
    assert page.details_panel.settings_edit_btn.isEnabled()

    page.details_panel.settings_edit_btn.click()
    assert page.details_panel.tabs.currentIndex() == 1
    assert page.details_panel.settings_editor is not None
    editors = page.details_panel.settings_editor.findChildren(QSpinBox)
    assert editors
    editors[0].setValue(250)
    save_btn = next(b for b in page.details_panel.settings_editor.findChildren(QPushButton) if b.text().startswith("Save"))
    save_btn.click()

    assert "<x>250</x>" in xml.read_text(encoding="utf-8")
    assert list((folder / "data").glob("settings.xml.*.bak"))


def test_p24_per_character_checkboxes_cover_nexus_and_windower(ctx, qtbot):
    store = _StandInAddonCharStore(("Smalls", "Tiny"))
    ctx.addon_chars = store

    root = Path(ctx.windower_dir)
    for name, has_xml in (("GearInfo", True), ("Anchor", False)):
        folder = root / "addons" / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{name}.lua").write_text(f"-- {name}\n", encoding="utf-8")
        if has_xml:
            (folder / "data").mkdir(exist_ok=True)
            (folder / "data" / "settings.xml").write_text(
                "<settings><global><show>true</show></global></settings>", encoding="utf-8"
            )

    page = AddonsPage(ctx)
    qtbot.addWidget(page)

    # Nexus addon per-character toggle
    target_char_row = page._nexus_char_rows[0]
    assert set(target_char_row.checkboxes.keys()) == {"Smalls", "Tiny"}
    assert target_char_row.checkboxes["Tiny"].isChecked()
    target_char_row.checkboxes["Tiny"].setChecked(False)
    assert store.enabled("nexus.enemy_target_bar", "Tiny") is False
    assert store.enabled("nexus.enemy_target_bar", "Smalls") is True

    # Editable Windower addon per-character toggle in right-side details panel
    gi_row = next(r for r in page.table.model_.rows if r["name"] == "GearInfo")
    page.table.select_row(gi_row)
    assert set(page.details_panel.char_checkboxes.keys()) == {"Smalls", "Tiny"}
    # F20: GearInfo doesn't start with the game here, so nobody's box starts ticked.
    assert not any(b.isChecked() for b in page.details_panel.char_checkboxes.values())
    page.details_panel.char_checkboxes["Tiny"].setChecked(True)
    assert store.enabled("windower.gearinfo", "Tiny") is True
    page.details_panel.char_checkboxes["Tiny"].setChecked(False)
    assert store.enabled("windower.gearinfo", "Tiny") is False

    # Non-editable Windower addon selected in table also gets per-character checkboxes in panel
    anchor_row = next(r for r in page.table.model_.rows if r["name"] == "Anchor")
    page.table.select_row(anchor_row)
    assert set(page.details_panel.char_checkboxes.keys()) == {"Smalls", "Tiny"}
    assert not page.details_panel.char_checkboxes["Smalls"].isChecked()   # F20: not a startup addon
    page.details_panel.char_checkboxes["Smalls"].setChecked(True)
    assert store.enabled("windower.anchor", "Smalls") is True


def test_p23_g13_overlay_settings_moved_off_addons_keeping_per_character_row(ctx, qtbot):
    """P23: G13 overlay settings live on G13 Controls; Addons & Plugins keeps only the bar + per-character row."""
    from PySide6.QtWidgets import QComboBox, QSlider
    from vanadiel_nexus.ui.addon_bar import PerCharacterRow

    store = _StandInAddonCharStore(("Smalls", "Tiny"))
    ctx.addon_chars = store
    page = AddonsPage(ctx)
    qtbot.addWidget(page)

    assert not hasattr(page, "_g13_size_slider")
    assert not hasattr(page, "_g13_preview")

    g13_bar = page._nexus_bars["g13_overlay"]
    assert not g13_bar.is_expanded()
    g13_bar.toggle()
    assert not g13_bar.findChildren(QSlider)
    assert not g13_bar.findChildren(QComboBox)
    assert page.g13_open_controls_btn.text() == "Open G13 Controls ↗"

    char_rows = g13_bar.findChildren(PerCharacterRow)
    assert len(char_rows) == 1
    assert char_rows[0].addon_key == "nexus.g13_overlay"
    char_rows[0].checkboxes["Tiny"].setChecked(False)
    assert store.enabled("nexus.g13_overlay", "Tiny") is False

    # Toggling g13_overlay from G13 Controls stays in sync when Addons refreshes
    ctx.settings.set("g13_overlay", True)
    page.refresh()
    assert g13_bar.checkbox.isChecked() is True
    assert g13_bar.status_pill.text() == "Running"


def test_enemy_bar_debuff_timers_checkbox_defaults_on_and_syncs(ctx, qtbot):
    """Job 18/22: the enemy bar card has the debuff-timer switch Nova's addon reads."""
    synced = []
    ctx.sync_small_addons = lambda: synced.append(ctx.settings.get("enemy_bar_debuff_timers"))
    page = AddonsPage(ctx)
    qtbot.addWidget(page)

    cb = page._target_debuff_timers_cb
    assert cb.accessibleName() == "Show debuff timers on enemy bar"
    assert cb.isChecked() is True
    cb.setChecked(False)
    assert ctx.settings.get("enemy_bar_debuff_timers") is False
    assert synced and synced[-1] is False


def test_same_as_player_bar_locks_the_enemy_theme_and_previews_the_player_colours(ctx, qtbot):
    """F25: with "Same as Player bar" the game uses the Player bar's theme, so the app shows that too."""
    ctx.settings.set("player_bars_look", "framed")
    ctx.settings.set("player_bars_theme", "brass")
    ctx.settings.set("enemy_overlay_theme", "runestone")
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page._target_look.setCurrentIndex(page._target_look.findData("same"))
    assert not page._target_theme.isEnabled()
    assert page._target_theme.currentText() == "Follows Player bar"
    assert page._target_preview.look["id"] == "brass"

    page._target_look.setCurrentIndex(page._target_look.findData("framed"))
    assert page._target_theme.isEnabled()
    assert page._target_theme.currentData() == "runestone"
    assert page._target_preview.look["id"] == "runestone"


def test_same_as_player_bar_locks_the_parser_theme_and_previews_the_player_colours(ctx, qtbot):
    """F25 parity on parser board: 'Same as Player bar' locks theme combo and previews Player bar colours."""
    ctx.settings.set("player_bars_look", "framed")
    ctx.settings.set("player_bars_theme", "brass")
    ctx.settings.set("parser_board_theme", "runestone")
    page = AddonsPage(ctx)
    qtbot.addWidget(page)

    page._parser_look.setCurrentIndex(page._parser_look.findData("same"))
    assert not page._parser_theme.isEnabled()
    assert page._parser_theme.currentText() == "Follows Player bar"
    assert page._parser_preview.look["id"] == "brass"
    assert page._parser_preview.material_mark == 2

    page._parser_look.setCurrentIndex(page._parser_look.findData("framed"))
    assert page._parser_theme.isEnabled()
    assert page._parser_theme.currentData() == "runestone"
    assert page._parser_preview.look["id"] == "runestone"
    assert page._parser_preview.material_mark == 3


def test_s65_see_through_disabled_when_box_off_on_enemy_and_parser_cards(ctx, qtbot):
    """S65: See-through greys out with hint while Box is off, keeping the saved value."""
    hint = "See-through fades the box. Turn Box on to use it."
    ctx.settings.set("overlay_see_through", 35)
    page = AddonsPage(ctx)
    qtbot.addWidget(page)

    # Enemy Target Bar pair
    assert page._target_see_through_slider.isEnabled()
    assert page._target_see_through_slider.value() == 35
    assert page._target_see_through_slider.toolTip() == ""
    page._target_box_cb.setChecked(False)
    assert not page._target_see_through_slider.isEnabled()
    assert page._target_see_through_slider.toolTip() == hint
    assert page._target_see_through_row.toolTip() == hint
    assert ctx.settings.get("overlay_see_through") == 35
    page._target_box_cb.setChecked(True)
    assert page._target_see_through_slider.isEnabled()
    assert page._target_see_through_slider.toolTip() == ""
    assert page._target_see_through_slider.value() == 35

    # Combat Parser pair
    assert page._parser_see_through_slider.isEnabled()
    assert page._parser_see_through_slider.value() == 35
    page._parser_box_cb.setChecked(False)
    assert not page._parser_see_through_slider.isEnabled()
    assert page._parser_see_through_slider.toolTip() == hint
    assert page._parser_see_through_row.toolTip() == hint
    assert ctx.settings.get("overlay_see_through") == 35
    page._parser_box_cb.setChecked(True)
    assert page._parser_see_through_slider.isEnabled()
    assert page._parser_see_through_slider.toolTip() == ""
    assert page._parser_see_through_slider.value() == 35
