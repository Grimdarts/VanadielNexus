"""The Sets page with read_job replaced by canned results: no Lua runs here."""
import dataclasses
import os
import shutil
import threading
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QCoreApplication, QEvent, Qt  # noqa: E402

from vanadiel_nexus.core import gearswap_files, gearswap_reader  # noqa: E402
from vanadiel_nexus.core.gearswap_reader import JobRead, Piece, SetRead  # noqa: E402

FIXTURE = Path(__file__).parents[1] / 'fixtures' / 'gearswap'


def piece(slot, name, **kw):
    return Piece(slot=slot, original_key=slot, name=name, **kw)


def job_read(character='Alice', job='BLU', sub='', **kw):
    sets = [
        SetRead('sets.Idle.Standard', ['Idle', 'Standard'], {'head': piece('head', 'Hashishin Kavuk +2')}),
        SetRead('sets.SavageBlade.Attack', ['SavageBlade', 'Attack'], {
            'head': piece('head', 'Hashishin Kavuk +2'),
            'ring1': piece('ring1', 'Sroda Ring'),
            'ring2': piece('ring2', 'Sroda Ring'),
            'neck': piece('neck', 'Fotia Gorget'),
            'body': piece('body', 'Nyame Mail'),
            'hands': piece('hands', 'Nyame Gauntlets'),
            'legs': piece('legs', 'Nyame Flanchard'),
            'feet': Piece(slot='feet', original_key='feet', empty=True),
        }, aliases=['sets.savage']),
        SetRead('sets.Blank', ['Blank'], {}, empty_in_file=True),
    ]
    defaults = dict(sets=sets, read_at=1.0)
    defaults.update(kw)
    return JobRead(character, job, sub, f'C:/x/{character}_{job}.lua', False, {}, **defaults)


def row(item_id, name, bag='Wardrobe 3', character='Alice'):
    return {'item_id': item_id, 'name': name, 'bag': bag, 'augments': '', 'count': 1, 'character': character}


class FakeReader:
    def __init__(self):
        self.calls = []
        self.results = {}
        self.gate = None

    def __call__(self, windower_dir, character, job, sub_job='', force=False, **_kw):
        self.calls.append((character, job, sub_job, force))
        if self.gate is not None:
            self.gate.wait(5)
        result = self.results.get(job)
        return result if result is not None else job_read(character, job, sub_job)


@pytest.fixture
def setup(qtbot, tmp_path, monkeypatch):
    tree = tmp_path / 'Windower'
    shutil.copytree(FIXTURE, tree)
    data = tree / 'addons' / 'GearSwap' / 'data'
    data.mkdir(parents=True, exist_ok=True)  # empty folder named data/ isn't in git (.gitignore)
    (data / 'Alice_BLU.lua').write_text('-- test', encoding='utf-8')
    (data / 'Alice_RUN.lua').write_text('-- test', encoding='utf-8')
    (data / 'Bob_SMN.lua').write_text('-- test', encoding='utf-8')
    monkeypatch.setenv('VN_DATA_DIR', str(tmp_path / 'data'))
    fake = FakeReader()
    monkeypatch.setattr(gearswap_reader, 'read_job', fake)
    from vanadiel_nexus import __version__
    from vanadiel_nexus.ui.context import AppContext
    ctx = AppContext(__version__)
    ctx.windower_dir = str(tree)
    ctx.inventory_snapshot = {'Alice': [row(23100, 'Hashishin Kavuk +2'), row(23110, 'Sroda Ring', 'Mog Safe 1'),
                                        row(23106, 'Fotia Gorget')]}
    ctx.bridge.state = {}
    yield ctx, fake
    # Dispose of the fixture's bridge and its sweep timer on the GUI thread.
    # A later read worker can run Python GC while Qt is still dispatching timers.
    ctx.deleteLater()
    QCoreApplication.sendPostedEvents(ctx, QEvent.Type.DeferredDelete)


def make_page(qtbot, ctx, show=True):
    from vanadiel_nexus.ui.pages.sets import SetsPage
    page = SetsPage(ctx)
    qtbot.addWidget(page)
    page.resize(1100, 760)
    if show:
        page.show()
        page.on_shown()
        wait(qtbot, page)
    return page


def wait(qtbot, page):
    qtbot.waitUntil(lambda: not page._busy and page.read is not None, timeout=5000)


def test_setup_disposes_the_bridge_timer_on_teardown(request):
    from shiboken6 import isValid

    def verify_disposed():
        assert not isValid(ctx)
        assert not isValid(bridge)
        assert not isValid(sweep)

    # Register before requesting setup so this check runs after its teardown.
    request.addfinalizer(verify_disposed)
    ctx, _fake = request.getfixturevalue('setup')
    bridge = ctx.bridge
    sweep = bridge._sweep
    assert not sweep.isActive()


def test_unshown_sets_page_disposes_its_hidden_detail_panel(qapp, setup):
    from shiboken6 import isValid

    from tests.conftest import dispose_qobject
    from vanadiel_nexus.ui.pages.sets import SetsPage

    ctx, _fake = setup
    page = SetsPage(ctx)
    panel = page.panel
    try:
        assert page._wide is None and panel.isHidden()
        dispose_qobject(page)
        assert not isValid(panel)
    finally:
        dispose_qobject(page)
        # Clean up a parentless panel if the ownership regression returns.
        dispose_qobject(panel)


def test_sidebar_order_matches_owners_layout():
    """The owner, 2026-11-29: JSE, Inventory, Wishlist, Sets, Guides, Skillchains, Map, Addons, Layout, Hotkeys, G13."""
    from vanadiel_nexus.ui.main_window import NAV
    assert [cls.__name__ for _icon, cls in NAV] == [
        "GearPage", "InventoryPage", "WishlistPage", "SetsPage", "GuidesPage", "SkillchainsPage",
        "WorldMapPage", "AddonsPage", "LayoutPage", "HotkeysPage", "G13Page"]


def test_construction_does_no_io_and_first_show_reads_once(qtbot, setup, monkeypatch):
    ctx, fake = setup
    looked = []
    real_find = gearswap_files.find_job_file
    monkeypatch.setattr(gearswap_files, 'find_job_file', lambda *a, **k: looked.append(a) or real_find(*a, **k))
    page = make_page(qtbot, ctx, show=False)
    assert looked == [] and fake.calls == [] and page.character_combo.count() == 0
    page.show()
    page.on_shown()
    wait(qtbot, page)
    assert fake.calls == [('Alice', 'BLU', '', False)]


def test_pickers_list_file_only_characters_and_disable_jobs_without_a_file(qtbot, setup):
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    names = [page.character_combo.itemText(i) for i in range(page.character_combo.count())]
    assert names == ['Alice', 'Bob']  # Bob has a job file but no snapshot
    model = page.job_combo.model()
    enabled = {page.job_combo.itemData(i): model.item(i).isEnabled() for i in range(page.job_combo.count())}
    assert enabled['BLU'] and enabled['RUN'] and not enabled['SMN'] and not enabled['WAR']
    assert page.job_combo.itemText(page.job_combo.findData('WAR')) == 'WAR (no file)'
    assert 'All' not in enabled


def test_grid_tree_header_and_needs_attention(qtbot, setup):
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    assert page.current_path == 'sets.SavageBlade.Attack'  # the first set needing attention is auto-selected
    grid = page.grid
    assert grid.cell('head').state == 'owned' and grid.cell('head').caption == 'Wardrobe 3'
    assert grid.cell('ring1').state == 'unreachable' and grid.cell('ring1').caption == '⚠ Mog Safe 1'
    assert grid.cell('ring2').state == 'missing' and grid.cell('ring2').caption == 'only 1 owned'
    assert grid.cell('feet').state == 'empty' and grid.cell('main').state == 'not_set'
    assert page.verdict.text() == '⚠ 5 need attention'
    assert page.path_label.text() == 'SavageBlade.Attack · also called savage'
    assert page.set_caption.text() == 'Weapon skill · Alice_BLU.lua · 8/16 set'
    rows = [r for r in page.attention_rows if not r.isHidden()]
    assert len(rows) == 4 and page.more_label.text() == '+1 more' and not page.more_label.isHidden()
    assert [r.text() for r in rows] == [  # grid order
        'Body: Nyame Mail: not owned.', 'Hands: Nyame Gauntlets: not owned.',
        "Ring 1: Sroda Ring is in Mog Safe 1. GearSwap can't equip it from there.", 'Ring 2: Sroda Ring: only 1 owned.']
    rows[3].clicked.emit()
    assert grid.selected() == 'ring2' and page.panel_slot.text() == 'Ring 2'


def test_tree_groups_aliases_and_empty_sets(qtbot, setup):
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    groups = [page.tree.topLevelItem(i).text(0) for i in range(page.tree.topLevelItemCount())]
    assert groups == ['Idle (1)', 'Weapon skill (1)', 'Other (1)']
    ws = page.tree.topLevelItem(1)
    assert [ws.child(i).text(0) for i in range(ws.childCount())] == ['SavageBlade.Attack', '↪ savage']
    assert ws.child(0).text(1) == '⚠ 5'
    assert page.tree.topLevelItem(2).child(0).text(0) == 'Blank (empty in file)'
    page.tree.setCurrentItem(page.tree.topLevelItem(0).child(0))
    assert page.current_path == 'sets.Idle.Standard' and page.verdict.text() == '✓ All pieces owned'
    page.tree.setCurrentItem(ws.child(1))  # an alias row selects its canonical set
    assert page.tree.currentItem() is ws.child(0) and page.current_path == 'sets.SavageBlade.Attack'


def test_search_matches_items_and_shows_no_match_with_clear(qtbot, setup):
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    page.toolbar.search.setText('fotia')
    visible = [page.tree.topLevelItem(i).text(0) for i in range(page.tree.topLevelItemCount())
               if not page.tree.topLevelItem(i).isHidden()]
    assert visible == ['Weapon skill (1)']
    page.toolbar.search.setText('savage')
    assert not page.tree.topLevelItem(1).child(1).isHidden()  # aliases match too
    page.toolbar.search.setText('zzz')
    assert page.no_match.isVisibleTo(page) and not page.tree.isVisibleTo(page)
    assert page.no_match_label.text() == 'No set or item matches "zzz"'
    page.toolbar.search.clear()
    assert page.tree.isVisibleTo(page) and not page.no_match.isVisibleTo(page)


def test_partial_read_shows_the_amber_strip(qtbot, setup):
    ctx, fake = setup
    fake.results['BLU'] = job_read(error='Alice_BLU.lua:9: boom', error_details='traceback', partial=True)
    page = make_page(qtbot, ctx)
    assert page.body.currentWidget() is page.workspace
    assert page.strip.isVisibleTo(page) and page.strip_label.text() == 'Read incomplete: some sets may be missing'
    page.strip_details_btn.click()
    assert 'boom' in page.details.toPlainText() and page.details.isVisibleTo(page)


def test_read_errors_and_missing_file_show_a_card(qtbot, setup):
    ctx, fake = setup
    fake.results['BLU'] = job_read(sets=[], error='took too long to load (over 10 s)')
    page = make_page(qtbot, ctx)
    assert page.body.currentWidget() is page.message
    assert page.message.title.text() == "Couldn't read Alice_BLU.lua: took too long to load (over 10 s)"
    assert page.message.action.text() == 'Retry'
    fake.results['BLU'] = JobRead('Alice', 'BLU', '', '', False, {}, error=gearswap_reader.NO_FILE)
    page.request(force=True)
    wait(qtbot, page)
    qtbot.waitUntil(lambda: page.message.title.text().startswith('No GearSwap file'))
    assert "Alice's BLU" in page.message.title.text() and 'data' in page.message.details.toPlainText()
    assert page.toolbar.isEnabled()  # other jobs still work


def test_snapshot_absent_and_empty_messages(qtbot, setup):
    ctx, _fake = setup
    ctx.inventory_snapshot = {}
    page = make_page(qtbot, ctx)
    assert page.verdict.text() == 'No inventory snapshot'
    assert page.grid.cell('head').state == 'no_snapshot'
    assert page.strip_label.text() == 'Log in with the Nexus addon running to see what you own'
    ctx.inventory_snapshot = {'Alice': []}
    ctx.inventory_changed.emit()
    assert page.strip_label.text() == 'No items recorded for Alice.'
    assert page.grid.cell('head').state == 'missing'


def test_set_with_no_gear_never_says_all_pieces_owned(qtbot, setup):
    """LC-13 / I-15: a starter set with every slot open says so, not "All pieces owned"."""
    ctx, fake = setup
    fake.results['BLU'] = job_read(sets=[SetRead('sets.idle', ['idle'], {})])
    page = make_page(qtbot, ctx)
    page.tree.setCurrentItem(page.tree.topLevelItem(0).child(0))
    assert page.current_path == 'sets.idle'
    assert page.verdict.text() == 'No gear in this set yet'


def test_inventory_change_recolours_without_running_lua(qtbot, setup):
    ctx, fake = setup
    page = make_page(qtbot, ctx)
    calls = len(fake.calls)
    ctx.inventory_snapshot['Alice'].append(row(23110, 'Sroda Ring', 'Wardrobe 2'))
    ctx.inventory_changed.emit()
    assert len(fake.calls) == calls
    assert page.grid.cell('ring1').state == 'owned' and page.grid.cell('ring2').state == 'unreachable'
    assert page.grid.cell('ring1').changed  # outlined once after the change


def test_quick_job_changes_read_at_most_twice_and_draw_the_last(qtbot, setup):
    ctx, fake = setup
    page = make_page(qtbot, ctx)
    fake.calls.clear()
    fake.gate = threading.Event()
    fake.results['RUN'] = job_read(job='RUN', sets=[SetRead('sets.RunOnly', ['RunOnly'], {})])
    for job in ('RUN', 'BLU', 'RUN', 'BLU', 'RUN'):
        page.job_combo.setCurrentIndex(page.job_combo.findData(job))
        page._manual_pick()
    fake.gate.set()
    qtbot.waitUntil(lambda: not page._busy and page.read.job == 'RUN', timeout=5000)
    assert len(fake.calls) <= 2
    assert [s.path for s in page.read.sets] == ['sets.RunOnly']


def test_stale_result_is_not_drawn(qtbot, setup):
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    page._latest = 99
    page._read_done(98, job_read(job='RUN', sets=[]))
    assert page.read.job == 'BLU'


def test_character_choice_is_saved_and_restored(qtbot, setup):
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    page.character_combo.setCurrentText('Bob')
    page._character_picked(page.character_combo.currentIndex())
    assert ctx.settings.get('sets_character') == 'Bob'
    assert page.job_combo.currentData() == 'SMN'
    again = make_page(qtbot, ctx)
    assert again.character_combo.currentText() == 'Bob'


def test_follows_the_game_until_a_job_is_picked_by_hand(qtbot, setup):
    ctx, fake = setup
    page = make_page(qtbot, ctx)
    ctx.bridge.state = {'player_name': 'Alice', 'main_job': 'RUN', 'sub_job': 'WAR'}
    ctx.bridge.state_received.emit(ctx.bridge.state)
    qtbot.waitUntil(lambda: not page._busy and page.read.job == 'RUN', timeout=5000)
    assert page.sub_combo.currentText() == 'WAR' and page.follow_btn.isHidden()
    page.job_combo.setCurrentIndex(page.job_combo.findData('BLU'))
    page._manual_pick()
    wait(qtbot, page)
    ctx.bridge.state_received.emit(ctx.bridge.state)
    assert page.job_combo.currentData() == 'BLU'  # pinned
    assert page.follow_label.text() == 'Game is on RUN/WAR ·' and not page.follow_btn.isHidden()
    page.follow_btn.click()
    qtbot.waitUntil(lambda: not page._busy and page.read.job == 'RUN', timeout=5000)
    assert page.follow_btn.isHidden()


def test_showing_again_rereads_and_keeps_the_selection(qtbot, setup):
    ctx, fake = setup
    page = make_page(qtbot, ctx)
    page.tree.setCurrentItem(page.tree.topLevelItem(0).child(0))
    page.grid.select('head')
    page._cell_clicked('head')
    calls = len(fake.calls)
    page.on_shown()
    wait(qtbot, page)
    qtbot.waitUntil(lambda: len(fake.calls) == calls + 1)
    qtbot.waitUntil(lambda: not page._busy)
    assert page.current_path == 'sets.Idle.Standard' and page.grid.selected() == 'head'


def test_keyboard_shortcuts_and_narrow_panel(qtbot, setup):
    ctx, fake = setup
    page = make_page(qtbot, ctx)
    page.resize(900, 600)
    qtbot.waitUntil(lambda: page._wide is False)
    page.grid.setFocus()
    qtbot.keyClick(page.grid, Qt.Key_Return)
    assert page.panel.isVisible() and page.panel_slot.text() == 'Main'
    qtbot.keyClick(page.grid, Qt.Key_Escape)
    assert not page.panel.isVisible()
    calls = len(fake.calls)
    qtbot.keyClick(page.grid, Qt.Key_F5)
    wait(qtbot, page)
    qtbot.waitUntil(lambda: len(fake.calls) == calls + 1)
    assert fake.calls[-1][3] is True  # F5 = Reload files (force)
    qtbot.keyClick(page.grid, Qt.Key_F, Qt.ControlModifier)
    assert page.toolbar.search.hasFocus()
    qtbot.waitUntil(lambda: not page._busy)


def test_wide_window_docks_the_panel(qtbot, setup):
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    page.resize(1500, 900)
    qtbot.waitUntil(lambda: page._wide is True)
    assert page.split.count() == 3 and page.split.widget(2) is page.panel
    assert page.panel_placeholder.text() == 'Click a slot to see what you own for it.'


def test_no_windower_folder_asks_for_one(qtbot, setup):
    ctx, fake = setup
    ctx.windower_dir = ''
    page = make_page(qtbot, ctx, show=False)
    page.show()
    page.on_shown()
    assert page.message.title.text() == 'Choose your Windower folder in Settings'
    assert fake.calls == []


def test_default_character_is_one_with_job_files(qtbot, setup):
    ctx, _fake = setup
    ctx.inventory_snapshot = {'Aaron': [row(23100, 'x', character='Aaron')], **ctx.inventory_snapshot}
    page = make_page(qtbot, ctx)
    assert page.character_combo.itemText(0) == 'Aaron' and page.character_combo.currentText() == 'Alice'


def replacement_groups(page):
    return [page.replacement_list.topLevelItem(i) for i in range(page.replacement_list.topLevelItemCount())]


def select_replacement(page, name):
    for group in replacement_groups(page):
        for i in range(group.childCount()):
            entry = group.child(i)
            if entry.data(0, Qt.UserRole)['name'] == name:
                page.replacement_list.setCurrentItem(entry)
                return entry
    raise AssertionError(f'No replacement named {name}')


def fix_read(ctx, fake, sets=None):
    filename = Path(ctx.windower_dir) / 'addons' / 'GearSwap' / 'data' / 'Alice_BLU.lua'
    filename.write_text('sets.Idle.Standard = {head="Hashishin Kavuk +2"}\n'
                        'sets.SavageBlade.Attack = {head="Hashishin Kavuk +2"}\n', encoding='utf-8')
    read = job_read()
    read.path = str(filename)
    read.files = {str(filename): filename.stat().st_mtime}
    if sets is not None:
        read.sets = sets
    fake.results['BLU'] = read
    return filename


def test_upgrade_badge_picker_group_order_and_stored_guidance(qtbot, setup):
    ctx, fake = setup
    fix_read(ctx, fake)
    ctx.inventory_snapshot['Alice'] += [row(23101, 'Hashishin Kavuk +3'), row(23113, 'Herculean Helm', 'Mog Safe 1')]
    # Raw snapshot rows need not carry their character; the snapshot's key supplies it.
    for item in ctx.inventory_snapshot['Alice']:
        item.pop('character', None)
    ctx.inventory_snapshot['Bob'] = [row(23116, 'Hope Masque', character='Bob')]
    page = make_page(qtbot, ctx)
    assert page.grid.cell('head').state == 'owned' and page.grid.cell('head').badge == '↑'
    assert 'upgrade available' in page.grid.cell('head').accessible_name
    assert page._items['sets.SavageBlade.Attack'].text(2) == '↑ 1'
    assert page.set_caption.text().endswith('1 upgrade')
    page._cell_clicked('head')
    groups = replacement_groups(page)
    assert [g.text(0) for g in groups] == ['Higher tier owned', 'In your wardrobes', 'Stored', 'On other characters (1)']
    assert not groups[-1].isExpanded()
    assert groups[0].child(0).text(0) == 'Hashishin Kavuk +3  ↑'
    assert groups[0].child(0).text(1) == 'Wardrobe 3'
    select_replacement(page, 'Herculean Helm')
    assert 'Move from Mog Safe 1 before use' in page.replacement_details.text()
    select_replacement(page, 'Hope Masque')
    assert 'On Bob; this copy is not available here.' in page.replacement_details.text()
    assert 'Requirements unverified: needs superior level 3' in page.replacement_details.text()
    assert not page.copy_btn.isEnabled() and page.copy_area.isHidden()


def test_copy_slot_and_all_snippets_clipboard_status_and_open_file(qtbot, setup, monkeypatch):
    from PySide6.QtWidgets import QApplication
    ctx, fake = setup
    filename = fix_read(ctx, fake)
    ctx.inventory_snapshot['Alice'].append(row(23101, 'Hashishin Kavuk +3'))
    page = make_page(qtbot, ctx)
    opened = []
    monkeypatch.setattr(ctx, 'edit_file', opened.append)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    assert page.copy_btn.text() == 'Copy slot line'
    assert page.copy_scope.text() == 'Replace 1 slot line in Alice_BLU.lua'
    assert page.copy_location.text() == 'Alice_BLU.lua, line 2'
    assert 'Source: Alice_BLU.lua, line 2.' in page.source_help.text()
    assert 'sets.SavageBlade.Attack' in page.source_help.text()
    assert page.copy_all_btn.text() == 'Copy 2 snippets'
    page.copy_btn.click()
    assert QApplication.clipboard().text() == 'head="Hashishin Kavuk +3",'
    assert page._action_notice.text() == 'Copied: paste into Alice_BLU.lua, then //gs reload'
    page.copy_all_btn.click()
    assert '(2 places)' in QApplication.clipboard().text()
    assert QApplication.clipboard().text().count('head="Hashishin Kavuk +3",') == 2
    page.open_file_btn.click()
    assert opened == [str(filename)]
    assert 'Hashishin Kavuk +3' not in filename.read_text()  # copy/open never writes Lua


def test_filter_shown_above_eight_rows_and_selection_is_invalidated(qtbot, setup):
    ctx, fake = setup
    fix_read(ctx, fake)
    ctx.inventory_snapshot['Alice'] += [row(23101, 'Hashishin Kavuk +3')] * 9
    page = make_page(qtbot, ctx)
    page._cell_clicked('head')
    assert not page.replacement_filter.isHidden()
    select_replacement(page, 'Hashishin Kavuk +3')
    assert page.copy_btn.isEnabled()
    page.replacement_filter.setText('Herculean')
    assert not page.copy_btn.isEnabled() and all(g.isHidden() for g in replacement_groups(page))


def test_copy_disabled_during_reload_context_change_and_inventory_recompute(qtbot, setup):
    ctx, fake = setup
    fix_read(ctx, fake)
    ctx.inventory_snapshot['Alice'].append(row(23101, 'Hashishin Kavuk +3'))
    page = make_page(qtbot, ctx)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    fake.gate = threading.Event()
    try:
        page.request(force=True)
        assert not page.copy_btn.isEnabled() and page._copy_target is None
        assert not page.replacements.isEnabled()
    finally:
        fake.gate.set()
    wait(qtbot, page)
    assert page.current_slot == 'head' and not page.copy_btn.isEnabled()
    select_replacement(page, 'Hashishin Kavuk +3')
    ctx.inventory_snapshot['Alice'] = [row(23100, 'Hashishin Kavuk +2')]
    before = len(fake.calls)
    ctx.inventory_changed.emit()
    assert not page.copy_btn.isEnabled() and not page.grid.cell('head').badge
    assert len(fake.calls) == before
    page.job_combo.setCurrentIndex(page.job_combo.findData('RUN'))
    page._manual_pick()
    assert not page.copy_btn.isEnabled()
    wait(qtbot, page)


def test_ambiguous_location_shows_candidates_and_still_opens_job_file(qtbot, setup, monkeypatch):
    ctx, fake = setup
    filename = fix_read(ctx, fake)
    with filename.open('a') as f:
        f.write('sets.SavageBlade.Attack = {head="Hashishin Kavuk +2"}\n')
    ctx.inventory_snapshot['Alice'].append(row(23101, 'Hashishin Kavuk +3'))
    page = make_page(qtbot, ctx)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    assert 'Location ambiguous · search for sets.SavageBlade.Attack' in page.copy_location.text()
    assert 'Alice_BLU.lua:2' in page.copy_location.text() and 'Alice_BLU.lua:3' in page.copy_location.text()
    assert page.open_file_btn.isEnabled() and page.copy_btn.isEnabled()
    assert page.open_file_btn.text() == 'Open job file'
    assert 'Location ambiguous: check the candidate locations below before pasting.' in page.source_help.text()
    opened = []
    monkeypatch.setattr(ctx, 'edit_file', opened.append)
    page.open_file_btn.click()
    assert opened == [str(filename)]


@pytest.mark.parametrize('sets', [None, []], ids=['with_sets', 'without_sets'])
def test_open_job_file_works_before_selecting_any_replacement(qtbot, setup, monkeypatch, sets):
    ctx, fake = setup
    filename = fix_read(ctx, fake, sets=sets)
    page = make_page(qtbot, ctx)
    opened = []
    monkeypatch.setattr(ctx, 'edit_file', opened.append)
    assert page._copy_target is None and page.open_file_btn.isEnabled()
    page.open_file_btn.click()
    assert opened == [str(filename)]
    ctx.windower_dir = ''
    page._windower_changed('')
    assert not page.open_file_btn.isEnabled()


def test_source_search_guidance_tracks_slot_without_needing_a_replacement(qtbot, setup):
    ctx, fake = setup
    fix_read(ctx, fake)
    page = make_page(qtbot, ctx)
    page._cell_clicked('head')
    assert page.copy_area.isHidden()
    assert not page.source_help.isHidden()
    assert 'Ctrl+F' in page.source_help.text()
    assert 'sets.SavageBlade.Attack' in page.source_help.text()
    assert 'head= (Hashishin Kavuk +2)' in page.source_help.text()
    page._cell_clicked('neck')
    assert 'neck= (Fotia Gorget)' in page.source_help.text()
    assert 'head=' not in page.source_help.text()
    page._cell_clicked('main')  # no slot entry to search for
    assert page.source_help.isHidden() and page.source_help.text() == ''
    page._cell_clicked('head')
    page._clear_panel()
    assert page.source_help.isHidden() and page.source_help.text() == ''


def test_grid_context_menu_uses_the_clicked_item_and_all_existing_sites(qtbot, setup, monkeypatch):
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QContextMenuEvent
    from PySide6.QtWidgets import QApplication, QMenu
    from vanadiel_nexus.ui.pages import sets as sets_page
    ctx, _ = setup
    ctx.opened = []
    ctx.open_url = ctx.opened.append
    menus = []

    class CapturedMenu(QMenu):
        def exec(self, *_args):
            menus.append(self)

    monkeypatch.setattr(sets_page, 'QMenu', CapturedMenu)
    page = make_page(qtbot, ctx)
    cell = page.grid.cells['neck']
    event = QContextMenuEvent(QContextMenuEvent.Mouse, QPoint(2, 2), cell.mapToGlobal(QPoint(2, 2)))
    QApplication.sendEvent(cell, event)
    assert page.grid.selected() == 'neck' and page.current_slot == 'neck'
    assert [a.text() for a in menus[-1].actions()] == ['Item details (Alt+I)', 'Open on BG-Wiki ↗', 'Open on FFXIAH ↗', 'Open on FFXIclopedia ↗']
    menus[-1].actions()[2].trigger()
    assert ctx.opened[-1] == 'https://www.ffxiah.com/item/23106'
    count = len(menus)
    cell = page.grid.cells['main']
    QApplication.sendEvent(cell, QContextMenuEvent(QContextMenuEvent.Mouse, QPoint(2, 2), cell.mapToGlobal(QPoint(2, 2))))
    assert len(menus) == count  # no item, no wiki menu
    assert page.grid.selected() == page.current_slot == 'main'
    assert page._copy_target is None and not page.copy_btn.isEnabled()
    page._busy = True
    cell = page.grid.cells['head']
    QApplication.sendEvent(cell, QContextMenuEvent(QContextMenuEvent.Mouse, QPoint(2, 2), cell.mapToGlobal(QPoint(2, 2))))
    assert len(menus) == count  # no stale-context actions during a read
    assert page.grid.selected() == page.current_slot == 'main'
    page._busy = False


def test_replacement_rows_separate_item_names_from_quieter_locations(qtbot, setup):
    ctx, fake = setup
    fix_read(ctx, fake)
    ctx.inventory_snapshot['Alice'].append({**row(23113, 'Herculean Helm'), 'augments': 'DEX+10, STR+5'})
    page = make_page(qtbot, ctx)
    page._cell_clicked('head')
    entry = select_replacement(page, 'Herculean Helm')
    assert page.replacement_list.headerItem().text(0) == 'Item'
    assert page.replacement_list.headerItem().text(1) == 'Location'
    assert entry.text(0) == 'Herculean Helm' and '\n' not in entry.text(0)
    assert entry.text(1) == 'Wardrobe 3' and entry.font(0).bold()
    assert entry.font(1).pixelSize() == round(12 * page._scale())
    assert page.replacement_name.text() == 'Herculean Helm'
    assert 'DEX+10' in page.replacement_details.text()
    page.replacement_filter.setText('STR+5')
    assert not entry.isHidden()  # augment filtering still works without cluttering the item column


@pytest.mark.parametrize('shared', [False, True])
def test_root_and_shared_scope_payload_label_and_affected_sets(qtbot, setup, shared):
    ctx, fake = setup
    sets = []
    for i in range(4):
        p = piece('head', 'Herculean Helm', augments=['DEX+10'], table_id=7 if shared else 0)
        if i and not shared:
            p.inherited_from = p.origin_path = 'sets.S0'
        sets.append(SetRead(f'sets.S{i}', [f'S{i}'], {'head': p}))
    filename = fix_read(ctx, fake, sets)
    filename.write_text('gear.helm={name="Herculean Helm",augments={"DEX+10"}}\n'
                        'sets.S0={head="Herculean Helm"}\n', encoding='utf-8')
    ctx.inventory_snapshot['Alice'].append({**row(23113, 'Herculean Helm'), 'augments': 'DEX+20, STR+10'})
    page = make_page(qtbot, ctx)
    page._select_path('sets.S3')
    page._cell_clicked('head')
    select_replacement(page, 'Herculean Helm')
    assert page.copy_scope.text() == ('Replace shared table · affects 4 sets' if shared else 'Fix at root S0 · fixes 4 sets')
    assert page.copy_btn.text() == ('Copy table' if shared else 'Copy slot line')
    assert ('search for:\nHerculean Helm' if shared else 'search for:\nsets.S0') in page.source_help.text()
    if shared:
        assert 'Find the shared item table definition.' in page.source_help.text()
    assert page.copy_all_btn.isHidden()
    page.affected_btn.click()
    assert not page.affected_sets.isHidden() and page.affected_sets.text().splitlines() == [f'sets.S{i}' for i in range(4)]


@pytest.mark.parametrize('snapshot', [{}, {'Alice': []}])
def test_replacements_absent_and_empty_snapshot(qtbot, setup, snapshot):
    ctx, _ = setup
    ctx.inventory_snapshot = snapshot
    page = make_page(qtbot, ctx)
    page._cell_clicked('head')
    assert not page.copy_btn.isEnabled()
    if snapshot:
        assert page.replacement_details.text() == 'No items recorded for Alice.'
    else:
        assert page.replacements.isHidden()


def test_copy_summary_pauses_auto_follow_and_windower_change_clears_it(qtbot, setup):
    ctx, fake = setup
    fix_read(ctx, fake)
    ctx.inventory_snapshot['Alice'].append(row(23101, 'Hashishin Kavuk +3'))
    page = make_page(qtbot, ctx)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    ctx.bridge.state = {'player_name': 'Alice', 'main_job': 'RUN'}
    page._game_state(ctx.bridge.state)
    assert page.job_combo.currentData() == 'BLU' and page.copy_btn.isEnabled()
    # I31: the paused page still offers the way back to the game's job.
    assert page.follow_label.text() == 'Game is on RUN ·' and not page.follow_btn.isHidden()
    ctx.windower_dir = ''
    page._windower_changed('')
    assert page._copy_target is None and not page.copy_btn.isEnabled()


def test_selector_labels_are_visible_and_associated_with_their_pickers(qtbot, setup):
    ctx, _ = setup
    page = make_page(qtbot, ctx)
    for text, combo in [('Character', page.character_combo), ('Main job', page.job_combo), ('Sub job', page.sub_combo)]:
        label = page.selector_labels[text]
        assert label.text() == text and label.buddy() is combo and label.isVisible()
        assert combo.accessibleName() == text


def test_sets_offers_wiki_sites_for_current_and_selected_replacement(qtbot, setup):
    ctx, fake = setup
    fix_read(ctx, fake)
    ctx.inventory_snapshot['Alice'].append(row(23101, 'Hashishin Kavuk +3'))
    opened = []
    ctx.open_url = opened.append
    ctx.settings.set('wiki_site', 'ffxiah')
    page = make_page(qtbot, ctx)
    assert page.item_links_btn.isHidden()
    page._cell_clicked('head')
    actions = page.item_links_btn.menu().actions()
    assert [a.text() for a in actions] == ['Open on FFXIAH ↗', 'Open on BG-Wiki ↗', 'Open on FFXIclopedia ↗']
    actions[0].trigger()
    assert opened[-1] == 'https://www.ffxiah.com/item/23100'
    actions[1].trigger()
    assert opened[-1] == 'https://www.bg-wiki.com/ffxi/Hashishin_Kavuk_%2B2'
    select_replacement(page, 'Hashishin Kavuk +3')
    page.replacement_links_btn.menu().actions()[0].trigger()
    assert opened[-1] == 'https://www.ffxiah.com/item/23101'
    page.replacement_links_btn.menu().actions()[2].trigger()
    assert opened[-1] == 'https://ffxiclopedia.fandom.com/wiki/Hashishin_Kavuk_%2B3'
    page._cell_clicked('main')
    assert page.item_links_btn.isHidden() and page.replacement_links_btn.isHidden()
    assert not page.item_links_btn.menu().actions() and not page.replacement_links_btn.menu().actions()


def test_unknown_item_can_copy_selected_correction_without_bulk_guessing(qtbot, setup):
    from PySide6.QtWidgets import QApplication
    ctx, fake = setup
    bad_name = "Nyame's Mail"
    sets = [SetRead('sets.Idle', ['Idle'], {'body': piece('body', bad_name)}),
            SetRead('sets.Other', ['Other'], {'body': piece('body', bad_name)})]
    filename = fix_read(ctx, fake, sets)
    filename.write_text('sets.Idle={body="Nyame\'s Mail"}\nsets.Other={body="Nyame\'s Mail"}\n', encoding='utf-8')
    before = filename.read_bytes()
    ctx.inventory_snapshot['Alice'].append(row(23102, 'Nyame Mail'))
    page = make_page(qtbot, ctx)
    page._select_path('sets.Idle')
    page._cell_clicked('body')
    assert page.grid.cell('body').state == 'unknown'
    select_replacement(page, 'Nyame Mail')
    assert page.copy_btn.isEnabled() and page.copy_all_btn.isHidden()
    assert len(page._copy_plan.targets) == 1
    assert page._copy_target.affected_sets == ['sets.Idle']
    page.copy_btn.click()
    assert QApplication.clipboard().text() == 'body="Nyame Mail",'
    assert filename.read_bytes() == before


def test_stored_copy_with_designated_bag_shows_move_guidance_without_a_snippet(qtbot, setup):
    ctx, fake = setup
    p = piece('head', 'Hashishin Kavuk +2', bag='Wardrobe 1')
    fix_read(ctx, fake, [SetRead('sets.Idle', ['Idle'], {'head': p})])
    ctx.inventory_snapshot['Alice'].append(row(23101, 'Hashishin Kavuk +3', 'Mog Safe 1'))
    page = make_page(qtbot, ctx)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    assert 'Move from Mog Safe 1 before use' in page.replacement_details.text()
    assert 'Move this copy' in page.replacement_details.text()
    assert not page.copy_btn.isEnabled() and page.copy_area.isHidden()
    assert page.snippet.toPlainText() == ''


def test_unrelated_blocked_bag_target_does_not_hide_current_copy(qtbot, setup):
    ctx, fake = setup
    plain = SetRead('sets.Idle', ['Idle'], {'head': piece('head', 'Hashishin Kavuk +2')})
    constrained = SetRead('sets.WS', ['WS'], {'head': piece('head', 'Hashishin Kavuk +2', bag='Wardrobe 2')})
    fix_read(ctx, fake, [plain, constrained])
    ctx.inventory_snapshot['Alice'].append(row(23101, 'Hashishin Kavuk +3', 'Mog Safe 1'))
    page = make_page(qtbot, ctx)
    page._select_path('sets.Idle')
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    assert page.copy_btn.isEnabled() and page.copy_all_btn.isHidden()
    assert page.snippet.toPlainText() == 'head="Hashishin Kavuk +3",'
    assert '1 other edit location' in page.copy_note.text()
    page._select_path('sets.WS')
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    assert not page.copy_btn.isEnabled() and page.copy_area.isHidden()


def test_inherited_unknown_correction_explains_adding_a_local_override(qtbot, setup):
    ctx, fake = setup
    bad = "Nyame's Mail"
    root = SetRead('sets.Base', ['Base'], {'body': piece('body', bad)})
    child = SetRead('sets.Idle', ['Idle'], {'body': piece('body', bad, inherited_from=root.path, origin_path=root.path)})
    fix_read(ctx, fake, [root, child])
    ctx.inventory_snapshot['Alice'].append(row(23102, 'Nyame Mail'))
    page = make_page(qtbot, ctx)
    page._select_path('sets.Idle')
    page._cell_clicked('body')
    select_replacement(page, 'Nyame Mail')
    assert page.copy_scope.text() == 'Add slot override in Idle · affects 1 sets'
    assert 'Add this field to sets.Idle' in page.copy_note.text()
    assert 'Leave the shared root unchanged' in page.copy_note.text()
    assert 'search for:\nsets.Idle' in page.source_help.text()


def test_focus_refresh_restores_choice_only_after_rebuilding_the_copy(qtbot, setup):
    ctx, fake = setup
    fix_read(ctx, fake)
    ctx.inventory_snapshot['Alice'].append(row(23101, 'Hashishin Kavuk +3'))
    page = make_page(qtbot, ctx)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    previous_target = page._copy_target
    page.request(preserve_replacement=True)
    assert not page.copy_btn.isEnabled() and page._copy_target is None
    wait(qtbot, page)
    assert page.copy_btn.isEnabled() and page.snippet.toPlainText() == 'head="Hashishin Kavuk +3",'
    assert page._copy_target is not previous_target
    # A changed file state cannot restore the prior payload, even if the same replacement is owned.
    from dataclasses import replace
    fake.results['BLU'] = replace(page.read, files={**page.read.files, 'changed.lua': 2})
    page.request(preserve_replacement=True)
    wait(qtbot, page)
    assert not page.copy_btn.isEnabled() and page._copy_target is None


def test_tab_and_button_labels_have_no_stray_shortcut_marker(qtbot, setup):
    # Qt turns a lone "&" into an underlined shortcut: "Attention & copy fixes" showed as "Attention _copy fixes".
    import re
    from PySide6.QtWidgets import QAbstractButton
    ctx, fake = setup
    fix_read(ctx, fake)
    page = make_page(qtbot, ctx)
    page.analyzer  # builds the equipment tabs
    labels = [page.equipment_tabs.tabText(i) for i in range(page.equipment_tabs.count())]
    labels += [b.text() for b in page.findChildren(QAbstractButton)]
    assert labels and not [text for text in labels if re.search(r'&(?!&)', text.replace('&&', ''))]
    assert 'Needs attention' in labels
    assert [page.equipment_tabs.tabText(i) for i in range(page.equipment_tabs.count())] ==         ['Needs attention', 'Compare swaps']    # D5 (was "Equipment analysis")


def test_needs_attention_tab_is_a_compact_list(qtbot, setup):
    # The heading and its rows sat far apart with large empty gaps: they must stack tightly from the top.
    ctx, fake = setup
    fix_read(ctx, fake)
    page = make_page(qtbot, ctx)
    page.analyzer
    page.resize(1100, 1400)
    page._select_path('sets.SavageBlade.Attack')
    qtbot.waitUntil(lambda: page.attention_rows[0].isVisible(), timeout=2000)
    title, first = page.attention_title, page.attention_rows[0]
    # The tab is as tall as Compare swaps; labels must keep their natural height, not share that space.
    assert first.geometry().top() - title.geometry().top() <= title.sizeHint().height() + 12
    assert first.geometry().height() <= first.sizeHint().height() + 4


def test_needs_attention_tab_says_so_when_nothing_needs_attention(qtbot, setup):
    ctx, fake = setup
    fix_read(ctx, fake)
    page = make_page(qtbot, ctx)
    page.analyzer
    page._select_path('sets.Idle.Standard')  # its only piece is owned
    assert page.attention_title.isVisibleTo(page.equipment_tabs)
    assert page.attention_title.text() == 'Nothing in this set needs attention.'


def test_returning_to_sets_keeps_the_owned_replacement_selected(qtbot, setup):
    # A10: showing the page again re-reads the file; the picked replacement must survive that read.
    ctx, fake = setup
    fix_read(ctx, fake)
    ctx.inventory_snapshot['Alice'].append(row(23101, 'Hashishin Kavuk +3'))
    page = make_page(qtbot, ctx)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    page.hide()
    page.show()
    page.on_shown()
    wait(qtbot, page)
    entry = page.replacement_list.currentItem()
    assert entry is not None and entry.data(0, Qt.UserRole)['name'] == 'Hashishin Kavuk +3'
    assert page.copy_btn.isEnabled()


def test_back_to_back_refreshes_keep_the_owned_replacement_selected(qtbot, setup):
    # Page show and window activation can both ask for a re-read; the second must not drop the choice.
    ctx, fake = setup
    fix_read(ctx, fake)
    ctx.inventory_snapshot['Alice'].append(row(23101, 'Hashishin Kavuk +3'))
    page = make_page(qtbot, ctx)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    page.request(preserve_replacement=True)
    page.request(preserve_replacement=True)
    wait(qtbot, page)
    qtbot.waitUntil(lambda: page._pending is None and not page._busy, timeout=5000)
    entry = page.replacement_list.currentItem()
    assert entry is not None and entry.data(0, Qt.UserRole)['name'] == 'Hashishin Kavuk +3'


def test_paired_slot_shortage_is_visible_before_bulk_copy(qtbot, setup):
    ctx, fake = setup
    s = SetRead('sets.Test', ['Test'], {slot: piece(slot, 'Chirich Ring +1') for slot in ('ring1', 'ring2')})
    fix_read(ctx, fake, [s])
    ctx.inventory_snapshot['Alice'] = [{**row(23114, 'Chirich Ring +1'), 'count': 2}, row(23110, 'Sroda Ring')]
    for item in ctx.inventory_snapshot['Alice']:
        item.pop('character', None)
    page = make_page(qtbot, ctx)
    page._cell_clicked('ring1')
    select_replacement(page, 'Sroda Ring')
    assert page.copy_btn.isEnabled() and page.copy_all_btn.isEnabled()
    assert not page.copy_warning.isHidden() and 'Copy all warning:' in page.copy_warning.text()
    assert 'Ring 1 / Ring 2' in page.copy_warning.text()
    ctx.inventory_snapshot['Alice'][-1]['count'] = 2
    ctx.inventory_changed.emit()
    select_replacement(page, 'Sroda Ring')
    assert page.copy_warning.isHidden()


def test_a_game_job_without_a_file_is_followed_once_not_on_every_update(qtbot, setup, monkeypatch):
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    fills = []
    real_fill = page._fill_jobs
    monkeypatch.setattr(page, '_fill_jobs', lambda *a, **k: (fills.append(a), real_fill(*a, **k))[1])
    ctx.bridge.state = {'player_name': 'Alice', 'main_job': 'PUP', 'sub_job': 'WAR'}  # Alice has no PUP file
    for _ in range(3):
        ctx.bridge.state_received.emit(ctx.bridge.state)
    wait(qtbot, page)
    assert len(fills) == 1
    assert page.job_combo.currentData() != 'PUP'
    ctx.bridge.state = {'player_name': 'Alice', 'main_job': 'RUN', 'sub_job': 'WAR'}  # a real change is followed
    ctx.bridge.state_received.emit(ctx.bridge.state)
    qtbot.waitUntil(lambda: not page._busy and page.read.job == 'RUN', timeout=5000)
    assert len(fills) == 2


def test_freshness_marks_a_snapshot_without_server_as_server_unknown(qtbot, setup):
    ctx, _fake = setup
    ctx.settings.set('inventory_updated', {'Alice': 1000.0})
    page = make_page(qtbot, ctx)
    assert 'server unknown' in page.freshness.text()
    ctx.server_snapshots.set_display('Alice', 28)
    ctx.inventory_changed.emit()
    assert 'server unknown' not in page.freshness.text()


# ---------------------------------------------------------------- staged swap sessions (DT5, D11/D27/D33/D34/D45)

IDLE, SAVAGE = 'sets.Idle.Standard', 'sets.SavageBlade.Attack'


def stage(page, path, slot='head', item_id=23101, name='Hashishin Kavuk +3'):
    page.session_for(path).stage(slot, item_id, name)   # a planned swap: no owned copy needed
    page.sessions_changed()


def test_staged_swaps_survive_switching_sets_and_mark_the_tree(qtbot, setup):
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    page._select_path(IDLE)
    stage(page, IDLE)
    page._select_path(SAVAGE)
    page._select_path(IDLE)
    assert page.staged_in(IDLE) == 1 and page.staged_in(SAVAGE) == 0
    idle = page._items[IDLE]
    assert idle.data(0, sets_module().STAGED_ROLE) == 1 and not idle.icon(0).isNull()
    assert '1 staged swap' in idle.toolTip(0)
    assert page._items[SAVAGE].data(0, sets_module().STAGED_ROLE) == 0 and page._items[SAVAGE].icon(0).isNull()
    assert page.staged_summary() == (1, 1)


def test_compare_swaps_shows_staged_swaps_and_its_chip_removes_one(qtbot, setup):
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    page._select_path(IDLE)
    stage(page, IDLE)
    assert list(page.analyzer.chips) == ['head']         # shown even while item data is unavailable
    page.show_compare_swaps()
    assert page.equipment_tabs.tabText(page.equipment_tabs.currentIndex()) == 'Compare swaps'
    page.analyzer.chips['head'][1].click()               # ✕
    assert page.staged_in(IDLE) == 0 and page.analyzer.chips == {}
    assert page._items[IDLE].icon(0).isNull()            # the tree's cyan dot goes with it
    page._select_path(SAVAGE)
    assert page.analyzer.chips == {}                     # another set has its own (empty) session


def sets_module():
    from vanadiel_nexus.ui.pages import sets
    return sets


def test_switching_sub_job_shows_separate_swaps(qtbot, setup):
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    page.sub_combo.setCurrentText('WAR')
    page._manual_pick()
    wait(qtbot, page)
    qtbot.waitUntil(lambda: page.read.sub_job == 'WAR')
    stage(page, IDLE)
    page.sub_combo.setCurrentText('None')
    page._manual_pick()
    qtbot.waitUntil(lambda: not page._busy and page.read.sub_job == '', timeout=5000)
    assert page.staged_in(IDLE) == 0
    page.sub_combo.setCurrentText('WAR')
    page._manual_pick()
    qtbot.waitUntil(lambda: not page._busy and page.read.sub_job == 'WAR', timeout=5000)
    assert page.staged_in(IDLE) == 1 and page.staged_summary() == (1, 1)


def test_a_reread_without_the_set_keeps_its_swaps_marked_missing(qtbot, setup):
    ctx, fake = setup
    page = make_page(qtbot, ctx)
    stage(page, SAVAGE, 'neck', 23106, 'Fotia Gorget')
    stage(page, SAVAGE, 'body', 23107, 'Nyame Mail')
    full = job_read()
    fake.results['BLU'] = job_read(sets=[s for s in full.sets if s.path != SAVAGE])
    page.request(force=True)
    qtbot.waitUntil(lambda: not page._busy and SAVAGE not in page.view_by_path, timeout=5000)
    assert page.staged_in(SAVAGE) == 2 and page.is_missing(SAVAGE) and not page.copy_allowed(SAVAGE)
    missing = page._missing_items[SAVAGE]
    assert missing.text(0) == "SavageBlade.Attack isn't in your Lua now · 2 staged"
    page.tree.setCurrentItem(missing)
    assert page.discard_btn.isVisible() and page.current_path == SAVAGE
    fake.results['BLU'] = None
    page.request(force=True)
    qtbot.waitUntil(lambda: not page._busy and SAVAGE in page.view_by_path, timeout=5000)
    assert page.staged_in(SAVAGE) == 2 and not page.is_missing(SAVAGE) and page.copy_allowed(SAVAGE)
    assert SAVAGE not in page._missing_items
    fake.results['BLU'] = job_read(sets=[s for s in full.sets if s.path != SAVAGE])
    page.request(force=True)
    qtbot.waitUntil(lambda: not page._busy and SAVAGE not in page.view_by_path, timeout=5000)
    page.tree.setCurrentItem(page._missing_items[SAVAGE])
    page.discard_btn.click()
    assert page.staged_in(SAVAGE) == 0 and SAVAGE not in page._missing_items and page.staged_summary() == (0, 0)


def test_discard_question_defaults_to_no(qtbot, setup, monkeypatch):
    """I-26: Enter on the discard question keeps the staged swaps."""
    from PySide6.QtWidgets import QMessageBox
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    stage(page, IDLE)
    calls = []
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: calls.append(a) or QMessageBox.No)
    assert page.confirm_discard() is False
    assert calls[0][4] == QMessageBox.No and page.staged_summary() == (1, 1)


def test_changing_character_with_staged_swaps_asks_first(qtbot, setup, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    stage(page, IDLE)
    stage(page, SAVAGE)
    asked = []
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: asked.append(a[2]) or QMessageBox.No)
    page.character_combo.setCurrentText('Bob')
    page._character_picked(page.character_combo.currentIndex())
    assert len(asked) == 1 and asked[0].startswith("2 staged swaps on 2 sets aren't saved. Discard?\n\n")
    assert asked[0].count(' (1)') == 2 and 'Alice' in asked[0]     # I-26: names each set and its character
    assert page.character_combo.currentText() == 'Alice' and page.staged_summary() == (2, 2)
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: QMessageBox.Yes)
    page.character_combo.setCurrentText('Bob')
    page._character_picked(page.character_combo.currentIndex())
    assert page.character_combo.currentText() == 'Bob' and page.staged_summary() == (0, 0)
    wait(qtbot, page)
    asked.clear()
    page.character_combo.setCurrentText('Alice')            # nothing staged: no question
    page._character_picked(page.character_combo.currentIndex())
    assert asked == []


def test_game_follow_does_not_switch_character_while_swaps_are_staged(qtbot, setup):
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    stage(page, IDLE)
    ctx.bridge.state = {'player_name': 'Bob', 'main_job': 'SMN', 'sub_job': ''}
    ctx.bridge.state_received.emit(ctx.bridge.state)
    assert page.character_combo.currentText() == 'Alice' and page.staged_summary() == (1, 1)


# ---------------------------------------------------------------- slot panel staging (DT1: D8, D12, D22, D48)

def swap_page(qtbot, setup, extra=(), server=28):
    ctx, fake = setup
    fix_read(ctx, fake)
    ctx.inventory_snapshot['Alice'] += [row(23101, 'Hashishin Kavuk +3'), *extra]
    ctx.settings.set('inventory_updated', {'Alice': 1000.0})
    if server is not None:
        ctx.server_snapshots.set_display('Alice', server)
    return ctx, make_page(qtbot, ctx)


def test_selecting_a_candidate_only_previews_and_swap_in_stages_it(qtbot, setup, monkeypatch):
    ctx, page = swap_page(qtbot, setup)
    statuses = []
    monkeypatch.setattr(page, 'status', statuses.append)
    page._select_path(IDLE)
    page._cell_clicked('head')
    assert page.swap_btn.isHidden() and page.compare_box.isHidden()
    select_replacement(page, 'Hashishin Kavuk +3')
    assert page.staged_in(IDLE) == 0 and page.analyzer.chips == {}         # D12: a preview changes nothing
    assert page.swap_btn.text() == 'Swap in' and page.swap_btn.isEnabled()
    assert page.now_text.text().startswith('Hashishin Kavuk +2')
    assert page.swap_text.text().startswith('Hashishin Kavuk +3')
    assert page.copy_btn.text() == 'Copy slot line' and page.copy_btn.isEnabled()   # D30: copy path untouched
    page.swap_btn.click()
    assert page.staged_in(IDLE) == 1
    assert page.analyzer.chips['head'][0].text() == 'Head: Hashishin Kavuk +2 → Hashishin Kavuk +3'
    assert page.equipment_tabs.tabText(page.equipment_tabs.currentIndex()) == 'Compare swaps'
    assert page.swap_btn.text() == 'Replace staged swap' and page.staged_line.text() == 'Staged: Hashishin Kavuk +3'
    assert not page.remove_swap_btn.isHidden()
    pin = page.session_for(IDLE).swaps['head'].pin
    assert pin is not None and pin.server == 28 and pin.bag == 'Wardrobe 3'  # a real copy, not a planned piece
    assert statuses[-1] == 'Staged Hashishin Kavuk +3 in Head. Nothing is saved yet.'
    assert not page._items[IDLE].icon(0).isNull()
    page.remove_swap_btn.click()
    assert page.staged_in(IDLE) == 0 and page.remove_swap_btn.isHidden() and page.swap_btn.text() == 'Swap in'
    assert page.analyzer.chips == {} and page._items[IDLE].icon(0).isNull()


def test_opening_a_staged_slot_selects_the_staged_copy(qtbot, setup):
    """I-28: back on a staged slot, the staged copy is selected, so its preview and copy area show at once."""
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    page.swap_btn.click()
    page._cell_clicked('body')
    assert page.replacement_list.currentItem() is None or \
        page.replacement_list.currentItem().data(0, Qt.UserRole)['name'] != 'Hashishin Kavuk +3'
    page._cell_clicked('head')
    current = page.replacement_list.currentItem()
    assert current is not None and current.data(0, Qt.UserRole)['name'] == 'Hashishin Kavuk +3'
    assert page.swap_text.text().startswith('Hashishin Kavuk +3') and page.copy_btn.isEnabled()
    assert page.swap_btn.text() == 'Replace staged swap' and page.staged_in(IDLE) == 1


def test_owned_staging_is_off_while_the_server_is_unknown(qtbot, setup):
    ctx, page = swap_page(qtbot, setup, server=None)
    page._select_path(IDLE)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    assert not page.swap_btn.isEnabled() and 'Refresh inventory in game' in page.swap_note.text()
    assert page.copy_btn.isEnabled()                     # D48: copying still works
    page._stage_selected()
    assert page.staged_in(IDLE) == 0


def test_a_copy_staged_in_one_ring_slot_is_greyed_as_used_in_the_other(qtbot, setup):
    ctx, page = swap_page(qtbot, setup, extra=[row(23111, "Epaminondas's Ring")])
    page._select_path(SAVAGE)
    page._cell_clicked('ring1')
    select_replacement(page, "Epaminondas's Ring")
    page.swap_btn.click()
    assert page.staged_in(SAVAGE) == 1
    page._cell_clicked('ring2')
    select_replacement(page, "Epaminondas's Ring")
    assert not page.swap_btn.isEnabled() and page.swap_note.text() == 'Used in Ring 1.'
    assert page.replacement_list.currentItem().text(1) == 'Used in Ring 1'      # still listed, not hidden
    page._stage_selected()
    assert page.staged_in(SAVAGE) == 1
    page.analyzer.chips['ring1'][1].click()              # removing the swap frees the copy
    assert page.swap_btn.isEnabled() and page.replacement_list.currentItem().text(1) == 'Wardrobe 3'


def test_a_stored_copy_says_to_move_it_first(qtbot, setup):
    ctx, page = swap_page(qtbot, setup, extra=[row(23111, "Epaminondas's Ring", 'Mog Safe 1')])
    page._select_path(SAVAGE)
    page._cell_clicked('ring1')
    select_replacement(page, "Epaminondas's Ring")
    assert not page.swap_btn.isEnabled()
    assert page.swap_note.text() == 'Move it from Mog Safe 1 to a wardrobe first.'



# ---------------------------------------------------------------- slot cards (DT4, D13, D8, R18)

def test_slot_cards_show_their_origin_in_player_words(qtbot, setup):
    ctx, fake = setup
    base = job_read()
    child = SetRead('sets.Idle.Town', ['Idle', 'Town'], {
        'head': piece('head', 'Hashishin Kavuk +2', inherited_from='sets.Idle.Standard',
                      origin_path='sets.Idle.Standard')})
    fake.results['BLU'] = job_read(sets=base.sets + [child])
    page = make_page(qtbot, ctx)
    page._select_path(SAVAGE)
    grid = page.grid
    assert grid.cell('head').origin == 'Set here'
    assert grid.cell('feet').origin == 'Removes gear'
    assert grid.cell('main').origin == 'Not set'
    assert 'whatever you' in grid.cells['main'].toolTip()       # explains Not set vs Removes gear
    assert grid.cell('head').caption == 'Wardrobe 3'            # the bag stays the caption
    page._select_path('sets.Idle.Town')
    assert grid.cell('head').origin == 'From Idle.Standard'
    assert grid.cell('head').caption == 'Wardrobe 3'            # no more "from …" in the caption


def test_a_staged_swap_shows_on_its_slot_card_and_goes_when_removed(qtbot, setup):
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    assert page.grid.cell('head').staged == ''                  # a preview changes nothing (D12)
    page.swap_btn.click()
    cell = page.grid.cell('head')
    assert cell.staged == 'staged' and cell.name == 'Hashishin Kavuk +3'
    assert cell.baseline_name == 'Hashishin Kavuk +2' and cell.caption == 'Wardrobe 3' and cell.state == 'owned'
    assert cell.origin == 'Set here' and cell.problem == ''
    page._select_path(SAVAGE)
    assert page.grid.cell('head').staged == ''                  # another set, its own session
    page._select_path(IDLE)
    assert page.grid.cell('head').staged == 'staged'
    page._cell_clicked('head')
    page.remove_swap_btn.click()
    assert page.grid.cell('head').staged == '' and page.grid.cell('head').name == 'Hashishin Kavuk +2'


def test_planned_and_lost_swaps_have_their_own_card_marks(qtbot, setup):
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    page._select_path(SAVAGE)
    stage(page, SAVAGE, slot='main', item_id=20000, name='Naegling')
    cell = page.grid.cell('main')
    assert cell.staged == 'planned' and cell.baseline_name == 'Not specified' and cell.caption == ''
    stage(page, SAVAGE, slot='feet', item_id=20001, name='Nyame Sollerets')
    assert page.grid.cell('feet').baseline_name == 'Unequip' and page.grid.cell('feet').origin == 'Removes gear'
    session = page.session_for(SAVAGE)
    session.swaps['main'] = dataclasses.replace(session.swaps['main'], lost=True)
    page.sessions_changed()
    assert page.grid.cell('main').problem == 'Copy no longer found'
    assert 'Choose another copy' in page.grid.cells['main'].toolTip()
    page.analyzer.chips['main'][1].click()                      # the tally's ✕ redraws the card too
    assert page.grid.cell('main').staged == '' and page.grid.cell('main').origin == 'Not set'
    page.discard_sessions()
    assert page.grid.cell('feet').staged == ''



# ---------------------------------------------------------------- footer and review (DT3, D3/D15/D18/D20/D23/D40/D48)

def primary_buttons(page):
    from PySide6.QtWidgets import QPushButton
    return [b for b in page.findChildren(QPushButton) if b.property('kind') == 'primary' and b.isVisibleTo(page)]


def test_footer_is_idle_until_a_swap_is_staged_and_holds_the_only_primary_button(qtbot, setup):
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    page._select_path(IDLE)
    assert page.footer_idle.isVisibleTo(page) and page.footer_idle.text() == 'No swaps staged'
    assert not page.review_btn.isVisibleTo(page) and not page.undo_btn.isVisibleTo(page)
    assert page.copy_btn.property('kind') in (None, '')               # D15: slot copy is secondary now
    stage(page, IDLE)
    assert not page.footer_idle.isVisibleTo(page)
    assert page.footer_count.text() == '1 staged · not saved'
    assert page.review_btn.isVisibleTo(page) and page.review_btn.isEnabled()
    assert primary_buttons(page) == [page.review_btn]                 # one bright button on the page
    page._select_path(SAVAGE)                                         # another set: idle again
    assert page.footer_idle.isVisibleTo(page) and not page.review_btn.isVisibleTo(page)


def test_footer_undo_takes_back_the_last_staged_change(qtbot, setup):
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    page.swap_btn.click()
    assert page.undo_btn.isVisibleTo(page)
    page.undo_btn.click()
    assert page.staged_in(IDLE) == 0 and page.grid.cell('head').staged == ''
    assert page.footer_idle.isVisibleTo(page) and page.swap_btn.text() == 'Swap in'


def open_review(page, monkeypatch):
    statuses = []
    monkeypatch.setattr(page, 'status', statuses.append)
    page.review_btn.click()
    return page.review, statuses


def test_review_closes_when_the_game_changes_job_and_keeps_the_staged_swap(qtbot, setup, monkeypatch):
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    page.swap_btn.click()
    page._reset_copy()                                                # slot panel closed: the page follows the game
    before = (page.read.job, page.staged_summary()[0])
    review, statuses = open_review(page, monkeypatch)
    assert review.isVisible() and before[1]
    other = 'RUN' if before[0] != 'RUN' else 'BLU'
    ctx.bridge.state = {'player_name': page.read.character, 'main_job': other, 'sub_job': 'WAR'}
    ctx.bridge.state_received.emit(ctx.bridge.state)
    qtbot.waitUntil(lambda: not page._busy and page.read.job == other, timeout=5000)
    assert not review.isVisible()
    assert statuses[-1] == 'Review closed because the job changed. Your staged swaps are kept.'
    assert page.staged_summary()[0] == before[1]                      # the other job's swaps are still staged


def test_review_lists_the_change_and_copy_full_set_copies_one_patched_block(qtbot, setup, monkeypatch):
    from PySide6.QtWidgets import QApplication
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    page.swap_btn.click()
    review, statuses = open_review(page, monkeypatch)
    assert [title.text() for _t, title, _c in review.rows] == ['Head: Hashishin Kavuk +2 → Hashishin Kavuk +3']
    assert review.full_btn.isVisibleTo(review) and review.full_btn.property('kind') == 'primary'
    assert review.changes_btn.property('kind') in (None, '') and review.apply_btn is None
    assert 'select lines' in review.guide.text()
    review.full_btn.click()
    copied = QApplication.clipboard().text()
    assert copied.count('sets.Idle.Standard =') == 1 and 'Hashishin Kavuk +3' in copied
    assert page._action_notice.text().startswith('Copied the full set. Paste it over Idle.Standard in Alice_BLU.lua')
    assert page.staged_in(IDLE) == 1                                  # D23: copying never clears a swap


def test_review_copies_one_change_or_all_changes(qtbot, setup, monkeypatch):
    from PySide6.QtWidgets import QApplication
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    page.swap_btn.click()
    review, statuses = open_review(page, monkeypatch)
    target, _title, copy = review.rows[0]
    copy.click()
    assert target.snippet in QApplication.clipboard().text()
    assert page._action_notice.text().startswith('Copied 1 change (Head: Hashishin Kavuk +2 → Hashishin Kavuk +3)')
    review, statuses = open_review(page, monkeypatch)
    review.changes_btn.click()
    assert QApplication.clipboard().text() == review.plan.text()
    assert page._action_notice.text() == 'Copied 1 change. Paste them into Alice_BLU.lua in Idle.Standard, then //gs reload.'


def test_server_unknown_still_reviews_and_copies_planned_swaps_with_the_bag_note(qtbot, setup, monkeypatch):
    ctx, page = swap_page(qtbot, setup, server=None)
    page._select_path(IDLE)
    stage(page, IDLE)                                                 # planned staging still works (D48)
    assert page.review_btn.isEnabled()
    review, _statuses = open_review(page, monkeypatch)
    assert review.apply_btn is None and review.changes_btn.isEnabled()
    assert set_manager_module().SERVER_UNKNOWN_NOTE in review.plan.notes


def test_a_lost_copy_is_listed_as_not_included(qtbot, setup, monkeypatch):
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    stage(page, IDLE)
    session = page.session_for(IDLE)
    session.swaps['head'] = dataclasses.replace(session.swaps['head'], lost=True)
    page.sessions_changed()
    review, _statuses = open_review(page, monkeypatch)
    assert review.rows == [] and not review.changes_btn.isEnabled()
    assert review.excluded_rows == ['Head: Hashishin Kavuk +3. Copy no longer found. Choose another copy or remove '
                                    'the swap.']


def set_manager_module():
    from vanadiel_nexus.core import set_manager
    return set_manager



# ---------------------------------------------------------------- Planning mode (DT1 rest, D9/D13/D48)

def planned_names(page):
    group = page.replacement_list.topLevelItem(0)
    return [group.child(i).text(0) for i in range(group.childCount())] if group else []


def test_planning_mode_searches_all_gear_and_stages_a_planned_swap(qtbot, setup, monkeypatch):
    ctx, page = swap_page(qtbot, setup, server=None)                  # D48: planned staging needs no server
    statuses = []
    monkeypatch.setattr(page, 'status', statuses.append)
    page._select_path(SAVAGE)
    page._cell_clicked('ring1')
    page.plan_btn.click()
    assert page.planning and page.replacements_title.text() == 'Plan with any gear'
    assert page.plan_btn.text() == 'Back to gear you own' and page.replacement_list.topLevelItemCount() == 0
    assert 'Type part of a name' in page.replacement_details.text()
    page.replacement_filter.setText('ring')
    assert planned_names(page) == ['Chirich Ring +1', "Epaminondas's Ring", 'Sroda Ring']
    select_replacement(page, 'Chirich Ring +1')
    assert page.swap_btn.isEnabled() and not page.swap_note.isVisible()
    assert "Planned: you don't own this" in page.replacement_details.text()
    page.swap_btn.click()
    swap = page.session_for(SAVAGE).swaps['ring1']
    assert swap.planning_only and swap.name == 'Chirich Ring +1'
    assert page.grid.cell('ring1').staged == 'planned'
    assert statuses[-1] == 'Planned Chirich Ring +1 in Ring 1. Nothing is saved yet.'
    page.replacement_filter.setText('zzz')
    assert planned_names(page) == [] and 'Nothing named like "zzz"' in page.replacement_details.text()
    page._cell_clicked('head')                                        # another slot opens on owned gear again
    assert not page.planning and page.replacements_title.text() == 'Owned replacements'


def test_planning_mode_toggles_back_to_owned_gear(qtbot, setup):
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    page._cell_clicked('head')
    page.plan_btn.click()
    page.replacement_filter.setText('hash')
    assert planned_names(page) == ['Hashishin Kavuk +2', 'Hashishin Kavuk +3']
    page.plan_btn.click()
    assert not page.planning and page.replacement_list.topLevelItem(0).text(0) == 'Higher tier owned'



def test_an_inherited_slot_can_send_its_change_to_the_base_set(qtbot, setup, monkeypatch):
    """D24: inherited slots default to an override in this set; the toggle moves the change to the base set."""
    ctx, fake = setup
    base = job_read()
    town = SetRead('sets.Idle.Town', ['Idle', 'Town'], {
        'head': piece('head', 'Hashishin Kavuk +2', inherited_from=IDLE, origin_path=IDLE)})
    fix_read(ctx, fake, sets=base.sets + [town])
    ctx.inventory_snapshot['Alice'] += [row(23101, 'Hashishin Kavuk +3')]
    ctx.settings.set('inventory_updated', {'Alice': 1000.0})
    ctx.server_snapshots.set_display('Alice', 28)
    page = make_page(qtbot, ctx)
    page._select_path(IDLE)
    page._cell_clicked('head')
    assert not page.base_target.isVisibleTo(page)                     # set here: nothing to switch
    page._select_path('sets.Idle.Town')
    page._cell_clicked('head')
    assert page.base_target.isVisibleTo(page) and not page.base_target.isChecked()
    assert page.base_target.text() == 'Change it in Idle.Standard instead (also changes 1 set)'
    select_replacement(page, 'Hashishin Kavuk +3')
    page.swap_btn.click()
    review, _statuses = open_review(page, monkeypatch)
    assert [t.path for t, _l, _c in review.rows] == ['sets.Idle.Town']   # the default: an override here
    review.reject()
    page.base_target.setChecked(True)
    review, _statuses = open_review(page, monkeypatch)
    assert [t.path for t, _l, _c in review.rows] == [IDLE]
    assert review.rows[0][0].affected_sets == [IDLE, 'sets.Idle.Town']
    page._cell_clicked('head')                                        # the choice stays with the slot
    assert page.base_target.isChecked()


def test_sandbox_review_has_no_apply_buttons(qtbot, setup, monkeypatch):
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    page.swap_btn.click()
    review, _statuses = open_review(page, monkeypatch)
    assert review.apply_buttons == []


def test_framework_review_applies_one_change_after_the_preview(qtbot, setup, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from vanadiel_nexus.core import framework_edit
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    page.swap_btn.click()
    monkeypatch.setattr(page.read, 'framework', object())          # as if B3 routed a Nexus entry
    monkeypatch.setattr(page, '_settle_journal', lambda: True)
    infos, requests, committed = [], [], []
    monkeypatch.setattr(page, 'info', lambda title, text: infos.append((title, text)))
    monkeypatch.setattr(page, 'request', lambda force=False: requests.append(force))

    monkeypatch.setattr(framework_edit, 'plan_slot_edit', lambda *a, **k: framework_edit.Refusal('Not eligible.'))
    review, _statuses = open_review(page, monkeypatch)
    [(target, button)] = review.apply_buttons
    assert target.slot == 'head'
    assert [copy for _t, _title, copy in review.rows] == [None]          # copy text doesn't fit a Nexus profile
    assert not review.changes_btn.isVisibleTo(review) and not review.full_btn.isVisibleTo(review)
    assert review.guide.text().startswith('Apply writes one change, Apply all writes every change')
    assert review.apply_all_btn is None                                  # one change: Apply is enough
    button.click()
    assert infos[-1][0] == "Can't apply this change" and 'Not eligible.' in infos[-1][1]
    assert committed == [] and page.staged_in(IDLE) == 1

    plan = framework_edit.EditPlan('p', 'r', 'Sets/BLU.lua', 'd', b'', b'', "'Hashishin Kavuk +2'",
                                   "'Hashishin Kavuk +3'", 'replace', IDLE, 'head',
                                   [framework_edit.Change(IDLE, 'head', 'Hashishin Kavuk +2', 'Hashishin Kavuk +3')],
                                   [], {}, {})
    monkeypatch.setattr(framework_edit, 'plan_slot_edit', lambda *a, **k: plan)
    monkeypatch.setattr(framework_edit, 'commit', lambda p, journal, recheck=None: committed.append((p, journal)))
    questions = []
    monkeypatch.setattr(QMessageBox, 'question', lambda parent, title, text: questions.append((title, text))
                        or QMessageBox.Yes)
    review, statuses = open_review(page, monkeypatch)
    review.apply_buttons[0][1].click()
    assert questions[-1][0] == 'Apply to Sets/BLU.lua?' and 'Head: Hashishin Kavuk +2 → Hashishin Kavuk +3' in \
        questions[-1][1]
    assert committed and committed[0][1].endswith('framework-journal')
    assert page._action_notice.text() == 'Applied Head to Sets/BLU.lua. //gs reload in game to use it.'
    assert requests == [True]
    assert page.sessions[page._session_key(IDLE)].swaps['head'].written is not None   # re-read clears it (D38)


def test_review_offers_apply_all_for_two_or_more_changes(qtbot):
    # S26 (owner, 2026-12-12): one button, one preview for every staged change.
    from types import SimpleNamespace
    from vanadiel_nexus.ui.swap_review import SwapReview

    def target(slot, old, new):
        return SimpleNamespace(slot=slot, old_name=old, new_name=new, blocked_reason='', snippet='x', mode='replace',
                               affected_sets=[IDLE], path=IDLE, key=('slot', slot), warning='',
                               location=SimpleNamespace(verified=False))
    targets = [target('head', 'A Hood', 'B Hood'), target('ring1', 'A Ring', 'B Ring')]
    plan = SimpleNamespace(set_path=IDLE, targets=targets, conflicts={}, copyable_targets=targets, notes=[],
                           full_set=SimpleNamespace(separate=[], available=False, reason=''))
    applied = []
    review = SwapReview(plan, (), None, apply_change=lambda t: None, apply_all=applied.append)
    qtbot.addWidget(review)
    assert review.apply_all_btn is not None and review.apply_all_btn.text() == 'Apply all (2)…'
    review.apply_all_btn.click()
    assert applied == [targets]


def test_apply_all_writes_every_staged_change_in_one_preview(qtbot, setup, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from vanadiel_nexus.core import framework_edit
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    page.swap_btn.click()
    monkeypatch.setattr(page.read, 'framework', object())
    monkeypatch.setattr(page, '_settle_journal', lambda: True)
    requests, committed, questions, picked = [], [], [], []
    monkeypatch.setattr(page, 'request', lambda force=False: requests.append(force))
    plan = framework_edit.EditPlan('p', 'r', 'Sets/BLU.lua', 'd', b'', b'', "'Hashishin Kavuk +2'",
                                   "'Hashishin Kavuk +3'", 'replace', IDLE, 'head',
                                   [framework_edit.Change(IDLE, 'head', 'Hashishin Kavuk +2', 'Hashishin Kavuk +3')],
                                   [], {}, {})
    plan.slot_writes = {'head': (True, ())}
    monkeypatch.setattr(framework_edit, 'plan_set_fill', lambda read, path, picks, **k: picked.append(picks) or plan)
    monkeypatch.setattr(framework_edit, 'commit', lambda p, journal, recheck=None: committed.append(p))
    monkeypatch.setattr(QMessageBox, 'question', lambda parent, title, text: questions.append((title, text))
                        or QMessageBox.Yes)
    review, _statuses = open_review(page, monkeypatch)
    page._apply_all([t for t, _b in review.apply_buttons])
    assert [slot for slot, _row in picked[0]] == ['head']
    assert questions[-1][0] == 'Apply all to Sets/BLU.lua?'
    assert 'Head: Hashishin Kavuk +2 → Hashishin Kavuk +3' in questions[-1][1] and 'A backup' in questions[-1][1]
    assert committed == [plan] and requests == [True]
    swap = page.sessions[page._session_key(IDLE)].swaps['head']
    assert swap.written == ((), swap.pin.bag_id)                         # the bag the text names (I30)
    assert page._action_notice.text() == ('Applied 1 change to Idle.Standard (Sets/BLU.lua). '
                                           '//gs reload in game to use it.')


def test_a_swap_can_be_staged_undone_and_kept_from_the_keyboard(qtbot, setup):
    """D19: arrows to a slot, Enter opens it, Up/Down pick, Enter swaps in, Ctrl+Z undoes, Esc keeps swaps."""
    ctx, page = swap_page(qtbot, setup)
    page.resize(900, 600)
    qtbot.waitUntil(lambda: page._wide is False)
    page._select_path(IDLE)
    page.grid.setFocus()
    qtbot.keyClick(page.grid, Qt.Key_Down)                 # Main -> Head
    assert page.grid.focused_slot() == 'head'
    qtbot.keyClick(page.grid, Qt.Key_Return)
    assert page.panel.isVisible() and page.panel_slot.text() == 'Head'
    assert page.replacement_list.hasFocus()
    for _ in range(10):
        entry = page.replacement_list.currentItem()
        row = entry.data(0, Qt.UserRole) if entry else None
        if row and row['name'] == 'Hashishin Kavuk +3':
            break
        qtbot.keyClick(page.replacement_list, Qt.Key_Down)
    else:
        raise AssertionError('Down never reached Hashishin Kavuk +3')
    assert page.staged_in(IDLE) == 0                        # moving through candidates only previews (D12)
    qtbot.keyClick(page.replacement_list, Qt.Key_Return)
    assert page.staged_in(IDLE) == 1 and page.swap_btn.text() == 'Replace staged swap'
    qtbot.keyClick(page.replacement_list, Qt.Key_Z, Qt.ControlModifier)
    assert page.staged_in(IDLE) == 0
    qtbot.keyClick(page.replacement_list, Qt.Key_Return)
    assert page.staged_in(IDLE) == 1
    qtbot.keyClick(page.replacement_list, Qt.Key_Escape)
    assert not page.panel.isVisible() and page.grid.hasFocus()
    assert page.staged_in(IDLE) == 1                        # Esc keeps staged swaps


def test_ctrl_z_in_the_search_box_stays_with_the_text(qtbot, setup):
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    stage(page, IDLE)
    page.toolbar.search.setFocus()
    qtbot.keyClicks(page.toolbar.search, 'Kav')
    qtbot.keyClick(page.toolbar.search, Qt.Key_Z, Qt.ControlModifier)
    assert page.staged_in(IDLE) == 1


def test_scaled_text_never_goes_below_12px(qtbot, setup):
    import re
    from vanadiel_nexus.ui import theme
    from vanadiel_nexus.ui.equip_grid import Cell
    sizes = [int(s) for s in re.findall(r'font-size: (\d+)px', theme.stylesheet(0.9))]
    assert sizes and min(sizes) == 12
    assert theme.text_px(12, 0.9) == 12 and theme.text_px(14, 1.3) == 18
    cell = Cell('head', 0.9)
    assert cell._font(12).pixelSize() == 12
    ctx, fake = setup
    ctx.settings.set('text_scale', 0.9)
    page = make_page(qtbot, ctx)
    styles = [page.panel_note.styleSheet(), page.panel_info.styleSheet(), *(r.styleSheet() for r in page.attention_rows)]
    found = [int(s) for style in styles for s in re.findall(r'font-size: (\d+)px', style)]
    assert found and min(found) >= 12


def test_compare_in_sets_switches_job_asks_for_the_set_and_previews_the_piece(qtbot, setup, monkeypatch):
    """D25/D47: the guide's job wins, the slot is preselected, the piece is a Preview, nothing is staged."""
    ctx, page = swap_page(qtbot, setup)
    page.job_combo.setCurrentIndex(page.job_combo.findData('RUN'))
    page._manual_pick()
    wait(qtbot, page)
    assert page._read_key[2] == 'RUN'
    asked = []
    monkeypatch.setattr(page, '_pick_guide_set', lambda paths, entry: asked.append((paths, entry)) or IDLE)
    assert page.compare_from_guide('Alice', 'BLU', 'head', 23101, 'Hashishin Kavuk +3')
    qtbot.waitUntil(lambda: page.current_path == IDLE and page.current_slot == 'head', timeout=5000)
    assert page._read_key[1:3] == ('Alice', 'BLU') and page.pinned
    paths, entry = asked[0]
    assert IDLE in paths and SAVAGE in paths and entry['slot'] == 'head'
    assert page.grid.selected() == 'head' and page.panel_slot.text() == 'Head'
    current = page.replacement_list.currentItem()
    assert current.data(0, Qt.UserRole)['name'] == 'Hashishin Kavuk +3' and not page.planning
    assert page.staged_in(IDLE) == 0 and page.swap_btn.text() == 'Swap in'
    assert page.guide_back_btn.isVisibleTo(page.panel)
    page._cell_clicked('neck')                                 # another slot: no way "back" from there
    assert not page.guide_back_btn.isVisibleTo(page.panel)


def test_compare_in_sets_plans_a_piece_you_do_not_own(qtbot, setup, monkeypatch):
    ctx, fake = setup
    fix_read(ctx, fake)
    page = make_page(qtbot, ctx)
    monkeypatch.setattr(page, '_pick_guide_set', lambda paths, entry: IDLE)
    assert page.compare_from_guide('Alice', 'BLU', 'head', 23101, 'Hashishin Kavuk +3')
    qtbot.waitUntil(lambda: page.current_path == IDLE and page.current_slot == 'head', timeout=5000)
    current = page.replacement_list.currentItem()
    assert page.planning and current.data(0, Qt.UserRole)['planned']
    assert current.data(0, Qt.UserRole)['item_id'] == 23101 and page.staged_in(IDLE) == 0


def test_compare_in_sets_without_a_file_says_so_and_changes_nothing(qtbot, setup, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    ctx, fake = setup
    page = make_page(qtbot, ctx)
    told, calls = [], len(fake.calls)
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: told.append(a[2]))
    assert not page.compare_from_guide('Alice', 'WHM', 'head', 23101, 'Hashishin Kavuk +3')
    assert told == ['No GearSwap file for Alice WHM.']
    assert page._read_key[1:3] == ('Alice', 'BLU') and len(fake.calls) == calls


def test_compare_in_sets_for_another_character_asks_about_staged_swaps_first(qtbot, setup, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    stage(page, IDLE)
    monkeypatch.setattr(page, '_pick_guide_set', lambda paths, entry: '')
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: QMessageBox.No)
    assert not page.compare_from_guide('Bob', 'SMN', 'head', 23101, 'Hashishin Kavuk +3')
    assert page.character_combo.currentText() == 'Alice' and page.staged_in(IDLE) == 1
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: QMessageBox.Yes)
    assert page.compare_from_guide('Bob', 'SMN', 'head', 23101, 'Hashishin Kavuk +3')
    qtbot.waitUntil(lambda: page._read_key[1:3] == ('Bob', 'SMN'), timeout=5000)
    assert page.staged_summary() == (0, 0)


def test_compare_in_sets_with_no_guide_character_uses_the_sets_character(qtbot, setup, monkeypatch):
    ctx, page = swap_page(qtbot, setup)
    monkeypatch.setattr(page, '_pick_guide_set', lambda paths, entry: SAVAGE)
    assert page.compare_from_guide('', 'BLU', 'head', 23101, 'Hashishin Kavuk +3')
    qtbot.waitUntil(lambda: page.current_path == SAVAGE and page.current_slot == 'head', timeout=5000)
    assert page._read_key[1] == 'Alice'


def test_narrow_panel_slides_over_the_grid_but_not_the_footer(qtbot, setup):
    """DT10: with the panel open in a narrow window, Undo and Review changes… stay reachable (D18)."""
    from PySide6.QtCore import QPoint
    ctx, page = swap_page(qtbot, setup)
    page.resize(900, 600)
    qtbot.waitUntil(lambda: page._wide is False)
    page._select_path(IDLE)
    stage(page, IDLE)
    page._cell_clicked('head')
    footer_top = page.footer.mapTo(page.workspace, QPoint(0, 0)).y()
    assert page.panel.isVisible() and page.panel.geometry().bottom() < footer_top


def test_tree_and_panel_widths_follow_the_text_scale(qtbot, setup):
    ctx, fake = setup
    ctx.settings.set('text_scale', 1.3)
    page = make_page(qtbot, ctx)
    assert page._tree_min() == 260 and page._panel_width() == 429
    assert page._tree_col.minimumWidth() == 260 and page.panel.minimumWidth() == 429
    bold_text = page.review_btn.minimumWidth()
    ctx.settings.set('text_scale', 1.0)
    page._apply_label_styles()
    assert page._tree_col.minimumWidth() == 200 and page.panel.minimumWidth() == 330
    assert page.review_btn.minimumWidth() < bold_text


def test_number_pad_enter_stages_like_the_main_enter_key(qtbot, setup):
    """I-36: the number pad sends Key_Enter with the keypad modifier; it must stage like Return."""
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    qtbot.keyClick(page.replacement_list, Qt.Key_Enter, Qt.KeypadModifier)
    assert page.staged_in(IDLE) == 1


def test_enter_on_a_group_heading_folds_it_and_the_heading_shows_as_current(qtbot, setup):
    """I-36: Up/Down onto a heading keeps a visible highlight; Enter (either key) expands/collapses it."""
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    page._cell_clicked('head')
    heading = replacement_groups(page)[0]
    page.replacement_list.setCurrentItem(heading)
    assert heading.flags() & Qt.ItemIsSelectable and heading.isSelected()
    assert page.swap_btn.isHidden() or not page.swap_btn.isEnabled()
    expanded = heading.isExpanded()
    qtbot.keyClick(page.replacement_list, Qt.Key_Return)
    assert heading.isExpanded() is not expanded and page.staged_in(IDLE) == 0
    qtbot.keyClick(page.replacement_list, Qt.Key_Enter, Qt.KeypadModifier)
    assert heading.isExpanded() is expanded


@pytest.mark.parametrize('slot, item_id, name', [('sub', 16001, 'Thibron'), ('main', 16000, 'Naegling')])
def test_compare_in_sets_into_a_slot_the_set_does_not_write(qtbot, setup, monkeypatch, slot, item_id, name):
    """I-37: a grip into a set with no sub= line looked like nothing happened. The slot opens, the piece is the
    Preview, and the panel says plainly that the set doesn't set that slot yet."""
    ctx, page = swap_page(qtbot, setup, extra=[row(item_id, name)])
    monkeypatch.setattr(page, '_pick_guide_set', lambda paths, entry: IDLE)
    assert page.compare_from_guide('Alice', 'BLU', slot, item_id, name)
    qtbot.waitUntil(lambda: page.current_path == IDLE and page.current_slot == slot, timeout=5000)
    current = page.replacement_list.currentItem()
    assert current is not None and current.isSelected() and current.data(0, Qt.UserRole)['name'] == name
    label = {'sub': 'Sub', 'main': 'Main'}[slot]
    assert f"Idle.Standard doesn't set {label} yet. Swap in adds a {slot}= line." in page.panel_info.text()
    assert page.swap_btn.isEnabled() and page.staged_in(IDLE) == 0
    # Picking the set in a dialog re-activates the window, which re-reads the Lua. The Preview must survive
    # that even though a slot with no line has no copy fix to keep.
    page.request(preserve_replacement=True)
    wait(qtbot, page)
    current = page.replacement_list.currentItem()
    assert current is not None and current.isSelected() and current.data(0, Qt.UserRole)['name'] == name
    assert page.swap_text.text().startswith(name)


def test_an_inventory_update_keeps_the_guide_piece_selected(qtbot, setup, monkeypatch):
    """I-40: inventory arriving just after Compare in Sets rebuilt the list and dropped the selection, leaving the
    piece listed but not selected (no Preview, no side-by-side)."""
    ctx, page = swap_page(qtbot, setup)
    monkeypatch.setattr(page, '_pick_guide_set', lambda paths, entry: IDLE)
    assert page.compare_from_guide('Alice', 'BLU', 'head', 23101, 'Hashishin Kavuk +3')
    qtbot.waitUntil(lambda: page.current_path == IDLE and page.current_slot == 'head', timeout=5000)
    assert page.swap_text.text().startswith('Hashishin Kavuk +3')
    ctx.inventory_snapshot['Alice'] = [dict(r) for r in ctx.inventory_snapshot['Alice']]   # a fresh snapshot
    ctx.inventory_changed.emit()
    current = page.replacement_list.currentItem()
    assert current is not None and current.isSelected()
    assert current.data(0, Qt.UserRole)['name'] == 'Hashishin Kavuk +3'
    assert page.swap_text.text().startswith('Hashishin Kavuk +3') and page.swap_btn.isEnabled()
    assert page.guide_back_btn.isVisibleTo(page.panel) and page.staged_in(IDLE) == 0


def test_an_inventory_update_keeps_a_planned_guide_piece_selected(qtbot, setup, monkeypatch):
    ctx, fake = setup
    fix_read(ctx, fake)
    page = make_page(qtbot, ctx)
    monkeypatch.setattr(page, '_pick_guide_set', lambda paths, entry: IDLE)
    assert page.compare_from_guide('Alice', 'BLU', 'head', 23101, 'Hashishin Kavuk +3')
    qtbot.waitUntil(lambda: page.current_path == IDLE and page.current_slot == 'head', timeout=5000)
    ctx.inventory_changed.emit()
    current = page.replacement_list.currentItem()
    assert page.planning and current is not None and current.data(0, Qt.UserRole)['item_id'] == 23101


def test_an_inventory_update_that_removes_the_piece_clears_the_preview(qtbot, setup):
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    page._cell_clicked('head')
    select_replacement(page, 'Hashishin Kavuk +3')
    ctx.inventory_snapshot['Alice'] = [r for r in ctx.inventory_snapshot['Alice'] if r['item_id'] != 23101]
    ctx.inventory_changed.emit()
    assert page.replacement_list.currentItem() is None and not page.copy_btn.isEnabled()


def test_a_planned_guide_piece_survives_the_re_read_after_picking_the_set(qtbot, setup, monkeypatch):
    """Review of I-37/I-40: picking the set re-activates the window and re-reads the Lua. A piece you don't own
    (planning mode) is listed by search, so the re-read must search for it again before re-selecting it."""
    ctx, fake = setup
    fix_read(ctx, fake)
    page = make_page(qtbot, ctx)
    monkeypatch.setattr(page, '_pick_guide_set', lambda paths, entry: IDLE)
    assert page.compare_from_guide('Alice', 'BLU', 'head', 23101, 'Hashishin Kavuk +3')
    qtbot.waitUntil(lambda: page.current_path == IDLE and page.current_slot == 'head', timeout=5000)
    assert page.planning
    page.request(preserve_replacement=True)
    wait(qtbot, page)
    current = page.replacement_list.currentItem()
    assert page.planning and current is not None and current.isSelected()
    assert current.data(0, Qt.UserRole)['item_id'] == 23101 and current.data(0, Qt.UserRole)['planned']
    assert page.swap_text.text().startswith('Hashishin Kavuk +3')


def test_a_second_queued_re_read_keeps_the_pick_when_a_heading_is_current(qtbot, setup, monkeypatch):
    """Review of I-37: headings can be the current row since I-36. A second re-read queued behind the first must
    keep the saved pick instead of reading the heading as 'nothing picked'."""
    ctx, page = swap_page(qtbot, setup)
    monkeypatch.setattr(page, '_pick_guide_set', lambda paths, entry: IDLE)
    assert page.compare_from_guide('Alice', 'BLU', 'head', 23101, 'Hashishin Kavuk +3')
    qtbot.waitUntil(lambda: page.current_path == IDLE and page.current_slot == 'head', timeout=5000)
    page.request(preserve_replacement=True)            # page shown: saves the pick
    page.replacement_list.setCurrentItem(page.replacement_list.topLevelItem(0))   # a heading is current
    page.request(preserve_replacement=True)            # window activated: queued behind the first
    wait(qtbot, page)
    current = page.replacement_list.currentItem()
    assert current is not None and current.isSelected()
    assert current.data(0, Qt.UserRole)['name'] == 'Hashishin Kavuk +3'
    assert page.swap_text.text().startswith('Hashishin Kavuk +3')


def test_fill_from_guides_waits_for_the_read_that_showing_sets_starts(qtbot, setup, monkeypatch):
    # Live check (c) 2026-11-22: Guides' "Fill GearSwap set..." shows Sets, whose on_shown starts a re-read; the
    # fill saw the page busy and said "Open a job that uses a Nexus GearSwap profile first."
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    page.read.framework = object()
    calls = []
    monkeypatch.setattr(page, '_fill_ready', lambda: calls.append('ready') or False)
    page._busy = True
    assert page.open_fill_from_guide('g:fc') is True and calls == []
    page._read_done(-1, page.read)   # an older answer: dropped, but the page is idle now
    qtbot.waitUntil(lambda: calls == ['ready'], timeout=2000)
    assert page._fill_after_read is None


def test_tree_caption_says_read_only_only_for_hand_written_files(qtbot, setup):
    """L-1: a Nexus profile the app can edit isn't headed "read-only"."""
    import dataclasses
    from vanadiel_nexus.ui.pages import sets as sets_page
    _ctx, page = swap_page(qtbot, setup)
    assert page.tree_caption.text() == sets_page.TREE_CAPTION_LUA
    page._apply(dataclasses.replace(page.read, framework=object()))
    assert page.tree_caption.text() == sets_page.TREE_CAPTION_NEXUS


def test_skipped_hotkeys_show_a_warning_strip_and_the_sets(qtbot, setup):
    ctx, fake = setup
    fake.results['BLU'] = job_read(warnings=['Hotkeys.lua:20: hotkeys.shared.!%f12: unknown or inapplicable '
                                             'command ps.overlay'])
    page = make_page(qtbot, ctx)
    assert page.body.currentWidget() is page.workspace
    assert page.strip_label.text() == ("1 hotkey skipped: this version of Vana'diel Nexus doesn't know it. "
                                       'Your sets are fine.')
    page.strip_details_btn.click()
    assert 'ps.overlay' in page.details.toPlainText()


def test_i21_gear_eligibility_warning_shows_plain_words_and_keeps_sets_editable(qtbot, setup):
    ctx, fake = setup
    fake.results['BLU'] = job_read(warnings=[
        "Sets/RDM.lua:16: Adhemar Jacket +1 can't be worn by RDM (Sets › engaged › DW › DWCap, body).",
    ])
    page = make_page(qtbot, ctx)
    assert page.body.currentWidget() is page.workspace
    assert page.strip.isVisibleTo(page)
    assert page.strip_label.text() == "⚠ Adhemar Jacket +1 can't be worn by RDM (Sets › engaged › DW › DWCap, body)."
    page.strip_details_btn.click()
    assert 'Adhemar Jacket +1' in page.details.toPlainText()
    assert 'still edit and save' in page.details.toPlainText()


def test_i21_multiple_gear_warnings_summarize_and_list_all_in_details(qtbot, setup):
    ctx, fake = setup
    fake.results['BLU'] = job_read(warnings=[
        "Sets/RDM.lua:16: Adhemar Jacket +1 can't be worn by RDM (Sets › engaged › DW › DWCap, body).",
        "Sets/RDM.lua:22: Carmine Cuisses +1 can't be equipped in body (Sets › engaged › Test, body).",
    ])
    page = make_page(qtbot, ctx)
    assert page.strip.isVisibleTo(page)
    assert '2 gear warnings' in page.strip_label.text()
    page.strip_details_btn.click()
    details = page.details.toPlainText()
    assert "Adhemar Jacket +1 can't be worn by RDM" in details
    assert "Carmine Cuisses +1 can't be equipped in body" in details


# ---------------------------------------------------------------- Weapon Sets group and hover text (2026-12-06)

def test_weapon_sets_get_their_own_group_and_keep_their_subjob_hover_text(qtbot, setup):
    ctx, fake = setup
    heal = SetRead('sets.weapons.Heal', ['weapons', 'Heal'], {'main': piece('main', 'Naegling')}, subjobs=['WHM'])
    fake.results['BLU'] = job_read(sets=job_read().sets + [heal])
    page = make_page(qtbot, ctx)
    groups = [page.tree.topLevelItem(i).text(0) for i in range(page.tree.topLevelItemCount())]
    assert 'Weapons (1)' in groups   # sets.Blank stays in Other
    item = page._items['sets.weapons.Heal']
    assert item.parent().text(0) == 'Weapons (1)'
    assert 'Weapon Set: Only on /WHM.' in item.toolTip(0)
    stage(page, 'sets.weapons.Heal', slot='main', item_id=21609, name='Naegling')
    assert 'Weapon Set: Only on /WHM.' in item.toolTip(0) and '1 staged swap' in item.toolTip(0)


def test_settings_while_reading_says_still_reading_not_no_profile(qtbot, setup, monkeypatch):
    """I26 (live check 2026-12-09): GearSwap settings clicked while Sets re-read its files said
    "Open a job that uses a Nexus GearSwap profile first." even on a Nexus profile job."""
    ctx, _fake = setup
    page = make_page(qtbot, ctx)
    shown = []
    monkeypatch.setattr(page, 'info', lambda title, text: shown.append((title, text)))
    page.read.framework = object()
    page._busy = True
    assert page.open_framework_settings() is False
    assert page._fill_ready() is False
    assert shown == [('GearSwap settings', 'Still reading your GearSwap files. Try again in a moment.'),
                     ('Fill from Guides', 'Still reading your GearSwap files. Try again in a moment.')]
    page._busy = False
    page.read.framework = None
    shown.clear()
    assert page.open_framework_settings() is False
    assert shown == [('GearSwap settings', 'Open a job that uses a Nexus GearSwap profile first.')]


def test_remove_from_set_shows_only_for_nexus_sets_and_applies_the_chosen_way(qtbot, setup, monkeypatch):
    """I27: "Remove from set…" offers the ways that change the slot, previews, then commits one edit."""
    from types import SimpleNamespace
    from PySide6.QtWidgets import QMessageBox
    from vanadiel_nexus.core import framework_edit
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    page._cell_clicked('head')
    assert not page.remove_piece_btn.isVisibleTo(page)             # the player's own Lua: copy and paste only

    select_replacement(page, 'Hashishin Kavuk +3')
    page.swap_btn.click()                                           # a staged swap is dropped by the removal
    monkeypatch.setattr(page.read, 'framework', SimpleNamespace(definition_by_path={IDLE: 'idle'}))
    monkeypatch.setattr(page, '_settle_journal', lambda: True)
    monkeypatch.setattr(framework_edit, 'clear_choices', lambda read, path, slot: ['leave', 'unequip'])
    page._cell_clicked('body')
    page._cell_clicked('head')
    assert page.remove_piece_btn.isVisibleTo(page) and page.remove_piece_btn.isEnabled()

    offered, planned, committed, requests, questions = [], [], [], [], []

    def pick(text):
        def clicked(box):
            offered.append([b.text() for b in box.buttons()])
            return next((b for b in box.buttons() if b.text() == text), None)
        monkeypatch.setattr(QMessageBox, 'exec', lambda box: 0)
        monkeypatch.setattr(QMessageBox, 'clickedButton', clicked)

    plan = framework_edit.EditPlan('p', 'r', 'Sets/BLU.lua', 'd', b'', b'', "'Hashishin Kavuk +2'", '{empty = true}',
                                   'replace', IDLE, 'head',
                                   [framework_edit.Change(IDLE, 'head', 'Hashishin Kavuk +2', 'Unequip')], [], {},
                                   {('BLU', 'idle', 'head'): ('unequip', '', (), '')})
    monkeypatch.setattr(framework_edit, 'plan_slot_clear',
                        lambda read, path, slot, kind, **k: planned.append((path, slot, kind)) or plan)
    monkeypatch.setattr(framework_edit, 'commit', lambda p, journal, recheck=None: committed.append(p))
    monkeypatch.setattr(page, 'request', lambda force=False: requests.append(force))
    monkeypatch.setattr(QMessageBox, 'question', lambda parent, title, text: questions.append((title, text))
                        or QMessageBox.Yes)

    pick('Cancel')
    page.remove_piece_btn.click()
    assert planned == [] and committed == []
    assert 'Leave the slot alone' in offered[-1] and 'Take the piece off' in offered[-1]

    pick('Take the piece off')
    page.remove_piece_btn.click()
    assert planned == [(IDLE, 'head', 'unequip')]
    assert questions[-1][0] == 'Apply to Sets/BLU.lua?'
    assert 'Head: Hashishin Kavuk +2 → Unequip' in questions[-1][1]
    assert 'no gear left' not in questions[-1][1]                   # an unequip still counts as a slot (I17)
    assert committed == [plan] and requests == [True]
    assert 'head' not in page.sessions[page._session_key(IDLE)].swaps
    assert page._action_notice.text().startswith('Took off: Head in ')
    assert 'staged swap was dropped' in page._action_notice.text()

    plan.resolved_after = {('BLU', 'idle', 'head'): ('omitted', '', (), '')}
    pick('Leave the slot alone')
    page.remove_piece_btn.click()
    assert planned[-1] == (IDLE, 'head', 'leave')
    assert 'no gear left' in questions[-1][1]                       # only omits left: Nexus reads it as no set
    assert page._action_notice.text().startswith('Left alone: Head in ')


def test_remove_from_set_refusal_is_explained(qtbot, setup, monkeypatch):
    from types import SimpleNamespace
    from PySide6.QtWidgets import QMessageBox
    from vanadiel_nexus.core import framework_edit
    ctx, page = swap_page(qtbot, setup)
    page._select_path(IDLE)
    monkeypatch.setattr(page.read, 'framework', SimpleNamespace(definition_by_path={IDLE: 'idle'}))
    monkeypatch.setattr(page, '_settle_journal', lambda: True)
    monkeypatch.setattr(framework_edit, 'clear_choices', lambda read, path, slot: ['unequip'])
    page._cell_clicked('head')
    monkeypatch.setattr(QMessageBox, 'exec', lambda box: 0)
    monkeypatch.setattr(QMessageBox, 'clickedButton',
                        lambda box: next(b for b in box.buttons() if b.text() == 'Take the piece off'))
    monkeypatch.setattr(framework_edit, 'plan_slot_clear',
                        lambda *a, **k: framework_edit.Refusal('Server unknown: scan your inventory in game first.'))
    infos = []
    monkeypatch.setattr(page, 'info', lambda title, text: infos.append((title, text)))
    page.remove_piece_btn.click()
    assert infos == [("Can't remove this piece", 'Server unknown: scan your inventory in game first.')]
