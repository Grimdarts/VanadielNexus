"""Offline coverage for the generated S14 upgrade catalog."""
import json
from pathlib import Path

import pytest

from vanadiel_nexus.core import jse_armor

ROOT = Path(__file__).resolve().parents[2]
RESOURCE = ROOT / 'vanadiel_nexus' / 'resources' / 'jse_upgrades.json'
ITEMS = ROOT / 'docs' / 'jse-upgrades' / 'windower-items.json'
WIKI = 'https://www.bg-wiki.com/ffxi/'

# S14 PARTIAL: add each committed job here. Remove the skip once all 22 are built.
BUILT_JOBS = {'BLM', 'BLU', 'BRD', 'BST', 'COR', 'DRG', 'DRK', 'MNK', 'NIN', 'PLD', 'RDM', 'RNG', 'RUN', 'SAM', 'SCH', 'SMN', 'THF', 'WAR', 'WHM'}


@pytest.fixture(scope='module')
def data():
    return json.loads(RESOURCE.read_text(encoding='utf-8'))


def test_only_built_jobs_present(data):
    assert set(data['jobs']) == BUILT_JOBS <= set(jse_armor.JOBS)


@pytest.mark.parametrize('job', jse_armor.JOBS)
def test_job_coverage_and_upgrade_links(data, job):
    if job not in BUILT_JOBS:
        pytest.skip('S14 partial catalog: job not built yet')
    source_sets = jse_armor.catalog()[job]
    upgrade_sets = data['jobs'][job]
    assert set(upgrade_sets) == set(source_sets)
    for set_name, source_slots in source_sets.items():
        slots = upgrade_sets[set_name]
        assert set(slots) == set(source_slots)
        for slot, source in source_slots.items():
            piece = slots[slot]
            assert piece['base_name'] == source['name']
            tiers = source['ids']
            top = jse_armor.max_tier(set_name)
            assert top in tiers
            assert piece['stages'][-1]['result']['tier'] == top
            by_tier = {tier: set() for tier in tiers}
            prior = {}
            for stage in piece['stages']:
                result = stage['result']
                tier, item_id = result['tier'], result['item_id']
                needs = stage['needs_item_id']
                step = stage['step']
                if tier != 'old':
                    assert item_id in tiers[tier]
                    by_tier[tier].add(item_id)
                if step == 'obtain':
                    assert needs is None
                elif step == 'reforge':
                    assert tier == 'NQ'
                    assert prior[needs] == 'old'
                else:
                    assert step == 'upgrade'
                    if tier == 'old':
                        assert prior[needs] == 'old'
                    else:
                        previous_tier = jse_armor.TIERS[jse_armor.TIERS.index(tier) - 1]
                        assert tier != 'NQ'
                        assert prior[needs] == previous_tier
                prior[item_id] = tier
            assert by_tier == {tier: set(ids) for tier, ids in tiers.items()}


def test_windower_ids_and_wiki_sources(data, capsys):
    items = json.loads(ITEMS.read_text(encoding='utf-8'))
    assert 'oldid' not in RESOURCE.read_text(encoding='utf-8').casefold()
    counts = {}
    for job, sets in data['jobs'].items():
        counts[job] = 0
        for slots in sets.values():
            for piece in slots.values():
                for stage in piece['stages']:
                    assert stage['source'].startswith(WIKI)
                    assert str(stage['result']['item_id']) in items
                    if stage['needs_item_id'] is not None:
                        assert str(stage['needs_item_id']) in items
                    for material in stage['materials']:
                        assert items[str(material['item_id'])]['en'] == material['name']
                    counts[job] += stage['check']

    with capsys.disabled():
        details = ', '.join(f'{job} {count}' for job, count in counts.items())
        print(f'\nS14 stages marked check: {sum(counts.values())} ({details})')
