"""Inventory controls for checking specific copies and running planned moves."""
from collections import Counter

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHeaderView, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from ...core.planned_moves import BAG_IDS, BAGS, FINISHED, LISTS
from .. import widgets
from ..widgets import Column, DataTable, DictTableModel


def copy_key(row):
    return row.get("item_id"), BAG_IDS.get(row.get("bag")), row.get("move_copy")


class MoveCopyModel(DictTableModel):
    checked_changed = Signal()

    def __init__(self, columns):
        super().__init__(columns)
        self.checked = set()
        self.match_counts = Counter()
        self.keys = {}

    def set_rows(self, rows):
        match_counts = Counter(map(copy_key, rows))
        stack_counts = Counter()
        keys = {}
        for row in rows:
            key = copy_key(row)
            if row["move_stack"] > 1 and key[2] == "-":
                stack = (*key, row["count"])
                keys[id(row)] = (*stack, stack_counts[stack])
                stack_counts[stack] += 1
            elif match_counts[key] == 1:
                keys[id(row)] = (*key, None, 0)
        self.match_counts = match_counts
        self.keys = keys
        self.checked.intersection_update(keys.values())
        super().set_rows(rows)

    def key(self, row):
        return self.keys.get(id(row))

    def flags(self, index):
        flags = super().flags(index)
        if index.isValid() and index.column() == 0 and self.key(self.rows[index.row()]) is not None:
            flags |= Qt.ItemIsUserCheckable
        return flags

    def data(self, index, role=Qt.DisplayRole):
        if index.isValid() and index.column() == 0:
            row = self.rows[index.row()]
            key = self.key(row)
            if role == Qt.CheckStateRole and key is not None:
                return Qt.Checked if key in self.checked else Qt.Unchecked
            if role == Qt.ToolTipRole and key is None and self.match_counts[copy_key(row)] > 1:
                return "More than one matching copy is in this bag. Separate the copies first."
        return super().data(index, role)

    def setData(self, index, value, role=Qt.EditRole):
        if role != Qt.CheckStateRole or not self.flags(index) & Qt.ItemIsUserCheckable:
            return False
        key = self.key(self.rows[index.row()])
        if value in (Qt.Checked, Qt.CheckState.Checked.value):
            self.checked.add(key)
        else:
            self.checked.discard(key)
        self.dataChanged.emit(index, index, [Qt.CheckStateRole])
        self.checked_changed.emit()
        return True


class MoveList(QWidget):
    def __init__(self, title, group, runner):
        super().__init__()
        self.group, self.runner = group, runner
        self.owner = None
        self.table = DataTable([
            Column("Item", "name", 205),
            Column("Count", "count", 84, Qt.AlignRight),
            Column("From → To", "route", 212),
            Column("Status", "status", stretch=True),
        ])
        self.table.setSortingEnabled(False)
        self.table.setWordWrap(True)
        self.table.setTextElideMode(Qt.ElideNone)
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.verticalHeader().setMinimumSectionSize(34)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setMinimumHeight(152)

        self.run = widgets.button("Run these moves", on_click=self._run)
        self.stop = widgets.button("Stop", on_click=lambda: runner.stop())
        self.remove = widgets.button("Remove", "ghost", self._remove)
        self.clear = widgets.button("Clear finished", "ghost", self._clear)
        self.report = widgets.label("", "Caption")
        self.report.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(widgets.label(title, "SectionTitle"))
        layout.addWidget(self.table, 1)
        layout.addLayout(widgets.hbox(self.run, self.stop, self.remove, self.clear, None))
        layout.addWidget(self.report)
        self.table.selectionModel().selectionChanged.connect(self._update_remove)

    def refresh(self, owner):
        self.owner = owner
        unavailable = self.runner.unavailable(self.group, owner)
        rows = self.runner.store.rows(owner, self.group)
        self.editing = bool(owner) and self.runner.owner != owner
        running = self.runner.owner == owner and self.runner.group == self.group
        self.table.set_rows([
            {"id": row.id, "name": row.name, "count": row.count,
             "route": f"{BAGS[row.from_bag]} → {BAGS[row.to_bag]}",
             "status": (row.status.title() if row.status in (*FINISHED, "moving")
                        else "Waiting" if unavailable else "Ready") + (f" · {row.reason}" if row.reason else "")}
            for row in rows
        ])
        self.run.setText(unavailable or "Run these moves")
        self.run.setEnabled(not unavailable and not self.runner.group
                            and any(row.status not in FINISHED for row in rows))
        self.stop.setVisible(running)
        self.stop.setEnabled(running and not self.runner.stopping)
        self._update_remove()
        self.clear.setEnabled(self.editing and any(row.status in FINISHED for row in rows))
        report = self.runner.reports.get((owner, self.group), "")
        self.report.setText(report)
        self.report.setVisible(bool(report))

    def _update_remove(self, *_args):
        self.remove.setEnabled(self.editing and self.table.selected_row() is not None)

    def _run(self):
        self.runner.start(self.group, self.owner)

    def _remove(self):
        selected = self.table.selected_row()
        if self.editing and selected is not None:
            self.runner.store.save(self.owner, [r for r in self.runner.store.rows(self.owner)
                                                if r.id != selected["id"]])
            self.runner.changed.emit()

    def _clear(self):
        if self.editing:
            self.runner.store.save(self.owner, [r for r in self.runner.store.rows(self.owner)
                                                if r.list != self.group or r.status not in FINISHED])
            self.runner.changed.emit()


class PlannedMovesPanel(QScrollArea):
    def __init__(self, runner, refresh_bags):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QScrollArea.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        self.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(2, 10, 8, 8)
        layout.setSpacing(12)
        self.character = widgets.label("", "Caption")
        self.character.setWordWrap(True)
        layout.addLayout(widgets.hbox(self.character, None, widgets.button("Refresh from game", on_click=refresh_bags)))
        titles = ("Moves you can do anywhere", "Moves for your Mog House")
        self.lists = {group: MoveList(title, group, runner) for group, title in zip(LISTS, titles)}
        for section in self.lists.values():
            layout.addWidget(section, 1)

    def refresh(self, owner, character):
        self.character.setText(character or "Choose a character on the Inventory tab.")
        for section in self.lists.values():
            section.refresh(owner)
