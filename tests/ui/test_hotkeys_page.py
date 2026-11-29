"""LC-47 H3: the redesigned Hotkeys page (action rows, key capture, staging, Apply, keyboard)."""
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent

pytest.importorskip('lupa')

from vanadiel_nexus import __version__  # noqa: E402
from vanadiel_nexus.core import framework_install, framework_read, hotkey_profile as hp  # noqa: E402
from vanadiel_nexus.ui.context import AppContext  # noqa: E402
from vanadiel_nexus.ui.pages import hotkeys as page_mod  # noqa: E402
from vanadiel_nexus.ui.pages.hotkeys import HotkeysPage  # noqa: E402

FIXTURE = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'rdm_slice1'


def _reader(profile_dir, expected=None):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


def _make_ctx(tmp_path, monkeypatch, install=True):
    data_dir = tmp_path / 'app_data'
    data_dir.mkdir()
    (data_dir / 'settings.json').write_text('{"setup_dismissed": true}', encoding='utf-8')
    monkeypatch.setenv('VN_DATA_DIR', str(data_dir))
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    profile_dir = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'hk_test'
    if install:
        roaming = tmp_path / 'roaming'
        roaming.mkdir()
        framework_install.install(str(windower), str(data_dir), profile_id='hk_test', character='Testchar',
                                  server=28, source_dir=str(FIXTURE), appdata=str(roaming), read_profile=_reader)
        (profile_dir / 'Hotkeys.lua').write_bytes(
            b"-- test profile\nreturn {schema = 1, kind = 'hotkeys', shared = {\n"
            b"  ['%f12'] = {command = 'ps.cycle', args = {'idle'}},\n"
            b"  ['^%e'] = {command = 'item', args = {'Echo Drops', '<me>'}},\n"
            b"}, jobs = {RDM = {['^%`'] = {command = 'ma', args = {'Dia', '<t>'}}}}}\n")
    ctx = AppContext(__version__)
    ctx.set_windower_dir(str(windower))
    return ctx, profile_dir


@pytest.fixture
def env(qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(page_mod.hotkeys, 'scan_all_hotkeys_and_conflicts', lambda _w: [
        {'norm_key': 'CTRL+P', 'system': 'Windower init.txt', 'action': 'input /party', 'conflict': False},
        {'norm_key': 'F9', 'system': 'FFXI Base Game', 'action': 'Target cycle', 'conflict': False},
    ])
    ctx, profile_dir = _make_ctx(tmp_path, monkeypatch)
    page = HotkeysPage(ctx, reader=_reader)
    qtbot.addWidget(page)
    page.resize(1200, 900)
    page.show()
    page.refresh()
    qtbot.waitUntil(lambda: bool(page.entries), timeout=5000)
    return page, ctx, profile_dir


def _row(page, name):
    return next(r for r in page._rows if r.action.name == name)


def _press(widget, key, mods=Qt.NoModifier, vk=0):
    widget.event(QKeyEvent(QEvent.KeyPress, key, mods, 0, vk, 0, ''))


def test_rows_show_plain_wording_and_current_keys(env):
    page, _ctx, _pd = env
    assert _row(page, 'Switch idle gear').chords == ['%f12']
    assert _row(page, 'Use Echo Drops').chords == ['^%e']
    assert _row(page, 'Lock your weapons').chords == []
    assert _row(page, 'Lock your weapons').set_btn.text() == 'Set a key'
    assert all('ps.' not in r.action.name for r in page._rows)
    assert not any(r.action.name == 'Cast Dia' for r in page._rows)      # RDM-only key hidden on All jobs
    assert page.changes_label.text() == 'No changes' and not page.apply_btn.isEnabled()


def test_capture_by_real_key_press_stages_change_with_chat_guard(env):
    page, _ctx, _pd = env
    row = _row(page, 'Lock your weapons')
    page.start_capture(row)
    assert 'Press a key' in row.set_btn.text()
    _press(row.set_btn, Qt.Key_W, Qt.MetaModifier, 0x57)
    assert page._doc.shared['@%w'] == hp.HotkeyEntry('ps.lock', ('weapon',))
    assert _row(page, 'Lock your weapons').chords == ['@%w']
    assert page.changes_label.text() == '1 change not applied yet' and page.apply_btn.isEnabled()


def test_unusable_key_keeps_capturing_and_escape_cancels(env, qtbot):
    page, _ctx, _pd = env
    row = _row(page, 'Lock your weapons')
    page.start_capture(row)
    _press(row.set_btn, Qt.Key_BracketLeft, Qt.ControlModifier, 0xDB)
    assert page._capturing is row and not page.changes()
    _press(row.set_btn, Qt.Key_Escape, Qt.NoModifier, 0x1B)
    qtbot.waitUntil(lambda: page._capturing is None)
    assert not page.changes()


def test_virtual_keyboard_click_with_layer_sets_win_keys(env):
    page, _ctx, _pd = env
    row = _row(page, 'Lock defensive gear')
    page.start_capture(row)
    page.layer_buttons['win'].setChecked(True)
    assert page._capturing is row                       # toggling a layer doesn't end the capture
    page.keyboard.key_clicked.emit('d')
    assert '@%d' in page._doc.shared


def test_conflict_asks_first_and_pick_another_changes_nothing(env, monkeypatch):
    page, _ctx, _pd = env
    asked = []
    monkeypatch.setattr(page, '_confirm_clash', lambda key, clashes: asked.append((key, clashes)) or False)
    assert not page.assign(_row(page, 'Use Panacea').action, '^%p')
    assert asked == [('Ctrl+P', ['Windower init.txt: input /party'])]
    assert not page.changes()
    monkeypatch.setattr(page, '_confirm_clash', lambda key, clashes: True)
    assert page.assign(_row(page, 'Use Panacea').action, '^%p')
    assert 'Windower init.txt' in _row(page, 'Use Panacea').note.text()


def test_taking_another_actions_key_moves_it(env, monkeypatch):
    page, _ctx, _pd = env
    seen = []
    monkeypatch.setattr(page, '_confirm_clash', lambda key, clashes: seen.extend(clashes) or True)
    page.assign(_row(page, 'Use Remedy').action, '^%e')
    assert 'Nexus: Use Echo Drops (this key moves to the new action)' in seen
    assert _row(page, 'Use Echo Drops').chords == [] and _row(page, 'Use Remedy').chords == ['^%e']


def test_job_pick_edits_that_job_only(env):
    page, _ctx, _pd = env
    page.job_combo.setCurrentIndex(page.job_combo.findData('RDM'))
    assert 'apply to RDM only' in page.banner.text()
    assert _row(page, 'Cast Dia').chords == ['^%`']
    page.remove_key(_row(page, 'Switch idle gear').action, '%f12')
    assert page._doc.jobs['RDM']['%f12'].remove and '%f12' in page._doc.shared
    page.assign(_row(page, 'Switch casting gear').action, '%f11')
    assert '%f11' in page._doc.jobs['RDM'] and '%f11' not in page._doc.shared


def test_apply_writes_file_and_revert_undoes(env):
    page, _ctx, profile_dir = env
    page.assign(_row(page, 'Lock your weapons').action, '@%w')
    page.apply()
    saved = hp.parse_hotkeys((profile_dir / 'Hotkeys.lua').read_bytes())
    assert saved.shared['@%w'] == hp.HotkeyEntry('ps.lock', ('weapon',))
    assert saved.jobs['RDM']['^%`'] == hp.HotkeyEntry('ma', ('Dia', '<t>'))
    assert saved.header == '-- test profile\n'
    assert not page.changes()
    page.remove_key(_row(page, 'Use Echo Drops').action, '^%e')
    assert page.changes()
    page.revert()
    assert not page.changes() and _row(page, 'Use Echo Drops').chords == ['^%e']


def test_keyboard_states_follow_layer_and_size_is_remembered(env):
    page, ctx, _pd = env
    assert page.keyboard.state_of('f12') == 'mine'
    assert page.keyboard.state_of('f9') == 'game'
    page.layer_buttons['ctrl'].setChecked(True)
    assert page.keyboard.state_of('e') == 'mine' and page.keyboard.state_of('p') == 'game'
    assert page.keyboard.state_of('f12') == 'free'
    page.keyboard_combo.setCurrentIndex(page.keyboard_combo.findData('96'))
    assert page.keyboard.layout_id == '96' and ctx.settings.get('hotkeys_keyboard') == '96'


def test_tabs_filter_categories_and_switch_to_source_table(env):
    page, _ctx, _pd = env
    page.tab_buttons['Items & rings'].click()
    assert {r.action.category for r in page._rows} == {'Items & rings'}
    page.tab_buttons['Game'].click()
    assert page.views.currentIndex() == 1 and page.table.visible_count() == 1
    page.tab_buttons['Windower & addons'].click()
    assert page.table.visible_count() == 1
    page.tab_buttons['All'].click()
    assert page.views.currentIndex() == 0


def test_search_filters_rows_by_name_and_key(env):
    page, _ctx, _pd = env
    page.search.setText('ctrl+e')
    assert [r.action.name for r in page._rows if not r.isHidden()] == ['Use Echo Drops']
    page.search.setText('warp')
    assert [r.action.name for r in page._rows if not r.isHidden()] == ['Use Warp Ring']


def test_without_framework_page_is_read_only(qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(page_mod.hotkeys, 'scan_all_hotkeys_and_conflicts', lambda _w: [])
    ctx, _pd = _make_ctx(tmp_path, monkeypatch, install=False)
    page = HotkeysPage(ctx, reader=_reader)
    qtbot.addWidget(page)
    page.show()
    page.refresh()
    assert 'Install the Nexus gear framework' in page.banner.text()
    assert not _row(page, 'Switch idle gear').set_btn.isEnabled()
    assert not page.apply_btn.isEnabled()
