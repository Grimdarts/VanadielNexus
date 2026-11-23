"""UI tests for the interactive Logitech G13 Controls Editor page."""
import json
import os
from pathlib import Path
import time

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
pytest.importorskip('lupa')

from vanadiel_nexus import __version__  # noqa: E402
from vanadiel_nexus.core import controls_edit, framework_install, framework_read  # noqa: E402
from vanadiel_nexus.ui.context import AppContext  # noqa: E402
from vanadiel_nexus.ui.pages.g13 import G13Page  # noqa: E402

FIXTURE = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'rdm_slice1'


def _reader(profile_dir, expected=None):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


def _seed_res(windower: Path) -> None:
    res = windower / 'res'
    res.mkdir(parents=True, exist_ok=True)
    (res / 'spells.lua').write_text(
        '\n'.join([
            'return {',
            '    [4] = {id=4,en="Cure IV",levels={[3]=41,[5]=48,[7]=55,[20]=55},prefix="/magic",targets=63,type="WhiteMagic"},',
            '    [106] = {id=106,en="Phalanx",levels={[5]=33,[7]=77,[22]=68},prefix="/magic",targets=1,type="WhiteMagic"},',
            '    [112] = {id=112,en="Flash",levels={[3]=45,[7]=37,[22]=45},prefix="/magic",targets=32,type="WhiteMagic"},',
            '    [338] = {id=338,en="Utsusemi: Ichi",levels={[13]=12},prefix="/ninjutsu",targets=1,type="Ninjutsu"},',
            '    [840] = {id=840,en="Foil",levels={[22]=58},prefix="/magic",targets=1,type="WhiteMagic"},',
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
            '    [42] = {id=42,en="Savage Blade",prefix="/weaponskill",skill=3,targets=32},',
            '    [58] = {id=58,en="Dimidiation",prefix="/weaponskill",skill=4,targets=32},',
            '}',
        ]),
        encoding='utf-8',
    )
    (windower / 'addons' / 'checkparam').mkdir(parents=True, exist_ok=True)
    (windower / 'addons' / 'scoreboard').mkdir(parents=True, exist_ok=True)


@pytest.fixture
def g13_env(qtbot, tmp_path, monkeypatch):
    data_dir = tmp_path / 'app_data'
    data_dir.mkdir()
    (data_dir / 'settings.json').write_text('{"setup_dismissed": true}', encoding='utf-8')
    monkeypatch.setenv('VN_DATA_DIR', str(data_dir))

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
    page = G13Page(ctx, reader=_reader, poll_interval_ms=60000)
    qtbot.addWidget(page)
    page.resize(1200, 760)
    page.show()
    return page, ctx, profile_dir, windower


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
    page, _ctx, _profile_dir, _windower = g13_env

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

    # Action tree starts 100% collapsed, and 1.0.6 manifest hides Addons entirely
    assert page.action_tree.topLevelItemCount() >= 5
    assert 'Addons' not in _top_titles(page.action_tree)
    assert page.installed_only_check.isVisibleTo(page) is False
    for i in range(page.action_tree.topLevelItemCount()):
        cat = page.action_tree.topLevelItem(i)
        assert not cat.isExpanded()
        for j in range(cat.childCount()):
            assert not cat.child(j).isExpanded()

    # Searching undeclared addon matches nothing on 1.0.6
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

    # Default 'all' scope on RUN/WAR: shows RUN actions (Phalanx), hides WAR subjob actions (Provoke)
    page.main_job_combo.setCurrentText('RUN')
    page.sub_job_combo.setCurrentIndex(page.sub_job_combo.findData('WAR'))
    assert page._scope() == 'all'
    assert _find_leaf(page.action_tree, 'Phalanx') is not None
    assert _find_leaf(page.action_tree, 'Provoke') is None
    assert _find_leaf(page.action_tree, 'Utsusemi: Ichi') is None
    assert page.scope_hint.isVisibleTo(page) is True
    assert 'RUN/WAR' in page.scope_hint_label.text()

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
    assert set(_top_titles(page.action_tree)) == {'GearSwap Controls', 'Items', 'Party & Multibox'}
    assert page.scope_hint.isVisibleTo(page) is True
    assert page.block_btn.isEnabled() is False


def test_manifest_declared_addons_plain_descriptions_and_save_refusal(g13_env):
    page, _ctx, profile_dir, windower = g13_env

    # Simulate a 1.0.11 framework manifest declaring 3 §11 addon ops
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

    # Clicking Check Gear Stats displays visible plain-language details and forces local-only controls
    page.select_bank('M3')
    page.select_key(20)
    cp_leaf = _find_leaf(page.action_tree, 'Check Gear Stats')
    assert cp_leaf is not None
    page._on_tree_item_clicked(cp_leaf, 0)
    assert page.multibox_combo.isEnabled() is False
    assert page.target_combo.isEnabled() is False
    assert page.multibox_hint.isVisibleTo(page) is True
    assert page.multibox_hint.text() == 'Addon keys run on this character only.'
    assert page.key_buttons[20].action_label.text() == 'Check Gear Stats'
    assert 'accuracy, attack, defense' in page.action_detail_desc.text().lower()

    # Save & Apply refuses cleanly without modifying Controls.lua because the 1.0.6 reader rejects 'addon'
    before_bytes = (profile_dir / 'Controls.lua').read_bytes()
    page.save_and_apply()
    assert page.warn_banner.isVisibleTo(page) is True
    assert (profile_dir / 'Controls.lua').read_bytes() == before_bytes

    page.revert_staged()
    assert page.key_buttons[20].action_label.text() == '—'

    # Search for scoreboard auto-expands Addons -> Scoreboard -> Report DPS to Party (Scoreboard)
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
    assert char == 'Testchar' and srv == 28 and msg.startswith('GS|ps apply live-nonce-1 1 3 ps-rev-1:')
