"""UI tests for the interactive Logitech G13 Controls Editor page."""
import json
import os
from pathlib import Path
import time

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
pytest.importorskip('lupa')

from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtWidgets import QMessageBox  # noqa: E402
from tests.conftest import dispose_qobject, register_for_disposal  # noqa: E402
from vanadiel_nexus import __version__  # noqa: E402
from vanadiel_nexus.core import controls_edit, framework_install, framework_read, lgs_profile  # noqa: E402
from vanadiel_nexus.ui import theme  # noqa: E402
from vanadiel_nexus.ui.context import AppContext  # noqa: E402
from vanadiel_nexus.ui.main_window import MainWindow  # noqa: E402
from vanadiel_nexus.ui.pages.g13 import G13Page, SHOW_MULTIBOX_CONTROLS  # noqa: E402

FIXTURE = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'rdm_slice1'


def _reader(profile_dir, expected=None):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


def _seed_res(windower: Path) -> None:
    res = windower / 'res'
    res.mkdir(parents=True, exist_ok=True)
    (res / 'spells.lua').write_text(
        '\n'.join([
            'return {',
            '    [4] = {id=4,en="Cure IV",cast_time=2.5,mp_cost=88,recast=8,levels={[3]=41,[5]=48,[7]=55,[20]=55},prefix="/magic",targets=63,type="WhiteMagic"},',
            '    [106] = {id=106,en="Phalanx",levels={[5]=33,[7]=77,[22]=68},prefix="/magic",targets=1,type="WhiteMagic"},',
            '    [112] = {id=112,en="Flash",cast_time=0.5,mp_cost=25,recast=45,levels={[3]=45,[7]=37,[22]=45},prefix="/magic",targets=32,type="WhiteMagic"},',
            '    [338] = {id=338,en="Utsusemi: Ichi",cast_time=4,mp_cost=0,recast=30,levels={[13]=12},prefix="/ninjutsu",targets=1,type="Ninjutsu"},',
            '    [840] = {id=840,en="Foil",cast_time=1,mp_cost=48,recast=45,levels={[22]=58},prefix="/magic",targets=1,type="WhiteMagic"},',
            '}',
        ]),
        encoding='utf-8',
    )
    (res / 'job_abilities.lua').write_text(
        '\n'.join([
            'return {',
            '    [35] = {id=35,en="Provoke",prefix="/jobability",targets=32,type="JobAbility"},',
            '    [358] = {id=358,en="Ignis",prefix="/jobability",targets=1,type="Rune"},',
            '}',
        ]),
        encoding='utf-8',
    )
    (res / 'weapon_skills.lua').write_text(
        '\n'.join([
            'return {',
            '    [42] = {id=42,en="Savage Blade",prefix="/weaponskill",skill=3,skillchain_a="Fragmentation",skillchain_b="Scission",skillchain_c="",targets=32},',
            '    [58] = {id=58,en="Dimidiation",prefix="/weaponskill",skill=4,skillchain_a="Light",skillchain_b="Fragmentation",skillchain_c="",targets=32},',
            '    [22] = {id=22,en="Energy Drain",prefix="/weaponskill",skill=2,skillchain_a="",skillchain_b="",skillchain_c="",targets=32},',
            '}',
        ]),
        encoding='utf-8',
    )
    (windower / 'addons' / 'checkparam').mkdir(parents=True, exist_ok=True)
    (windower / 'addons' / 'scoreboard').mkdir(parents=True, exist_ok=True)


@pytest.fixture
def g13_env(qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'question', lambda *_args: QMessageBox.No)
    data_dir = tmp_path / 'app_data'
    data_dir.mkdir()
    (data_dir / 'settings.json').write_text('{"setup_dismissed": true}', encoding='utf-8')
    monkeypatch.setenv('VN_DATA_DIR', str(data_dir))
    local_app = tmp_path / 'local_app'
    lgs_dir = local_app / 'Logitech' / 'Logitech Gaming Software' / 'profiles'
    lgs_dir.mkdir(parents=True)
    monkeypatch.setenv('LOCALAPPDATA', str(local_app))
    (lgs_dir / 'ffxi.xml').write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<profiles xmlns="http://www.logitech.com/Cassandra/2010.7/Profile">\n'
        '  <profile launchable="1" lock="0" gpasupported="0" name="FFXI" guid="{5D3DF9B6-625F-4211-9CED-7792BA187278}" gkeysdk="0">\n'
        '    <target path="C:\\\\USERS\\\\TEST\\\\WINDOWER.EXE"/>\n'
        '    <macros/>\n'
        '  </profile>\n'
        '</profiles>\n',
        encoding='utf-8',
    )

    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    _seed_res(windower)
    roaming = tmp_path / 'roaming'
    roaming.mkdir()

    framework_install.install(
        str(windower), str(data_dir),
        profile_id='rdm_test', character='Testchar', server=28,
        source_dir=str(FIXTURE), appdata=str(roaming), read_profile=_reader,
    )
    profile_dir = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'rdm_test'
    controls_edit.enable_controls_file(str(windower), str(data_dir), str(profile_dir), reader=_reader)

    ctx = AppContext(__version__)
    ctx.set_windower_dir(str(windower))
    page = G13Page(ctx, reader=_reader, poll_interval_ms=60000, lgs_profiles_dir=str(lgs_dir))
    qtbot.addWidget(page)
    page.resize(1200, 760)
    page.show()
    yield page, ctx, profile_dir, windower
    dispose_qobject(ctx)


def _top_titles(tree):
    return [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())]


def _find_leaf(tree, title):
    for i in range(tree.topLevelItemCount()):
        cat = tree.topLevelItem(i)
        for j in range(cat.childCount()):
            sub = cat.child(j)
            for k in range(sub.childCount()):
                leaf = sub.child(k)
                if leaf.text(0) == title:
                    return leaf
    return None


def test_staggered_g13_geometry_collapsed_tree_and_no_undeclared_addons(g13_env):
    page, _ctx, _profile_dir, windower = g13_env

    # Official Logitech G13 staggered geometry across 7 columns
    assert len(page.key_buttons) == 22
    assert [(page.key_buttons[k].row_index, page.key_buttons[k].col_index) for k in range(1, 8)] == [
        (0, c) for c in range(7)
    ]
    assert [(page.key_buttons[k].row_index, page.key_buttons[k].col_index) for k in range(8, 15)] == [
        (1, c) for c in range(7)
    ]
    assert [(page.key_buttons[k].row_index, page.key_buttons[k].col_index) for k in range(15, 20)] == [
        (2, c) for c in range(1, 6)
    ]
    assert [(page.key_buttons[k].row_index, page.key_buttons[k].col_index) for k in range(20, 23)] == [
        (3, c) for c in range(2, 5)
    ]

    # Bundled 1.0.12 manifest declares all 27 ops (including Load BLU Set & Warp to Home Point), collapsed by default
    assert page.action_tree.topLevelItemCount() >= 5
    assert 'Addons' in _top_titles(page.action_tree)
    assert page.installed_only_check.isVisibleTo(page) is True
    assert _find_leaf(page.action_tree, 'Check Gear Stats') is not None
    assert _find_leaf(page.action_tree, 'Load BLU Set') is not None
    assert _find_leaf(page.action_tree, 'Warp to Home Point') is not None
    for i in range(page.action_tree.topLevelItemCount()):
        cat = page.action_tree.topLevelItem(i)
        assert not cat.isExpanded()
        for j in range(cat.childCount()):
            assert not cat.child(j).isExpanded()

    # 1.0.11 manifest omits picked ops while keeping the 25 ops
    manifest_path = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerSystem' / 'manifest.lua'
    manifest_path.write_text(
        "return {\n"
        "    schema = 1, kind = 'framework_manifest',\n"
        "    framework_version = '1.0.11', reads_schema = {1},\n"
        "    addon_operations = {'checkparam.self'},\n"
        "    files = { ['core/bootstrap.lua'] = '" + ('0' * 64) + "' },\n"
        "}\n",
        encoding='utf-8',
    )
    page.refresh()
    assert _find_leaf(page.action_tree, 'Check Gear Stats') is not None
    assert _find_leaf(page.action_tree, 'Load BLU Set') is None
    assert _find_leaf(page.action_tree, 'Warp to Home Point') is None

    # Pre-1.0.11 manifest hides Addons entirely and searching undeclared ops returns nothing
    manifest_path.write_text(
        "return {\n"
        "    schema = 1, kind = 'framework_manifest',\n"
        "    framework_version = '1.0.10', reads_schema = {1},\n"
        "    files = { ['core/bootstrap.lua'] = '" + ('0' * 64) + "' },\n"
        "}\n",
        encoding='utf-8',
    )
    page.refresh()
    assert 'Addons' not in _top_titles(page.action_tree)
    assert page.installed_only_check.isVisibleTo(page) is False

    page.search_input.setText('checkparam')
    assert _top_titles(page.action_tree) == ['No eligible actions match your search.']
    assert _find_leaf(page.action_tree, 'Check Gear Stats') is None

    # Search for a valid spell auto-expands matches; clearing restores 100% collapsed
    page.search_input.setText('phalanx')
    assert _top_titles(page.action_tree) == ['Spells']
    assert page.action_tree.topLevelItem(0).isExpanded()
    assert page.action_tree.topLevelItem(0).child(0).isExpanded()

    page.search_input.clear()
    for i in range(page.action_tree.topLevelItemCount()):
        assert not page.action_tree.topLevelItem(i).isExpanded()


def test_job_filtering_and_shared_scope(g13_env):
    page, _ctx, _profile_dir, _windower = g13_env

    # S48: Default 'all' scope on RUN/WAR shows RUN main actions AND WAR subjob actions grouped under Subjob (/WAR)
    page.main_job_combo.setCurrentText('RUN')
    page.sub_job_combo.setCurrentIndex(page.sub_job_combo.findData('WAR'))
    assert page._scope() == 'all'
    assert _find_leaf(page.action_tree, 'Phalanx') is not None
    provoke = _find_leaf(page.action_tree, 'Provoke')
    assert provoke is not None
    assert provoke.parent().parent().text(0) == 'Subjob (/WAR)'
    assert _find_leaf(page.action_tree, 'Utsusemi: Ichi') is None
    assert page.scope_hint.isVisibleTo(page) is True
    assert 'RUN/WAR' in page.scope_hint_label.text()
    assert 'Subjob (/WAR)' in page.scope_hint_label.text()

    # Switch to RUN/WAR ('sub') scope: Provoke appears alongside Phalanx
    page.scope_combo.setCurrentIndex(page.scope_combo.findData('sub'))
    assert _find_leaf(page.action_tree, 'Provoke') is not None
    assert _find_leaf(page.action_tree, 'Phalanx') is not None
    assert _find_leaf(page.action_tree, 'Utsusemi: Ichi') is None
    assert page.scope_hint.isVisibleTo(page) is False

    # Switch subjob to NIN under 'sub' scope: Utsusemi appears, Provoke disappears
    page.sub_job_combo.setCurrentIndex(page.sub_job_combo.findData('NIN'))
    assert page._scope() == 'sub'
    assert _find_leaf(page.action_tree, 'Utsusemi: Ichi') is not None
    assert _find_leaf(page.action_tree, 'Provoke') is None

    # Switch to Shared scope: job trees hidden, hint visible, tombstone button disabled
    page.scope_combo.setCurrentIndex(page.scope_combo.findData('shared'))
    assert set(_top_titles(page.action_tree)) == {
        'GearSwap Controls', 'Items', 'Party', 'Typed Text (Logitech G13)', 'Addons',
    }
    assert page.scope_hint.isVisibleTo(page) is True
    assert page.block_btn.isEnabled() is False


def test_manifest_declared_addons_plain_descriptions_and_save_refusal(g13_env, monkeypatch):
    page, ctx, profile_dir, windower = g13_env

    # Simulate a framework manifest declaring a 3-op subset of §11 ops
    manifest_path = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerSystem' / 'manifest.lua'
    manifest_path.write_text(
        "return {\n"
        "    schema = 1, kind = 'framework_manifest',\n"
        "    framework_version = '1.0.11', reads_schema = {1},\n"
        "    addon_operations = {'checkparam.self', 'scoreboard.report.party', 'treasury.lotall'},\n"
        "    files = { ['core/bootstrap.lua'] = '" + ('0' * 64) + "' },\n"
        "}\n",
        encoding='utf-8',
    )
    page.refresh()

    assert 'Addons' in _top_titles(page.action_tree)
    assert page.installed_only_check.isVisibleTo(page) is True
    assert _find_leaf(page.action_tree, 'Check Gear Stats') is not None
    assert _find_leaf(page.action_tree, 'Report DPS to Party (Scoreboard)') is not None
    assert _find_leaf(page.action_tree, 'Lot All') is not None
    # Undeclared operations stay hidden even if in §11
    assert _find_leaf(page.action_tree, 'Buy Temp Items') is None
    assert _find_leaf(page.action_tree, 'Pass All') is None

    # Clicking Check Gear Stats displays visible plain-language details; multibox controls stay hidden by default
    page.select_bank('M3')
    page.select_key(20)
    cp_leaf = _find_leaf(page.action_tree, 'Check Gear Stats')
    assert cp_leaf is not None
    assert cp_leaf.text(1) == 'Needs CheckParam'
    prompts = []
    monkeypatch.setattr(QMessageBox, 'question',
                        lambda _parent, _title, message, *_args: prompts.append(message) or QMessageBox.No)
    page._on_tree_item_clicked(cp_leaf, 0)
    assert not ctx.addon_chars.enabled('windower.checkparam', 'Testchar', False)
    monkeypatch.setattr(QMessageBox, 'question',
                        lambda _parent, _title, message, *_args: prompts.append(message) or QMessageBox.Yes)
    page._on_tree_item_clicked(cp_leaf, 0)
    assert prompts == ['Load CheckParam on Testchar too?'] * 2
    assert ctx.addon_chars.enabled('windower.checkparam', 'Testchar', False)
    assert page.multibox_combo.isVisibleTo(page) is False
    assert page.multibox_hint.isVisibleTo(page) is False
    assert page.target_combo.isEnabled() is False
    assert page.key_buttons[20].action_label.text() == 'Check Gear Stats'
    assert 'accuracy, attack, defense' in page.action_detail_desc.text().lower()

    page.set_multibox_visible(True)
    assert page.multibox_combo.isEnabled() is False
    assert page.multibox_hint.isVisibleTo(page) is True
    assert page.multibox_hint.text() == 'Addon keys run on this character only.'
    page.set_multibox_visible(False)

    # Save & Apply succeeds cleanly on 1.0.11 when the manifest declares the op
    page.save_and_apply()
    assert page.warn_banner.isVisibleTo(page) is False
    assert "'checkparam.self'" in (profile_dir / 'Controls.lua').read_text(encoding='utf-8')

    # Removing addon_operations from manifest refuses saving any addon op without modifying Controls.lua
    manifest_path.write_text(
        "return {\n"
        "    schema = 1, kind = 'framework_manifest',\n"
        "    framework_version = '1.0.10', reads_schema = {1},\n"
        "    files = { ['core/bootstrap.lua'] = '" + ('0' * 64) + "' },\n"
        "}\n",
        encoding='utf-8',
    )
    before_bytes = (profile_dir / 'Controls.lua').read_bytes()
    page.select_key(21)
    page._stage_edit({'command': 'addon', 'args': ['checkparam.self'], 'label': 'Check Gear Stats'})
    page.save_and_apply()
    assert page.warn_banner.isVisibleTo(page) is True
    assert (profile_dir / 'Controls.lua').read_bytes() == before_bytes

    page.revert_staged()
    assert page.key_buttons[21].action_label.text() == '—'

    # Restore 1.0.11 subset manifest and search for scoreboard
    manifest_path.write_text(
        "return {\n"
        "    schema = 1, kind = 'framework_manifest',\n"
        "    framework_version = '1.0.11', reads_schema = {1},\n"
        "    addon_operations = {'checkparam.self', 'scoreboard.report.party', 'treasury.lotall'},\n"
        "    files = { ['core/bootstrap.lua'] = '" + ('0' * 64) + "' },\n"
        "}\n",
        encoding='utf-8',
    )
    page.refresh()
    page.search_input.setText('scoreboard')
    assert _top_titles(page.action_tree) == ['Addons']
    addons_top = page.action_tree.topLevelItem(0)
    assert addons_top.isExpanded() is True
    assert addons_top.childCount() == 1
    sb_node = addons_top.child(0)
    assert sb_node.text(0) == 'Scoreboard' and sb_node.isExpanded() is True
    assert sb_node.childCount() == 1
    assert sb_node.child(0).text(0) == 'Report DPS to Party (Scoreboard)'


def test_save_and_apply_writes_controls_lua_and_sends_apply_now(g13_env):
    page, ctx, profile_dir, _windower = g13_env

    # Seed fresh live state matching RDM/WHM so Save & Apply triggers Apply Now
    (profile_dir / '.live').mkdir(exist_ok=True)
    now = time.time()
    (profile_dir / '.live' / 'state.json').write_text(json.dumps({
        'schema': 1, 'kind': 'live_state', 'session_nonce': 'live-nonce-1',
        'profile_id': 'rdm_test', 'character': 'Testchar', 'server': 28,
        'main': 'RDM', 'sub': 'WHM', 'active_revision': 'ps-rev-1:' + '0' * 64,
        'controls': {'page': 'M1', 'labels': {}},
        'seq': 1, 'heartbeat_at': now, 'updated_at': now,
    }), encoding='utf-8')

    sent_packets = []
    ctx.bridge.sessions = lambda: [{'character': 'Testchar', 'server': 28}]
    ctx.bridge.send_to = lambda char, srv, msg: sent_packets.append((char, srv, msg)) or True

    page.main_job_combo.setCurrentText('RDM')
    page.sub_job_combo.setCurrentIndex(page.sub_job_combo.findData('WHM'))
    page.select_bank('M1')
    page.select_key(1)
    page.scope_combo.setCurrentIndex(page.scope_combo.findData('all'))

    cure_leaf = _find_leaf(page.action_tree, 'Cure IV')
    assert cure_leaf is not None
    page._on_tree_item_clicked(cure_leaf, 0)
    assert page.save_btn.isEnabled() is True

    page.save_and_apply()

    assert page.save_btn.isEnabled() is False
    saved_lua = (profile_dir / 'Controls.lua').read_text(encoding='utf-8')
    assert "'Cure IV'" in saved_lua and "'<stpc>'" in saved_lua
    assert len(sent_packets) == 1
    char, srv, msg = sent_packets[0]
    assert char == 'Testchar' and srv == 28 and msg.startswith(f'GS|ps apply live-nonce-1 {page._request_counter} 3 ps-rev-1:')
    assert page._request_counter > 1_000_000_000   # shared, clock-based number (review fix)


def test_layout_no_overlap_at_900x600_and_1280x800_and_elided_keycaps(qtbot, tmp_path, monkeypatch):
    data_dir = tmp_path / 'app_data'
    data_dir.mkdir()
    (data_dir / 'settings.json').write_text('{"setup_dismissed": true}', encoding='utf-8')
    monkeypatch.setenv('VN_DATA_DIR', str(data_dir))
    local_app = tmp_path / 'local_app'
    (local_app / 'Logitech' / 'Logitech Gaming Software' / 'profiles').mkdir(parents=True)
    monkeypatch.setenv('LOCALAPPDATA', str(local_app))

    windower = tmp_path / 'Windower4'
    gs_data = windower / 'addons' / 'GearSwap' / 'data'
    gs_data.mkdir(parents=True)
    _seed_res(windower)
    live_path = gs_data / 'Nova-controls-live.json'

    def _write_live_snapshot() -> None:
        live_path.write_text(json.dumps({
            'updated_at': time.time(),
            'character': 'Someonesmall',
            'job': 'SCH',
            'layer': 'M1',
            'modes': ['Offense: Normal'],
            'keys': {
                'M1': ['skillchain', 'duration', 'Klimaform'] + ['—'] * 14 + ['Sublimation', 'Enlightenment', 'Light Arts', 'Dark Arts', '—'],
            },
        }), encoding='utf-8')

    _write_live_snapshot()

    ctx = register_for_disposal(AppContext(__version__))
    ctx.set_windower_dir(str(windower))
    theme.apply(qtbot._get_app() if hasattr(qtbot, '_get_app') else __import__('PySide6.QtWidgets').QtWidgets.QApplication.instance(), 1.0)
    win = MainWindow(ctx)
    qtbot.addWidget(win)
    page = next(p for p in win.pages if p.key == 'g13')

    for width, height in ((900, 600), (1280, 800)):
        _write_live_snapshot()
        page.refresh()
        win.resize(width, height)
        win.show()
        win.show_page('g13')
        qtbot.wait(50)
        page.select_key(19)
        qtbot.wait(30)

        # Right pane: Action details is strictly inside the scroll body below the bigger Assign Action tree
        assert page.action_detail_box.parentWidget() is page._inspector_body
        search_bot_in_body = page.search_input.mapTo(page._inspector_body, QPoint(0, 0)).y() + page.search_input.height()
        tree_top_in_body = page.action_tree.mapTo(page._inspector_body, QPoint(0, 0)).y()
        tree_bot_in_body = tree_top_in_body + page.action_tree.height()
        detail_top_in_body = page.action_detail_box.mapTo(page._inspector_body, QPoint(0, 0)).y()
        assert tree_top_in_body >= search_bot_in_body
        assert detail_top_in_body >= tree_bot_in_body

        # Left pane: Picked-key details card sits below the thumb strip and hosts quick edit + Disable button
        board_body = page.board_scroll.widget()
        thumb_bot = page.thumb_strip.mapTo(board_body, QPoint(0, 0)).y() + page.thumb_strip.height()
        card_top = page.key_details_card.mapTo(board_body, QPoint(0, 0)).y()
        assert card_top >= thumb_bot
        assert page.block_btn.isVisibleTo(page) is True

        # Keycap labels keep font >= 12px and show full label in Action details
        assert page.key_buttons[19].action_label.text() == 'Enlightenment'
        assert page.action_detail_title.text() == 'Enlightenment'
        assert page.key_buttons[18].action_label.font().pixelSize() >= 12
        assert page.key_buttons[18].origin_label.font().pixelSize() >= 12


def test_multibox_single_switch_preserves_existing_and_findall_lgs_save(g13_env):
    page, _ctx, profile_dir, _windower = g13_env
    # Decision CLAUDE-20261122-03: Character target hidden by default
    assert SHOW_MULTIBOX_CONTROLS is False
    assert page.multibox_label.isVisibleTo(page) is False
    assert page.multibox_combo.isVisibleTo(page) is False
    assert page.multibox_hint.isVisibleTo(page) is False
    assert _find_leaf(page.action_tree, 'Alts Follow Testchar') is None
    assert 'Party' in _top_titles(page.action_tree)
    assert 'Party & Multibox' not in _top_titles(page.action_tree)

    # Toggling the switch on exposes multibox controls; toggling back off hides them
    page.set_multibox_visible(True)
    assert page.multibox_label.isVisibleTo(page) is True
    assert page.multibox_combo.isVisibleTo(page) is True
    assert _find_leaf(page.action_tree, 'Alts Follow Testchar') is not None
    page.set_multibox_visible(False)
    assert page.multibox_combo.isVisibleTo(page) is False

    # Existing Controls.lua key with target_character displays read-only with a note and is preserved on metadata edit
    (profile_dir / 'Controls.lua').write_text(
        "return {\n"
        "    kind = 'controls', schema = 1,\n"
        "    shared = {},\n"
        "    jobs = {\n"
        "        RDM = {\n"
        "            all = { M1 = { [5] = { command = 'ma', args = {'Cure IV', '<stpc>'}, target_character = 'Altname', label = 'Alt Cure' } } },\n"
        "        },\n"
        "    },\n"
        "}\n",
        encoding='utf-8',
    )
    page.refresh()
    page.main_job_combo.setCurrentText('RDM')
    page.select_bank('M1')
    page.select_key(5)
    assert page.multibox_label.isVisibleTo(page) is True
    assert page.multibox_combo.isVisibleTo(page) is True
    assert page.multibox_combo.isEnabled() is False
    assert page.multibox_combo.currentText() == 'Altname'
    assert page.multibox_hint.isVisibleTo(page) is True
    assert 'read-only' in page.multibox_hint.text().lower() and 'Altname' in page.multibox_hint.text()

    page.label_input.setText('Heal Alt')
    page._apply_metadata_to_key()
    page.save_and_apply()
    saved_after_meta = (profile_dir / 'Controls.lua').read_text(encoding='utf-8')
    assert "label = 'Heal Alt'" in saved_after_meta
    assert "target_character = 'Altname'" in saved_after_meta

    # Brand-new keys save without target_character
    page.select_key(6)
    cure_leaf = _find_leaf(page.action_tree, 'Cure IV')
    assert cure_leaf is not None
    page._on_tree_item_clicked(cure_leaf, 0)
    assert page.multibox_combo.isVisibleTo(page) is False
    page.save_and_apply()
    cmap = controls_edit.controls_from_response(_reader(str(profile_dir))['response'])
    assert 'target_character' not in cmap['jobs']['RDM']['all']['M1'][6]

    # Assigning FindAll saves to LGS profile XML cleanly without touching Controls.lua
    before_controls = (profile_dir / 'Controls.lua').read_bytes()
    page.select_bank('M2')
    page.select_key(15)
    findall_leaf = _find_leaf(page.action_tree, 'FindAll — Type "//findall "')
    assert findall_leaf is not None
    page._on_tree_item_clicked(findall_leaf, 0)
    assert page.lgs_profile_combo.isVisibleTo(page) is True
    assert page.save_btn.isEnabled() is True

    page.save_and_apply()
    assert (profile_dir / 'Controls.lua').read_bytes() == before_controls
    lgs_path = page._active_lgs_profile.path
    assigned = lgs_profile.read_typed_text_assignments(lgs_path)
    assert assigned[('M2', 15)]['text'] == '//findall '
    assert page.key_buttons[15].action_label.text() == 'FindAll…'


def test_picked_addon_ops_live_reread_and_not_found_marker(g13_env):
    page, _ctx, profile_dir, windower = g13_env

    # Seed AzureSets XML 1.1 and Homepoints map.lua against the bundled 1.0.12 manifest
    az_data = windower / 'addons' / 'azuresets' / 'data'
    az_data.mkdir(parents=True)
    az_xml = az_data / 'settings.xml'
    az_xml.write_text(
        '<?xml version="1.1" ?>\n'
        '<settings><global><spellsets><melee><slot01>cocoon</slot01></melee><aoe><slot01>subduction</slot01></aoe></spellsets></global></settings>\n',
        encoding='utf-8',
    )
    hp_dir = windower / 'addons' / 'Homepoints'
    hp_dir.mkdir(parents=True)
    (hp_dir / 'map.lua').write_text(
        'return { ["Port Jeuno #1"] = {Option=2,Index=37}, ["Southern San d\\\'Oria \\[S\\] 1"] = {Option=2,Index=68} }\n',
        encoding='utf-8',
    )
    page.refresh()

    page.select_bank('M1')
    page.select_key(16)
    melee_leaf = _find_leaf(page.action_tree, 'Load BLU Set: melee')
    assert melee_leaf is not None
    page._on_tree_item_clicked(melee_leaf, 0)
    assert page.picked_value_combo.isVisibleTo(page) is True
    assert [page.picked_value_combo.itemText(i) for i in range(page.picked_value_combo.count())] == ['aoe', 'melee']

    # Delete 'melee' from XML on disk, then re-select key 16 -> live re-read flags 'Not found'
    az_xml.write_text(
        '<?xml version="1.1" ?>\n'
        '<settings><global><spellsets><farming><slot01>cocoon</slot01></farming></spellsets></global></settings>\n',
        encoding='utf-8',
    )
    page.select_key(16)
    assert page.key_buttons[16].origin_label.text() == 'Not found'
    assert 'not found' in page.warn_label.text().lower()
    assert page.picked_value_combo.itemText(0) == 'melee (not found)'
    assert page.picked_value_combo.itemText(1) == 'farming'

    # Pick live 'farming' set and Homepoints '[S]' destination, then save through bundled 1.0.12 reader
    page.picked_value_combo.setCurrentIndex(1)
    page.select_key(17)
    hp_leaf = _find_leaf(page.action_tree, "Warp to Home Point: Southern San d'Oria [S] 1")
    assert hp_leaf is not None
    page._on_tree_item_clicked(hp_leaf, 0)
    page.save_and_apply()
    assert page.warn_banner.isVisibleTo(page) is False
    saved_lua = (profile_dir / 'Controls.lua').read_text(encoding='utf-8')
    assert "'azuresets.load', 'farming'" in saved_lua
    assert "'homepoint.warp', 'Southern San d\\'Oria [S] 1'" in saved_lua


def test_setup_g13_keys_button_writes_script_after_confirmation(g13_env, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    page, _ctx, _profile_dir, windower = g13_env
    (windower / 'scripts').mkdir(exist_ok=True)
    (windower / 'scripts' / 'init.txt').write_text('lua load gearswap\n', encoding='utf-8')
    asked, told = [], []
    monkeypatch.setattr(QMessageBox, 'question', lambda _p, title, text, *a: asked.append(text) or QMessageBox.No)
    page.setup_keys_btn.click()
    assert asked and not (windower / 'scripts' / 'nexus-g13.txt').exists()
    monkeypatch.setattr(QMessageBox, 'question', lambda *a: QMessageBox.Yes)
    monkeypatch.setattr(QMessageBox, 'information', lambda _p, title, text: told.append(text))
    page.setup_keys_btn.click()
    assert (windower / 'scripts' / 'nexus-g13.txt').exists()
    assert 'exec nexus-g13.txt' in (windower / 'scripts' / 'init.txt').read_text(encoding='utf-8')
    assert told and '//exec nexus-g13.txt' in told[-1]
    page.setup_keys_btn.click()
    assert 'already set up' in told[-1]


@pytest.mark.parametrize('scale', [1.0, 1.3])
def test_bank_pills_are_not_clipped_at_any_text_size(g13_env, qtbot, scale):
    """LC-45: the M1/M2/M3 pills used to lose their bottom edge because the row sized them by sizeHint."""
    from PySide6.QtWidgets import QApplication
    page, *_ = g13_env
    app = QApplication.instance()
    theme.apply(app, scale)
    try:
        page.resize(1201, 760)
        qtbot.wait(20)
        page.resize(1200, 760)
        qtbot.wait(20)
        for bank, btn in page.bank_buttons.items():
            row = btn.parentWidget()
            assert btn.geometry().bottom() < row.height(), (bank, btn.geometry(), row.height())
            # One unwrapped line must still be as tall as the pill (offscreen fonts often wrap the row).
            assert row.heightForWidth(10000) >= btn.height(), (bank, row.heightForWidth(10000), btn.height())
            text_h = btn.fontMetrics().height()
            assert btn.height() >= text_h + 6, (bank, btn.height(), text_h)
    finally:
        theme.apply(app, 1.0)


def test_bank_pill_labels_come_from_one_place(g13_env):
    page, *_ = g13_env
    assert [page.bank_buttons[b].text() for b in ('M1', 'M2', 'M3')] == [
        page._bank_label(b) for b in ('M1', 'M2', 'M3')
    ]


def test_setup_g13_keys_button_sits_in_the_top_toolbar(g13_env):
    page, *_ = g13_env
    assert page.setup_keys_btn.parentWidget() is page.top_row
    assert page.setup_keys_btn.isVisible()


# --- LC-46: page names and the Controls on/off switch ----------------------------------------------------------------

def _seed_live(profile_dir, controls):
    (profile_dir / '.live').mkdir(exist_ok=True)
    now = time.time()
    state = {
        'schema': 1, 'kind': 'live_state', 'session_nonce': 'live-nonce-1',
        'profile_id': 'rdm_test', 'character': 'Testchar', 'server': 28,
        'main': 'RDM', 'sub': 'WHM', 'active_revision': 'ps-rev-1:' + '0' * 64,
        'seq': 1, 'heartbeat_at': now, 'updated_at': now,
    }
    if controls:
        state['controls'] = {'page': 'M1', 'labels': {}}
    (profile_dir / '.live' / 'state.json').write_text(json.dumps(state), encoding='utf-8')


def test_rename_page_stages_then_saves_page_names(g13_env, monkeypatch):
    from vanadiel_nexus.ui.pages import g13 as g13_mod
    page, _ctx, profile_dir, _windower = g13_env
    page.main_job_combo.setCurrentText('RDM')
    page.select_bank('M2')
    assert page._page_names_ok is True
    assert page.rename_page_btn.isEnabled()
    # No names saved yet: the pills show the page ID alone, exactly like the game.
    assert page.bank_buttons['M2'].text() == 'M2'

    picks = iter([
        controls_edit.PageNameEdit('shared', '', 'M2', 'Travel'),
        controls_edit.PageNameEdit('all', 'RDM', 'M2', 'Routes'),
    ])

    class FakeDialog:
        def __init__(self, *args, **kwargs):
            self.result_edit = next(picks)

        def exec(self):
            return g13_mod.QDialog.Accepted

    monkeypatch.setattr(g13_mod, 'PageNameDialog', FakeDialog)
    page._rename_page()
    page._rename_page()
    assert page.bank_buttons['M2'].text() == 'M2 · Routes'
    assert page.save_btn.isEnabled()
    assert '2 changes staged' in page.footer_status.text()

    page.save_and_apply()
    assert not page._staged_page_names
    text = (profile_dir / 'Controls.lua').read_text(encoding='utf-8')
    assert '"Travel"' in text and '"Routes"' in text
    assert page.bank_buttons['M2'].text() == 'M2 · Routes'
    page.main_job_combo.setCurrentText('WAR')
    page._render_board()
    assert page.bank_buttons['M2'].text() == 'M2 · Travel'


def test_g13_notices_pet_pages_when_present(g13_env):
    page, _, profile_dir, _ = g13_env
    path = profile_dir / 'Controls.lua'
    original = path.read_bytes()
    assert page.pet_pages_notice.isHidden()
    path.write_bytes(b"return {kind='controls',schema=1,jobs={BST={pets={['Sample Pet']={}}}}}")
    page.refresh()
    assert not page.pet_pages_notice.isHidden()
    assert 'Pet pages configured for BST' in page.pet_pages_notice.text()
    path.write_bytes(original)
    page.refresh()
    assert page.pet_pages_notice.isHidden()


def test_rename_page_is_off_for_a_framework_without_page_names(g13_env, monkeypatch):
    page, *_ = g13_env
    monkeypatch.setattr(controls_edit, 'page_names_supported', lambda _w: False)
    page.refresh()
    assert page._page_names_ok is False
    assert not page.rename_page_btn.isEnabled()
    assert '1.2.3' in page.rename_page_btn.toolTip()
    assert page.bank_buttons['M1'].text() == 'M1 · Combat'   # old framework: the app's own default names


def test_page_name_dialog_validates_and_removes(g13_env, qtbot):
    from vanadiel_nexus.ui.pages.g13 import PageNameDialog
    page, *_ = g13_env
    dlg = PageNameDialog(page, 'M2', 'RDM', 'Travel', '')
    qtbot.addWidget(dlg)
    assert dlg.every_radio.isChecked() and dlg.name_input.text() == 'Travel'
    dlg.name_input.setText('a;b')
    dlg._save()
    assert dlg.result_edit is None and dlg.error.isVisibleTo(dlg)
    dlg.job_radio.setChecked(True)
    assert dlg.name_input.text() == '' and 'Travel' in dlg.hint.text()
    dlg.name_input.setText('Routes')
    dlg._save()
    assert dlg.result_edit == controls_edit.PageNameEdit('all', 'RDM', 'M2', 'Routes')
    dlg2 = PageNameDialog(page, 'M1', 'RDM', 'Combat', '')
    qtbot.addWidget(dlg2)
    dlg2._remove()
    assert dlg2.result_edit == controls_edit.PageNameEdit('shared', '', 'M1', None)


def test_controls_switch_sends_on_off_to_the_live_game(g13_env):
    page, ctx, profile_dir, _windower = g13_env
    assert page.controls_switch_btn.parentWidget() is page.top_row
    page._poll_live_state()
    assert not page.controls_switch_btn.isEnabled()          # not logged in

    sent = []
    ctx.bridge.sessions = lambda: [{'character': 'Testchar', 'server': 28}]
    ctx.bridge.send_to = lambda char, srv, msg: sent.append((char, srv, msg)) or True

    _seed_live(profile_dir, controls=False)
    page._poll_live_state()
    assert page.controls_switch_btn.isEnabled() and page.controls_switch_btn.text() == 'Turn Controls on'
    page.controls_switch_btn.click()
    assert sent[-1] == ('Testchar', 28, 'GS|ps controls on')
    assert page.controls_switch_btn.text() == 'Switching…'

    _seed_live(profile_dir, controls=True)
    page._poll_live_state()
    assert page.controls_switch_btn.text() == 'Turn Controls off'
    page.controls_switch_btn.click()
    assert sent[-1] == ('Testchar', 28, 'GS|ps controls off')


def test_controls_start_on_saves_to_settings_lua_and_job_overrides_can_be_cleared(g13_env):
    """LC-46 part 2: the saved switch writes shared.controls.enabled; a job's own value shows and can be cleared."""
    page, _ctx, profile_dir, _windower = g13_env
    page.main_job_combo.setCurrentText('RDM')
    assert page.startup_check.isVisibleTo(page) and not page.startup_check.isChecked()
    assert not page.job_startup_box.isVisibleTo(page)

    page.startup_check.click()
    response = _reader(str(profile_dir))['response']
    assert response['controls_enabled'] is True and response['jobs']['RDM']['controls_enabled'] is True
    assert page.startup_check.isChecked()
    assert b'controls = {enabled = true}' in (profile_dir / 'Settings.lua').read_bytes()

    # RDM keeps its own "off": the page says so, and one click hands RDM back to the every-job switch.
    settings = profile_dir / 'Settings.lua'
    text = settings.read_bytes().decode('utf-8')
    head, sep, tail = text.rpartition('jobs = {')
    settings.write_text(head + sep + 'RDM = {controls = {enabled = false}}, ' + tail, encoding='utf-8')
    page.refresh()
    assert page.startup_check.isChecked()
    assert page.job_startup_box.isVisibleTo(page)
    assert page.job_startup_label.text() == 'RDM has its own setting: starts off.'
    page.use_shared_startup_btn.click()
    response = _reader(str(profile_dir))['response']
    assert response['ok'], response['diagnostics']
    assert response['jobs']['RDM']['controls_enabled'] is True
    assert not page.job_startup_box.isVisibleTo(page)


def test_controls_start_on_is_hidden_for_a_framework_that_does_not_read_it(g13_env, monkeypatch):
    page, *_ = g13_env
    monkeypatch.setattr(controls_edit, 'page_names_supported', lambda _w: False)
    page.refresh()
    assert not page.startup_check.isVisibleTo(page)


def test_p23_g13_overlay_settings_and_live_preview_live_on_g13_controls(g13_env):
    """P23: G13 overlay settings (including size) and live unclipped preview live on G13 Controls."""
    page, ctx, _profile_dir, _windower = g13_env

    # Tabbed right pane: Assign Action default, In-Game Overlay second; status pill jumps to overlay tab
    assert [page.right_tabs.tabText(i) for i in range(page.right_tabs.count())] == ['Assign Action', 'In-Game Overlay']
    assert page.right_tabs.currentIndex() == 0
    assert page.overlay_status_pill.text() == 'Overlay Off'

    page.overlay_status_pill.click()
    assert page.right_tabs.currentIndex() == 1
    assert page.right_stack.currentWidget() is page.overlay_scroll

    # Show overlay toggle saves to settings and updates status pill
    page.overlay_enabled_cb.setChecked(True)
    assert ctx.settings.get('g13_overlay') is True
    assert page.overlay_status_pill.text() == 'Overlay ON'

    # Size, style, theme, font, stripes, recasts, and see-through all save and update live preview
    from vanadiel_nexus.core import overlay_sizes
    assert page.overlay_size_slider.minimum() == 60
    assert page.overlay_size_slider.maximum() == 350
    page.overlay_size_slider.setValue(125)
    assert ctx.settings.get('overlay_size_g13') == 125
    assert ctx.settings.get('g13_overlay_size') is None
    assert page.overlay_size_readout.text() == '125%'
    assert page.overlay_preview.size_pct == overlay_sizes.drawn(ctx.settings, 'g13')
    assert '125%' in page.overlay_stage.meta_pill.text()

    page.overlay_look_combo.setCurrentIndex(page.overlay_look_combo.findData('flat'))
    assert ctx.settings.get('g13_overlay_look') == 'flat'
    assert page.overlay_preview.g13_look == 'flat'

    page.overlay_theme_combo.setCurrentIndex(page.overlay_theme_combo.findData('crimson'))
    assert ctx.settings.get('g13_overlay_theme') == 'crimson'
    assert page.overlay_preview.look['id'] == 'crimson'
    assert 'Crimson' in page.overlay_stage.meta_pill.text()

    page.overlay_font_combo.setCurrentIndex(page.overlay_font_combo.findData('Consolas'))
    assert ctx.settings.get('g13_overlay_font') == 'Consolas'
    assert page.overlay_preview.font_family == 'Consolas'

    page.overlay_stripes_cb.setChecked(False)
    assert ctx.settings.get('g13_overlay_stripes') is False
    assert page.overlay_preview.stripes is False

    page.overlay_recasts_cb.setChecked(False)
    assert ctx.settings.get('g13_overlay_recasts') is False
    assert page.overlay_preview.show_recasts is False

    page.overlay_see_through_slider.setValue(25)
    assert ctx.settings.get('g13_overlay_see_through') == 25
    assert page.overlay_preview.see_through == 25

    # Action-type color stripes classify assigned keys and sync to the live overlay preview
    page.show_key_editor_tab()
    page.main_job_combo.setCurrentText('RDM')
    page.select_bank('M1')
    page.select_key(1)
    cure_leaf = _find_leaf(page.action_tree, 'Cure IV')
    assert cure_leaf is not None
    page._on_tree_item_clicked(cure_leaf, 0)
    assert page.key_buttons[1]._action_kind == 'spell'
    assert page.overlay_preview.key_entries[1] == ('Cure IV', 'spell')
    assert 'M1' in page.overlay_preview.bank_title
    assert 'RDM' in page.overlay_preview.character_title


def test_s49_action_marker_box_switch_and_seven_action_categories(g13_env):
    """S49: Action colour marker (top/left), Show box behind G13 overlay, and 7-category palette."""
    from vanadiel_nexus.ui.pages.g13 import _ACTION_TYPE_COLORS, _action_kind

    page, ctx, _profile_dir, _windower = g13_env
    page.show_overlay_tab()

    # Defaults: Top stripe, Show box ON, marker combo enabled while stripes ON
    assert page.overlay_marker_combo.currentData() == 'top'
    assert page.overlay_marker_combo.isEnabled() is True
    assert page.overlay_box_cb.isChecked() is True
    assert page.overlay_preview.marker == 'top'
    assert page.overlay_preview.show_box is True

    # Switching Action colour marker to Left stripe saves g13_overlay_marker and updates preview
    page.overlay_marker_combo.setCurrentIndex(page.overlay_marker_combo.findData('left'))
    assert ctx.settings.get('g13_overlay_marker') == 'left'
    assert page.overlay_preview.marker == 'left'

    # Turning off Color keys by action type disables marker selector without losing saved choice
    page.overlay_stripes_cb.setChecked(False)
    assert page.overlay_marker_combo.isEnabled() is False
    page.overlay_stripes_cb.setChecked(True)
    assert page.overlay_marker_combo.isEnabled() is True
    assert ctx.settings.get('g13_overlay_marker') == 'left'

    # Turning off Show box behind G13 overlay saves g13_overlay_box=False, updates preview,
    # and greys out See-through with the S65 hint while keeping the saved value.
    page.overlay_see_through_slider.setValue(35)
    assert page.overlay_see_through_slider.isEnabled() is True
    assert page.overlay_see_through_slider.toolTip() == ''
    page.overlay_box_cb.setChecked(False)
    assert ctx.settings.get('g13_overlay_box') is False
    assert page.overlay_preview.show_box is False
    assert page.overlay_see_through_slider.isEnabled() is False
    assert page.overlay_see_through_slider.toolTip() == 'See-through fades the box. Turn Box on to use it.'
    assert page.overlay_see_through_row.toolTip() == 'See-through fades the box. Turn Box on to use it.'
    assert ctx.settings.get('g13_overlay_see_through') == 35

    # Re-syncing from settings restores saved values and keeps See-through disabled while Box is off
    page._sync_overlay_controls_from_settings()
    assert page.overlay_marker_combo.currentData() == 'left'
    assert page.overlay_box_cb.isChecked() is False
    assert page.overlay_see_through_slider.isEnabled() is False
    assert page.overlay_see_through_slider.value() == 35

    # Turning Box back on re-enables See-through and clears the hint
    page.overlay_box_cb.setChecked(True)
    assert page.overlay_see_through_slider.isEnabled() is True
    assert page.overlay_see_through_slider.toolTip() == ''
    assert ctx.settings.get('g13_overlay_see_through') == 35

    # 7 distinct action categories (nothing falls through to grey)
    samples = {
        'ws': {'command': 'ws', 'args': ['Savage Blade']},
        'spell': {'command': 'ma', 'args': ['Cure IV']},
        'ja': {'command': 'ja', 'args': ['Spirit Jump']},
        'pet': {'command': 'pet', 'args': ['Steady Wing']},
        'item': {'command': 'item', 'args': ['Panacea']},
        'addon': {'command': 'addon', 'args': ['checkparam.self']},
        'mode': {'command': 'ps.mode', 'args': ['Idle']},
    }
    for expected, entry in samples.items():
        assert _action_kind(entry) == expected
        assert expected in _ACTION_TYPE_COLORS
    assert len(set(_ACTION_TYPE_COLORS.values())) == 7


def test_s59_details_card_lines_turn_on_and_absent_when_unknown(g13_env):
    """S59 option 1: each detail line appears only when known, and Turn on uses ctx.addon_chars."""
    page, ctx, profile_dir, windower = g13_env

    hp_dir = windower / 'addons' / 'Homepoints'
    hp_dir.mkdir(parents=True, exist_ok=True)
    (hp_dir / 'map.lua').write_text('return { ["Port Jeuno #1"] = {Option=2,Index=37} }\n', encoding='utf-8')
    (profile_dir / 'Controls.lua').write_text(
        "return {\n"
        "    kind = 'controls', schema = 1,\n"
        "    shared = {\n"
        "        M3 = {\n"
        "            [1] = { command = 'addon', args = {'homepoint.warp', 'Port Jeuno #1'}, label = 'HP: Port Jeuno' },\n"
        "        },\n"
        "    },\n"
        "    jobs = {\n"
        "        RUN = {\n"
        "            all = {\n"
        "                M1 = {\n"
        "                    [1] = { command = 'ws', args = {'Dimidiation', '<t>'}, label = 'Dimidiation' },\n"
        "                    [2] = { command = 'ws', args = {'Energy Drain', '<t>'}, label = 'Energy Drain' },\n"
        "                    [3] = { command = 'ma', args = {'Foil', '<me>'}, label = 'Foil' },\n"
        "                    [4] = { command = 'ma', args = {'Phalanx', '<me>'}, label = 'Phalanx' },\n"
        "                    [5] = { command = 'ja', args = {'Ignis'}, label = 'Ignis' },\n"
        "                },\n"
        "            },\n"
        "        },\n"
        "    },\n"
        "}\n",
        encoding='utf-8',
    )
    page.refresh()
    page.main_job_combo.setCurrentText('RUN')
    page.sub_job_combo.setCurrentIndex(page.sub_job_combo.findData('WAR'))

    # 1. Weapon skill with skillchain properties -> Skillchain + Closes shown; Addon & Cost/Recast absent
    page.select_bank('M1')
    page.select_key(1)
    assert 'M1 · G1 — Dimidiation' in page.detail_key_title.text()
    assert page.detail_cmd_label.isVisibleTo(page) is True
    assert page.detail_cmd_label.text() == '/ws "Dimidiation" <t>'
    assert page.detail_sc_row.isVisibleTo(page) is True
    assert page.detail_sc_label.text() == 'Light / Fragmentation'
    assert page.detail_sc_closes_row.isVisibleTo(page) is True
    assert 'Fusion → Light' in page.detail_sc_closes_label.text()
    assert 'Light → Double Light' in page.detail_sc_closes_label.text()
    assert page.detail_addon_row.isVisibleTo(page) is False
    assert page.detail_cost_row.isVisibleTo(page) is False
    assert page.detail_also_on_row.isVisibleTo(page) is False

    # 2. Weapon skill without skillchain properties -> Skillchain & Closes absent
    page.select_key(2)
    assert page.detail_sc_row.isVisibleTo(page) is False
    assert page.detail_sc_closes_row.isVisibleTo(page) is False

    # 3. Spell with known cost/recast -> Cost/Recast shown; Skillchain & Addon absent
    page.select_key(3)
    assert page.detail_cost_row.isVisibleTo(page) is True
    assert page.detail_cost_label.text() == '48 MP · 1s cast · 45s recast'
    assert page.detail_sc_row.isVisibleTo(page) is False
    assert page.detail_addon_row.isVisibleTo(page) is False

    # 4. Spell without cost/recast in Windower res -> Cost/Recast absent (never guessed)
    page.select_key(4)
    assert page.detail_cost_row.isVisibleTo(page) is False

    # 5. Rune JA (mp_cost=1 is charge, not MP) -> Cost/Recast absent
    page.select_key(5)
    assert page.detail_cost_row.isVisibleTo(page) is False

    # 6. Addon key with addon off -> shows "Needs Homepoints · off on Testchar" + Turn on button
    page.select_bank('M3')
    page.select_key(1)
    assert page.detail_addon_row.isVisibleTo(page) is True
    assert page.detail_addon_label.text() == 'Needs Homepoints · off on Testchar'
    assert page.detail_addon_turn_on_btn.isVisibleTo(page) is True
    assert ctx.addon_chars.enabled('windower.homepoints', 'Testchar', False) is False

    # Clicking Turn on updates ctx.addon_chars and flips the card to "on for Testchar"
    page.detail_addon_turn_on_btn.click()
    assert ctx.addon_chars.enabled('windower.homepoints', 'Testchar', False) is True
    assert page.detail_addon_label.text() == 'Needs Homepoints · on for Testchar'
    assert page.detail_addon_turn_on_btn.isVisibleTo(page) is False

    # 7. Unassigned key -> all detail rows hidden
    page.select_key(22)
    assert page.detail_addon_row.isVisibleTo(page) is False
    assert page.detail_cost_row.isVisibleTo(page) is False
    assert page.detail_sc_row.isVisibleTo(page) is False
    assert page.detail_also_on_row.isVisibleTo(page) is False


def test_s59_also_on_shows_other_banks_and_hotkeys_and_jumps_on_click(g13_env):
    """S59 option 1: 'Also on' shows other M-banks' G-keys and same-job hotkeys, and clicking jumps."""
    page, _ctx, profile_dir, _windower = g13_env

    (profile_dir / 'Controls.lua').write_text(
        "return {\n"
        "    kind = 'controls', schema = 1,\n"
        "    shared = {},\n"
        "    jobs = {\n"
        "        RUN = {\n"
        "            all = {\n"
        "                M1 = {\n"
        "                    [1] = { command = 'ws', args = {'Dimidiation', '<t>'}, label = 'Dimidiation' },\n"
        "                    [2] = { command = 'ma', args = {'Foil', '<me>'}, label = 'Foil' },\n"
        "                },\n"
        "                M2 = {\n"
        "                    [5] = { command = 'ws', args = {'Dimidiation'}, label = 'Dimidiation' },\n"
        "                },\n"
        "            },\n"
        "        },\n"
        "    },\n"
        "}\n",
        encoding='utf-8',
    )
    (profile_dir / 'Hotkeys.lua').write_text(
        "return {\n"
        "    schema = 1, kind = 'hotkeys',\n"
        "    shared = {\n"
        "        ['^%f3'] = {command = 'ws', args = {'Dimidiation', '<t>'}},\n"
        "    },\n"
        "    jobs = {\n"
        "        BLM = {\n"
        "            ['^%f4'] = {command = 'ws', args = {'Dimidiation'}},\n"
        "        },\n"
        "    },\n"
        "}\n",
        encoding='utf-8',
    )
    page.refresh()
    page.main_job_combo.setCurrentText('RUN')
    page.select_bank('M1')
    page.select_key(1)

    assert page.detail_also_on_row.isVisibleTo(page) is True
    labels = [btn.text() for btn in page._also_on_buttons]
    assert labels == ['M2 G5', 'Ctrl+F3']

    # Foil is bound nowhere else -> Also on row is absent
    page.select_key(2)
    assert page.detail_also_on_row.isVisibleTo(page) is False

    # Back to M1 G1 -> clicking "M2 G5" jumps straight to bank M2 and key G5
    page.select_key(1)
    m2_btn = next(b for b in page._also_on_buttons if b.text() == 'M2 G5')
    m2_btn.click()
    assert page._bank == 'M2'
    assert page._selected_key == 5
    # From M2 G5, Also on now points back to M1 G1 and Ctrl+F3
    assert [btn.text() for btn in page._also_on_buttons] == ['M1 G1', 'Ctrl+F3']


def test_t5_also_on_keyboard_chip_jumps_to_exact_hotkey_and_highlights(g13_env, qtbot):
    """T5: clicking a keyboard 'Also on' chip opens Hotkeys, selects modifier + key, selects row, and flashes it."""
    from PySide6.QtWidgets import QStackedWidget, QVBoxLayout, QWidget
    from vanadiel_nexus.ui.pages.hotkeys import HotkeysPage

    page, ctx, profile_dir, _windower = g13_env
    (profile_dir / 'Controls.lua').write_text(
        "return {\n"
        "    kind = 'controls', schema = 1,\n"
        "    shared = {},\n"
        "    jobs = {\n"
        "        RUN = {\n"
        "            all = {\n"
        "                M1 = {\n"
        "                    [1] = { command = 'ws', args = {'Dimidiation', '<t>'}, label = 'Dimidiation' },\n"
        "                },\n"
        "            },\n"
        "        },\n"
        "    },\n"
        "}\n",
        encoding='utf-8',
    )
    (profile_dir / 'Hotkeys.lua').write_text(
        "return {\n"
        "    schema = 1, kind = 'hotkeys',\n"
        "    shared = {\n"
        "        ['@%0'] = {command = 'ws', args = {'Dimidiation', '<t>'}},\n"
        "    },\n"
        "    jobs = {},\n"
        "}\n",
        encoding='utf-8',
    )

    hotkeys_page = HotkeysPage(ctx)
    hotkeys_page.rescan = lambda: None  # keep offline test deterministic (no worker thread)

    class _HostWindow(QWidget):
        def __init__(self):
            super().__init__()
            self.pages = [page, hotkeys_page]
            self.stack = QStackedWidget(self)
            lay = QVBoxLayout(self)
            lay.addWidget(self.stack)
            self.stack.addWidget(page)
            self.stack.addWidget(hotkeys_page)
            self.shown_keys: list[str] = []

        def show_page(self, key: str) -> None:
            self.shown_keys.append(key)
            for p in self.pages:
                if p.key == key:
                    self.stack.setCurrentWidget(p)
                    p.on_shown()
                    return

    win = _HostWindow()
    qtbot.addWidget(win)
    win.resize(1100, 760)
    win.show()
    qtbot.wait(50)
    try:
        page.refresh()
        page.main_job_combo.setCurrentText('RUN')
        page.select_bank('M1')
        page.select_key(1)

        win0_btn = next(b for b in page._also_on_buttons if b.text() == 'Win+0')
        win0_btn.click()

        assert win.shown_keys[-1] == 'hotkeys'
        assert win.stack.currentWidget() is hotkeys_page
        assert hotkeys_page.layer() == frozenset({'win'})
        assert hotkeys_page.layer_buttons['win'].isChecked() is True
        assert hotkeys_page.layer_buttons['ctrl'].isChecked() is False
        assert hotkeys_page.keyboard.layer() == frozenset({'win'})
        assert hotkeys_page.keyboard._pressed_key == '0'
        assert hotkeys_page.focus_key == '@%0'

        target_row = next((r for r in hotkeys_page._rows if '@%0' in r.chords), None)
        assert target_row is not None
        assert target_row._highlight_state == 'flash'
        assert 'border: 2px solid' in target_row.styleSheet()

        # Background scan completing mid-flash rebuilds rows but preserves the highlight and key focus
        hotkeys_page._scan_done([])
        rebuilt_row = next((r for r in hotkeys_page._rows if '@%0' in r.chords), None)
        assert rebuilt_row is not None and rebuilt_row._highlight_state == 'flash'
        assert hotkeys_page.keyboard._pressed_key == '0'

        # Flash -> soft -> cleared cleanly
        hotkeys_page._advance_highlight()
        assert rebuilt_row._highlight_state == 'soft'
        hotkeys_page._advance_highlight()
        assert rebuilt_row._highlight_state == ''
        assert rebuilt_row.styleSheet() == ''
        assert hotkeys_page.keyboard._pressed_key is None
        qtbot.wait(50)
    finally:
        win.stack.removeWidget(page)
        page.setParent(None)


def test_s59_quick_edit_scope_pills_copy_paste_swap_clear_and_disable(g13_env, qtbot):
    """S59 option 1: inline Quick Edit (label, target, scope pills, Copy/Paste, Swap, Clear, Disable)."""
    from vanadiel_nexus.ui.pages.g13 import SwapKeyDialog

    page, _ctx, profile_dir, _windower = g13_env
    (profile_dir / 'Controls.lua').write_text(
        "return {\n"
        "    kind = 'controls', schema = 1,\n"
        "    shared = {\n"
        "        M1 = { [10] = { command = 'ps.cycle', args = {'idle'}, label = 'Idle' } },\n"
        "    },\n"
        "    jobs = {\n"
        "        RUN = {\n"
        "            all = {\n"
        "                M1 = {\n"
        "                    [1] = { command = 'ws', args = {'Dimidiation', '<t>'}, label = 'Dimidiation' },\n"
        "                    [2] = { command = 'ma', args = {'Foil', '<me>'}, label = 'Foil' },\n"
        "                },\n"
        "            },\n"
        "        },\n"
        "    },\n"
        "}\n",
        encoding='utf-8',
    )
    page.refresh()
    page.main_job_combo.setCurrentText('RUN')
    page.sub_job_combo.setCurrentIndex(page.sub_job_combo.findData('WAR'))
    page.select_bank('M1')
    page.select_key(1)

    # Scope pills reflect RUN and RUN/WAR and stay synced with scope_combo
    assert page.scope_pills['shared'].text() == 'Shared'
    assert page.scope_pills['all'].text() == 'RUN'
    assert page.scope_pills['sub'].text() == 'RUN/WAR'
    assert page.scope_pills['all'].isChecked() is True

    page.scope_pills['sub'].click()
    assert page._scope() == 'sub'
    assert page.scope_pills['sub'].isChecked() is True
    page.scope_pills['all'].click()
    assert page._scope() == 'all'

    # Quick Edit label & target + Update key
    page.label_input.setText('Dimid')
    page.target_combo.setCurrentIndex(page.target_combo.findData('<bt>'))
    page.update_meta_btn.click()
    assert page.key_buttons[1].action_label.text() == 'Dimid'
    assert page.detail_cmd_label.text() == '/ws "Dimidiation" <bt>'

    # Copy M1 G1 and Paste onto M1 G3
    assert page.paste_key_btn.isVisibleTo(page) is False
    page.copy_key_btn.click()
    assert page.paste_key_btn.isVisibleTo(page) is True
    page.select_key(3)
    page.paste_key_btn.click()
    assert page.key_buttons[3].action_label.text() == 'Dimid'

    # Swap M1 G1 (Dimid) and M1 G2 (Foil)
    page.select_key(1)
    assert page.swap_selected_with('M1', 2) is True
    assert page.key_buttons[1].action_label.text() == 'Foil'
    assert page.key_buttons[2].action_label.text() == 'Dimid'

    # SwapKeyDialog excludes source key and returns selected slot
    dlg = SwapKeyDialog(page, 'M1', 1, {('M1', 1): 'Foil', ('M1', 2): 'Dimid'})
    qtbot.addWidget(dlg)
    assert dlg.key_combo.findData(1) == -1
    dlg.key_combo.setCurrentIndex(dlg.key_combo.findData(2))
    dlg._accept_swap()
    assert dlg.target_slot == ('M1', 2)

    # Disable inherited Shared key M1 G10 in RUN scope, then Clear restores inheritance
    page.select_key(10)
    assert page.key_buttons[10].action_label.text() == 'Idle'
    page.block_btn.click()
    assert page.key_buttons[10].action_label.text() == 'Disabled'
    page.clear_key_btn.click()
    assert page.key_buttons[10].action_label.text() == 'Idle'


