"""Party Roster strip (contract v1.2 §13): one pill per online character when 2–6 boxes are connected.

Clicking a pill switches the character the whole app shows (Inventory, Sets, Guides, Apply Now target).
With zero or one character online the strip is hidden, so a solo player sees no change.
"""
from PySide6.QtWidgets import QFrame, QHBoxLayout

from . import widgets


class PartyRoster(QFrame):
    def __init__(self, bridge, parent=None):
        super().__init__(parent)
        self.setObjectName("PartyRoster")
        self.bridge = bridge
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(24, 6, 20, 6)
        self._row.setSpacing(8)
        self._pills = []
        bridge.sessions_changed.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        for pill in self._pills:
            self._row.removeWidget(pill)
            pill.deleteLater()
        self._pills = []
        while self._row.count():
            self._row.takeAt(0)
        rows = self.bridge.sessions()
        self.setVisible(len(rows) >= 2)
        if len(rows) < 2:
            return
        self._row.addWidget(widgets.label("Party", "Caption"))
        for row in rows:
            jobs = "/".join(j for j in (row["main_job"], row["sub_job"]) if j)
            text = f"{row['character']} · {jobs}" if jobs else row["character"]
            pill = widgets.pill(text, "success" if row["active"] else "", clickable=True)
            pill.setToolTip("Showing this character" if row["active"] else f"Show {row['character']}")
            pill.clicked.connect(lambda _c=False, sid=row["session_id"]: self.bridge.set_active(sid))
            self._pills.append(pill)
            self._row.addWidget(pill)
        self._row.addStretch(1)
