"""S73: X hides Nexus to the system tray and it keeps running; Quit, updates and shutdown really close it."""
import pytest
from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

from tests.conftest import register_for_disposal
from vanadiel_nexus.ui.context import AppContext
from vanadiel_nexus.ui.main_window import MainWindow
from vanadiel_nexus.ui.pages.settings import SettingsPage


@pytest.fixture
def ended(monkeypatch):
    calls = []
    monkeypatch.setattr(MainWindow, "_end_app", staticmethod(lambda: calls.append(True)))
    return calls


@pytest.fixture
def win(qtbot, tmp_path, monkeypatch, ended):
    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path / "app"))
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))
    notes = []
    monkeypatch.setattr(QSystemTrayIcon, "showMessage", lambda self, *a: notes.append(a[0]))
    app = QApplication.instance()
    before = app.quitOnLastWindowClosed()
    ctx = register_for_disposal(AppContext("test"))
    ctx.settings.set("setup_dismissed", True)
    window = MainWindow(ctx)
    window.notes = notes
    qtbot.addWidget(window)
    window.enable_tray()
    window.show()
    yield window
    window._sets_page().discard_sessions()
    window._quitting = True
    app.setQuitOnLastWindowClosed(before)


def _stage(window):
    page = window._sets_page()
    page._read_key = ("W", "Alice", "BLU", "")
    page.session_for("sets.Idle").stage("head", 23101, "Hashishin Kavuk +3")


def _g13(window):
    return next(p for p in window.pages if p.key == "g13")


def test_x_hides_keeps_running_and_explains_once(win, ended):
    assert not win.close()
    assert not win.isVisible() and win.tray.isVisible() and not ended
    win.bring_to_front()
    win.close()
    assert win.notes == ["Nexus is still running"]


def test_hiding_never_asks_about_or_drops_staged_swaps(win, monkeypatch):
    _stage(win)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: pytest.fail("asked while only hiding"))
    win.close()
    assert not win.isVisible() and win._sets_page().staged_summary() == (1, 1)


def test_only_screen_refreshes_pause_while_hidden(win):
    g13 = _g13(win)
    win.close()
    g13._poll_live_state()
    assert not win._panel_timer.isActive() and not g13._poll_timer.isActive()
    assert g13._apply_retry_timer is not None and win.ctx.bridge is not None
    win.bring_to_front()
    assert win.isVisible() and win._panel_timer.isActive() and g13._poll_timer.isActive()


def test_a_waiting_g13_apply_keeps_polling_while_hidden(win):
    g13 = _g13(win)
    g13._pending_apply = {"nonce": "n", "req_no": 1}
    win.close()
    g13._poll_live_state()
    assert g13._poll_timer.isActive()
    g13._pending_apply = None


def test_opening_again_keeps_a_maximized_window_maximized(win):
    win.showMaximized()
    win.close()
    win.bring_to_front()
    assert win.isMaximized()


def test_quit_really_closes(win, ended):
    win.close()
    win.quit_app()
    assert ended == [True] and not win.isVisible() and not win.tray.isVisible()


def test_quit_shows_the_window_and_can_be_cancelled(win, ended, monkeypatch):
    _stage(win)
    win.close()
    seen = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: seen.append(win.isVisible()) or QMessageBox.No)
    win.quit_app()
    assert seen == [True] and not ended and win.isVisible()
    win.close()                      # the next X is an ordinary hide again
    assert not win.isVisible() and seen == [True] and not ended


@pytest.mark.parametrize("why", ["update", "shutdown", "setting"])
def test_update_shutdown_and_the_setting_all_close_for_real(win, ended, why):
    if why == "update":
        win._closing_for_update = True
    elif why == "shutdown":
        win._session_ending(None)
    else:
        win.ctx.settings.set("close_to_tray", False)
    assert win.close() and ended == [True]


def test_no_tray_means_x_closes(qtbot, tmp_path, monkeypatch, ended):
    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path / "app"))
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: False))
    ctx = register_for_disposal(AppContext("test"))
    ctx.settings.set("setup_dismissed", True)
    window = MainWindow(ctx)
    qtbot.addWidget(window)
    window.enable_tray()
    assert window.tray is None and window.close()


def test_settings_switch_is_on_by_default_and_saves(win):
    page = next(p for p in win.pages if isinstance(p, SettingsPage))
    assert page.close_to_tray.isChecked()
    page.close_to_tray.setChecked(False)
    assert win.ctx.settings.get("close_to_tray") is False
