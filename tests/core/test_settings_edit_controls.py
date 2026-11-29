"""LC-46 part 2: "Controls start on" saved in Settings.lua through the framework 1.2.4 reader spans
(`controls_span`, `controls_entry_span`, `controls_table`, `enabled_span`), validated and read back by the real
bundled reader. Covers the boolean and map shapes, comments, a job override, a `{remove = true}` marker and
clearing a job's own value so the shared one applies again."""
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip('lupa')

from vanadiel_nexus.core import framework_install, framework_read, settings_edit as se  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
TIER2 = ROOT / 'gearswap' / 'tests' / 'fixtures' / 'tier2'
PAYLOAD = ROOT / 'gearswap' / 'PlayerSystem'
FEATURES = framework_read.manifest_features((PAYLOAD / 'manifest.lua').read_bytes())
E = se.SettingsEdit


def real_reader(profile_dir, expected=None):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


@pytest.fixture
def prof(tmp_path):
    source = tmp_path / 'source'
    (source / 'Sets').mkdir(parents=True)
    for name in ('Equipment.lua', 'Hotkeys.lua', 'Settings.lua', 'Sets/COR.lua', 'Sets/RDM.lua'):
        shutil.copyfile(TIER2 / name, source / name)
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    roaming, app = tmp_path / 'roaming', tmp_path / 'app'
    roaming.mkdir()
    framework_install.install(str(windower), str(app), profile_id='tier2', character='Fictional', server=123,
                              jobs=('COR', 'RDM'), source_dir=str(source), appdata=str(roaming),
                              read_profile=real_reader)
    profile_dir = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'tier2'
    profile = SimpleNamespace(profile_id='tier2', character='Fictional', profile_dir=str(profile_dir),
                              jobs=('COR', 'RDM'))
    return SimpleNamespace(windower=windower, app=app, profile=profile, path=profile_dir / 'Settings.lua',
                           journal=str(tmp_path / 'journal'))


def write(prof, text):
    prof.path.write_bytes(text.encode('utf-8'))


def save(prof, *edits):
    result = se.plan_settings_edits(prof.profile, list(edits), install_dir=str(prof.app),
                                    windower_dir=str(prof.windower), server=123, features=FEATURES,
                                    reader=real_reader)
    if isinstance(result, se.Refusal):
        return result
    se.commit_settings_edit(result, prof.journal, reader=real_reader)
    response = real_reader(prof.profile.profile_dir)['response']
    assert response['ok'], response['diagnostics']
    return result, response


def enabled(response, job=None):
    return response['controls_enabled'] if job is None else response['jobs'][job]['controls_enabled']


def test_an_absent_setting_reads_off_and_saving_on_adds_a_shared_controls_map(prof):
    before = real_reader(prof.profile.profile_dir)['response']
    assert enabled(before) is False and enabled(before, 'COR') is False
    plan, after = save(prof, E('controls_enabled', value=True))
    assert enabled(after) is True and enabled(after, 'COR') is True and enabled(after, 'RDM') is True
    assert b'controls = {enabled = true}' in prof.path.read_bytes()
    assert [(c.label, c.before, c.after) for c in plan.changes] == [('Controls start on', 'Off', 'On')]
    assert b"dw_receiver = {source = 'HasteInfo', timeout = 5}" in prof.path.read_bytes()   # untouched bytes


def test_a_legacy_boolean_is_replaced_in_place_keeping_its_comment(prof):
    write(prof, "return { schema = 1, kind = 'settings',\r\n"
                "  shared = { controls = false, -- start with the G-keys off\r\n  }, jobs = {} }\r\n")
    _plan, after = save(prof, E('controls_enabled', value=True))
    assert enabled(after) is True
    assert prof.path.read_bytes() == (b"return { schema = 1, kind = 'settings',\r\n"
                                      b"  shared = { controls = true, -- start with the G-keys off\r\n  }, jobs = {} }\r\n")


def test_a_map_has_its_enabled_value_replaced_or_added(prof):
    write(prof, "return { schema = 1, kind = 'settings', shared = { controls = { enabled = true } }, jobs = {} }\n")
    _plan, after = save(prof, E('controls_enabled', value=False))
    assert enabled(after) is False and b'controls = { enabled = false }' in prof.path.read_bytes()
    write(prof, "return { schema = 1, kind = 'settings', shared = { controls = {} }, jobs = {} }\n")
    _plan, after = save(prof, E('controls_enabled', value=True))
    assert enabled(after) is True


def test_a_job_override_wins_and_can_be_set_or_cleared_back_to_the_shared_value(prof):
    write(prof, "return { schema = 1, kind = 'settings', shared = { controls = { enabled = true } },\n"
                "  jobs = { COR = { controls = { enabled = false } } } }\n")
    before = real_reader(prof.profile.profile_dir)['response']
    assert enabled(before) is True and enabled(before, 'COR') is False and enabled(before, 'RDM') is True
    # Turning the shared switch off and on never touches COR's own value.
    _plan, after = save(prof, E('controls_enabled', value=False))
    assert enabled(after, 'COR') is False and enabled(after, 'RDM') is False
    _plan, after = save(prof, E('controls_enabled', value=True))
    plan, after = save(prof, E('controls_enabled', job='COR', value=None))
    assert enabled(after, 'COR') is True
    assert b'COR = {' in prof.path.read_bytes() and b'enabled = false' not in prof.path.read_bytes()
    assert [(c.label, c.after) for c in plan.changes] == [('COR Controls start on', 'same as every job (On)')]
    # A job with no entry (RDM has no table at all here) gets one.
    _plan, after = save(prof, E('controls_enabled', job='RDM', value=False))
    assert enabled(after, 'RDM') is False and enabled(after) is True


def test_a_remove_marker_becomes_an_enabled_map(prof):
    write(prof, "return { schema = 1, kind = 'settings', shared = { controls = { enabled = true } },\n"
                "  jobs = { COR = { controls = { remove = true } } } }\n")
    before = real_reader(prof.profile.profile_dir)['response']
    assert before['ok'], before['diagnostics']
    _plan, after = save(prof, E('controls_enabled', job='COR', value=False))
    assert enabled(after, 'COR') is False and b'remove' not in prof.path.read_bytes()


def test_bad_values_and_unknown_jobs_are_refused_without_writing(prof):
    before = prof.path.read_bytes()
    for edit in (E('controls_enabled', value=None), E('controls_enabled', value='yes'),
                 E('controls_enabled', job='BLM', value=True)):
        result = save(prof, edit)
        assert isinstance(result, se.Refusal), edit
    assert prof.path.read_bytes() == before


def test_a_reader_without_the_controls_switch_is_refused(prof):
    def old_reader(profile_dir, expected=None):
        result = real_reader(profile_dir, expected)
        result['response'].pop('controls_enabled', None)
        return result
    result = se.plan_settings_edits(prof.profile, [E('controls_enabled', value=True)], install_dir=str(prof.app),
                                    windower_dir=str(prof.windower), server=123, features=FEATURES,
                                    reader=old_reader)
    assert isinstance(result, se.Refusal) and 'Update the app' in result.reason
