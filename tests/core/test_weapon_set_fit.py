"""Sets page: which subjobs a Weapon Set is offered on (framework 1.2.18, the owner 2026-12-06)."""
from types import SimpleNamespace

from vanadiel_nexus.core import set_manager
from vanadiel_nexus.core.item_res import Item


def _game():
    items = {
        1: Item(1, 'Naegling', 'naegling', 'Weapon', slots=3, skill=3),
        2: Item(2, 'Genmei Shield', 'genmei shield', 'Armor', slots=2, shield_size=1),
        3: Item(3, 'Demers. Degen +1', 'demersal degen +1', 'Weapon', slots=3, skill=3),
        4: Item(4, 'Enki Strap', 'enki strap', 'Weapon', slots=2, skill=0),
    }
    by_name = {}
    for item_id, item in items.items():
        for name in {item.en.casefold(), item.enl.casefold()}:
            by_name.setdefault(name, []).append(item_id)
    return SimpleNamespace(items=items, by_name=by_name)


def _set(keys, sub=None, subjobs=()):
    pieces = {}
    if sub is not None:
        pieces['sub'] = SimpleNamespace(name=sub, empty=sub == '')
    return SimpleNamespace(keys=list(keys), pieces=pieces, subjobs=list(subjobs))


def test_off_hand_decides_dual_wield_and_subjobs_narrow_it():
    game = _game()
    assert set_manager.weapon_set_fit(_set(('weapons', 'Naegling'), 'Genmei Shield'), game) == 'Any subjob'
    assert set_manager.weapon_set_fit(_set(('weapons', 'Staff'), 'Enki Strap'), game) == 'Any subjob'
    assert set_manager.weapon_set_fit(_set(('weapons', 'Solo'), ''), game) == 'Any subjob'
    dual = set_manager.weapon_set_fit(_set(('weapons', 'NaeglingDW'), 'Demersal Degen +1'), game)
    assert dual == 'Dual wield (/NIN, /DNC, or a job with Dual Wield)'
    assert set_manager.weapon_set_fit(_set(('weapons', 'Heal'), 'Genmei Shield', ['WHM', 'SCH']), game) == \
        'Only on /WHM, /SCH'
    assert set_manager.weapon_set_fit(_set(('engaged',), 'Demers. Degen +1'), game) == ''


def test_badge_is_short_and_empty_for_sets_that_fit_every_subjob():
    assert set_manager.weapon_set_badge('Any subjob') == ''
    assert set_manager.weapon_set_badge('') == ''
    assert set_manager.weapon_set_badge('Dual wield (/NIN, /DNC, or a job with Dual Wield)') == 'dual wield'
    assert set_manager.weapon_set_badge('Only on /SCH') == 'only on /sch'
    assert set_manager.weapon_set_badge('Dual wield, only on /NIN') == 'dual wield, only on /nin'


def test_weapon_sets_group_as_weapons_on_the_sets_page():
    assert set_manager.framework_group(['weapons', 'Magic']) == set_manager.WEAPONS
    assert set_manager.framework_group(['weapons']) is None
    assert set_manager.framework_group(['weapons', 'Magic', 'Extra']) is None
    assert set_manager.PURPOSE_ORDER.index(set_manager.WEAPONS) < set_manager.PURPOSE_ORDER.index(set_manager.OTHER)
