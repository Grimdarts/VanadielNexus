"""Builds resources/jse_armor.json (S11) from Windower's res/items.lua.

    py -3 tools/build_jse_armor.py [Windower folder]

Every job has three reforged armour lines (Artifact, Relic, Empyrean), five pieces each, and every tier
(NQ, +1 ... +4) is its own item (two for DNC head and body: one per race). The game's long names are not consistent between tiers ("heathen's flanchards +3",
"laksamana tricorne +4" vs "laksamana's gants +4", "runeist bottes" vs "runeist boots +4"), so the app never matches
by name: this tool works out the item IDs once and the app matches scan rows by ID.

How a piece is recognised: armour usable by exactly one job, level 99, item level 109 or more, in one of the five
armour slots. Its set is the first word of its long name without "'s" (atrophy, vitiation, lethargy). The NQ items
show which three sets a job has; within a job the set with the lowest NQ item IDs is Relic, the next Empyrean and
the highest Artifact (true for all 22 jobs in the game's numbering).
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vanadiel_nexus.core import item_res  # noqa: E402
from vanadiel_nexus.core.jse_armor import JOBS, SLOTS, TIERS  # noqa: E402

SLOT_BITS = {16: 'Head', 32: 'Body', 64: 'Hands', 128: 'Legs', 256: 'Feet'}
TIER_RE = re.compile(r'^(.*?)\s*\+(\d)$')


def set_word(enl: str) -> str:
    word = enl.split(' ', 1)[0]
    return word[:-2] if word.endswith("'s") else word


def display(enl: str) -> str:
    return ' '.join(w[:1].upper() + w[1:] for w in enl.split(' '))


def build(windower_dir: str) -> tuple[dict, list]:
    items = item_res.items(windower_dir)
    # (job, slot, set word) -> {tier: item}
    pieces = defaultdict(dict)
    for it in items.values():
        if it.category != 'Armor' or not it.enl or it.slots not in SLOT_BITS:
            continue
        if (it.level or 0) != 99 or (it.item_level or 0) < 109:
            continue
        job_bits = it.jobs or 0
        if job_bits & (job_bits - 1) or not job_bits:
            continue  # more than one job: not JSE
        index = job_bits.bit_length() - 1
        if not 1 <= index <= len(JOBS):
            continue
        # The tier comes from the short name: the long name of Spae. Gloves +4 is just "spaekona's gloves".
        match = TIER_RE.match(it.en or '') or TIER_RE.match(it.enl)
        tier = int(match[2]) if match else 0
        key = (JOBS[index - 1], SLOT_BITS[it.slots], set_word(it.enl))
        pieces[key].setdefault(tier, []).append(it)  # DNC head/body: one item per race, same tier

    result, problems = {}, []
    for job in JOBS:
        sets = defaultdict(dict)  # set word -> slot -> {tier: item}
        for (j, slot, word), tiers in pieces.items():
            if j == job and 0 in tiers and 3 in tiers:  # an upgrade line goes to +3 at least (Ratri, Mousai... don't)
                sets[word][slot] = tiers
        if len(sets) != 3:
            problems.append(f'{job}: expected 3 armour sets, found {sorted(sets)}')
            continue
        order = sorted(sets, key=lambda w: min(t[0][0].id for t in sets[w].values()))
        job_out = {}
        for set_name, word in zip(('Relic', 'Empyrean', 'AF'), order):
            set_out = {}
            for slot in SLOTS:
                tiers = sets[word].get(slot)
                if not tiers:
                    problems.append(f'{job} {set_name} {slot}: no item found')
                    continue
                top = 3 if set_name == 'Empyrean' else 4
                missing = [TIERS[t] for t in range(top + 1) if t not in tiers]
                if missing:
                    problems.append(f'{job} {set_name} {slot} ({display(tiers[0][0].enl)}): no {", ".join(missing)} '
                                    f'in this res/items.lua')
                set_out[slot] = {'name': display(tiers[0][0].enl),
                                 'ids': {TIERS[t]: sorted(i.id for i in tiers[t]) for t in sorted(tiers) if t <= top}}
            job_out[set_name] = set_out
        result[job] = {name: job_out[name] for name in ('AF', 'Relic', 'Empyrean')}
    return result, problems


def main() -> None:
    windower = sys.argv[1] if len(sys.argv) > 1 else str(Path.home() / 'Games' / 'Windower4')
    jobs, problems = build(windower)
    out = ROOT / 'vanadiel_nexus' / 'resources' / 'jse_armor.json'
    payload = {'about': 'Reforged Artifact, Relic and Empyrean armour item IDs by job, set, slot and tier. '
                        'Built by tools/build_jse_armor.py from Windower res/items.lua.',
               'jobs': jobs}
    out.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'Wrote {out} ({sum(len(s) for j in jobs.values() for s in j.values())} pieces)')
    for line in problems:
        print('  ' + line)


if __name__ == '__main__':
    main()
