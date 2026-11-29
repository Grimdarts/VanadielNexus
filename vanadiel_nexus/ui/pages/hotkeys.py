"""Hotkeys page (LC-47 redesign, slice H3; docs/HOTKEYS-REDESIGN-PLAN.md).

    ┌ Job ▾  Keyboard ▾ ───────────────────────────────────────────────┐
    │ [All][Gear & modes][Items & rings][Spells…][Overlay…]  Already set by: [Game][Windower & addons][Job files]
    │ Search…                                                            │
    │ ┌ action rows: plain name + description │ keys / "Set a key" ┐    │
    │ ═════════════════════ (drag) ═════════════════════════════════     │
    │ Showing: Ctrl + key  [Ctrl][Alt][Shift][Win]   legend              │
    │ virtual keyboard                                                   │
    │ N changes not applied yet                       [Revert] [Apply]   │
    └────────────────────────────────────────────────────────────────────┘

Action tabs edit the Nexus profile's Hotkeys.lua (`core/hotkey_profile.py`). Edits are staged; Apply saves through
the framework writer and sends Apply Now so the keys work in game straight away. "Already set by" tabs show the
scanner's binds from the game, Windower, addons and job files (read-only for the game; job-file binds keep today's
"Change key…" / "Turn off bind").
"""
import os

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QFrame, QHBoxLayout, QInputDialog, QLineEdit, QMenu, QMessageBox, QPushButton,
    QScrollArea, QSplitter, QStackedWidget, QVBoxLayout, QWidget,
)

from ...core import controls_edit, framework_read, hotkey_profile as hp, hotkeys, keyboard_layouts as kl
from ...core.framework_edit import Refusal
from ...core.framework_writer import WriteFailed, WriterRefused
from .. import theme, widgets
from ..virtual_keyboard import VirtualKeyboard, key_event_parts
from ..widgets import Column, DataTable
from .base import Page

ACTION_TABS = ('All',) + hp.CATEGORIES
SOURCE_TABS = (('Game', ('ffxi base game',)),
               ('Windower & addons', ('windower',)),
               ('Job files', ('gearswap',)))
LAYER_MODS = ('ctrl', 'alt', 'shift', 'win')
_SETTING_KEYBOARD = 'hotkeys_keyboard'


class _ScanSignals(QObject):
    done = Signal(list)


class _Scan(QRunnable):
    """Scanning hundreds of GearSwap files takes a moment: keep the window responsive."""

    def __init__(self, windower_dir):
        super().__init__()
        self.windower_dir = windower_dir
        self.signals = _ScanSignals()

    def run(self):
        self.signals.done.emit(hotkeys.scan_all_hotkeys_and_conflicts(self.windower_dir))


def _status(e) -> str:
    if e.get("conflict"):
        return f"Conflict ({e.get('conflict_count', 2)})"
    return "Not loaded" if e.get("inactive") else "OK"


def _tone(e):
    if e.get("conflict"):
        return theme.WARNING
    return theme.FAINT if e.get("inactive") else theme.SUCCESS


class CaptureButton(QPushButton):
    """'Set a key' button: while armed it takes the next real key press (Esc alone cancels)."""

    captured = Signal(object, object)      # (modifiers frozenset, key name or None)
    held = Signal(object)                   # modifiers currently held
    cancelled = Signal()

    def __init__(self, text: str):
        super().__init__(text)
        self.armed = False
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)

    def arm(self, on: bool) -> None:
        self.armed = on
        if on:
            self.setFocus(Qt.OtherFocusReason)

    def event(self, ev):
        # Tab / Backtab normally move focus; while armed they are keys like any other.
        if self.armed and ev.type() == ev.Type.KeyPress:
            self.keyPressEvent(ev)
            return True
        return super().event(ev)

    def keyPressEvent(self, ev):
        if not self.armed:
            return super().keyPressEvent(ev)
        mods, name = key_event_parts(ev)
        if name is None:
            self.held.emit(mods)
        elif name == 'escape' and not mods:
            self.cancelled.emit()
        else:
            self.captured.emit(mods, name)
        ev.accept()

    def keyReleaseEvent(self, ev):
        if self.armed:
            self.held.emit(key_event_parts(ev)[0] - {self._released(ev)})
            ev.accept()
            return
        super().keyReleaseEvent(ev)

    @staticmethod
    def _released(ev):
        return {Qt.Key_Control: 'ctrl', Qt.Key_Alt: 'alt', Qt.Key_Shift: 'shift', Qt.Key_Meta: 'win'}.get(ev.key())

    def focusOutEvent(self, ev):
        super().focusOutEvent(ev)
        if self.armed:
            self.cancelled.emit()


class ActionRow(QFrame):
    """One action: plain wording on the left; its keys (or 'Set a key') on the right."""

    def __init__(self, page, action: hp.HotkeyAction, *, available: bool, editable: bool):
        super().__init__()
        self.setObjectName("Panel")
        self.page, self.action = page, action
        self.available, self.editable = available, editable
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 8, 14, 8)
        row.setSpacing(10)
        left = QVBoxLayout()
        left.setSpacing(1)
        self.name = widgets.label(action.name)
        self.desc = widgets.label(action.description, "Caption", wrap=True)
        left.addWidget(self.name)
        left.addWidget(self.desc)
        self.note = widgets.label("", "Caption", wrap=True)
        self.note.hide()
        left.addWidget(self.note)
        row.addLayout(left, 3)
        self.keys_box = QHBoxLayout()
        self.keys_box.setSpacing(6)
        self.keys_box.addStretch(1)
        row.addLayout(self.keys_box, 2)
        self.chords = []
        self.set_btn = CaptureButton("Set a key")
        self.set_btn.setProperty("kind", "ghost")
        self.set_btn.clicked.connect(lambda: page.start_capture(self))
        self.set_btn.captured.connect(lambda mods, key: page.finish_capture(self, mods, key))
        self.set_btn.held.connect(lambda mods: page.keyboard.set_pressed(mods, None))
        self.set_btn.cancelled.connect(lambda: page.cancel_capture(self))

    def search_text(self) -> str:
        return ' '.join([self.action.name, self.action.description, self.action.category,
                         *(hp.chord_display(c) for c in self.chords)]).casefold()

    def fill(self, chords, conflicts: dict, overrides: set, capturing: bool) -> None:
        self.chords = list(chords)
        while self.keys_box.count() > 1:
            item = self.keys_box.takeAt(1)
            w = item.widget()
            if w is not None and w is not self.set_btn:
                w.deleteLater()
        notes = []
        if self.action.needs:
            notes.append(self.action.needs)
        if not self.available:
            notes.append("Not used by this job.")
        for chord in self.chords:
            tone = "warning" if chord in conflicts else "accent"
            pill = widgets.pill(hp.chord_display(chord), tone, clickable=True)
            pill.setToolTip("Click to change or remove this key.")
            pill.clicked.connect(lambda _c=False, ch=chord: self.page.key_menu(self, ch))
            pill.setEnabled(self.editable)
            self.keys_box.addWidget(pill)
            if chord in conflicts:
                notes.append(f"{hp.chord_display(chord)} is also used by: " + "; ".join(conflicts[chord].clashes))
            if chord in overrides:
                notes.append(f"{hp.chord_display(chord)} replaces the all-jobs key for this job.")
        if capturing:
            self.set_btn.setText("Press a key…  (Esc to cancel)")
        elif self.chords:
            self.set_btn.setText("+ another key")
        else:
            self.set_btn.setText("Set a key")
        self.set_btn.setEnabled(self.editable)
        self.keys_box.addWidget(self.set_btn)
        self.note.setText("\n".join(notes))
        self.note.setVisible(bool(notes))
        self.name.setProperty("muted", not self.available)
        self.name.style().unpolish(self.name)
        self.name.style().polish(self.name)


class HotkeysPage(Page):
    title = "Hotkeys"
    key = "hotkeys"

    def __init__(self, ctx, reader=None):
        super().__init__(ctx)
        self._reader = reader or framework_read.read
        self.entries = []                 # scanner rows
        self.focus_key = ""
        self._profiles = []
        self._profile = None
        self._saved = hp.HotkeysDoc()
        self._doc = hp.HotkeysDoc()
        self._file_problem = ""
        self._rows = []
        self._capturing = None
        self._scanned = False

        # ---- header: profile, job, keyboard ----
        self.profile_combo = QComboBox()
        self.profile_combo.currentIndexChanged.connect(self._profile_picked)
        self.job_combo = QComboBox()
        self.job_combo.currentIndexChanged.connect(lambda _i: self._rebuild())
        self.keyboard_combo = QComboBox()
        for layout in kl.LAYOUTS.values():
            self.keyboard_combo.addItem("Keyboard: " + layout.title, layout.id)
        saved_kb = self.ctx.settings.get(_SETTING_KEYBOARD) or kl.DEFAULT_LAYOUT
        self.keyboard_combo.setCurrentIndex(max(0, self.keyboard_combo.findData(saved_kb)))
        self.keyboard_combo.currentIndexChanged.connect(self._keyboard_picked)
        self.profile_label = widgets.label("Profile", "Caption")
        self.layout_.addLayout(widgets.hbox(self.profile_label, self.profile_combo,
                                            widgets.label("Job", "Caption"), self.job_combo, None,
                                            self.keyboard_combo))

        # ---- tabs ----
        tabs = QWidget()
        flow = widgets.FlowLayout(tabs, spacing=6)
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        self.tab_buttons = {}
        for name in ACTION_TABS:
            self._add_tab(flow, name)
        flow.addWidget(widgets.label("   Already set by:", "Caption"))
        for name, _systems in SOURCE_TABS:
            self._add_tab(flow, name)
        self.tab_buttons['All'].setChecked(True)
        self.tab_group.buttonClicked.connect(lambda _b: self._tab_changed())
        self.layout_.addWidget(tabs)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search actions, keys, commands or files…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._search_changed)
        self.layout_.addWidget(self.search)

        self.banner = widgets.label("", "Caption", wrap=True)
        self.banner.hide()
        self.layout_.addWidget(self.banner)

        # ---- actions view ----
        self.list_host = QWidget()
        self.list_layout = QVBoxLayout(self.list_host)
        self.list_layout.setContentsMargins(0, 0, 4, 0)
        self.list_layout.setSpacing(6)
        self.list_scroll = QScrollArea()
        self.list_scroll.setWidget(self.list_host)
        self.list_scroll.setWidgetResizable(True)
        self.list_scroll.setFrameShape(QFrame.NoFrame)

        # ---- sources view (today's table) ----
        self.sources = QWidget()
        sv = QVBoxLayout(self.sources)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(8)
        self.summary = QWidget()
        self.summary_row = QHBoxLayout(self.summary)
        self.summary_row.setContentsMargins(0, 0, 0, 0)
        self.summary_row.setSpacing(6)
        self.table = DataTable([
            Column("Key", "norm_key", 160),
            Column("Status", _status, 120, tone=_tone),
            Column("Source", "system", 300),
            Column("Line", lambda e: e.get("line_num") or "", 70, Qt.AlignRight),
            Column("Does", "action", stretch=True),
        ], name="hotkeys")
        self.table.selectionModel().selectionChanged.connect(self._show_detail)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)
        panel = QFrame()
        panel.setObjectName("Panel")
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(16, 12, 16, 12)
        self.detail_title = widgets.label("Select a bind to see where it comes from and how to change it.",
                                          "SectionTitle")
        self.detail_body = widgets.label("", "Caption", wrap=True)
        self.detail_body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        pl.addWidget(self.detail_title)
        pl.addWidget(self.detail_body)
        self.open_btn = widgets.button("Open file", on_click=self._open_file)
        self.rebind_btn = widgets.button("Change key…", on_click=self._rebind)
        self.disable_btn = widgets.button("Turn off bind", "danger", self._disable)
        self.count = widgets.label("", "Caption")
        sv.addWidget(self.summary)
        sv.addWidget(self.table, 1)
        sv.addWidget(panel)
        sv.addLayout(widgets.hbox(self.count, None, self.open_btn, self.rebind_btn, self.disable_btn))

        self.views = QStackedWidget()
        self.views.addWidget(self.list_scroll)
        self.views.addWidget(self.sources)

        # ---- keyboard panel ----
        kb_panel = QWidget()
        kv = QVBoxLayout(kb_panel)
        kv.setContentsMargins(0, 6, 0, 0)
        kv.setSpacing(6)
        self.layer_label = widgets.label("Showing: keys on their own", "SectionTitle")
        self.layer_buttons = {}
        head = QHBoxLayout()
        head.setSpacing(6)
        head.addWidget(self.layer_label)
        head.addSpacing(10)
        for mod in LAYER_MODS:
            b = widgets.pill(mod.capitalize(), clickable=True)
            b.setCheckable(True)
            b.setFocusPolicy(Qt.NoFocus)      # clicking a layer during "press a key" must not end the capture
            b.toggled.connect(lambda _on: self._layer_changed())
            self.layer_buttons[mod] = b
            head.addWidget(b)
        head.addStretch(1)
        for text, tone in (("Your hotkeys", "accent"), ("Used by game or Windower", ""), ("Conflict", "warning")):
            head.addWidget(widgets.pill(text, tone))
        kv.addLayout(head)
        self.keyboard = VirtualKeyboard(self.keyboard_combo.currentData())
        self.keyboard.setFocusPolicy(Qt.NoFocus)
        self.keyboard.key_clicked.connect(self._virtual_key)
        self.keyboard.modifier_clicked.connect(lambda m: self.layer_buttons[m].toggle())
        kv.addWidget(self.keyboard, 1)
        self.capture_hint = widgets.label("", "Caption", wrap=True)
        self.capture_hint.hide()
        kv.addWidget(self.capture_hint)

        self.splitter = QSplitter(Qt.Vertical)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(self.views)
        self.splitter.addWidget(kb_panel)
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 2)
        self.layout_.addWidget(self.splitter, 1)

        # ---- footer ----
        self.changes_label = widgets.label("", "Caption")
        self.revert_btn = widgets.button("Revert", on_click=self.revert)
        self.apply_btn = widgets.button("Apply", "primary", self.apply)
        self.layout_.addLayout(widgets.hbox(self.changes_label, None, self.revert_btn, self.apply_btn))

        ctx.windower_changed.connect(lambda _p: self.refresh())
        self._show_detail()
        self._update_footer()

    # ---- setup ---------------------------------------------------------------------------------------------------
    def _add_tab(self, flow, name: str) -> None:
        b = widgets.pill(name.replace('&', '&&'), clickable=True)   # a lone & is a shortcut marker
        b.setCheckable(True)
        self.tab_group.addButton(b)
        self.tab_buttons[name] = b
        flow.addWidget(b)

    def on_shown(self) -> None:
        if not self._scanned:
            self.refresh()

    def refresh(self) -> None:
        """Re-read profiles and Hotkeys.lua, and rescan other binds."""
        self._profiles = controls_edit.discover_profiles(self.ctx.data_dir, self.ctx.windower_dir)
        prev = self._profile.profile_id if self._profile else ''
        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()
        for p in self._profiles:
            self.profile_combo.addItem(f'{p.character} · {p.profile_id}', p.profile_id)
        index = self.profile_combo.findData(prev)
        if index < 0:
            active = (getattr(self.ctx.bridge, 'state', {}) or {}).get('player_name', '')
            index = next((i for i, p in enumerate(self._profiles) if active and p.character.casefold()
                          == active.casefold()), 0)
        self.profile_combo.setCurrentIndex(index if self._profiles else -1)
        self.profile_combo.blockSignals(False)
        self.profile_combo.setVisible(len(self._profiles) > 1)
        self.profile_label.setVisible(len(self._profiles) > 1)
        self._profile_picked()
        self.rescan()

    def _profile_picked(self, *_args) -> None:
        pid = self.profile_combo.currentData()
        self._profile = next((p for p in self._profiles if p.profile_id == pid), None)
        self._file_problem = ''
        doc = hp.HotkeysDoc()
        if self._profile:
            try:
                doc = hp.read_profile_hotkeys(self._profile.profile_dir)
            except (hp.HotkeysFileError, OSError) as error:
                self._file_problem = str(error)
        self._saved, self._doc = doc, doc.copy()
        self.job_combo.blockSignals(True)
        prev_job = self.job_combo.currentData() or ''
        self.job_combo.clear()
        self.job_combo.addItem('All jobs', '')
        jobs = sorted(set(self._profile.jobs if self._profile else ()) | set(doc.jobs))
        for job in jobs:
            self.job_combo.addItem(job, job)
        self.job_combo.setCurrentIndex(max(0, self.job_combo.findData(prev_job)))
        self.job_combo.blockSignals(False)
        self._rebuild()

    def rescan(self) -> None:
        self._scanned = True
        self.count.setText("Scanning…")
        job = _Scan(self.ctx.windower_dir)
        job.signals.done.connect(self._scan_done)
        self._job = job  # keep the signals object alive until it fires
        QThreadPool.globalInstance().start(job)

    def _scan_done(self, entries) -> None:
        self.entries = entries
        self.table.set_rows(entries)
        self._apply_filters()
        self._build_summary()
        self._rebuild()

    # ---- state -------------------------------------------------------------------------------------------------
    def job(self) -> str:
        return self.job_combo.currentData() or ''

    def editable(self) -> bool:
        return self._profile is not None and not self._file_problem

    def resolved(self) -> dict:
        return hp.resolve(self._doc, self.job())

    def conflicts(self) -> dict:
        return hp.find_conflicts(self.resolved(), self.entries)

    def changes(self) -> list:
        return hp.diff(self._saved, self._doc)

    def _active_tab(self) -> str:
        b = self.tab_group.checkedButton()
        return next((n for n, btn in self.tab_buttons.items() if btn is b), 'All')

    # ---- building the action list ------------------------------------------------------------------------------
    def _actions(self) -> list:
        """Built-in actions for this job pick, then any other action the file has a key for."""
        job = self.job()
        actions = list(hp.builtin_actions_for(job))
        seen = {a.id for a in actions}
        for r in self.resolved().values():
            info = hp.describe(r.entry)
            if info.id not in seen and info.id != 'remove':
                actions.append(info)
                seen.add(info.id)
        return actions

    def _rebuild(self) -> None:
        if self._capturing is not None:
            self._capturing = None
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._rows = []
        resolved, conflicts = self.resolved(), self.conflicts()
        overrides = {c for c, r in resolved.items() if r.overrides_shared}
        job = self.job()
        tab = self._active_tab()
        for category in hp.CATEGORIES:
            if tab in hp.CATEGORIES and tab != category:
                continue
            actions = [a for a in self._actions() if a.category == category]
            if not actions:
                continue
            title = widgets.label(category, "SectionTitle")
            self.list_layout.addWidget(title)
            for action in sorted(actions, key=lambda a: (a.order, a.name.casefold())):
                available = not action.jobs or (not job) or bool(action.jobs & {job})
                row = ActionRow(self, action, available=available, editable=self.editable())
                row.fill(hp.keys_for(resolved, action.command, action.args), conflicts, overrides, False)
                row.section_title = title
                self.list_layout.addWidget(row)
                self._rows.append(row)
        self.list_layout.addStretch(1)
        self._banner()
        self._search_changed(self.search.text())
        self._paint_keyboard()
        self._update_footer()

    def _banner(self) -> None:
        if not self._profiles:
            text = ("Install the Nexus gear framework to set hotkeys here. Until then you can look through your "
                    "keys and see what the game, Windower and your job files already use.")
        elif self._file_problem:
            text = f"Your hotkeys file can't be changed here: {self._file_problem}"
        elif self.job():
            text = f"Changes made while {self.job()} is picked apply to {self.job()} only."
        else:
            text = ''
        self.banner.setText(text)
        self.banner.setVisible(bool(text))

    def _tab_changed(self) -> None:
        tab = self._active_tab()
        source = tab not in ACTION_TABS
        self.views.setCurrentIndex(1 if source else 0)
        if source:
            self._apply_filters()
        else:
            self._rebuild()

    def _search_changed(self, text: str) -> None:
        needle = (text or '').strip().casefold()
        if self.views.currentIndex() == 1:
            self.table.proxy.set_needle(text)
            self._apply_filters()
            return
        visible_titles = set()
        for row in self._rows:
            show = not needle or needle in row.search_text()
            row.setVisible(show)
            if show:
                visible_titles.add(id(row.section_title))
        for row in self._rows:
            row.section_title.setVisible(id(row.section_title) in visible_titles)

    # ---- keyboard ------------------------------------------------------------------------------------------------
    def layer(self) -> frozenset:
        return frozenset(m for m, b in self.layer_buttons.items() if b.isChecked())

    def _layer_changed(self) -> None:
        mods = self.layer()
        words = '+'.join(m.capitalize() for m in LAYER_MODS if m in mods)
        self.layer_label.setText(f"Showing: {words} + key" if words else "Showing: keys on their own")
        self.keyboard.set_layer(mods)
        self._paint_keyboard()

    def _keyboard_picked(self, _index) -> None:
        layout_id = self.keyboard_combo.currentData()
        self.keyboard.set_layout(layout_id)
        self.ctx.settings.set(_SETTING_KEYBOARD, layout_id)

    def _paint_keyboard(self) -> None:
        layer = self.layer()
        resolved, conflicts = self.resolved(), self.conflicts()
        states, tips = {}, {}
        scanned = hp.scanned_by_key(self.entries)
        prefix = ''.join(f'{m.capitalize()}+' for m in LAYER_MODS if m in layer)
        for chord, r in resolved.items():
            parts = hp.chord_parts(chord)
            if parts.modifiers != layer:
                continue
            states[parts.key] = 'conflict' if chord in conflicts else 'mine'
            tips[parts.key] = f'{hp.chord_display(chord)}: {hp.describe(r.entry).name}'
            if chord in conflicts:
                tips[parts.key] += '\nAlso used by: ' + '; '.join(conflicts[chord].clashes)
        for norm, rows in scanned.items():
            parts = norm.split('+')
            mods = {p.lower() for p in parts[:-1]}
            if mods != set(layer):
                continue
            name = self._scan_key_name(parts[-1])
            if not name or name in states:
                continue
            states[name] = 'game'
            tips[name] = f'{prefix}{parts[-1].title()}: ' + '; '.join(
                f"{e.get('system', '')}: {e.get('action', '')}" for e in rows[:3])
        self.keyboard.set_states(states)
        self.keyboard.set_tooltips(tips)

    @staticmethod
    def _scan_key_name(base: str) -> str:
        low = base.lower()
        return {'escape': 'escape', 'delete': 'delete', 'insert': 'insert'}.get(low, low)

    def _virtual_key(self, name: str) -> None:
        if self._capturing is not None:
            self.finish_capture(self._capturing, self.layer(), name)
            return
        chord = hp.make_chord(self.layer(), name)
        row = next((r for r in self._rows if chord in r.chords), None)
        if row is not None:
            self.list_scroll.ensureWidgetVisible(row)
            self.status(f"{hp.chord_display(chord)}: {row.action.name}")
        elif chord:
            self.status(f"{hp.chord_display(chord)} is free. Click \"Set a key\" on an action to use it.")

    # ---- capture -------------------------------------------------------------------------------------------------
    def start_capture(self, row: ActionRow) -> None:
        if not self.editable():
            return
        if self._capturing is not None and self._capturing is not row:
            self.cancel_capture(self._capturing)
        self._capturing = row
        row.fill(row.chords, self.conflicts(), set(), True)
        row.set_btn.arm(True)
        self.capture_hint.setText("Press the key combo you want, or click keys on the keyboard (turn on Ctrl, Alt, "
                                  "Shift or Win first). Windows keeps some Win shortcuts for itself, like Win+D: "
                                  "for those, click Win and then the key here.")
        self.capture_hint.show()

    def cancel_capture(self, row: ActionRow) -> None:
        if self._capturing is not row:
            return
        self._capturing = None
        row.set_btn.arm(False)
        self.capture_hint.hide()
        self.keyboard.set_pressed()
        QTimer.singleShot(0, self._rebuild)     # fresh rows (drops any "Change key" handler); not inside the event

    def finish_capture(self, row: ActionRow, mods, key) -> None:
        chord = hp.make_chord(mods, key)
        self.keyboard.set_pressed(mods, key)
        if chord is None:
            self.status(f"{(key or 'That key').upper() if len(key or '') == 1 else key} can't be used for a "
                        "hotkey. Try a letter, number, F-key or numpad key.")
            return
        row.set_btn.arm(False)
        self._capturing = None
        self.capture_hint.hide()
        self.assign(row.action, chord)

    def assign(self, action: hp.HotkeyAction, chord: str, *, replace_chord: str = '') -> bool:
        """Put `chord` on `action` (asking first when the key is already used). Returns True when staged."""
        job = self.job()
        resolved = self.resolved()
        current = resolved.get(chord)
        if current and current.entry.same_action(action.command, action.args):
            self._rebuild()
            return False
        clashes = []
        if current:
            clashes.append(f"Nexus: {hp.describe(current.entry).name} (this key moves to the new action)")
        norm = hp.chord_norm_key(chord)
        for other, r in resolved.items():
            if other != chord and hp.chord_norm_key(other) == norm:
                clashes.append(f"Nexus: {hp.describe(r.entry).name}")
        for e in self.entries:
            if not e.get('inactive') and (e.get('norm_key') or '').upper() == norm:
                clashes.append(f"{e.get('system', '')}: {e.get('action', '')}")
        if clashes and not self._confirm_clash(hp.chord_display(chord), clashes):
            self._rebuild()
            return False
        doc = self._doc
        if replace_chord:
            doc = self._remove_from(doc, replace_chord, action, job)
        entry = hp.HotkeyEntry(action.command, tuple(action.args))
        problem = hp.validate_entry(entry)
        if problem:
            self.status(problem)
            self._rebuild()
            return False
        self._doc = hp.set_key(doc, chord, entry, job=job)
        self.keyboard.set_pressed()
        self._rebuild()
        self.status(f"{hp.chord_display(chord)} → {action.name}. Press Apply to use it.")
        return True

    def _confirm_clash(self, key: str, clashes: list) -> bool:
        box = QMessageBox(self)
        box.setWindowTitle("Key already used")
        box.setIcon(QMessageBox.NoIcon)
        box.setText(f"{key} is already used by:\n\n" + "\n".join(f"• {c}" for c in clashes))
        use = box.addButton("Use it anyway", QMessageBox.AcceptRole)
        box.addButton("Pick another", QMessageBox.RejectRole)
        box.show()
        theme.dark_title_bar(box)
        box.exec()
        return box.clickedButton() is use

    def _remove_from(self, doc, chord: str, action: hp.HotkeyAction, job: str):
        """Take `chord` off `action` for this job pick (a shared key seen from a job becomes a job 'remove')."""
        if not job:
            return hp.clear_key(doc, chord)
        if chord in doc.scope(job):
            doc = hp.clear_key(doc, chord, job=job)
            if chord in doc.shared and doc.shared[chord].same_action(action.command, action.args):
                doc = hp.set_key(doc, chord, hp.HotkeyEntry(remove=True), job=job)
            return doc
        return hp.set_key(doc, chord, hp.HotkeyEntry(remove=True), job=job)

    def key_menu(self, row: ActionRow, chord: str) -> None:
        if not self.editable():
            return
        menu = QMenu(self)
        menu.addAction("Change key…", lambda: self._change_key(row, chord))
        menu.addAction("Remove key", lambda: self.remove_key(row.action, chord))
        menu.exec(self.cursor().pos())

    def _change_key(self, row: ActionRow, chord: str) -> None:
        self._replacing = chord
        self.start_capture(row)
        row.set_btn.captured.disconnect()
        row.set_btn.captured.connect(lambda mods, key: self._finish_change(row, chord, mods, key))

    def _finish_change(self, row, old_chord, mods, key) -> None:
        chord = hp.make_chord(mods, key)
        if chord is None:
            self.finish_capture(row, mods, key)
            return
        row.set_btn.arm(False)
        self._capturing = None
        self.capture_hint.hide()
        self.assign(row.action, chord, replace_chord=old_chord)

    def remove_key(self, action: hp.HotkeyAction, chord: str) -> None:
        self._doc = self._remove_from(self._doc, chord, action, self.job())
        self._rebuild()
        self.status(f"Removed {hp.chord_display(chord)} from {action.name}. Press Apply to save.")

    # ---- apply / revert ------------------------------------------------------------------------------------------
    def _update_footer(self) -> None:
        n = len(self.changes())
        self.changes_label.setText("No changes" if not n else
                                   f"{n} change{'s' if n != 1 else ''} not applied yet")
        self.apply_btn.setEnabled(bool(n) and self.editable())
        self.revert_btn.setEnabled(bool(n))

    def has_unsaved_changes(self) -> bool:
        return bool(self.changes())

    def revert(self) -> None:
        self._doc = self._saved.copy()
        self._rebuild()
        self.status("Hotkey changes undone.")

    def apply(self) -> None:
        if not self.editable() or not self.changes():
            return
        profile = self._profile
        plan = hp.plan_hotkeys_save(profile, self._doc, install_dir=self.ctx.data_dir,
                                    windower_dir=self.ctx.windower_dir, server=profile.server, reader=self._reader)
        if isinstance(plan, Refusal):
            self.info("Hotkeys not saved", plan.reason)
            return
        try:
            hp.commit_hotkeys_save(plan, os.path.join(self.ctx.data_dir, 'framework_journal'), reader=self._reader)
        except (WriterRefused, WriteFailed) as error:
            self.info("Hotkeys not saved", str(error))
            return
        self._saved, self._doc = plan.doc.copy(), plan.doc.copy()
        message = hp.apply_live(self.ctx.bridge, profile, plan.revisions_after)
        self._rebuild()
        self.status(message)

    # ---- "Already set by" table (today's view) -------------------------------------------------------------------
    def _build_summary(self) -> None:
        """One clickable chip per conflicting key: click to see just that key's binds."""
        while self.summary_row.count():
            item = self.summary_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        keys = sorted({e["norm_key"] for e in self.entries if e.get("conflict")})
        if not keys:
            self.summary_row.addWidget(widgets.pill("No conflicts: every key does one thing at a time", "success"))
        else:
            self.summary_row.addWidget(widgets.label("Keys with conflicts:", "Caption"))
            for key in keys:
                chip = widgets.pill(key, "warning", clickable=True)
                chip.clicked.connect(lambda _c=False, k=key: self._focus_key(k))
                self.summary_row.addWidget(chip)
            self.summary_row.addWidget(widgets.button("Show all", "ghost", lambda: self._focus_key("")))
        self.summary_row.addStretch(1)

    def _focus_key(self, key: str) -> None:
        self.focus_key = key
        self.search.clear()
        self._apply_filters()

    def _apply_filters(self, *_args) -> None:
        tab = self._active_tab()
        systems = dict(SOURCE_TABS).get(tab, ())
        focus = self.focus_key

        def keep(e):
            system = (e.get("system") or "").lower()
            if systems and not any(s in system for s in systems):
                return False
            if tab == 'Windower & addons' and 'gearswap' in system:
                return False
            return (not focus or e["norm_key"] == focus) and not e.get("inactive")

        self.table.proxy.set_predicate(keep)
        conflicts = sum(1 for e in self.entries if e.get("conflict"))
        keys = len({e["norm_key"] for e in self.entries if e.get("conflict")})
        self.count.setText(f"{self.table.visible_count()} binds shown · {conflicts} conflicting binds on {keys} keys")

    def _show_detail(self, *_args) -> None:
        e = self.table.selected_row()
        for b in (self.open_btn, self.rebind_btn, self.disable_btn):
            b.setEnabled(bool(e) and bool(e.get("editable_file")))
        if not e:
            return
        self.detail_title.setText(f"{e['norm_key']}  ·  {e['system']}")
        lines = [f"Does: {e['action']}"]
        if e.get("conflict"):
            lines.append(f"Clashes with: {e.get('conflict_summary')}")
        if e.get("inactive"):
            lines.append("This file is in a folder GearSwap never loads, so it can't clash with anything.")
        lines.append(e.get("how_to_fix", ""))
        self.detail_body.setText("\n".join(lines))

    def _open_file(self) -> None:
        e = self.table.selected_row()
        if e:
            try:
                self.ctx.edit_file(e.get("source_file", ""))
            except OSError as error:
                self.status(f"Couldn't open file: {error}")

    def _rebind(self) -> None:
        e = self.table.selected_row()
        if not e:
            return
        new_key, ok = QInputDialog.getText(self, "Change key", f"New key for '{e['action']}' (e.g. Ctrl+F7, Alt+7):")
        if ok and new_key.strip():
            if hotkeys.rebind(e, new_key.strip()):
                self.ctx.bridge.send(f"CMD|unbind {hotkeys.to_windower_bind_key(e['norm_key'])}")
                self.status(f"Moved to {new_key.strip()}. Reload the file in game (//gs r or restart) to apply.")
                self.rescan()
            else:
                self.info("Couldn't change that bind", "The bind wasn't found on that line. Try Open file.")

    def _disable(self) -> None:
        e = self.table.selected_row()
        if not e or not self.confirm("Turn off bind", f"Comment out {e['norm_key']} ({e['action']}) in "
                                                       f"{e['source_file']}?\nA backup copy is kept.", "Turn off"):
            return
        if hotkeys.disable_bind(e):
            self.ctx.bridge.send(f"CMD|unbind {hotkeys.to_windower_bind_key(e['norm_key'])}")
            self.status(f"Turned off {e['norm_key']}.")
            self.rescan()

    def _context_menu(self, pos) -> None:
        e = self.table.selected_row()
        if not e or not e.get("editable_file"):
            return
        menu = QMenu(self)
        menu.addAction("Open file", self._open_file)
        menu.addAction("Change key…", self._rebind)
        menu.addSeparator()
        menu.addAction("Turn off bind", self._disable)
        menu.exec(self.table.viewport().mapToGlobal(pos))
