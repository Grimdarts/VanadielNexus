"""The Setup checklist: one row per step, each with a single Fix button."""
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout

from ..core import setup_check, windower
from . import theme, widgets

FIX_LABELS = {"choose_windower": "Choose folder…", "install_addon": "Install", "enable_autoload": "Turn on",
              "install_older_addon": "Use older…"}


class SetupDialog(QDialog):
    def __init__(self, main_window):
        super().__init__(main_window)
        self.main = main_window
        self.ctx = main_window.ctx
        self.setWindowTitle("Setup")
        self.setMinimumWidth(560)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(22, 18, 22, 18)
        self.lay.setSpacing(12)
        self.lay.addWidget(widgets.label("Get Vana'diel Nexus talking to the game", "SectionTitle"))
        self.lay.addWidget(widgets.label("Each step can be fixed with one click. Changes to Windower files always "
                                         "keep a backup.", "Caption", wrap=True))
        self.rows = QVBoxLayout()
        self.rows.setSpacing(8)
        self.lay.addLayout(self.rows)
        self.footer = widgets.label("", "Caption", wrap=True)
        self.lay.addWidget(self.footer)
        self.lay.addLayout(widgets.hbox(None, widgets.button("Done", "primary", self.accept)))
        self.rebuild()

    def showEvent(self, event):
        theme.title_bar(self)
        super().showEvent(event)
        self._fit_height()

    def _fit_height(self) -> None:
        """Tall enough for every wrapped line; the nested row layouts cut off a step's second line."""
        self.lay.activate()
        for label in self.findChildren(QLabel):
            if label.wordWrap():
                label.setMinimumHeight(label.heightForWidth(label.width()))
        self.lay.activate()
        self.resize(self.width(), max(self.height(), self.lay.totalMinimumSize().height()))

    def rebuild(self) -> None:
        while self.rows.count():
            item = self.rows.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        steps = self.main.setup_steps()
        blocked = False
        for step in steps:
            card = QFrame()
            card.setObjectName("Card")
            row = QHBoxLayout(card)
            row.setContentsMargins(14, 10, 14, 10)
            mark = widgets.pill("Done" if step["ok"] else "To do", "success" if step["ok"] else "warning")
            text = QVBoxLayout()
            text.setSpacing(2)
            text.addWidget(widgets.label(step["label"]))
            text.addWidget(widgets.label(step["detail"], "Caption", wrap=True))
            row.addWidget(mark)
            row.addLayout(text, 1)
            if step["fix"] and (not step["ok"] or step["fix"] == "install_older_addon"):
                fix = widgets.button(FIX_LABELS[step["fix"]], on_click=lambda _c=False, s=step: self._fix(s["fix"]))
                fix.setEnabled(not blocked)
                row.addWidget(fix)
                blocked = blocked or step["id"] == "windower"
            self.rows.addWidget(card)
        done, total = setup_check.summary(steps)
        self.footer.setText("All set. Log in to FFXI and the app fills in your character and inventory."
                            if done == total else "After installing, type //lua r vanadielnexus in game "
                                                  "(or restart the game) to load the addon.")
        self.main.refresh_setup_pill()
        if self.isVisible():
            self._fit_height()

    def _fix(self, fix: str) -> None:
        if fix == "choose_windower":
            self.main.choose_windower()
        elif fix in ("install_addon", "install_older_addon"):
            # Looked up again now: the files may have changed since this window drew its buttons.
            newer = setup_check.newer_addon_installed(self.ctx.windower_dir)
            if newer is None or self._confirm_older(*newer):
                setup_check.install_addon(self.ctx.windower_dir, replace_newer=newer is not None)
        elif fix == "enable_autoload":
            windower.set_autoload(self.ctx.windower_dir, windower.ADDON_NAME, "addons", True)
        self.rebuild()

    def _confirm_older(self, installed: str, bundled: str) -> bool:
        box = QMessageBox(self)
        box.setWindowTitle("Replace a newer addon?")
        box.setText(f"The game folder has Nexus addon {installed}. This app would replace it with the older {bundled}, "
                    "and anything new in the newer one would be gone until you update.")
        box.setIcon(QMessageBox.NoIcon)
        keep = box.addButton(f"Keep {installed}", QMessageBox.RejectRole)
        older = box.addButton(f"Use older {bundled}", QMessageBox.AcceptRole)
        box.setDefaultButton(keep)
        box.setEscapeButton(keep)
        box.show()
        theme.title_bar(box)
        box.exec()
        return box.clickedButton() is older
