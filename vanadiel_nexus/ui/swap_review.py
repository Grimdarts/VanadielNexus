"""Review changes… (DT3, design D3/D23/D40/D41/D48): every staged slot change of one set, then the copy buttons.

    Review changes · Idle.Standard
    ┌────────────────────────────────────────────────────────────────┐
    │ Head: Hashishin Kavuk +2 → Hashishin Kavuk +3          [Copy] │
    │   BLU.lua, line 12 · replace this slot's line                  │
    │   Also changes: Idle.Town                                      │
    │ Ring 1: … → …  ⚠ GearSwap may equip another copy (2 owned…)   │
    ├ Not included ──────────────────────────────────────────────────┤
    │ Feet: Copy no longer found. Choose another copy or remove it.  │
    └────────────────────────────────────────────────────────────────┘
    How to paste: …                     [Copy changes] [Copy full set]  [Close]

"Apply…" on each change appears only for a Nexus framework profile (D3, B8: one slot per apply, with a preview);
sandbox reads always copy. Copying never
marks a swap applied: the swaps clear by themselves when a re-read finds them in the Lua (D23, DT6).
"""
import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QApplication, QDialog, QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout,
                               QWidget)

from . import theme, widgets
from .equip_grid import SLOT_LABELS


def _short(path: str) -> str:
    return path[5:] if path.startswith('sets.') else path


def change_title(target) -> str:
    old = 'Not set' if not target.old_name else 'Unequip' if target.old_name == 'empty' else target.old_name
    return f'{SLOT_LABELS.get(target.slot, target.slot)}: {old} → {target.new_name}'


def where(target) -> str:
    action = "replace this slot's line" if target.mode == 'replace' else "add a line inside the set"
    if target.location.verified:
        return f'{os.path.basename(target.location.file)}, line {target.location.line} · {action}'
    return f'Location ambiguous: search your files for {_short(target.path)} · {action}'


class SwapReview(QDialog):
    """The review for one set's staged swaps. `copied(text)` reports the finish line for the page's status bar."""
    copied = Signal(str)

    def __init__(self, plan, excluded=(), parent=None, apply_file: str = '', apply_change=None, apply_all=None):
        super().__init__(parent)
        self.plan = plan
        self.apply_change = apply_change   # Nexus framework profile (B8): callable(target) writes one change
        self.apply_all = apply_all         # S26: callable(targets) writes every change in one preview
        self.setWindowTitle(f'Review changes · {_short(plan.set_path)}')
        self.setMinimumWidth(560)
        clashing = plan.conflicts
        self.rows = []          # (target, title label, Copy button or None)
        self.excluded_rows = [] # label text per change not included
        self.apply_buttons = [] # (target, "Apply…" button), framework profiles only

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 12)
        outer.setSpacing(8)
        count = len(plan.targets)
        outer.addWidget(widgets.label(f"{count} change{'' if count == 1 else 's'} to "
                                      f"{_short(plan.set_path)} · nothing is saved yet", 'SectionTitle'))
        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(10)
        separate = {id(t) for t in plan.full_set.separate}
        for target in plan.targets:
            row = QFrame()
            rl = QVBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(2)
            top = QHBoxLayout()
            title = QLabel(change_title(target))
            title.setTextFormat(Qt.PlainText)
            title.setWordWrap(True)
            top.addWidget(title, 1)
            copy = None
            if apply_change is not None and not target.blocked_reason:
                apply = widgets.button('Apply…', '', lambda _=False, t=target: self.apply_change(t))
                apply.setAccessibleName(f'Apply {change_title(target)} to the file')
                apply.setToolTip('Preview this one change, then write it to your Nexus profile (a backup is kept)')
                top.addWidget(apply, 0, Qt.AlignTop)
                self.apply_buttons.append((target, apply))
            if target.snippet and not target.blocked_reason and apply_change is None:
                copy = widgets.button('Copy', 'ghost', lambda _=False, t=target: self._copy_one(t))
                copy.setAccessibleName(f'Copy {change_title(target)}')
                top.addWidget(copy, 0, Qt.AlignTop)
            rl.addLayout(top)
            lines = [where(target) if apply_change is None else
                     ('Apply replaces this slot in your Nexus profile' if target.mode == 'replace' else
                      'Apply adds this slot to the set in your Nexus profile')]
            heirs = [_short(p) for p in target.affected_sets if p != target.path]
            if target.path != plan.set_path:
                lines.append(f'Changes the base set {_short(target.path)}, not only this one')
            if heirs:
                lines.append('Also changes: ' + ', '.join(heirs))
            if id(target) in separate and apply_change is None:
                lines.append('Not in "Copy full set": copy this change on its own')
            note = widgets.label('\n'.join(lines), 'Caption', wrap=True)
            note.setTextFormat(Qt.PlainText)
            rl.addWidget(note)
            problem = (target.blocked_reason and f"Can't copy: {target.blocked_reason}"
                       or (target.key in clashing and
                           f"Can't copy together: {'both' if len(clashing[target.key]) == 2 else 'these'} change "
                           f"{_short(target.path)} {SLOT_LABELS.get(target.slot, target.slot)} (copy each on its own)")
                       or (target.warning and f'⚠ {target.warning}') or '')
            if problem:
                warn = widgets.label(problem, 'Caption', wrap=True)
                warn.setTextFormat(Qt.PlainText)
                warn.setStyleSheet(f'color: {theme.WARNING};')
                rl.addWidget(warn)
            bl.addWidget(row)
            self.rows.append((target, title, copy))
        if excluded:
            bl.addWidget(widgets.label('Not included', 'SectionTitle'))
            for swap, reason in excluded:
                text = f'{SLOT_LABELS.get(swap.slot, swap.slot)}: {swap.name}. {reason}'
                label = widgets.label(text, 'Caption', wrap=True)
                label.setTextFormat(Qt.PlainText)
                bl.addWidget(label)
                self.excluded_rows.append(text)
        for note_text in plan.notes:
            note = widgets.label(note_text + '.', 'Caption', wrap=True)
            note.setTextFormat(Qt.PlainText)
            bl.addWidget(note)
        bl.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        full = plan.full_set
        self.guide = widgets.label(self._guide(), 'Caption', wrap=True)
        self.guide.setTextFormat(Qt.PlainText)
        outer.addWidget(self.guide)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        copyable = len(plan.copyable_targets)
        # One bright button (D15): Apply for a Nexus file, else "Copy full set" when available, else "Copy changes".
        self.apply_btn = None
        if apply_file:
            self.apply_btn = widgets.button(f'Apply to {apply_file}', 'primary')
        self.changes_btn = widgets.button(f"Copy changes ({copyable})",
                                          '' if (full.available or apply_file) else 'primary', self._copy_changes)
        self.changes_btn.setEnabled(copyable > 0)
        self.full_btn = widgets.button('Copy full set', '' if apply_file else 'primary', self._copy_full)
        self.full_btn.setVisible(full.available)
        self.full_reason = widgets.label('' if full.available else f'Copy full set is off: {full.reason}',
                                         'Caption', wrap=True)
        self.full_reason.setVisible(bool(full.reason) and not full.available)
        if apply_change is not None:   # copy text is written for your own Lua files, not a Nexus profile
            self.changes_btn.setVisible(False)
            self.full_btn.setVisible(False)
            self.full_reason.setVisible(False)
        outer.addWidget(self.full_reason)
        # S26 (owner, 2026-12-12): one preview, one backup for every staged change.
        self.apply_all_btn = None
        appliable = [t for t, _b in self.apply_buttons]
        if apply_all is not None and len(appliable) > 1:
            self.apply_all_btn = widgets.button(f'Apply all ({len(appliable)})…', 'primary',
                                                lambda _=False: self.apply_all(appliable))
            self.apply_all_btn.setToolTip('Preview every change together, then write them all at once '
                                          '(one backup)')
        close = widgets.button('Close', 'ghost', self.reject)
        for button in (self.changes_btn, self.full_btn, self.apply_btn, self.apply_all_btn, close):
            if button is not None:
                buttons.addWidget(button)
        outer.addLayout(buttons)

    def _guide(self) -> str:
        if self.apply_change is not None:
            return ('Apply writes one change, Apply all writes every change, to your Nexus profile after a '
                    'preview, and keeps a backup. Then //gs reload in game. Applied swaps clear once the app reads '
                    'them back.')
        full = self.plan.full_set
        if full.available:
            return (f'How to paste: "Copy full set" copies the whole set with your changes. Open '
                    f'{os.path.basename(full.file)}, select lines {full.first_line}–{full.last_line} and paste over '
                    'them, save, then //gs reload in game. Staged swaps clear once the app reads them back.')
        return ('How to paste: each change is a line with a comment saying where it goes. Paste each line at its '
                'place, save, then //gs reload in game. Staged swaps clear once the app reads them back.')

    def _finish(self, text: str, message: str) -> None:
        QApplication.clipboard().setText(text)
        self.copied.emit(message)
        self.accept()

    def _copy_full(self):
        full = self.plan.full_set
        if full.available:
            self._finish(full.text, f'Copied the full set. Paste it over {_short(self.plan.set_path)} in '
                                    f'{os.path.basename(full.file)} (lines {full.first_line}–{full.last_line}), '
                                    'then //gs reload.')

    def _copy_changes(self):
        n = len(self.plan.copyable_targets)
        if n:
            self._finish(self.plan.text(), f"Copied {n} change{'' if n == 1 else 's'}. Paste them into "
                                           f'{self._files()} in {_short(self.plan.set_path)}, then //gs reload.')

    def _copy_one(self, target):
        self._finish(self.plan.single(target).text(),
                     f'Copied 1 change ({change_title(target)}). Paste it into {self._files([target])}, '
                     'then //gs reload.')

    def _files(self, targets=None) -> str:
        targets = targets if targets is not None else self.plan.copyable_targets
        if targets and all(t.location.verified for t in targets):
            return ', '.join(dict.fromkeys(os.path.basename(t.location.file) for t in targets))
        return 'your Lua file (search the places shown)'
