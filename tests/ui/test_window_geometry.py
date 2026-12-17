from tests.conftest import register_for_disposal
from vanadiel_nexus.ui.context import AppContext
from vanadiel_nexus.ui.main_window import MainWindow


def test_window_size_is_saved_after_a_resize_without_closing(qtbot, tmp_path, monkeypatch):
    """S40 P3: a restart that skips closeEvent (update, rebuild, Windows shutdown) must not lose the size."""
    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path / "app"))
    ctx = register_for_disposal(AppContext("test"))
    ctx.settings.set("setup_dismissed", True)
    win = MainWindow(ctx)
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    qtbot.waitUntil(lambda: not win._geometry_timer.isActive(), timeout=3000)
    before = ctx.settings.get("window_geometry")

    win.resize(win.width() - 40, win.height() - 30)
    assert win._geometry_timer.isActive()
    qtbot.waitUntil(lambda: not win._geometry_timer.isActive(), timeout=3000)

    from vanadiel_nexus.core.settings import Settings
    stored = Settings(ctx.data_dir).get("window_geometry")
    assert stored and stored != before
    assert stored == bytes(win.saveGeometry().toHex()).decode()
