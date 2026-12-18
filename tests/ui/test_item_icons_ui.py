"""P27 UI tests: EquipViewer item icons on Item Popup, Sets gear grid, and Inventory (on-screen only)."""

import os
from types import MappingProxyType

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QObject, QRect, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtWidgets import QWidget

from vanadiel_nexus.core import item_icons as core_item_icons
from vanadiel_nexus.core.equipment_analysis import name_index
from vanadiel_nexus.core.equipment_effects import SourceSnapshot
from vanadiel_nexus.core.item_res import EX_FLAG, Item, RARE_FLAG
from vanadiel_nexus.ui import item_icons as ui_item_icons
from vanadiel_nexus.ui.equip_grid import CellData, EquipGrid
from vanadiel_nexus.ui.equipment_details import ItemCard, equipment_service
from vanadiel_nexus.ui.pages.inventory import InventoryPage


def _write_png(path, width=48, height=48, color="#22D3EE"):
    path.parent.mkdir(parents=True, exist_ok=True)
    img = QImage(width, height, QImage.Format_ARGB32)
    img.fill(QColor(color))
    assert img.save(str(path), "PNG")


class _FakeSettings:
    def __init__(self):
        self._data = {}

    def get(self, key, default=None):
        return self._data.get(key, default)

    def set(self, key, value):
        self._data[key] = value


class _FakeBridge(QObject):
    state_received = Signal(dict)
    connection_changed = Signal(bool)

    def __init__(self):
        super().__init__()
        self.state = {}
        self.connected = False


class _FakeRunner(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.owner = None
        self.active_owner = None
        self.group = None
        self.stopping = False
        self.reports = {}

        class _Store:
            def rows(self, _owner, _group=None):
                return []

        self.store = _Store()

    def unavailable(self, _group, _owner):
        return ""

    def refresh_bags(self):
        pass


class _FakeCtx(QObject):
    windower_changed = Signal(str)
    inventory_changed = Signal()
    db_changed = Signal()

    def __init__(self, windower_dir: str, raw_inventory=None):
        super().__init__()
        self.windower_dir = windower_dir
        self.settings = _FakeSettings()
        self.bridge = _FakeBridge()
        self.planned_moves = _FakeRunner()
        self._raw = list(raw_inventory or [])
        self.inventory_snapshot = {}
        self.job = "RDM"

    def all_inventory(self):
        return list(self._raw)

    def tracked_names(self):
        return {}

    def snapshot_server(self, _name):
        return None


def test_ui_item_pixmap_scales_only_when_needed_and_handles_missing(qapp, tmp_path):
    core_item_icons._find_icon.cache_clear()
    ui_item_icons.clear_cache()

    icon48 = tmp_path / "addons" / "equipviewer" / "icons" / "48" / "21142.png"
    icon32 = tmp_path / "addons" / "equipviewer" / "icons" / "32" / "27488.png"
    _write_png(icon48, 48, 48, "#E0B04A")
    _write_png(icon32, 32, 32, "#22D3EE")

    pm40 = ui_item_icons.item_pixmap(str(tmp_path), 21142, 40)
    assert pm40 is not None and not pm40.isNull()
    assert (pm40.width(), pm40.height()) == (40, 40)

    pm32 = ui_item_icons.item_pixmap(str(tmp_path), 27488, 32)
    assert pm32 is not None and not pm32.isNull()
    assert (pm32.width(), pm32.height()) == (32, 32)

    assert ui_item_icons.item_pixmap(str(tmp_path), 9999, 32) is None
    assert ui_item_icons.item_pixmap("", 21142, 32) is None


def test_item_popup_uses_equipviewer_icon_and_falls_back_to_slot_badge(qtbot, tmp_path):
    core_item_icons._find_icon.cache_clear()
    ui_item_icons.clear_cache()
    _write_png(tmp_path / "addons" / "equipviewer" / "icons" / "48" / "21142.png", 48, 48, "#E0B04A")

    ctx = _FakeCtx(str(tmp_path))
    service = equipment_service(ctx)
    items = {
        21142: Item(21142, "Nirvana", slots=1, jobs=1 << 15, level=99, flags=RARE_FLAG | EX_FLAG, item_level=119),
        27488: Item(27488, "Turms Leggings +1", slots=256, jobs=1 << 22, level=99, item_level=119),
    }
    descs = {
        21142: "DMG:217 Delay:402\nAvatar: Lv.119",
        27488: "DEF:95 HP+76\nHaste+3%",
    }
    service.source = SourceSnapshot(str(tmp_path), (), "p27-fp", MappingProxyType(items), MappingProxyType(descs))
    service.names = name_index(service.source.items)

    host = QWidget()
    qtbot.addWidget(host)
    card = ItemCard(host, service)
    qtbot.addWidget(card)

    # Item WITH EquipViewer icon replaces slot text with the real icon pixmap
    card.present({"item_id": 21142, "name": "Nirvana", "snapshot_available": True},
                 host, transient=False, anchor_rect=QRect(100, 100, 80, 24))
    assert not card.left_col.icon_box.pixmap().isNull()
    assert card.left_col.icon_box.text() == ""

    # Item WITHOUT EquipViewer icon keeps today's plain slot badge
    card.present({"item_id": 27488, "name": "Turms Leggings +1", "snapshot_available": True},
                 host, transient=False, anchor_rect=QRect(100, 100, 80, 24))
    assert card.left_col.icon_box.pixmap().isNull()
    assert card.left_col.icon_box.text() == "FEET"
    card.invalidate()
    service.close()


def test_sets_draw_cells_loads_icons_only_for_visible_set_slots(qtbot, tmp_path, monkeypatch):
    from types import SimpleNamespace
    from vanadiel_nexus.ui.pages.sets import SetsPage

    core_item_icons._find_icon.cache_clear()
    ui_item_icons.clear_cache()
    _write_png(tmp_path / "addons" / "equipviewer" / "icons" / "32" / "21142.png", 32, 32, "#E0B04A")
    _write_png(tmp_path / "addons" / "equipviewer" / "icons" / "32" / "27488.png", 32, 32, "#22D3EE")

    probed = []
    real_icon_path = ui_item_icons.icon_path

    def spy_icon_path(windower_dir, item_id, size=32):
        probed.append(item_id)
        return real_icon_path(windower_dir, item_id, size=size)

    monkeypatch.setattr(ui_item_icons, "icon_path", spy_icon_path)

    ctx = _FakeCtx(str(tmp_path))
    ctx.job_changed = Signal(str)
    page = SetsPage.__new__(SetsPage)
    page.ctx = ctx
    page._windower = lambda: str(tmp_path)
    page._scale = lambda: 1.0
    page.read = None
    page.sessions = {}
    page.grid = EquipGrid(1.0)
    qtbot.addWidget(page.grid)
    page.current_path = "sets.Idle"
    visible_status = SimpleNamespace(row={"item_id": 21142})
    hidden_status = SimpleNamespace(row={"item_id": 27488})
    page.view_by_path = {
        "sets.Idle": SimpleNamespace(statuses={"main": visible_status}),
        "sets.Hidden": SimpleNamespace(statuses={"feet": hidden_status}),
    }
    page._base_cells = ("sets.Idle", {
        "main": CellData("main", "Nirvana", "owned", "Wardrobe 1"),
        "head": CellData("head", "", "not_set"),
    })

    page._draw_cells()
    assert probed == [21142]
    assert page.grid.cell("main").icon is not None and not page.grid.cell("main").icon.isNull()
    assert page.grid.cell("head").icon is None


def test_equip_grid_paints_icon_pixmap_and_falls_back_when_none(qtbot, tmp_path):
    core_item_icons._find_icon.cache_clear()
    ui_item_icons.clear_cache()
    _write_png(tmp_path / "addons" / "equipviewer" / "icons" / "32" / "21142.png", 32, 32, "#22D3EE")

    pm = ui_item_icons.item_pixmap(str(tmp_path), 21142, 32)
    assert pm is not None
    grid = EquipGrid()
    qtbot.addWidget(grid)
    grid.set_cells({
        "main": CellData("main", "Nirvana", "owned", "Wardrobe 1", icon=pm),
        "head": CellData("head", "Malignance Chapeau", "owned", "Wardrobe 1", icon=None),
    })
    grid.show()
    qtbot.wait(20)
    # Painting both icon and slot-badge fallback cells succeeds cleanly
    assert not grid.cells["main"].grab().isNull()
    assert not grid.cells["head"].grab().isNull()
    assert grid.cell("main").icon is pm
    assert grid.cell("head").icon is None


def test_inventory_loads_icons_lazily_only_for_requested_visible_rows(qtbot, tmp_path, monkeypatch):
    core_item_icons._find_icon.cache_clear()
    ui_item_icons.clear_cache()
    _write_png(tmp_path / "addons" / "equipviewer" / "icons" / "32" / "21142.png", 32, 32, "#E0B04A")

    probed = []
    real_icon_path = ui_item_icons.icon_path

    def spy_icon_path(windower_dir, item_id, size=32):
        probed.append(item_id)
        return real_icon_path(windower_dir, item_id, size=size)

    monkeypatch.setattr(ui_item_icons, "icon_path", spy_icon_path)

    # 120 rows: row 0 has an icon, row 1 has no icon, rows 2..119 are off-screen
    raw = [
        {"name": "AAA Nirvana", "item_id": 21142, "bag": "Wardrobe 1", "count": 1, "character": "Smalls"},
        {"name": "AAB Missing Icon Piece", "item_id": 27488, "bag": "Wardrobe 1", "count": 1, "character": "Smalls"},
    ] + [
        {"name": f"ZZZ Offscreen Item {i:03d}", "item_id": 30000 + i, "bag": "Mog Safe 1", "count": 1, "character": "Smalls"}
        for i in range(118)
    ]

    ctx = _FakeCtx(str(tmp_path), raw)
    page = InventoryPage(ctx)
    qtbot.addWidget(page)
    # Before the table is shown/painted, zero icon probes happen for any of the 120 rows!
    assert probed == []

    # Asking DecorationRole for row 0 (with icon) returns a real QIcon; row 1 (missing) returns None
    proxy = page.table.proxy
    icon0 = proxy.data(proxy.index(0, 0), Qt.DecorationRole)
    icon1 = proxy.data(proxy.index(1, 0), Qt.DecorationRole)
    assert icon0 is not None and not icon0.isNull()
    assert icon1 is None
    # Off-screen items (30000..30117) were never touched
    assert set(probed) == {21142, 27488}
