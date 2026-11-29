"""UI tests for the polished Skillchain Calculator page (LC-31..LC-35)."""
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QLabel

from vanadiel_nexus.core.skillchain_party import PartyCatalog, PartyMember
from vanadiel_nexus.ui.pages.skillchains import SkillchainsPage, _RouteCard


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


def test_skillchains_page_shows_flat_routes_and_burst_elements(qtbot, tmp_path):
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
    items = [page.route_list.itemAt(i).widget() for i in range(page.route_list.count() - 1)]
    heading = next(i for i, item in enumerate(items) if isinstance(item, QLabel) and item.text().startswith('Light ·'))
    assert 'Lv. 3' in items[heading].text()
    card = items[heading + 1]
    assert isinstance(card, _RouteCard)
    flow, burst = card.findChildren(QLabel)
    assert flow.text() == '<b>Last Stand</b> (BangBang) → <b>Savage Blade</b> (Savage-Rawr) ⇒ <b>Light</b>'
    assert burst.text() == 'Magic burst: Fire, Wind, Lightning, Light'

    page.steps.setValue(3)
    assert page.route_list.count() == 1
