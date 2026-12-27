"""Layout manager and page: saving, switching with the job, in-game layout mode, game link checks."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.core.test_overlays import win  # noqa: F401,E402  (fake Windower folder fixture)
from vanadiel_nexus.core import overlays  # noqa: E402


@pytest.fixture
def ctx(qapp, tmp_path, monkeypatch, win):
    data = tmp_path / "vn-data"
    monkeypatch.setenv("VN_DATA_DIR", str(data))
    from vanadiel_nexus.ui.context import AppContext
    from vanadiel_nexus.ui.layout_manager import LayoutManager
    import vanadiel_nexus.ui.layout_manager as lm
    monkeypatch.setattr(lm, "UNLOAD_SETTLE_MS", 10)
    os.makedirs(os.path.join(win, "scripts"), exist_ok=True)
    with open(os.path.join(win, "scripts", "init.txt"), "w") as f:
        f.write("lua load PetTP\nlua load distance\nlua load xivbar\n")
    c = AppContext("test")
    c.windower_dir = win
    c.settings.set("layout_character", "Alice")
    c.bridge.sent = []
    c.bridge.send = c.bridge.sent.append
    c.layouts = LayoutManager(c)
    from tests.conftest import dispose_qobject
    yield c
    c.bridge._sock.close()
    dispose_qobject(c)


def pettp(win, char="Alice"):
    return overlays.read_all(overlays.find_overlays(win, char), char)["PetTP"]


def game(ctx, job):
    ctx.bridge.connected = True
    ctx.bridge.state = {"player_name": "Alice", "main_job": job, "ui_x_res": 1920, "ui_y_res": 1080}
    ctx.bridge.state_received.emit(ctx.bridge.state)


def test_default_layout_is_what_is_on_screen_now(ctx, win):
    layout = ctx.layouts.layout_for("SMN")
    assert layout["positions"]["PetTP"] == [1596, 1009.5]
    assert ctx.layouts.store.has("Alice", "Default")


def test_saving_offline_writes_files_for_the_last_job(ctx, win):
    ctx.settings.set("layout_last_job", "SMN")
    layout = ctx.layouts.layout_for("SMN")
    layout["positions"]["PetTP"] = [10, 20]
    ctx.layouts.save_layout("SMN", layout)
    assert pettp(win) == [10, 20]
    layout = ctx.layouts.layout_for("BLU")
    layout["positions"]["PetTP"] = [30, 40]
    ctx.layouts.save_layout("BLU", layout)
    assert pettp(win) == [10, 20]  # BLU isn't the job the files are set up for


def test_job_change_moves_windows_and_hides_per_job(ctx, win, qtbot):
    smn = ctx.layouts.layout_for("SMN")
    smn["positions"]["PetTP"] = [111, 222]
    smn["shown"]["PetTP"] = True
    ctx.layouts.store.put("Alice", "SMN", smn)
    blu = ctx.layouts.layout_for("BLU")
    blu["shown"]["PetTP"] = False
    ctx.layouts.store.put("Alice", "BLU", blu)

    game(ctx, "BLU")  # first word from the game: nothing moves
    assert ctx.bridge.sent == [] and pettp(win) == [1596, 1009.5]
    game(ctx, "SMN")
    assert "ADDON|unload|PetTP" not in ctx.bridge.sent  # hidden on BLU: just load it in its SMN spot
    qtbot.waitUntil(lambda: pettp(win) == [111, 222], timeout=2000)
    assert "ADDON|load|PetTP" in ctx.bridge.sent
    ctx.bridge.sent.clear()
    game(ctx, "BLU")
    qtbot.waitUntil(lambda: pettp(win) == [1596, 1009.5], timeout=2000)
    assert ctx.bridge.sent[0] == "ADDON|unload|PetTP" and "ADDON|load|PetTP" not in ctx.bridge.sent


def test_switch_with_job_can_be_turned_off(ctx, win):
    smn = ctx.layouts.layout_for("SMN")
    smn["positions"]["PetTP"] = [5, 5]
    ctx.layouts.store.put("Alice", "SMN", smn)
    ctx.settings.set("layout_switch_with_job", False)
    game(ctx, "BLU")
    game(ctx, "SMN")
    assert pettp(win) == [1596, 1009.5]


def test_in_game_layout_round_trip(ctx, win, qtbot):
    game(ctx, "SMN")
    ctx.bridge.sent.clear()
    ctx.layouts._on_layout_message({"type": "LAYOUT_REQUEST"})
    items = [m for m in ctx.bridge.sent if m.startswith("LAYOUT_ITEM|")]
    assert ctx.bridge.sent[0] == "LAYOUT_BEGIN" and ctx.bridge.sent[-1] == "LAYOUT_SHOW"
    assert "LAYOUT_ITEM|distance|1672|21|70|24|distance" in items
    ctx.bridge.sent.clear()
    # The game sends top-left screen spots; right-aligned distance keeps its right-edge style.
    ctx.layouts._on_layout_message({"type": "LAYOUT_RESULT",
                                    "positions": {"distance": [1700, 30], "PetTP": [10, 10], "bogus": [1, 1]}})
    assert ctx.layouts.store.get("Alice", "SMN")["positions"]["distance"] == [-150, 30]
    qtbot.waitUntil(lambda: pettp(win) == [10, 10], timeout=2000)
    assert overlays.read_all(overlays.find_overlays(win, "Alice"), "Alice")["distance"] == [-150, 30]


def test_dragged_nexus_box_updates_only_the_saved_layout(ctx, win):
    os.makedirs(os.path.join(win, "addons", "VanadielNexus"))
    game(ctx, "SMN")
    before = pettp(win)
    ctx.layouts.ensure_default("Alice")
    ctx.layouts.store.put("Alice", "BLU", {"positions": {"PetTP": [1, 2]}, "shown": {}})
    ctx.bridge.sent.clear()
    drag = {"type": "LAYOUT_DRAGGED", "positions": {"nexus.target": [324, 150], "PetTP": [5, 5], "nexus.info": "x"}}
    ctx.layouts._on_layout_message(drag)
    assert ctx.layouts.store.get("Alice", "Default")["positions"]["nexus.target"] == [324, 150]
    assert not ctx.layouts.store.has("Alice", "SMN")   # no job layout is made behind the player's back
    game(ctx, "BLU")
    ctx.bridge.sent.clear()
    ctx.layouts._on_layout_message({"type": "LAYOUT_DRAGGED", "positions": {"nexus.target": [7, 8]}})
    assert ctx.layouts.store.get("Alice", "BLU")["positions"]["nexus.target"] == [7, 8]
    assert ctx.layouts.store.get("Alice", "Default")["positions"]["nexus.target"] == [324, 150]
    assert ctx.bridge.sent == [] and before == [1596, 1009.5]


def test_bridge_only_passes_layout_messages_from_the_verified_session(ctx):
    seen = []
    bridge = ctx.bridge
    bridge.layout_message.connect(seen.append)
    bridge._handle_payload({"type": "LAYOUT_RESULT", "session_id": "s", "update_seq": 1, "positions": {}})
    assert seen == []
    bridge._session_id, bridge._session_challenge = "s", "c"
    bridge._highest_update_seq = bridge._published_update_seq = 0
    bridge._handle_payload({"type": "LAYOUT_RESULT", "session_id": "s", "challenge": "wrong", "update_seq": 2})
    bridge._handle_payload({"type": "LAYOUT_RESULT", "session_id": "s", "challenge": "c", "update_seq": 3,
                            "positions": {}})
    assert [p["update_seq"] for p in seen] == [3]


def test_page_drag_and_save(ctx, win, qtbot):
    from vanadiel_nexus.ui.pages.layout import LayoutPage
    ctx.settings.set("layout_last_job", "SMN")
    page = LayoutPage(ctx)
    qtbot.addWidget(page)
    page.show()
    page.on_shown()
    assert page.job == "SMN"
    assert {"PetTP", "xivbar", "XIVPetBar", "MyHud.box"} <= set(page.scene.boxes)
    pet_bar_x = page.scene.boxes["XIVPetBar"].pos().x()
    page.scene.boxes["xivbar"].moveBy(100, 0)
    assert page.scene.boxes["XIVPetBar"].pos().x() == pet_bar_x + 100
    page.scene.boxes["PetTP"].setPos(400, 300)
    assert page.dirty
    page.save()
    assert pettp(win) == [400, 300]
    assert ctx.layouts.store.get("Alice", "SMN")["positions"]["xivbar"] == [100, -200]


def test_moving_the_smn_hud_reloads_gearswap_by_its_own_command(ctx, win, qtbot):
    """GearSwap is never shown/hidden by layouts, so it has no 'shown' entry; a moved HUD still needs 'gs reload'."""
    game(ctx, "SMN")
    layout = ctx.layouts.layout_for("SMN")
    assert "GearSwap" not in layout["shown"]
    layout["positions"]["GearSwap.smn_hud"] = [500, 300]
    ctx.bridge.sent.clear()
    ctx.layouts.save_layout("SMN", layout)
    assert "CMD|gs reload" in ctx.bridge.sent
    assert not any(m.startswith("ADDON|") and "GearSwap" in m for m in ctx.bridge.sent)  # never unload/load


def test_cancelling_the_background_picker_keeps_the_background_unless_removal_is_confirmed(ctx, qtbot, monkeypatch):
    from vanadiel_nexus.ui.pages import layout as layout_page
    page = layout_page.LayoutPage(ctx)
    qtbot.addWidget(page)
    ctx.settings.set("layout_background", "C:/shots/ffxi.png")
    monkeypatch.setattr(layout_page.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: ("", "")))
    monkeypatch.setattr(page, "confirm", lambda *a, **k: False)
    page.pick_background()
    assert ctx.settings.get("layout_background") == "C:/shots/ffxi.png"
    monkeypatch.setattr(page, "confirm", lambda *a, **k: True)
    page.pick_background()
    assert ctx.settings.get("layout_background") == ""

def test_job_change_never_loads_an_addon_nexus_replaces(ctx, win, qtbot):
    """I41: a layout saved before Player Bars took over must not load xivbar back in on a job change."""
    smn = ctx.layouts.layout_for("SMN")
    smn["positions"]["xivbar"] = [111, 222]
    smn["positions"]["PetTP"] = [333, 444]
    smn["shown"].update(xivbar=True, PetTP=True)
    ctx.layouts.store.put("Alice", "SMN", smn)
    blu = ctx.layouts.layout_for("BLU")
    blu["shown"].update(xivbar=False, PetTP=False)
    ctx.layouts.store.put("Alice", "BLU", blu)
    ctx.settings.set("player_bars", True)

    game(ctx, "BLU")
    game(ctx, "SMN")
    qtbot.waitUntil(lambda: "ADDON|load|PetTP" in ctx.bridge.sent, timeout=2000)
    assert not [m for m in ctx.bridge.sent if m.endswith("|xivbar")]


def test_turning_off_startup_hides_the_addon_in_every_saved_layout(ctx, win):
    for job in ("SMN", "BLU"):
        layout = ctx.layouts.layout_for(job)
        layout["shown"]["PetTP"] = True
        ctx.layouts.store.put("Alice", job, layout)
    assert ctx.layouts.stop_showing("pettp") == 3  # Default, SMN, BLU
    assert all(ctx.layouts.store.get("Alice", job)["shown"]["PetTP"] is False for job in ("Default", "SMN", "BLU"))
    assert overlays.LayoutStore(ctx.data_dir).get("Alice", "SMN")["shown"]["PetTP"] is False  # saved to disk
    assert ctx.layouts.stop_showing("PetTP") == 0


def test_p22_layout_separates_nexus_overlays_and_is_position_only(ctx, win, qtbot):
    """P22: Layout only places overlays in game, with a separate Nexus Overlays section."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QSlider
    from vanadiel_nexus.ui.pages.layout import COORDS_ROLE, LayoutPage

    os.makedirs(os.path.join(win, "addons", "VanadielNexus"), exist_ok=True)
    ctx.layouts.refresh()
    page = LayoutPage(ctx)
    qtbot.addWidget(page)
    page.show()
    page.on_shown()

    # Separate Nexus Overlays and Windower Addons sections with count badges
    # Default Party Bars is snapped, so nexus.party is excluded from Layout until unsnapped.
    nexus_ids = [page.nexus_list.item(i).data(Qt.UserRole) for i in range(page.nexus_list.count())]
    windower_ids = [page.windower_list.item(i).data(Qt.UserRole) for i in range(page.windower_list.count())]
    assert {"nexus.target", "nexus.skillchain", "nexus.info", "nexus.player", "nexus.g13"} <= set(nexus_ids)
    assert "nexus.party" not in nexus_ids
    assert {"PetTP", "xivbar", "XIVPetBar"} <= set(windower_ids)
    assert set(nexus_ids).isdisjoint(set(windower_ids))
    assert page.nexus_count_badge.text() == str(len(nexus_ids))
    assert page.windower_count_badge.text() == str(len(windower_ids))

    # Nexus boxes get distinct Nexus styling; Windower boxes do not
    assert page.scene.boxes["nexus.target"].is_nexus is True
    assert page.scene.boxes["PetTP"].is_nexus is False

    # Position-only: no appearance sliders, no toggle checkboxes on Nexus rows
    assert not page.findChildren(QSlider)
    assert "Position only" in page.position_note.text()
    for i in range(page.nexus_list.count()):
        assert not (page.nexus_list.item(i).flags() & Qt.ItemIsUserCheckable)

    # Selecting a Nexus row selects its canvas box, clears Windower selection, and shows live coordinates
    page.windower_list.setCurrentRow(0)
    page.nexus_list.setCurrentRow(0)
    assert page.windower_list.currentRow() == -1
    first_nexus_id = page.nexus_list.item(0).data(Qt.UserRole)
    assert page.scene.boxes[first_nexus_id].isSelected()

    # Moving the box updates the row's live coordinate text and X/Y spinboxes
    page.scene.boxes[first_nexus_id].setPos(690, 54)
    assert page.x_spin.value() == 690
    assert page.y_spin.value() == 54
    assert page.nexus_list.item(0).data(COORDS_ROLE) == "690, 54"
