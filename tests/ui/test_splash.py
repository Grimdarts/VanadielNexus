"""Tests for the borderless crystal loading screen (S12)."""
import os
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMainWindow

from vanadiel_nexus.core import paths
from vanadiel_nexus.ui.splash import CrystalSplash, DEFAULT_ART_NAME, show_splash


def test_splash_art_exists_and_opens_centered(qtbot):
    art = paths.resource_path(DEFAULT_ART_NAME)
    assert os.path.isfile(art), f"Bundled splash art missing: {art}"

    splash = show_splash(art_path=art)
    assert splash is not None
    qtbot.addWidget(splash)

    assert splash.is_valid
    assert splash.isVisible()
    assert bool(splash.windowFlags() & Qt.FramelessWindowHint)
    assert splash.testAttribute(Qt.WA_TranslucentBackground)
    assert splash.width() > 0 and splash.height() > 0

    splash.finish(fade_ms=0)
    assert not splash.isVisible()


def test_splash_fades_and_closes_when_main_window_shows(qtbot):
    splash = show_splash()
    assert splash is not None
    qtbot.addWidget(splash)

    win = QMainWindow()
    qtbot.addWidget(win)
    win.show()

    with qtbot.waitSignal(splash.closed, timeout=2000):
        splash.finish(win, fade_ms=60)

    assert not splash.isVisible()
    assert win.isVisible()


def test_missing_art_fails_quietly_without_blocking_startup(qtbot, tmp_path):
    missing = str(tmp_path / "does-not-exist.webp")
    splash = show_splash(art_path=missing)
    assert splash is None

    direct = CrystalSplash(art_path=missing)
    qtbot.addWidget(direct)
    assert not direct.is_valid
    direct.finish(fade_ms=0)
    assert not direct.isVisible()
