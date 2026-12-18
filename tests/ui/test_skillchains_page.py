"""UI tests for the polished Skillchain Calculator page (LC-31..LC-35)."""
from PySide6.QtCore import QObject, Signal

from vanadiel_nexus.core.skillchain_party import PartyCatalog, PartyMember
from vanadiel_nexus.ui.pages.skillchains import SkillchainsPage, _ELEMENT_COLORS, _SKILLCHAIN_COLORS


class _StubCtx(QObject):
    windower_changed = Signal(str)

    def __init__(self, windower_dir: str):
        super().__init__()
        self.windower_dir = windower_dir


def _seed_windower(tmp_path):
    res = tmp_path / 'res'
    res.mkdir()
    (res / 'jobs.lua').write_text(
        '[5] = {id=5,en="Red Mage",ens="RDM"},\n'
        '[17] = {id=17,en="Corsair",ens="COR"},\n',
        encoding='utf-8',
    )
    (res / 'weapon_skills.lua').write_text(
        '[42] = {id=42,en="Savage Blade",prefix="/weaponskill",skill=3,skillchain_a="Fragmentation",skillchain_b="Scission"},\n'
        '[221] = {id=221,en="Last Stand",prefix="/weaponskill",skill=26,skillchain_a="Fusion",skillchain_b="Reverberation"},\n',
        encoding='utf-8',
    )
    (res / 'items.lua').write_text(
        '[21621] = {id=21621,en="Naegling",category="Weapon",skill=3,jobs=32,level=99,slots=3},\n'
        '[21485] = {id=21485,en="Fomalhaut",category="Weapon",skill=26,jobs=131072,level=99,slots=4},\n',
        encoding='utf-8',
    )
    return str(tmp_path)


def test_skillchains_page_shows_flow_summary_and_color_tokens(qtbot, tmp_path):
    windower = _seed_windower(tmp_path)
    page = SkillchainsPage(_StubCtx(windower))
    qtbot.addWidget(page)
    page.show()

    assert page.party_count.text() == '0 / 6'
    assert page.party_empty.isVisibleTo(page)
    assert not page.party.isVisibleTo(page)

    page.catalog = PartyCatalog(windower)
    page.members = [
        PartyMember('BangBang', 17, 99, (21485,), (221,)),
        PartyMember('Savage-Rawr', 5, 99, (21621,), (42,)),
    ]
    page.party.addItem('BangBang · COR · Fomalhaut · 1 action')
    page.party.addItem('Savage-Rawr · RDM · Naegling · 1 action')
    page._update_buttons()

    assert page.party_count.text() == '2 / 6'
    assert not page.party_empty.isVisibleTo(page)
    assert page.party.isVisibleTo(page)

    page.steps.setValue(2)
    page._search()
    assert len(page.outcome_cards) >= 1
    light_card = next(c for c in page.outcome_cards if c.outcome == 'Light')
    assert light_card.tier == 'Lv. 3'
    assert 'Lv. 3' in light_card.outcome_badge.text()
    assert 'Fire, Wind, Lightning, Light' in light_card.summary_label.text()
    assert light_card.is_expanded()

    lane = light_card.lanes[0]
    assert len(lane.step_cards) == 2
    assert len(lane.connectors) == 1
    assert lane.connectors[0].result_name == 'Light'
    assert 'Step 1' in lane.step_cards[0].meta_label.text()
    assert 'Step 2' in lane.step_cards[1].meta_label.text()
    assert lane.outcome_pill.text() == 'Light (Lv. 3)'
    assert [p.text() for p in lane.burst_pills] == ['Fire', 'Wind', 'Lightning', 'Light']

    # P14: sequence reads strictly left to right on screen (Step 1 -> connector -> Step 2 -> outcome)
    page.resize(1280, 800)
    qtbot.wait(30)
    x_step1 = lane.step_cards[0].geometry().x()
    x_conn = lane.connectors[0].geometry().x()
    x_step2 = lane.step_cards[1].geometry().x()
    x_out = lane.outcome_pill.geometry().x()
    assert x_step1 < x_conn < x_step2 < x_out

    # Collapse / Expand all controls toggle every outcome card cleanly
    page.collapse_routes_btn.click()
    assert not light_card.is_expanded()
    page.expand_routes_btn.click()
    assert light_card.is_expanded()

    assert 'Light' in _SKILLCHAIN_COLORS
    for element in ('Fire', 'Ice', 'Wind', 'Earth', 'Lightning', 'Water', 'Light', 'Dark'):
        assert element in _ELEMENT_COLORS
