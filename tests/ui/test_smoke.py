"""The window builds, every page opens, and editing round-trips through the database."""
import os

import pytest

from tests.conftest import dispose_qobject

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _load_real_fonts(app):
    """Cinzel ships with the app; Windows' offscreen plugin has no font fallback, so add Segoe UI by hand."""
    import sys
    from pathlib import Path
    from PySide6.QtGui import QFontDatabase
    from vanadiel_nexus.core import paths
    QFontDatabase.addApplicationFont(paths.resource_path('fonts', 'Cinzel.ttf'))
    if sys.platform == "win32" and app.platformName() == "offscreen":
        fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        for name in ("SegUIVar.ttf", "segoeui.ttf", "seguisb.ttf"):
            QFontDatabase.addApplicationFont(str(fonts / name))


@pytest.fixture
def window(qapp, qtbot, tmp_path, monkeypatch):
    import json

    windower = tmp_path / "Windower4"
    addon = windower / "addons" / "Demo"
    addon.mkdir(parents=True)
    (addon / "Demo.lua").write_text("_addon.name = 'Demo'\n", encoding="utf-8")
    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path))
    (tmp_path / "settings.json").write_text(json.dumps({
        "setup_dismissed": True, "windower_dir": str(windower),
    }), encoding="utf-8")
    from vanadiel_nexus import __version__
    from vanadiel_nexus.ui import theme
    from vanadiel_nexus.ui.context import AppContext
    from vanadiel_nexus.ui.main_window import MainWindow

    _load_real_fonts(qapp)  # the sidebar sizes itself to its text (I1), so measure with the app's fonts
    ctx = AppContext(__version__)
    if qapp.styleSheet() != theme.stylesheet():
        theme.apply(qapp)
    from PySide6.QtCore import QEvent, QObject

    class _FlashWatch(QObject):
        """Note every widget shown as its own window while the app is built (owner 2026-12-18: tiny flashes)."""
        def __init__(self):
            super().__init__()
            self.flashes = []

        def eventFilter(self, obj, event):
            if (event.type() == QEvent.Show and obj.isWidgetType() and obj.isWindow()
                    and type(obj).__name__ not in ('MainWindow', 'QTipLabel', 'QMenu')):
                self.flashes.append(f'{type(obj).__name__} {obj.objectName()}'.strip())
            return False

    watch = _FlashWatch()
    qapp.installEventFilter(watch)
    try:
        win = MainWindow(ctx)
        win.show()
        for page in win.pages:
            win.show_page(page.key)
            qapp.processEvents()
    finally:
        qapp.removeEventFilter(watch)
    win._test_flashes = watch.flashes
    sets_panel = win._sets_page().panel
    qtbot.addWidget(win)
    try:
        yield win
    finally:
        dispose_qobject(win)
        # The Sets detail panel can remain parentless before its first layout.
        dispose_qobject(sets_panel)
        dispose_qobject(ctx)


def test_every_page_opens(window):
    for page in window.pages:
        window.show_page(page.key)
        assert window.stack.currentWidget() is page
        assert window.page_title.text() == page.title


def test_sidebar_collapses_in_narrow_window(window, qtbot):
    window.resize(950, 700)
    qtbot.waitUntil(lambda: window.sidebar.width() == 64, timeout=2000)
    window.resize(1300, 800)
    qtbot.waitUntil(lambda: window.sidebar.width() == 220, timeout=2000)


def test_sidebar_fits_its_text_at_130_percent(window, qtbot):
    """I1 (2026-12-08): at 130% the brand and "Skillchain Calculator" were cut off in a 220px sidebar."""
    from PySide6.QtWidgets import QApplication
    from vanadiel_nexus.ui import theme
    window.resize(1300, 800)
    try:
        window.apply_text_scale(1.3)
        qtbot.waitUntil(lambda: window.sidebar.width() > 220, timeout=2000)
        room = window.sidebar.width() - 20  # the sidebar's left and right margins
        assert window.brand.sizeHint().width() <= room
        assert all(b.sizeHint().width() <= room for b in window.nav_buttons)
    finally:
        window.apply_text_scale(1.0)
        QApplication.instance().setStyleSheet(theme.stylesheet())
    qtbot.waitUntil(lambda: window.sidebar.width() == 220, timeout=2000)


def test_sidebar_labels_line_up(window, qtbot):
    """LC-9: glyphs are drawn as same-size icons, so the label text starts at the same x on every entry."""
    window.resize(1300, 800)
    qtbot.waitUntil(lambda: window.sidebar.width() == 220, timeout=2000)
    sizes = {(b.iconSize().width(), b.iconSize().height()) for b in window.nav_buttons}
    assert len(sizes) == 1
    for button, page in zip(window.nav_buttons, window.pages):
        assert button.text().replace("&&", "&") == page.title   # no glyph in the text, so glyph widths can't shift it
        assert not button.icon().isNull()
    window.resize(950, 700)
    qtbot.waitUntil(lambda: window.sidebar.width() == 64, timeout=2000)
    assert all(b.text() == "" and not b.icon().isNull() for b in window.nav_buttons)


def test_gear_page_is_named_jse_and_prema(window):
    """LC-10: the page says what it tracks; the & shows as & on the button, not as a shortcut underline."""
    window.resize(1300, 800)
    gear = next(p for p in window.pages if p.key == "gear")
    assert gear.title == "JSE & PREMA"
    button = window.nav_buttons[window.pages.index(gear)]
    assert button.text() == "JSE && PREMA"


def test_wishlist_goal_step_saves(window):
    prior = {"id": "step", "title": "Step goal", "job": "All", "current": 3, "target": 10,
             "unit": "Alexandrite", "note": "Save for a mythic", "pinned": True, "fromWishlist": "wl-old"}
    window.ctx.db.data["checkpoints"].append(dict(prior))
    window.ctx.save_db()
    wish = next(p for p in window.pages if p.key == "wishlist")
    assert wish.title == "Wishlist & Goals"
    assert window.nav_buttons[window.pages.index(wish)].text() == "Wishlist && Goals"
    assert window.pages[0].tabs.count() == 2
    wish.job_combo.setCurrentText("All jobs")
    wish.tabs.setCurrentIndex(1)
    wish.goals.selectRow(0)
    row = wish.goals.selected_row()
    assert row == prior
    wish._step_goal(1)
    assert row["current"] == 4
    from vanadiel_nexus.core.database import Database
    saved = Database(window.ctx.data_dir).data["checkpoints"]
    assert next(c for c in saved if c["id"] == row["id"]) == {**prior, "current": 4}


def test_text_scale_applies(window):
    try:
        window.apply_text_scale(1.2)
        assert window.ctx.settings.get("text_scale") == 1.2
    finally:
        window.apply_text_scale(1.0)


def test_guide_counts_materials_from_inventory(window):
    ctx = window.ctx
    ctx.inventory_snapshot = {"Me": [{"name": "Pluton", "count": 900, "bag": "Mog Case"}]}
    ctx.db.data["checkpoints"].append({"id": "g1", "title": "Test goal", "job": "All", "current": 0, "target": 1,
                                       "materials": [{"name": "Pluton", "need": 1500}]})
    ctx.save_db()
    wish = next(p for p in window.pages if p.key == "wishlist")
    wish.tabs.setCurrentIndex(1)
    wish.job_combo.setCurrentText("All jobs")
    row = next(r for r in wish.goals.model_.rows if r.get("id") == "g1")
    assert round(row["_mat_pct"]) == 60
    wish.goals.select_row(row)
    assert "60%" in wish.goal_guide.bar_label.text()


def test_wishlist_track_as_goal_copies_materials(window):
    ctx = window.ctx
    ctx.db.data["wishlist"].append({"id": "wl-x", "name": "Test Earring", "job": "All",
                                    "materials": [{"name": "Kei's Shard", "need": 3}]})
    ctx.save_db()
    wish = next(p for p in window.pages if p.key == "wishlist")
    wish.job_combo.setCurrentText("All jobs")
    wish.table.select_row(next(r for r in wish.table.model_.rows if r["id"] == "wl-x"))
    wish._track_as_goal()
    wish._track_as_goal()  # second click must not duplicate
    goals = [g for g in ctx.db.data["checkpoints"] if g.get("fromWishlist") == "wl-x"]
    assert len(goals) == 1 and goals[0]["materials"][0]["need"] == 3


def test_addon_settings_dialog_edits_and_saves(window, tmp_path):
    from PySide6.QtWidgets import QCheckBox, QSpinBox

    from vanadiel_nexus.ui.addon_settings_dialog import AddonSettingsDialog

    folder = tmp_path / "addons" / "demo"
    (folder / "data").mkdir(parents=True)
    xml = folder / "data" / "settings.xml"
    xml.write_text('<?xml version="1.1" ?>\n<settings><global><pos><x>500</x></pos><show>true</show>'
                   "<bg><alpha>72</alpha><blue>0</blue><green>0</green><red>0</red></bg></global></settings>\n")
    dlg = AddonSettingsDialog(window, window.ctx, {"name": "demo", "folder": str(folder),
                                                   "settings_file": str(xml)})
    spin = dlg.tree.itemWidget(dlg.tree.topLevelItem(0).child(0).child(0), 1)
    assert isinstance(spin, QSpinBox)
    spin.setValue(640)
    check = dlg.tree.itemWidget(dlg.tree.topLevelItem(0).child(1), 1)
    assert isinstance(check, QCheckBox)
    check.setChecked(False)
    dlg._save()  # game not connected: writes immediately
    text = xml.read_text()
    assert "<x>640</x>" in text and "<show>false</show>" in text and text.startswith('<?xml version="1.1"')


def test_hotkey_conflict_chip_filters_to_one_key(window, qtbot):
    page = next(p for p in window.pages if p.key == "hotkeys")
    page._scan_done([
        {"norm_key": "F10", "system": "A", "action": "x", "conflict": True},
        {"norm_key": "CTRL+F10", "system": "B", "action": "y", "conflict": True},
        {"norm_key": "F9", "system": "C", "action": "z", "conflict": False},
    ])
    page.tab_buttons["Windower & addons"].click()

    def shown():
        return sum(1 for r in page._bind_rows if not r.isHidden())
    page._focus_key("F10")
    assert shown() == 1
    page._focus_key("")
    assert shown() == 3


def test_addon_update_results_show_in_table(window):
    page = next(p for p in window.pages if p.key == "addons")
    page.tabs.setCurrentIndex(1)
    rows = [r for r in page.table.model_.rows if r["kind"] == "addons"]
    assert [row["name"] for row in rows] == ["Demo"]
    name = rows[0]["name"]
    page._scan_done({name: {"status": "update_available", "changed": ["x.lua"], "source": {}, "prefix": "", "remote": {}}})
    assert page.update_all_btn.isVisibleTo(page) and "(1)" in page.update_all_btn.text()
    assert page._update_label(rows[0]) == "Update available"
    page._scan_done({name: {"status": "up_to_date", "changed": [], "source": {}}})
    assert not page.update_all_btn.isVisibleTo(page)


def _sets_page_with_swaps(window, qtbot):
    page = next(p for p in window.pages if p.key == 'sets')
    page._read_key = ('W', 'Alice', 'BLU', '')
    page.session_for('sets.Idle').stage('head', 23101, 'Hashishin Kavuk +3')
    page.session_for('sets.TP').stage('head', 23101, 'Hashishin Kavuk +3')
    page.session_for('sets.TP').stage('neck', 23106, 'Fotia Gorget')
    return page


def test_closing_with_staged_swaps_asks_first(window, qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    _sets_page_with_swaps(window, qtbot)
    asked = []
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: asked.append(a[2]) or QMessageBox.No)
    window.close()
    assert len(asked) == 1 and asked[0].startswith("3 staged swaps on 2 sets aren't saved. Discard?")         and window.isVisible()
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: QMessageBox.Yes)
    window.close()
    assert not window.isVisible()


def test_update_question_names_staged_swaps_and_skips_the_close_prompt(window, qtbot, monkeypatch):
    from vanadiel_nexus.core import updater
    from vanadiel_nexus.ui import update_dialog
    page = _sets_page_with_swaps(window, qtbot)
    asked = []
    monkeypatch.setattr(update_dialog, 'ask', lambda parent, info, current, staged: asked.append(staged) or True)
    monkeypatch.setattr(update_dialog, 'download', lambda parent, info, exe: 'swap.cmd')
    monkeypatch.setattr(updater, 'launch_swap', lambda script: None)
    window._offer_update({'version': '9.9.9', 'notes': '', 'url': 'x'})
    assert len(asked) == 1 and '3 staged swaps on 2 sets will be discarded.' in asked[0]
    assert not window.isVisible() and page.staged_summary() == (0, 0)


def test_failed_or_cancelled_update_keeps_the_app_open(window, monkeypatch):
    from vanadiel_nexus.core import updater
    from PySide6.QtWidgets import QMessageBox
    from vanadiel_nexus.ui import update_dialog
    swapped, shown = [], []
    monkeypatch.setattr(update_dialog, 'ask', lambda *a: True)
    monkeypatch.setattr(updater, 'launch_swap', swapped.append)
    monkeypatch.setattr(QMessageBox, 'critical', lambda *a: shown.append(a[2]))
    monkeypatch.setattr(update_dialog, 'download', lambda *a: '')
    window._offer_update({'version': '9.9.9', 'notes': '', 'url': 'x'})
    assert window.isVisible() and not shown

    def fail(*a):
        raise RuntimeError('connection dropped')
    monkeypatch.setattr(update_dialog, 'download', fail)
    window._offer_update({'version': '9.9.9', 'notes': '', 'url': 'x'})
    assert window.isVisible() and not swapped
    assert len(shown) == 1 and 'nothing changed' in shown[0] and 'connection dropped' in shown[0]


def test_update_question_is_unchanged_without_staged_swaps(window, qtbot, monkeypatch):
    from vanadiel_nexus.ui import update_dialog
    asked = []
    monkeypatch.setattr(update_dialog, 'ask', lambda parent, info, current, staged: asked.append((current, staged)) or False)
    window._offer_update({'version': '9.9.9', 'notes': '', 'url': 'x'})
    assert asked == [(window.ctx.version, '')]
    assert window.isVisible()   # Later keeps the app open


def test_compare_in_sets_shows_sets_only_when_sets_accepts(window, monkeypatch):
    sets_page = window._sets_page()
    window.show_page('guides')
    monkeypatch.setattr(sets_page, 'compare_from_guide', lambda *a: False)
    assert not window.compare_in_sets('Alice', 'BLU', 'head', 1, 'Thing')
    assert window.stack.currentWidget().key == 'guides'
    monkeypatch.setattr(sets_page, 'compare_from_guide', lambda *a: True)
    assert window.compare_in_sets('Alice', 'BLU', 'head', 1, 'Thing')
    assert window.stack.currentWidget().key == 'sets'


@pytest.mark.parametrize(("sub", "label"), [("", "Alice · WHM"), ("RDM", "Alice · WHM/RDM")])
def test_game_pill_labels_the_available_jobs(window, sub, label):
    window._on_game_state({"player_name": "Alice", "main_job": "WHM", "sub_job": sub})
    assert window.game_pill.text() == label


def test_jse_and_wishlist_fit_text_with_narrow_saved_columns_at_130_percent(window, qapp):
    from PySide6.QtCore import QRect
    from PySide6.QtWidgets import QStyle, QStyleOptionViewItem
    from vanadiel_nexus.ui import widgets
    from vanadiel_nexus.ui.pages.gear import GearPage
    from vanadiel_nexus.ui.pages.wishlist import WishlistPage

    ctx = window.ctx
    old_store = widgets.DataTable.store
    widgets.DataTable.store = ctx.settings
    ctx.settings.set('columns:gear-jse', [48] * 7)
    ctx.settings.set('columns:wishlist', [48] * 7)
    ctx.set_job('RDM')
    ctx.db.data['wishlist'] = [{
        'id': 'test', 'name': 'Test necklace', 'job': 'RDM', 'slot': 'Neck (All Jobs)',
        'sourceType': 'Dynamis - Divergence', 'zone': 'Windurst (Dynamis)',
    }]
    gear = GearPage(ctx)
    wishlist = WishlistPage(ctx)
    try:
        # Open the tables before increasing the setting, as with a running app.
        gear.resize(1300, 800)
        wishlist.resize(1300, 800)
        gear.show()
        wishlist.show()
        wishlist._have[id(ctx.db.data['wishlist'][0])] = 'Upgrade (have base item)'
        wishlist.table.set_rows(ctx.db.data['wishlist'])
        window.apply_text_scale(1.3)
        qapp.processEvents()
        for table, columns in [(gear.jse, (0, 1, 2)), (wishlist.table, (1, 2, 3, 4, 5))]:
            assert table.proxy.rowCount()
            for row in range(table.proxy.rowCount()):
                for column in columns:
                    index = table.proxy.index(row, column)
                    option = QStyleOptionViewItem()
                    option.initFrom(table)
                    table.itemDelegateForIndex(index).initStyleOption(option, index)
                    option.rect = QRect(0, 0, table.columnWidth(column), table.rowHeight(row))
                    text_rect = table.style().subElementRect(QStyle.SE_ItemViewItemText, option, table)
                    assert option.fontMetrics.horizontalAdvance(option.text) <= text_rect.width(), option.text
        gear.guide.show_row({'name': 'Test item'})
        label = gear.guide.bar_label
        assert label.text().startswith('No materials listed yet.')
        assert label.heightForWidth(210) > label.fontMetrics().height()
    finally:
        window.apply_text_scale(1.0)
        dispose_qobject(gear)
        dispose_qobject(wishlist)
        widgets.DataTable.store = old_store


def test_every_divider_remembers_where_it_was_left(window):
    """Owner 2026-12-18: any divider in any window keeps where the player left it.
    Sets keeps its own widths (sets_tree_width / sets_panel_width), so it's the one exception."""
    from vanadiel_nexus.ui import widgets
    forgetful = []
    for page in window.pages:
        for split in page.findChildren(widgets.Splitter):
            if page.key != 'sets' and getattr(split, '_memory', None) is None:
                forgetful.append(page.key)
    assert not forgetful, f'dividers with no memory on: {forgetful}'


def test_no_widget_flashes_as_its_own_window_at_startup(window):
    """Owner 2026-12-18: ~20 tiny windows flashed while the app started (widgets shown before they had a parent)."""
    assert window._test_flashes == []
