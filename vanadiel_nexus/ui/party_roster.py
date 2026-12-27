"""Party Roster strip (contract v1.2 §13, S46): one pill per online character when 2–6 boxes are connected.

Clicking a pill switches the character the whole app shows (Inventory, Sets, Guides, Apply Now target).
With zero or one character online the strip is hidden, so a solo player sees no change.

S46 ordering:
- Players can mark one character as Main (always first, starred) via right-click menu or `M` key.
- Non-main characters can be dragged into any order or moved with Alt+Left/Right (and Ctrl/Shift+Left/Right).
- Saved in `settings.json` (`roster_main`, `roster_order`), preserving offline characters between sessions.
- Purely display order: never changes which character is active or where commands go.
"""
from __future__ import annotations

from PySide6.QtCore import QMimeData, QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QDrag, QPainter, QPen
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QMenu, QPushButton

from . import theme, widgets

_MIME_TYPE = "application/x-vn-roster-char"
_MAIN_KEY = "roster_main"
_ORDER_KEY = "roster_order"


def _norm(name: str | None) -> str:
    return str(name or "").strip().casefold()


def _clean_saved_order(raw) -> list[str]:
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for item in raw:
        key = _norm(item)
        if key and key not in seen:
            seen.add(key)
            out.append(key)
    return out


def order_sessions(rows: list[dict], main_char: str = "", saved_order: list[str] | None = None) -> list[dict]:
    """Return `rows` ordered with `main_char` first, then `saved_order`, then remaining rows in connect order."""
    if len(rows) <= 1:
        return list(rows)
    main_key = _norm(main_char)
    rank = {name: idx for idx, name in enumerate(_clean_saved_order(saved_order or []))}
    fallback = len(rank)

    def sort_key(pair: tuple[int, dict]) -> tuple[int, int, int]:
        orig_idx, row = pair
        ckey = _norm(row.get("character"))
        is_main = 0 if (main_key and ckey == main_key) else 1
        return (is_main, rank.get(ckey, fallback), orig_idx)

    return [row for _i, row in sorted(enumerate(rows), key=sort_key)]


def splice_order(saved_order: list[str], online_order: list[str], main_char: str = "") -> list[str]:
    """Update the persisted order for `online_order` while preserving offline characters in their saved slots."""
    saved = _clean_saved_order(saved_order)
    main_key = _norm(main_char)
    online_clean = _clean_saved_order(online_order)
    online_non_main = [c for c in online_clean if c != main_key]
    online_set = set(online_non_main)

    # Keep non-main saved entries; replace the exact slots held by online non-main characters in-place.
    base = [c for c in saved if c != main_key]
    slot_indices = [i for i, c in enumerate(base) if c in online_set]

    result = list(base)
    placed: set[str] = set()
    for slot_idx, char in zip(slot_indices, online_non_main):
        result[slot_idx] = char
        placed.add(char)
    for char in online_non_main:
        if char not in placed:
            result.append(char)

    if main_key:
        result = [main_key] + [c for c in result if c != main_key]
    return result


class _RosterPill(QPushButton):
    """Draggable, keyboard-orderable character pill."""

    def __init__(
        self,
        roster: "PartyRoster",
        *,
        session_id: str,
        character: str,
        text: str,
        is_main: bool,
        is_active: bool,
    ):
        super().__init__(text, roster)
        self._roster = roster
        self.session_id = session_id
        self.character = character
        self.char_key = _norm(character)
        self.is_main = is_main
        self.is_active = is_active
        self._press_pos: QPoint | None = None
        self._dragged = False

        self.setProperty("pill", "true")
        tone = "success" if is_active else ("gold" if is_main else "")
        widgets.set_tone(self, tone)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(26)
        self.setFocusPolicy(Qt.StrongFocus)

        parts = [character]
        if is_main:
            parts.append("Main")
        if is_active:
            parts.append("Active")
        self.setAccessibleName(" · ".join(parts))

        if is_main:
            tip_head = "Main · Showing this character" if is_active else f"Main · Show {character}"
            self.setToolTip(f"{tip_head} (right-click or press M to unmark main)")
        else:
            tip_head = "Showing this character" if is_active else f"Show {character}"
            self.setToolTip(f"{tip_head} (drag or Alt+←/→ to reorder, right-click or M to mark main)")

        self.clicked.connect(self._on_clicked)

    def _on_clicked(self) -> None:
        if self._dragged:
            self._dragged = False
            return
        self._roster.bridge.set_active(self.session_id)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._press_pos = event.position().toPoint()
            self._dragged = False
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if (
            self._press_pos is not None
            and (event.buttons() & Qt.LeftButton)
            and not self.is_main
            and (event.position().toPoint() - self._press_pos).manhattanLength()
            >= QApplication.startDragDistance()
        ):
            self._press_pos = None
            self._dragged = True
            self.setDown(False)
            drag = QDrag(self)
            mime = QMimeData()
            mime.setData(_MIME_TYPE, self.char_key.encode("utf-8"))
            drag.setMimeData(mime)
            pix = self.grab()
            drag.setPixmap(pix)
            drag.setHotSpot(QPoint(pix.width() // 2, pix.height() // 2))
            self._roster._begin_drag()
            try:
                drag.exec(Qt.MoveAction)
            finally:
                self._roster._end_drag()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._press_pos = None
        super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event) -> None:
        menu = QMenu(self)
        if self.is_main:
            menu.addAction("Remove main mark", lambda: self._roster.set_main(""))
        else:
            menu.addAction("★ Mark as main (always first)", lambda: self._roster.set_main(self.character))
        menu.addSeparator()
        act_left = menu.addAction("Move left (Alt+←)", lambda: self._roster.move_character(self.character, -1))
        act_right = menu.addAction("Move right (Alt+→)", lambda: self._roster.move_character(self.character, 1))
        act_left.setEnabled(self._roster.can_move(self.character, -1))
        act_right.setEnabled(self._roster.can_move(self.character, 1))
        menu.exec(event.globalPos())

    def keyPressEvent(self, event) -> None:
        key = event.key()
        mods = event.modifiers()
        reorder_mod = bool(mods & (Qt.AltModifier | Qt.ControlModifier | Qt.ShiftModifier))
        if key == Qt.Key_Left:
            if reorder_mod:
                self._roster.move_character(self.character, -1, keep_focus=True)
            else:
                self._roster._focus_adjacent(self.char_key, -1)
            event.accept()
            return
        if key == Qt.Key_Right:
            if reorder_mod:
                self._roster.move_character(self.character, 1, keep_focus=True)
            else:
                self._roster._focus_adjacent(self.char_key, 1)
            event.accept()
            return
        if key == Qt.Key_M and not (mods & Qt.AltModifier):
            self._roster.toggle_main(self.character, keep_focus=True)
            event.accept()
            return
        super().keyPressEvent(event)


class PartyRoster(QFrame):
    def __init__(self, bridge, parent=None, *, settings=None):
        super().__init__(parent)
        self.setObjectName("PartyRoster")
        self.bridge = bridge
        self._settings = settings if settings is not None else getattr(bridge, "_addon_settings", None)
        self._mem_main: str = ""
        self._mem_order: list[str] = []
        self._drop_index: int | None = None
        self._dragging = False
        self._refresh_after_drag = False

        self.setAcceptDrops(True)
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(24, 6, 20, 6)
        self._row.setSpacing(8)
        self._pills: list[_RosterPill] = []
        bridge.sessions_changed.connect(self.refresh)
        self.refresh()

    # --- persisted order & main (never alters bridge active character) -------

    def main_character(self) -> str:
        if self._settings is not None:
            return _norm(self._settings.get(_MAIN_KEY))
        return self._mem_main

    def saved_order(self) -> list[str]:
        if self._settings is not None:
            return _clean_saved_order(self._settings.get(_ORDER_KEY))
        return list(self._mem_order)

    def _save_state(self, *, main_char: str | None = None, order: list[str] | None = None) -> None:
        if main_char is not None:
            clean_main = _norm(main_char)
            self._mem_main = clean_main
            if self._settings is not None:
                self._settings.set(_MAIN_KEY, clean_main)
        if order is not None:
            clean_order = _clean_saved_order(order)
            self._mem_order = clean_order
            if self._settings is not None:
                self._settings.set(_ORDER_KEY, clean_order)

    def _displayed_keys(self) -> list[str]:
        return [p.char_key for p in self._pills]

    def _first_movable_index(self) -> int:
        return 1 if (self._pills and self._pills[0].is_main) else 0

    def set_main(self, character: str, *, keep_focus: bool = False, focus_char: str | None = None) -> None:
        """Mark `character` as main (or clear main when empty). Order only: active character stays unchanged."""
        new_main = _norm(character)
        current_online = self._displayed_keys()
        new_order = splice_order(self.saved_order(), current_online, new_main)
        self._save_state(main_char=new_main, order=new_order)
        target_focus = focus_char or (new_main if (keep_focus and new_main) else (self._focused_key() if keep_focus else None))
        self.refresh(focus_char=target_focus)

    def toggle_main(self, character: str, *, keep_focus: bool = False) -> None:
        ckey = _norm(character)
        if ckey and ckey == self.main_character():
            self.set_main("", keep_focus=keep_focus, focus_char=ckey if keep_focus else None)
        else:
            self.set_main(ckey, keep_focus=keep_focus, focus_char=ckey if keep_focus else None)

    def can_move(self, character: str, delta: int) -> bool:
        ckey = _norm(character)
        keys = self._displayed_keys()
        if ckey not in keys:
            return False
        idx = keys.index(ckey)
        low = self._first_movable_index()
        if idx < low:
            return False  # Main stays pinned first.
        target = idx + delta
        return low <= target < len(keys)

    def move_character(self, character: str, delta: int, *, keep_focus: bool = False) -> bool:
        """Move a non-main character left (-1) or right (+1). Order only: active character stays unchanged."""
        ckey = _norm(character)
        if not self.can_move(ckey, delta):
            return False
        keys = self._displayed_keys()
        idx = keys.index(ckey)
        target = idx + delta
        keys[idx], keys[target] = keys[target], keys[idx]
        new_order = splice_order(self.saved_order(), keys, self.main_character())
        self._save_state(order=new_order)
        self.refresh(focus_char=ckey if keep_focus else None)
        return True

    def move_character_to_index(self, character: str, target_index: int, *, keep_focus: bool = False) -> bool:
        """Move a non-main character to `target_index` among displayed pills. Order only."""
        ckey = _norm(character)
        keys = self._displayed_keys()
        if ckey not in keys:
            return False
        low = self._first_movable_index()
        src = keys.index(ckey)
        if src < low:
            return False
        clamped = max(low, min(len(keys) - 1, target_index))
        if clamped == src:
            return False
        keys.pop(src)
        keys.insert(clamped, ckey)
        new_order = splice_order(self.saved_order(), keys, self.main_character())
        self._save_state(order=new_order)
        self.refresh(focus_char=ckey if keep_focus else None)
        return True

    def _focused_key(self) -> str | None:
        for pill in self._pills:
            if pill.hasFocus():
                return pill.char_key
        return None

    def _focus_adjacent(self, char_key: str, delta: int) -> None:
        keys = self._displayed_keys()
        if char_key not in keys:
            return
        nxt = keys.index(char_key) + delta
        if 0 <= nxt < len(self._pills):
            self._pills[nxt].setFocus(Qt.TabFocusReason)

    # --- drag and drop ------------------------------------------------------

    def _drop_slot_for_x(self, x: int) -> int:
        low = self._first_movable_index()
        if not self._pills:
            return 0
        for i in range(low, len(self._pills)):
            if x < self._pills[i].geometry().center().x():
                return i
        return len(self._pills)

    def _begin_drag(self) -> None:
        self._dragging = True
        self._refresh_after_drag = False

    def _end_drag(self) -> None:
        self._dragging = False
        self._clear_drop_indicator()
        if self._refresh_after_drag:
            self._refresh_after_drag = False
            QTimer.singleShot(0, self, self.refresh)

    def _clear_drop_indicator(self) -> None:
        if self._drop_index is not None:
            self._drop_index = None
            self.update()

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasFormat(_MIME_TYPE):
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasFormat(_MIME_TYPE):
            slot = self._drop_slot_for_x(int(event.position().x()))
            if slot != self._drop_index:
                self._drop_index = slot
                self.update()
            event.acceptProposedAction()
            return
        super().dragMoveEvent(event)

    def dragLeaveEvent(self, event) -> None:
        self._clear_drop_indicator()
        super().dragLeaveEvent(event)

    def dropEvent(self, event) -> None:
        if not event.mimeData().hasFormat(_MIME_TYPE):
            super().dropEvent(event)
            return
        ckey = bytes(event.mimeData().data(_MIME_TYPE)).decode("utf-8", errors="ignore").strip()
        slot = self._drop_slot_for_x(int(event.position().x()))
        self._clear_drop_indicator()
        keys = self._displayed_keys()
        if ckey in keys:
            src = keys.index(ckey)
            target = slot - 1 if slot > src else slot
            self.move_character_to_index(ckey, target)
        event.acceptProposedAction()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self._drop_index is None or not self._pills:
            return
        idx = self._drop_index
        if idx <= 0:
            x = self._pills[0].geometry().left() - 4
        elif idx >= len(self._pills):
            x = self._pills[-1].geometry().right() + 4
        else:
            x = (self._pills[idx - 1].geometry().right() + self._pills[idx].geometry().left()) // 2
        p = QPainter(self)
        p.setPen(QPen(QColor(theme.ACCENT), 2))
        p.drawLine(x, 6, x, max(8, self.height() - 6))

    # --- refresh ------------------------------------------------------------

    def refresh(self, *, focus_char: str | None = None) -> None:
        if self._dragging:
            # Rebuilding now would delete the pill that is still inside its own drag.
            self._refresh_after_drag = True
            return
        self._clear_drop_indicator()
        for pill in self._pills:
            self._row.removeWidget(pill)
            pill.hide()
            pill.deleteLater()
        self._pills = []
        while self._row.count():
            item = self._row.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        raw_rows = self.bridge.sessions()
        self.setVisible(len(raw_rows) >= 2)
        if len(raw_rows) < 2:
            return

        main_key = self.main_character()
        rows = order_sessions(raw_rows, main_key, self.saved_order())

        self._row.addWidget(widgets.label("Party", "Caption"))
        for row in rows:
            jobs = "/".join(j for j in (row["main_job"], row["sub_job"]) if j)
            base_text = f"{row['character']} · {jobs}" if jobs else row["character"]
            is_main = bool(main_key and _norm(row["character"]) == main_key)
            text = f"★ {base_text}" if is_main else base_text
            pill = _RosterPill(
                self,
                session_id=row["session_id"],
                character=row["character"],
                text=text,
                is_main=is_main,
                is_active=bool(row["active"]),
            )
            self._pills.append(pill)
            self._row.addWidget(pill)
        self._row.addStretch(1)

        if focus_char:
            target = _norm(focus_char)
            for pill in self._pills:
                if pill.char_key == target:
                    if not self.isHidden():
                        pill.show()
                    pill.setFocus(Qt.OtherFocusReason)
                    break
