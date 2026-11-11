"""Staged swaps with pinned copies (plan A4, tasks T3/T6). Fictional gear and characters only."""
import pytest

from vanadiel_nexus.core.equipment_analysis import Selection
from vanadiel_nexus.core.equipment_matching import allocate_requirements, requirements_match
from vanadiel_nexus.core.swap_session import CopyRef, SwapRefused, SwapSession

CHAR, SERVER, T0 = 'Alice', 28, 1000.0
WARD = 8  # fictional equippable bag id


def row(item_id, augments=(), bag_id=WARD, count=1, **kw):
    return dict(item_id=item_id, augments=list(augments), bag_id=bag_id, bag='Wardrobe',
                count=count, character_key=CHAR, **kw)


def baseline():
    return Selection(slots=(
        {'slot': 'head', 'state': 'selected', 'item_id': 100, 'requirements': {}},
        {'slot': 'ring1', 'state': 'selected', 'item_id': 500, 'requirements': {}},
        {'slot': 'ring2', 'state': 'selected', 'item_id': 500, 'requirements': {}},
        {'slot': 'feet', 'state': 'empty'},
    ), bindings=(), diagnostics=())


INV = [row(100), row(101, ['STR+5']), row(102), row(500, ['MP+20']), row(500, ['MP+20', 'Acc+5']),
       row(600, ['DEX+3'])]


def session(inv=INV):
    return SwapSession(baseline(), CHAR, SERVER, T0, inv)


def pin(inv_row, snapshot=T0):
    return CopyRef.from_row(inv_row, CHAR, SERVER, snapshot)


def slots_of(s):
    return {r['slot']: r for r in s.effective_slots().slots}


# --- matcher option ---------------------------------------------------------

def test_exact_requirements_match_only_the_identical_copy():
    req = {'augments': ['MP+20'], 'exact': True, 'bag_id': WARD}
    assert requirements_match(req, row(500, ['MP+20']))
    assert not requirements_match(req, row(500, ['MP+20', 'Acc+5']))     # superset no longer matches
    assert not requirements_match(req, row(500, ['MP+20'], bag_id=9))    # other bag
    assert requirements_match({'augments': ['MP+20']}, row(500, ['MP+20', 'Acc+5']))  # default unchanged
    ranked = {'augments': [], 'exact': True, 'rank': 15, 'path': 'A'}
    assert requirements_match(ranked, row(700, rank=15, path='A'))
    assert not requirements_match(ranked, row(700, rank=20, path='A'))   # exact rank, not a minimum
    assert not requirements_match({'augments': [], 'exact': True, 'rank': None}, row(700, rank=20))


# --- staging rules ----------------------------------------------------------

def test_stage_overlays_the_baseline_and_unstage_restores_it():
    s = session()
    s.stage('head', 101, 'Fictional Cap', pin(INV[1]))
    assert slots_of(s)['head']['item_id'] == 101
    assert slots_of(s)['ring1'] == baseline().slots[1]
    s.unstage('head')
    assert slots_of(s)['head'] == baseline().slots[0]
    assert s.swaps == {}


def test_second_swap_into_a_slot_replaces_the_first():
    s = session()
    s.stage('head', 101, 'Cap A', pin(INV[1]))
    s.stage('head', 102, 'Cap B', pin(INV[2]))
    assert slots_of(s)['head']['item_id'] == 102
    assert list(s.swaps) == ['head']


def test_slot_aliases_are_canonical():
    s = session()
    s.stage('left_ring', 600, 'Ring', pin(INV[5]))
    assert 'ring1' in s.swaps


def test_undo_walks_back_in_reverse_order():
    s = session()
    s.stage('head', 101, 'Cap A', pin(INV[1]))
    s.stage('head', 102, 'Cap B', pin(INV[2]))
    s.stage('ring1', 600, 'Ring', pin(INV[5]))
    s.unstage('head')
    s.undo()
    assert s.swaps['head'].item_id == 102
    s.undo()
    assert 'ring1' not in s.swaps
    s.undo()
    assert s.swaps['head'].item_id == 101
    s.undo()
    assert s.swaps == {}
    assert not s.can_undo()
    s.undo()  # nothing left: no error


def test_same_physical_copy_cannot_fill_two_slots():
    s = session()
    s.stage('ring1', 600, 'Ring', pin(INV[5]))
    with pytest.raises(SwapRefused):
        s.stage('ring2', 600, 'Ring', pin(INV[5]))
    assert 'ring2' not in s.swaps
    # Two identical units are two physical copies.
    two = INV[:5] + [row(600, ['DEX+3'], count=2)]
    s2 = session(two)
    s2.stage('ring1', 600, 'Ring', pin(two[5]))
    s2.stage('ring2', 600, 'Ring', pin(two[5]))
    assert set(s2.swaps) == {'ring1', 'ring2'}


def test_replacing_a_slot_frees_its_copy_for_another_slot():
    s = session()
    s.stage('ring1', 600, 'Ring', pin(INV[5]))
    s.stage('ring1', 500, 'Other', pin(INV[3]))
    s.stage('ring2', 600, 'Ring', pin(INV[5]))
    assert s.swaps['ring2'].item_id == 600


def test_pin_must_come_from_this_character_server_and_snapshot():
    s = session()
    for bad in (CopyRef.from_row(INV[1], 'Bob', SERVER, T0), CopyRef.from_row(INV[1], CHAR, 5, T0),
                CopyRef.from_row(INV[1], CHAR, SERVER, T0 + 1)):
        with pytest.raises(SwapRefused):
            s.stage('head', 101, 'Cap', bad)
    with pytest.raises(SwapRefused):
        s.stage('head', 101, 'Cap', pin(row(101, ['STR+9'])))   # not in the snapshot
    with pytest.raises(SwapRefused):
        s.stage('head', 999, 'Cap', pin(INV[1]))                  # pin is a different item


def test_planned_piece_is_allowed_and_marked_planning_only():
    s = session()
    s.stage('feet', 900, 'Dream Boots', None)
    assert s.swaps['feet'].planning_only
    assert s.has_planned()
    assert slots_of(s)['feet'] == {'slot': 'feet', 'state': 'selected', 'item_id': 900, 'requirements': {}}


# --- pinned copies through the one matcher -----------------------------------

def _units(inv):
    return [r for r in inv for _ in range(r['count'])]


def test_pinned_copy_survives_a_later_ring_swap():
    """ring1 is pinned to the plain MP+20 copy; a later loose ring2 swap cannot take it."""
    s = session()
    plain, fancy = INV[3], INV[4]
    s.stage('ring1', 500, 'Fictional Ring', pin(plain))
    s.stage('ring2', 500, 'Fictional Ring', pin(fancy))
    s.unstage('ring2')                        # ring2 back to the loose baseline requirement
    s.stage('head', 102, 'Cap', pin(INV[2]))
    sel = s.effective_slots()
    alloc = allocate_requirements(sel.slots, INV, CHAR, sel.bindings, equippable_bag_ids=(WARD,))
    units = _units(INV)
    assert units[alloc['ring1']['unit']] is plain
    assert units[alloc['ring2']['unit']] is fancy
    assert alloc['ring1']['ready'] and not alloc['ring1']['ambiguous']


def test_pin_bag_becomes_a_binding():
    s = session()
    s.stage('head', 101, 'Cap', pin(INV[1]))
    assert {'slot': 'head', 'bag_id': WARD} in s.effective_slots().bindings


def test_new_snapshot_revalidates_pins_and_marks_lost_copies():
    s = session()
    s.stage('head', 101, 'Cap', pin(INV[1]))
    s.stage('ring1', 600, 'Ring', pin(INV[5]))
    moved = [r for r in INV if r['item_id'] != 600]           # the ring was sold
    s.revalidate(CHAR, SERVER, T0 + 60, moved)
    assert s.swaps['head'].pin.snapshot_time == T0 + 60
    assert not s.swaps['head'].lost
    assert s.swaps['ring1'].lost
    ring1 = slots_of(s)['ring1']
    assert ring1['state'] == 'unknown' and ring1['diagnostic'] == 'Copy no longer found'


def test_snapshot_from_another_server_loses_every_pin():
    s = session()
    s.stage('head', 101, 'Cap', pin(INV[1]))
    s.revalidate(CHAR, 5, T0 + 60, INV)
    assert s.swaps['head'].lost


def test_revalidate_marks_extra_pins_lost_when_copies_shrink():
    two = INV[:5] + [row(600, ['DEX+3'], count=2)]
    s = session(two)
    s.stage('ring1', 600, 'Ring', pin(two[5]))
    s.stage('ring2', 600, 'Ring', pin(two[5]))
    s.revalidate(CHAR, SERVER, T0 + 60, INV)                 # only one copy left
    assert sorted(sw.lost for sw in s.swaps.values()) == [False, True]


# --- rebase after apply --------------------------------------------------------

def test_rebase_makes_the_applied_swap_the_baseline_and_keeps_the_others():
    s = session()
    s.stage('head', 101, 'Cap', pin(INV[1]))
    s.stage('ring1', 600, 'Ring', pin(INV[5]))
    reread = Selection(slots=(
        {'slot': 'head', 'state': 'selected', 'item_id': 101, 'requirements': {}},
        *baseline().slots[1:]), bindings=(), diagnostics=())
    s.rebase('head', reread, T0 + 5, INV)
    assert 'head' not in s.swaps
    assert s.swaps['ring1'].item_id == 600 and not s.swaps['ring1'].lost
    assert s.swaps['ring1'].pin.snapshot_time == T0 + 5
    assert slots_of(s)['head']['item_id'] == 101
    assert not s.can_undo()


def test_rebase_refuses_a_slot_with_no_staged_swap():
    s = session()
    with pytest.raises(SwapRefused):
        s.rebase('head', baseline(), T0, INV)


# --- rebaseline on every re-read (DT6, D38/D39) ----------------------------------

def reread_with(*records, bindings=()):
    slots = {r['slot']: r for r in baseline().slots}
    slots.update({r['slot']: r for r in records})
    return Selection(tuple(slots.values()), tuple(bindings), ())


def test_rebaseline_drops_the_pasted_swap_and_keeps_the_other_with_undo():
    s = session()
    s.stage('head', 101, 'Cap', pin(INV[1]))                 # STR+5 copy
    s.stage('ring1', 600, 'Ring', pin(INV[5]))
    s.stage('feet', 102, 'Boots')                            # planned
    s.rebaseline(reread_with({'slot': 'head', 'state': 'selected', 'item_id': 101,
                              'requirements': {'augments': ['STR+5']}}), T0 + 5, INV)
    assert set(s.swaps) == {'ring1', 'feet'}
    assert s.baseline.slots[0]['item_id'] == 101
    assert s.swaps['ring1'].pin.snapshot_time == T0 + 5 and not s.swaps['ring1'].lost
    s.undo()                                                 # undoes the feet swap, not the dropped head
    assert set(s.swaps) == {'ring1'}
    s.undo()
    assert s.swaps == {}
    assert not s.can_undo()                                  # the head entries went with the dropped swap


def test_rebaseline_keeps_a_swap_when_the_lua_has_different_augments_or_bag():
    s = session()
    s.stage('head', 101, 'Cap', pin(INV[1]))
    s.rebaseline(reread_with({'slot': 'head', 'state': 'selected', 'item_id': 101,
                              'requirements': {'augments': ['STR+4']}}), T0 + 5, INV)
    assert 'head' in s.swaps
    s.record_copy('head', ['STR+5'], bag_id=WARD)            # this copy text named the bag
    s.rebaseline(reread_with({'slot': 'head', 'state': 'selected', 'item_id': 101,
                              'requirements': {'augments': ['STR+5']}}), T0 + 6, INV)
    assert 'head' in s.swaps                                 # pasted Lua has no bag yet
    s.rebaseline(reread_with({'slot': 'head', 'state': 'selected', 'item_id': 101,
                              'requirements': {'augments': ['STR+5']}},
                             bindings=[{'slot': 'head', 'bag_id': WARD}]), T0 + 7, INV)
    assert 'head' not in s.swaps


def test_rebaseline_clears_a_ranked_pin_and_a_planned_swap_on_what_lua_can_say():
    ranked = row(700, rank=15, path='A')
    s = session(INV + [ranked])
    s.stage('head', 700, 'Ranked Cap', pin(ranked))
    s.stage('ring1', 900, 'Planned Ring')
    s.rebaseline(reread_with({'slot': 'head', 'state': 'selected', 'item_id': 700, 'requirements': {}},
                             {'slot': 'ring1', 'state': 'selected', 'item_id': 900,
                              'requirements': {'augments': ['Anything+1']}}), T0 + 5, INV + [ranked])
    assert s.swaps == {}


def test_rebaseline_without_swaps_or_with_an_unrelated_slot_does_not_raise():
    s = session()
    s.rebaseline(baseline(), T0 + 5, INV)
    assert s.swaps == {} and s.snapshot_time == T0 + 5
    s.stage('ring2', 600, 'Ring', pin(INV[5], T0 + 5))
    s.rebaseline(reread_with({'slot': 'ring2', 'state': 'empty'}), T0 + 6, INV)
    assert 'ring2' in s.swaps and s.can_undo()


def test_rank_and_path_written_only_in_the_augment_text_still_pin_and_stage():
    """Real snapshots carry 'Rank 15' inside the augment text, with no rank field (rehearsal, 2026-11-11)."""
    ranked = row(25689, ['Rank 15', 'MP+80', 'Mag. Acc.+20'])
    pathed = row(25690, ['Path: A', 'DEX+10'])
    other_rank = row(25689, ['Rank 14', 'MP+80', 'Mag. Acc.+20'])
    inv = INV + [ranked, pathed, other_rank]
    copy = pin(ranked)
    assert copy.rank == 15 and copy.augments == ('MP+80', 'Mag. Acc.+20')
    assert pin(pathed).path == 'A'
    assert copy.matches(ranked) and not copy.matches(other_rank)
    s = session(inv)
    assert s.stage('body', 25689, 'Amalric Doublet +1', copy).pin == copy
    assert s.stage('legs', 25690, 'Pathed Legs', pin(pathed)).pin is not None
