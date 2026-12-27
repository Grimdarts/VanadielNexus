"""LC-47 H3: the redesigned Hotkeys page (action rows, key capture, staging, Apply, keyboard)."""
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QLabel, QMessageBox

pytest.importorskip('lupa')

from tests.conftest import dispose_qobject, register_for_disposal  # noqa: E402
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
    ctx = register_for_disposal(AppContext(__version__))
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
    yield page, ctx, profile_dir
    dispose_qobject(ctx)


def _row(page, name):
    return next(r for r in page._rows if r.action.name == name)


def _shown_binds(page):
    return [r for r in page._bind_rows if not r.isHidden()]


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
    assert asked[0][0] == 'Ctrl+P'
    assert 'Windower init.txt: input /party' in asked[0][1]
    assert any('open party chat' in warning for warning in asked[0][1])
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


def test_job_pick_edits_that_job_only(env, monkeypatch):
    page, _ctx, _pd = env
    page.job_combo.setCurrentIndex(page.job_combo.findData('RDM'))
    assert 'apply to RDM only' in page.banner.text()
    assert _row(page, 'Cast Dia').chords == ['^%`']
    page.remove_key(_row(page, 'Switch idle gear').action, '%f12')
    assert page._doc.jobs['RDM']['%f12'].remove and '%f12' in page._doc.shared
    monkeypatch.setattr(page, '_confirm_clash', lambda *_: True)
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
    assert page.views.currentIndex() == 1 and len(_shown_binds(page)) == 1
    page.tab_buttons['Windower & addons'].click()
    assert len(_shown_binds(page)) == 1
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
    assert 'needs the Nexus gear framework' in page.banner.text() and 'Settings' in page.banner.text()
    assert page.banner_row.isVisibleTo(page) and page.setup_btn.isVisibleTo(page)
    row = _row(page, 'Switch idle gear')
    assert not row.set_btn.isEnabled() and not row.set_btn.isVisibleTo(page)
    assert 'No key' in [row.keys_box.itemAt(i).widget().text() for i in range(row.keys_box.count())
                        if row.keys_box.itemAt(i).widget() is not None and
                        hasattr(row.keys_box.itemAt(i).widget(), 'text')]
    assert not page.apply_btn.isEnabled() and not page.footer.isVisibleTo(page)
    assert not page.add_action_btn.isVisibleTo(page)
    assert 'spell' not in page.search.placeholderText()
    assert page.my_hint.text() == 'Spells, abilities and items you put on keys show here.'
    page.search.setText('cure')
    page._fill_game_results()
    assert page._game_rows == []
    shown = []
    page.window().show_page = shown.append
    page.setup_btn.click()
    assert shown == ['settings']


# ---- H4: "Already set by" tabs -------------------------------------------------------------------------------------

@pytest.fixture
def moving(qtbot, tmp_path, monkeypatch):
    """A Mote library file that binds Ctrl+F12 and Ctrl+V, plus the game's F9."""
    lib = tmp_path / 'Mote-Globals.lua'
    lib.write_text("send_command('bind ^f12 gs c cycle IdleMode')\nsend_command('bind ^v paste')\n",
                   encoding='utf-8')

    def scan(_w):
        out = [{'raw_key': 'F9', 'norm_key': 'F9', 'system': 'FFXI Base Game', 'action': 'Target Nearest PC (Player)',
                'conflict': False, 'editable_file': False}]
        for n, line in enumerate(lib.read_text(encoding='utf-8').splitlines(), 1):
            if line.startswith('--'):
                continue
            raw, action = line.split("'bind ")[1].rstrip("')").split(' ', 1)
            out.append({'raw_key': raw, 'norm_key': {'^f12': 'CTRL+F12', '^v': 'CTRL+V'}[raw],
                        'system': 'GearSwap Lua (Mote-Globals.lua)', 'source_file': str(lib), 'line_num': n,
                        'action': action, 'editable_file': True, 'gearswap': True, 'job': '', 'conflict': False})
        return out

    monkeypatch.setattr(page_mod.hotkeys, 'scan_all_hotkeys_and_conflicts', scan)
    monkeypatch.setattr(page_mod.hs, 'is_library', lambda e: True)
    ctx, profile_dir = _make_ctx(tmp_path, monkeypatch)
    page = HotkeysPage(ctx, reader=_reader)
    qtbot.addWidget(page)
    page.resize(1200, 900)
    page.show()
    page.refresh()
    qtbot.waitUntil(lambda: bool(page.entries), timeout=5000)
    monkeypatch.setattr(page, 'confirm', lambda *a, **k: True)
    page.tab_buttons['Job files'].click()
    yield page, lib, profile_dir, qtbot
    dispose_qobject(ctx)


def test_key_text_is_readable():
    assert page_mod._key_text({'norm_key': 'CTRL+F12'}) == 'Ctrl+F12'
    assert page_mod._key_text({'norm_key': 'CTRL+-'}) == 'Ctrl+-'
    assert page_mod._key_text({'norm_key': 'PRINTSCREEN'}) == 'Print Screen'


def test_library_binds_never_clash_with_nexus_keys(moving):
    page, _lib, _pd, _q = moving
    page._doc = hp.set_key(page._doc, '^%v', hp.HotkeyEntry('ps.lock', ('weapon',)))
    page._rebuild()
    row = _bind(page, 'Ctrl+V')
    assert "That's fine on Nexus jobs" in row.note.text() and row.key_pill.property('tone') != 'warning'
    assert '^%v' not in page.conflicts()


def _bind(page, key):
    return next(r for r in page._bind_rows if r.key_pill.text() == key)


def test_source_rows_use_plain_wording_and_group_by_file(env):
    page, _ctx, _pd = env
    page.tab_buttons['Game'].click()
    row = _shown_binds(page)[0]
    assert row.key_pill.text() == 'F9' and row.move_btn is None and row.more_btn is None
    assert row.section[0].text() == 'The game'
    assert row.does.text() == 'Target cycle'          # unknown base-game wording falls back to the scanner's


def test_move_button_only_where_nexus_can_do_it(moving):
    page, _lib, _pd, _q = moving
    assert _bind(page, 'Ctrl+F12').move_btn is not None
    assert _bind(page, 'Ctrl+V').move_btn is None                 # "paste" isn't something Nexus can run
    assert _bind(page, 'Ctrl+F12').does.text() == "Steps to your next idle set: the gear you wear when you're " \
                                                  "not fighting."


def test_move_stages_key_and_apply_turns_off_the_line(moving):
    page, lib, profile_dir, qtbot = moving
    page.move_to_nexus(_bind(page, 'Ctrl+F12').entry)
    assert page._doc.shared['^%f12'] == hp.HotkeyEntry('ps.cycle', ('idle',))
    assert page.changes_label.text() == '1 change not applied yet'
    row = _bind(page, 'Ctrl+F12')
    assert row.keep_btn is not None and 'when you press Apply' in row.note.text()
    assert lib.read_text(encoding='utf-8').startswith("send_command('bind ^f12")      # nothing written yet
    page.apply()
    saved = hp.parse_hotkeys((profile_dir / 'Hotkeys.lua').read_bytes())
    assert saved.shared['^%f12'] == hp.HotkeyEntry('ps.cycle', ('idle',))
    assert lib.read_text(encoding='utf-8').splitlines()[0].startswith('-- [disabled by Vana')
    qtbot.waitUntil(lambda: not any(r.key_pill.text() == 'Ctrl+F12' for r in page._bind_rows), timeout=5000)
    assert not page.has_unsaved_changes()


def test_keep_it_here_undoes_the_move(moving):
    page, lib, _pd, _q = moving
    before = lib.read_text(encoding='utf-8')
    page.move_to_nexus(_bind(page, 'Ctrl+F12').entry)
    page.keep_here(_bind(page, 'Ctrl+F12').entry)
    assert '^%f12' not in page._doc.shared and not page.has_unsaved_changes()
    assert _bind(page, 'Ctrl+F12').move_btn is not None
    page.move_to_nexus(_bind(page, 'Ctrl+F12').entry)
    page.revert()
    assert not page._pending and lib.read_text(encoding='utf-8') == before


def test_nexus_key_on_same_key_shows_as_conflict(moving, monkeypatch):
    page, _lib, _pd, _q = moving
    monkeypatch.setattr(page_mod.hs, 'is_library', lambda e: False)     # a file every job loads
    page._doc = hp.set_key(page._doc, '^%v', hp.HotkeyEntry('ps.lock', ('weapon',)))
    page._rebuild()
    row = _bind(page, 'Ctrl+V')
    assert 'Your Nexus hotkey "Lock your weapons" uses this key too' in row.note.text()
    assert row.key_pill.property('tone') == 'warning'
    page.move_to_nexus(_bind(page, 'Ctrl+F12').entry)
    assert '^%f12' not in page.conflicts()                       # the moved line no longer counts as a rival


# ---- H5: My actions, search the game's list, Add action… ----------------------------------------------------------

@pytest.fixture
def game(env):
    from tests.core.test_g13_actions import _write_fake_res
    from vanadiel_nexus.core import item_res
    page, ctx, profile_dir = env
    _write_fake_res(Path(ctx.windower_dir))
    (Path(ctx.windower_dir) / 'res' / 'items.lua').write_text(
        'return {\n    [4151] = {id=4151,en="Echo Drops",enl="flask of echo drops",category="Usable",flags=0,'
        'stack=12,targets=1,type=7},\n}\n', encoding='utf-8')
    item_res.clear()
    return page, ctx, profile_dir


def _search(page, qtbot, text):
    page.search.setText(text)
    qtbot.waitUntil(lambda: not page._game_timer.isActive(), timeout=2000)
    page._fill_game_results()
    return [r.action.name for r in page._game_rows]


def test_my_actions_holds_file_keys_that_are_not_built_in(env):
    page, _ctx, _pd = env
    page.job_combo.setCurrentIndex(page.job_combo.findData('RDM'))
    dia = _row(page, 'Cast Dia')
    assert dia.section_title.text() == 'My actions' and dia.chords == ['^%`']
    assert not page.my_hint.isVisibleTo(page)
    page.job_combo.setCurrentIndex(0)
    assert page.my_hint.isVisibleTo(page) and page.add_action_btn.isEnabled()


def test_search_offers_game_actions_and_add_as_hotkey_asks_for_a_key(game, qtbot, monkeypatch):
    page, _ctx, profile_dir = game
    page.job_combo.setCurrentIndex(page.job_combo.findData('RDM'))
    assert _search(page, qtbot, 'cure') == ['Cure IV', 'Cure V']
    assert page.game_title.isVisibleTo(page)
    assert page._game_rows[0].add_btn.text() == 'Add as hotkey'
    page._game_rows[0].add_btn.click()
    row = _row(page, 'Cast Cure IV')
    assert row.section_title.text() == 'My actions' and page._capturing is row
    assert 'Press a key' in row.set_btn.text()
    prompts = []
    monkeypatch.setattr(page, '_confirm_clash', lambda *args: prompts.append(args) or True)
    _press(row.set_btn, Qt.Key_C, Qt.ControlModifier, 0x43)
    assert any('check target' in warning for warning in prompts[0][1])
    assert page._doc.jobs['RDM']['^%c'] == hp.HotkeyEntry('ma', ('Cure IV', '<stpc>'))
    page.apply()
    saved = hp.parse_hotkeys((profile_dir / 'Hotkeys.lua').read_bytes())
    assert saved.jobs['RDM']['^%c'] == hp.HotkeyEntry('ma', ('Cure IV', '<stpc>'))
    assert _search(page, qtbot, 'cure iv') == ['Cure IV']
    assert page._game_rows[0].add_btn.text() == 'Set a key'       # already listed


def test_adding_a_built_in_game_action_reuses_its_row(game, qtbot):
    page, _ctx, _pd = game
    assert _search(page, qtbot, 'echo')[0] == 'Echo Drops'
    assert page._game_rows[0].add_btn.text() == 'Set a key'
    page._game_rows[0].add_btn.click()
    assert page._capturing is _row(page, 'Use Echo Drops')
    assert not page._added


def test_cancelled_capture_keeps_the_added_action_for_later(game, qtbot):
    page, _ctx, _pd = game
    _search(page, qtbot, 'provoke')
    page._game_rows[0].add_btn.click()
    row = _row(page, 'Use Provoke')
    _press(row.set_btn, Qt.Key_Escape)
    qtbot.waitUntil(lambda: page._capturing is None, timeout=2000)
    qtbot.wait(10)
    assert _row(page, 'Use Provoke').chords == [] and not page.changes()


def test_no_game_results_on_source_tabs_or_without_a_framework(game, qtbot):
    page, _ctx, _pd = game
    page.tab_buttons['Game'].click()
    page.search.setText('cure')
    page._fill_game_results()
    assert page._game_rows == []


def test_add_action_dialog_checks_the_name_and_target(game, qtbot):
    page, _ctx, _pd = game
    dialog = page_mod.AddActionDialog(page, page.catalog(), 'RDM')
    qtbot.addWidget(dialog)
    assert dialog.picked() == (None, 'Type a name.')
    dialog.name.setText('Cure VI')
    assert 'no spell called "Cure VI"' in dialog.picked()[1]
    dialog.name.setText('cure iv')
    found, target = dialog.picked()
    assert found.name == 'Cure IV' and target == '<stpc>'
    dialog.target.setCurrentIndex(dialog.target.findData('<me>'))
    assert dialog.picked()[1] == '<me>'
    dialog.kind.setCurrentIndex(dialog.kind.findData('ws'))
    assert dialog.completer.model().stringList()[:2] == ['Dimidiation', 'Expiacion']
    dialog.name.setText('Savage Blade')
    dialog._accept()
    assert dialog.result() == page_mod.QDialog.Accepted
    page.add_game_action(*dialog.result_action)
    assert page._capturing is _row(page, 'Weapon skill: Savage Blade')
    assert _row(page, 'Weapon skill: Savage Blade').action.args == ('Savage Blade', '<me>')


def test_add_action_unpack_offers_presets_and_accepts_a_typed_name(game, qtbot):
    page, _ctx, _pd = game
    old = page_mod.AddActionDialog(page, page.catalog())
    qtbot.addWidget(old)
    assert old.kind.findData('ps.unpack') == -1

    dialog = page_mod.AddActionDialog(page, page.catalog(), unpack_items=('Toolbag (Shihe)',))
    qtbot.addWidget(dialog)
    dialog.kind.setCurrentIndex(dialog.kind.findData('ps.unpack'))
    assert dialog.completer.model().stringList() == ['Toolbag (Shihe)']
    dialog.name.setText('toolbag (shihe)')
    found, target = dialog.picked()
    assert found.entry(target).args == ('Toolbag (Shihe)',)
    dialog.name.setText('Bullet Pouch')
    found, target = dialog.picked()
    assert found.entry(target).args == ('Bullet Pouch',)
    dialog.name.setText('Bullet Pouch <me>')
    assert dialog.picked()[0] is None


def test_add_action_siphon_is_argument_free_and_only_offered_for_supported_smn(game, qtbot, monkeypatch):
    page, _ctx, _pd = game
    installed_version = (1, 2, 23)

    def installed_features(_windower, *, min_version=()):
        return {'smn'} if installed_version >= min_version else set()

    monkeypatch.setattr(page_mod.framework_read, 'installed_features', installed_features)

    def picker(job):
        dialog = page_mod.AddActionDialog(page, page.catalog(), job, windower_dir='fixture')
        qtbot.addWidget(dialog)
        return dialog

    assert picker('SMN').kind.findData('ps.siphon') == -1
    installed_version = (1, 2, 24)
    assert picker('RDM').kind.findData('ps.siphon') == -1
    dialog = picker('SMN')
    dialog.kind.setCurrentIndex(dialog.kind.findData('ps.siphon'))
    assert dialog.kind.currentText() == page_mod.g13_actions.SIPHON_TITLE
    assert not dialog.form.isRowVisible(dialog.name)
    assert not dialog.form.isRowVisible(dialog.target)
    assert dialog.siphon_tip.text() == page_mod.g13_actions.SIPHON_TIP
    dialog._accept()
    page.job_combo.addItem('SMN', 'SMN')
    page.job_combo.setCurrentIndex(page.job_combo.findData('SMN'))
    page.add_game_action(*dialog.result_action)
    assert page._capturing is _row(page, page_mod.g13_actions.SIPHON_TITLE)
    assert page._capturing.action.args == ()
    page.job_combo.setCurrentIndex(page.job_combo.findData('RDM'))
    assert all(action.command != 'ps.siphon' for action in page._my_actions())


def test_add_action_maneuver_is_argument_free_and_only_offered_for_supported_pup(game, qtbot, monkeypatch):
    page, _ctx, _pd = game
    actions = page_mod.g13_actions
    installed_version = (1, 2, 25)

    def installed_features(_windower, *, min_version=()):
        return {'pup'} if installed_version >= min_version else set()

    monkeypatch.setattr(page_mod.framework_read, 'installed_features', installed_features)

    def picker(job):
        dialog = page_mod.AddActionDialog(page, page.catalog(), job, windower_dir='fixture')
        qtbot.addWidget(dialog)
        return dialog

    assert picker('PUP').kind.findData('ps.maneuver') == -1
    installed_version = (1, 2, 26)
    assert picker('WAR').kind.findData('ps.maneuver') == -1
    dialog = picker('PUP')
    dialog.kind.setCurrentIndex(dialog.kind.findData('ps.maneuver'))
    assert dialog.kind.currentText() == actions.MANEUVER_TITLE
    assert not dialog.form.isRowVisible(dialog.name)
    assert not dialog.form.isRowVisible(dialog.target)
    assert not dialog.maneuver_tip.isHidden() and dialog.siphon_tip.isHidden()
    dialog._accept()
    page.job_combo.addItem('PUP', 'PUP')
    page.job_combo.setCurrentIndex(page.job_combo.findData('PUP'))
    page.add_game_action(*dialog.result_action)
    assert page._capturing is _row(page, actions.MANEUVER_TITLE)
    assert page._capturing.action.args == ()
    page.job_combo.setCurrentIndex(page.job_combo.findData('RDM'))
    assert all(action.command != 'ps.maneuver' for action in page._my_actions())


@pytest.mark.parametrize('command, title, tip', [
    ('run.rune.cycle', page_mod.g13_actions.RUNE_CYCLE_TITLE, page_mod.g13_actions.RUNE_CYCLE_TIP),
    ('run.rune.apply', page_mod.g13_actions.RUNE_APPLY_TITLE, page_mod.g13_actions.RUNE_APPLY_TIP),
])
def test_add_action_rune_shortcuts_gate_run_main_and_subjob(game, qtbot, monkeypatch, command, title, tip):
    page, _ctx, _pd = game
    installed_version = (1, 2, 24)
    live = SimpleNamespace(fresh=True, profile_id='hk_test', character='Testchar', server=28,
                           main='RDM', sub='RUN')
    monkeypatch.setattr(page_mod.controls_edit, 'read_live_state', lambda _path: live)
    monkeypatch.setattr(page_mod.framework_read, 'installed_features',
                        lambda _windower, *, min_version=(): {'run'} if installed_version >= min_version else set())

    def picker():
        dialogs = []

        def open_dialog(dialog):
            qtbot.addWidget(dialog)
            dialogs.append(dialog)
            return page_mod.QDialog.Rejected

        monkeypatch.setattr(page_mod.AddActionDialog, 'exec', open_dialog)
        page.open_add_action()
        return dialogs[0]

    page.job_combo.addItem('RUN', 'RUN')
    page.job_combo.setCurrentIndex(page.job_combo.findData('RUN'))
    assert picker().kind.findData(command) == -1
    installed_version = (1, 2, 25)
    page.job_combo.setCurrentIndex(page.job_combo.findData('RDM'))
    assert picker().kind.findData(command) == -1
    page.job_combo.setCurrentIndex(page.job_combo.findData('RUN'))

    dialog = picker()
    dialog.kind.setCurrentIndex(dialog.kind.findData(command))
    assert dialog.kind.currentText() == title
    assert not dialog.form.isRowVisible(dialog.name)
    assert not dialog.form.isRowVisible(dialog.target)
    assert dialog.tips[command].text() == tip
    dialog._accept()
    page.add_game_action(*dialog.result_action)
    assert page._capturing is _row(page, title)
    assert page._capturing.action.args == ()

    page.job_combo.setCurrentIndex(page.job_combo.findData('RDM'))
    assert all(action.command != command for action in page._my_actions())
    installed_version = (1, 2, 32)
    assert picker().kind.findData(command) == -1
    # S41: on 1.2.33+ (/RUN supported), rune shortcuts appear without guessing the Job filter or needing live state.
    installed_version = (1, 2, 33)
    assert picker().kind.findData(command) >= 0
    assert any(action.command == command for action in page._my_actions())
    live.sub = 'NIN'
    assert picker().kind.findData(command) >= 0
    live.sub, live.fresh = 'RUN', False
    assert picker().kind.findData(command) >= 0
    page.job_combo.setCurrentIndex(page.job_combo.findData(''))
    assert picker().kind.findData(command) >= 0


def test_s42_hotkeys_offers_g13_framework_actions_in_dialog_and_search(game, qtbot, monkeypatch):
    """S41/S42: Hotkeys Add action… and search offer G13 framework shortcuts supported by Hotkeys.lua."""
    page, _ctx, _pd = game
    monkeypatch.setattr(
        page_mod.framework_read,
        'installed_features',
        lambda _w, *, min_version=(): {'run', 'dnc', 'cor', 'bst', 'smn', 'nin', 'enchantment', 'unpack'},
    )
    page._profile_meta_cache = (
        {'RDM': {'Weapon': ['Sword', 'Club'], 'SpellMode': ['Normal', 'Burst']}},
        ('Warp Cudgel',),
    )

    # Search finds Next rune, Dancer step, Quick Draw, Follow, Job mode, and Enchanted item
    for query, expected_cmd in (
        ('next rune', 'run.rune.cycle'),
        ('quickstep', 'ps.step'),
        ('fire shot', 'ps.qd'),
        ('weapon style', 'ps.mode'),
        ('warp cudgel', 'ps.enchant'),
        ('follow testchar', 'follow'),
    ):
        page.search.setText(query)
        page._fill_game_results()
        assert any(row.action.command == expected_cmd for row in page._game_rows), f'{query!r} missing {expected_cmd}'

    # AddActionDialog offers every G13 framework kind supported by Hotkeys.lua and produces valid entries
    extra = page._extra_framework_actions()
    dialog = page_mod.AddActionDialog(page, page.catalog(), '', windower_dir=page.ctx.windower_dir,
                                      extra_actions=extra, character_name='Testchar')
    qtbot.addWidget(dialog)
    for kind_key in ('run.rune.cycle', 'run.rune.apply', 'extra:rune', 'extra:mode', 'extra:enchant',
                     'extra:step', 'extra:qd', 'extra:ready', 'extra:ninjutsu', 'follow',
                     'gear:Modes', 'gear:Locks & Weapons', 'gear:Protections & Reactions', 'gear:Scholar Arts'):
        idx = dialog.kind.findData(kind_key)
        assert idx >= 0, f'Missing kind {kind_key}'
        dialog.kind.setCurrentIndex(idx)
        found, target = dialog.picked()
        assert found is not None, f'Kind {kind_key} failed picked(): {target}'
        assert hp.validate_entry(found.entry(target)) == ''
    for kind in ('Modes', 'Locks & Weapons', 'Protections & Reactions', 'Scholar Arts'):
        assert all(hp.validate_entry(a.entry()) == '' for a in dialog._extra_by_kind[f'gear:{kind}'])
    assert any('Chat Prefixes (Typed Text) are unavailable' in label.text() for label in dialog.findChildren(QLabel))


def test_s42_addon_hotkeys_use_saved_values_and_apply(env, qtbot, monkeypatch):
    page, ctx, profile_dir = env
    addons = Path(ctx.windower_dir) / 'addons'
    azure = addons / 'AzureSets' / 'data'
    azure.mkdir(parents=True)
    (azure / 'settings.xml').write_text(
        '<settings><Testchar><spellsets><Melee_2 /></spellsets></Testchar></settings>', encoding='utf-8')
    homepoints = addons / 'Homepoints'
    homepoints.mkdir()
    destination = "Southern San d'Oria [S] 1"
    (homepoints / 'map.lua').write_text(f'["{destination}"] = {{}}', encoding='utf-8')

    extra = page._extra_framework_actions()
    addon_actions = [a for a in extra if a.command == 'addon']
    assert len({a.args[0] for a in addon_actions}) == 27
    dialog = page_mod.AddActionDialog(page, (), extra_actions=extra)
    qtbot.addWidget(dialog)
    for addon, expected in (
        ('AzureSets', ('azuresets.load', 'Melee_2')),
        ('Homepoints', ('homepoint.warp', destination)),
        ('Treasury', ('treasury.lotall',)),
    ):
        dialog.kind.setCurrentIndex(dialog.kind.findData(f'addon:{addon}'))
        assert f'Needs {addon}' in dialog.choice.currentText()
        action, target = dialog.picked()
        assert action.entry(target) == hp.HotkeyEntry('addon', expected)
        assert page_mod.hc.as_hotkey_action(action).needs == f'Needs {addon}'

    home = next(a for a in addon_actions if a.args == ('homepoint.warp', destination))
    messages = []
    monkeypatch.setattr(QMessageBox, 'question',
                        lambda _parent, _title, question, *_args: messages.append(question) or QMessageBox.Yes)
    page.add_game_action(home)
    assert messages == ['Load Homepoints on Testchar too?']
    assert ctx.addon_chars.enabled('windower.homepoints', 'Testchar', False)
    assert not ctx.addon_chars.enabled('windower.homepoints', 'Otherchar', False)
    page.add_game_action(home)
    assert len(messages) == 1

    page.search.setText('check gear stats')
    page._fill_game_results()
    hit = next(row.action for row in page._game_rows if row.action.args == ('checkparam.self',))
    monkeypatch.setattr(page, '_confirm_clash', lambda *_: True)
    monkeypatch.setattr(page, 'info', lambda title, detail: pytest.fail(f'{title}: {detail}'))
    assert page.assign(page_mod.hc.as_hotkey_action(hit), '^%7')
    assert page.assign(page_mod.hc.as_hotkey_action(home), '^%8')
    page.apply()
    saved = hp.parse_hotkeys((profile_dir / 'Hotkeys.lua').read_bytes())
    assert saved.shared['^%7'].args == ('checkparam.self',)
    assert saved.shared['^%8'].args == ('homepoint.warp', destination)
    assert hp.describe(saved.shared['^%7']).name == 'Check Gear Stats'
    assert hp.describe(saved.shared['^%8']).name == f'Warp to Home Point: {destination}'

    original = framework_read.installed_features
    monkeypatch.setattr(framework_read, 'installed_features',
                        lambda windower, *, min_version=(): original(windower) if min_version < (1, 2, 40) else set())
    assert all(a.command != 'addon' for a in page._extra_framework_actions())


# ---- H6: unapplied changes are never lost silently ---------------------------------------------------------------

def _answer(monkeypatch, button_text):
    """Make the next 'not applied' question click `button_text`; returns the list of questions asked."""
    asked = []

    def exec_(box):
        asked.append(box.text())
        assert box.defaultButton().text() == 'Keep editing'
        box_button = next(b for b in box.buttons() if b.text() == button_text)
        box_button.click()
        return 0

    monkeypatch.setattr(page_mod.QMessageBox, 'exec', exec_)
    return asked


def test_framework_installed_shows_footer_and_no_settings_button(env):
    page, _ctx, _pd = env
    assert page.footer.isVisibleTo(page) and not page.banner_row.isVisibleTo(page)
    assert page.add_action_btn.isVisibleTo(page)


def test_confirm_discard_keeps_changes_unless_discard_is_clicked(env, monkeypatch):
    page, _ctx, _pd = env
    assert page.confirm_discard()                     # nothing staged: no question
    page.assign(_row(page, 'Lock your weapons').action, '@%w')
    asked = _answer(monkeypatch, 'Keep editing')
    assert not page.confirm_discard() and page.changes()
    assert asked == ["1 hotkey change hasn't been applied. Discard it?"]
    _answer(monkeypatch, 'Discard')
    assert page.confirm_discard() and not page.changes()


def test_refresh_keeps_staged_changes_when_the_file_is_unchanged(env, monkeypatch):
    page, _ctx, profile_dir = env
    page.assign(_row(page, 'Lock your weapons').action, '@%w')
    page.refresh()
    assert page._doc.shared['@%w'] == hp.HotkeyEntry('ps.lock', ('weapon',))
    assert page.changes_label.text() == '1 change not applied yet'
    messages = []
    monkeypatch.setattr(page, 'status', messages.append)
    raw = (profile_dir / 'Hotkeys.lua').read_bytes().replace(b"'idle'", b"'engaged'")
    (profile_dir / 'Hotkeys.lua').write_bytes(raw)
    page.refresh()
    assert not page.changes() and 'changed outside the app' in messages[-1]
    assert _row(page, 'Switch engaged gear').chords == ['%f12']


def test_switching_profile_asks_and_can_be_cancelled(env, monkeypatch):
    page, _ctx, _pd = env
    import dataclasses
    other = dataclasses.replace(page._profile, profile_id='other')
    page._profiles.append(other)
    page.profile_combo.addItem('Other · other', 'other')
    page.assign(_row(page, 'Lock your weapons').action, '@%w')
    _answer(monkeypatch, 'Keep editing')
    page.profile_combo.setCurrentIndex(1)
    assert page.profile_combo.currentData() == 'hk_test' and page.changes()
    _answer(monkeypatch, 'Discard')
    page.profile_combo.setCurrentIndex(1)
    assert page._profile.profile_id == 'other' and not page.changes()


def test_closing_the_app_asks_about_unapplied_hotkeys(qtbot, tmp_path, monkeypatch):
    from vanadiel_nexus.ui.main_window import MainWindow
    monkeypatch.setattr(page_mod.hotkeys, 'scan_all_hotkeys_and_conflicts', lambda _w: [])
    ctx, _pd = _make_ctx(tmp_path, monkeypatch)
    win = MainWindow(ctx)
    qtbot.addWidget(win)
    page = next(p for p in win.pages if p.key == 'hotkeys')
    page.refresh()
    page.assign(_row(page, 'Lock your weapons').action, '@%w')
    _answer(monkeypatch, 'Keep editing')
    win.show_page('gear')
    assert not win.close()
    assert win.stack.currentWidget() is page          # brought back to the changes
    _answer(monkeypatch, 'Discard')
    assert win.close()


def test_keep_editing_on_hotkeys_keeps_the_staged_sets_swaps_too(qtbot, tmp_path, monkeypatch):
    """Closing asks every page before dropping anything: Yes on Sets, then Keep editing on Hotkeys, loses nothing."""
    from vanadiel_nexus.ui import main_window as mw
    monkeypatch.setattr(page_mod.hotkeys, 'scan_all_hotkeys_and_conflicts', lambda _w: [])
    ctx, _pd = _make_ctx(tmp_path, monkeypatch)
    win = mw.MainWindow(ctx)
    qtbot.addWidget(win)
    sets_page = win._sets_page()
    sets_page._read_key = ('W', 'Alice', 'BLU', '')
    sets_page.session_for('sets.Idle').stage('head', 23101, 'Hashishin Kavuk +3')
    page = next(p for p in win.pages if p.key == 'hotkeys')
    page.refresh()
    page.assign(_row(page, 'Lock your weapons').action, '@%w')
    from vanadiel_nexus.ui.pages import sets as sets_mod
    monkeypatch.setattr(sets_mod.QMessageBox, 'question', lambda *a, **k: sets_mod.QMessageBox.Yes)
    _answer(monkeypatch, 'Keep editing')
    assert not win.close()
    assert sets_page.staged_summary()[0] == 1 and page.changes()
    sets_page.discard_sessions()
    page.revert()                                         # nothing left to ask about when the test closes it


def test_update_question_names_unapplied_hotkey_changes(qtbot, tmp_path, monkeypatch):
    from vanadiel_nexus.ui import main_window as mw, update_dialog
    monkeypatch.setattr(page_mod.hotkeys, 'scan_all_hotkeys_and_conflicts', lambda _w: [])
    ctx, _pd = _make_ctx(tmp_path, monkeypatch)
    win = mw.MainWindow(ctx)
    qtbot.addWidget(win)
    page = next(p for p in win.pages if p.key == 'hotkeys')
    page.refresh()
    page.assign(_row(page, 'Lock your weapons').action, '@%w')
    asked = []
    monkeypatch.setattr(update_dialog, 'ask', lambda parent, info, current, staged: asked.append(staged) or False)
    win._offer_update({'version': '9.9.9', 'notes': '', 'url': 'x'})
    assert asked == ["1 hotkey change you haven't applied will be discarded."]
    assert page.changes()                                 # Later keeps them
    page.revert()


def test_change_key_by_clicking_the_on_screen_keyboard_replaces_the_old_key(env):
    page, _ctx, _pd = env
    row = _row(page, 'Use Echo Drops')
    page._change_key(row, '^%e')
    page.layer_buttons['win'].setChecked(True)
    page.keyboard.key_clicked.emit('d')
    assert '@%d' in page._doc.shared and '^%e' not in page._doc.shared
    assert _row(page, 'Use Echo Drops').chords == ['@%d'] and not page._replacing


def test_moving_a_job_bind_an_all_jobs_key_already_covers_stages_only_the_file_line(moving, monkeypatch):
    page, lib, _pd, _q = moving
    page._saved = page._doc = hp.set_key(page._doc, '^%f12', hp.HotkeyEntry('ps.cycle', ('idle',)))
    page._saved = page._doc.copy()
    entry = dict(_bind(page, 'Ctrl+F12').entry, job='RDM')
    monkeypatch.setattr(page_mod.hs, 'plan_move', lambda e, jobs: (
        page_mod.hs.MovePlan('^%f12', hp.HotkeyEntry('ps.cycle', ('idle',)), 'RDM', 'RDM'), ''))
    page.move_to_nexus(entry)
    assert page_mod.hs.entry_id(entry) in page._pending
    assert not page.changes() and page.change_count() == 1      # only the file line is turned off on Apply


def test_a_file_that_cannot_be_written_does_not_break_apply(moving, monkeypatch):
    page, _lib, profile_dir, _q = moving
    page.move_to_nexus(_bind(page, 'Ctrl+F12').entry)

    def locked(_entry, **_kw):
        raise PermissionError('read-only')

    monkeypatch.setattr(page_mod.hotkeys, 'disable_bind', locked)
    page.apply()
    assert hp.parse_hotkeys((profile_dir / 'Hotkeys.lua').read_bytes()).shared['^%f12']
    assert not page._pending
    assert "Couldn't turn off Ctrl+F12" in page._action_notice.text()


def test_a_capture_survives_the_page_redrawing(env):
    """The first scan can finish while 'Set a key' waits: the new row keeps waiting for the key."""
    page, _ctx, _pd = env
    page.start_capture(_row(page, 'Lock your weapons'))
    page._scan_done(page.entries)                       # redraws every row
    row = _row(page, 'Lock your weapons')
    assert page._capturing is row and row.set_btn.armed and page.capture_hint.isVisibleTo(page)
    _press(row.set_btn, Qt.Key_W, Qt.MetaModifier, 0x57)
    assert page._doc.shared['@%w'] == hp.HotkeyEntry('ps.lock', ('weapon',))


def test_a_new_windower_folder_without_the_profile_says_the_changes_were_dropped(env, monkeypatch):
    page, _ctx, _pd = env
    page.assign(_row(page, 'Lock your weapons').action, '@%w')
    monkeypatch.setattr(page_mod.controls_edit, 'discover_profiles', lambda *_a: [])
    messages = []
    monkeypatch.setattr(page, 'status', messages.append)
    page.refresh()
    assert not page.changes() and messages and 'were dropped' in messages[-1]


def test_turn_off_that_is_refused_says_so(env, monkeypatch):
    page, _ctx, _pd = env
    shown = []
    monkeypatch.setattr(page, 'confirm', lambda *a, **k: True)
    monkeypatch.setattr(page, 'info', lambda title, text: shown.append((title, text)))
    monkeypatch.setattr(page_mod.hotkeys, 'disable_bind', lambda e: False)
    page._disable({'norm_key': 'F11', 'raw_key': 'f11', 'source_file': 'X_RDM.lua', 'line_num': 3,
                   'action': 'gs c a'})
    assert shown and shown[0][0] == "Couldn't turn off that key" and 'Nothing was changed' in shown[0][1]


def test_added_action_without_a_key_is_kept_after_a_restart(game, qtbot):
    page, ctx, _pd = game
    _search(page, qtbot, 'provoke')
    page._game_rows[0].add_btn.click()
    _press(_row(page, 'Use Provoke').set_btn, Qt.Key_Escape)
    qtbot.waitUntil(lambda: page._capturing is None, timeout=2000)
    assert ctx.settings.get('hotkeys_my_actions') == {'hk_test': [{'command': 'ja', 'args': ['Provoke', '<t>']}]}
    again = HotkeysPage(ctx, reader=_reader)        # a new page reads the same settings, like the next app start
    qtbot.addWidget(again)
    again.refresh()
    qtbot.waitUntil(lambda: bool(again.entries), timeout=5000)
    row = _row(again, 'Use Provoke')
    assert row.section_title.text() == 'My actions' and row.chords == [] and row.removable


def test_remove_takes_a_kept_action_off_my_actions(game, qtbot):
    page, ctx, _pd = game
    _search(page, qtbot, 'provoke')
    page._game_rows[0].add_btn.click()
    _press(_row(page, 'Use Provoke').set_btn, Qt.Key_Escape)
    qtbot.waitUntil(lambda: page._capturing is None, timeout=2000)
    qtbot.wait(10)
    row = _row(page, 'Use Provoke')
    remove = next(b for b in row.findChildren(page_mod.QPushButton) if b.text() == 'Remove')
    remove.click()
    assert not any(r.action.name == 'Use Provoke' for r in page._rows)
    assert not page.changes() and not ctx.settings.get('hotkeys_my_actions')


def test_taking_the_last_key_off_a_spell_keeps_it_listed(env):
    page, ctx, _pd = env
    page.job_combo.setCurrentIndex(page.job_combo.findData('RDM'))
    dia = _row(page, 'Cast Dia')
    page.remove_key(dia.action, '^%`')
    dia = _row(page, 'Cast Dia')
    assert dia.chords == [] and dia.removable
    assert ctx.settings.get('hotkeys_my_actions')['hk_test'] == [{'command': 'ma', 'args': ['Dia', '<t>']}]


@pytest.mark.parametrize('rename', [False, True], ids=['rewrite', 'rename-and-replace'])
def test_apply_rechecks_a_staged_move_when_the_file_changed(qtbot, tmp_path, monkeypatch, rename):
    """Batch 12: a file edited after Move was staged (even keeping its size and time stamp) must not end with
    both the Nexus key saved and the old line still set. Apply undoes that move and saves nothing."""
    import os
    ctx, profile_dir = _make_ctx(tmp_path, monkeypatch)
    lib = Path(ctx.windower_dir) / 'addons' / 'GearSwap' / 'libs' / 'Mote-Globals.lua'
    lib.parent.mkdir()
    command = b"send_command('bind ^f12 gs c cycle IdleMode')"
    lib.write_bytes(b'    ' + command + b' ' * len(b' then end'))
    page = HotkeysPage(ctx, reader=_reader)
    qtbot.addWidget(page)
    page.show()
    page.refresh()

    def source_row():
        return next((e for e in page.entries if e.get('source_file') == str(lib)), None)

    qtbot.waitUntil(lambda: source_row() is not None)
    entry = source_row()
    monkeypatch.setattr(page, 'confirm', lambda *args, **kwargs: True)
    shown = []
    monkeypatch.setattr(page, 'info', lambda title, text: shown.append((title, text)))
    page.move_to_nexus(entry)
    assert page._pending and not shown
    hotkeys_before = (profile_dir / 'Hotkeys.lua').read_bytes()

    meta = lib.stat()
    if rename:
        lib.rename(lib.with_suffix('.prior'))
    changed = b'if  ' + command + b' then end'
    lib.write_bytes(changed)
    os.utime(lib, ns=(meta.st_atime_ns, meta.st_mtime_ns))

    page.apply()
    assert shown and shown[-1][0] == "Hotkeys not saved" and 'Ctrl+F12' in shown[-1][1]
    assert not page._pending
    assert (profile_dir / 'Hotkeys.lua').read_bytes() == hotkeys_before
    assert lib.read_bytes() == changed
    assert not page.has_unsaved_changes()


def test_add_action_sits_beside_job_above_search(env):
    page, _, _ = env
    assert page.job_combo.geometry().right() < page.add_action_btn.geometry().left()
    assert page.add_action_btn.mapTo(page, QPoint(0, page.add_action_btn.height())).y() < page.search.y()
    page.search.setText("nothing matches this")
    assert page.add_action_btn.isVisibleTo(page)

def test_game_picker_compares_all_modifiers_before_staging(env, monkeypatch):
    page, _ctx, _pd = env
    page.entries = []  # A player can start picking a key before Windower's scan finishes.
    action = _row(page, 'Lock your weapons').action
    warnings = []
    monkeypatch.setattr(page, '_confirm_clash', lambda *args: warnings.append(args) or False)
    for chord in ('%j', '^%j', '!%j', '^%-'):
        assert not page.assign(action, chord)
    assert [key for key, _ in warnings] == ['J', 'Ctrl+J', 'Alt+J', 'Ctrl+-']
    assert 'camera left' in warnings[0][1][0]
    assert all('job abilities' in warnings[i][1][0] for i in (1, 2))
    assert 'main menu' in warnings[3][1][0]
    assert not page.changes()
    assert page.assign(action, '~%j')  # Shift+J is distinct from the reference keys.
    assert page.assign(action, '%e')
    assert len(warnings) == 4


def test_source_key_change_can_cancel_an_ffxi_override(env, monkeypatch):
    from vanadiel_nexus.ui.pages import hotkeys as ui_hotkeys

    page, _ctx, _pd = env
    wrote = []
    monkeypatch.setattr(ui_hotkeys.QInputDialog, 'getText', lambda *_: ('Alt+E', True))
    monkeypatch.setattr(ui_hotkeys.hotkeys, 'rebind', lambda *args: wrote.append(args) or True)
    seen = []
    monkeypatch.setattr(page, '_confirm_clash', lambda *args: seen.append(args) or False)
    page._rebind({'norm_key': 'F12', 'action': 'showfps'})
    assert seen[0][0] == 'Alt+E' and any('equipment' in line for line in seen[0][1])
    assert not wrote


def test_keyboard_divider_is_remembered(env, qtbot):
    """Owner 2026-12-18: the list/keyboard divider went back to the default on every start."""
    page, ctx, _profile_dir = env
    total = sum(page.splitter.sizes())
    page.splitter.setSizes([total - 250, 250])
    page.splitter._save_divider()
    saved = ctx.settings.get('divider_hotkeys')
    assert saved and abs(saved - page.splitter.sizes()[1]) <= 1

    page.splitter.setSizes([total // 2, total - total // 2])   # what a fresh start would show
    page.splitter._memory_restored = False
    page.splitter.restore_divider()
    assert abs(page.splitter.sizes()[1] - saved) <= 1


def test_specific_rune_picker_is_named_plainly_and_skips_use_selected(env, qtbot):
    """Owner 2026-12-18 (A16): "Rune (use / select)" read like "Use selected rune" and listed it a second time."""
    page, _ctx, _profile_dir = env
    gc = page_mod.hc
    extra = (gc.GameAction('ps.rune', 'Use selected rune', '', args=('apply',)),
             gc.GameAction('ps.rune', 'Use Ignis rune', '', args=('use Ignis',)),
             gc.GameAction('ps.rune', 'Select Ignis rune', '', args=('select Ignis',)))
    dialog = page_mod.AddActionDialog(page, page.catalog(), 'RUN', extra_actions=extra)
    qtbot.addWidget(dialog)
    index = dialog.kind.findData('extra:rune')
    assert dialog.kind.itemText(index) == 'Use or select a specific rune'
    assert [a.args for a in dialog._extra_by_kind['extra:rune']] == [('use Ignis',), ('select Ignis',)]
