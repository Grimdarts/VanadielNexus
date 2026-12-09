"""I18: declared macro map writer tests (BLU spellset_macros and SMN avatar_macros, framework 1.2.28)."""
import copy
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip('lupa')

from vanadiel_nexus.core import framework_edit, framework_install, framework_read, settings_edit as se  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PAYLOAD = ROOT / 'gearswap' / 'PlayerSystem'
EXAMPLES = ROOT / 'gearswap' / 'examples'
MANIFEST_FEATURES = framework_read.manifest_features((PAYLOAD / 'manifest.lua').read_bytes())
E = se.SettingsEdit


def real_reader(profile_dir, expected=None):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


def _make_profile(tmp_path, jobs=('BLU', 'SMN', 'RDM'), settings_lua: str = None):
    source = tmp_path / 'source'
    shutil.copytree(EXAMPLES, source)
    if settings_lua is not None:
        (source / 'Settings.lua').write_text(settings_lua, encoding='utf-8')
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    roaming, app = tmp_path / 'roaming', tmp_path / 'app'
    roaming.mkdir()
    framework_install.install(
        str(windower), str(app), profile_id='macromaps', character='Fictional', server=123,
        jobs=jobs, source_dir=str(source), appdata=str(roaming), read_profile=real_reader,
    )
    profile_dir = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerProfiles' / 'macromaps'
    profile = SimpleNamespace(
        profile_id='macromaps', character='Fictional', profile_dir=str(profile_dir), jobs=jobs,
    )
    return SimpleNamespace(
        windower=windower, app=app, profile=profile,
        path=profile_dir / 'Settings.lua', journal=str(tmp_path / 'journal'),
    )


def _plan_and_commit(env, edits, features=MANIFEST_FEATURES, reader=real_reader):
    plan = se.plan_settings_edits(
        env.profile, edits, install_dir=str(env.app), windower_dir=str(env.windower),
        server=123, features=features, reader=reader,
    )
    assert not isinstance(plan, framework_edit.Refusal), getattr(plan, 'reason', plan)
    result = se.commit_settings_edit(plan, env.journal, reader=reader)
    assert result.backup and Path(result.backup).is_file()
    return plan


def test_blu_spellset_macros_add_edit_remove_round_trip_and_preserves_unrelated_bytes(tmp_path):
    settings = """-- header comment stays untouched
return {
    schema = 1, kind = 'settings',
    shared = {
        features = {
            town_idle = true, -- keep inline comment
            moonshade = { enabled = true, tp_bonus = { ['Naegling'] = 250 } },
        },
    },
    jobs = {
        BLU = {
            features = {
                blu = {
                    unbridled_notice = true,
                    spellset_macros = {
                        AOE = { book = 3, set = 2 },
                        ['Cleave Set'] = { book = 4, set = 1 },
                    },
                },
            },
        },
    },
}
"""
    env = _make_profile(tmp_path, settings_lua=settings)

    # Add a new row and edit an existing row while leaving Cleave Set untouched.
    _plan_and_commit(env, [
        E('job_feature', ('blu', 'spellset_macros'), {
            'AOE': {'book': 5, 'set': 9},
            'Cleave Set': {'book': 4, 'set': 1},
            'Boss': {'book': 12, 'set': 3},
        }, 'BLU'),
    ])
    text = env.path.read_text(encoding='utf-8')
    assert text.startswith('-- header comment stays untouched\n')
    assert 'town_idle = true, -- keep inline comment' in text
    assert "['Naegling'] = 250" in text
    assert "['Cleave Set'] = { book = 4, set = 1 }," in text
    resp = real_reader(env.profile.profile_dir)['response']
    assert resp['ok']
    assert resp['jobs']['BLU']['features']['blu']['spellset_macros'] == {
        'AOE': {'book': 5, 'set': 9},
        'Cleave Set': {'book': 4, 'set': 1},
        'Boss': {'book': 12, 'set': 3},
    }

    # Remove one row; the others and all unrelated settings remain intact.
    _plan_and_commit(env, [
        E('job_feature', ('blu', 'spellset_macros'), {
            'AOE': {'book': 5, 'set': 9},
            'Boss': {'book': 12, 'set': 3},
        }, 'BLU'),
    ])
    resp2 = real_reader(env.profile.profile_dir)['response']
    assert resp2['ok']
    assert resp2['jobs']['BLU']['features']['blu']['spellset_macros'] == {
        'AOE': {'book': 5, 'set': 9},
        'Boss': {'book': 12, 'set': 3},
    }
    assert resp2['jobs']['BLU']['features']['blu']['unbridled_notice'] is True
    assert resp2['features']['town_idle'] is True


def test_missing_and_empty_macro_maps_can_be_populated(tmp_path):
    settings = """return {
    schema = 1, kind = 'settings',
    shared = {},
    jobs = {
        SMN = {
            features = {
                smn = {
                    avatar_macros = {},
                },
            },
        },
    },
}
"""
    env = _make_profile(tmp_path, settings_lua=settings)

    # BLU has no jobs.BLU entry at all (missing map); SMN has an empty avatar_macros = {}.
    _plan_and_commit(env, [
        E('job_feature', ('blu', 'spellset_macros'), {'Melee': {'book': 1, 'set': 1}}, 'BLU'),
        E('job_feature', ('smn', 'avatar_macros'), {'Ifrit': {'book': 6, 'set': 2}, 'Cait Sith': {'book': 6, 'set': 5}}, 'SMN'),
    ])
    resp = real_reader(env.profile.profile_dir)['response']
    assert resp['ok']
    assert resp['jobs']['BLU']['features']['blu']['spellset_macros'] == {'Melee': {'book': 1, 'set': 1}}
    assert resp['jobs']['SMN']['features']['smn']['avatar_macros'] == {
        'Ifrit': {'book': 6, 'set': 2},
        'Cait Sith': {'book': 6, 'set': 5},
    }


def test_macro_map_bad_values_non_macro_maps_and_older_framework_refused(tmp_path):
    env = _make_profile(tmp_path)

    for bad in (
        {'AOE': {'book': 0, 'set': 1}},
        {'AOE': {'book': 41, 'set': 1}},
        {'AOE': {'book': 1, 'set': 0}},
        {'AOE': {'book': 1, 'set': 11}},
        {'': {'book': 1, 'set': 1}},
        {'AOE': {'book': 1, 'set': 1}, 'aoe': {'book': 2, 'set': 2}},
    ):
        res = se.plan_settings_edits(
            env.profile, [E('job_feature', ('blu', 'spellset_macros'), bad, 'BLU')],
            install_dir=str(env.app), windower_dir=str(env.windower), server=123,
            features=MANIFEST_FEATURES, reader=real_reader,
        )
        assert isinstance(res, framework_edit.Refusal), bad

    # Non-macro map stays read-only.
    res = se.plan_settings_edits(
        env.profile, [E('feature', ('moonshade', 'tp_bonus'), {'Naegling': 250})],
        install_dir=str(env.app), windower_dir=str(env.windower), server=123,
        features=MANIFEST_FEATURES, reader=real_reader,
    )
    assert isinstance(res, framework_edit.Refusal)

    # Older framework without 'macro_maps' feature is refused with an update message.
    older_features = set(MANIFEST_FEATURES) - {se.MACRO_MAP_GATE}
    res = se.plan_settings_edits(
        env.profile, [E('job_feature', ('blu', 'spellset_macros'), {'AOE': {'book': 1, 'set': 1}}, 'BLU')],
        install_dir=str(env.app), windower_dir=str(env.windower), server=123,
        features=older_features, reader=real_reader,
    )
    assert isinstance(res, framework_edit.Refusal)
    assert 'update' in res.reason.lower()


def test_inherited_row_removal_writes_remove_true_and_opaque_entry_is_kept(tmp_path):
    """Mock-reader test for two contract guarantees:
    1) Removing a row inherited from shared writes `{remove = true}` in the job section.
    2) An entry the editor doesn't understand (non-{book,set} shape) is kept untouched through an edit.
    """
    settings = (
        "return {\n"
        "    schema = 1, kind = 'settings',\n"
        "    shared = {},\n"
        "    jobs = {\n"
        "        SMN = {\n"
        "            features = {\n"
        "                smn = {\n"
        "                    avatar_macros = {\n"
        "                        Garuda = { book = 2, set = 1 },\n"
        "                        Opaque = { book = 9, set = 9, custom = true },\n"
        "                    },\n"
        "                },\n"
        "            },\n"
        "        },\n"
        "    },\n"
        "}\n"
    )
    env = _make_profile(tmp_path, jobs=('SMN',))
    env.path.write_text(settings, encoding='utf-8')
    raw0 = env.path.read_bytes()

    def _span(raw, needle):
        idx = raw.index(needle)
        return {'start': idx + 1, 'finish': idx + len(needle) + 1}

    def mock_reader(profile_dir, expected=None):
        p = Path(profile_dir) / 'Settings.lua'
        raw = p.read_bytes()
        digest = se._sha(raw)
        has_ifrit_removed = b'Ifrit = {remove = true}' in raw
        has_shiva = b'Shiva = {book = 4, set = 2}' in raw
        has_garuda = b'Garuda = { book = 2, set = 1 }' in raw
        has_opaque = b'Opaque = { book = 9, set = 9, custom = true }' in raw

        smn_effective = {}
        if not has_ifrit_removed:
            smn_effective['Ifrit'] = {'book': 1, 'set': 1}
        if has_garuda:
            smn_effective['Garuda'] = {'book': 2, 'set': 1}
        if has_shiva:
            smn_effective['Shiva'] = {'book': 4, 'set': 2}
        if has_opaque:
            smn_effective['Opaque'] = {'book': 9, 'set': 9, 'custom': True}

        # Build insertion target for avatar_macros table
        table_start = raw.index(b'avatar_macros = {') + len(b'avatar_macros = ')
        table_end = raw.index(b'\n                    },', table_start) + len(b'\n                    }')
        entries = {}
        if has_garuda:
            entries['Garuda'] = {
                'value_span': _span(raw, b'{ book = 2, set = 1 }'),
                'entry_span': _span(raw, b'Garuda = { book = 2, set = 1 },'),
            }
        if has_opaque:
            entries['Opaque'] = {
                'value_span': _span(raw, b'{ book = 9, set = 9, custom = true }'),
                'entry_span': _span(raw, b'Opaque = { book = 9, set = 9, custom = true },'),
            }

        last_comma = raw.rfind(b',', table_start, table_end)
        table_meta = {
            'table_span': {'start': table_start + 1, 'finish': table_end + 1},
            'after': last_comma + 2,
            'separator': ',',
            'trailing_separator': True,
            'empty': False,
        }
        return {
            'files': {'Settings.lua': digest},
            'response': {
                'ok': True,
                'response_version': 2,
                'profile': {'jobs': ['SMN']},
                'settings_schema': [],
                'features': {'smn': {'avatar_macros': {'Ifrit': {'book': 1, 'set': 1}}}},
                'protections': {},
                'settings_edit_targets': {
                    'shared': {'features': {}, 'protections': {}, 'feature_tables': {},
                               'feature_list_tables': {}, 'feature_map_tables': {}},
                    'jobs': {
                        'SMN': {
                            'features': {},
                            'feature_tables': {},
                            'feature_list_tables': {},
                            'feature_map_tables': {
                                'smn': {'avatar_macros': {'table': table_meta, 'entries': entries}},
                            },
                        },
                    },
                },
                'jobs': {
                    'SMN': {
                        'revision': 'ps-rev-1:' + digest,
                        'settings_schema': [
                            {'path': ['features', 'smn', 'avatar_macros'], 'kind': 'map', 'default': {}, 'feature': 'smn'},
                        ],
                        'features': {'smn': {'avatar_macros': copy.deepcopy(smn_effective)}},
                        'mode_order': {}, 'mode_defaults': {}, 'default_modes': {},
                    },
                },
            },
        }

    # Remove inherited 'Ifrit', keep 'Garuda', add 'Shiva'; 'Opaque' is not in wanted_map and MUST be preserved.
    plan = _plan_and_commit(
        env,
        [E('job_feature', ('smn', 'avatar_macros'), {
            'Garuda': {'book': 2, 'set': 1},
            'Shiva': {'book': 4, 'set': 2},
        }, 'SMN')],
        reader=mock_reader,
    )
    assert plan.candidate != raw0
    final_text = env.path.read_text(encoding='utf-8')
    assert 'Ifrit = {remove = true}' in final_text
    assert 'Shiva = {book = 4, set = 2}' in final_text
    assert 'Opaque = { book = 9, set = 9, custom = true },' in final_text
