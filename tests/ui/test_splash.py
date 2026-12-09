"""Tests for the borderless crystal loading screen (S12, I6)."""
import os
import subprocess
import sys
import time
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMainWindow

from vanadiel_nexus.core import paths
from vanadiel_nexus.ui import splash as splash_mod
from vanadiel_nexus.ui.splash import (
    CrystalSplash,
    DEFAULT_ART_NAME,
    show_splash,
    start_splash_process,
)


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


def test_splash_process_starts_and_exits_when_told():
    handle = start_splash_process(safety_timeout_ms=10_000)
    assert handle is not None
    try:
        time.sleep(0.4)
        assert handle.is_running
        handle.finish(fade_ms=40)
        rc = handle.wait(timeout=8.0)
        assert rc == 0
        assert not handle.is_running
    finally:
        handle.kill()


def test_splash_process_exits_when_parent_goes_away():
    dummy_parent = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0,
    )
    handle = None
    try:
        handle = start_splash_process(parent_pid=dummy_parent.pid, safety_timeout_ms=15_000)
        assert handle is not None
        time.sleep(0.4)
        assert handle.is_running
        # Kill the watched parent while keeping stdin open: the PID watchdog must exit the child.
        dummy_parent.kill()
        dummy_parent.wait(timeout=5.0)
        rc = handle.wait(timeout=8.0)
        assert rc == 0
        assert not handle.is_running
    finally:
        if dummy_parent.poll() is None:
            dummy_parent.kill()
        if handle is not None:
            handle.kill()


def test_splash_cannot_start_returns_none_and_main_app_still_starts(monkeypatch, tmp_path):
    # Missing art never spawns a child
    missing = str(tmp_path / "missing.webp")
    assert start_splash_process(art_path=missing) is None

    # Spawn failure returns None quietly without raising
    def boom(*_args, **_kwargs):
        raise OSError("spawn blocked")

    monkeypatch.setattr(splash_mod.subprocess, "Popen", boom)
    assert start_splash_process() is None

    # Verify __main__.main() runs cleanly to win.show() when start_splash_process returns None
    import vanadiel_nexus.__main__ as main_mod
    from PySide6.QtWidgets import QApplication

    shown = []

    class DummyWindow:
        def __init__(self, _ctx):
            pass

        def show(self):
            shown.append(True)

        def showNormal(self):
            pass

        def raise_(self):
            pass

        def activateWindow(self):
            pass

    class DummySettings:
        def get(self, _k, default=None):
            return default

    class DummyCtx:
        def __init__(self, _v):
            self.settings = DummySettings()

    monkeypatch.setattr(main_mod, "_already_running", lambda: False)
    monkeypatch.setattr(splash_mod, "start_splash_process", lambda *a, **k: None)
    monkeypatch.setattr("vanadiel_nexus.ui.context.AppContext", DummyCtx)
    monkeypatch.setattr("vanadiel_nexus.ui.main_window.MainWindow", DummyWindow)
    monkeypatch.setattr("vanadiel_nexus.ui.theme.apply", lambda *a, **k: None)
    monkeypatch.setattr(QApplication, "exec", lambda self: 0)
    monkeypatch.setattr(sys, "argv", ["vanadiel_nexus"])
    # Reuse existing QApplication if pytest-qt created one, without breaking class methods
    existing = QApplication.instance()
    if existing is not None:
        class _AppReuse:
            instance = staticmethod(QApplication.instance)
            setHighDpiScaleFactorRoundingPolicy = staticmethod(QApplication.setHighDpiScaleFactorRoundingPolicy)

            def __new__(cls, *_a, **_k):
                return existing

        monkeypatch.setattr("PySide6.QtWidgets.QApplication", _AppReuse)

    assert main_mod.main() == 0
    assert shown == [True]

