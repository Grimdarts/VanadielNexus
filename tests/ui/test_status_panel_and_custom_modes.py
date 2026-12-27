"""UI tests for Queue Job 36: Job Status Panel Addons card and Sets custom modes / built-in empty slots."""
import os
import shutil
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest  # noqa: E402
from PySide6.QtWidgets import QDialog, QPushButton  # noqa: E402

from tests.ui.test_layout import ctx, win  # noqa: E402, F401 (pytest fixtures)
from vanadiel_nexus.core import (  # noqa: E402
    addon_characters, controls_edit, framework_adapter, framework_install,
    framework_read, gearswap_reader, overlay_look, set_manager, settings_edit, small_addons,
)
from vanadiel_nexus.core.framework_edit import Refusal  # noqa: E402
from vanadiel_nexus.ui.addon_bar import (  # noqa: E402
    OVERLAY_FONTS, PerCharacterRow, SEE_THROUGH_BOX_OFF_HINT,
)
from vanadiel_nexus.ui.framework_dialogs import AddCustomModeDialog  # noqa: E402
from vanadiel_nexus.ui.pages.addons import AddonsPage  # noqa: E402
from vanadiel_nexus.ui.pages.sets import CUSTOM_MODES_UPDATE_MSG, SetsPage  # noqa: E402

TIER1 = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'tier1'


def _reader(profile_dir, expected=None):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


# ----------------------------------------------------------------------------
# Part 1: Job Status Panel card on AddonsPage
# ----------------------------------------------------------------------------

def test_status_panel_card_settings_round_trip_and_small_addons_sync(ctx, qtbot, monkeypatch):
    synced = []
    orig_sync = ctx.sync_small_addons

    def spy_sync():
        synced.append(small_addons.wire_values(ctx.settings, overlay_look.themes()))
        orig_sync()

    monkeypatch.setattr(ctx, 'sync_small_addons', spy_sync)

    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    assert 'status_panel' in page._nexus_bars
    bar = page._nexus_bars['status_panel']
    assert not bar.is_expanded()
    assert bar.title_label.text() == 'Job Status Panel'
    assert bar.checkbox.isChecked() is False
    assert page._status_panel_box_cb.isChecked() is True
    assert page._status_panel_job_lines_cb.isChecked() is True

    bar.set_expanded(True)
    # Toggle on
    bar.checkbox.setChecked(True)
    assert ctx.settings.get('status_panel') is True
    assert bar.status_pill.text() == 'Running'
    assert any('|panel,1,' in wire for wire in synced)

    # Size (60-350 via overlay_sizes)
    from vanadiel_nexus.core import overlay_sizes
    assert page._status_panel_size_slider.minimum() == 60
    assert page._status_panel_size_slider.maximum() == 350
    page._status_panel_size_slider.setValue(125)
    assert ctx.settings.get('overlay_size_panel') == 125
    assert ctx.settings.get('status_panel_size') is None
    assert page._status_panel_preview.size_pct == overlay_sizes.drawn(ctx.settings, 'panel')

    # Theme
    idx = page._status_panel_theme.findData('emerald')
    assert idx >= 0
    page._status_panel_theme.setCurrentIndex(idx)
    assert ctx.settings.get('status_panel_theme') == 'emerald'
    assert page._status_panel_preview.look['id'] == 'emerald'

    # Font (G13 OVERLAY_FONTS list)
    for font_name in OVERLAY_FONTS:
        assert page._status_panel_font.findData(font_name) >= 0
    fidx = page._status_panel_font.findData('Consolas')
    page._status_panel_font.setCurrentIndex(fidx)
    assert ctx.settings.get('status_panel_font') == 'Consolas'
    assert page._status_panel_preview.font_family == 'Consolas'

    # See-through (0-60)
    page._status_panel_see_through_slider.setValue(40)
    assert ctx.settings.get('status_panel_see_through') == 40

    # Job lines toggle
    page._status_panel_job_lines_cb.setChecked(False)
    assert ctx.settings.get('status_panel_job_lines') is False
    assert page._status_panel_preview.show_job_lines is False

    # Verify wire payload carries saved panel settings
    last_wire = synced[-1]
    assert '|panel,1,emerald,113,40,1,0|' in last_wire
    assert '|panelfont,Consolas|' in last_wire
    assert '125%' in page._status_panel_stage.meta_pill.text()
    assert 'Emerald' in page._status_panel_stage.meta_pill.text()
    assert 'Consolas' in page._status_panel_stage.meta_pill.text()
    assert any('Place in Layout' in b.text() for b in page._status_panel_stage.findChildren(QPushButton))

    # Round trip: a freshly built AddonsPage restores every setting
    page2 = AddonsPage(ctx)
    qtbot.addWidget(page2)
    assert page2._nexus_bars['status_panel'].checkbox.isChecked() is True
    assert page2._status_panel_size_slider.value() == 125
    assert page2._status_panel_theme.currentData() == 'emerald'
    assert page2._status_panel_font.currentData() == 'Consolas'
    assert page2._status_panel_see_through_slider.value() == 40
    assert page2._status_panel_box_cb.isChecked() is True
    assert page2._status_panel_job_lines_cb.isChecked() is False


def test_status_panel_s65_see_through_greyed_while_box_is_off(ctx, qtbot):
    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    page._nexus_bars['status_panel'].set_expanded(True)

    page._status_panel_see_through_slider.setValue(35)
    assert page._status_panel_see_through_slider.isEnabled()
    assert page._status_panel_see_through_slider.toolTip() == ''

    page._status_panel_box_cb.setChecked(False)
    assert ctx.settings.get('status_panel_box') is False
    assert not page._status_panel_see_through_slider.isEnabled()
    assert page._status_panel_see_through_slider.toolTip() == SEE_THROUGH_BOX_OFF_HINT
    assert page._status_panel_see_through_row.toolTip() == SEE_THROUGH_BOX_OFF_HINT
    # Saved see-through percentage stays untouched while Box is off
    assert ctx.settings.get('status_panel_see_through') == 35
    assert page._status_panel_preview.show_box is False

    page._status_panel_box_cb.setChecked(True)
    assert page._status_panel_see_through_slider.isEnabled()
    assert page._status_panel_see_through_slider.toolTip() == ''
    assert page._status_panel_see_through_slider.value() == 35
    assert page._status_panel_preview.show_box is True


def test_status_panel_per_character_row_uses_nexus_status_panel_key(ctx, qtbot, monkeypatch):
    ctx.inventory_snapshot = {'Smalls': [], 'Tiny': []}
    ctx.addon_chars = addon_characters.Store(ctx.settings)
    applied = []
    monkeypatch.setattr(ctx.bridge, '_apply_addon_characters', lambda: applied.append(True))

    page = AddonsPage(ctx)
    qtbot.addWidget(page)
    bar = page._nexus_bars['status_panel']
    char_rows = bar.findChildren(PerCharacterRow)
    assert len(char_rows) == 1
    row = char_rows[0]
    assert row.addon_key == 'nexus.status_panel'
    assert set(row.checkboxes.keys()) == {'Smalls', 'Tiny'}

    row.checkboxes['Tiny'].setChecked(False)
    assert ctx.addon_chars.enabled('nexus.status_panel', 'Tiny') is False
    assert ctx.addon_chars.enabled('nexus.status_panel', 'Smalls') is True
    assert addon_characters.session_choices(ctx.settings, 'Tiny').get('status_panel') is False
    assert applied


# ----------------------------------------------------------------------------
# Part 2: AddCustomModeDialog validation
# ----------------------------------------------------------------------------

def test_add_custom_mode_dialog_live_validation_rules(qtbot):
    dlg = AddCustomModeDialog(
        'Smalls', 'NIN', 'Engaged', 'Engaged', 'engaged',
        existing_values=['Normal', 'Haste30', 'StoreTP', 'StoreTP2'],
        active_custom=['StoreTP2'],
        removed_custom=['OldDT'],
    )
    qtbot.addWidget(dlg)

    # Empty: Add disabled, no error
    assert not dlg.add_btn.isEnabled()
    assert dlg.mode_name() == ''

    # Starts with a digit
    dlg.name_edit.setText('2StoreTP')
    assert not dlg.add_btn.isEnabled()
    assert '1–16 letters or digits' in dlg.feedback.text()
    assert 'start with a letter' in dlg.feedback.text()

    # Non-alphanumeric / spaces
    dlg.name_edit.setText('Store TP')
    assert not dlg.add_btn.isEnabled()
    assert '1–16 letters or digits' in dlg.feedback.text()

    # Too long (>16)
    dlg.name_edit.setText('A' * 17)
    assert not dlg.add_btn.isEnabled()
    assert '1–16 letters or digits' in dlg.feedback.text()

    # Case-insensitive clash with built-in mode (StoreTP is built-in!)
    dlg.name_edit.setText('storetp')
    assert not dlg.add_btn.isEnabled()
    assert 'StoreTP' in dlg.feedback.text()
    assert 'already in use' in dlg.feedback.text()

    # Case-insensitive clash with another built-in mode
    dlg.name_edit.setText('haste30')
    assert not dlg.add_btn.isEnabled()
    assert 'Haste30' in dlg.feedback.text()

    # Case-insensitive clash with existing active custom mode
    dlg.name_edit.setText('storetp2')
    assert not dlg.add_btn.isEnabled()
    assert 'StoreTP2' in dlg.feedback.text()

    # Removed name is reserved for Restore
    dlg.name_edit.setText('olddt')
    assert not dlg.add_btn.isEnabled()
    assert 'was removed' in dlg.feedback.text()
    assert 'Restore' in dlg.feedback.text()

    # Valid 16-char name
    dlg.name_edit.setText('StoreTP3')
    assert dlg.add_btn.isEnabled()
    assert dlg.mode_name() == 'StoreTP3'
    assert 'Ready:' in dlg.feedback.text()
    assert 'engaged.StoreTP3' in dlg.feedback.text()


def test_add_custom_mode_dialog_blocks_when_eight_modes_exist(qtbot):
    eight = [f'Mode{i}' for i in range(1, 9)]
    dlg = AddCustomModeDialog(
        'Smalls', 'NIN', 'Engaged', 'Engaged', 'engaged',
        existing_values=['Normal', *eight],
        active_custom=eight,
        removed_custom=[],
    )
    qtbot.addWidget(dlg)
    dlg.name_edit.setText('Mode9')
    assert not dlg.add_btn.isEnabled()
    assert '8 custom modes' in dlg.feedback.text()


# ----------------------------------------------------------------------------
# Part 3: Sets page Add / Remove / Restore, built-in empty slots, old framework
# ----------------------------------------------------------------------------

@pytest.fixture
def sets_page_v14(qtbot, tmp_path, monkeypatch):
    pytest.importorskip('lupa')
    monkeypatch.setenv('VN_DATA_DIR', str(tmp_path / 'data'))
    from vanadiel_nexus import __version__
    from vanadiel_nexus.ui.context import AppContext
    from tests.conftest import dispose_qobject

    ctx = AppContext(__version__)
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    source = tmp_path / 'source'
    (source / 'Sets').mkdir(parents=True)
    for name in ('Equipment.lua', 'Hotkeys.lua', 'Settings.lua'):
        shutil.copyfile(TIER1 / name, source / name)
    jobs = ('NIN', 'BLM', 'WHM', 'PLD', 'WAR')
    for j in jobs:
        extra = ''
        if j == 'NIN':
            extra = "\n        saved_custom = {path = {'engaged', 'SavedTP'}, slots = {head = 'Fictional Melee Helm'}},"
        (source / 'Sets' / f'{j}.lua').write_text(
            f"""return {{
    schema = 1, kind = 'sets', job = '{j}',
    definitions = {{
        idle = {{path = {{'idle'}}, slots = {{head = 'Fictional Idle Helm'}}}},
        engaged = {{path = {{'engaged'}}, slots = {{head = 'Fictional Melee Helm'}}}},
        ws = {{path = {{'precast', 'WS'}}, slots = {{head = 'Fictional WS Helm'}}}},
        midcast = {{path = {{'midcast'}}, slots = {{head = 'Fictional Cast Helm'}}}},{extra}
    }},
}}
""",
            encoding='utf-8',
        )
    (tmp_path / 'roaming').mkdir()
    framework_install.install(
        str(windower), ctx.data_dir, profile_id='v14test', character='Fictional', server=123,
        jobs=jobs, source_dir=str(source), appdata=str(tmp_path / 'roaming'), read_profile=_reader,
    )
    ctx.windower_dir = str(windower)
    ctx.bridge.state = {}
    ctx.inventory_snapshot = {'Fictional': []}
    monkeypatch.setattr(ctx, 'snapshot_server', lambda _character: 123)
    profile_dir = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'v14test'

    page = SetsPage(ctx)
    qtbot.addWidget(page)
    page.messages = []
    page.requests = []
    monkeypatch.setattr(page, 'info', lambda title, text: page.messages.append((title, text)))
    monkeypatch.setattr(page, 'status', lambda text: page.messages.append(('status', text)))
    monkeypatch.setattr(page, '_settle_journal', lambda: True)
    monkeypatch.setattr(page, '_settings_reader', _reader)

    def load_job(job: str):
        res = _reader(str(profile_dir))
        jr = framework_adapter.to_job_read(
            res['response'], 'Fictional', job, 'WAR', str(profile_dir),
            str(profile_dir / 'Sets' / f'{job}.lua'), res['files'],
        )
        page._apply(jr)
        return jr

    monkeypatch.setattr(page, 'request', lambda force=False: (page.requests.append(force), load_job(page.read.job)))
    page.load_job = load_job
    page.profile_dir = profile_dir
    page.settings_file = profile_dir / 'Settings.lua'
    load_job('NIN')
    yield page
    dispose_qobject(ctx)


def test_builtin_empty_mode_slots_show_across_job_kinds(sets_page_v14):
    page = sets_page_v14

    def children_of(group_prefix: str) -> list[tuple[str, str]]:
        for i in range(page.tree.topLevelItemCount()):
            g = page.tree.topLevelItem(i)
            if g.text(0).startswith(group_prefix + ' ('):
                return [(g.child(c).text(0), g.child(c).text(1)) for c in range(g.childCount())]
        return []

    # NIN: melee + subtle + evasion + tank SIRD
    nin_eng = dict(children_of('Engaged'))
    for mode in ('StoreTP', 'Hybrid', 'Crit', 'SubtleBlow', 'Evasion'):
        assert nin_eng.get(f'engaged.{mode}') == 'empty'
    nin_ws = dict(children_of('Weapon skill'))
    assert nin_ws.get('precast.WS.PDL') == 'empty'
    assert nin_ws.get('precast.WS.DT') == 'empty'
    nin_cast = dict(children_of('Casting'))
    assert nin_cast.get('midcast.SIRD') == 'empty'

    # Selecting a built-in empty slot shows safe-fallback origin and no Remove/Restore buttons
    page._select_path('sets.engaged.StoreTP')
    assert page._base_cells[1]['head'].origin == 'Falls back to engaged'
    assert not page.mode_banner.isHidden()
    assert page.remove_mode_btn.isHidden()
    assert page.restore_mode_btn.isHidden()

    # BLM: pure caster (no StoreTP, has MagicBurst + ConserveMP + Regen/Regain/MagicEvasion)
    page.load_job('BLM')
    blm_eng = dict(children_of('Engaged'))
    assert 'engaged.StoreTP' not in blm_eng
    blm_cast = dict(children_of('Casting'))
    assert blm_cast.get('midcast.MagicBurst') == 'empty'
    assert blm_cast.get('midcast.ConserveMP') == 'empty'
    blm_idle = dict(children_of('Idle'))
    for mode in ('Regen', 'Regain', 'MagicEvasion'):
        assert blm_idle.get(f'idle.{mode}') == 'empty'

    # WHM: healer with melee + ConserveMP
    page.load_job('WHM')
    whm_eng = dict(children_of('Engaged'))
    assert whm_eng.get('engaged.StoreTP') == 'empty'
    whm_cast = dict(children_of('Casting'))
    assert whm_cast.get('midcast.ConserveMP') == 'empty'

    # PLD: tank (StoreTP, Evasion, Refresh, SIRD, ConserveMP)
    page.load_job('PLD')
    pld_eng = dict(children_of('Engaged'))
    assert pld_eng.get('engaged.StoreTP') == 'empty'
    assert pld_eng.get('engaged.Evasion') == 'empty'
    pld_idle = dict(children_of('Idle'))
    assert pld_idle.get('idle.Refresh') == 'empty'
    pld_cast = dict(children_of('Casting'))
    assert pld_cast.get('midcast.SIRD') == 'empty'
    assert pld_cast.get('midcast.ConserveMP') == 'empty'

    # WAR: pure DD (StoreTP, Hybrid, PDL, DT; no ConserveMP)
    page.load_job('WAR')
    war_eng = dict(children_of('Engaged'))
    assert war_eng.get('engaged.StoreTP') == 'empty'
    assert war_eng.get('engaged.Hybrid') == 'empty'
    war_cast = dict(children_of('Casting'))
    assert 'midcast.ConserveMP' not in war_cast


def test_sets_outside_the_mode_families_stay_in_the_list(sets_page_v14):
    page = sets_page_v14
    for keys, purpose in ((['midcast', 'Pet', 'Idle'], 'Idle'), (['TP', 'Acc'], 'Melee / TP')):
        path = gearswap_reader.render_path(keys)
        view = set_manager.SetView(gearswap_reader.SetRead(path, keys, {}, empty_in_file=False), purpose, {}, {})
        page.views.append(view)
        page.view_by_path[path] = view
    page._fill_tree()
    assert {view.set_read.path for view in page.views} == set(page._items)


def test_sets_add_remove_restore_custom_mode_flow_preserves_gear(sets_page_v14, monkeypatch):
    page = sets_page_v14
    assert set(page._family_add_buttons.keys()) == {'Engaged', 'Idle', 'WS', 'Casting'}
    assert all(btn.isEnabled() for btn in page._family_add_buttons.values())
    assert page.custom_modes_update_note.isHidden()

    # 1. Add StoreTP2 to Engaged
    def accept_name(name):
        def run(dialog):
            if isinstance(dialog, AddCustomModeDialog):
                dialog.name_edit.setText(name)
                assert dialog.add_btn.isEnabled()
            return QDialog.Accepted
        return run

    monkeypatch.setattr(page, '_run_dialog', accept_name('StoreTP2'))
    assert page.open_add_custom_mode('Engaged')
    # Refreshed read automatically selects the new empty slot
    assert page.current_path == 'sets.engaged.StoreTP2'
    assert page.mode_state_pill.text() == 'Custom mode'
    assert not page.remove_mode_btn.isHidden()
    assert page.restore_mode_btn.isHidden()
    assert page._base_cells[1]['head'].origin == 'Falls back to engaged'
    assert 'StoreTP2' in page.settings_file.read_text(encoding='utf-8')

    # 2. Also add SavedTP (which already has gear in Sets/NIN.lua!), then Remove it and verify gear stays
    sets_before = (page.profile_dir / 'Sets' / 'NIN.lua').read_bytes()
    monkeypatch.setattr(page, '_run_dialog', accept_name('SavedTP'))
    assert page.open_add_custom_mode('Engaged')
    assert page.current_path == 'sets.engaged.SavedTP'
    assert page.view_by_path['sets.engaged.SavedTP'].filled == 1

    monkeypatch.setattr(page, '_run_dialog', lambda _d: QDialog.Accepted)
    assert page.open_remove_custom_mode('Engaged', 'SavedTP')
    # Gear in Sets/NIN.lua is untouched!
    assert (page.profile_dir / 'Sets' / 'NIN.lua').read_bytes() == sets_before
    assert page.current_path == 'sets.engaged.SavedTP'
    assert page.mode_state_pill.text() == 'Not in any cycle'
    assert not page.restore_mode_btn.isHidden()
    assert 'not in any cycle' in page._items['sets.engaged.SavedTP'].text(0).lower()
    assert 'still intact' in page.mode_banner_label.text()
    assert page.view_by_path['sets.engaged.SavedTP'].filled == 1

    # 3. Restore SavedTP back into Engaged cycle
    assert page.open_restore_custom_mode('Engaged', 'SavedTP')
    assert page.current_path == 'sets.engaged.SavedTP'
    assert page.mode_state_pill.text() == 'Custom mode'
    assert page.restore_mode_btn.isHidden()
    assert not page.remove_mode_btn.isHidden()
    assert page.view_by_path['sets.engaged.SavedTP'].filled == 1


def test_sets_custom_mode_refusal_and_apply_now(sets_page_v14, monkeypatch):
    page = sets_page_v14
    before = page.settings_file.read_bytes()

    # Refusal path writes nothing
    orig_plan = settings_edit.plan_add_custom_mode
    monkeypatch.setattr(settings_edit, 'plan_add_custom_mode', lambda *a, **k: Refusal('Blocked for test.'))

    def pick_name(dialog):
        if isinstance(dialog, AddCustomModeDialog):
            dialog.name_edit.setText('StoreTP2')
        return QDialog.Accepted

    monkeypatch.setattr(page, '_run_dialog', pick_name)
    assert not page.open_add_custom_mode('Engaged')
    assert ("Can't add this mode", 'Blocked for test.') in page.messages
    assert page.settings_file.read_bytes() == before

    # Restore real planner and verify Apply Now fires when game is running NIN
    monkeypatch.setattr(settings_edit, 'plan_add_custom_mode', orig_plan)
    sent = []
    live = SimpleNamespace(
        main='NIN', sub='WAR', profile_id='v14test', character='Fictional', server=123,
        session_nonce='n1', fresh=True,
    )
    monkeypatch.setattr(page, '_live_for', lambda _p: live)
    monkeypatch.setattr(controls_edit, 'send_apply_now', lambda bridge, l, **kw: sent.append(kw) or True)
    assert page.open_add_custom_mode('Engaged')
    assert len(sent) == 1
    assert any('Apply Now' in msg for _t, msg in page.messages)


def test_sets_old_framework_disables_add_mode_and_shows_update_message(sets_page_v14, monkeypatch):
    page = sets_page_v14
    # Simulate an older installed framework that lacks 'custom_modes'
    monkeypatch.setattr(framework_read, 'installed_features', lambda _w: {'kiting', 'lockstyle'})
    page.load_job('NIN')

    assert set(page._family_add_buttons.keys()) == {'Engaged', 'Idle', 'WS', 'Casting'}
    for btn in page._family_add_buttons.values():
        assert not btn.isEnabled()
        assert btn.toolTip() == CUSTOM_MODES_UPDATE_MSG
    assert not page.custom_modes_update_note.isHidden()
    assert page.custom_modes_update_note.text() == CUSTOM_MODES_UPDATE_MSG

    before = page.settings_file.read_bytes()
    assert not page.open_add_custom_mode('Engaged')
    assert ('Add mode', CUSTOM_MODES_UPDATE_MSG) in page.messages
    assert page.settings_file.read_bytes() == before
