"""Builds resources/prema_weapons.json (S11) from Windower's res/items.lua.

    py -3 tools/build_prema_weapons.py [Windower folder]

The game's item list has no "Relic / Mythic / Empyrean..." field, so the weapon names are listed here by hand
(they are game facts). Everything else comes from the item list: each weapon has one item per stage (Relic, Mythic
and Empyrean go 75, 80 ... 99, then item level 119), and its jobs come from the item's own job list.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vanadiel_nexus.core import item_res  # noqa: E402
from vanadiel_nexus.core.jse_armor import JOBS  # noqa: E402

WEAPONS = {
    'Relic': ['Spharai', 'Mandau', 'Excalibur', 'Ragnarok', 'Guttler', 'Bravura', 'Apocalypse', 'Gungnir', 'Kikoku',
              'Amanomurakumo', 'Mjollnir', 'Claustrum', 'Annihilator', 'Gjallarhorn', 'Yoichinoyumi', 'Aegis'],
    'Mythic': ['Conqueror', 'Glanzfaust', 'Yagrush', 'Laevateinn', 'Murgleis', 'Vajra', 'Burtgang', 'Liberator',
               'Aymur', 'Carnwenhan', 'Gastraphetes', 'Kogarasumaru', 'Nagi', 'Ryunohige', 'Nirvana', 'Tizona',
               'Death Penalty', 'Kenkonken', 'Terpsichore', 'Tupsimati'],
    'Empyrean': ['Verethragna', 'Twashtar', 'Almace', 'Caladbolg', 'Farsha', 'Ukonvasara', 'Redemption',
                 'Rhongomiant', 'Kannagi', 'Masamune', 'Gambanteinn', 'Hvergelmir', 'Daurdabla', 'Gandiva',
                 'Armageddon', 'Ochain'],
    'Aeonic': ['Godhands', 'Aeneas', 'Sequence', 'Lionheart', 'Tri-edge', 'Chango', 'Anguta', 'Trishula',
               'Heishi Shorinken', 'Dojikiri Yasutsuna', 'Tishtrya', 'Khatvanga', 'Fail-Not', 'Fomalhaut',
               'Srivatsa', 'Marsyas'],
    'Ergon': ['Idris', 'Epeolatry'],
    'Prime': ['Caliburnus', 'Mpu Gandring', 'Helheim', 'Spalirisos', 'Varga Purnikawa', 'Dokoku', 'Gae Buide', 'Earp',
              'Opashoro', 'Pinaka', 'Lorg Mor', 'Foenaria', 'Kusanagi', 'Laphria'],  # 14: one per weapon skill
}


def stage(item) -> str:
    return f'Item level {item.item_level}' if (item.item_level or 0) >= 100 else f'Level {item.level}'


def build(windower_dir: str) -> tuple[list, list]:
    by_name = {}
    for it in item_res.items(windower_dir).values():
        if it.category in ('Weapon', 'Armor') and it.en:
            by_name.setdefault(it.en.casefold(), []).append(it)
    out, problems = [], []
    for kind, names in WEAPONS.items():
        for name in names:
            found = sorted(by_name.get(name.casefold(), []), key=lambda i: ((i.item_level or 0), i.level or 0, i.id))
            if not found:
                problems.append(f'{kind} {name}: not in this res/items.lua')
                continue
            bits = 0
            for it in found:
                bits |= it.jobs or 0
            out.append({'name': name, 'type': kind,
                        'jobs': [job for n, job in enumerate(JOBS, 1) if bits & (1 << n)],
                        'stages': [[it.id, stage(it)] for it in found]})
    return out, problems


def main() -> None:
    windower = sys.argv[1] if len(sys.argv) > 1 else str(Path.home() / 'Games' / 'Windower4')
    weapons, problems = build(windower)
    path = ROOT / 'vanadiel_nexus' / 'resources' / 'prema_weapons.json'
    payload = {'about': 'Relic, Mythic, Empyrean, Aeonic, Ergon and Prime weapons: item IDs per stage and the jobs '
                        'that can use them. Built by tools/build_prema_weapons.py from Windower res/items.lua.',
               'weapons': weapons}
    path.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'Wrote {path} ({len(weapons)} weapons)')
    for line in problems:
        print('  ' + line)


if __name__ == '__main__':
    main()
