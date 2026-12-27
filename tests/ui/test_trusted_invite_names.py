"""UI tests for the trusted invite names list in Addons -> Nexus Addons -> In-Game Tools."""
import os
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject, QPoint, Qt, QTimer, Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMenu

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from vanadiel_nexus.core import addon_characters, small_addons
from vanadiel_nexus.core.settings import Settings
from vanadiel_nexus.ui.pages.addons import AddonsPage
from vanadiel_nexus.ui.widgets import DataTable


class _StubBridge(QObject):
    connection_changed = Signal(bool)
    sessions_changed = Signal()
    addon_state_changed = Signal()
    parser_changed = Signal()

    def __init__(self):
        super().__init__()
        self.connected = False
        self.state = {}

    def sessions(self):
        return []

    def addon_session_info(self):
        return []


def _make_page(qtbot, tmp_path, monkeypatch, *, initial_names=None, snapshot=None):
    class _Events(QObject):
        windower_changed = Signal(str)
        inventory_changed = Signal()

    events = _Events()
    settings = Settings(str(tmp_path / "data"))
    if initial_names is not None:
        settings.set("invite_names", initial_names)
    monkeypatch.setattr(DataTable, "store", settings)

    root = tmp_path / "Windower4"
    (root / "addons" / "VanadielNexus").mkdir(parents=True)
    (root / "addons" / "VanadielNexus" / "VanadielNexus.lua").write_text("-- vn\n", encoding="utf-8")
    (root / "scripts").mkdir()
    (root / "scripts" / "init.txt").write_text("lua load VanadielNexus\n", encoding="utf-8")

    writes = []
    orig_set = settings.set

    def _spy_set(key, value):
        writes.append((key, value))
        return orig_set(key, value)

    monkeypatch.setattr(settings, "set", _spy_set)

    synced = []
    ctx = SimpleNamespace(
        windower_dir=str(root),
        data_dir=str(tmp_path / "data"),
        settings=settings,
        bridge=_StubBridge(),
        windower_changed=events.windower_changed,
        inventory_changed=events.inventory_changed,
        addon_chars=addon_characters.Store(settings),
        inventory_snapshot=dict(snapshot or {}),
        sync_small_addons=lambda: synced.append(settings.get("invite_names")),
        open_path=lambda _p: None,
    )
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1100, 760)
    page.show()
    page._nexus_bars["in_game_tools"].set_expanded(True)
    qtbot.wait(10)
    return SimpleNamespace(page=page, ctx=ctx, settings=settings, writes=writes, synced=synced, events=events)


def test_open_page_never_writes_invite_names_and_shows_empty_state(qtbot, tmp_path, monkeypatch):
    env = _make_page(qtbot, tmp_path, monkeypatch)
    tn = env.page.trusted_names

    assert [k for k, _ in env.writes if k == "invite_names"] == []
    assert env.synced == []
    assert tn.count_label.text() == "0 of 40"
    assert tn.empty_label.isVisible()
    assert "nobody is trusted" in tn.empty_label.text().lower()
    assert tn.name_list.count() == 0
    assert "right-click" in tn.hint_label.text().lower()
    assert "delete" in tn.hint_label.text().lower()
    assert "spelling" in tn.hint_label.text().lower()

    # Refreshing also never writes the setting
    env.page.refresh()
    assert [k for k, _ in env.writes if k == "invite_names"] == []


def test_open_page_with_existing_raw_string_does_not_rewrite_it(qtbot, tmp_path, monkeypatch):
    raw = "Alden,  Bramble  Cobalt"
    env = _make_page(qtbot, tmp_path, monkeypatch, initial_names=raw)
    tn = env.page.trusted_names

    assert [k for k, _ in env.writes if k == "invite_names"] == []
    assert env.settings.get("invite_names") == raw
    assert tn.names() == ["Alden", "Bramble", "Cobalt"]
    assert tn.count_label.text() == "3 of 40"
    assert not tn.empty_label.isVisible()
    assert tn.name_list.isVisible()


def test_add_with_enter_and_save_button_clears_keeps_focus_and_preserves_old_names(qtbot, tmp_path, monkeypatch):
    env = _make_page(
        qtbot,
        tmp_path,
        monkeypatch,
        initial_names="Dawn,McCloud",
        snapshot={"Dawn": [], "Kestrel": [], "Rowan": [], "Imported: Backup": []},
    )
    tn = env.page.trusted_names

    # Add via Enter when text exactly matches a known-character suggestion
    QTest.keyClicks(tn.input_box, "Kestrel")
    QTest.keyClick(tn.input_box, Qt.Key_Return)

    assert tn.names() == ["Dawn", "McCloud", "Kestrel"]
    assert env.settings.get("invite_names") == "Dawn,McCloud,Kestrel"
    assert env.synced[-1] == "Dawn,McCloud,Kestrel"
    assert tn.input_box.text() == ""
    assert tn.input_box.hasFocus()
    assert tn.count_label.text() == "3 of 40"
    assert tn.name_list.item(2).text() == "Kestrel"

    # Add via Enter with leading/trailing spaces trimmed
    QTest.keyClicks(tn.input_box, "  Alden  ")
    QTest.keyClick(tn.input_box, Qt.Key_Return)
    assert tn.names() == ["Dawn", "McCloud", "Kestrel", "Alden"]
    assert env.settings.get("invite_names") == "Dawn,McCloud,Kestrel,Alden"

    # Add via Save button click
    QTest.keyClicks(tn.input_box, "Rowan")
    QTest.mouseClick(tn.save_btn, Qt.LeftButton)

    assert tn.names() == ["Dawn", "McCloud", "Kestrel", "Alden", "Rowan"]
    assert env.settings.get("invite_names") == "Dawn,McCloud,Kestrel,Alden,Rowan"
    assert tn.input_box.text() == ""
    assert tn.input_box.hasFocus()
    assert tn.count_label.text() == "5 of 40"


def test_right_click_remove_and_delete_key_keep_other_names_exact(qtbot, tmp_path, monkeypatch):
    env = _make_page(qtbot, tmp_path, monkeypatch, initial_names="Alden,McCloud,Cinder,Dusk")
    tn = env.page.trusted_names
    assert tn.count_label.text() == "4 of 40"

    # Right-click "McCloud" (row 1) -> click "Remove McCloud"
    from PySide6.QtGui import QContextMenuEvent
    from PySide6.QtWidgets import QApplication

    rect = tn.name_list.visualItemRect(tn.name_list.item(1))
    clicked_actions = []

    def _pick_remove():
        for menu in tn.findChildren(QMenu):
            if menu.isVisible():
                actions = menu.actions()
                clicked_actions.extend(a.text() for a in actions)
                actions[0].trigger()
                menu.close()
                return

    QTimer.singleShot(0, _pick_remove)
    pos = rect.center()
    QApplication.sendEvent(
        tn.name_list.viewport(),
        QContextMenuEvent(QContextMenuEvent.Mouse, pos, tn.name_list.viewport().mapToGlobal(pos)),
    )

    assert clicked_actions == ["Remove McCloud"]
    assert tn.names() == ["Alden", "Cinder", "Dusk"]
    assert env.settings.get("invite_names") == "Alden,Cinder,Dusk"
    assert tn.count_label.text() == "3 of 40"

    # Select "Cinder" (now row 1) and press Delete key
    tn.name_list.setCurrentRow(1)
    tn.name_list.setFocus()
    QTest.keyClick(tn.name_list, Qt.Key_Delete)

    assert tn.names() == ["Alden", "Dusk"]
    assert env.settings.get("invite_names") == "Alden,Dusk"
    assert tn.count_label.text() == "2 of 40"

    # Remove remaining two via Delete -> back to empty state
    QTest.keyClick(tn.name_list, Qt.Key_Delete)
    QTest.keyClick(tn.name_list, Qt.Key_Delete)
    assert tn.names() == []
    assert env.settings.get("invite_names") == ""
    assert tn.count_label.text() == "0 of 40"
    assert tn.empty_label.isVisible()


@pytest.mark.parametrize(
    "bad_input,expected_fragment",
    [
        ("   ", "letters only"),
        ("Two Words", "letters only"),
        ("Player2", "letters only"),
        ("Alden,Bramble", "letters only"),
        ("Abcdefghijklmnopq", "16 letters"),
        ("alden", "already on the list"),
    ],
)
def test_refusals_show_plain_message_and_keep_typed_text(qtbot, tmp_path, monkeypatch, bad_input, expected_fragment):
    env = _make_page(qtbot, tmp_path, monkeypatch, initial_names="Alden")
    tn = env.page.trusted_names

    tn.input_box.setFocus()
    tn.input_box.setText(bad_input)
    QTest.keyClick(tn.input_box, Qt.Key_Return)

    assert not tn.problem_label.isHidden()
    assert expected_fragment in tn.problem_label.text().lower()
    assert tn.input_box.text() == bad_input
    assert tn.names() == ["Alden"]
    assert [k for k, _ in env.writes if k == "invite_names"] == []


def test_refusal_when_list_is_full_at_40_names(qtbot, tmp_path, monkeypatch):
    forty = [f"Name{chr(65 + i // 26)}{chr(65 + i % 26)}" for i in range(small_addons.INVITE_NAMES_MOST)]
    env = _make_page(qtbot, tmp_path, monkeypatch, initial_names=",".join(forty))
    tn = env.page.trusted_names

    assert tn.count_label.text() == "40 of 40"
    tn.input_box.setText("ExtraName")
    QTest.mouseClick(tn.save_btn, Qt.LeftButton)

    assert not tn.problem_label.isHidden()
    assert "40" in tn.problem_label.text()
    assert "full" in tn.problem_label.text().lower()
    assert tn.input_box.text() == "ExtraName"
    assert len(tn.names()) == 40
    assert [k for k, _ in env.writes if k == "invite_names"] == []


def test_suggestions_use_inventory_snapshot_skipping_imported_and_already_listed(qtbot, tmp_path, monkeypatch):
    env = _make_page(
        qtbot,
        tmp_path,
        monkeypatch,
        initial_names="Dawn",
        snapshot={
            "Dawn": [],
            "Bramble": [],
            "Kestrel": [],
            "Imported: Archive": [],
        },
    )
    tn = env.page.trusted_names
    assert tn.suggestions() == ["Bramble", "Kestrel"]

    # Adding Kestrel removes it from suggestions
    tn.input_box.setText("Kestrel")
    QTest.mouseClick(tn.save_btn, Qt.LeftButton)
    assert tn.suggestions() == ["Bramble"]

    # Removing Dawn makes Dawn available as a suggestion again
    tn.name_list.setCurrentRow(0)
    QTest.keyClick(tn.name_list, Qt.Key_Delete)
    assert tn.suggestions() == ["Bramble", "Dawn"]


def test_enter_on_a_highlighted_suggestion_adds_that_name_not_the_typed_part(qtbot):
    from vanadiel_nexus.ui.trusted_names import TrustedNamesWidget
    store = {"invite_names": "Dawn"}
    widget = TrustedNamesWidget(SimpleNamespace(settings=store, inventory_snapshot={"Kestrel": []}),
                                store.__setitem__)
    qtbot.addWidget(widget)
    widget.show()
    widget.input_box.setFocus()
    qtbot.keyClicks(widget.input_box, "kes")
    popup = widget.completer.popup()
    qtbot.keyClick(popup, Qt.Key_Down)
    qtbot.keyClick(popup, Qt.Key_Return)
    qtbot.waitUntil(lambda: store["invite_names"] == "Dawn,Kestrel")
    qtbot.wait(20)
    assert store["invite_names"] == "Dawn,Kestrel"
    assert widget.input_box.text() == ""      # the completer used to put the name back (Found 13)
    assert widget.problem_label.isHidden()
