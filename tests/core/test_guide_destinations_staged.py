"""Staged guide rows for framework 1.2.0 (contract v1.4, Step 3): `resources/guide_destinations_120.json`.

The rows stay inactive with a framework older than 1.2.0 and merge by themselves now that PlayerSystem 1.2.0 is
bundled (Step 4). Then `test_guide_destinations.py` checks them against the real reader like every shipped row."""
import json
import shutil
from pathlib import Path

import pytest

from vanadiel_nexus.core import guide_destinations as gd, overlay_items

ROOT = Path(__file__).resolve().parents[2]
STAGED = json.loads(Path(gd.STAGED_FILE).read_text(encoding='utf-8'))
BUNDLED_120 = gd._version_key(gd.bundled_framework_version()) >= (1, 2, 0)


def _catalog():
    return json.loads((ROOT / 'docs' / 'catalog' / 'gear-guide-t7-candidate.json').read_text(encoding='utf-8'))


def test_the_staged_map_is_well_formed_and_needs_framework_120():
    assert STAGED['schema'] == 1 and STAGED['requires_framework'] == '1.2.0'
    routes = {job: {gid: gd.route(v) for gid, v in rows.items()} for job, rows in STAGED['jobs'].items()}
    assert sum(len(rows) for rows in routes.values()) == 42
    for job, rows in routes.items():
        for gid, r in rows.items():
            assert gid.startswith(f'nexus:{job.lower()}:'), gid
            assert r.auto_build or r.note, (job, gid)            # an unticked row says why
            assert r.slots is None or (r.note and not r.auto_build), (job, gid)   # sparse rows start unticked
            assert not set(r.slots or ()) & set(gd.WEAPON_SLOTS), (job, gid)       # weapons are never seeded
            assert not r.weapon_slots, (job, gid)


def test_staged_rows_name_real_guide_sets_and_never_share_a_destination():
    catalog = _catalog()
    jobs_of = {s['id']: s['jobs'] for s in catalog['sets']}
    revisions = {}
    for rev in catalog['revisions']:
        revisions.setdefault(rev['set_id'], rev)
    live = gd.load_routes(staged=False)
    for job, rows in STAGED['jobs'].items():
        taken = {r.path for r in live[job].values()}
        for gid, value in rows.items():
            r = gd.route(value)
            assert job in jobs_of.get(gid, ()), (job, gid)
            assert gid not in live[job], (job, gid)
            assert r.path not in taken, (job, r.path)            # one guide set per destination
            taken.add(r.path)
            ranged = any(s.get('slot') == 'range' and s.get('state') == 'selected'
                         for s in revisions[gid].get('slots', []))
            if ranged and r.slots is not None:
                assert 'ammo' not in r.slots, (job, gid)          # ammo goes with the ranged weapon


def test_staged_rows_merge_only_when_asked_or_when_the_bundled_framework_is_120():
    live = gd.load_routes(staged=False)
    merged = gd.load_routes(staged=True)
    assert 'nexus:rng:preshot-gastraphetes-f1' not in live['RNG']
    assert merged['RNG']['nexus:rng:preshot-gastraphetes-f1'].path == ('precast', 'RA', 'Gastraphetes', 'Flurry1')
    assert merged['RNG']['nexus:rng:preshot-gastraphetes-f1'].slots == ('feet',)
    assert all(set(live[j]) <= set(merged[j]) for j in live)           # shipped rows stay as they are
    assert sum(len(r) for r in merged.values()) - sum(len(r) for r in live.values()) == 42
    assert gd.staged_active() == BUNDLED_120
    assert gd.load_routes() == (merged if BUNDLED_120 else live)


def test_a_staged_row_never_replaces_a_shipped_one(tmp_path, monkeypatch):
    staged = {'schema': 1, 'requires_framework': '1.2.0',
              'jobs': {'BLM': {'nexus:blm:free-nuke': ['midcast', 'Elemental', 'Comet'],       # same guide set
                               'nexus:blm:comet-free': ['midcast', 'Elemental']}}}           # same destination
    path = tmp_path / 'staged.json'
    path.write_text(json.dumps(staged), encoding='utf-8')
    monkeypatch.setattr(gd, 'STAGED_FILE', str(path))
    merged = gd.load_routes(staged=True)
    assert merged['BLM']['nexus:blm:free-nuke'].path == ('midcast', 'Elemental')
    assert 'nexus:blm:comet-free' not in merged['BLM']


def test_staged_active_reads_the_bundled_manifest_version(monkeypatch):
    monkeypatch.setattr(gd, 'bundled_framework_version', lambda: '1.1.0')
    assert not gd.staged_active()
    monkeypatch.setattr(gd, 'bundled_framework_version', lambda: '1.2.0')
    assert gd.staged_active()
    monkeypatch.setattr(gd, 'bundled_framework_version', lambda: '1.10.0')
    assert gd.staged_active()
    monkeypatch.setattr(gd, 'bundled_framework_version', lambda: '')
    assert not gd.staged_active()


@pytest.mark.skipif(not BUNDLED_120, reason='bundled framework is older than 1.2.0 (Step 4 merges PlayerSystem 1.2.0)')
def test_every_single_item_helper_path_is_declared_by_the_bundled_120_framework(tmp_path):
    pytest.importorskip('lupa')
    from vanadiel_nexus.core import framework_read
    shutil.copytree(ROOT / 'gearswap' / 'examples', tmp_path / 'p')
    jobs = ('WAR', 'MNK', 'WHM', 'BLM', 'RDM', 'THF', 'PLD', 'DRK', 'BST', 'BRD', 'RNG', 'SAM', 'NIN', 'DRG',
            'SMN', 'BLU', 'COR', 'PUP', 'DNC', 'SCH', 'GEO', 'RUN')
    (tmp_path / 'p' / 'Profile.lua').write_text(
        "return {kind='profile',schema=1,profile_id='overlay_check',character='Testchar',server=28,"
        f"created_by='nexus',framework_version='1.0.10',jobs={{{','.join(repr(j) for j in jobs)}}}}}",
        encoding='utf-8')
    response = framework_read.run({'profile_dir': str(tmp_path / 'p')})['response']
    assert response['ok'], response['diagnostics']
    declared = {tuple(d['path']) for job in jobs for d in response['jobs'][job]['destinations']}
    missing = [path for path in overlay_items.OVERLAYS if path not in declared]
    assert not missing, missing
