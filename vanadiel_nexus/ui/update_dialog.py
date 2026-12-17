"""The 'Update available' window: full release notes as formatted text, scrolling, clear buttons (LC-50).

It replaces a stock question box that cut the notes off at 600 characters and showed raw Markdown.
"""
import threading

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QTextCharFormat, QTextCursor, QTextFormat
from PySide6.QtWidgets import QDialog, QProgressBar, QTextBrowser, QVBoxLayout

from ..core import updater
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


class _DownloadSignals(QObject):
    progress = Signal(object, object)   # done bytes, total bytes or None (Python ints: files pass 2 GB fine)
    finished = Signal(str)               # swap script path
    failed = Signal(str)
    cancelled = Signal()


class _DownloadJob(QRunnable):
    """Downloads the new exe off the window's thread, so the app keeps drawing while it comes in."""

    def __init__(self, url: str, exe_path: str):
        super().__init__()
        self.url, self.exe_path = url, exe_path
        self.stop = threading.Event()
        self.signals = _DownloadSignals()

    def run(self):
        try:
            script = updater.download_and_stage(self.url, self.exe_path, progress=self.signals.progress.emit,
                                                cancelled=self.stop.is_set)
        except updater.UpdateCancelled:
            self.signals.cancelled.emit()
        except Exception as e:
            self.signals.failed.emit(str(e) or e.__class__.__name__)
        else:
            self.signals.finished.emit(script)


def _mb(n: int) -> str:
    return f"{n / 1_048_576:.1f} MB"


class DownloadDialog(QDialog):
    """Shows the update downloading, with Cancel. Accepted with `script` set once the exe is staged."""

    def __init__(self, info: dict, exe_path: str, parent=None, start: bool = True):
        super().__init__(parent)
        self.script = ""
        self.error = ""
        self.setWindowTitle("Updating Vana'diel Nexus")
        self.setMinimumWidth(420)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 18, 20, 14)
        outer.setSpacing(10)
        outer.addWidget(widgets.label(f"Downloading v{info.get('version', '?')}", "SectionTitle"))
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)   # busy until the size is known
        self.bar.setTextVisible(False)
        outer.addWidget(self.bar)
        self.status = widgets.label("Connecting to GitHub…", "Caption", wrap=True)
        outer.addWidget(self.status)
        self.cancel_btn = widgets.button("Cancel", "ghost", self._cancel)
        outer.addLayout(widgets.hbox(None, self.cancel_btn))
        self.job = _DownloadJob(info["url"], exe_path)
        self.job.setAutoDelete(False)
        self.job.signals.progress.connect(self._progress)
        self.job.signals.finished.connect(self._finished)
        self.job.signals.failed.connect(self._failed)
        self.job.signals.cancelled.connect(self.reject)
        if start:
            QThreadPool.globalInstance().start(self.job)

    def _progress(self, done, total) -> None:
        if total:
            self.bar.setRange(0, 1000)
            self.bar.setValue(min(1000, int(done * 1000 / total)))
            self.status.setText(f"{_mb(done)} of {_mb(total)}")
        else:
            self.status.setText(f"{_mb(done)} downloaded")

    def _finished(self, script: str) -> None:
        self.script = script
        self.accept()

    def _failed(self, message: str) -> None:
        self.error = message
        self.reject()

    def _cancel(self) -> None:
        self.cancel_btn.setEnabled(False)
        self.status.setText("Cancelling…")
        self.job.stop.set()

    def reject(self) -> None:
        if not (self.script or self.error or self.job.stop.is_set()):
            self._cancel()   # Esc or the title bar's X: stop the download, close when it has stopped
            return
        super().reject()

    def showEvent(self, event):
        theme.dark_title_bar(self)
        super().showEvent(event)


def download(parent, info: dict, exe_path: str):
    """Downloads the update with a progress window. Returns the swap script path, or '' when the player
    cancelled. Raises RuntimeError with the reason when the download failed."""
    dialog = DownloadDialog(info, exe_path, parent)
    if dialog.exec() == QDialog.Accepted:
        return dialog.script
    if dialog.error:
        raise RuntimeError(dialog.error)
    return ""
