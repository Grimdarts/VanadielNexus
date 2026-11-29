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
    assert page.results.topLevelItemCount() >= 1
    light_group = next(
        page.results.topLevelItem(i)
        for i in range(page.results.topLevelItemCount())
        if page.results.topLevelItem(i).text(0) == 'Light'
    )
    assert 'Lv. 3' in light_group.text(1)
    assert light_group.text(2) == 'Light'
    assert light_group.text(3) == 'Fire, Wind, Lightning, Light'

    first_route = light_group.child(0)
    assert ' → ' in first_route.text(1)
    assert first_route.text(2) == 'Light'
    assert first_route.child(0).text(0) == 'Step 1'
    assert first_route.child(0).text(2) == 'Opener'
    assert 'Light' in _SKILLCHAIN_COLORS
    for element in ('Fire', 'Ice', 'Wind', 'Earth', 'Lightning', 'Water', 'Light', 'Dark'):
        assert element in _ELEMENT_COLORS
