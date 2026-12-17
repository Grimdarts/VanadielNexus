"""Render an addon's live, character-specific controls."""
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from ...core import addon_panels
from .. import theme, widgets
from .base import Page


TONES = {
    "on": theme.SUCCESS, "off": theme.MUTED, "warn": theme.WARNING,
    "alert": theme.DANGER, "dim": theme.FAINT, "normal": theme.TEXT,
}


def _label(text="", role="", wrap=False):
    label = widgets.label(text, role, wrap=wrap)
    label.setTextFormat(Qt.PlainText)
    return label


class _Switch(QAbstractButton):
    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def sizeHint(self):
        return QSize(42, max(26, self.fontMetrics().height() + 4))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        y = (self.height() - 20) // 2
        outline = theme.ACCENT if self.hasFocus() else theme.BORDER
        track = theme.ACCENT if self.isChecked() and self.isEnabled() else theme.SURFACE_2
        dot = theme.BG if self.isChecked() and self.isEnabled() else theme.FAINT
        painter.setPen(QPen(QColor(outline)))
        painter.setBrush(QColor(track))
        painter.drawRoundedRect(1, y, 39, 20, 10, 10)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(dot))
        painter.drawEllipse(23 if self.isChecked() else 5, y + 4, 12, 12)


def _row_shape(row):
    return (row.id, row.kind, bool(row.click), bool(row.minus), bool(row.plus), row.click == row.plus)


class _PanelRow(QWidget):
    def __init__(self, row, send):
        super().__init__()
        self.row = row
        self.label = _label(wrap=True)
        self.value = _label(wrap=True)
        self.value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.controls = []
        self.switch = None
        self.main_button = None
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(8)
        layout.addWidget(self.label, 3)
        if row.kind == "switch":
            self.switch = _Switch()
            self.switch.clicked.connect(lambda: self._switch_clicked(send))
            layout.addWidget(self.value, 2)
            layout.addWidget(self.switch)
            self.controls.append(self.switch)
        elif row.kind == "number":
            if row.minus:
                layout.addWidget(self._button("−", "minus", send))
            if row.click and row.click != row.plus:
                self.main_button = self._button(row.value, "click", send)
                layout.addWidget(self.main_button)
            else:
                layout.addWidget(self.value)
            if row.plus:
                layout.addWidget(self._button("+", "plus", send))
        elif row.click:
            self.main_button = self._button("", "click", send)
            layout.addWidget(self.main_button)
        else:
            layout.addWidget(self.value, 2)

    def _button(self, text, action, send):
        button = widgets.button(text, on_click=lambda: send(self.row, action))
        button.setProperty("panelAction", action)
        self.controls.append(button)
        return button

    def _switch_clicked(self, send):
        self.switch.setChecked(self.row.on is True)
        send(self.row, "click")

    def refresh(self, row, live, enabled):
        self.row = row
        self.label.setText(row.label)
        if row.kind in ("section", "title"):
            self.label.setObjectName("SectionTitle")
        self.value.setText(row.value)
        if row.kind == "switch":
            if row.value in ("[ON ]", "[OFF]", "[UP ]", "[---]") or not row.value:
                self.value.setText("On" if row.on else "Off")
            self.switch.setChecked(row.on is True)
            self.switch.setAccessibleName(row.label)
        if self.main_button:
            label = row.value.strip("[] ").strip() or row.label
            # Very long descriptions belong in the wrapping text column.
            if label and self.main_button.fontMetrics().horizontalAdvance(label) > 176:
                self.label.setText(f"{row.label} · {row.value}" if row.value else row.label)
                label = "Run"
            self.label.setVisible(bool(row.value) or label == "Run")
            self.main_button.setText(label.replace("&", "&&"))
            self.main_button.setAccessibleName(f"{row.label} {label}".strip())
        color = TONES[row.tone] if live else theme.FAINT
        for label in (self.label, self.value, self.main_button):
            if label is not None and label.property("panelColor") != color:
                label.setProperty("panelColor", color)
                label.setStyleSheet(f"color: {color};" if label is not self.main_button else
                                    f"QPushButton:enabled {{ color: {color}; }}")
        for control in self.controls:
            control.setEnabled(enabled and (control is not self.switch or bool(row.click)))
            action = control.property("panelAction")
            if action in ("minus", "plus"):
                control.setAccessibleName(f"{'Decrease' if action == 'minus' else 'Increase'} {row.label}")


class _CharacterCard(QFrame):
    def __init__(self, page):
        super().__init__(page.grid.parentWidget())
        self.page = page
        self.setObjectName("AddonPanelCard")
        self.setStyleSheet(f"#AddonPanelCard {{ background: {theme.SURFACE};"
                           f" border: 1px solid {theme.BORDER}; border-radius: 10px; }}")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)
        self.name = _label("", "SectionTitle", wrap=True)
        self.status = widgets.pill("")
        self.status.setStyleSheet(f'QLabel[pill="true"][tone="success"] {{ color: {theme.SUCCESS};'
                                  f' border-color: {theme.SUCCESS}; }}')
        self.detail = _label("", "Caption", wrap=True)
        heading = QHBoxLayout()
        heading.addWidget(self.name, 1)
        heading.addWidget(self.status, alignment=Qt.AlignTop)
        self.pin = QCheckBox("Pin")
        self.pin.clicked.connect(lambda checked: page.pin_character(self.panel.character, checked))
        heading.addWidget(self.pin, alignment=Qt.AlignTop)
        layout.addLayout(heading)
        layout.addWidget(self.detail)
        self.contents = QWidget()
        self.rows = QVBoxLayout(self.contents)
        self.rows.setContentsMargins(0, 4, 0, 0)
        self.rows.setSpacing(4)
        layout.addWidget(self.contents)
        self.shape = None
        self.sections = []

    def refresh(self, panel):
        self.panel = panel
        self.name.setText(panel.character)
        self.pin.setAccessibleName(f"Pin {panel.character}")
        self.pin.setChecked(panel.character.casefold() in self.page.pins)
        live = panel.is_live()
        connected = live and addon_panels.character_session(self.page.ctx.bridge, panel.character) is not None
        self.status.setText("Live" if live else "Offline")
        tone = "success" if live else ""
        if self.status.property("tone") != tone:
            widgets.set_tone(self.status, tone)
        detail = panel.job
        if not live:
            detail = f"{detail} · Addon is offline" if detail else "Addon is offline"
        elif not connected:
            detail = f"{detail} · Game connection needed" if detail else "Game connection needed"
        self.detail.setText(detail)
        self.detail.setVisible(bool(detail))
        shape = tuple((s.id, tuple(_row_shape(r) for r in s.rows)) for s in panel.sections)
        if self.shape != shape:
            self._build_rows(panel)
            self.shape = shape
        for section, (title, rows) in zip(panel.sections, self.sections):
            title.setText(section.title)
            title.setVisible(bool(section.title))
            for data, widget in zip(section.rows, rows):
                widget.refresh(data, live, connected)

    def _build_rows(self, panel):
        while self.rows.count():
            widget = self.rows.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self.sections = []
        for section in panel.sections:
            title = _label("", "SectionTitle", wrap=True)
            title.setContentsMargins(0, 8, 0, 2)
            self.rows.addWidget(title)
            rows = []
            for data in section.rows:
                widget = _PanelRow(data, lambda row, action, sid=section.id: self._send(sid, row, action))
                self.rows.addWidget(widget)
                rows.append(widget)
            self.sections.append((title, rows))

    def _send(self, section_id, row, action):
        ctx = self.page.ctx
        reason = addon_panels.send_action(ctx.bridge, self.panel, section_id, row, action,
                                          log_dir=Path(ctx.data_dir))
        if reason:
            self.page.status(reason)


class AddonPanelPage(Page):
    def __init__(self, ctx, addon_key):
        super().__init__(ctx)
        self.key = f"addon-panel:{addon_key}"
        self.cards = {}
        self.order = ()
        self.columns = 0
        self.panels = ()
        self.expanded = False
        saved = self._character_filters().get(self.key, {})
        self.pins = set(saved.get("pins", []))
        self.show_all = _Switch()
        self.show_all.setAccessibleName("Show all characters")
        self.show_all.setChecked(saved.get("show_all", False))
        self.show_all.clicked.connect(self._show_all_changed)
        self.layout_.addLayout(widgets.hbox(None, _label("Show all"), self.show_all))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(f"QScrollArea, #AddonPanelCanvas {{ background: {theme.BG}; }}")
        canvas = QWidget()
        canvas.setObjectName("AddonPanelCanvas")
        self.grid = QGridLayout(canvas)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(16)
        self.grid.setAlignment(Qt.AlignTop)
        scroll.setWidget(canvas)
        self.layout_.addWidget(scroll, 1)
        self.hidden_row = widgets.button("", "ghost", self._toggle_hidden)
        self.hidden_row.hide()
        self.layout_.addWidget(self.hidden_row)

    def set_panels(self, panels):
        self.title = panels[0].title
        self.icon = next((panel.icon for panel in panels if panel.icon), "")
        self.panels = panels
        paths = {panel.path for panel in panels}
        for path in self.cards.keys() - paths:
            card = self.cards.pop(path)
            self.grid.removeWidget(card)
            card.hide()
            card.deleteLater()
        for panel in panels:
            if panel.path not in self.cards:
                self.cards[panel.path] = _CharacterCard(self)
            self.cards[panel.path].refresh(panel)
        self._apply_filter()

    def _character_filters(self):
        return self.ctx.settings.get("addon_character_filters") or {}

    def _save_filter(self):
        settings = {**self._character_filters(), self.key: {
            "show_all": self.show_all.isChecked(), "pins": sorted(self.pins),
        }}
        self.ctx.settings.set("addon_character_filters", settings)

    def _show_all_changed(self, _checked):
        self.expanded = False
        self._save_filter()
        self._apply_filter()

    def _toggle_hidden(self):
        self.expanded = not self.expanded
        self._apply_filter()

    def pin_character(self, character, checked):
        name = character.casefold()
        if checked:
            self.pins.add(name)
        else:
            self.pins.discard(name)
        self._save_filter()
        self._apply_filter()

    def _apply_filter(self):
        online = {session["character"].casefold() for session in self.ctx.bridge.sessions()}
        shown_names = online | self.pins
        ordered = sorted(self.panels, key=lambda panel: panel.character.casefold() not in self.pins)
        if self.show_all.isChecked():
            order = tuple(panel.path for panel in ordered)
            hidden = 0
        else:
            primary = [panel.path for panel in ordered if panel.character.casefold() in shown_names]
            visible = set(primary)
            rest = [panel.path for panel in ordered if panel.path not in visible]
            order = tuple(primary + (rest if self.expanded else []))
            hidden = len(rest)
        self.hidden_row.setText("Hide offline characters" if self.expanded else f"+{hidden} hidden")
        self.hidden_row.setVisible(bool(hidden))
        if self.order != order:
            for path, card in self.cards.items():
                if path not in order:
                    self.grid.removeWidget(card)
                    card.hide()
            self.order = order
            self._position_cards()

    def _position_cards(self):
        self.columns = 2 if self.width() >= 720 and len(self.order) > 1 else 1
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, int(self.columns == 2))
        for index, path in enumerate(self.order):
            self.grid.addWidget(self.cards[path], index // self.columns, index % self.columns,
                                alignment=Qt.AlignTop)
            self.cards[path].show()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        columns = 2 if self.width() >= 720 and len(self.order) > 1 else 1
        if columns != self.columns:
            self._position_cards()
