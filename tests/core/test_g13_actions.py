"""Unit tests for G13 action catalog, strict main/subjob filtering, search, and Contract §11 addon gating."""
import hashlib
from pathlib import Path

from vanadiel_nexus.core import g13_actions as ga
from vanadiel_nexus.core import framework_install, framework_read


def test_unpack_catalog_requires_manifest_feature_and_checks_item_resources(tmp_path):
    res = tmp_path / 'res'
    res.mkdir()
    (res / 'items.lua').write_text(
        'return {\n[5314] = {id=5314,en="Toolbag (Shihe)",category="Usable"},\n'
        '[6269] = {id=6269,en="Eminent Quiver",category="General"},\n}\n', encoding='utf-8')

    def actions(manifest):
        features = framework_read.manifest_features(manifest)
        tree = ga.build_action_tree(windower_dir=str(tmp_path), main_job='RDM', sub_job='', scope='shared',
                                    supported_features=features)
        return [a for cat in tree for group in cat.subgroups for a in group.items if a.command == 'ps.unpack']

    manifest = (Path(framework_read.payload_dir()) / 'manifest.lua').read_bytes()
    assert actions(manifest.replace(b"'unpack',", b"")) == []
    assert [a.args for a in actions(manifest)] == [('Toolbag (Shihe)',), ()]


def test_siphon_catalog_requires_supported_manifest_and_smn_main(tmp_path, monkeypatch):
    path = Path(framework_install.data_root(str(tmp_path))) / 'PlayerSystem' / 'manifest.lua'
    path.parent.mkdir(parents=True)
    bundled = (Path(framework_read.payload_dir()) / 'manifest.lua').read_bytes()

    def actions(main, sub='', scope='all'):
        tree = ga.build_action_tree(str(tmp_path), main_job=main, sub_job=sub, scope=scope)
        return [item for cat in tree for group in cat.subgroups for item in group.items if item.command == 'ps.siphon']

    old = bundled + b'\n-- older trusted fixture\n'
    monkeypatch.setitem(framework_install.PRIOR_MANIFESTS, hashlib.sha256(old).hexdigest(), '1.2.23')
    path.write_bytes(old)
    assert 'smn' in framework_read.installed_features(str(tmp_path))
    assert actions('SMN') == []

    missing_feature = bundled.replace(b"'smn',", b"")
    with monkeypatch.context() as fixture_registry:
        fixture_registry.setitem(framework_install.TRUSTED_MANIFESTS, '1.2.25',
                                 hashlib.sha256(missing_feature).hexdigest())
        path.write_bytes(missing_feature)
        assert actions('SMN') == []

    path.write_bytes(bundled)
    assert actions(None) == []
    assert actions('RDM', 'SMN', scope='sub') == []
    assert actions('SMN', scope='shared') == []
    action, = actions('SMN')
    assert (action.args, action.title, action.description) == ((), ga.SIPHON_TITLE, ga.SIPHON_TIP)

def test_maneuver_catalog_requires_trusted_126_and_pup_main(tmp_path, monkeypatch):
    path = Path(framework_install.data_root(str(tmp_path))) / 'PlayerSystem' / 'manifest.lua'
    path.parent.mkdir(parents=True)
    bundled = (Path(framework_read.payload_dir()) / 'manifest.lua').read_bytes()

    def actions(main, sub='', scope='all'):
        tree = ga.build_action_tree(str(tmp_path), main_job=main, sub_job=sub, scope=scope)
        return [item for cat in tree for group in cat.subgroups for item in group.items
                if item.command == 'ps.maneuver']

    assert actions('PUP') == []
    old = bundled + b'\n-- older trusted fixture\n'
    monkeypatch.setitem(framework_install.PRIOR_MANIFESTS, hashlib.sha256(old).hexdigest(), '1.2.25')
    path.write_bytes(old)
    assert 'pup' in framework_read.installed_features(str(tmp_path))
    assert actions('PUP') == []
    path.write_bytes(bundled + b'\n-- untrusted\n')
    assert actions('PUP') == []

    path.write_bytes(bundled)
    assert actions(None) == []
    assert actions('WAR', 'PUP', scope='sub') == []
    assert actions('PUP', scope='shared') == []
    action, = actions('PUP')
    assert (action.args, action.title, action.description) == ((), ga.MANEUVER_TITLE, ga.MANEUVER_TIP)


def test_next_rune_catalog_gates_run_main_and_subjob(tmp_path, monkeypatch):
    path = Path(framework_install.data_root(str(tmp_path))) / 'PlayerSystem' / 'manifest.lua'
    path.parent.mkdir(parents=True)
    bundled = (Path(framework_read.payload_dir()) / 'manifest.lua').read_bytes()
    old = bundled + b'\n-- older trusted fixture\n'
    monkeypatch.setitem(framework_install.PRIOR_MANIFESTS, hashlib.sha256(old).hexdigest(), '1.2.24')

    def actions(main='RUN', sub='', scope='all'):
        tree = ga.build_action_tree(str(tmp_path), main_job=main, sub_job=sub, scope=scope)
        return [item for cat in tree for group in cat.subgroups for item in group.items
                if item.command == 'run.rune.cycle' or item.label == 'Next Rune']

    assert actions() == []
    path.write_bytes(old)
    assert actions() == []
    assert actions('RDM', 'RUN', 'sub') == []
    path.write_bytes(bundled + b'\n-- untrusted\n')
    assert actions() == []

    prior = bundled + b'\n-- trusted 1.2.32 fixture\n'
    monkeypatch.setitem(framework_install.PRIOR_MANIFESTS, hashlib.sha256(prior).hexdigest(), '1.2.32')
    path.write_bytes(prior)
    assert actions()
    assert actions('RDM', 'RUN', 'sub') == []

    path.write_bytes(bundled)
    assert actions('RDM', 'WAR', 'sub') == []
    assert actions('RUN', scope='shared') == []
    # S41/S48: RDM/RUN shows Next Rune under both 'all' (grouped in Subjob (/RUN)) and 'sub' scopes.
    for choices in (actions(), actions('RDM', 'RUN', 'all'), actions('RDM', 'RUN', 'sub')):
        action, = choices
        assert (action.args, action.title, action.description) == ((), ga.RUNE_CYCLE_TITLE, ga.RUNE_CYCLE_TIP)

    rdm_run_all = ga.build_action_tree(str(tmp_path), main_job='RDM', sub_job='RUN', scope='all')
    sub_cat = next(c for c in rdm_run_all if c.id == 'cat:subjob')
    assert sub_cat.title == 'Subjob (/RUN)'
    assert any(item.command == 'run.rune.cycle' for sg in sub_cat.subgroups for item in sg.items)


EXPECTED_1_0_11_OPS = {
    'checkparam.self',
    'gearswap.validate',
    'hudtoggle.hide',
    'hudtoggle.show',
    'enemyhud.hide',
    'enemyhud.show',
    'xivpetbar.hide',
    'xivpetbar.show',
    'scoreboard.reset',
    'parse.pause',
    'parse.reset',
    'spellbook.current',
    'rolltracker.luckyinfo',
    'vanadielnexus.scan',
    'scoreboard.report.party',
    'parse.report.party',
    'announcetarget.announce',
    'treasury.lotall',
    'treasury.passall',
    'autojoin.anyone',
    'autojoin.listonly',
    'temps.buy',
    'react.facemob',
    'react.turnaround',
    'react.stoprun',
}
EXPECTED_1_0_12_PICKED_OPS = {'azuresets.load', 'homepoint.warp'}
EXPECTED_CONTRACT_OPS = EXPECTED_1_0_11_OPS | EXPECTED_1_0_12_PICKED_OPS


def _write_fake_res(windower: Path) -> str:
    res = windower / 'res'
    res.mkdir(parents=True, exist_ok=True)
    (res / 'spells.lua').write_text(
        '\n'.join([
            'return {',
            '    [4] = {id=4,en="Cure IV",levels={[3]=41,[5]=48,[7]=55,[20]=55},prefix="/magic",targets=63,type="WhiteMagic"},',
            '    [5] = {id=5,en="Cure V",levels={[3]=61},prefix="/magic",targets=63,type="WhiteMagic"},',
            '    [106] = {id=106,en="Phalanx",levels={[5]=33,[7]=77,[22]=68},prefix="/magic",targets=1,type="WhiteMagic"},',
            '    [112] = {id=112,en="Flash",levels={[3]=45,[7]=37,[22]=45},prefix="/magic",targets=32,type="WhiteMagic"},',
            '    [252] = {id=252,en="Stun",levels={[4]=45,[8]=37},prefix="/magic",targets=32,type="BlackMagic"},',
            '    [298] = {id=298,en="Ifrit",levels={[15]=1},prefix="/magic",targets=1,type="SummonerPact"},',
            '    [338] = {id=338,en="Utsusemi: Ichi",levels={[13]=12},prefix="/ninjutsu",targets=1,type="Ninjutsu"},',
            '    [340] = {id=340,en="Utsusemi: San",levels={[13]=100},prefix="/ninjutsu",targets=1,type="Ninjutsu"},',
            '    [493] = {id=493,en="Temper",levels={[5]=95,[22]=550},prefix="/magic",targets=1,type="WhiteMagic"},',
            '    [708] = {id=708,en="Subduction",levels={[16]=99},prefix="/magic",targets=32,type="BlueMagic"},',
            '    [840] = {id=840,en="Foil",levels={[22]=58},prefix="/magic",targets=1,type="WhiteMagic"},',
            '    [952] = {id=952,en="Koru-Moru",levels={[1]=1,[3]=1,[5]=1,[13]=1,[15]=1,[16]=1,[22]=1},prefix="/magic",targets=1,type="Trust"},',
            '    [999] = {id=999,en="UnusableNPC",levels={},prefix="/magic",targets=1,type="WhiteMagic"},',
            '}',
        ]),
        encoding='utf-8',
    )
    (res / 'job_abilities.lua').write_text(
        '\n'.join([
            'return {',
            '    [16] = {id=16,en="Mighty Strikes",prefix="/jobability",targets=1,type="JobAbility"},',
            '    [18] = {id=18,en="Benediction",prefix="/jobability",targets=1,type="JobAbility"},',
            '    [35] = {id=35,en="Provoke",prefix="/jobability",targets=32,type="JobAbility"},',
            '    [32] = {id=32,en="Warcry",prefix="/jobability",targets=1,type="JobAbility"},',
            '    [55] = {id=55,en="Pet commands",prefix="/pet",targets=1,type="JobAbility"},',
            '    [74] = {id=74,en="Divine Seal",prefix="/jobability",targets=1,type="JobAbility"},',
            '    [88] = {id=88,en="Assault",prefix="/pet",targets=32,type="PetCommand"},',
            '    [245] = {id=245,en="Afflatus Solace",prefix="/jobability",targets=1,type="JobAbility"},',
            '    [344] = {id=344,en="Swipe",prefix="/jobability",targets=32,type="Effusion"},',
            '    [358] = {id=358,en="Ignis",prefix="/jobability",targets=1,type="Rune"},',
            '    [366] = {id=366,en="Vallation",prefix="/jobability",targets=1,type="Ward"},',
            '    [370] = {id=370,en="Embolden",prefix="/jobability",targets=1,type="JobAbility"},',
            '    [520] = {id=520,en="Flaming Crush",prefix="/pet",targets=32,type="BloodPactRage"},',
            '    [640] = {id=640,en="Healing Breath",prefix="/pet",targets=5,type="BloodPactRage"},',
            '}',
        ]),
        encoding='utf-8',
    )
    (res / 'weapon_skills.lua').write_text(
        '\n'.join([
            'return {',
            '    [42] = {id=42,en="Savage Blade",prefix="/weaponskill",skill=3,targets=32},',
            '    [47] = {id=47,en="Expiacion",prefix="/weaponskill",skill=3,targets=32},',
            '    [57] = {id=57,en="Resolution",prefix="/weaponskill",skill=4,targets=32},',
            '    [58] = {id=58,en="Dimidiation",prefix="/weaponskill",skill=4,targets=32},',
            '    [192] = {id=192,en="Garland of Bliss",prefix="/weaponskill",skill=12,targets=32},',
            '    [144] = {id=144,en="Tachi: Fudo",prefix="/weaponskill",skill=10,targets=32},',
            '}',
        ]),
        encoding='utf-8',
    )
    (windower / 'addons' / 'checkparam').mkdir(parents=True)
    (windower / 'addons' / 'scoreboard').mkdir(parents=True)
    return str(windower)


def _titles_by_cat(categories):
    return {
        c.id: {s.title: [it.title for it in s.items] for s in c.subgroups}
        for c in categories
    }


def test_run_war_strictly_filters_spells_abilities_and_ws(tmp_path):
    wdir = _write_fake_res(tmp_path / 'Windower4')
    tree = ga.build_action_tree(wdir, main_job='RUN', sub_job='WAR', scope='sub')
    by_cat = _titles_by_cat(tree)

    # Spells: RUN WhiteMagic (including 550 JP Temper!) + Trusts, NO Ninjutsu / BlueMagic / Cure V / Stun
    spells = by_cat['cat:spells']
    assert set(spells) == {'White Magic', 'Trusts'}
    assert set(spells['White Magic']) == {'Flash', 'Foil', 'Phalanx', 'Temper'}
    assert 'Cure IV' not in spells['White Magic']

    # Job Abilities: RUN main/sub + WAR sub-eligible ONLY (no Mighty Strikes, no Benediction, no menu headers)
    jas = by_cat['cat:ja']
    assert 'Provoke' in jas['Job Abilities'] and 'Warcry' in jas['Job Abilities']
    assert 'Mighty Strikes' not in jas['Job Abilities']
    assert 'Benediction' not in jas['Job Abilities']
    assert 'Embolden' in jas['Runes & Wards'] and 'Ignis' in jas['Runes & Wards']
    assert 'Pet commands' not in str(jas)

    # Weapon Skills: Dimidiation/Resolution/Savage Blade for RUN, no Expiacion / Garland / Fudo
    ws = by_cat['cat:ws']
    assert 'Dimidiation' in ws['Great Sword'] and 'Resolution' in ws['Great Sword']
    assert 'Savage Blade' in ws['Sword']
    assert 'Expiacion' not in ws['Sword']
    assert 'Great Katana' not in ws


def test_switching_run_to_nin_subjob_reveals_utsusemi_ichi_but_not_san_jp(tmp_path):
    wdir = _write_fake_res(tmp_path / 'Windower4')
    tree = ga.build_action_tree(wdir, main_job='RUN', sub_job='NIN', scope='sub')
    by_cat = _titles_by_cat(tree)

    assert 'Ninjutsu' in by_cat['cat:spells']
    assert by_cat['cat:spells']['Ninjutsu'] == ['Utsusemi: Ichi']
    assert 'Utsusemi: San' not in by_cat['cat:spells']['Ninjutsu']
    assert 'Provoke' not in str(by_cat.get('cat:ja', {}))


def test_smn_whm_excludes_main_only_whm_and_wyvern_breaths(tmp_path):
    wdir = _write_fake_res(tmp_path / 'Windower4')
    tree = ga.build_action_tree(wdir, main_job='SMN', sub_job='WHM', scope='sub')
    by_cat = _titles_by_cat(tree)

    assert set(by_cat['cat:spells']['White Magic']) == {'Cure IV', 'Flash'}
    assert 'Cure V' not in by_cat['cat:spells']['White Magic']
    jas = by_cat['cat:ja']
    assert 'Divine Seal' in jas['Job Abilities']
    assert 'Benediction' not in jas['Job Abilities']
    assert 'Afflatus Solace' not in jas['Job Abilities']
    assert jas['Blood Pacts: Rage'] == ['Flaming Crush']
    assert 'Healing Breath' not in jas['Blood Pacts: Rage']


def test_s48_all_subjobs_scope_shows_subjob_actions_grouped_apart(tmp_path):
    """S48: under 'SMN (all subjobs)' scope with sub WHM, subjob actions show grouped under Subjob (/WHM)."""
    wdir = _write_fake_res(tmp_path / 'Windower4')
    tree = ga.build_action_tree(wdir, main_job='SMN', sub_job='WHM', scope='all')
    by_cat = _titles_by_cat(tree)

    # Main SMN actions stay in the main categories without mixing in WHM-only abilities
    assert by_cat['cat:ja']['Blood Pacts: Rage'] == ['Flaming Crush']
    assert 'Divine Seal' not in str(by_cat['cat:ja'])

    # Subjob WHM actions appear grouped under Subjob (/WHM), still excluding WHM main-only abilities
    sub_cat = next(c for c in tree if c.id == 'cat:subjob')
    assert sub_cat.title == 'Subjob (/WHM)'
    assert all(sg.badge == '/WHM' for sg in sub_cat.subgroups)
    sub_groups = by_cat['cat:subjob']
    assert set(sub_groups['Spells · White Magic']) == {'Cure IV', 'Flash'}
    assert 'Cure V' not in sub_groups['Spells · White Magic']
    assert 'Divine Seal' in sub_groups['Job Abilities · Job Abilities']
    assert 'Benediction' not in sub_groups['Job Abilities · Job Abilities']


def test_shared_scope_hides_job_specific_categories_and_specials(tmp_path):
    wdir = _write_fake_res(tmp_path / 'Windower4')
    tree = ga.build_action_tree(wdir, main_job='RUN', sub_job='WAR', scope='shared')
    ids = {c.id for c in tree}
    assert ids == {'cat:gs', 'cat:items', 'cat:party', 'cat:lgs'}
    gs_groups = {s.title for s in next(c for c in tree if c.id == 'cat:gs').subgroups}
    assert 'Job Specials' not in gs_groups

    no_mb = ga.build_action_tree(wdir, main_job='RUN', sub_job='WAR', scope='shared', include_multibox=False)
    party_cat = next(c for c in no_mb if c.id == 'cat:party')
    assert party_cat.title == 'Party'
    assert all(not it.target_character for sg in party_cat.subgroups for it in sg.items)

    lgs_cat = next(c for c in tree if c.id == 'cat:lgs')
    findall_spec = lgs_cat.subgroups[0].items[0]
    assert findall_spec.kind == 'lgs_typed_text'
    assert findall_spec.args == ('//findall ',)


def test_addon_catalog_matches_contract_operations_with_plain_language():
    catalog = ga.load_addon_catalog()
    op_ids = set()
    for addon in catalog['addons']:
        for op in addon['operations']:
            op_ids.add(op['op_id'])
            assert len(op['label']) <= 20
            assert op['title']
            assert op['desc']
            assert 'lua c' not in op['desc'].lower()
            assert '[op:' not in op['desc'].lower()
            assert 'status' not in op

    assert op_ids == EXPECTED_CONTRACT_OPS
    for forbidden in (
        'aecho.reload',
        'anchor.status',
        'autocontrol.equip_default',
        'azuresets.spellset_cleave',
        'homepoints.port_jeuno_1',
        'craft.pause',
        'findall.help',
        'organizer.tidy',
        'gearswap.reload',
    ):
        assert forbidden not in op_ids


def test_picked_addon_readers_reread_live_xml11_and_homepoints_and_gate_manifest(tmp_path):
    windower = tmp_path / 'Windower4'
    wdir = _write_fake_res(windower)

    az_data = windower / 'addons' / 'azuresets' / 'data'
    az_data.mkdir(parents=True)
    az_xml = az_data / 'settings.xml'
    az_xml.write_text(
        '<?xml version="1.1" ?>\n'
        '<settings>\n'
        '  <global>\n'
        '    <spellsets>\n'
        '      <melee><slot01>cocoon</slot01></melee>\n'
        '      <aoe><slot01>subduction</slot01></aoe>\n'
        '    </spellsets>\n'
        '  </global>\n'
        '</settings>\n',
        encoding='utf-8',
    )

    hp_dir = windower / 'addons' / 'Homepoints'
    hp_dir.mkdir(parents=True)
    hp_map = hp_dir / 'map.lua'
    hp_map.write_text(
        'return {\n'
        '  ["Port Jeuno #1"] = {Option=2,Index=37},\n'
        '  ["Southern San d\\\'Oria 1"] = {Option=2,Index=0},\n'
        '  ["Southern San d\\\'Oria \\[S\\] 1"] = {Option=2,Index=68},\n'
        '  ["Bad;Inject"] = {Option=2,Index=99},\n'
        '}\n',
        encoding='utf-8',
    )

    # 1.0.11 manifest does NOT declare azuresets.load / homepoint.warp -> never offered
    tree_1011 = ga.build_action_tree(
        wdir, main_job='BLU', sub_job='WAR', scope='shared',
        supported_addon_ops=EXPECTED_1_0_11_OPS,
    )
    addons_1011 = next(c for c in tree_1011 if c.id == 'cat:addons')
    assert 'AzureSets' not in {s.title for s in addons_1011.subgroups}
    assert 'Homepoints' not in {s.title for s in addons_1011.subgroups}

    # 1.0.12 manifest declares picked ops -> live lists appear immediately (including [S] zones)
    ops_1012 = EXPECTED_1_0_11_OPS | EXPECTED_1_0_12_PICKED_OPS
    tree_1012 = ga.build_action_tree(
        wdir, main_job='BLU', sub_job='WAR', scope='shared',
        supported_addon_ops=ops_1012,
    )
    addons_1012 = next(c for c in tree_1012 if c.id == 'cat:addons')
    by_name = {s.title: s for s in addons_1012.subgroups}
    assert [it.args for it in by_name['AzureSets'].items] == [
        ('azuresets.load', 'aoe'),
        ('azuresets.load', 'melee'),
    ]
    assert [it.args for it in by_name['Homepoints'].items] == [
        ('homepoint.warp', 'Port Jeuno #1'),
        ('homepoint.warp', "Southern San d'Oria 1"),
        ('homepoint.warp', "Southern San d'Oria [S] 1"),
    ]

    # Updating XML on disk is picked up on next read with zero cache staleness, and missing set flags 'not found'
    az_xml.write_text(
        '<?xml version="1.1" ?>\n'
        '<settings><global><spellsets><ambu><slot01>cocoon</slot01></ambu></spellsets></global></settings>\n',
        encoding='utf-8',
    )
    assert ga.read_azuresets_spellsets(wdir) == ['ambu']
    ok_live, _ = ga.check_action_eligibility(
        {'command': 'addon', 'args': ['azuresets.load', 'ambu']},
        wdir, main_job='BLU', sub_job='WAR', supported_addon_ops=ops_1012,
    )
    ok_missing, reason_missing = ga.check_action_eligibility(
        {'command': 'addon', 'args': ['azuresets.load', 'melee']},
        wdir, main_job='BLU', sub_job='WAR', supported_addon_ops=ops_1012,
    )
    assert ok_live is True
    assert ok_missing is False and 'not found' in reason_missing.lower()


def test_build_action_tree_gates_addons_strictly_by_manifest_supported_ops(tmp_path):
    wdir = _write_fake_res(tmp_path / 'Windower4')

    # None or empty set -> Addons category omitted completely
    for empty_ops in (None, set()):
        tree_empty = ga.build_action_tree(
            wdir, main_job='BLU', sub_job='WAR', scope='shared',
            supported_addon_ops=empty_ops,
        )
        assert 'cat:addons' not in {c.id for c in tree_empty}

    # Exact subset including 3-segment IDs + a forward-compatible manifest ID
    subset = {'checkparam.self', 'scoreboard.report.party', 'parse.report.party', 'temps.buy', 'customaddon.ping_check'}
    all_tree = ga.build_action_tree(
        wdir, main_job='BLU', sub_job='WAR', scope='shared',
        supported_addon_ops=subset,
    )
    addons_cat = next(c for c in all_tree if c.id == 'cat:addons')
    by_name = {s.title: s for s in addons_cat.subgroups}
    assert set(by_name) == {'CheckParam', 'Customaddon', 'Parse', 'Scoreboard', 'Temps'}
    assert [it.args[0] for it in by_name['Scoreboard'].items] == ['scoreboard.report.party']
    assert [it.args[0] for it in by_name['Parse'].items] == ['parse.report.party']
    assert [it.args[0] for it in by_name['Customaddon'].items] == ['customaddon.ping_check']

    cp_op = by_name['CheckParam'].items[0]
    assert cp_op.command == 'addon'
    assert cp_op.args == ('checkparam.self',)
    assert cp_op.supports_multibox is False
    assert cp_op.supports_target is False
    assert cp_op.addon_status == 'supported'
    assert cp_op.addon_installed is True
    assert '[op:' not in cp_op.description

    # Installed-only filter leaves only checkparam & scoreboard
    inst_tree = ga.build_action_tree(
        wdir, main_job='BLU', sub_job='WAR', scope='shared',
        installed_addons_only=True,
        supported_addon_ops=subset,
    )
    inst_addons = next(c for c in inst_tree if c.id == 'cat:addons')
    assert [s.title for s in inst_addons.subgroups] == ['CheckParam', 'Scoreboard']


def test_filter_action_tree_matches_across_subgroups_and_categories(tmp_path):
    wdir = _write_fake_res(tmp_path / 'Windower4')
    tree = ga.build_action_tree(
        wdir, main_job='RUN', sub_job='WAR', scope='sub',
        supported_addon_ops={'checkparam.self'},
    )
    hits = ga.filter_action_tree(tree, 'checkparam')
    assert [c.id for c in hits] == ['cat:addons']
    assert [s.title for s in hits[0].subgroups] == ['CheckParam']

    rune_hits = ga.filter_action_tree(tree, 'ignis')
    assert {c.id for c in rune_hits} == {'cat:gs', 'cat:ja'}


def test_check_action_eligibility_flags_cross_job_and_fails_closed_for_addons(tmp_path):
    wdir = _write_fake_res(tmp_path / 'Windower4')
    ok, _ = ga.check_action_eligibility(
        {'command': 'ma', 'args': ['Foil']}, wdir, main_job='RUN', sub_job='WAR',
    )
    assert ok is True

    ok_nin, msg_nin = ga.check_action_eligibility(
        {'command': 'ma', 'args': ['Utsusemi: Ichi']}, wdir, main_job='RUN', sub_job='WAR',
    )
    assert ok_nin is False and 'RUN/WAR' in msg_nin

    # Remote action (target_character != '@all') is checked by recipient runtime, not sender
    ok_remote, _ = ga.check_action_eligibility(
        {'command': 'ma', 'args': ['Subduction'], 'target_character': 'Altname'},
        wdir, main_job='RUN', sub_job='WAR',
    )
    assert ok_remote is True

    # Addon ops fail closed when supported_addon_ops is None or omits the op ID
    for ops in (None, set(), {'treasury.lotall'}):
        ok_addon, msg_addon = ga.check_action_eligibility(
            {'command': 'addon', 'args': ['checkparam.self']},
            wdir, main_job='RUN', sub_job='WAR', supported_addon_ops=ops,
        )
        assert ok_addon is False and 'framework' in msg_addon.lower()

    # Addon ops reject any target_character (local only)
    for target in ('Altname', '@others', '@all'):
        ok_tgt, msg_tgt = ga.check_action_eligibility(
            {'command': 'addon', 'args': ['checkparam.self'], 'target_character': target},
            wdir, main_job='RUN', sub_job='WAR', supported_addon_ops={'checkparam.self'},
        )
        assert ok_tgt is False and 'this character only' in msg_tgt.lower()


def test_unpack_suggestions_put_owned_containers_before_other_examples(monkeypatch):
    from vanadiel_nexus.core import g13_actions, item_res

    items = {i: item_res.Item(i, name, category=category) for i, name, category in (
        (5363, 'Bullet Pouch', 'Usable'), (5314, 'Toolbag (Shihe)', 'Usable'),
        (1, 'Toolbag (Cho)', 'Usable'), (2, 'Sup. Sh. Pouch', 'Usable'),
        (3, 'Trump Card Case', 'Usable'), (4, 'Echo Drops', 'Usable'),
        (5, 'Leather Pouch', 'General'),
    )}
    monkeypatch.setattr(item_res, 'all_items', lambda _: items)
    assert g13_actions.unpack_item_names('fake') == ('Bullet Pouch', 'Toolbag (Shihe)')
    scan = [{'item_id': i} for i in (1, 2, 3, 4, 5, 5314, 5314)]
    assert g13_actions.unpack_item_names('fake', scan) == (
        'Sup. Sh. Pouch', 'Toolbag (Cho)', 'Toolbag (Shihe)', 'Trump Card Case', 'Bullet Pouch',
    )
