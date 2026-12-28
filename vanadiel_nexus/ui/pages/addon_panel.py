"""Render an addon's live, character-specific controls: one character at a time, in tabs and titled groups."""
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QAbstractButton, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMenu, QScrollArea, QSizePolicy,
    QTabBar, QVBoxLayout, QWidget,
)

from ...core import addon_panels
from .. import theme, widgets
from .base import Page


TONES = {
    "on": '@SUCCESS@', "off": '@MUTED@', "warn": '@WARNING@',
    "alert": '@DANGER@', "dim": '@FAINT@', "normal": '@TEXT@',
}
PLAIN_SWITCH_VALUES = {"", "[ON ]", "[OFF]", "[UP ]", "[---]", "ON", "OFF"}      # the switch itself says these
COLUMN_WIDTH = 340      # the least a column of settings needs
CARD_STYLE = "background: @SURFACE@; border: 1px solid @BORDER@; border-radius: 10px;"


def _label(text="", role="", wrap=False):
    label = widgets.label(text, role, wrap=wrap)
    label.setTextFormat(Qt.PlainText)
    return label


def _plain(value):
    """[Start] -> Start: an addon may draw a button's brackets as text."""
    return value[1:-1].strip() if value.startswith("[") and value.endswith("]") else value.strip()


def _columns(sizes, count):
    """Share groups out so the columns end near the same height: biggest first, each to the shortest column.
    Groups keep their order inside a column, and the first group stays top left."""
    columns, heights = [[] for _ in range(count)], [0] * count
    for at in sorted(range(len(sizes)), key=lambda i: -sizes[i]):
        column = heights.index(min(heights))
        columns[column].append(at)
        heights[column] += sizes[at]
    return sorted((sorted(column) for column in columns), key=lambda column: column[:1] or [len(sizes)])


def _clear(layout):
    """Take everything out of a layout, the layouts inside it included."""
    while layout.count():
        item = layout.takeAt(0)
        if item.layout() is not None:
            _clear(item.layout())
            item.layout().deleteLater()
        elif item.widget() is not None:
            item.widget().hide()
            item.widget().deleteLater()


class _Switch(QAbstractButton):
    def __init__(self):
        super().__init__()
        self.warn = False       # on, but not doing anything right now
        self.setCheckable(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)

    def sizeHint(self):
        return QSize(42, max(26, self.fontMetrics().height() + 4))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        y = (self.height() - 20) // 2
        lit = self.isChecked() and self.isEnabled()
        outline = theme.ACCENT if self.hasFocus() else theme.BORDER
        track = (theme.WARNING if self.warn else theme.ACCENT) if lit else theme.SURFACE_2
        dot = theme.BG if lit else theme.FAINT
        painter.setPen(QPen(QColor(outline)))
        painter.setBrush(QColor(track))
        painter.drawRoundedRect(1, y, 39, 20, 10, 10)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(dot))
        painter.drawEllipse(23 if self.isChecked() else 5, y + 4, 12, 12)


class _Star(QAbstractButton):
    """Click to keep a setting in Your favorites."""
    POINTS = ((0, -7), (2, -2.4), (7, -2.1), (3.2, 1.2), (4.4, 6), (0, 3.4), (-4.4, 6), (-3.2, 1.2), (-7, -2.1), (-2, -2.4))

    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setFixedSize(20, 26)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = QColor(theme.WARNING if self.isChecked() else theme.MUTED if self.underMouse() or self.hasFocus()
                       else theme.FAINT)
        painter.setPen(QPen(color, 1))
        painter.setBrush(color if self.isChecked() else Qt.NoBrush)
        painter.drawPolygon(QPolygonF([QPointF(10 + x, 13 + y) for x, y in self.POINTS]))


class _RowName(QLabel):
    """A setting's name. Clicking it works the row's own switch or button, like the label of a checkbox."""

    def __init__(self):
        super().__init__()
        self.setTextFormat(Qt.PlainText)
        self.setWordWrap(True)
        self.target = None

    def mousePressEvent(self, event):
        if self.target is None or event.button() != Qt.LeftButton:
            super().mousePressEvent(event)      # accepted here, the release comes back to this label

    def mouseReleaseEvent(self, event):
        if self.target is not None and event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.target.click()                 # does nothing while the control is disabled


def _row_shape(row):
    return (row.id, row.kind, bool(row.click), bool(row.minus), bool(row.plus), row.click == row.plus, bool(row.value),
            row.cell, row.choices)


class _Control(QWidget):
    """The part of a row you use: a switch, a button, - value +, or plain text."""

    def __init__(self, item, send):
        super().__init__()
        self.item = item
        self.value = _label()
        self.value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.controls = []
        self.switch = None
        self.main_button = None
        row = item.row
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        if row.kind == "switch" or (row.click and row.on is not None):
            self.switch = _Switch()
            self.switch.clicked.connect(lambda: self._switch_clicked(send))
            layout.addWidget(self.value)
            layout.addWidget(self.switch)
            self.controls.append(self.switch)
        elif row.minus or row.plus:
            if row.minus:
                layout.addWidget(self._button("−", "minus", send))
            if row.click and row.click != row.plus:
                self.main_button = self._button(row.value, "click", send)
                layout.addWidget(self.main_button)
                self.value.hide()
            else:
                layout.addWidget(self.value)
            if row.plus:
                layout.addWidget(self._button("+", "plus", send))
        elif row.click:
            self.main_button = self._button("", "click", send)
            layout.addWidget(self.main_button)
            self.value.hide()
        else:
            self.value.setWordWrap(True)
            layout.addWidget(self.value)

    def _button(self, text, action, send):
        button = widgets.button(text, on_click=lambda: send(self.item, action))
        button.setProperty("panelAction", action)
        button.setParent(self)
        self.controls.append(button)
        return button

    def _switch_clicked(self, send):
        self.switch.setChecked(self.item.row.on is True)     # the game answers; the switch doesn't guess
        send(self.item, "click")

    def refresh(self, item, live, enabled):
        self.item = item
        row = item.row
        value = row.value
        if self.switch is not None:
            value = "" if value in PLAIN_SWITCH_VALUES or row.choices else value      # its drop-down shows the choice
            self.value.setVisible(bool(value))
            self.switch.setChecked(row.on is True)
            self.switch.warn = row.tone == "warn"
            self.switch.setAccessibleName(row.label)
            self.switch.setToolTip("On, but not up right now" if row.on and row.tone == "warn" else "")
            self.switch.update()
        self.value.setText(value)
        if self.main_button:
            text = _plain(value) or row.label
            text = text[:1].upper() + text[1:]
            if row.role == "top" and value:
                text = f"{row.label}: {text}"       # a notice at the top has no name beside it
            self.main_button.setText(text.replace("&", "&&"))
            self.main_button.setAccessibleName(f"{row.label} {text}".strip() if value else text)
        tone = TONES[row.tone] if live else '@FAINT@'
        if self.switch is not None and live:
            tone = '@MUTED@'
        elif self.main_button is not None and live and row.tone in ("dim", "off"):
            tone = '@TEXT@'       # a grey button looks switched off
        for widget in (self.value, self.main_button):
            if widget is not None and widget.property("panelColor") != tone:
                widget.setProperty("panelColor", tone)
                theme.set_style(widget, f"color: {tone};" if widget is self.value else
                                f"QPushButton:enabled {{ color: {tone}; }}")
        for control in self.controls:
            control.setEnabled(enabled and (control is not self.switch or bool(row.click)))
            action = control.property("panelAction")
            if action in ("minus", "plus"):
                control.setAccessibleName(f"{'Decrease' if action == 'minus' else 'Increase'} {row.label}")


class _PanelRow(QWidget):
    """Star, name and control on one line."""

    def __init__(self, item, page):
        super().__init__()
        self.page = page
        self.item = item
        self.control = _Control(item, page.send)
        self.switch = self.control.switch
        self.main_button = self.control.main_button
        self.label = _RowName()
        self.choice = None
        if item.row.choices:
            self.choice = widgets.button("", on_click=self._open_choices)
        self.label.target = self.choice or self.switch or self.main_button
        self.star = _Star()
        self.star.clicked.connect(lambda checked: page.set_favorite(self.item.row, checked))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(8)
        layout.addWidget(self.star)
        keep = self.star.sizePolicy()
        keep.setRetainSizeWhenHidden(True)      # names stay in line
        self.star.setSizePolicy(keep)
        # A button that is its own name (no value beside it) needs no second name in front of it.
        self.named = bool(item.row.value) or self.main_button is None
        if self.choice is not None:             # name, its drop-down, then the switch on the right
            self.label.setWordWrap(False)
            layout.addWidget(self.label)
            layout.addWidget(self.choice)
            layout.addStretch(1)
            layout.addWidget(self.control)
        elif self.named:
            layout.addWidget(self.label, 1)
            layout.addWidget(self.control)
        else:
            layout.addWidget(self.control)
            layout.addStretch(1)
            self.label.setParent(self)      # shown without a parent, it would flash up as its own window
            self.label.hide()

    def _open_choices(self):
        menu = QMenu(self)
        menu.setAttribute(Qt.WA_DeleteOnClose)
        for name, _command in self.item.row.choices:
            action = menu.addAction(name.replace("&", "&&"), lambda n=name: self.page.send(self.item, f"choice:{n}"))
            action.setCheckable(True)
            action.setChecked(name == self.item.row.value)
        menu.popup(self.choice.mapToGlobal(self.choice.rect().bottomLeft()))

    def refresh(self, item, live, enabled):
        self.item = item
        row = item.row
        self.control.refresh(item, live, enabled)
        if self.choice is not None:
            self.choice.setText(f"{row.value or 'Choose'}  ▾".replace("&", "&&"))
            self.choice.setAccessibleName(f"{row.label}: {row.value}, choose another")
            self.choice.setEnabled(enabled)
        self.label.setText(row.label)
        usable = self.label.target is not None and self.label.target.isEnabled()
        self.label.setCursor(Qt.PointingHandCursor if usable else Qt.ArrowCursor)
        plain = row.kind in ("line", "title", "section") and not row.value
        color = '@FAINT@' if not live else TONES[row.tone] if plain else '@MUTED@' if row.on is False else '@TEXT@'
        if self.label.property("panelColor") != color:
            self.label.setProperty("panelColor", color)
            theme.set_style(self.label, f"color: {color};")
        key = addon_panels.favorite_key(row)
        self.star.setVisible(bool(key))
        starred = key in self.page.favorites
        self.star.setChecked(starred)
        self.star.setAccessibleName(f"{row.label}: favorite")
        self.star.setToolTip("Remove from your favorites" if starred else "Add to your favorites")


class _GroupCard(QFrame):
    """One titled block: a table when its rows say so, then its settings."""

    def __init__(self, group, page, title=None):
        super().__init__()
        self.setObjectName("AddonPanelCard")
        theme.set_style(self, f"#AddonPanelCard {{ {CARD_STYLE} }}")
        self.bound = []         # (item key, widget) for everything that shows live data
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(4)
        heading = QHBoxLayout()
        heading.setSpacing(8)
        self.title = _label(title or group.title, "SectionTitle", wrap=True)
        heading.addWidget(self.title, 1)
        self.count = _label("", "Caption")
        heading.addWidget(self.count)
        for item in group.head:
            heading.addWidget(self._bind(item, _Control(item, page.send)))
        layout.addLayout(heading)
        cells = [item for item in group.items if item.row.cell]
        if cells:
            layout.addLayout(self._table(cells, page))
        for item in group.items:
            if not item.row.cell:
                layout.addWidget(self._bind(item, _PanelRow(item, page)))
        self.items = () if cells else group.items

    def _bind(self, item, widget):
        self.bound.append(((item.section_id, item.row.id), widget))
        return widget

    def _table(self, cells, page):
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)
        lines = list(dict.fromkeys(item.row.cell[0] for item in cells))
        columns = list(dict.fromkeys(item.row.cell[1] for item in cells))
        for at, text in enumerate(columns, 1):
            grid.addWidget(_label(text, "Caption"), 0, at)
            grid.setColumnStretch(at, 1)
        grid.setColumnStretch(0, 1)
        for at, text in enumerate(lines, 1):
            grid.addWidget(_label(text), at, 0)
        for item in cells:
            line, column = item.row.cell
            control = _Control(item, page.send)
            control.value.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)      # a long value wraps under its heading
            grid.addWidget(self._bind(item, control), lines.index(line) + 1, columns.index(column) + 1,
                           alignment=Qt.AlignLeft | Qt.AlignVCenter)
        return grid

    def refresh(self, items, live, enabled):
        for key, widget in self.bound:
            widget.refresh(items[key], live, enabled)
        switches = [items[(i.section_id, i.row.id)].row for i in self.items
                    if items[(i.section_id, i.row.id)].row.kind == "switch"]
        self.count.setText(f"{sum(row.on is True for row in switches)} of {len(switches)} on" if len(switches) > 1 else "")


def _group_shape(group):
    return (group.tab, group.title, tuple((i.section_id, _row_shape(i.row)) for i in group.head),
            tuple((i.section_id, _row_shape(i.row)) for i in group.items))


class AddonPanelPage(Page):
    def __init__(self, ctx, addon_key):
        super().__init__(ctx)
        self.key = f"addon-panel:{addon_key}"
        self.panels = ()
        self.panel = None
        self.layout_data = None
        saved = (self.ctx.settings.get("addon_panel_view") or {}).get(self.key, {})
        self.saved_character = saved.get("character", "")
        self.picked = ""                        # clicked since the page opened
        self.tab = saved.get("tab", "")
        self.favorites = set(saved.get("favorites", []))
        self.show_offline = saved.get("show_offline", False)
        self.chips = {}
        self.cards = []
        self.shape = None
        self.columns = 0
        self.place = None
        self.shared = []

        self.chip_box = QWidget()
        self.chip_row = widgets.FlowLayout(self.chip_box, spacing=8)
        self.offline_button = widgets.button("", "ghost", self._toggle_offline)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Find a setting…")
        self.search.setAccessibleName("Find a setting")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(230)
        self.search.textChanged.connect(lambda _text: self._show())
        top = QHBoxLayout()
        top.setSpacing(12)
        top.addWidget(self.chip_box, 1)
        top.addWidget(self.search, alignment=Qt.AlignTop)
        self.layout_.addLayout(top)

        self.hero = QFrame()
        self.hero.setObjectName("AddonPanelHero")
        hero = self.hero_grid = QGridLayout(self.hero)
        hero.setContentsMargins(16, 10, 16, 10)
        hero.setSpacing(12)
        hero.setColumnStretch(1, 1)
        self.hero_main = QHBoxLayout()
        hero.addLayout(self.hero_main, 0, 0)
        words = QVBoxLayout()
        words.setSpacing(0)
        self.hero_title = _label("", "SectionTitle")
        self.hero_detail = _label("", "Caption", wrap=True)
        words.addWidget(self.hero_title)
        words.addWidget(self.hero_detail)
        hero.addLayout(words, 0, 1, alignment=Qt.AlignVCenter)
        self.hero_side = QWidget()
        self.hero_buttons = widgets.FlowLayout(self.hero_side, spacing=8)
        self.hero_below = None
        self.hero_controls = []
        self.layout_.addWidget(self.hero)

        self.tabs = QTabBar()
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.currentChanged.connect(self._tab_changed)
        self.tabs.tabBarClicked.connect(self._tab_clicked)
        self.legend = _label("", "Caption")
        self.layout_.addLayout(widgets.hbox(self.tabs, None, self.legend))

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        theme.set_style(self.scroll, "QScrollArea, #AddonPanelCanvas { background: @BG@; }")
        canvas = QWidget()
        canvas.setObjectName("AddonPanelCanvas")
        self.body = QVBoxLayout(canvas)
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(12)
        self.scroll.setWidget(canvas)
        self.layout_.addWidget(self.scroll, 1)

    # ---- data in, clicks out

    def set_panels(self, panels):
        self.title = panels[0].title
        self.icon = next((panel.icon for panel in panels if panel.icon), "")
        self.panels = panels
        self._show()

    def send(self, item, action):
        reason = addon_panels.send_action(self.ctx.bridge, self.panel, item.section_id, item.row, action,
                                          log_dir=Path(self.ctx.data_dir))
        if reason:
            self.status(reason)

    def _connected(self, panel):
        return panel.is_live() and addon_panels.character_session(self.ctx.bridge, panel.character) is not None

    # ---- what the player picked

    def _save(self):
        views = {**(self.ctx.settings.get("addon_panel_view") or {}), self.key: {
            "character": self.saved_character, "tab": self.tab, "favorites": sorted(self.favorites),
            "show_offline": self.show_offline,
        }}
        self.ctx.settings.set("addon_panel_view", views)

    def pick(self, character):
        self.picked = self.saved_character = character
        self._save()
        self._show()

    def set_favorite(self, row, on):
        (self.favorites.add if on else self.favorites.discard)(addon_panels.favorite_key(row))
        self._save()
        self._show()

    def _toggle_offline(self):
        self.show_offline = not self.show_offline
        self._save()
        self._show()

    def _tab_changed(self, index):
        if index >= 0 and self.tabs.tabText(index) != self.tab:
            self.tab = self.tabs.tabText(index)
            self._save()
            self._show()
            self.scroll.verticalScrollBar().setValue(0)

    def _tab_clicked(self, index):
        if index >= 0:
            self.search.clear()         # the results cover every tab, so a tab means "back to this one"

    # ---- drawing

    def _current(self, online):
        by_name = {panel.character: panel for panel in self.panels}
        if self.picked in by_name:
            return by_name[self.picked]
        first = next((panel for panel in self.panels if panel.character.casefold() in online), None)
        saved = by_name.get(self.saved_character)
        if saved is not None and (first is None or saved.character.casefold() in online):
            return saved
        return first or self.panels[0]

    def _show(self):
        """Bring the page up to date. Widgets are rebuilt only when the rows themselves change."""
        if not self.panels:
            return
        online = {session["character"].casefold() for session in self.ctx.bridge.sessions()}
        self.panel = self._current(online)
        layout = self.layout_data = addon_panels.layout(self.panel)
        self._show_chips(online)

        names = layout.tabs
        if tuple(self.tabs.tabText(i) for i in range(self.tabs.count())) != names:
            self.tabs.blockSignals(True)
            while self.tabs.count():
                self.tabs.removeTab(0)
            for name in names:
                self.tabs.addTab(name)
            self.tabs.setCurrentIndex(names.index(self.tab) if self.tab in names else 0)
            self.tabs.blockSignals(False)
        self.tabs.setVisible(len(names) > 1)
        tab = self.tabs.tabText(self.tabs.currentIndex()) if names else ""

        query = self.search.text().strip().casefold()
        groups = self._found(layout, query) if query else [group for group in layout.groups if group.tab == tab]
        favorites = [] if query else self._favorites(layout)      # on every tab
        items = {(i.section_id, i.row.id): i for group in layout.groups for i in group.head + group.items}
        for item in (layout.main, *layout.beside, *layout.top):
            if item is not None:
                items[(item.section_id, item.row.id)] = item

        columns = max(1, min(3, (self.width() - 48) // COLUMN_WIDTH))
        starred = bool(favorites) or (not query and bool(names) and tab == names[0])     # the first tab also says how
        hero = tuple((i.section_id, _row_shape(i.row)) for i in (layout.main, *layout.top, *layout.beside) if i)
        shape = (self.panel.character, columns, query, starred, hero, tuple(map(_group_shape, groups)),
                 tuple((i.section_id, _row_shape(i.row)) for i in favorites))
        if shape != self.shape:
            self._build(layout, groups, favorites, starred, columns, query)
            self.shape = shape
            self.columns = columns
        live, enabled = self.panel.is_live(), self._connected(self.panel)
        for card in self.cards:
            card.refresh(items, live, enabled)
        for key, control in self.hero_controls:
            control.refresh(items[key], live, enabled)
        self._show_hero(layout, live, enabled)
        self.hero_side.setVisible(bool(layout.beside or layout.top))
        self._place_hero_buttons()
        amber = any(i.row.kind == "switch" and i.row.on and i.row.tone == "warn" for g in groups for i in g.items)
        self.legend.setText("Amber = on, but not up right now" if amber else "")

    def _found(self, layout, query):
        found = []
        for group in layout.groups:
            if query in group.title.casefold() or any(i.row.cell and query in " ".join((i.row.label, *i.row.cell)).casefold()
                                                      for i in group.items):
                found.append(group)
                continue
            items = tuple(i for i in group.items if query in f"{i.row.label} {i.row.value}".casefold())
            if items:
                found.append(addon_panels.PanelGroup(group.tab, group.title, items))
        return found

    def _favorites(self, layout):
        return [item for group in layout.groups for item in group.items
                if not item.row.cell and addon_panels.favorite_key(item.row) in self.favorites]

    def _build(self, layout, groups, favorites, starred, columns, query):
        _clear(self.body)
        _clear(self.hero_main)
        _clear(self.hero_buttons)
        self.hero_controls = []
        for item in (layout.main, *layout.top, *layout.beside):
            if item is None:
                continue
            control = _Control(item, self.send)
            if item is not layout.main and not item.row.click:
                control = _PanelRow(item, self)     # a notice with nothing to click: show its words
            (self.hero_main if item is layout.main else self.hero_buttons).addWidget(control)
            self.hero_controls.append(((item.section_id, item.row.id), control))
        self.cards = []

        def card(group, title=None):
            widget = _GroupCard(group, self, title)
            self.cards.append(widget)
            return widget

        if starred:
            self.body.addWidget(self._favorites_card(favorites, columns))
        if query and not groups:
            self.body.addWidget(_label("No setting matches that.", "Caption"))
        # Tables take the full width; the other groups share the columns.
        rest = []
        for group in groups:
            title = f"{group.tab} · {group.title}" if query and group.tab else None
            if any(item.row.cell for item in group.items):
                self.body.addWidget(card(group, title))
            else:
                rest.append((group, title))
        columns = min(columns, max(1, len(rest)))
        across = QHBoxLayout()
        across.setSpacing(12)
        # A group that folds open or shut stays where it is: the columns are shared out once for the same set of groups.
        place = (self.panel.character, self.panel.job, columns, query, tuple((g.tab, g.title) for g, _title in rest))
        if place != self.place:
            self.place = place
            self.shared = _columns([len(group.items) + 2 for group, _title in rest], columns)
        for column in self.shared:
            stack = QVBoxLayout()
            stack.setSpacing(12)
            stack.setAlignment(Qt.AlignTop)
            for at in column:
                stack.addWidget(card(*rest[at]))
            across.addLayout(stack, 1)
        self.body.addLayout(across)
        self.body.addStretch(1)

    def _favorites_card(self, favorites, columns):
        box = QFrame()
        box.setObjectName("AddonPanelFavorites")
        theme.set_style(box, "#AddonPanelFavorites { background: @SURFACE@; border: 1px solid @WARNING:0.45@;"
                             " border-radius: 10px; }")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(4)
        title = _label("Your favorites", "SectionTitle")
        theme.set_style(title, "color: @WARNING@;")
        layout.addLayout(widgets.hbox(title, _label("Click the star on any setting to add it here.", "Caption"), None))
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(0)
        for column in range(columns):
            grid.setColumnStretch(column, 1)
        bound = []
        for at, item in enumerate(favorites):
            row = _PanelRow(item, self)
            grid.addWidget(row, at // columns, at % columns)
            bound.append(((item.section_id, item.row.id), row))
        layout.addLayout(grid)

        def refresh(items, live, enabled):
            for key, row in bound:
                row.refresh(items[key], live, enabled)

        box.refresh = refresh
        self.cards.append(box)
        return box

    def _show_hero(self, layout, live, enabled):
        main = layout.main.row if layout.main else None
        if not live:
            detail = "This addon isn't running for this character."
        elif not enabled:
            detail = "Connect this character's game to use these controls."
        elif main is None:
            detail = ""
        elif main.on:
            detail = _plain(main.value) if main.value not in PLAIN_SWITCH_VALUES else ""
        else:
            detail = "Nothing runs on its own until you turn this on."
        if main is not None:
            paused = not main.on
            self.hero_title.setText(f"{main.label} is {'paused' if paused else 'on'}")
            for key, control in self.hero_controls:
                if key == (layout.main.section_id, main.id):
                    control.value.hide()
        self.hero_title.setVisible(main is not None)
        self.hero_detail.setText(detail)
        self.hero_detail.setVisible(bool(detail))
        self.hero.setVisible(bool(detail or main or self.hero_controls))
        edge = '@BORDER@' if not live or main is None else '@SUCCESS@' if main.on else '@DANGER@'
        if self.hero.property("panelColor") != edge:
            self.hero.setProperty("panelColor", edge)
            theme.set_style(self.hero, f"#AddonPanelHero {{ {CARD_STYLE} border-left: 4px solid {edge}; }}")

    def _place_hero_buttons(self):
        """Beside the switch when they fit there on one line; otherwise underneath, where they may wrap."""
        # Measured from the buttons themselves: the layout leaves out ones that haven't been drawn yet.
        buttons = [control.sizeHint().width() for _key, control in self.hero_controls if control.parent() is self.hero_side]
        needed = sum(buttons) + 8 * max(0, len(buttons) - 1)
        below = self.width() < needed + 440
        self.hero_side.setMinimumWidth(0 if below else needed)
        if below != self.hero_below:
            self.hero_below = below
            self.hero_grid.removeWidget(self.hero_side)
            if below:
                self.hero_grid.addWidget(self.hero_side, 1, 0, 1, 3)
            else:
                self.hero_grid.addWidget(self.hero_side, 0, 2, alignment=Qt.AlignVCenter)

    def _show_chips(self, online):
        shown = [p for p in self.panels if self.show_offline or p is self.panel or p.character.casefold() in online]
        names = [panel.character for panel in shown]
        if list(self.chips) != names:
            self._empty_chips()
            self.chips = {}
            for name in names:
                chip = widgets.pill("", clickable=True)
                chip.setCheckable(True)
                chip.setFixedHeight(32)
                chip.clicked.connect(lambda _checked=False, n=name: self.pick(n))
                theme.set_style(chip, "QPushButton { background: @SURFACE@; color: @TEXT@; border: 1px solid @BORDER@;"
                                      " border-radius: 16px; padding: 0 14px; }"
                                      "QPushButton:checked { color: @ACCENT@; border-color: @ACCENT@; }")
                self.chip_row.addWidget(chip)
                self.chips[name] = chip
            self.chip_row.addWidget(self.offline_button)
        for panel in shown:
            chip = self.chips[panel.character]
            main = addon_panels.layout(panel).main
            connected = self._connected(panel)
            leads = connected and panel.leader      # an offline character's file may be out of date
            if not connected:
                color, word = theme.FAINT, "offline"
            elif main is None or main.row.on:
                color, word = theme.SUCCESS, "online" if main is None else "running"
            else:
                color, word = theme.DANGER, "paused"
            chip.setText(" ".join(filter(None, ("★" if leads else "", panel.character, panel.job and f"· {panel.job}"))))
            chip.setChecked(panel is self.panel)
            word += ", leader" if leads else ""
            chip.setAccessibleName(f"{panel.character}, {word}")
            chip.setToolTip(word.capitalize())
            if chip.property("dot") != color:
                chip.setProperty("dot", color)
                chip.setIcon(self._dot(color))
        hidden = len(self.panels) - len(shown)
        self.offline_button.setText(f"+{hidden} offline" if hidden else "Hide offline")
        self.offline_button.setVisible(bool(hidden) or (self.show_offline and any(
            p.character.casefold() not in online and p is not self.panel for p in self.panels)))

    def _empty_chips(self):
        while self.chip_row.count():
            widget = self.chip_row.takeAt(0).widget()
            if widget is not self.offline_button:
                widget.hide()
                widget.deleteLater()

    @staticmethod
    def _dot(color):
        pixmap = QPixmap(10, 10)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(color))
        painter.drawEllipse(QRectF(1, 1, 8, 8))
        painter.end()
        return QIcon(pixmap)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_hero_buttons()
        if self.columns and max(1, min(3, (self.width() - 48) // COLUMN_WIDTH)) != self.columns:
            self._show()
