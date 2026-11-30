"""The fictional guide data loads without a player profile or a Windower installation."""
import json
import shutil
from pathlib import Path

import pytest

from vanadiel_nexus.core.database import Database
from vanadiel_nexus.core.item_res import parse_rows

FIXTURE = Path(__file__).resolve().parents[1] / 'tools' / 'guide_demo'


def test_demo_tracker_and_inventory_load_from_scratch(tmp_path):
    shutil.copyfile(FIXTURE / 'ffxi_database.json', tmp_path / 'ffxi_database.json')
    db = Database(str(tmp_path))
    inventory = json.loads((FIXTURE / 'inventory_snapshot.json').read_text(encoding='utf-8'))
    assert set(inventory) == {'Adventurer'}
    owned = {row['name'] for row in inventory['Adventurer']}
    assert len(db.data['jse_by_job']['RDM']) == 3
    assert all(row['name'] in owned for row in db.data['jse_by_job']['RDM'])
    assert db.data['rema_weapons'][0]['name'] in owned
    assert len(db.data['wishlist']) == 3
    assert all(row['name'] not in owned for row in db.data['wishlist'])
    resources = {row['id']: row['en'] for row in parse_rows(FIXTURE / 'items.lua')}
    assert all(resources[row['item_id']] == row['name'] for row in inventory['Adventurer'])
    assert all(row['name'] in resources.values() for row in db.data['wishlist'])


def test_demo_sets_load_from_scratch(tmp_path):
    pytest.importorskip('lupa.luajit21')
    from vanadiel_nexus.core.gearswap_reader import read_job

    windower = tmp_path / 'windower'
    job_file = windower / 'addons' / 'GearSwap' / 'data' / 'Adventurer_RDM.lua'
    job_file.parent.mkdir(parents=True)
    shutil.copyfile(FIXTURE / job_file.name, job_file)
    result = read_job(str(windower), 'Adventurer', 'RDM', appdata=str(tmp_path / 'appdata'))
    assert not result.error, result.error_details
    sets = {row.path: row for row in result.sets}
    assert set(sets) == {'sets.Idle', 'sets.FastCast', 'sets.Enfeebling', 'sets.naked'}
    assert sets['sets.Idle'].pieces['main'].name == 'Briarspell Sword'
    assert sets['sets.Enfeebling'].pieces['neck'].name == 'Starfall Torque'
