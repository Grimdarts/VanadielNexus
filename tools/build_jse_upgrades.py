"""Build the S14 resource and its offline item fixture from the checked-in source records.

    py -3 tools/build_jse_upgrades.py [Windower folder]

Source files use a reforged tier as a selector, or a Windower item name for
legacy armour. A recipe can supply how, where, materials (name and need),
costs, and condition. Keep inaccessible recipes marked check in the source.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from build_jse_armor import display  # noqa: E402
from vanadiel_nexus.core import item_res, jse_armor  # noqa: E402

RESOURCES = ROOT / 'vanadiel_nexus' / 'resources'
SOURCES = ROOT / 'docs' / 'jse-upgrades'
WIKI = 'https://www.bg-wiki.com/ffxi/'
ABOUT = ('Upgrade stages for Artifact, Relic and Empyrean armour, by job, set and slot. '
         'Built by tools/build_jse_upgrades.py from BG-Wiki; item IDs from Windower res/items.lua.')


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_json(path, data):
    with path.open('w', encoding='utf-8', newline='\n') as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write('\n')


def item_index(items):
    names = defaultdict(set)
    for item in items.values():
        for name in (item.en, item.enl):
            if name:
                names[name.casefold()].add(item.id)
    return names


def select_item(ids, items, selector, races=None):
    matches = [items[item_id] for item_id in ids
               if races is None or items[item_id].races == races]
    if len(matches) != 1:
        raise ValueError(f'Expected one item for {selector!r}, got {[item.id for item in matches]}')
    return matches[0]


def build_piece(piece, records, items, names, used_ids):
    def resolve(selector):
        # DNC variants have identical names and distinct Windower race masks.
        if isinstance(selector, dict):
            reference = selector.get('tier') or selector['name']
            races = selector['races']
        else:
            reference, races = selector, None
        if reference in piece['ids']:
            return select_item(piece['ids'][reference], items, selector, races), reference
        return select_item(names.get(reference.casefold(), ()), items, selector, races), 'old'

    stages = []
    for record in records:
        item, tier = resolve(record['result'])
        needs = resolve(record['needs'])[0] if 'needs' in record else None
        recipe_materials = []
        for row in record.get('materials', []):
            material_name = row['name']
            material = select_item(names.get(material_name.casefold(), ()), items, material_name)
            recipe_materials.append({'name': material.en, 'item_id': material.id, 'need': row['need']})
            used_ids.add(material.id)

        name = display(item.enl or item.en)
        if tier.startswith('+') and not name.endswith(tier):
            name = f'{name} {tier}'
        used_ids.add(item.id)
        if needs:
            used_ids.add(needs.id)

        stages.append({
            'step': record['step'],
            'result': {'name': name, 'item_id': item.id, 'tier': tier},
            'needs_item_id': needs.id if needs else None,
            'how': record.get('how', ''),
            'where': record.get('where', ''),
            'materials': recipe_materials,
            'costs': record.get('costs', []),
            'condition': record.get('condition', ''),
            'source': WIKI + record['page'],
            'check': record['check'],
            'note': record.get('note', ''),
        })
    return {'base_name': piece['name'], 'stages': stages}


def build(windower_dir, built):
    items = item_res.all_items(windower_dir)
    if not items:
        raise ValueError(f'No items loaded from {windower_dir}')
    names = item_index(items)
    catalog = jse_armor.catalog()
    used_ids = set()
    jobs = {}
    for path in sorted(SOURCES.glob('stages-*.json')):
        source = read_json(path)
        job = source['job']
        if job in jobs:
            raise ValueError(f'Duplicate source for {job}')
        jobs[job] = {
            set_name: {
                slot: build_piece(catalog[job][set_name][slot], records, items, names, used_ids)
                for slot, records in slots.items()
            }
            for set_name, slots in source['sets'].items()
        }

    fixture = {
        str(item_id): {'en': items[item_id].en, 'enl': items[item_id].enl}
        for item_id in sorted(used_ids)
    }
    return {'about': ABOUT, 'built': built, 'jobs': jobs}, fixture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('windower_dir', nargs='?', type=Path, default=Path.home() / 'Games' / 'Windower4')
    parser.add_argument('--built', default='2026-12-10', help='Date of this source batch')
    args = parser.parse_args()
    payload, fixture = build(str(args.windower_dir), args.built)
    write_json(RESOURCES / 'jse_upgrades.json', payload)
    write_json(SOURCES / 'windower-items.json', fixture)
    for job, sets in payload['jobs'].items():
        flagged = sum(stage['check'] for slots in sets.values()
                      for piece in slots.values() for stage in piece['stages'])
        print(f'{job}: {flagged} stages need checking')


if __name__ == '__main__':
    main()
