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

    # P19: Nexus Addons + Windower Addons only (My Addons is gone)
    assert page.tabs.count() == 2
    assert page.tabs.tabText(0).startswith("Nexus Addons")
    assert page.tabs.tabText(1).startswith("Windower Addons")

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
    assert page._target_preview.size_pct == 130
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


def test_windower_editable_addon_uses_collapsible_bar_and_saves_with_backup(ctx, qtbot):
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
    assert "gearinfo" in page._windower_bars
    _row, bar, _char_row = page._windower_bars["gearinfo"]
    assert not bar.is_expanded()
    assert bar.reload_btn.text() == "Reload in game"

    bar.toggle()
    assert bar.is_expanded()
    editors = bar.findChildren(QSpinBox)
    assert editors
    editors[0].setValue(250)
    save_btn = next(b for b in bar.findChildren(QPushButton) if b.text().startswith("Save"))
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

    # Editable Windower addon per-character toggle
    _row, gi_bar, gi_char_row = page._windower_bars["gearinfo"]
    gi_bar.toggle()
    assert set(gi_char_row.checkboxes.keys()) == {"Smalls", "Tiny"}
    # F20: GearInfo doesn't start with the game here, so nobody's box starts ticked.
    assert not any(b.isChecked() for b in gi_char_row.checkboxes.values())
    gi_char_row.checkboxes["Tiny"].setChecked(True)
    assert store.enabled("windower.gearinfo", "Tiny") is True
    gi_char_row.checkboxes["Tiny"].setChecked(False)
    assert store.enabled("windower.gearinfo", "Tiny") is False

    # Non-editable Windower addon selected in table also gets per-character checkboxes
    anchor_row = next(r for r in page.table.model_.rows if r["name"] == "Anchor")
    page.table.select_row(anchor_row)
    assert page.selected_char_row is not None
    assert not page.selected_char_row.checkboxes["Smalls"].isChecked()   # F20: not a startup addon
    page.selected_char_row.checkboxes["Smalls"].setChecked(True)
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
