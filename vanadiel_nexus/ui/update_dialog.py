"""The 'Update available' window: full release notes as formatted text, scrolling, clear buttons (LC-50).

It replaces a stock question box that cut the notes off at 600 characters and showed raw Markdown.
"""
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices, QTextCharFormat, QTextCursor, QTextFormat
from PySide6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout

from . import theme, widgets

NO_NOTES = "There are no release notes for this version."


class UpdateDialog(QDialog):
    def __init__(self, info: dict, current_version: str, staged_warning: str = "", parent=None):
        super().__init__(parent)
        new = info.get("version", "?")
        self.setWindowTitle("Update available")
        self.setMinimumSize(480, 340)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 18, 20, 14)
        outer.setSpacing(10)

        self.heading = widgets.label(f"Vana'diel Nexus v{new} is ready", "SectionTitle")
        self.versions = widgets.pill(f"v{current_version}  →  v{new}", "gold")
        outer.addLayout(widgets.hbox(self.heading, None, self.versions))

        self.notes = QTextBrowser()
        self.notes.setOpenExternalLinks(True)
        notes = (info.get("notes") or "").strip()
        if notes:
            self.notes.setMarkdown(notes)
            self._calm_headings()
        else:
            self.notes.setPlainText(NO_NOTES)
        outer.addWidget(self.notes, 1)

        self.staged = widgets.label(staged_warning, "Caption", wrap=True)
        self.staged.setProperty("tone", "warning")
        self.staged.setVisible(bool(staged_warning))
        outer.addWidget(self.staged)
        outer.addWidget(widgets.label("The app restarts to finish. Your data is not touched.", "Caption", wrap=True))

        self.page_url = info.get("page") or ""
        self.github_btn = widgets.button("View on GitHub", "ghost", self._open_page)
        self.github_btn.setVisible(bool(self.page_url))
        self.later_btn = widgets.button("Later", "ghost", self.reject)
        self.update_btn = widgets.button("Update now", "primary", self.accept)
        outer.addLayout(widgets.hbox(self.github_btn, None, self.later_btn, self.update_btn))
        self.later_btn.setDefault(True)   # Enter never starts an update by accident

        from .guide_fill import fit_to_screen
        fit_to_screen(self, 620, 520)

    def _calm_headings(self) -> None:
        """Markdown headings render far larger than the app's own titles; keep them a step or two above body text."""
        font = self.notes.font()   # the app's stylesheet sets sizes in pixels
        base = font.pixelSize() if font.pixelSize() > 0 else round(font.pointSizeF() * 96 / 72)
        if base <= 0:
            return
        block = self.notes.document().begin()
        while block.isValid():
            level = block.blockFormat().headingLevel()
            if level:
                cursor = QTextCursor(block)
                cursor.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
                fmt = QTextCharFormat()
                fmt.setProperty(QTextFormat.FontSizeAdjustment, 0)
                fmt.setProperty(QTextFormat.FontPixelSize, base + (4 if level == 1 else 2 if level == 2 else 1))
                cursor.mergeCharFormat(fmt)
            block = block.next()

    def _open_page(self) -> None:
        QDesktopServices.openUrl(QUrl(self.page_url))

    def showEvent(self, event):
        theme.dark_title_bar(self)
        super().showEvent(event)


def ask(parent, info: dict, current_version: str, staged_warning: str = "") -> bool:
    """True when the player picks Update now."""
    return UpdateDialog(info, current_version, staged_warning, parent).exec() == QDialog.Accepted
