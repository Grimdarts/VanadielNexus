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
the framework writer and sends Apply Now so the keys work in game straight away. "Already set by" tabs (H4) show the
scanner's binds from the game, Windower and job files in plain words (`core/hotkey_sources.py`), grouped by the file
that sets them. Binds in files keep "Change key…" / "Turn off" (immediate, with a backup); "Move to Nexus hotkeys" is
staged like any other change: Apply saves the Nexus key, then turns off the file's line.

H5: "My actions" holds every action that isn't built in (keys in the file, plus ones added here; those are kept per
profile in settings under hotkeys_my_actions, so a spell without a key stays listed until Remove). Search also
lists matching spells, abilities, weapon skills and items from the game (`core/hotkey_catalog.py`) with "Add as
hotkey"; that and the Add action… dialog put the action in My actions and start key capture straight away.
"""
import os

from PySide6.QtCore import QObject, QRunnable, QStringListModel, Qt, QThreadPool, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QCompleter, QDialog, QDialogButtonBox, QFormLayout, QFrame, QHBoxLayout,
    QInputDialog, QLineEdit, QMenu, QMessageBox, QPushButton, QScrollArea, QSplitter, QStackedWidget, QVBoxLayout,
    QWidget,
)

from ...core import action_addons, controls_edit, framework_read, g13_actions, hotkey_catalog as hc, hotkey_profile as hp
from ...core import hotkey_sources as hs, hotkeys
from ...core import keyboard_layouts as kl
from ...core.framework_edit import Refusal
from ...core.framework_writer import WriteFailed, WriterRefused
from .. import theme, widgets
from ..virtual_keyboard import VirtualKeyboard, key_event_parts
from .base import Page


def _legend_swatch(fill: str, edge: str):
    """A small key-coloured square for the keyboard legend."""
    from PySide6.QtWidgets import QFrame
    swatch = QFrame()
    swatch.setFixedSize(14, 14)
    theme.set_style(swatch, f"background: {fill}; border: 1px solid {edge}; border-radius: 3px;")
    return swatch

ACTION_TABS = ('All',) + hp.CATEGORIES
SOURCE_TABS = hs.SOURCE_TABS
LAYER_MODS = ('ctrl', 'alt', 'shift', 'win')
_SETTING_KEYBOARD = 'hotkeys_keyboard'
_SETTING_MY_ACTIONS = 'hotkeys_my_actions'   # profile_id -> [{"command": ..., "args": [...]}], kept without a key
MY_ACTIONS = 'My actions'
GAME_RESULTS_LIMIT = 25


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


def _drop(widget) -> None:
    """Remove a widget from a layout being rebuilt: hidden now, deleted when the event loop gets to it."""
    widget.hide()
    widget.deleteLater()


def _key_text(entry: dict) -> str:
    """Display a complete combination and preserve punctuation."""
    mods, key = hotkeys.split_hotkey(entry.get('norm_key') or entry.get('raw_key') or '')
    words = {'INSERT': 'Insert', 'DELETE': 'Delete', 'ESCAPE': 'Esc', 'PRINTSCREEN': 'Print Screen'}
    return '+'.join([*(mod.title() for mod in mods), words.get(key, key)])



def _game_warning(entry: dict) -> str:
    return f"Your new key can take over this FFXI shortcut ({entry['action'].lower()})."

class BindRow(QFrame):
    """One key set outside Nexus: the key, what it does in plain words, and what can be done with it."""

    def __init__(self, page, entry: dict, *, notes: list, conflict: bool, pending: bool, movable: bool,
                 editable: bool, can_edit_profile: bool):
        super().__init__()
        self.setObjectName("Panel")
        self.page, self.entry = page, entry
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 8, 14, 8)
        row.setSpacing(10)
        self.key_pill = widgets.pill(_key_text(entry), "warning" if conflict else "")
        self.key_pill.setMinimumWidth(90)
        row.addWidget(self.key_pill, 0, Qt.AlignTop)
        left = QVBoxLayout()
        left.setSpacing(1)
        # Put the column in the row before filling it, so its labels get this row as parent straight away:
        # showing a label that has no parent yet makes Qt open (and later close) a window for it, which made
        # the first draw of a long list take seconds.
        row.addLayout(left, 1)
        self.does = widgets.label(hs.plain_action(entry), wrap=True)
        left.addWidget(self.does)
        if (entry.get('line_num') or 0) and hs.tab_of(entry) != 'Game':
            left.addWidget(widgets.label(f"Line {entry['line_num']}: {entry.get('action', '')}", "Caption", wrap=True))
        self.note = widgets.label("\n".join(notes), "Caption", wrap=True)
        left.addWidget(self.note)
        self.note.setVisible(bool(notes))
        self.move_btn = self.keep_btn = self.more_btn = None
        if pending:
            self.keep_btn = widgets.button("Keep it here", "ghost", lambda: page.keep_here(entry))
            row.addWidget(self.keep_btn, 0, Qt.AlignTop)
        elif movable:
            self.move_btn = widgets.button("Move to Nexus hotkeys", on_click=lambda: page.move_to_nexus(entry))
            self.move_btn.setToolTip("Nexus takes over this key, and the line in the file is turned off when you "
                                     "press Apply.")
            self.move_btn.setEnabled(can_edit_profile)
            row.addWidget(self.move_btn, 0, Qt.AlignTop)
        if editable and not pending:
            self.more_btn = widgets.button("More ▾", "ghost", lambda: page.bind_menu(self))
            row.addWidget(self.more_btn, 0, Qt.AlignTop)

    def search_text(self) -> str:
        e = self.entry
        return ' '.join([_key_text(e), e.get('norm_key', ''), e.get('action', ''), hs.plain_action(e),
                         hs.source_info(e).group]).casefold()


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
        self.removable = False            # a kept My action: offer Remove while it has no key
        self._highlight_state = ''
        self.set_btn = CaptureButton("Set a key")
        self.set_btn.setProperty("kind", "ghost")
        self.set_btn.clicked.connect(lambda: page.start_capture(self))
        self.set_btn.captured.connect(lambda mods, key: page.finish_capture(self, mods, key))
        self.set_btn.held.connect(lambda mods: page.keyboard.set_pressed(mods, None))
        self.set_btn.cancelled.connect(lambda: page.cancel_capture(self))

    def set_highlighted(self, state: str = '') -> None:
        """Visually highlight this row when jumped to from G13 Controls ('flash' -> 'soft' -> '')."""
        if state == self._highlight_state:
            return
        self._highlight_state = state
        if state == 'flash':
            theme.set_style(self,
                f"QFrame#Panel {{ background: @ACCENT:0.22@; border: 2px solid @ACCENT@; }}"
            )
        elif state == 'soft':
            theme.set_style(self,
                f"QFrame#Panel {{ background: @ACCENT:0.10@; border: 1px solid @ACCENT@; }}"
            )
        else:
            self.setStyleSheet("")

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
            game = self.page.game_overrides().get(chord)
            if game:
                notes.append(f"{hp.chord_display(chord)} overrides FFXI's built-in key: " + "; ".join(game))
        if capturing:
            self.set_btn.setText("Press a key…  (Esc to cancel)")
        elif self.chords:
            self.set_btn.setText("+ another key")
        else:
            self.set_btn.setText("Set a key")
        self.set_btn.setEnabled(self.editable)
        self.keys_box.addWidget(self.set_btn)     # parent it first: showing a parentless button makes a window
        self.set_btn.setVisible(self.editable)
        if self.removable and self.editable and not self.chords and not capturing:
            remove = widgets.button("Remove", "ghost", lambda: self.page.forget_action(self.action),
                                    "Take this action off My actions. It has no key, so no file changes.")
            self.keys_box.addWidget(remove)
        if not self.editable and not self.chords:
            self.keys_box.addWidget(widgets.label("No key", "Caption"))
        self.note.setText("\n".join(notes))
        self.note.setVisible(bool(notes))
        self.name.setProperty("muted", not self.available)
        self.name.style().unpolish(self.name)
        self.name.style().polish(self.name)


class GameRow(QFrame):
    """A search hit from the game's list: name, what it is, and "Add as hotkey"."""

    def __init__(self, page, action: hc.GameAction, *, in_list: bool):
        super().__init__()
        self.setObjectName("Panel")
        self.action = action
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 6, 14, 6)
        row.setSpacing(10)
        left = QVBoxLayout()
        left.setSpacing(1)
        left.addWidget(widgets.label(action.name))
        left.addWidget(widgets.label(hc.plain_line(action, page.job()), "Caption", wrap=True))
        row.addLayout(left, 1)
        self.add_btn = widgets.button("Set a key" if in_list else "Add as hotkey", "ghost",
                                      lambda: page.add_game_action(action))
        self.add_btn.setToolTip("Already in your list: click to give it a key." if in_list else
                                "Adds it to My actions, then asks you to press a key.")
        row.addWidget(self.add_btn)


# Zero-argument Add action shortcuts: command -> (title, tip, available(windower, job, sub_job)).
# S41: rune shortcuts use `rune_hotkey_available` so /RUN players find them regardless of the Job filter.
NO_ARG_SHORTCUTS = {
    'ps.siphon': (g13_actions.SIPHON_TITLE, g13_actions.SIPHON_TIP,
                  lambda windower, job, _sub: g13_actions.siphon_available(windower, job)),
    'ps.maneuver': (g13_actions.MANEUVER_TITLE, g13_actions.MANEUVER_TIP,
                    lambda windower, job, _sub: g13_actions.maneuver_available(windower, job)),
    'run.rune.cycle': (g13_actions.RUNE_CYCLE_TITLE, g13_actions.RUNE_CYCLE_TIP, g13_actions.rune_hotkey_available),
    'run.rune.apply': (g13_actions.RUNE_APPLY_TITLE, g13_actions.RUNE_APPLY_TIP, g13_actions.rune_hotkey_available),
}

_EXTRA_KIND_GROUPS = (
    ('extra:rune', 'Use or select a specific rune', frozenset({'run.rune.use', 'run.rune.select', 'ps.rune'})),
    ('extra:mode', 'Job mode', frozenset({'ps.mode'})),
    ('extra:enchant', 'Enchanted item', frozenset({'ps.enchant'})),
    ('extra:step', 'Dancer step (DNC)', frozenset({'ps.step'})),
    ('extra:qd', 'Quick Draw (COR)', frozenset({'ps.qd'})),
    ('extra:ready', 'Ready move (BST)', frozenset({'ps.ready'})),
    ('extra:pact', 'Blood Pact shortcut (SMN)', frozenset({'ps.pact'})),
    ('extra:ninjutsu', 'Ninjutsu shortcut (NIN)', frozenset({'ps.ninjutsu'})),
)

class AddActionDialog(QDialog):
    """Add action…: pick what kind of action, its name or choice, and who it's used on."""

    def __init__(self, parent, catalog, job: str = '', *, sub_job: str = '', unpack_items=None, windower_dir: str = '',
                 extra_actions=(), character_name: str = ''):
        super().__init__(parent)
        self.setWindowTitle("Add action")
        self.catalog = catalog
        self.result_action = None
        self._character_name = character_name
        self._extra_by_kind: dict[str, list[hc.GameAction]] = {}
        kind_labels = {}
        grouped = set()
        for kind_key, _label, commands in _EXTRA_KIND_GROUPS:
            items = [a for a in (extra_actions or ()) if a.command in commands]
            if kind_key == 'extra:mode':
                items = [a for a in items if a.kind != 'Protections & Reactions']
            if kind_key == 'extra:rune':
                # "Use selected rune" has its own entry (owner 2026-12-18, A16): don't list it twice.
                items = [a for a in items if not (a.command == 'ps.rune' and tuple(a.args[:1]) == ('apply',))]
            if items:
                self._extra_by_kind[kind_key] = items
                kind_labels[kind_key] = _label
                grouped.update(items)
        for action in extra_actions or ():
            if action in grouped or action.command in (*NO_ARG_SHORTCUTS, 'ps.unpack', 'follow', 'ps.rune'):
                continue
            kind_key = f'addon:{action.kind}' if action.command == 'addon' else f'gear:{action.kind}'
            self._extra_by_kind.setdefault(kind_key, []).append(action)
            kind_labels[kind_key] = action.kind
        self._installed_addons = g13_actions.installed_addons(windower_dir) if windower_dir else set()

        self.kind = QComboBox()
        for command, word in hc.KINDS:
            self.kind.addItem(word, command)
        self.unpack_items = unpack_items
        if unpack_items is not None:
            self.kind.addItem("Unpack", "ps.unpack")
        for command, (title, _tip, available) in NO_ARG_SHORTCUTS.items():
            if available(windower_dir, job, sub_job):
                self.kind.addItem(title, command)
        for kind_key, label in kind_labels.items():
            self.kind.addItem(label, kind_key)
        self.kind.addItem("Follow character", "follow")

        self.name = QLineEdit()
        self.name.setPlaceholderText("Start typing a name…")
        self.completer = QCompleter([], self)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchContains)
        self.name.setCompleter(self.completer)
        self.choice = QComboBox()
        self.target = QComboBox()
        self.target.addItem("The usual target", "")
        for t in hc.TARGET_CHOICES:
            words = hc.target_words(t)
            self.target.addItem(words[:1].upper() + words[1:], t)
        self.problem = widgets.label("", "Caption", wrap=True)
        self.problem.hide()
        self.tips = {command: widgets.label(tip, "Caption", wrap=True)
                     for command, (_title, tip, _available) in NO_ARG_SHORTCUTS.items()}
        self.siphon_tip = self.tips['ps.siphon']
        self.maneuver_tip = self.tips['ps.maneuver']
        self.rune_cycle_tip = self.tips['run.rune.cycle']
        form = self.form = QFormLayout()
        form.addRow("Kind", self.kind)
        form.addRow("Action", self.choice)
        form.addRow("Name", self.name)
        form.addRow("Use it on", self.target)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Add and set a key")
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        intro = ("Add any spell, job ability, weapon skill, pet command, item, or framework shortcut, then press the "
                 "key you want for it.")
        if job:
            intro += f" The list has every job's actions; {job} may not have them all."
        lay.addWidget(widgets.label(intro, "Caption", wrap=True))
        lay.addLayout(form)
        lay.addWidget(widgets.label(
            'Chat Prefixes (Typed Text) are unavailable on Hotkeys. FindAll Typed Text uses '
            'Logitech Gaming Software on the G13.',
            "Caption", wrap=True,
        ))
        for tip in self.tips.values():
            lay.addWidget(tip)
        lay.addWidget(self.problem)
        lay.addWidget(buttons)
        self.kind.currentIndexChanged.connect(self._kind_changed)
        self._kind_changed()
        self.resize(480, self.sizeHint().height())

    def _kind_changed(self, *_args) -> None:
        command = self.kind.currentData()
        unpack = command == "ps.unpack"
        follow = command == "follow"
        no_args = command in NO_ARG_SHORTCUTS
        is_extra = command in self._extra_by_kind
        if is_extra:
            self.choice.clear()
            for action in self._extra_by_kind[command]:
                label = action.name
                if addon := action_addons.addon_needed(action):
                    label += f' · Needs {addon}'
                    if addon.casefold() not in self._installed_addons:
                        label += ' (install in Windower)'
                self.choice.addItem(label, action)
        names = (list(self.unpack_items) if unpack else
                 ([self._character_name] if follow and self._character_name else []) if follow else
                 [] if (no_args or is_extra) else hc.names_for(self.catalog, command))
        self.completer.setModel(QStringListModel(names, self.completer))
        self.form.setRowVisible(self.choice, is_extra)
        self.form.setRowVisible(self.name, not (no_args or is_extra))
        self.form.setRowVisible(self.target, not (unpack or follow or no_args or is_extra))
        self.name.setPlaceholderText("Character name (3–15 letters)…" if follow else "Start typing a name…")
        if follow and not self.name.text().strip() and self._character_name:
            self.name.setText(self._character_name)
        for tip_command, tip in self.tips.items():
            tip.setVisible(tip_command == command)
        self.name.setToolTip(g13_actions.unpack_description("pouch, quiver, or toolbag") if unpack else "")
        if unpack:
            self.completer.setCompletionPrefix(self.name.text())
            self.completer.complete()

    def picked(self):
        """(GameAction, target) for the form as filled in, or (None, plain reason)."""
        command, name = self.kind.currentData(), self.name.text().strip()
        if command in NO_ARG_SHORTCUTS:
            return hc.GameAction(command, NO_ARG_SHORTCUTS[command][0], ''), ''
        if command in self._extra_by_kind:
            action = self.choice.currentData()
            if action is None:
                return None, "Choose an action."
            problem = hp.validate_entry(action.entry())
            return (action, '') if not problem else (None, problem)
        if not name:
            return None, "Type a character name." if command == 'follow' else "Type a name."
        if command == 'follow':
            found = hc.GameAction('follow', f'Follow {name}', '', frozenset(), '', (name,), 'Party')
            problem = hp.validate_entry(found.entry())
            return (found, '') if not problem else (None, problem)
        if command == 'ps.unpack':
            canonical = next((item for item in self.unpack_items if item.casefold() == name.casefold()), name)
            found = hc.GameAction(command, canonical, '')
            problem = hp.validate_entry(found.entry())
            return (found, '') if not problem else (None, problem)
        found = hc.find(self.catalog, command, name)
        if found is None:
            if self.catalog:
                word = hc.KIND_WORDS[command].lower()
                return None, f'The game has no {word} called "{name}". Check the spelling.'
            found = hc.GameAction(command, name, '<me>' if command in ('item', 'ja') else '<t>')
        target = self.target.currentData() or found.target
        problem = hp.validate_entry(found.entry(target))
        return (found, target) if not problem else (None, problem)

    def _accept(self) -> None:
        found, detail = self.picked()
        if found is None:
            self.problem.setText(detail)
            self.problem.show()
            return
        self.result_action = (found, detail)
        self.accept()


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
        self._replacing = ''              # the key a "Change key…" capture takes off the action
        self._scanned = False
        self._pending = {}                # entry_id -> (scanned entry, hs.MovePlan, Nexus entry it replaced or None)
        self._bind_rows = []
        self._reveal_gen = 0              # bumps on each filter pass: stops an older pass's later rows appearing
        self._added = []                  # My actions kept for this profile even without a key (saved in settings)
        self._game_rows = []
        self._game_timer = QTimer(self)
        self._game_timer.setSingleShot(True)
        self._game_timer.setInterval(150)
        self._game_timer.timeout.connect(self._fill_game_results)
        self._highlight_chord = ''
        self._highlight_stage = ''
        self._highlight_timer = QTimer(self)
        self._highlight_timer.setSingleShot(True)
        self._highlight_timer.timeout.connect(self._advance_highlight)
        self._scroll_timer = QTimer(self)
        self._scroll_timer.setSingleShot(True)
        self._scroll_timer.timeout.connect(lambda: self._scroll_to_chord(self._highlight_chord))

        # ---- header: profile, job, keyboard ----
        self.profile_combo = QComboBox()
        self.profile_combo.currentIndexChanged.connect(self._profile_changed_by_user)
        self.job_combo = QComboBox()
        self.job_combo.currentIndexChanged.connect(lambda _i: self._rebuild())
        self.keyboard_combo = QComboBox()
        for layout in kl.LAYOUTS.values():
            self.keyboard_combo.addItem("Keyboard: " + layout.title, layout.id)
        saved_kb = self.ctx.settings.get(_SETTING_KEYBOARD) or kl.DEFAULT_LAYOUT
        self.keyboard_combo.setCurrentIndex(max(0, self.keyboard_combo.findData(saved_kb)))
        self.keyboard_combo.currentIndexChanged.connect(self._keyboard_picked)
        self.add_action_btn = widgets.button("Add action…", on_click=self.open_add_action)
        self.profile_label = widgets.label("Profile", "Caption")
        self.profile_picker = QWidget()
        self.profile_picker.setLayout(widgets.hbox(self.profile_label, self.profile_combo))
        job_picker = QWidget()
        job_picker.setLayout(widgets.hbox(widgets.label("Job", "Caption"), self.job_combo, self.add_action_btn))
        toolbar = widgets.FlowLayout(spacing=8)
        toolbar.addWidget(self.profile_picker)
        toolbar.addWidget(job_picker)
        toolbar.addWidget(self.keyboard_combo)
        self.layout_.addLayout(toolbar)

        # ---- tabs ----
        tabs = QWidget()
        flow = widgets.FlowLayout(tabs, spacing=6)
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        self.tab_buttons = {}
        for name in ACTION_TABS:
            self._add_tab(flow, name)
        flow.addWidget(widgets.label("   Already set by:", "Caption"))
        for name in SOURCE_TABS:
            self._add_tab(flow, name)
        self.tab_buttons['All'].setChecked(True)
        self.tab_group.buttonClicked.connect(lambda _b: self._tab_changed())
        self.layout_.addWidget(tabs)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search actions, keys, files, or any spell, ability or item…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._search_changed)
        self.layout_.addWidget(self.search)

        self.banner = widgets.label("", "Caption", wrap=True)
        self.setup_btn = widgets.button("Open Settings", "ghost", self._open_settings,
                                        tooltip="Settings → GearSwap framework has the installer.")
        self.banner_row = QWidget()
        banner_layout = widgets.hbox(self.setup_btn)
        banner_layout.insertWidget(0, self.banner, 1)
        self.banner_row.setLayout(banner_layout)
        self.banner_row.hide()
        self.layout_.addWidget(self.banner_row)

        # ---- actions view ----
        self.list_host = QWidget()
        self.list_layout = QVBoxLayout(self.list_host)
        self.list_layout.setContentsMargins(0, 0, 4, 0)
        self.list_layout.setSpacing(6)
        self.list_scroll = QScrollArea()
        self.list_scroll.setWidget(self.list_host)
        self.list_scroll.setWidgetResizable(True)
        self.list_scroll.setFrameShape(QFrame.NoFrame)

        # ---- sources view: keys set by the game, Windower and job files ----
        self.sources = QWidget()
        sv = QVBoxLayout(self.sources)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(8)
        self.summary = QWidget()
        self.summary_row = QHBoxLayout(self.summary)
        self.summary_row.setContentsMargins(0, 0, 0, 0)
        self.summary_row.setSpacing(6)
        self.show_unloaded = QCheckBox("Show files GearSwap never loads")
        self.show_unloaded.toggled.connect(lambda _on: self._rebuild_sources())
        self.count = widgets.label("", "Caption")
        self.binds_host = QWidget()
        self.binds_layout = QVBoxLayout(self.binds_host)
        self.binds_layout.setContentsMargins(0, 0, 4, 0)
        self.binds_layout.setSpacing(6)
        self.binds_scroll = QScrollArea()
        self.binds_scroll.setWidget(self.binds_host)
        self.binds_scroll.setWidgetResizable(True)
        self.binds_scroll.setFrameShape(QFrame.NoFrame)
        sv.addWidget(self.summary)
        sv.addWidget(self.binds_scroll, 1)
        sv.addLayout(widgets.hbox(self.count, None, self.show_unloaded))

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
        # A plain key-colour legend, not pills: pills look clickable (owner, 2026-12-05 live test).
        for text, fill, edge in (("Your hotkeys", "@ACCENT:40@", '@ACCENT@'),
                                 ("Used by game or Windower", '@BG@', '@BORDER@'),
                                 ("Conflict", "@WARNING:45@", '@WARNING@')):
            head.addSpacing(8)
            head.addWidget(_legend_swatch(fill, edge))
            head.addWidget(widgets.label(text, "Caption"))
        kv.addLayout(head)
        self.keyboard = VirtualKeyboard(self.keyboard_combo.currentData())
        self.keyboard.setFocusPolicy(Qt.NoFocus)
        self.keyboard.key_clicked.connect(self._virtual_key)
        self.keyboard.modifier_clicked.connect(lambda m: self.layer_buttons[m].toggle())
        kv.addWidget(self.keyboard, 1)
        self.capture_hint = widgets.label("", "Caption", wrap=True)
        self.capture_hint.hide()
        kv.addWidget(self.capture_hint)

        self.splitter = widgets.Splitter(Qt.Vertical)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(self.views)
        self.splitter.addWidget(kb_panel)
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 2)
        self.splitter.remember(ctx.settings, 'hotkeys')
        self.layout_.addWidget(self.splitter, 1)

        # ---- footer ----
        self.changes_label = widgets.label("", "Caption")
        self.revert_btn = widgets.button("Revert", on_click=self.revert)
        self.apply_btn = widgets.button("Apply", "primary", self.apply)
        self.footer = QWidget()
        self.footer.setLayout(widgets.hbox(self.changes_label, None, self.revert_btn, self.apply_btn))
        self.layout_.addWidget(self.footer)

        ctx.windower_changed.connect(lambda _p: self.refresh())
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
        self.profile_picker.setVisible(len(self._profiles) > 1)
        lost = prev and self.profile_combo.currentData() != prev and self.has_unsaved_changes()
        self._profile_picked()
        if lost:      # another Windower folder without that profile: say so rather than drop them silently
            self.status("Your hotkey changes weren't applied and were dropped: that gear profile isn't in this "
                        "Windower folder.")
        self.rescan()

    def _profile_changed_by_user(self, *_args) -> None:
        """The profile picker: ask before staged changes for the old profile are thrown away."""
        pid = self.profile_combo.currentData()
        old = self._profile.profile_id if self._profile else None
        if pid != old and not self.confirm_discard():
            self.profile_combo.blockSignals(True)
            self.profile_combo.setCurrentIndex(max(0, self.profile_combo.findData(old)))
            self.profile_combo.blockSignals(False)
            return
        self._profile_picked()

    def _profile_picked(self, *_args) -> None:
        pid = self.profile_combo.currentData()
        same = self._profile is not None and self._profile.profile_id == pid
        dirty = same and self.has_unsaved_changes()
        self._profile = next((p for p in self._profiles if p.profile_id == pid), None)
        self._profile_meta_cache = None
        self._file_problem = ''
        doc = hp.HotkeysDoc()
        if self._profile:
            try:
                doc = hp.read_profile_hotkeys(self._profile.profile_dir)
            except (hp.HotkeysFileError, OSError) as error:
                self._file_problem = str(error)
        if dirty and not self._file_problem and doc.same_bindings(self._saved):
            self._saved = doc            # a re-read of the same file: keep what's staged
        else:
            if dirty:
                self.status("Your hotkeys file was changed outside the app, so the changes you hadn't applied "
                            "were dropped.")
            self._saved, self._doc = doc, doc.copy()
            self._pending = {}
        self._added = self._load_my_actions()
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
        before = {hs.entry_id(e): e for e in (getattr(self, 'entries', None) or [])}
        before.update({eid: e for eid, (e, _p, _v) in self._pending.items()})
        self.entries = entries
        fresh = {hs.entry_id(e): e for e in entries}
        # A staged move keeps the exact bind the player approved. If its file is byte-for-byte what the last scan
        # read, it stays. If the file changed, the move follows its bind only when exactly one unclaimed bind
        # matches (same key, action, column and whole line text) and the bind had no identical twin in the file
        # (then which twin is which can't be known). A bind from the last scan still in place on an unchanged
        # line keeps that line, staged or not. Otherwise (the action or line changed, the line is gone, or it
        # could be either of two binds) the move is undone, newest first, and the key Nexus had before comes
        # back, so Apply can't turn off something nobody chose and no Nexus key is left without its source.
        # All moves are matched together, so one move's old line can be another's new one.
        def untouched(e, f):
            return hs.same_bind_here(e, f) and e.get('source_digest') == f.get('source_digest')

        kept = {eid for eid, (e, _p, _v) in self._pending.items() if eid in fresh and untouched(e, fresh[eid])}
        claimed = set(kept) | {eid for eid, e in before.items()
                               if eid not in self._pending and eid in fresh and hs.same_bind_here(e, fresh[eid])}
        follow, undone = {}, []
        for eid, (e, _plan, _prev) in self._pending.items():
            if eid in kept:
                continue
            # e['twin'] remembers a twin seen when the move was staged or last matched, in case the rows shown
            # since came from somewhere else.
            twins = [o for oid, o in before.items() if oid != eid and hs.same_bind_moved(e, o)]
            cands = [fid for fid, f in fresh.items() if fid not in claimed and hs.same_bind_moved(e, f)]
            if len(cands) == 1 and not twins and not e.get('twin'):
                claimed.add(cands[0])
                follow[eid] = cands[0]
            else:
                undone.append(e)
        for entry in reversed(undone):
            self._unstage_move(entry)
        old_moved_to = self._moves_at()
        moved_to, pending = {}, {}
        for eid, (e, plan, prev) in self._pending.items():
            nid = follow.get(eid, eid)
            pending[nid] = (self._with_twin(fresh[nid], entries), plan, prev)
            if eid in old_moved_to:
                moved_to[nid] = old_moved_to[eid]
        self._pending = pending
        self.__dict__['_moved_to'] = moved_to
        self._rebuild()
        if undone:
            self.status("These lines changed or moved in their files, so their moves were undone and they stay "
                        "where they are: " + ", ".join(_key_text(e) for e in undone) + ".")
        return undone

    @staticmethod
    def _with_twin(entry: dict, rows) -> dict:
        """The row, marked when another row in `rows` reads exactly the same (then a later file change can't
        tell which of the two a move meant). When the row isn't among `rows` (no scan has been shown yet), its
        file is read for the evidence instead."""
        eid = hs.entry_id(entry)
        rows = rows or []
        if not any(hs.entry_id(o) == eid for o in rows):
            rows = hotkeys.peer_rows(entry)
        twin = any(hs.entry_id(o) != eid and hs.same_bind_moved(entry, o) for o in rows)
        return dict(entry, twin=twin)

    # ---- state -------------------------------------------------------------------------------------------------
    def job(self) -> str:
        return self.job_combo.currentData() or ''

    def _live_sub_job(self, job: str) -> str:
        profile = self._profile
        if not job or profile is None:
            return ''
        live = controls_edit.read_live_state(profile.profile_dir)
        if live and live.fresh and live.profile_id == profile.profile_id and live.main == job:
            return live.sub
        return ''

    def editable(self) -> bool:
        return self._profile is not None and not self._file_problem

    def resolved(self) -> dict:
        return hp.resolve(self._doc, self.job())

    def active_entries(self) -> list:
        """Scanned binds still in force: a bind staged to move into Nexus no longer counts as a rival."""
        return [e for e in self.entries if hs.entry_id(e) not in self._pending]

    def nexus_rivals(self) -> list:
        """Scanned binds that can be in force alongside Nexus keys. GearSwap libraries (Mote-Globals.lua) are left
        out: Nexus job files never load them, so their F9-F12 binds can't clash with a Nexus hotkey."""
        rows = [e for e in self.active_entries() if not hs.is_library(e)]
        if not any(e.get('base_game') for e in rows):
            rows.extend(hotkeys.base_game_entries())
        return rows

    def _game_keys(self, norm: str) -> list:
        return [e for e in self.nexus_rivals() if e.get('base_game') and e.get('norm_key') == norm
                and not e.get('inactive')]

    def conflicts(self) -> dict:
        return hp.find_conflicts(self.resolved(), self.nexus_rivals())

    def game_overrides(self) -> dict:
        return hp.find_game_overrides(self.resolved(), self.nexus_rivals())

    def changes(self) -> list:
        return hp.diff(self._saved, self._doc)

    def change_count(self) -> int:
        """Hotkeys.lua edits, plus staged moves whose Nexus key was already there (only the file line changes)."""
        doc_changes = self.changes()
        keys = {(c.scope, c.key) for c in doc_changes}
        extra = sum(1 for _e, plan, _p in self._pending.values()
                    if (plan.job or 'All jobs', hp.chord_display(plan.chord)) not in keys)
        return len(doc_changes) + extra

    def _active_tab(self) -> str:
        b = self.tab_group.checkedButton()
        return next((n for n, btn in self.tab_buttons.items() if btn is b), 'All')

    # ---- building the action list ------------------------------------------------------------------------------
    def _actions(self) -> list:
        """Built-in actions for this job pick, then My actions."""
        return list(hp.builtin_actions_for(self.job())) + self._my_actions()

    def _my_actions(self) -> list:
        """Actions that aren't built in: ones the file has a key for, then ones added here that have no key yet."""
        seen = {a.id for a in hp.builtin_actions_for(self.job())}
        out = []
        for r in self.resolved().values():
            info = hp.describe(r.entry)
            if info.id not in seen and info.id != 'remove':
                out.append(info)
                seen.add(info.id)
        job = self.job()
        sub_job = self._live_sub_job(job) if any(info.command.startswith('run.rune.') for info in self._added) else ''
        for info in self._added:
            shortcut = NO_ARG_SHORTCUTS.get(info.command)
            if shortcut and not shortcut[2](self.ctx.windower_dir, job, sub_job):
                continue
            if info.id not in seen:
                out.append(info)
                seen.add(info.id)
        return out

    def _rebuild(self) -> None:
        self.add_action_btn.setEnabled(self.editable())
        self.add_action_btn.setVisible(self.editable())
        # A capture in progress carries over to the new row for the same action (a scan can finish mid-capture).
        rearm = self._capturing.action.id if self._capturing is not None else None
        self._capturing = None
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if item.widget():
                _drop(item.widget())
        self._rows = []
        resolved, conflicts = self.resolved(), self.conflicts()
        overrides = {c for c, r in resolved.items() if r.overrides_shared}
        job = self.job()
        tab = self._active_tab()
        builtins = hp.builtin_actions_for(job)
        sections = [(c, [a for a in builtins if a.category == c]) for c in hp.CATEGORIES
                    if tab not in hp.CATEGORIES or tab == c]
        mine = [a for a in self._my_actions() if tab not in hp.CATEGORIES or a.category == tab]
        sections.append((MY_ACTIONS, mine))
        for category, actions in sections:
            if not actions and category != MY_ACTIONS:
                continue
            title = widgets.label(category, "SectionTitle")
            self.list_layout.addWidget(title)
            if category == MY_ACTIONS:
                actions = sorted(actions, key=lambda a: (hp.CATEGORIES.index(a.category)
                                                         if a.category in hp.CATEGORIES else 9, a.name.casefold()))
            else:
                actions = sorted(actions, key=lambda a: (a.order, a.name.casefold()))
            for action in actions:
                available = not action.jobs or (not job) or bool(action.jobs & {job})
                row = ActionRow(self, action, available=available, editable=self.editable())
                row.removable = category == MY_ACTIONS and any(a.id == action.id for a in self._added)
                row.fill(hp.keys_for(resolved, action.command, action.args), conflicts, overrides, False)
                row.section_title = title
                self.list_layout.addWidget(row)
                self._rows.append(row)
            if category == MY_ACTIONS:
                self.my_title = title
                hint = ("" if actions else
                        "Any spell, ability, weapon skill or item you want on a key. Search above to find one, "
                        "or choose Add action above." if self.editable() else
                        "Spells, abilities and items you put on keys show here.")
                self.my_hint = widgets.label(hint, "Caption", wrap=True)
                if not hint:   # showing a widget before it has a parent flashes it as its own window: only ever hide here
                    self.my_hint.hide()
                self.my_footer = QWidget()
                fl = QVBoxLayout(self.my_footer)
                fl.setContentsMargins(0, 0, 0, 0)
                fl.addWidget(self.my_hint)
                self.list_layout.addWidget(self.my_footer)
        self.game_title = widgets.label("From the game", "SectionTitle")
        self.game_host = QWidget()
        self.game_layout = QVBoxLayout(self.game_host)
        self.game_layout.setContentsMargins(0, 0, 0, 0)
        self.game_layout.setSpacing(6)
        self.game_title.hide()
        self.game_host.hide()
        self._game_rows = []
        self.list_layout.addWidget(self.game_title)
        self.list_layout.addWidget(self.game_host)
        self.list_layout.addStretch(1)
        self._banner()
        if self.views.currentIndex() == 1:
            self._rebuild_sources()
        self._search_changed(self.search.text())
        self._paint_keyboard()
        self._update_footer()
        if self._highlight_chord and self._highlight_stage:
            row = self._apply_highlight_to_rows()
            if row is not None:
                self.list_layout.activate()
                self.list_scroll.ensureWidgetVisible(row, 24, 48)
            if self._capturing is None:
                try:
                    parts = hp.chord_parts(self._highlight_chord)
                    self.keyboard.set_pressed(parts.modifiers, parts.key)
                except ValueError:
                    pass
        if rearm is not None:
            row = next((r for r in self._rows if r.action.id == rearm and r.set_btn.isEnabled()), None)
            if row is None:
                self._replacing = ''
                self.capture_hint.hide()
            elif self._replacing:
                self._change_key(row, self._replacing)
            else:
                self.start_capture(row)

    def _banner(self) -> None:
        if not self._profiles:
            text = ("Setting hotkeys here needs the Nexus gear framework. Install it from Settings, under GearSwap "
                    "framework. Until then you can look through the keys the game, Windower and your job files "
                    "already use.")
        elif self._file_problem:
            text = (f"Your hotkeys file can't be changed here: {self._file_problem} You can still look through "
                    "your keys.")
        elif self.job():
            text = f"Changes made while {self.job()} is picked apply to {self.job()} only."
        else:
            text = ''
        self.banner.setText(text)
        self.banner_row.setVisible(bool(text))
        self.setup_btn.setVisible(not self._profiles)
        self.footer.setVisible(self.editable())
        self.search.setPlaceholderText("Search actions, keys, files, or any spell, ability or item…"
                                       if self.editable() else "Search actions, keys or files…")

    def _tab_changed(self) -> None:
        tab = self._active_tab()
        source = tab not in ACTION_TABS
        self.views.setCurrentIndex(1 if source else 0)
        self.focus_key = ''
        self._rebuild()

    def _search_changed(self, text: str) -> None:
        needle = (text or '').strip().casefold()
        if self.views.currentIndex() == 1:
            self._filter_sources()
            return
        visible_titles = set()
        for row in self._rows:
            show = not needle or needle in row.search_text()
            row.setVisible(show)
            if show:
                visible_titles.add(id(row.section_title))
        for row in self._rows:
            row.section_title.setVisible(id(row.section_title) in visible_titles)
        my_shown = not needle or id(self.my_title) in visible_titles
        self.my_title.setVisible(my_shown)
        self.my_footer.setVisible(my_shown)
        self._game_timer.start()

    # ---- My actions and the game's list (H5 + S41/S42) ---------------------------------------------------------
    def _profile_meta(self) -> tuple[dict, tuple]:
        """Lazily read mode_order and enchantment.allowed_items for the active profile (cached per profile)."""
        cached = getattr(self, '_profile_meta_cache', None)
        if cached is not None:
            return cached
        mode_orders, enchant_items = {}, ()
        prof = self._profile
        if prof is not None:
            try:
                expected = {'profile_id': prof.profile_id, 'character': prof.character, 'server': prof.server}
                result = self._reader(prof.profile_dir, expected) or {}
                resp = result.get('response') or {}
                if resp.get('ok'):
                    mode_orders = {job: dict((data or {}).get('mode_order') or {})
                                   for job, data in (resp.get('jobs') or {}).items()}
                    allowed = ((resp.get('features') or {}).get('enchantment') or {}).get('allowed_items') or ()
                    names, items_map = [], None
                    for entry in allowed:
                        if isinstance(entry, str):
                            names.append(entry)
                            continue
                        if items_map is None:
                            try:
                                from ...core import item_res
                                items_map = item_res.items(self.ctx.windower_dir) or {}
                            except (OSError, ValueError):
                                items_map = {}
                        item = items_map.get(entry)
                        if item is not None and getattr(item, 'en', ''):
                            names.append(item.en)
                    enchant_items = tuple(dict.fromkeys(names))
            except Exception:
                pass
        self._profile_meta_cache = (mode_orders, enchant_items)
        return mode_orders, enchant_items

    def _extra_framework_actions(self) -> tuple:
        windower = self.ctx.windower_dir or ''
        features = framework_read.installed_features(windower)
        char = self._profile.character if self._profile else ''
        job = self.job()
        mode_orders, enchant_items = self._profile_meta()
        if job:
            mode_order = mode_orders.get(job.upper())
        else:
            merged: dict[str, list] = {}
            for job_modes in mode_orders.values():
                for mode, values in (job_modes or {}).items():
                    bucket = merged.setdefault(mode, [])
                    for v in values or ():
                        if v not in bucket:
                            bucket.append(v)
            mode_order = merged
        unpack_items = (g13_actions.unpack_item_names(windower, self.ctx.character_inventory(char))
                        if 'unpack' in features else ())
        return hc.framework_hotkey_actions(
            windower,
            features=features,
            mode_order=mode_order,
            enchant_items=enchant_items,
            unpack_items=unpack_items,
            character_name=char,
            main_job=job,
        )

    def catalog(self) -> tuple:
        try:
            return hc.game_actions(self.ctx.windower_dir or '')
        except (OSError, ValueError):
            return ()

    def _fill_game_results(self) -> None:
        """Search hits from the game's spells, abilities, weapon skills, items, and framework shortcuts."""
        for row in self._game_rows:
            _drop(row)
        self._game_rows = []
        needle = self.search.text().strip()
        if len(needle) >= 2 and self.editable() and self.views.currentIndex() == 0:
            pool = self._extra_framework_actions() + self.catalog()
            hits = hc.search(pool, needle, self.job(), GAME_RESULTS_LIMIT)
        else:
            hits = []
        listed = {r.action.id for r in self._rows}
        for hit in hits:
            row = GameRow(self, hit, in_list=hc.as_hotkey_action(hit).id in listed)
            self.game_layout.addWidget(row)
            self._game_rows.append(row)
        more = f" (first {GAME_RESULTS_LIMIT})" if len(hits) == GAME_RESULTS_LIMIT else ""
        self.game_title.setText("From the game" + more)
        self.game_title.setVisible(bool(hits))
        self.game_host.setVisible(bool(hits))

    def add_game_action(self, game_action: hc.GameAction, target: str = '') -> None:
        """Put a game action in My actions (unless it's listed already) and ask for its key."""
        if not self.editable():
            return
        action = hc.as_hotkey_action(game_action, target)
        listed = any(r.action.id == action.id for r in self._rows)
        addon = action_addons.addon_needed(action)
        character = self._profile.character if self._profile else ''
        if addon and character and not action_addons.addon_ticked(
                addon, character, store=self.ctx.addon_chars, windower_dir=self.ctx.windower_dir):
            message = f'Load {addon} on {character} too?'
            if addon.casefold() not in g13_actions.installed_addons(self.ctx.windower_dir):
                message += f'\n\nInstall {addon} in Windower before using this hotkey.'
            if QMessageBox.question(self, f'Needs {addon}', message,
                                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
                action_addons.tick_addon(addon, character, store=self.ctx.addon_chars)
        self.remember_action(action)
        if not listed:
            self._rebuild()
        row = next((r for r in self._rows if r.action.id == action.id), None)
        if row is None:
            return
        if row.isHidden():
            self.search.clear()
        self.list_layout.activate()
        self.list_scroll.ensureWidgetVisible(row)
        QTimer.singleShot(0, lambda r=row: r in self._rows and self.list_scroll.ensureWidgetVisible(r))
        self.start_capture(row)

    def _is_builtin(self, action: hp.HotkeyAction) -> bool:
        return any(a.id == action.id for a in hp.BUILTIN_ACTIONS)

    def _load_my_actions(self) -> list:
        """This profile's kept My actions, from the app settings (actions with no key yet stay listed)."""
        pid = self._profile.profile_id if self._profile else ''
        stored = self.ctx.settings.get(_SETTING_MY_ACTIONS) or {}
        out, seen = [], set()
        for item in (stored.get(pid) or []) if isinstance(stored, dict) else []:
            try:
                command, args = str(item['command']), tuple(str(a) for a in item.get('args') or ())
            except (TypeError, KeyError, AttributeError):
                continue
            action = hp.describe(hp.HotkeyEntry(command, args))
            if command and action.id not in seen and action.id != 'remove':
                out.append(action)
                seen.add(action.id)
        return out

    def _save_my_actions(self) -> None:
        if not self._profile:
            return
        stored = dict(self.ctx.settings.get(_SETTING_MY_ACTIONS) or {})
        stored[self._profile.profile_id] = [{'command': a.command, 'args': list(a.args)} for a in self._added]
        if not stored[self._profile.profile_id]:
            del stored[self._profile.profile_id]
        self.ctx.settings.set(_SETTING_MY_ACTIONS, stored)

    def remember_action(self, action: hp.HotkeyAction) -> None:
        """Keep this action in My actions for this profile, with or without a key, across restarts."""
        if self._is_builtin(action) or any(a.id == action.id for a in self._added):
            return
        self._added.append(action)
        self._save_my_actions()

    def forget_action(self, action: hp.HotkeyAction) -> None:
        """Take an action with no key off My actions (the Remove button on its row)."""
        self._added = [a for a in self._added if a.id != action.id]
        self._save_my_actions()
        self._rebuild()
        self.status(f"Removed {action.name} from My actions.")

    def open_add_action(self) -> None:
        windower = self.ctx.windower_dir
        char = self._profile.character if self._profile else ''
        unpack_items = (g13_actions.unpack_item_names(windower, self.ctx.character_inventory(char))
                        if 'unpack' in framework_read.installed_features(windower) else None)
        job = self.job()
        extra = self._extra_framework_actions()
        dialog = AddActionDialog(self, self.catalog(), job, sub_job=self._live_sub_job(job),
                                 unpack_items=unpack_items, windower_dir=windower,
                                 extra_actions=extra, character_name=char)
        theme.title_bar(dialog)
        if dialog.exec() == QDialog.Accepted and dialog.result_action:
            found, target = dialog.result_action
            self.add_game_action(found, target)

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
        game = self.game_overrides()
        states, tips = {}, {}
        scanned = hp.scanned_by_key(self.nexus_rivals())
        prefix = ''.join(f'{m.capitalize()}+' for m in LAYER_MODS if m in layer)
        for chord, r in resolved.items():
            parts = hp.chord_parts(chord)
            if parts.modifiers != layer:
                continue
            states[parts.key] = 'conflict' if chord in conflicts else 'mine'
            tips[parts.key] = f'{hp.chord_display(chord)}: {hp.describe(r.entry).name}'
            if chord in conflicts:
                tips[parts.key] += '\nAlso used by: ' + '; '.join(conflicts[chord].clashes)
            if chord in game:
                tips[parts.key] += "\nOverrides FFXI's built-in key: " + '; '.join(game[chord])
        for norm, rows in scanned.items():
            markers, base = hotkeys.split_hotkey(norm)
            mods = {part.lower() for part in markers}
            if mods != set(layer):
                continue
            name = self._scan_key_name(base)
            if not name or name in states:
                continue
            states[name] = 'game'
            tips[name] = f'{prefix}{base.title()}: ' + '; '.join(
                f"{e.get('system', '')}: {e.get('action', '')}" for e in rows[:3])
        self.keyboard.set_states(states)
        self.keyboard.set_tooltips(tips)

    @staticmethod
    def _scan_key_name(base: str) -> str:
        low = base.lower()
        return {'escape': 'escape', 'delete': 'delete', 'insert': 'insert'}.get(low, low)

    def _virtual_key(self, name: str) -> None:
        if self._capturing is not None:
            if self._replacing:           # "Change key…": the clicked key replaces the old one
                self._finish_change(self._capturing, self._replacing, self.layer(), name)
            else:
                self.finish_capture(self._capturing, self.layer(), name)
            return
        chord = hp.make_chord(self.layer(), name)
        row = next((r for r in self._rows if chord in r.chords), None)
        if row is not None:
            self.list_scroll.ensureWidgetVisible(row)
            self.status(f"{hp.chord_display(chord)}: {row.action.name}")
        elif chord:
            found = self._game_keys(hp.chord_norm_key(chord))
            if found:
                self.action_status(f"{hp.chord_display(chord)} is a game key in the reference layout "
                                   f"({found[0]['action'].lower()}). Check your Key Assignment menu.")
            else:
                self.action_status(f'{hp.chord_display(chord)} is free. Click "Set a key" on an action to use it.')

    # ---- jump & highlight from G13 "Also on" chips (T5) ----------------------------------------------------------
    def _apply_highlight_to_rows(self) -> ActionRow | None:
        target = next((r for r in self._rows if self._highlight_chord and self._highlight_chord in r.chords), None)
        for row in self._rows:
            row.set_highlighted(self._highlight_stage if row is target else '')
        return target

    def _scroll_to_chord(self, chord: str) -> None:
        row = next((r for r in self._rows if chord in r.chords), None)
        if row is not None:
            self.list_layout.activate()
            self.list_scroll.ensureWidgetVisible(row, 24, 48)

    def _advance_highlight(self) -> None:
        if self._highlight_stage == 'flash':
            self._highlight_stage = 'soft'
            self._apply_highlight_to_rows()
            self._highlight_timer.start(900)
            return
        self._highlight_chord = ''
        self._highlight_stage = ''
        self._apply_highlight_to_rows()
        if self._capturing is None:
            self.keyboard.set_pressed()

    def focus_binding(self, chord: str, *, profile_id: str = '', job: str = '') -> bool:
        """Jump to an exact Hotkeys.lua chord: select modifier layer, pick key, scroll to row, and flash it."""
        norm = hp.normalize_chord(chord)
        if norm is None:
            return False
        parts = hp.chord_parts(norm)
        if self._capturing is not None:
            self.cancel_capture(self._capturing)
        if not self._scanned and self._profile is None:
            self.refresh()
        if profile_id and (self._profile is None or self._profile.profile_id != profile_id):
            idx = self.profile_combo.findData(profile_id)
            if idx >= 0 and not self.has_unsaved_changes():
                self.profile_combo.setCurrentIndex(idx)

        need_rebuild = not self._rows
        if self.views.currentIndex() != 0 or self._active_tab() != 'All':
            self.tab_buttons['All'].setChecked(True)
            self.views.setCurrentIndex(0)
            need_rebuild = True
        if self.search.text():
            self.search.clear()

        target_job = (job or '').strip().upper()
        if target_job:
            j_idx = self.job_combo.findData(target_job)
            if j_idx >= 0 and self.job_combo.currentIndex() != j_idx:
                self.job_combo.setCurrentIndex(j_idx)
                need_rebuild = False  # currentIndexChanged already rebuilt
        if norm not in self.resolved() and norm in hp.resolve(self._doc, ''):
            if self.job_combo.currentIndex() != 0:
                self.job_combo.setCurrentIndex(0)
                need_rebuild = False
        if need_rebuild:
            self._rebuild()

        for mod, btn in self.layer_buttons.items():
            btn.blockSignals(True)
            btn.setChecked(mod in parts.modifiers)
            btn.blockSignals(False)
        self._layer_changed()
        self.keyboard.set_pressed(parts.modifiers, parts.key)
        self.focus_key = norm

        self._highlight_chord = norm
        self._highlight_stage = 'flash'
        row = self._apply_highlight_to_rows()
        self._highlight_timer.start(900)
        if row is not None:
            self.list_layout.activate()
            self.list_scroll.ensureWidgetVisible(row, 24, 48)
            self._scroll_timer.start(0)
            self.status(f"{hp.chord_display(norm)}: {row.action.name}")
            return True
        self.status(hp.chord_display(norm))
        return False

    # ---- capture -------------------------------------------------------------------------------------------------
    def start_capture(self, row: ActionRow) -> None:
        if not self.editable():
            return
        if self._capturing is not None and self._capturing is not row:
            self.cancel_capture(self._capturing)
        self.clear_action_status()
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
        self._replacing = ''
        row.set_btn.arm(False)
        self.capture_hint.hide()
        self.clear_action_status()
        self.keyboard.set_pressed()
        QTimer.singleShot(0, self._rebuild)     # fresh rows (drops any "Change key" handler); not inside the event

    def finish_capture(self, row: ActionRow, mods, key) -> None:
        chord = hp.make_chord(mods, key)
        self.keyboard.set_pressed(mods, key)
        if chord is None:
            self.action_status(f"{(key or 'That key').upper() if len(key or '') == 1 else key} can't be used for a "
                        "hotkey. Try a letter, number, F-key or numpad key.")
            return
        row.set_btn.arm(False)
        self._capturing = None
        self.capture_hint.hide()
        self.assign(row.action, chord)

    def assign(self, action: hp.HotkeyAction, chord: str, *, replace_chord: str = '', job=None) -> bool:
        """Put `chord` on `action` (asking first when the key is already used). Returns True when staged.
        `job` defaults to the job picker; a move from a job file passes that file's job ('' = all jobs)."""
        job = self.job() if job is None else job
        resolved = hp.resolve(self._doc, job)
        current = resolved.get(chord)
        if current and current.entry.same_action(action.command, action.args) \
                and not current.entry.target_character:
            self._rebuild()
            return False
        clashes = []
        if current:
            clashes.append(f"Nexus: {hp.describe(current.entry).name} (this key moves to the new action)")
        norm = hp.chord_norm_key(chord)
        for other, r in resolved.items():
            if other != chord and hp.chord_norm_key(other) == norm:
                clashes.append(f"Nexus: {hp.describe(r.entry).name}")
        for e in self.nexus_rivals():
            if not e.get('inactive') and (e.get('norm_key') or '').upper() == norm:
                if e.get('base_game'):
                    clashes.append(_game_warning(e))
                else:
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
        if replace_chord:
            # A staged move whose action gets a new key follows it, so undoing the move takes it off that key.
            # Only the newest such move: it's the one whose action was on the key (older ones sit under it).
            moved = self._moves_at()
            owners = [eid for eid, (_e, plan, _prev) in self._pending.items()
                      if plan.job == job and moved.get(eid, plan.chord) == replace_chord
                      and entry.same_as(plan.entry)]
            if owners:
                moved[owners[-1]] = chord
                # Older moves still on the old key sat under this one: the newest of them shows there again,
                # so cancelling moves later in any order can still hand the key back down to what was first.
                under = [eid for eid, (_e, plan, _prev) in self._pending.items()
                         if plan.job == job and moved.get(eid, plan.chord) == replace_chord]
                if under and replace_chord not in self._doc.scope(job):
                    self._doc = hp.set_key(self._doc, replace_chord, self._pending[under[-1]][1].entry, job=job)
        self.keyboard.set_pressed()
        self._rebuild()
        self.action_status(f"{hp.chord_display(chord)} → {action.name}. Press Apply to use it.")
        return True

    def _confirm_clash(self, key: str, clashes: list) -> bool:
        box = QMessageBox(self)
        box.setWindowTitle("Key already used")
        box.setIcon(QMessageBox.NoIcon)
        box.setText(f"{key} is already used by:\n\n" + "\n".join(f"• {c}" for c in clashes))
        use = box.addButton("Use it anyway", QMessageBox.AcceptRole)
        cancel = box.addButton("Pick another", QMessageBox.RejectRole)
        box.setDefaultButton(cancel)
        box.show()
        theme.title_bar(box)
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
        self._replacing = ''
        self.capture_hint.hide()
        self.assign(row.action, chord, replace_chord=old_chord)

    def remove_key(self, action: hp.HotkeyAction, chord: str) -> None:
        self.remember_action(action)      # a spell you take the key off stays in My actions, ready for a new key
        self._doc = self._remove_from(self._doc, chord, action, self.job())
        self._rebuild()
        self.action_status(f"Removed {hp.chord_display(chord)} from {action.name}. Press Apply to save.")

    # ---- apply / revert ------------------------------------------------------------------------------------------
    def _update_footer(self) -> None:
        n = self.change_count()
        self.changes_label.setText("No changes" if not n else
                                   f"{n} change{'s' if n != 1 else ''} not applied yet")
        self.apply_btn.setEnabled(bool(n) and self.editable())
        self.revert_btn.setEnabled(bool(n))

    def has_unsaved_changes(self) -> bool:
        return bool(self.changes()) or bool(self._pending)

    def confirm_discard(self, discard: bool = True) -> bool:
        """Ask before unapplied changes are lost (another profile, closing the app). True to go ahead.
        `discard=False` only asks: the caller drops the changes once every question has said go ahead."""
        if not self.has_unsaved_changes():
            return True
        n = self.change_count()
        box = QMessageBox(self)
        box.setWindowTitle("Hotkeys not applied")
        box.setIcon(QMessageBox.NoIcon)
        box.setText("1 hotkey change hasn't been applied. Discard it?" if n == 1 else
                    f"{n} hotkey changes haven't been applied. Discard them?")
        discard_btn = box.addButton("Discard", QMessageBox.DestructiveRole)
        keep = box.addButton("Keep editing", QMessageBox.RejectRole)
        box.setDefaultButton(keep)        # Enter or a stray click must never throw changes away
        box.show()
        theme.title_bar(box)
        box.exec()
        if box.clickedButton() is not discard_btn:
            return False
        if discard:
            self._doc, self._pending = self._saved.copy(), {}
        return True

    def _open_settings(self) -> None:
        win = self.window()
        if hasattr(win, "show_page"):
            win.show_page("settings")

    def revert(self) -> None:
        self._doc = self._saved.copy()
        self._pending = {}
        self._profile_picked()           # re-reads Hotkeys.lua, so an edit made outside the app shows up
        self.status("Hotkey changes undone.")

    def apply(self) -> None:
        if not self.editable() or not self.change_count():
            return
        # A file can change after a move was staged. Check each moved line again now, before the Nexus key is
        # saved: otherwise both the Nexus key and the old line would stay set.
        stale = [entry for entry, _plan, _prev in list(self._pending.values())
                 if not hotkeys.can_disable_bind(entry, fresh=True)]
        if stale:
            # Newest first: two moves onto the same key each remember the key before them, so undoing them in
            # reverse puts back what Nexus had before either.
            for entry in reversed(stale):
                self._unstage_move(entry)
            self._rebuild()
            self.info("Hotkeys not saved",
                      "These lines changed after you chose Move, so Nexus can't turn them off any more: " +
                      ", ".join(_key_text(e) for e in stale) + ". Those moves were undone and they stay in "
                      "their files. Nothing has been saved yet: check your changes and press Apply again.")
            self.rescan()
            return
        # The old line can still hold the same bind while the file around it changed (a copy pasted above it,
        # say, so the copy now sits on its old line). If any moved line's file changed since the last scan, scan
        # again now and match the moves the same way a refresh does, before anything is saved.
        if any(e.get('source_digest') is not None
               and hotkeys.source_digest_now(e.get('source_file') or '') != e.get('source_digest')
               for e, _plan, _prev in self._pending.values()):
            undone = self._scan_done(hotkeys.scan_all_hotkeys_and_conflicts(self.ctx.windower_dir))
            if undone:
                self.info("Hotkeys not saved",
                          "These lines changed in their files after you chose Move, so Nexus can't be sure which "
                          "line to turn off: " + ", ".join(_key_text(e) for e in undone) + ". Those moves were "
                          "undone and they stay in their files. Nothing has been saved yet: check your changes "
                          "and press Apply again.")
                return
        profile = self._profile
        message = ''
        if self.changes():
            plan = hp.plan_hotkeys_save(profile, self._doc, install_dir=self.ctx.data_dir,
                                        windower_dir=self.ctx.windower_dir, server=profile.server,
                                        reader=self._reader, base=self._saved)
            if isinstance(plan, Refusal):
                self.info("Hotkeys not saved", plan.reason)
                return
            try:
                hp.commit_hotkeys_save(plan, os.path.join(self.ctx.data_dir, 'framework_journal'),
                                       reader=self._reader)
            except (WriterRefused, WriteFailed) as error:
                self.info("Hotkeys not saved", str(error))
                return
            self._saved, self._doc = plan.doc.copy(), plan.doc.copy()
            message = hp.apply_live(self.ctx.bridge, profile, plan.revisions_after)
        move_message, needs_review = self._finish_moves()
        message = ' '.join(filter(None, [message, move_message]))
        self._rebuild()
        if needs_review:
            self.action_status(message)
        else:
            self.status(message)

    def _finish_moves(self) -> tuple[str, bool]:
        """After the Nexus keys are saved: turn off each moved line in its file (a backup is kept). No unbind is
        sent: Nexus has just bound the same key, and an unbind would take its key away again."""
        if not self._pending:
            return '', False
        done, changed, unsaved, kept = [], [], [], []
        digests = {}                     # file -> its fingerprint after this Apply's own edit of it
        for entry, plan, _prev in self._pending.values():
            # Only turn a line off while the saved Nexus keys still run its action (in that scope, on any key):
            # a later Move or edit that took its key over means this line is the only place it still works.
            saved = hp.resolve(self._saved, plan.job).values()
            if not any(r.entry.same_as(plan.entry) for r in saved):
                kept.append(entry)
                continue
            # The file must still be what Apply checked (or what this Apply itself just wrote): an edit made in
            # between means the line may not be that bind any more.
            path = entry.get('source_file') or ''
            try:
                # `digests` takes the fingerprint of the bytes Nexus itself wrote, never a fresh read, so an
                # edit made between two writes to one file is seen as a change, not as Nexus's own output.
                ok = hotkeys.disable_bind(entry, expect_digest=digests.get(path, entry.get('source_digest')),
                                          written=digests)
                (done if ok else changed).append(entry)
            except OSError:              # read-only, open in an editor, no permission
                unsaved.append(entry)
        self._pending = {}
        self._moves_at().clear()
        self.rescan()
        parts = []
        if done:
            parts.append(f"Turned off {len(done)} key{'s' if len(done) != 1 else ''} in your files.")
        if changed:
            parts.append("Couldn't turn off " + ", ".join(_key_text(e) for e in changed) +
                         ": the line changed just now.")
        if unsaved:
            parts.append("Couldn't turn off " + ", ".join(_key_text(e) for e in unsaved) +
                         ": the file couldn't be saved (it may be read-only or open in another program).")
        if changed or unsaved:
            parts.append("Your Nexus hotkey is saved, and the old key in the file still works too until you turn "
                         "it off. Use More ▾ → Open file to check it.")
        if kept:
            parts.append("Left on in their files: " + ", ".join(_key_text(e) for e in kept) +
                         ". Another action took over that Nexus key before Apply, so the file is still the only "
                         "place they work.")
        return ' '.join(parts), bool(changed or unsaved)

    # ---- "Already set by" tabs -----------------------------------------------------------------------------------
    def _source_entries(self, tab: str) -> list:
        return [e for e in self.entries if hs.tab_of(e) == tab]

    def _nexus_on_key(self) -> dict:
        """scanner key ('CTRL+F12') -> names of Nexus hotkeys on it for the current job pick."""
        out = {}
        for chord, r in self.resolved().items():
            out.setdefault(hp.chord_norm_key(chord), []).append(hp.describe(r.entry).name)
        return out

    def _bind_notes(self, entry: dict, nexus: dict, scanned=None) -> tuple:
        """(plain notes, is a conflict) for one scanned bind."""
        if entry.get('inactive'):
            return [], False
        notes, conflict = [], False
        norm = (entry.get('norm_key') or '').upper()
        if hs.entry_id(entry) in self._pending:
            plan = self._pending[hs.entry_id(entry)][1]
            notes.append(f"Moves to Nexus hotkeys ({plan.scope_words}) when you press Apply. The line in the file "
                         "is turned off then, and a backup copy is kept.")
            return notes, False
        library = hs.is_library(entry)
        if scanned is None:
            scanned = hp.scanned_by_key(self.active_entries())
        peers = scanned.get(norm, ())
        for name in nexus.get(norm, ()):
            if entry.get('base_game'):
                notes.append(f'Your Nexus hotkey "{name}" can take over this game key while chat is closed.')
                continue
            if library:
                notes.append(f"Your Nexus hotkey \"{name}\" uses this key too. That's fine on Nexus jobs: they "
                             "don't load this library.")
                continue
            notes.append(f"Your Nexus hotkey \"{name}\" uses this key too. While the chat box is closed, the one "
                         "set last wins.")
            conflict = True
        for other in peers:
            if hotkeys._is_base_game_override(other, entry):
                notes.append(f"{hs.source_info(other).group} can take over this game key. {hs.plain_action(other)}")
            elif hotkeys._is_base_game_override(entry, other):
                notes.append(f"This key can take over the FFXI shortcut ({other['action'].lower()}).")
        rivals = [g for g in peers if g is not entry and g.get('system') != entry.get('system')
                  and hotkeys._can_load_together(entry, g)]
        for g in rivals:
            notes.append(f"Also set by {hs.source_info(g).group}: {hs.plain_action(g)}")
            conflict = True
        return notes, conflict

    def _rebuild_sources(self) -> None:
        self._reveal_gen += 1                     # rows from the last pass are about to go
        while self.binds_layout.count():
            item = self.binds_layout.takeAt(0)
            if item.widget():
                _drop(item.widget())
        self._bind_rows = []
        tab = self._active_tab()
        if tab not in SOURCE_TABS:
            return
        entries = self._source_entries(tab)
        unloaded = sum(1 for e in entries if e.get('inactive'))
        self.show_unloaded.setVisible(bool(unloaded))
        self.show_unloaded.setText(f"Show files GearSwap never loads ({unloaded} keys)")
        if not self.show_unloaded.isChecked():
            entries = [e for e in entries if not e.get('inactive')]
        nexus = self._nexus_on_key()
        scanned = hp.scanned_by_key(self.active_entries())
        jobs = self._profile.jobs if self._profile else ()
        groups = {}
        for e in entries:
            groups.setdefault(hs.source_info(e), []).append(e)
        conflict_keys = set()
        for info in sorted(groups, key=lambda i: (i.order, i.group.casefold())):
            title = widgets.label(info.group, "SectionTitle")
            explain = widgets.label(info.explain, "Caption", wrap=True)
            self.binds_layout.addWidget(title)
            self.binds_layout.addWidget(explain)
            section = (title, explain)
            for e in sorted(groups[info], key=lambda e: (_key_text(e), e.get('line_num') or 0)):
                notes, conflict = self._bind_notes(e, nexus, scanned)
                if conflict:
                    conflict_keys.add((e.get('norm_key') or '').upper())
                pending = hs.entry_id(e) in self._pending
                plan, _why = hs.plan_move(e, jobs)
                path = (e.get('source_file') or '').lower()
                row = BindRow(self, e, notes=notes, conflict=conflict, pending=pending, movable=plan is not None,
                              editable=bool(e.get('editable_file')) and path.endswith(('.lua', '.txt')),
                              can_edit_profile=self.editable())
                row.section = section
                self.binds_layout.addWidget(row)
                self._bind_rows.append(row)
        if not self._bind_rows:
            self.binds_layout.addWidget(widgets.label("Nothing here sets a key." if self._scanned and
                                                      self.entries else "Looking for keys…", "Caption"))
        self.binds_layout.addStretch(1)
        self._build_summary(sorted(conflict_keys))
        self._filter_sources()

    def _build_summary(self, keys: list) -> None:
        """One clickable chip per key with a conflict on this tab: click to see just that key."""
        while self.summary_row.count():
            item = self.summary_row.takeAt(0)
            if item.widget():
                _drop(item.widget())
        if not keys:
            self.summary_row.addWidget(widgets.label("No conflicts here: each of these keys does one thing.",
                                                     "Caption"))
        else:
            self.summary_row.addWidget(widgets.label("Keys that do two things:", "Caption"))
            for key in keys:
                chip = widgets.pill(_key_text({'norm_key': key}), "warning", clickable=True)
                chip.setCheckable(True)
                chip.setChecked(key == self.focus_key)
                chip.clicked.connect(lambda _c=False, k=key: self._focus_key(k))
                self.summary_row.addWidget(chip)
            if self.focus_key:
                self.summary_row.addWidget(widgets.button("Show all", "ghost", lambda: self._focus_key("")))
        self.summary_row.addStretch(1)

    def _focus_key(self, key: str) -> None:
        self.focus_key = '' if key == self.focus_key else key
        self._rebuild_sources()

    # Showing a few hundred rows at once takes over a second on Windows (each row's first show lays it out). On
    # a page the player can see, the first screenful appears at once and the rest follow a chunk per event-loop
    # turn, so the list is usable straight away. Every row exists from the start; only showing is spread out.
    FIRST_ROWS = 12
    ROWS_PER_TURN = 24

    def _filter_sources(self) -> None:
        wanted = []
        for row in self._bind_rows:
            if self._row_wanted(row):
                wanted.append(row)
            else:
                row.setVisible(False)
        self._reveal_gen += 1
        gradual = self.isVisible() and len(wanted) > self.FIRST_ROWS
        now, later = (wanted[:self.FIRST_ROWS], wanted[self.FIRST_ROWS:]) if gradual else (wanted, [])
        for row in later:
            row.setVisible(False)
        showing = {id(row.section) for row in now}
        sections = {id(row.section): row.section for row in self._bind_rows}     # each section once
        for sid, section in sections.items():
            for w in section:
                w.setVisible(sid in showing)
        for row in now:
            row.setVisible(True)
        n = len(wanted)
        self.count.setText(f"{n} key{'s' if n != 1 else ''} shown")
        if later:
            QTimer.singleShot(0, lambda g=self._reveal_gen, rows=later: self._reveal_more(g, rows))

    def _reveal_more(self, gen: int, rows: list) -> None:
        """Shows the next chunk of rows from the filter pass `gen`; a newer pass (search, tab, scan) stops it."""
        if gen != self._reveal_gen:
            return
        chunk, rest = rows[:self.ROWS_PER_TURN], rows[self.ROWS_PER_TURN:]
        for row in chunk:
            if row in self._bind_rows:
                for w in row.section:
                    w.setVisible(True)
                row.setVisible(True)
        if rest:
            QTimer.singleShot(0, lambda: self._reveal_more(gen, rest))

    def sources_settled(self) -> bool:
        """True once every row the current search and key filter want is on screen."""
        return not any(r.isHidden() and self._row_wanted(r) for r in self._bind_rows)

    def _row_wanted(self, row) -> bool:
        needle = self.search.text().strip().casefold()
        return ((not needle or needle in row.search_text()) and
                (not self.focus_key or (row.entry.get('norm_key') or '').upper() == self.focus_key))

    # ---- moving a bind into Nexus --------------------------------------------------------------------------------
    def move_to_nexus(self, entry: dict) -> None:
        if not self.editable():
            return
        plan, why = hs.plan_move(entry, self._profile.jobs)
        if plan is None:
            self.info("Can't move this key", why)
            return
        action = hp.describe(plan.entry)
        name = os.path.basename(entry.get('source_file') or '')
        # The rows the player is looking at now: a scan can land while the question below is open, and the
        # move must keep the evidence (an identical twin, the file's fingerprint) from what was shown.
        shown_rows = getattr(self, 'entries', None)
        staged = self._with_twin(entry, shown_rows)
        if not self.confirm(
                "Move to Nexus hotkeys",
                f"{hp.chord_display(plan.chord)} becomes a Nexus hotkey for {plan.scope_words}:\n\n"
                f"{action.name}: {action.description}\n\n"
                f"When you press Apply, Nexus saves the key and turns off line {entry.get('line_num')} in {name} "
                "(a backup copy is kept). Nothing changes until then." +
                ("\n\nJobs that still use this library's job files lose this key." if hs.is_library(entry) else ""),
                "Move"):
            return
        eid = hs.entry_id(entry)
        if getattr(self, 'entries', None) is not shown_rows:
            # A scan landed while the question was open. Stage only if that bind is still exactly as shown.
            now = next((e for e in self.entries or [] if hs.entry_id(e) == eid), None)
            if now is None or not hs.same_bind_here(entry, now) \
                    or now.get('source_digest') != entry.get('source_digest'):
                self._rebuild()
                self.info("Can't move this key",
                          f"{name} changed while you were choosing, so Nexus can't be sure which line to turn "
                          "off. Nothing was changed. Check the list and choose Move again.")
                return
        current = self._doc.scope(plan.job).get(plan.chord)
        self._pending[eid] = (staged, plan, current)
        self._moves_at().pop(eid, None)
        in_force = hp.resolve(self._doc, plan.job).get(plan.chord)       # an all-jobs key counts for a job too
        if in_force is not None and in_force.entry.same_as(plan.entry):
            self._rebuild()                  # Nexus already does this on that key: only the file line goes
            self.action_status(f"{hp.chord_display(plan.chord)}: the line in {name} is turned off when you press Apply.")
            return
        if not self.assign(action, plan.chord, job=plan.job):
            self._pending.pop(eid, None)
            self._rebuild()

    def _moves_at(self) -> dict:
        """entry_id -> the chord a staged move's action is on now, when Change key moved it off plan.chord."""
        return self.__dict__.setdefault('_moved_to', {})

    def _unstage_move(self, entry: dict) -> None:
        """Drop a staged move and put back whatever Nexus had on that key before. No redraw.
        Moves onto one key form a stack, in the order they were staged. The oldest move still staged on a key
        holds what Nexus had there before any of them (its `prev`); dropping it hands that on to the next one.
        A key shows the newest move still on it; when none is left, what was there first comes back (unless the
        player has given that action a key of its own meanwhile). Only the move's own action is taken off, so a
        later edit of that key by the player stays."""
        eid = hs.entry_id(entry)
        if eid not in self._pending:
            return
        order = list(self._pending)
        idx = order.index(eid)
        _e, plan, prev = self._pending.pop(eid)
        moves_at = self._moves_at()
        at = moves_at.pop(eid, plan.chord)
        job = plan.job

        def same_key(oids):
            return [oid for oid in oids if oid in self._pending and self._pending[oid][1].job == job
                    and self._pending[oid][1].chord == plan.chord]

        def located_at(chord):
            return [oid for oid in order if oid in self._pending and self._pending[oid][1].job == job
                    and moves_at.get(oid, self._pending[oid][1].chord) == chord]

        earlier, later = same_key(order[:idx]), same_key(order[idx + 1:])
        base = self._pending[earlier[0]][2] if earlier else prev
        if not earlier and later:            # this move held what was on the key first: the next one does now
            o_entry, o_plan, _o_prev = self._pending[later[0]]
            self._pending[later[0]] = (o_entry, o_plan, prev)
        now = self._doc.scope(job).get(at)
        if now is None or not now.same_as(plan.entry):
            return                           # the player changed this key since: leave it as it is
        holders = located_at(at)
        if holders:
            self._doc = hp.set_key(self._doc, at, self._pending[holders[-1]][1].entry, job=job)
            return
        doc = hp.clear_key(self._doc, at, job=job)
        scope = doc.scope(job)
        if base is not None and plan.chord not in scope and not located_at(plan.chord) \
                and not any(v.same_as(base) for v in scope.values()):
            doc = hp.set_key(doc, plan.chord, base, job=job)
        self._doc = doc

    def keep_here(self, entry: dict) -> None:
        """Undo a staged move: drop it, and put back whatever Nexus had on that key before."""
        if hs.entry_id(entry) not in self._pending:
            return
        self._unstage_move(entry)
        self._rebuild()
        self.status(f"{_key_text(entry)} stays in {os.path.basename(entry.get('source_file') or '')}.")

    # ---- binds in files: open, change key, turn off (immediate, with a backup) -----------------------------------
    def bind_menu(self, row: BindRow) -> None:
        e = row.entry
        menu = QMenu(self)
        menu.addAction("Open file", lambda: self._open_file(e))
        menu.addAction("Change key…", lambda: self._rebind(e))
        menu.addSeparator()
        menu.addAction("Turn off", lambda: self._disable(e))
        menu.exec(self.cursor().pos())

    def _open_file(self, e: dict) -> None:
        try:
            self.ctx.edit_file(e.get("source_file", ""))
        except OSError as error:
            self.status(f"Couldn't open file: {error}")

    def _rebind(self, e: dict) -> None:
        new_key, ok = QInputDialog.getText(self, "Change key", f"New key for \"{hs.plain_action(e)}\"\n"
                                           "(for example Ctrl+F7 or Alt+7):")
        if ok and new_key.strip():
            norm = hotkeys.normalize_hotkey_string(new_key)
            game = self._game_keys(norm) if norm != e.get('norm_key') else []
            if game and not self._confirm_clash(_key_text(game[0]), [_game_warning(entry) for entry in game]):
                return
            if hotkeys.rebind(e, new_key.strip()):
                self.ctx.bridge.send(f"CMD|unbind {hotkeys.to_windower_bind_key(e['norm_key'])}")
                self.action_status(f"Moved to {new_key.strip()}. It works in game after the file reloads (//gs r for job "
                            "files, or restart the game).")
                self.rescan()
            else:
                self.info("Couldn't change that key", "The line has changed since the last look. Use More ▾ → "
                                                       "Open file to check it.")

    def _disable(self, e: dict) -> None:
        name = os.path.basename(e.get('source_file') or '')
        if not self.confirm("Turn off key", f"Turn off {_key_text(e)} ({hs.plain_action(e)})?\n\nThis turns off "
                                            f"its bind on line {e.get('line_num')} in {name}. A backup copy is kept.",
                            "Turn off"):
            return
        if hotkeys.disable_bind(e):
            self.ctx.bridge.send(f"CMD|unbind {hotkeys.to_windower_bind_key(e['norm_key'])}")
            self.status(f"Turned off {_key_text(e)}.")
            self.rescan()
        else:
            self.info("Couldn't turn off that key",
                      "Nothing was changed. Either the line changed since the last look, or this bind sits inside "
                      "other code (for example an if line) and can't be turned off on its own without breaking "
                      "the file. Use More ▾ → Open file to change it by hand.")
