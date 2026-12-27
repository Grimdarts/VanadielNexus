"""Settings controls and live sample for Nexus overlays."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QButtonGroup, QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QSizePolicy, QSlider, QWidget

from ..core import overlay_look, overlay_sizes
from . import widgets


class TargetSample(QWidget):
    def __init__(self, theme, size=100, see_through=0, parent=None):
        super().__init__(parent)
        self.setMinimumSize(112, 86)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.set_look(theme, size, see_through)

    def set_look(self, theme, size, see_through):
        self.look, self.text_size, self.see_through = theme, size, see_through
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.look
        box = self.rect().adjusted(1, 1, -2, -2)

        def color(token):
            c = QColor("#" + t[token])
            if token in ("panel", "header"):
                c.setAlpha(round(t["alpha"] * (1 - self.see_through / 100)))
            return c

        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#52616E"))
        p.drawRoundedRect(box, 8, 8)
        p.setPen(QPen(color("edge"), 1))
        p.setBrush(color("panel"))
        p.drawRoundedRect(box, 8, 8)
        p.setPen(Qt.NoPen)
        header = box.adjusted(4, 4, -4, -box.height() + 34)
        p.setBrush(color("header"))
        p.drawRoundedRect(header, 6, 6)
        font = QFont("Segoe UI")
        text_scale = max(0.55, min(1.5, self.text_size / 100))
        font.setPixelSize(round(14 * text_scale))
        font.setBold(True)
        p.setFont(font)
        title = header.adjusted(7, 0, -7, 0)
        p.setPen(QColor("#7E1920" if t["light"] else "#FFABA7"))
        metrics = p.fontMetrics()
        name_width = max(0, title.width() - metrics.horizontalAdvance("62%") - 7)
        name = metrics.elidedText("Apex Bat", Qt.ElideRight, name_width)
        p.drawText(title, Qt.AlignVCenter | Qt.AlignLeft, name)
        p.setPen(color("text"))
        p.drawText(title, Qt.AlignVCenter | Qt.AlignRight, "62%")
        p.setPen(Qt.NoPen)
        p.setBrush(color("track"))
        p.drawRoundedRect(10, 43, box.width() - 19, 8, 4, 4)
        p.setBrush(color("muted"))
        p.drawRoundedRect(10, 43, round((box.width() - 19) * .74), 8, 4, 4)
        p.setBrush(QColor("#1F763A" if t["light"] else "#62D279"))
        p.drawRoundedRect(10, 43, round((box.width() - 19) * .62), 8, 4, 4)
        font.setBold(False)
        font.setPixelSize(round(12 * text_scale))
        p.setFont(font)
        p.setPen(color("muted"))
        p.drawText(10, 73, "Lv.129   1A4")


class OverlayControls(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        values = overlay_look.read(ctx.settings)
        theme_data = overlay_look.themes()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        for col in range(3):
            grid.setColumnStretch(col, 1)

        self.enabled = QCheckBox("Enemy target bar")
        self.enabled.setChecked(values["enemy_target_bar"])
        self.enabled.toggled.connect(lambda value: self.save("enemy_target_bar", value))
        self.enabled.setToolTip("See enemy health, actions and status icons in game.")
        grid.addWidget(self.enabled, 0, 0, 1, 3)
        self.quiet = QCheckBox("Quietly check enemy levels")
        self.quiet.setChecked(values["enemy_quiet_check"])
        self.quiet.toggled.connect(lambda value: self.save("enemy_quiet_check", value))
        grid.addWidget(self.quiet, 1, 0, 1, 3)
        self.everyone = QCheckBox("Show the target bar on players and NPCs too")
        self.everyone.setChecked(values["target_bar_everyone"])
        self.everyone.toggled.connect(lambda value: self.save("target_bar_everyone", value))
        self.everyone.setToolTip("Turn off to see the bar only on enemies.")
        grid.addWidget(self.everyone, 2, 0, 1, 3)
        self.hide_in_menus = QCheckBox("Hide the target bar while a game menu is open")
        self.hide_in_menus.setChecked(values["target_bar_hide_in_menus"])
        self.hide_in_menus.toggled.connect(lambda value: self.save("target_bar_hide_in_menus", value))
        grid.addWidget(self.hide_in_menus, 3, 0, 1, 3)

        self.skillchain = QCheckBox("Skillchain box")
        self.skillchain.setChecked(values["skillchain_box"])
        self.skillchain.toggled.connect(lambda value: self.save("skillchain_box", value))
        self.skillchain.setToolTip("See skillchains, burst elements and what can keep a chain going.")
        grid.addWidget(self.skillchain, 4, 0, 1, 3)

        self.theme_buttons = QButtonGroup(self)
        self._theme_buttons_by_key = {}
        for index, (key, look) in enumerate(theme_data.items()):
            card = QWidget()
            card_layout = QGridLayout(card)
            card_layout.setContentsMargins(0, 0, 0, 0)
            card_layout.setSpacing(4)
            card_layout.setColumnStretch(0, 1)
            button = widgets.button(look["name"])
            button.setProperty("pill", True)
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            button.setCheckable(True)
            button.setChecked(key == values["overlay_theme"])
            button.setToolTip("Use " + look["name"] + " for Nexus overlays")
            self.theme_buttons.addButton(button)
            self._theme_buttons_by_key[key] = button
            button.clicked.connect(lambda _checked=False, key=key: self.save("overlay_theme", key))
            sample = TargetSample(look)
            sample.setCursor(Qt.PointingHandCursor)
            sample.mousePressEvent = lambda event, button=button: button.click() if event.button() == Qt.LeftButton else None
            card_layout.addWidget(button, 1, 0)
            card_layout.addWidget(sample, 0, 0)
            grid.addWidget(card, 5 + index // 3, index % 3)

        self.override = self.theme_override(grid, 8, "Target bar theme", "enemy_overlay_theme", values)
        self.skillchain_override = self.theme_override(
            grid, 9, "Skillchain box theme", "skillchain_overlay_theme", values,
        )
        burst = overlay_look.burst_options(ctx.settings)
        self.burst_glow = QComboBox()
        self.burst_glow.setAccessibleName("Burst glow")
        for key, label in overlay_look.BURST_LOOKS.items():
            self.burst_glow.addItem(label, key)
        self.burst_glow.setCurrentIndex(self.burst_glow.findData(burst["burst_glow"]))
        self.burst_glow.currentIndexChanged.connect(
            lambda _index: self.save("burst_glow", self.burst_glow.currentData()))
        grid.addWidget(widgets.label("Burst glow"), 10, 0)
        grid.addWidget(self.burst_glow, 10, 1, 1, 2)
        self.burst_motion = QCheckBox("Moving glow")
        self.burst_motion.setChecked(burst["burst_motion"])
        self.burst_motion.toggled.connect(lambda value: self.save("burst_motion", value))
        grid.addWidget(self.burst_motion, 11, 0)
        self.burst_glow_size = QComboBox()
        self.burst_glow_size.setAccessibleName("Burst glow size")
        for key, label in overlay_look.BURST_SIZES.items():
            self.burst_glow_size.addItem(label, key)
        self.burst_glow_size.setCurrentIndex(self.burst_glow_size.findData(burst["burst_glow_size"]))
        self.burst_glow_size.currentIndexChanged.connect(
            lambda _index: self.save("burst_glow_size", self.burst_glow_size.currentData()))
        grid.addWidget(widgets.label("Burst glow size"), 11, 1)
        grid.addWidget(self.burst_glow_size, 11, 2)

        self.burst_sound = QCheckBox("BURST sound")
        self.burst_sound.setChecked(burst["burst_sound"])
        self.burst_sound.toggled.connect(lambda value: self.save("burst_sound", value))
        grid.addWidget(self.burst_sound, 12, 1)
        self.go_sound = QCheckBox("GO! sound")
        self.go_sound.setChecked(burst["go_sound"])
        self.go_sound.toggled.connect(lambda value: self.save("go_sound", value))
        grid.addWidget(self.go_sound, 12, 2)

        self.skillchain_size = self.size_slider(grid, 13, "Skillchain box size", "skillchain")
        self.text_size, self.apply_all_sizes_btn = self.shared_size_row(grid, 14)
        self.see_through = self.slider(grid, 16, "See-through", "overlay_see_through", 0, 60, values)
        self.key = QComboBox()
        for label, code in overlay_look.KEYS.items():
            self.key.addItem(label, code)
        self.key.setCurrentIndex(self.key.findData(values["overlay_clean_key"]))
        self.key.currentIndexChanged.connect(lambda _index: self.save("overlay_clean_key", self.key.currentData()))
        grid.addWidget(widgets.label("Clean screen key"), 17, 0)
        grid.addWidget(self.key, 17, 1, 1, 2)
        grid.addWidget(widgets.label("Press once to hide Nexus overlays and again to bring them back.",
                                     "Caption", wrap=True), 18, 0, 1, 3)
        self.preview = TargetSample(theme_data["nexus"])
        grid.addWidget(widgets.label("Target bar preview", "Caption"), 19, 0, 1, 3)
        grid.addWidget(self.preview, 20, 0, 1, 3)
        sig = getattr(ctx, "overlay_theme_changed", None)
        if sig is not None and hasattr(sig, "connect"):
            sig.connect(self._on_overlay_theme_changed)
        self.refresh_preview()

    def theme_override(self, grid, row, label, setting, values, *, save=None):
        combo = QComboBox()
        combo.addItem("Use the main theme", "global")
        for key, look in overlay_look.themes().items():
            combo.addItem(look["name"], key)
        combo.setCurrentIndex(combo.findData(values[setting]))
        combo.currentIndexChanged.connect(lambda _index: (save or self.save)(setting, combo.currentData()))
        grid.addWidget(widgets.label(label), row, 0)
        grid.addWidget(combo, row, 1, 1, 2)
        return combo

    def size_slider(self, grid, row, label, kind):
        slider = widgets.OverlaySizeSlider()
        slider.setAccessibleName(label)
        slider.setValue(overlay_sizes.size(self.ctx.settings, kind))
        value = widgets.SizeReadout(slider)

        def changed(new):
            self.save(overlay_sizes.KEYS[kind], new)

        slider.valueChanged.connect(changed)
        grid.addWidget(widgets.label(label), row, 0)
        grid.addWidget(slider, row, 1)
        grid.addWidget(value, row, 2)
        return slider

    def shared_size_row(self, grid, row):
        slider = widgets.OverlaySizeSlider()
        slider.setAccessibleName("Set every overlay to")
        slider.setValue(overlay_sizes.DEFAULT)
        value = widgets.SizeReadout(slider)

        def apply_all():
            target = int(slider.value())
            for key in overlay_sizes.KEYS.values():
                self.ctx.settings.set(key, target)
            b = self.skillchain_size.blockSignals(True)
            self.skillchain_size.setValue(target)
            self.skillchain_size.blockSignals(b)
            self.skillchain_size.readout.setText(f"{target}%")
            self.refresh_preview()
            self.ctx.sync_overlay_look()
            layouts = getattr(self.ctx, "layouts", None)
            if layouts is not None and hasattr(layouts, "changed"):
                layouts.changed.emit()

        apply_btn = widgets.button("Apply to all", on_click=apply_all)
        apply_btn.setAccessibleName("Set every overlay to this size")
        host = QWidget()
        hlay = QHBoxLayout(host)
        hlay.setContentsMargins(0, 0, 0, 0)
        hlay.setSpacing(6)
        hlay.addWidget(slider, 1)
        hlay.addWidget(value)
        hlay.addWidget(apply_btn)
        grid.addWidget(widgets.label("Set every overlay to"), row, 0)
        grid.addWidget(host, row, 1, 1, 2)
        grid.addWidget(widgets.label(
            f"{widgets.OVERLAY_SIZE_HINT} Replaces every overlay's individual size.", "Caption", wrap=True,
        ), row + 1, 0, 1, 3)
        return slider, apply_btn

    def slider(self, grid, row, label, key, lo, hi, values):
        slider = QSlider(Qt.Horizontal)
        slider.setAccessibleName(label)
        slider.setRange(lo, hi)
        slider.setValue(values[key])
        value = widgets.label(f"{slider.value()}%", "Caption")

        def changed(new):
            value.setText(f"{new}%")
            self.save(key, new)

        slider.valueChanged.connect(changed)
        grid.addWidget(widgets.label(label), row, 0)
        grid.addWidget(slider, row, 1)
        grid.addWidget(value, row, 2)
        return slider

    def _on_overlay_theme_changed(self, key: str) -> None:
        button = self._theme_buttons_by_key.get(key)
        if button is not None and not button.isChecked():
            blocked_group = self.theme_buttons.blockSignals(True)
            blocked_btn = button.blockSignals(True)
            button.setChecked(True)
            button.blockSignals(blocked_btn)
            self.theme_buttons.blockSignals(blocked_group)
        self.refresh_preview()

    def save(self, key, value):
        if key == "overlay_theme" and hasattr(self.ctx, "set_overlay_theme"):
            self.ctx.set_overlay_theme(value)
            return
        self.ctx.settings.set(key, value)
        self.refresh_preview()
        self.ctx.sync_overlay_look()

    def refresh_preview(self):
        values = overlay_look.read(self.ctx.settings)
        theme = values["enemy_overlay_theme"]
        if theme == "global":
            theme = values["overlay_theme"]
        look = (overlay_look.themes().get(theme)
                or overlay_look.MATERIAL_THEMES.get(theme)
                or overlay_look.themes()[values["overlay_theme"]])
        self.preview.set_look(look, overlay_sizes.drawn(self.ctx.settings, "target"), values["overlay_see_through"])
