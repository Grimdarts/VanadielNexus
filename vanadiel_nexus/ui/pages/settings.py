"""Settings: Windower folder, text size, where your data lives, version and updates."""
from xml.etree.ElementTree import ParseError

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout, QLineEdit, QMessageBox, QScrollArea,
    QSizePolicy, QSlider, QVBoxLayout, QWidget,
)

from ...core import framework_install, framework_setup, hd_maps, itemizer, overlay_look, paths, small_addons
from ...core.wiki import SITES
from .. import widgets
from ..framework_setup import InstallDialog
from ..item_links import default_site
from ..overlay_look import OverlayControls
from ..treasury_editor import open_treasury_editor
from .base import Page

SUCCESS = "#34D399"
WARNING = "#F59E0B"


def _section(title: str) -> tuple:
    frame = QFrame()
    frame.setObjectName("Panel")
    frame.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
    outer = QVBoxLayout(frame)
    outer.setContentsMargins(18, 14, 18, 16)
    outer.setSpacing(10)
    outer.addWidget(widgets.label(title, "SectionTitle"))
    grid = QGridLayout()
    grid.setHorizontalSpacing(16)
    grid.setVerticalSpacing(10)
    grid.setColumnStretch(1, 1)
    outer.addLayout(grid)
    return frame, grid


class SettingsPage(Page):
    title = "Settings"
    key = "settings"

    def __init__(self, ctx):
        super().__init__(ctx)
        win_frame, g = _section("Game")
        self.windower_label = widgets.label("", wrap=True)
        g.addWidget(widgets.label("Windower folder", "Caption"), 0, 0)
        g.addWidget(self.windower_label, 0, 1)
        g.addWidget(widgets.button("Change…", on_click=self._choose_windower), 0, 2)
        g.addWidget(widgets.label("Setup", "Caption"), 1, 0)
        self.setup_label = widgets.label("")
        g.addWidget(self.setup_label, 1, 1)
        g.addWidget(widgets.button("Open checklist", on_click=self._open_setup), 1, 2)

        self.overlay_frame, g = _section("Overlay look")
        self.overlay_controls = OverlayControls(ctx)
        g.addWidget(self.overlay_controls, 0, 0, 1, 3)

        self.game_tools_frame, g = _section("In-game tools")
        self._small_switch(g, 0, "azure_by_job", "AzureSets only when needed",
                           "Loads AzureSets when Blue Mage is your main job or subjob.")
        self._small_switch(g, 3, "accept_invites", "Accept invites from",
                           "Only these names can invite you while you play solo. Separate names with commas.")
        self.invite_names = QLineEdit(ctx.settings.get("invite_names") or "")
        self.invite_names.setAccessibleName("Names allowed to invite you")
        self.invite_names.setPlaceholderText("Character names")
        self.invite_names.setMaxLength(680)
        self.invite_names.editingFinished.connect(
            lambda: self._save_small_tool("invite_names", self.invite_names.text()))
        g.addWidget(self.invite_names, 5, 0, 1, 3)
        self._small_switch(g, 6, "find_in_chat", "Find items in chat",
                           "Type //vn find and part of an item name. Nexus must be open.")
        self.info_line_frame, g = _section("Info line")
        self._small_switch(g, 0, "info_line", "Show the info line",
                           "Pick what to show and drag the Info line box in Layout.")
        for row, key, label, hint in ((2, "info_zone_time", "Time in zone", ""),
                                      (3, "info_speed", "Movement speed", ""),
                                      (4, "info_distance", "Distance to target",
                                       "Also shows how far above or below the target is, "
                                       "and your pet's distance when it's out.")):
            self._small_switch(g, row, key, label, hint)
        self.info_theme = self.overlay_controls.theme_override(
            g, 6, "Info line theme", "info_theme", {"info_theme": ctx.settings.get("info_theme") or "global"},
            save=self._save_small_tool)
        self.info_look = self._look_choice(
            g, 7, "Info line look", "info_look", small_addons.INFO_LOOKS,
            small_addons.info_look(ctx.settings.get("info_look")), self._save_small_tool)

        self.player_bars_frame, g = _section("Player Bars")
        self._small_switch(g, 0, "player_bars", "Show Player Bars",
                           "See your HP, MP and TP, plus your pet when it is out.")
        for row, label, key, options in (
            (1, "Player Bars look", "player_bars_look", small_addons.PLAYER_LOOKS),
            (3, "Player Bars size", "player_bars_size", small_addons.BAR_SIZES),
            (4, "Pet look", "pet_bars_look", small_addons.PET_LOOKS),
            (5, "Pet size", "pet_bars_size", small_addons.PET_SIZES),
            (6, "Pet job line", "pet_bars_details", {"saved": "Use previous setting", "show": "Show", "hide": "Hide"}),
        ):
            self._look_choice(g, row, label, key, options, small_addons.choice(ctx.settings, key, options),
                              self._save_small_tool)
        self.player_theme = QComboBox()
        self.player_theme.setAccessibleName("Player Bars theme")
        g.addWidget(widgets.label("Player Bars theme"), 2, 0)
        g.addWidget(self.player_theme, 2, 1, 1, 2)
        self.set_player_themes()
        self.player_theme.currentIndexChanged.connect(
            lambda _index: self._save_small_tool("player_bars_theme", self.player_theme.currentData()))
        self._small_switch(g, 7, "pet_bars_down", "Open the pet bar below",
                           "Classic pet bars always open below.")

        self.party_bars_frame, g = _section("Party Bars")
        self._small_switch(g, 0, "party_bars", "Show Party Bars",
                           "See party TP and target health on the game list or in a separate panel.")
        self._look_choice(g, 1, "Party Bars look", "party_bars_look", small_addons.PARTY_LOOKS,
                          small_addons.choice(ctx.settings, "party_bars_look", small_addons.PARTY_LOOKS, "game"),
                          self._save_small_tool)
        self.overlay_controls.theme_override(
            g, 2, "Party panel theme", "party_bars_theme",
            {"party_bars_theme": ctx.settings.get("party_bars_theme") or "global"}, save=self._save_small_tool)

        self.g13_overlay_frame, g = _section("G13 overlay")
        self._small_switch(g, 0, "g13_overlay", "Show the G13 overlay",
                           "Needs G13 controls on: G13 controls page, Turn Controls on. Then Alt+F12 shows or hides it. "
                           "Your saved always-on or pop-up choice still applies.")
        self._look_choice(g, 1, "G13 overlay look", "g13_overlay_look", small_addons.G13_LOOKS,
                          small_addons.choice(ctx.settings, "g13_overlay_look", small_addons.G13_LOOKS, "keycaps"),
                          self._save_small_tool)
        self.overlay_controls.theme_override(
            g, 2, "G13 overlay theme", "g13_overlay_theme",
            {"g13_overlay_theme": ctx.settings.get("g13_overlay_theme") or "global"}, save=self._save_small_tool)
        stripes = QCheckBox("Show colors by action type")
        stripes.setChecked(ctx.settings.get("g13_overlay_stripes") is not False)
        stripes.toggled.connect(lambda on: self._save_small_tool("g13_overlay_stripes", on))
        g.addWidget(stripes, 3, 0, 1, 3)

        self.treasury_frame, g = _section("Treasury")
        g.addWidget(widgets.label("Edit the lists Treasury uses to pass, lot and drop items.",
                                  "Caption", wrap=True), 0, 0, 1, 3)
        g.addWidget(widgets.button("Edit Treasury lists…", on_click=self._edit_treasury), 1, 0, 1, 3, Qt.AlignLeft)

        field_frame, g = _section("Field items")
        self.field_items = QCheckBox("Use items from Satchel, Sack and Case")
        self.field_items.setChecked(ctx.settings.get("field_items_enabled") is not False)
        self.field_items.toggled.connect(lambda on: self._set_field_items("field_items_enabled", on))
        g.addWidget(self.field_items, 0, 0, 1, 3)
        self.field_put_back = QCheckBox("Put leftovers back")
        self.field_put_back.setChecked(ctx.settings.get("field_items_put_back") is not False)
        self.field_put_back.setEnabled(self.field_items.isChecked())
        self.field_put_back.toggled.connect(lambda on: self._set_field_items("field_items_put_back", on))
        g.addWidget(self.field_put_back, 1, 0, 1, 3)
        self.itemizer_notice = widgets.label(
            "Itemizer’s AutoItems is on. If Itemizer is loaded, both addons can try to grab the same item.",
            "Caption", wrap=True)
        self.itemizer_turn_off = widgets.button("Turn off Itemizer AutoItems", on_click=self._disable_itemizer)
        g.addWidget(self.itemizer_notice, 2, 0, 1, 3)
        g.addWidget(self.itemizer_turn_off, 3, 0, 1, 3, Qt.AlignLeft)
        self.itemizer_next_step = widgets.label("", "Caption", wrap=True)
        self.itemizer_next_step.hide()
        g.addWidget(self.itemizer_next_step, 4, 0, 1, 3)

        gs_frame, g = _section("GearSwap framework")
        g.addWidget(widgets.label("Status", "Caption"), 0, 0)
        self.framework_label = widgets.label("", wrap=True)
        g.addWidget(self.framework_label, 0, 1)
        self.framework_update_btn = widgets.button("Update", on_click=self._update_framework)
        g.addWidget(self.framework_update_btn, 0, 2)
        g.addWidget(widgets.label("Characters", "Caption"), 1, 0)
        self.framework_profiles = widgets.label("", wrap=True)
        g.addWidget(self.framework_profiles, 1, 1)
        self.framework_install_btn = widgets.button("Set up a character…", "primary", self._install_framework)
        g.addWidget(self.framework_install_btn, 1, 2)
        g.addWidget(widgets.label(
            "The framework lets Nexus fill and edit your GearSwap sets for you (Fill from Guides, Auto-Build, "
            "Apply in Sets). It sits next to your own GearSwap files and never changes, renames or deletes them.",
            "Caption", wrap=True), 2, 0, 1, 3)

        look_frame, g = _section("Appearance")
        self.scale = QSlider(Qt.Horizontal)
        self.scale.setRange(90, 130)
        self.scale.setSingleStep(5)
        self.scale.setPageStep(10)
        self.scale.setValue(round(float(ctx.settings.get("text_scale") or 1.0) * 100))
        self.scale_label = widgets.label(f"{self.scale.value()}%")
        self.scale.sliderReleased.connect(self._apply_scale)
        self.scale.valueChanged.connect(lambda v: self.scale_label.setText(f"{v}%"))
        g.addWidget(widgets.label("Text size", "Caption"), 0, 0)
        g.addWidget(self.scale, 0, 1)
        g.addWidget(self.scale_label, 0, 2)
        self.wiki_site = QComboBox()
        for key, name in SITES:
            self.wiki_site.addItem(name, key)
        self.wiki_site.setCurrentIndex(max(0, self.wiki_site.findData(default_site(ctx))))
        self.wiki_site.currentIndexChanged.connect(
            lambda _i: ctx.settings.set("wiki_site", self.wiki_site.currentData()))
        g.addWidget(widgets.label("Default wiki site", "Caption"), 1, 0)
        g.addWidget(self.wiki_site, 1, 1, Qt.AlignLeft)
        self.hover_popups = QCheckBox("Show item popups on hover")
        hover_val = ctx.settings.get("hover_item_popups")
        self.hover_popups.setChecked(True if hover_val is None else bool(hover_val))
        self.hover_popups.toggled.connect(lambda on: ctx.settings.set("hover_item_popups", bool(on)))
        g.addWidget(widgets.label("Item popups", "Caption"), 2, 0)
        g.addWidget(self.hover_popups, 2, 1, 1, 2, Qt.AlignLeft)
        g.addWidget(widgets.label(
            "When off, item details still open from the Item details button, right-click menu, or Alt+I.",
            "Caption", wrap=True), 3, 1, 1, 2)

        map_frame, g = _section("World Map")
        pack_label = widgets.label("HD map pack (optional)", "Caption")
        self.hd_map_packs = QLineEdit(ctx.settings.get(hd_maps.PACK_SETTING) or "")
        self.hd_map_packs.setPlaceholderText("Choose one or more Remapster ZIP files")
        self.hd_map_packs.setToolTip("Use Browse to select ZIP files. Clear this field to turn off HD maps.")
        self.hd_map_packs.setClearButtonEnabled(True)
        self.hd_map_packs.editingFinished.connect(self._save_hd_map_packs)
        pack_label.setBuddy(self.hd_map_packs)
        self.hd_map_packs.setAccessibleName(pack_label.text())
        g.addWidget(pack_label, 0, 0)
        g.addWidget(self.hd_map_packs, 0, 1)
        g.addWidget(widgets.button("Browse…", on_click=self._choose_hd_map_packs), 0, 2)
        g.addWidget(widgets.label(
            "Download both Remapster Wiki packs at remapster.com/downloads/ and use the ZIP files as they are.",
            "Caption", wrap=True), 1, 0, 1, 3)

        data_frame, g = _section("Your data")
        g.addWidget(widgets.label("Data folder", "Caption"), 0, 0)
        g.addWidget(widgets.label(ctx.data_dir, wrap=True), 0, 1)
        g.addWidget(widgets.button("Open", on_click=lambda: ctx.open_path(ctx.data_dir)), 0, 2)
        note = widgets.label("Your tracker, wishlist and inventory live here. Updates never change this folder; "
                             "every save keeps the previous copy as a .bak file.", "Caption", wrap=True)
        g.addWidget(note, 1, 0, 1, 3)
        if ctx.db.recovery_source:
            reason = ("Your database couldn't be read at startup. " if ctx.db.unreadable_path
                      else "Your primary database was missing at startup. ")
            outcome = ("A backup was loaded. " if ctx.db.recovery_source == "backup"
                       else "There was no usable backup, so defaults were loaded. ")
            evidence = (f"The unreadable file was kept at {ctx.db.unreadable_path}."
                        if ctx.db.unreadable_path else "")
            warn = widgets.label(reason + outcome + evidence, wrap=True)
            warn.setStyleSheet("color: #F59E0B;")
            g.addWidget(warn, 2, 0, 1, 3)

        about_frame, g = _section("About")
        g.addWidget(widgets.label("Version", "Caption"), 0, 0)
        g.addWidget(widgets.label(f"v{ctx.version}" + ("" if paths.IS_FROZEN else " (running from source)")), 0, 1)
        self.update_btn = widgets.button("Check for updates", on_click=self._check_updates)
        self.update_btn.setEnabled(paths.IS_FROZEN)
        g.addWidget(self.update_btn, 0, 2)
        g.addWidget(widgets.label("Project", "Caption"), 1, 0)
        g.addWidget(widgets.button("github.com/Grimdarts/VanadielNexus ↗", "ghost",
                                   lambda: ctx.open_url("https://github.com/Grimdarts/VanadielNexus")), 1, 1,
                    Qt.AlignLeft)

        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        content = QWidget()
        sections = QVBoxLayout(content)
        sections.setContentsMargins(0, 0, 0, 0)
        sections.setSpacing(self.layout_.spacing())
        for frame in (win_frame, field_frame, gs_frame, look_frame, self.overlay_frame, self.game_tools_frame, self.info_line_frame, self.player_bars_frame, self.party_bars_frame, self.g13_overlay_frame, self.treasury_frame, map_frame, data_frame, about_frame):
            sections.addWidget(frame)
        sections.addStretch(1)
        scroll.setWidget(content)
        self.layout_.addWidget(scroll)
        ctx.windower_changed.connect(self._field_items_folder_changed)
        self.on_shown()

    def _edit_treasury(self) -> None:
        open_treasury_editor(self, self.ctx)

    def set_player_themes(self):
        settings = self.ctx.settings
        look = settings.get("player_bars_look")
        combo = self.player_theme
        blocked = combo.blockSignals(True)
        combo.clear()
        combo.addItem("Classic looks keep their own colors" if look in small_addons.CLASSIC_LOOKS
                      else "Use the main theme", "global")
        if look not in small_addons.CLASSIC_LOOKS:
            for key, theme in overlay_look.themes().items():
                combo.addItem(theme["name"], key)
            if look == "framed":
                for key, label in small_addons.BAR_MATERIALS.items():
                    combo.addItem(label, key)
        combo.setCurrentIndex(max(0, combo.findData(settings.get("player_bars_theme") or "global")))
        combo.setEnabled(look not in small_addons.CLASSIC_LOOKS)
        combo.blockSignals(blocked)

    def _look_choice(self, grid, row, label, key, choices, current, save):
        combo = QComboBox()
        combo.setAccessibleName(label)
        for value, name in choices.items():
            combo.addItem(name, value)
        combo.setCurrentIndex(combo.findData(current))
        combo.currentIndexChanged.connect(lambda _index: save(key, combo.currentData()))
        grid.addWidget(widgets.label(label), row, 0)
        grid.addWidget(combo, row, 1, 1, 2)
        return combo

    def _save_small_tool(self, key, value):
        self.ctx.settings.set(key, value)
        if key == "player_bars_look":
            self.set_player_themes()
        sync = getattr(self.ctx, "sync_small_addons", None)
        if sync is not None:
            sync()

    def _small_switch(self, grid, row, key, title, hint=None):
        switch = QCheckBox(title)
        switch.setChecked(self.ctx.settings.get(key) is True)
        switch.toggled.connect(lambda value: self._save_small_tool(key, value))
        if not hint:
            grid.addWidget(switch, row, 0, 1, 3)
            return
        # The hint lives in the switch's own cell, so a control placed on the next row can't draw over it.
        box = QWidget()
        box.setObjectName(f"switch_{key}")
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(4)
        column.addWidget(switch)
        column.addWidget(widgets.label(hint, "Caption", wrap=True))
        grid.addWidget(box, row, 0, 1, 3)

    def _field_items_folder_changed(self, *_args) -> None:
        self.itemizer_next_step.hide()
        self.on_shown()

    def _set_field_items(self, key: str, enabled: bool) -> None:
        self.itemizer_next_step.hide()
        self.ctx.settings.set(key, enabled)
        self.field_put_back.setEnabled(self.field_items.isChecked())
        self.ctx.sync_field_items_settings()
        self._refresh_itemizer_notice()

    def _refresh_itemizer_notice(self) -> None:
        show = self.field_items.isChecked() and itemizer.auto_items_on(self.ctx.windower_dir)
        self.itemizer_notice.setVisible(show)
        self.itemizer_turn_off.setVisible(show)
        if show:
            self.itemizer_next_step.hide()

    def _disable_itemizer(self) -> None:
        try:
            backup = itemizer.disable_auto_items(self.ctx.windower_dir)
        except (OSError, ParseError) as error:
            self.info("Itemizer settings", f"Couldn't turn off AutoItems. {error}")
            self._refresh_itemizer_notice()
            return
        # No reload from here: Nexus can't tell whether Itemizer is running, and a reload would load it if it isn't.
        if backup:
            self.itemizer_next_step.setText(
                "Itemizer AutoItems is off. If Itemizer is running, type //lua reload itemizer in game.")
            self.itemizer_next_step.show()
        self._refresh_itemizer_notice()

    def on_shown(self) -> None:
        self.windower_label.setText(self.ctx.windower_dir or "Not found")
        win = self.window()
        if hasattr(win, "setup_summary"):
            done, total = win.setup_summary()
            self.setup_label.setText("Complete" if done == total else f"{done} of {total} steps done")
        self.refresh_framework()
        self._refresh_itemizer_notice()

    # ---- GearSwap framework ------------------------------------------------------------------------------------

    def refresh_framework(self) -> None:
        windower_dir = self.ctx.windower_dir or ""
        try:
            status = framework_setup.read_status(windower_dir)
        except framework_install.InstallError as error:
            status, problem = None, str(error)
        else:
            problem = ""
        view = framework_setup.describe_status(status)
        self.framework_label.setText(problem or view.text)
        colour = {"success": SUCCESS, "warning": WARNING}.get("warning" if problem else view.tone, "")
        self.framework_label.setStyleSheet(f"color: {colour};" if colour else "")
        self.framework_update_btn.setVisible(view.action == "update" and not problem)
        self.framework_install_btn.setEnabled(view.action == "install" and not problem)
        profiles = framework_setup.installed_profiles(self.ctx.data_dir, windower_dir) if status else []
        self.framework_profiles.setText(
            "\n".join(f"{p.character}: {', '.join(p.jobs)}" for p in profiles) if profiles
            else "None set up yet")

    def _install_framework(self) -> None:
        dialog = InstallDialog(self.ctx, self)
        if dialog.exec() and dialog.result is not None:
            record = dialog.result.record
            QMessageBox.information(
                self, "GearSwap set up",
                f"GearSwap is set up for {record.get('character')}: {', '.join(record.get('jobs', []))}.\n\n"
                "In game, change to one of these jobs or type //gs reload to load it. Its sets start empty: use "
                "Fill from Guides or Auto-Build on the Sets page to fill them.")
        self.refresh_framework()

    def _update_framework(self) -> None:
        status = framework_setup.read_status(self.ctx.windower_dir or "")
        if status is None:
            return
        old = status["installed"] or "the installed version"
        answer = QMessageBox.question(
            self, "Update the GearSwap framework",
            f"Update the framework from {old} to {status['bundled']}?\n\n"
            "The current one is moved to GearSwap\\data\\PlayerSystem.backups first. Your characters' gear "
            "files are not changed.")
        if answer != QMessageBox.Yes:
            return
        try:
            result = framework_install.update(self.ctx.windower_dir, self.ctx.data_dir)
        except framework_install.InstallError as error:
            QMessageBox.warning(self, "Not updated", str(error))
        else:
            if result.up_to_date:
                message = "The framework is already up to date."
            else:
                message = (f"Updated to {result.to_version}. In game, type //gs reload.\n\n"
                           f"The previous framework is kept in {result.backup_dir}.")
                if result.local_changes:
                    message += ("\n\nThese files had been changed by hand. They are in the backup and were not "
                                "carried over:\n" + "\n".join(result.local_changes[:10]))
            QMessageBox.information(self, "Framework updated", message)
        self.refresh_framework()

    def _save_hd_map_packs(self) -> None:
        self.ctx.settings.set(hd_maps.PACK_SETTING, self.hd_map_packs.text().strip())

    def _choose_hd_map_packs(self) -> None:
        packs, _ = QFileDialog.getOpenFileNames(self, "Choose Remapster map packs", "", "ZIP files (*.zip)")
        if packs:
            self.hd_map_packs.setText(hd_maps.PACK_PATH_SEPARATOR.join(packs))
            self._save_hd_map_packs()

    def _choose_windower(self) -> None:
        win = self.window()
        if hasattr(win, "choose_windower"):
            win.choose_windower()

    def _open_setup(self) -> None:
        win = self.window()
        if hasattr(win, "open_setup"):
            win.open_setup()

    def _apply_scale(self) -> None:
        win = self.window()
        if hasattr(win, "apply_text_scale"):
            win.apply_text_scale(self.scale.value() / 100)

    def _check_updates(self) -> None:
        win = self.window()
        if hasattr(win, "check_for_updates"):
            win.check_for_updates(manual=True)
