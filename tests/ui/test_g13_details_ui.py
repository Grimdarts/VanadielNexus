"""UI tests for G13 picked-key Chains with (S69), availability line (S70), and per-key caching."""
from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
pytest.importorskip('lupa')

from PySide6.QtWidgets import QMessageBox  # noqa: E402
from tests.conftest import dispose_qobject  # noqa: E402
from vanadiel_nexus import __version__  # noqa: E402
from vanadiel_nexus.core import controls_edit, framework_install, framework_read, g13_details  # noqa: E402
from vanadiel_nexus.ui import theme  # noqa: E402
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
            '    [4] = {id=4,en="Cure IV",cast_time=2.5,mp_cost=88,recast=8,levels={[3]=41,[5]=48},prefix="/magic",targets=63,type="WhiteMagic"},',
            '    [338] = {id=338,en="Utsusemi: Ichi",cast_time=4,mp_cost=0,recast=30,levels={[13]=12},prefix="/ninjutsu",targets=1,type="Ninjutsu"},',
            '    [840] = {id=840,en="Foil",cast_time=1,mp_cost=48,recast=45,levels={[22]=58},prefix="/magic",targets=1,type="WhiteMagic"},',
            '    [847] = {id=847,en="Temper II",cast_time=3,mp_cost=36,recast=15,levels={[5]=1200},prefix="/magic",targets=1,type="WhiteMagic"},',
            '}',
        ]),
        encoding='utf-8',
    )
    (res / 'job_abilities.lua').write_text(
        '\n'.join([
            'return {',
            '    [35] = {id=35,en="Provoke",prefix="/jobability",targets=32,type="JobAbility"},',
            '}',
        ]),
        encoding='utf-8',
    )
    (res / 'weapon_skills.lua').write_text(
        '\n'.join([
            'return {',
            '    [42] = {id=42,en="Savage Blade",prefix="/weaponskill",skill=3,skillchain_a="Fragmentation",skillchain_b="Scission",skillchain_c="",targets=32},',
            '    [58] = {id=58,en="Dimidiation",prefix="/weaponskill",skill=4,skillchain_a="Light",skillchain_b="Fragmentation",skillchain_c="",targets=32},',
            '    [43] = {id=43,en="Knights of Round",prefix="/weaponskill",skill=3,skillchain_a="Light",skillchain_b="Fusion",skillchain_c="",targets=32},',
            '    [44] = {id=44,en="Death Blossom",prefix="/weaponskill",skill=3,skillchain_a="Fragmentation",skillchain_b="Distortion",skillchain_c="",targets=32},',
            '    [45] = {id=45,en="Chant du Cygne",prefix="/weaponskill",skill=3,skillchain_a="Light",skillchain_b="Distortion",skillchain_c="",targets=32},',
            '    [46] = {id=46,en="Requiescat",prefix="/weaponskill",skill=3,skillchain_a="Gravitation",skillchain_b="Scission",skillchain_c="",targets=32},',
            '    [47] = {id=47,en="Sanguine Blade",prefix="/weaponskill",skill=3,skillchain_a="Fusion",skillchain_b="",skillchain_c="",targets=32},',
            '    [48] = {id=48,en="Red Lotus Blade",prefix="/weaponskill",skill=3,skillchain_a="Liquefaction",skillchain_b="Detonation",skillchain_c="",targets=32},',
            '    [148] = {id=148,en="Tachi: Jinpu",prefix="/weaponskill",skill=10,skillchain_a="Scission",skillchain_b="Detonation",skillchain_c="",targets=32},',
            '}',
        ]),
        encoding='utf-8',
    )


@pytest.fixture
def g13_page(qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'question', lambda *_args: QMessageBox.No)
    data_dir = tmp_path / 'app_data'
    data_dir.mkdir()
    (data_dir / 'settings.json').write_text('{"setup_dismissed": true}', encoding='utf-8')
    monkeypatch.setenv('VN_DATA_DIR', str(data_dir))
    lgs_dir = tmp_path / 'lgs'
    lgs_dir.mkdir()

    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    _seed_res(windower)
    roaming = tmp_path / 'roaming'
    roaming.mkdir()

    framework_install.install(
        str(windower), str(data_dir),
        profile_id='rdm_test', character='Kaelen', server=28,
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
    yield page, ctx
    dispose_qobject(ctx)


def _set_job(page: G13Page, main: str, sub: str = '') -> None:
    page.main_job_combo.setCurrentText(main)
    idx = page.sub_job_combo.findData(sub)
    page.sub_job_combo.setCurrentIndex(max(0, idx))


def _set_live_state(ctx: AppContext, state: dict) -> None:
    ctx.bridge._sessions = {
        's1': SimpleNamespace(
            session_id='s1',
            _session_challenge='c1',
            port=50101,
            key=(str(state.get('player_name') or '').casefold(), 28),
            connected_at=0.0,
            addon_state={},
            state=state,
        )
    }
    ctx.bridge._active_id = 's1'
    ctx.bridge.state = state
    ctx.bridge.connected = True


def test_g13_chains_with_shows_up_to_five_partners_order_and_plus_n_more(g13_page, qtbot):
    page, _ctx = g13_page
    _set_job(page, 'RDM', 'WAR')
    ws_names = [
        'Savage Blade', 'Knights of Round', 'Death Blossom', 'Chant du Cygne',
        'Requiescat', 'Sanguine Blade', 'Red Lotus Blade',
    ]
    for idx, name in enumerate(ws_names, 1):
        page.select_key(idx)
        page._stage_edit({'command': 'ws', 'args': [name, '<t>'], 'label': name})

    page.select_key(1)
    qtbot.wait(5)
    assert not page.detail_sc_chains_row.isHidden()
    lines = [ln for ln in page.detail_sc_chains_label.text().splitlines() if ln.strip()]
    assert len(lines) == 5
    # Every line names a partner, its resulting skillchain, and which one goes first
    for ln in lines:
        assert '—' in ln
        assert ('first)' in ln)
    # 6 other bound WS chain with Savage Blade -> "+1 more"
    assert not page.detail_sc_chains_more_label.isHidden()
    assert page.detail_sc_chains_more_label.text() == '+1 more'


def test_g13_availability_hides_usable_and_unhelpful_unknown_warns_unusable_and_mutes_helpful(g13_page, qtbot):
    page, ctx = g13_page
    _set_job(page, 'RDM', 'WAR')
    _set_live_state(ctx, {
        'player_name': 'Kaelen',
        'main_job': 'RDM',
        'main_job_lvl': 99,
        'sub_job': 'WAR',
        'sub_job_lvl': 49,
        'learned_spell_ids': [4],  # Cure IV learned
    })

    # 1. Usable spell (Cure IV, learned) -> nothing shown
    page.select_key(1)
    page._stage_edit({'command': 'ma', 'args': ['Cure IV', '<stpc>'], 'label': 'Cure IV'})
    assert page.detail_avail_label.isHidden()

    # 2. Usable job ability (Provoke on /WAR 49) -> nothing shown
    page.select_key(2)
    page._stage_edit({'command': 'ja', 'args': ['Provoke', '<t>'], 'label': 'Provoke'})
    assert page.detail_avail_label.isHidden()

    # 3. Unusable spell (Utsusemi: Ichi on RDM/WAR) -> warning color line
    page.select_key(3)
    page._stage_edit({'command': 'ma', 'args': ['Utsusemi: Ichi', '<me>'], 'label': 'Utsu Ichi'})
    assert not page.detail_avail_label.isHidden()
    assert 'NIN' in page.detail_avail_label.text()
    assert theme.WARNING.lower() in page.detail_avail_label.styleSheet().lower()

    # 4. Unusable WS (Tachi: Jinpu on RDM/WAR — no Great Katana) -> warning color line
    page.select_key(4)
    page._stage_edit({'command': 'ws', 'args': ['Tachi: Jinpu', '<t>'], 'label': 'Jinpu'})
    assert not page.detail_avail_label.isHidden()
    assert 'Great Katana' in page.detail_avail_label.text()
    assert theme.WARNING.lower() in page.detail_avail_label.styleSheet().lower()

    # 5. Helpful unknown (Temper II requires 1200 JP gift on RDM 99) -> muted line
    page.select_key(5)
    page._stage_edit({'command': 'ma', 'args': ['Temper II', '<me>'], 'label': 'Temper II'})
    assert not page.detail_avail_label.isHidden()
    assert '1200 job point gift' in page.detail_avail_label.text()
    assert theme.MUTED.lower() in page.detail_avail_label.styleSheet().lower()

    # 6. Generic unhelpful unknown (Savage Blade on RDM without available_weapon_skill_ids) -> hidden!
    page.select_key(6)
    page._stage_edit({'command': 'ws', 'args': ['Savage Blade', '<t>'], 'label': 'Savage'})
    assert page.detail_avail_label.isHidden()

    # 7. Helpful unknown for Tachi: Jinpu on SAM 99 without combat_skills -> muted "Requires Great Katana skill 150."
    _set_job(page, 'SAM', 'WAR')
    _set_live_state(ctx, {
        'player_name': 'Kaelen',
        'main_job': 'SAM',
        'main_job_lvl': 99,
        'sub_job': 'WAR',
        'sub_job_lvl': 49,
    })
    page.select_key(4)
    page._stage_edit({'command': 'ws', 'args': ['Tachi: Jinpu', '<t>'], 'label': 'Jinpu'})
    assert not page.detail_avail_label.isHidden()
    assert 'Great Katana skill 150' in page.detail_avail_label.text()
    assert theme.MUTED.lower() in page.detail_avail_label.styleSheet().lower()


def test_g13_details_cache_avoids_recomputing_on_key_reselect_and_invalidates_on_changes(g13_page, monkeypatch):
    page, _ctx = g13_page
    _set_job(page, 'RDM', 'WAR')
    page.scope_combo.setCurrentIndex(page.scope_combo.findData('shared'))
    page.select_key(1)
    page._stage_edit({'command': 'ws', 'args': ['Savage Blade', '<t>'], 'label': 'Savage'})
    page.select_key(2)
    page._stage_edit({'command': 'ws', 'args': ['Requiescat', '<t>'], 'label': 'Requiescat'})

    partner_calls = []
    avail_calls = []
    orig_partners = g13_details.skillchain_partners
    orig_avail = g13_details.can_use_action

    def _spy_partners(*args, **kwargs):
        partner_calls.append(args[0]['args'][0])
        return orig_partners(*args, **kwargs)

    def _spy_avail(*args, **kwargs):
        avail_calls.append(args[0]['args'][0])
        return orig_avail(*args, **kwargs)

    monkeypatch.setattr(g13_details, 'skillchain_partners', _spy_partners)
    monkeypatch.setattr(g13_details, 'can_use_action', _spy_avail)

    # Clear caches to start counting cleanly
    page._invalidate_key_detail_caches()

    # Select key 1 -> computes once; select key 2 -> computes once; re-select key 1 & 2 -> cached!
    page.select_key(1)
    page.select_key(2)
    page.select_key(1)
    page.select_key(2)
    page.select_key(1)
    assert partner_calls == ['Savage Blade', 'Requiescat']
    assert avail_calls == ['Savage Blade', 'Requiescat']

    # Changing Controls invalidates cache and recomputes on next render
    page.select_key(3)
    page._stage_edit({'command': 'ws', 'args': ['Chant du Cygne', '<t>'], 'label': 'CDC'})
    page.select_key(1)
    assert partner_calls.count('Savage Blade') == 2

    # Changing job invalidates cache and recomputes once per job
    _set_job(page, 'WAR', 'SAM')
    assert avail_calls[-1] == 'Savage Blade'
    before_count = len(avail_calls)
    page.select_key(2)
    page.select_key(1)
    assert len(avail_calls) == before_count + 1  # only key 2 was new; key 1 stayed cached
