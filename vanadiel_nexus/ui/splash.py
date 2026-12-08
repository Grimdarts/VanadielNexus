"""Borderless, transparent crystal loading screen shown while Vana'diel Nexus starts (S12).

Plays the pre-rendered transparent animated WebP (`resources/splash_crystal.webp`) centered on
the monitor where the main window will open, then smoothly fades out as soon as the main window
appears. Fails quietly if the art file is missing or cannot be decoded, and never stays on top
after startup finishes.
"""
import json
import os
from typing import Optional

from PySide6.QtCore import QByteArray, QEasingCurve, QPropertyAnimation, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QMovie
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from ..core import paths

DEFAULT_ART_NAME = "splash_crystal.webp"
DEFAULT_SIZE = QSize(320, 374)
DEFAULT_FADE_MS = 280
SAFETY_TIMEOUT_MS = 15_000


def target_screen_for_app():
    """Return the QScreen where MainWindow will open (from saved window_geometry), or primaryScreen."""
    try:
        settings_path = os.path.join(paths.data_dir(), "settings.json")
        if os.path.isfile(settings_path):
            with open(settings_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            geom_hex = raw.get("window_geometry") if isinstance(raw, dict) else None
            if isinstance(geom_hex, str) and geom_hex:
                probe = QWidget()
                if probe.restoreGeometry(QByteArray.fromHex(geom_hex.encode("ascii"))):
                    screen = QApplication.screenAt(probe.frameGeometry().center())
                    if screen is not None:
                        return screen
    except Exception:
        pass
    return QApplication.primaryScreen()


class CrystalSplash(QWidget):
    """Frameless, transparent window playing the floating spinning crystal animation."""

    closed = Signal()

    def __init__(self, art_path: Optional[str] = None, *, safety_timeout_ms: int = SAFETY_TIMEOUT_MS):
        super().__init__(
            None,
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.SplashScreen,
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setStyleSheet("background: transparent;")

        self._art_path = art_path or paths.resource_path(DEFAULT_ART_NAME)
        self._movie: Optional[QMovie] = None
        self._fade_anim: Optional[QPropertyAnimation] = None
        self._finishing = False
        self._valid = False

        self._label = QLabel(self)
        self._label.setAttribute(Qt.WA_TranslucentBackground, True)
        self._label.setStyleSheet("background: transparent;")
        self._label.setAlignment(Qt.AlignCenter)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._label)

        self._safety_timer = QTimer(self)
        self._safety_timer.setSingleShot(True)
        self._safety_timer.timeout.connect(self._cleanup_and_close)

        self._load_art()
        if self._valid and safety_timeout_ms > 0:
            self._safety_timer.start(safety_timeout_ms)

    @property
    def is_valid(self) -> bool:
        return self._valid

    def _load_art(self) -> None:
        if not self._art_path or not os.path.isfile(self._art_path):
            return
        try:
            movie = QMovie(self._art_path, parent=self)
            movie.setCacheMode(QMovie.CacheMode.CacheAll)
            if not movie.isValid():
                return
            if not movie.jumpToFrame(0):
                return
            frame_size = movie.currentPixmap().size()
            if frame_size.isEmpty():
                frame_size = DEFAULT_SIZE
            self._label.setFixedSize(frame_size)
            self.setFixedSize(frame_size)
            self._label.setMovie(movie)
            movie.start()
            self._movie = movie
            self._valid = True
        except Exception:
            self._valid = False

    def center_on_screen(self, screen=None) -> None:
        target = screen or target_screen_for_app()
        if target is None:
            return
        avail = target.availableGeometry()
        x = avail.x() + (avail.width() - self.width()) // 2
        y = avail.y() + (avail.height() - self.height()) // 2
        self.move(x, y)

    def finish(self, main_window=None, fade_ms: int = DEFAULT_FADE_MS) -> None:
        """Smoothly fade out and close once the main window is ready."""
        if self._finishing:
            return
        self._finishing = True
        self._safety_timer.stop()

        if main_window is not None:
            try:
                main_window.raise_()
            except Exception:
                pass

        if not self.isVisible() or fade_ms <= 0:
            self._cleanup_and_close()
            return

        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(fade_ms)
        anim.setStartValue(float(self.windowOpacity()))
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(self._cleanup_and_close)
        self._fade_anim = anim
        anim.start()

    def _cleanup_and_close(self) -> None:
        self._safety_timer.stop()
        if self._fade_anim is not None:
            self._fade_anim.stop()
            self._fade_anim = None
        if self._movie is not None:
            self._movie.stop()
            self._label.setMovie(None)
            self._movie = None
        self.hide()
        self.close()
        self.closed.emit()


def show_splash(art_path: Optional[str] = None) -> Optional[CrystalSplash]:
    """Create and display the crystal splash screen, failing quietly if anything goes wrong."""
    try:
        splash = CrystalSplash(art_path=art_path)
        if not splash.is_valid:
            splash.close()
            return None
        splash.center_on_screen()
        splash.show()
        QApplication.processEvents()
        return splash
    except Exception:
        return None
