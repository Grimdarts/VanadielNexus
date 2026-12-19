"""Owner 2026-12-18 (A15): rune picking lives in one place and leads Job Abilities > Runes & Wards."""

from vanadiel_nexus.core import g13_actions as g


def _groups(tmp_path, monkeypatch):
    monkeypatch.setattr(g, 'rune_cycle_available', lambda *_a, **_k: True)
    abilities = (g.AbilityEntry(id=1, name='Ignis', ability_type='Rune', targets=1, prefix='/ja'),)
    monkeypatch.setattr(g, 'load_job_abilities', lambda _w: abilities)
    monkeypatch.setattr(g, '_ability_rule', lambda _ab, _rules: ('RUN', 1, False, 'Runes & Wards'))
    tree = g.build_action_tree(str(tmp_path), main_job='RUN', sub_job='WAR', supported_features={'run'})
    return {(c.title, sg.title): [i.title for i in sg.items] for c in tree for sg in c.subgroups}


def test_next_rune_sits_beside_use_selected_rune(tmp_path, monkeypatch):
    groups = _groups(tmp_path, monkeypatch)
    runes = groups[('GearSwap Controls', 'Runes (RUN)')]
    assert runes[:2] == ['Use Selected Rune (RUN)', g.RUNE_CYCLE_TITLE]
    assert ('GearSwap Controls', 'Job Specials') not in groups


def test_runes_and_wards_starts_with_rune_picking(tmp_path, monkeypatch):
    items = _groups(tmp_path, monkeypatch)[('Job Abilities', 'Runes & Wards')]
    assert items[:3] == ['Use Selected Rune (RUN)', g.RUNE_CYCLE_TITLE, 'Select Ignis (RUN)']
    assert 'Ignis Rune (RUN)' not in items      # "use now" entries stay in GearSwap Controls only
    assert items[-1] == 'Ignis'                  # the game's own /ja entries follow, unchanged
