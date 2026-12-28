"""Setup asks before it puts an older addon over a newer one, and keeping the newer one is the default."""
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton, QWidget

from vanadiel_nexus.core import setup_check, windower
from vanadiel_nexus.ui.setup_dialog import SetupDialog


class Main(QWidget):
    def __init__(self, folder):
        super().__init__()
        self.ctx = SimpleNamespace(windower_dir=folder)

    def setup_steps(self):
        return setup_check.run_checks(self.ctx.windower_dir)

    def refresh_setup_pill(self):
        pass


@pytest.fixture
def setup(tmp_path, monkeypatch, qtbot):
    (tmp_path / "windower.exe").write_bytes(b"")
    monkeypatch.setattr(setup_check, "bundled_addon_lua", lambda: "_addon.version = '1.24.9'\n")
    lua = tmp_path / "addons" / windower.ADDON_NAME / f"{windower.ADDON_NAME}.lua"
    lua.parent.mkdir(parents=True)

    def open_with(version):
        lua.write_text(f"_addon.version = '{version}'\n", encoding="utf-8")
        main = Main(str(tmp_path))
        qtbot.addWidget(main)
        return SetupDialog(main)

    return lua, open_with


def click(dialog, text, answer=None):
    """Press a button in Setup; `answer` handles the question it asks. Returns the questions asked."""
    asked = []

    def reply():
        box = QApplication.activeModalWidget()
        if isinstance(box, QMessageBox):
            asked.append((box.text(), box.defaultButton().text()))
            answer(box)

    QTimer.singleShot(100, reply)
    next(b for b in dialog.findChildren(QPushButton) if b.text() == text).click()
    return asked


def press(key):
    from PySide6.QtTest import QTest
    return lambda box: QTest.keyClick(box, key)


@pytest.mark.parametrize("key", [Qt.Key_Return, Qt.Key_Escape])
def test_enter_and_escape_keep_the_newer_addon(setup, key):
    lua, open_with = setup
    asked = click(open_with("1.24.10"), "Use older…", press(key))
    assert len(asked) == 1 and "1.24.10" in asked[0][0] and "older 1.24.9" in asked[0][0]
    assert asked[0][1] == "Keep 1.24.10"
    assert "1.24.10" in lua.read_text(encoding="utf-8")


def test_the_older_addon_goes_in_when_chosen(setup):
    lua, open_with = setup
    click(open_with("1.24.10"), "Use older…",
          lambda box: next(b for b in box.buttons() if b.text() == "Use older 1.24.9").click())
    assert "1.24.9" in lua.read_text(encoding="utf-8")


def test_an_install_button_drawn_before_the_files_changed_still_asks(setup):
    lua, open_with = setup
    dialog = open_with("1.24.8")
    lua.write_text("_addon.version = '1.25.0'\n", encoding="utf-8")
    assert len(click(dialog, "Install", press(Qt.Key_Escape))) == 1
    assert "1.25.0" in lua.read_text(encoding="utf-8")


def test_an_ordinary_update_asks_nothing(setup):
    lua, open_with = setup
    assert click(open_with("1.24.8"), "Install") == []
    assert "1.24.9" in lua.read_text(encoding="utf-8")
