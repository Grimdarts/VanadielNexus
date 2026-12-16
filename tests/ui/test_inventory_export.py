from tests.conftest import register_for_disposal
from vanadiel_nexus.ui.context import AppContext
from vanadiel_nexus.ui.pages.inventory import (
    InventoryPage, inventory_export_rows, parse_inventory_csv, write_inventory_csv,
)


def test_export_rows_follow_what_the_table_shows():
    raw = [
        {"character": "Betty", "bag": "Wardrobe", "name": "Ammurapi Shield", "count": 1, "augments": ""},
        {"character": "Alice", "bag": "Safe", "name": "Echo Drops", "count": 12},
        {"character": "Alice", "bag": "Inventory", "name": "Echo Drops", "count": 3},
        {"character": "Alice", "bag": "Wardrobe", "name": "Chironic Gloves", "count": 1, "augments": "MAB+30"},
        {"character": "Alice", "bag": "Wardrobe 2", "name": "Chironic Gloves", "count": 1, "augments": "Refresh+2"},
    ]
    shown = [{"name": "Echo Drops", "augments": ""}, {"name": "Chironic Gloves", "augments": "Refresh+2"}]
    assert inventory_export_rows(raw, shown) == [
        ["Alice", "Inventory", "Echo Drops", 3, ""],
        ["Alice", "Safe", "Echo Drops", 12, ""],
        ["Alice", "Wardrobe 2", "Chironic Gloves", 1, "Refresh+2"],
    ]


def test_exported_file_opens_in_excel_and_imports_back(tmp_path):
    path = tmp_path / "out.csv"
    rows = [["Alice", "Safe", "Echo Drops", 12, ""], ["Alice", "Wardrobe", "Chironic Gloves", 1, "MAB+30, \"Refresh\"+2"]]
    write_inventory_csv(str(path), rows)
    data = path.read_bytes()
    assert data.startswith(b"\xef\xbb\xbfCharacter,Bag,Item,Count,Augments\r\n")
    assert parse_inventory_csv(str(path)) == [
        {"character": "Alice", "bag": "Safe", "name": "Echo Drops", "count": 12, "augments": ""},
        {"character": "Alice", "bag": "Wardrobe", "name": "Chironic Gloves", "count": 1,
         "augments": "MAB+30, \"Refresh\"+2"},
    ]


def test_page_exports_the_filtered_character_and_search(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path))
    ctx = register_for_disposal(AppContext("test"))
    ctx.inventory_snapshot = {
        "Alice": [{"character": "Alice", "bag": "Safe", "name": "Echo Drops", "count": 12},
                  {"character": "Alice", "bag": "Safe", "name": "Remedy", "count": 4}],
        "Betty": [{"character": "Betty", "bag": "Inventory", "name": "Echo Drops", "count": 2}],
    }
    page = InventoryPage(ctx)
    qtbot.addWidget(page)
    page.refresh()
    assert len(page._export_rows()) == 3
    page.character.setCurrentText("Alice")
    page.table.proxy.set_needle("echo")
    assert page._export_rows() == [["Alice", "Safe", "Echo Drops", 12, ""]]
