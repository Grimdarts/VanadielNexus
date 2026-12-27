from types import SimpleNamespace

import pytest

from vanadiel_nexus.core import item_res, treasury_rules
from vanadiel_nexus.ui import treasury_editor


XML = b'''<?xml version="1.0" encoding="utf-8"?>
<!-- Keep the exact text and surrounding whitespace -->
<settings>
    <global>
        <AutoDrop>true</AutoDrop>
        <Drop>Rusty Sword</Drop>
        <Pass />
        <Lot>Iron Ore</Lot>
        <Future format="one"><nested>  alpha &amp; beta </nested></Future>
        <Future format="two">keep both</Future>
    </global>
    <dawn>
        <Verbose>false</Verbose>
        <Drop />
        <Pass>Bronze Ingot</Pass>
    </dawn>
</settings>
<!-- Keep this after the root too -->
'''

ITEMS = {
    1: item_res.Item(1, "Rusty Sword"),
    2: item_res.Item(2, "Storage Slip 01", "moogle storage slip 01"),
    3: item_res.Item(3, "Storage Slip 02", "moogle storage slip 02"),
    4: item_res.Item(4, "Iron Ore"),
    4096: item_res.Item(4096, "Fire Crystal"),
}


@pytest.fixture
def file(tmp_path):
    file = tmp_path / "settings.xml"
    file.write_bytes(XML)
    return file


def test_lists_round_trip_with_override_and_unknown_bytes_intact(file):
    rules = treasury_rules.RulesFile(file)
    assert rules.values("dawn", "Drop") == ()
    assert rules.values("dawn", "Lot") == ("Iron Ore",)
    assert rules.render() == XML
    rules.set_values("global", "Pass", ("Iron Ore", "Bottle, Sealed"))
    rules.set_values("dawn", "Lot", ("Iron Ore", "A & B"))
    rules.set_values("night", "Drop", ("Storage Slip 01",))
    expected = rules.render()
    assert file.read_bytes() == XML
    backup = rules.save()
    assert backup.read_bytes() == XML
    assert file.read_bytes() == expected
    for line in XML.splitlines():
        if b"<Pass />" not in line:
            assert line in expected
    saved = treasury_rules.RulesFile(file)
    assert saved.values("dawn", "Pass") == ("Bronze Ingot",)
    assert saved.values("dawn", "Lot") == ("Iron Ore", "A & B")
    assert saved.values("global", "Pass") == ("Iron Ore", "Bottle, Sealed")
    assert saved.values("night", "Drop") == ("Storage Slip 01",)
    assert saved.values("dawn", "Drop") == ()


def test_changed_file_is_refused_before_backup(file):
    rules = treasury_rules.RulesFile(file)
    rules.set_values("global", "Drop", ("Storage Slip 01",))
    outside = XML.replace(b"Rusty Sword", b"Iron Ore")
    file.write_bytes(outside)
    with pytest.raises(ValueError, match="file changed"):
        rules.save()
    assert file.read_bytes() == outside
    assert list(file.parent.iterdir()) == [file]


def test_edit_never_overwrites_change_during_backup(file, monkeypatch):
    rules = treasury_rules.RulesFile(file)
    rules.set_values("global", "Drop", ("Storage Slip 01",))
    outside = XML.replace(b"Rusty Sword", b"Iron Ore")
    original_write = rules._write_sibling

    def race(payload, suffix):
        path = original_write(payload, suffix)
        if suffix == ".bak":
            file.write_bytes(outside)
        return path

    monkeypatch.setattr(rules, "_write_sibling", race)
    with pytest.raises(ValueError, match="file changed"):
        rules.save()
    assert file.read_bytes() == outside
    assert next(file.parent.glob("*.bak")).read_bytes() == XML


def test_group_search_expands_and_warnings_match_short_and_log_names():
    names = treasury_rules.ItemNames(ITEMS)
    assert names.search("storage slip") == ["Storage Slip 01", "Storage Slip 02"]
    assert names.search("moogle storage slip 0?") == ["Storage Slip 01", "Storage Slip 02"]
    assert names.search("crystals") == ["Fire Crystal"]
    owned = [{"name": "Storage Slip 01", "item_id": 2, "character": "Dawn", "bag": "Mog Safe 2"},
             {"name": "Storage Slip 02", "character": "Night", "bag": "Wardrobe 8"}]
    wishlist = [{"name": "Moogle Storage Slip 02"}]
    assert names.matches(["storage slip"], owned, wishlist) == ([], [])
    assert names.matches(names.search("storage slip"), owned, wishlist) == (
        ["Storage Slip 01 · Dawn, Mog Safe 2", "Storage Slip 02 · Night, Wardrobe 8"],
        ["Moogle Storage Slip 02"],
    )


def test_editor_requires_preview_and_drop_confirmation_and_manual_reload(qtbot, file, monkeypatch):
    commands = []
    inventory = [{"name": "Storage Slip 01", "item_id": 2, "bag": "Mog Safe 2", "character": "Dawn"}]
    ctx = SimpleNamespace(windower_dir=str(file.parent), inventory_snapshot={"Dawn": inventory},
                          all_inventory=lambda: list(inventory), db=SimpleNamespace(data={"wishlist": []}),
                          bridge=SimpleNamespace(connected=True, send=commands.append))
    monkeypatch.setattr(item_res, "all_items", lambda _: ITEMS)
    editor = treasury_editor.TreasuryEditor(None, ctx, file)
    qtbot.addWidget(editor)
    editor.tabs.setCurrentIndex(2)
    editor.search.setText("storage slip")
    editor.results.item(0).setSelected(True)
    editor._add()
    preview = []
    confirmations = []
    monkeypatch.setattr(editor, "_show_preview", lambda text: preview.append(text) or True)
    monkeypatch.setattr(editor, "_confirm", lambda *args: confirmations.append(args) or False)
    editor._review()
    assert "Storage Slip 01 · Dawn, Mog Safe 2" in preview[0]
    assert confirmations[0][0] == "Save these Drop rules?"
    assert file.read_bytes() == XML
    assert commands == []
    monkeypatch.setattr(editor, "_confirm", lambda *args: confirmations.append(args) or True)
    editor._review()
    assert treasury_rules.RulesFile(file).values("global", "Drop") == ("Rusty Sword", "Storage Slip 01")
    assert commands == []
    editor._reload()
    assert confirmations[-1][0] == "Reload Treasury?"
    assert commands == ["CMD|lua reload treasury"]


def test_generic_treasury_settings_preserve_separate_list_review(qtbot, file, monkeypatch):
    from vanadiel_nexus.ui import addon_settings_dialog

    def unexpected(*_args):
        pytest.fail("Saving other Treasury settings must never reload the addon.")

    monkeypatch.setattr(addon_settings_dialog.xs, "settings_files", lambda _: [str(file)])
    ctx = SimpleNamespace(inventory_snapshot={}, bridge=SimpleNamespace(connected=True, state={}, addon=unexpected))
    dialog = addon_settings_dialog.AddonSettingsDialog(
        None, ctx, {"name": "Treasury", "folder": str(file.parent)})
    qtbot.addWidget(dialog)
    edited_tags = {element.tag for element, _ in dialog.editors}
    assert {"AutoDrop", "Verbose"} <= edited_tags
    assert not edited_tags.intersection(treasury_rules.LISTS)
    dialog._save()
    assert treasury_rules.RulesFile(file).values("global", "Drop") == ("Rusty Sword",)


def test_auto_drop_is_read_per_character_and_falls_back_to_everyone(tmp_path):
    path = tmp_path / "settings.xml"
    path.write_text("<settings><global><AutoDrop>false</AutoDrop></global>"
                    "<dawn><AutoDrop>true</AutoDrop></dawn><dusk /></settings>", encoding="utf-8")
    rules = treasury_rules.RulesFile(path)
    assert [rules.auto_drop(scope) for scope in ("global", "dawn", "dusk", "nobody")] == [False, True, False, False]


def test_unknown_names_are_found_only_with_an_item_list():
    names = treasury_rules.ItemNames(ITEMS)
    assert names.unknown(("rusty sword", "Rusty Swrod")) == ("Rusty Swrod",)
    assert treasury_rules.ItemNames({}).unknown(("Rusty Swrod",)) == ()


def test_editor_marks_unknown_names_blocks_typed_names_and_shows_autodrop(qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QCheckBox

    path = tmp_path / "settings.xml"
    path.write_text(
        "<settings>"
        "<global><AutoDrop>false</AutoDrop><Pass>Rusty Sword,Rusty Swrod</Pass><Drop>Rusty Sword</Drop></global>"
        "<dawn><AutoDrop>true</AutoDrop><Drop>Iron Ore</Drop></dawn>"
        "<dusk><Drop>Iron Ore</Drop></dusk>"
        "</settings>",
        encoding="utf-8",
    )
    ctx = SimpleNamespace(
        windower_dir=str(tmp_path),
        inventory_snapshot={"Dawn": [], "Dusk": []},
        all_inventory=lambda: [],
        db=SimpleNamespace(data={"wishlist": []}),
        bridge=SimpleNamespace(connected=False),
    )
    monkeypatch.setattr(item_res, "all_items", lambda _: ITEMS)
    editor = treasury_editor.TreasuryEditor(None, ctx, path)
    qtbot.addWidget(editor)

    # Unknown name marked in Pass list and removable
    labels = [editor.rules_list.item(i).text() for i in range(editor.rules_list.count())]
    assert labels == ["Rusty Sword", "Rusty Swrod — no item has this name"]
    editor.rules_list.item(1).setSelected(True)
    QTest.mouseClick(editor.panel.remove_btn, Qt.LeftButton)
    assert editor.rules.values("global", "Pass") == ("Rusty Sword",)

    # Typing a made-up name only searches; cannot be added via Enter or Add selected
    editor.search.setFocus()
    QTest.keyClicks(editor.search, "MadeUpCrystal")
    QTest.keyClick(editor.search, Qt.Key_Return)
    assert editor.results.count() == 0
    assert not editor.panel.add_btn.isEnabled()
    editor._add()
    assert editor.rules.values("global", "Pass") == ("Rusty Sword",)

    # Drop list: AutoDrop readout (off, on, inherited) with no switch + pool pass note
    editor.tabs.setCurrentIndex(2)
    assert "AutoDrop is off for Everyone" in editor.panel.autodrop_label.text()
    assert "passes on every Drop item" in editor.panel.drop_pool_note.text()
    assert not editor.panel.findChildren(QCheckBox)

    editor.scope.setCurrentIndex(editor.scope.findData("dawn"))
    assert "AutoDrop is on for Dawn: Treasury throws these away" in editor.panel.autodrop_label.text()
    assert editor.panel.autodrop_inherited_label.isHidden()

    editor.scope.setCurrentIndex(editor.scope.findData("dusk"))
    assert "AutoDrop is off for Dusk" in editor.panel.autodrop_label.text()
    assert not editor.panel.autodrop_inherited_label.isHidden()


def test_editor_marks_nothing_unknown_when_item_list_missing(qtbot, tmp_path, monkeypatch):
    path = tmp_path / "settings.xml"
    path.write_text("<settings><global><Pass>Rusty Swrod</Pass></global></settings>", encoding="utf-8")
    ctx = SimpleNamespace(
        windower_dir=str(tmp_path),
        inventory_snapshot={},
        all_inventory=lambda: [],
        db=SimpleNamespace(data={"wishlist": []}),
        bridge=SimpleNamespace(connected=False),
    )
    monkeypatch.setattr(item_res, "all_items", lambda _: {})
    editor = treasury_editor.TreasuryEditor(None, ctx, path)
    qtbot.addWidget(editor)

    assert editor.rules_list.count() == 1
    assert editor.rules_list.item(0).text() == "Rusty Swrod"
    assert editor.panel.unknown_count_label.isHidden()
