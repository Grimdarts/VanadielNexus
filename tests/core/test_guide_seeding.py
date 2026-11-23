"""Guide seeding (contract v1.2 §5): guide revision -> per-slot proposals -> one fill transaction. Fictional gear."""
import pytest

from vanadiel_nexus.core import guide_seeding as gs

BAGS = [{'id': 0, 'en': 'Inventory', 'equippable': True}, {'id': 8, 'en': 'Wardrobe', 'equippable': True},
        {'id': 10, 'en': 'Wardrobe 2', 'equippable': True}, {'id': 2, 'en': 'Mog Storage', 'equippable': False}]


def inv(item_id, name, bag='Wardrobe', bag_id=8, augments=''):
    return {'item_id': item_id, 'name': name, 'bag': bag, 'bag_id': bag_id, 'augments': augments, 'count': 1}


def slot(name, item_id, label, **requirements):
    return {'slot': name, 'state': 'selected', 'item_id': item_id, 'name': label, 'requirements': requirements}


GUIDE = {'label': 'Cure v2', 'slots': [slot('body', 5, 'Plainweave Coat'), slot('head', 3, 'Swiftspell Hood'),
                                       slot('ring1', 6, 'Menderglass Ring'), {'slot': 'neck', 'state': 'empty'}]}
OLDER = {'label': 'Cure v1', 'slots': [slot('ring1', 2, 'Quietglass Ring')]}


def by_slot(proposals):
    return {p.slot: p for p in proposals}


def test_owned_pieces_are_written_and_missing_ones_kept_by_default():
    coat, hood = inv(5, 'Plainweave Coat'), inv(3, 'Swiftspell Hood')
    proposals = by_slot(gs.propose(GUIDE, [coat, hood], 'Testchar', bags=BAGS))
    assert proposals['body'].status == 'owned' and proposals['body'].row is coat
    assert proposals['body'].choice == gs.WRITE
    assert proposals['ring1'].status == 'missing' and proposals['ring1'].choice == gs.KEEP
    assert proposals['ring1'].choices == (gs.KEEP, gs.UNSET)
    assert proposals['neck'].status == 'not_in_guide' and proposals['feet'].status == 'not_in_guide'
    assert sorted(gs.picks(proposals.values()), key=lambda p: p[0]) == [('body', coat), ('head', hood)]


def test_a_free_destination_offers_leave_unset_once():
    # Live check (c) 2026-11-22: a missing piece's (KEEP, UNSET) became (UNSET, UNSET), so the dropdown showed
    # "Leave unset" twice.
    proposals = by_slot(gs.for_free_destination(gs.propose(GUIDE, [], 'Testchar', bags=BAGS, fallbacks=[OLDER])))
    assert proposals['ring1'].choices == (gs.UNSET,) or proposals['ring1'].choices == (gs.UNSET, gs.FALLBACK)
    for p in proposals.values():
        assert len(p.choices) == len(set(p.choices)) and gs.KEEP not in p.choices


def test_fallback_revision_offers_an_owned_stand_in_only_when_chosen():
    ring = inv(2, 'Quietglass Ring')
    proposals = by_slot(gs.propose(GUIDE, [ring], 'Testchar', bags=BAGS, fallbacks=[OLDER]))
    ring1 = proposals['ring1']
    assert ring1.status == 'fallback' and ring1.row is ring and ring1.fallback_label == 'Cure v1'
    assert ring1.choice == gs.KEEP and gs.picks([ring1]) == []
    ring1.choice = gs.FALLBACK
    assert gs.picks([ring1]) == [('ring1', ring)]


def test_one_copy_is_never_used_for_two_slots():
    ring = inv(6, 'Menderglass Ring')
    guide = {'label': 'x', 'slots': [slot('ring1', 6, 'Menderglass Ring'), slot('ring2', 6, 'Menderglass Ring')]}
    proposals = by_slot(gs.propose(guide, [ring], 'Testchar', bags=BAGS))
    assert [proposals['ring1'].status, proposals['ring2'].status].count('owned') == 1


def test_augment_requirements_must_match():
    guide = {'label': 'x', 'slots': [slot('body', 5, 'Plainweave Coat', augments=['Enmity-5'])]}
    plain = by_slot(gs.propose(guide, [inv(5, 'Plainweave Coat')], 'Testchar', bags=BAGS))
    assert plain['body'].status == 'missing'
    augmented = by_slot(gs.propose(guide, [inv(5, 'Plainweave Coat', augments='Enmity-5')], 'Testchar', bags=BAGS))
    assert augmented['body'].status == 'owned'


def test_other_characters_rows_are_ignored():
    coat = dict(inv(5, 'Plainweave Coat'), character='Someone')
    assert by_slot(gs.propose(GUIDE, [coat], 'Testchar', bags=BAGS))['body'].status == 'missing'


def test_unset_never_writes_and_can_add_to_wishlist():
    proposals = by_slot(gs.propose(GUIDE, [], 'Testchar', bags=BAGS))
    ring1 = proposals['ring1']
    ring1.choice, ring1.wishlist = gs.UNSET, True
    assert gs.picks([ring1]) == []
    assert gs.wishlist_additions([ring1]) == [('ring1', 'Menderglass Ring', 6)]


def test_a_choice_the_slot_does_not_offer_is_rejected():
    proposal = by_slot(gs.propose(GUIDE, [], 'Testchar', bags=BAGS))['ring1']
    proposal.choice = gs.FALLBACK
    with pytest.raises(ValueError):
        gs.picks([proposal])


# ---- end to end on the RDM fixture profile (needs lupa for the trusted reader) ----------------------------

def test_fill_writes_every_owned_piece_and_new_records_in_one_transaction(tmp_path):
    pytest.importorskip('lupa')
    from tests.core import test_framework_edit as edit_tests
    from vanadiel_nexus.core import framework_edit as fe

    setup = edit_tests.setup.__wrapped__(tmp_path)
    game = edit_tests.game.__wrapped__()
    _, _, profile = setup
    coat = edit_tests.row(5, augments='Enmity-5')       # no record yet -> new record
    hood = edit_tests.row(3)                             # bare name, inserted
    ring = edit_tests.row(2)                             # replaces a local value
    guide = {'label': 'Cure v2', 'slots': [slot('body', 5, 'Plainweave Coat', augments=['Enmity-5']),
                                           slot('head', 3, 'Swiftspell Hood'), slot('ring1', 2, 'Quietglass Ring')]}
    owned = [coat, hood, ring]
    proposals = gs.propose(guide, owned, 'Testchar', bags=BAGS)
    chosen = gs.picks(proposals)
    assert sorted(s for s, _ in chosen) == ['body', 'head', 'ring1']
    windower, app, _ = setup
    plan = fe.plan_set_fill(edit_tests.job_read(profile), 'sets.midcast.Cure', chosen, owned=owned, game=game,
                            install_dir=str(app), windower_dir=str(windower), server=28, reader=edit_tests.reader)
    assert isinstance(plan, fe.EditPlan), plan
    assert plan.two_file and [r for r, _ in plan.new_records] == ['plainweaveCoat']
    assert sorted(s for s, _o, _n in plan.slots) == ['body', 'head', 'ring1']
    fe.commit(plan, str(tmp_path / 'journal'), reader=edit_tests.reader)
    cure = next(s for s in edit_tests.job_read(profile).sets if s.path == 'sets.midcast.Cure')
    assert {k: cure.pieces[k].name for k in ('body', 'head', 'ring1')} == {
        'body': 'Plainweave Coat', 'head': 'Swiftspell Hood', 'ring1': 'Quietglass Ring'}


def test_fill_refuses_as_a_whole_when_one_slot_cannot_be_written(tmp_path):
    pytest.importorskip('lupa')
    from tests.core import test_framework_edit as edit_tests
    from vanadiel_nexus.core import framework_edit as fe

    setup = edit_tests.setup.__wrapped__(tmp_path)
    game = edit_tests.game.__wrapped__()
    windower, app, profile = setup
    hood, stored = edit_tests.row(3), edit_tests.row(2, bag='Storage')
    before = (profile / 'Sets' / 'RDM.lua').read_bytes()
    plan = fe.plan_set_fill(edit_tests.job_read(profile), 'sets.midcast.Cure', [('head', hood), ('ring1', stored)],
                            owned=[hood, stored], game=game, install_dir=str(app), windower_dir=str(windower),
                            server=28, reader=edit_tests.reader)
    assert isinstance(plan, fe.Refusal) and plan.reason.startswith('ring1:')
    assert (profile / 'Sets' / 'RDM.lua').read_bytes() == before
