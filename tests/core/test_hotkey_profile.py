"""LC-47 H1: Nexus hotkeys file model, key rules, wording, conflicts and the safe save path."""
from pathlib import Path

import pytest

from vanadiel_nexus.core import hotkey_profile as hp

# Same shape as a real player file: header comment, shared keys, one job-only key.
SAMPLE = b"""-- My profile bindings.
return {
    schema = 1, kind = 'hotkeys',
    shared = {
        ['^%e'] = {command = 'item', args = {'Echo Drops', '<me>'}},
        ['^%w'] = {command = 'ps.ring', args = {'Warp Ring'}},
        ['@%k'] = {command = 'ps.toggle', args = {'kiting'}},
        ['%f12'] = {command = 'ps.cycle', args = {'idle'}},
        ['!%f12'] = {command = 'ps.overlay'},
    },
    jobs = {
        SCH = {
            ['^%`'] = {command = 'ma', args = {'Stun', '<t>'}},
        },
    },
}
"""


# ---- key rules ----

@pytest.mark.parametrize('raw,norm', [
    ('^%e', '^%e'), ('%^e', '^%e'), ('%!f12', '!%f12'), ('~^@a', '^@~a'), ('numpad5', 'numpad5'),
    ('^%`', '^%`'), ('pagedown', 'pagedown'), ('f1', 'f1'),
])
def test_normalize_matches_framework_order(raw, norm):
    assert hp.normalize_chord(raw) == norm


@pytest.mark.parametrize('raw', ['^^e', 'E', '^[', ';', 'f13', 'f01', "'", '/', '^', '', None, 'numpad10'])
def test_normalize_refuses_what_the_framework_refuses(raw):
    assert hp.normalize_chord(raw) is None


def test_make_chord_always_adds_chat_guard_and_refuses_unbindable_keys():
    assert hp.make_chord({'ctrl'}, 'e') == '^%e'
    assert hp.make_chord({'alt', 'shift'}, 'f9') == '!~%f9'
    assert hp.make_chord((), 'f12') == '%f12'
    assert hp.make_chord({'ctrl'}, '[') is None
    assert hp.make_chord({'hyper'}, 'e') is None


def test_display_and_scanner_forms():
    assert hp.chord_display('^%e') == 'Ctrl+E'
    assert hp.chord_display('!~%f9') == 'Alt+Shift+F9'
    assert hp.chord_display('%numpad5') == 'Num 5'
    assert hp.chord_display('^%pageup') == 'Ctrl+PgUp'
    assert hp.chord_norm_key('^%e') == 'CTRL+E'
    assert hp.chord_norm_key('!%f12') == 'ALT+F12'
    assert hp.chord_norm_key('%delete') == 'DELETE'
    p = hp.chord_parts('@~%k')
    assert p.modifiers == {'win', 'shift'} and p.key == 'k' and p.chat_guard


def test_key_supported_covers_keyboard_layout_names():
    for name in ('a', '7', '-', '=', '`', 'f12', 'numpad.', 'numpadenter', 'space', 'escape', 'end'):
        assert hp.key_supported(name), name
    for name in ('[', ']', '\\', ';', "'", ',', '.', '/', 'capslock', 'f13', 'A'):
        assert not hp.key_supported(name), name


# ---- reading and writing ----

def test_parse_reads_shared_jobs_and_header():
    doc = hp.parse_hotkeys(SAMPLE)
    assert doc.header == '-- My profile bindings.\n'
    assert doc.shared['^%e'] == hp.HotkeyEntry('item', ('Echo Drops', '<me>'))
    assert doc.shared['!%f12'] == hp.HotkeyEntry('ps.overlay')
    assert doc.jobs['SCH']['^%`'] == hp.HotkeyEntry('ma', ('Stun', '<t>'))


def test_render_round_trips_and_keeps_bom_and_crlf():
    doc = hp.parse_hotkeys(SAMPLE)
    out = hp.render_hotkeys(doc)
    assert hp.parse_hotkeys(out).same_bindings(doc)
    assert out.startswith(b'-- My profile bindings.\nreturn {')
    crlf = b'\xef\xbb\xbf' + SAMPLE.replace(b'\n', b'\r\n')
    again = hp.render_hotkeys(hp.parse_hotkeys(crlf), like=crlf)
    assert again.startswith(b'\xef\xbb\xbf-- My profile bindings.\r\n')
    assert b'\n' not in again.replace(b'\r\n', b'')
    assert hp.parse_hotkeys(again).same_bindings(doc)


def test_render_orders_by_category_then_name():
    text = hp.render_hotkeys(hp.parse_hotkeys(SAMPLE)).decode()
    order = [text.index(k) for k in ("'%f12'", "'@%k'", "'^%w'", "'^%e'", "'!%f12'")]
    assert order == sorted(order)      # gear & modes, items & rings, overlay & tools


def test_empty_starter_file_parses_and_renders():
    doc = hp.parse_hotkeys(b"return { schema = 1, kind = 'hotkeys', shared = {}, jobs = {} }\n")
    assert doc.shared == {} and doc.jobs == {}
    assert b'shared = {},' in hp.render_hotkeys(doc)


def test_remove_tombstone_and_target_character_survive_round_trip():
    raw = b"""return {schema = 1, kind = 'hotkeys', shared = {['%f9'] = {command = 'ps.cycle', args = {'engaged'}}},
      jobs = {BLM = {['%f9'] = {remove = true}, ['^%c'] = {command = 'ma', args = {'Cure', '<me>'},
      target_character = 'Helper'}}}}"""
    doc = hp.parse_hotkeys(raw)
    assert doc.jobs['BLM']['%f9'].remove
    assert doc.jobs['BLM']['^%c'].target_character == 'Helper'
    assert hp.parse_hotkeys(hp.render_hotkeys(doc)).same_bindings(doc)


@pytest.mark.parametrize('raw,needle', [
    (b"return {schema = 2, kind = 'hotkeys'}", 'Nexus hotkeys file'),
    (b"return {schema = 1, kind = 'hotkeys', shared = {['^['] = {command = 'ps.help'}}}", "can't bind"),
    (b"return {schema = 1, kind = 'hotkeys', shared = {['^e'] = {command = 'ps.help'}, "
     b"['^e'] = {command = 'ps.status'}}}", 'twice'),
    (b"return {schema = 1, kind = 'hotkeys', shared = {['%^e'] = {command = 'ps.help'}, "
     b"['^%e'] = {command = 'ps.status'}}}", 'twice'),
    (b"return {schema = 1, kind = 'hotkeys', shared = {['^e'] = {command = 'ps.help', label = 'x'}}}", 'fields'),
    (b"return {schema = 1, kind = 'hotkeys', extra = {}}", 'sections'),
    (b"local x = 1 return {}", "laid out"),
    (b"return {schema = 1, kind = 'hotkeys'} x", 'extra text'),
    (b"return {schema = 1, kind = 'hotkeys', jobs = {sch = {}}}", 'unknown job'),
])
def test_parse_refuses_unexpected_content_with_plain_message(raw, needle):
    with pytest.raises(hp.HotkeysFileError) as err:
        hp.parse_hotkeys(raw)
    assert needle in str(err.value)


# ---- wording ----

def test_every_builtin_has_plain_wording_and_a_known_category():
    ids = set()
    for a in hp.BUILTIN_ACTIONS:
        assert a.category in hp.CATEGORIES
        assert a.name and a.description.endswith('.')
        assert 'ps.' not in a.name and 'ps.' not in a.description
        assert hp.validate_entry(hp.HotkeyEntry(a.command, a.args)) == '', a.name
        assert a.id not in ids
        ids.add(a.id)


def test_describe_uses_builtin_text_case_insensitively_and_generic_text_otherwise():
    assert hp.describe(hp.HotkeyEntry('ps.cycle', ('Idle',))).name == 'Switch idle gear'
    assert hp.describe(hp.HotkeyEntry('ps.cycle', ('Offense',))).name == 'Switch engaged gear'
    stun = hp.describe(hp.HotkeyEntry('ma', ('Stun', '<t>')))
    assert (stun.category, stun.name, stun.description) == ('Spells & abilities', 'Cast Stun', 'Casts Stun on your target.')
    assert hp.describe(hp.HotkeyEntry('item', ('Hi-Potion',))).description == 'Uses Hi-Potion on yourself.'
    assert hp.describe(hp.HotkeyEntry('ws', ('Savage Blade', '<t>'))).name == 'Weapon skill: Savage Blade'
    assert hp.describe(hp.HotkeyEntry('ja', ('Haste Samba',))).description == 'Uses the job ability Haste Samba.'
    assert hp.describe(hp.HotkeyEntry(remove=True)).name == 'Turned off for this job'


def test_builtin_actions_for_job_hides_job_only_actions_on_all_jobs():
    all_jobs = {a.id for a in hp.builtin_actions_for('')}
    assert 'ps.scholar:light' not in all_jobs
    assert 'ps.scholar:light' in {a.id for a in hp.builtin_actions_for('RDM', 'SCH')}


@pytest.mark.parametrize('entry,ok', [
    (hp.HotkeyEntry('item', ('Echo Drops', '<me>')), True),
    (hp.HotkeyEntry('ma', ('Cure IV', 'Helper')), True),
    (hp.HotkeyEntry('ma', ('Cure IV', '<nope>')), False),
    (hp.HotkeyEntry('item', ('Echo; Drops',)), False),
    (hp.HotkeyEntry('ps.ring', ('Emporox\'s Ring',)), False),
    (hp.HotkeyEntry('ps.overlay', ('x',)), False),
    (hp.HotkeyEntry('ps.launch', ()), False),
    (hp.HotkeyEntry(remove=True), True),
])
def test_validate_entry(entry, ok):
    assert (hp.validate_entry(entry) == '') is ok


# ---- per job and conflicts ----

def test_resolve_merges_job_keys_and_marks_overrides():
    doc = hp.parse_hotkeys(SAMPLE)
    doc = hp.set_key(doc, '%f12', hp.HotkeyEntry('ps.cycle', ('casting',)), job='SCH')
    doc = hp.set_key(doc, '^%e', hp.HotkeyEntry(remove=True), job='SCH')
    shared = hp.resolve(doc)
    assert '^%`' not in shared and shared['%f12'].source == 'shared'
    sch = hp.resolve(doc, 'SCH')
    assert sch['^%`'].source == 'job' and not sch['^%`'].overrides_shared
    assert sch['%f12'].overrides_shared and sch['%f12'].entry.args == ('casting',)
    assert '^%e' not in sch
    assert hp.keys_for(shared, 'ps.cycle', ('IDLE',)) == ['%f12']


def test_find_conflicts_against_scan_and_same_physical_key():
    doc = hp.set_key(hp.parse_hotkeys(SAMPLE), '^e', hp.HotkeyEntry('ps.status'))
    scanned = [
        {'norm_key': 'ALT+F12', 'system': 'Windower init.txt', 'action': 'console_toggle'},
        {'norm_key': 'CTRL+W', 'system': 'GearSwap (old file)', 'action': 'gs c warp', 'inactive': True},
    ]
    conflicts = hp.find_conflicts(hp.resolve(doc), scanned)
    assert conflicts['!%f12'].clashes == ('Windower init.txt: console_toggle',)
    assert '^%w' not in conflicts                  # the inactive file can't clash
    assert conflicts['^%e'].clashes == ('Nexus: Show my current modes',)
    assert conflicts['^e'].clashes == ('Nexus: Use Echo Drops',)
    assert set(hp.scanned_by_key(scanned)) == {'ALT+F12'}


def test_a_key_over_an_ffxi_built_in_is_an_override_not_a_conflict():
    # Vesper, 2026-12-06: F9-F10 etc. are hardcoded FFXI keys; binding over them is deliberate.
    doc = hp.parse_hotkeys(SAMPLE)
    scanned = [{'norm_key': 'F12', 'system': 'FFXI Base Game', 'action': 'Target Alliance', 'base_game': True},
               {'norm_key': 'ALT+F12', 'system': 'Windower init.txt', 'action': 'console_toggle'}]
    resolved = hp.resolve(doc)
    assert '%f12' not in hp.find_conflicts(resolved, scanned)
    assert hp.find_game_overrides(resolved, scanned) == {'%f12': ('Target Alliance',)}
    assert hp.find_conflicts(resolved, scanned)['!%f12'].clashes == ('Windower init.txt: console_toggle',)


def test_set_and_clear_key_are_pure_and_diff_reads_plainly():
    before = hp.parse_hotkeys(SAMPLE)
    after = hp.set_key(before, '%^h', hp.HotkeyEntry('item', ('Holy Water', '<me>')))
    after = hp.clear_key(after, '%f12')
    after = hp.clear_key(after, '^%`', job='SCH')
    assert '%f12' in before.shared and 'SCH' in before.jobs
    assert 'SCH' not in after.jobs
    changes = hp.diff(before, after)
    assert hp.HotkeyChange('All jobs', 'Ctrl+H', '', 'Use Holy Water') in changes
    assert hp.HotkeyChange('All jobs', 'F12', 'Switch idle gear', '') in changes
    assert hp.HotkeyChange('SCH', 'Ctrl+`', 'Cast Stun', '') in changes


# ---- saving through the real framework reader ----

lupa = pytest.importorskip('lupa')

from vanadiel_nexus.core import controls_edit, framework_install, framework_read  # noqa: E402
from vanadiel_nexus.core.framework_edit import Refusal  # noqa: E402

FIXTURE = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'rdm_slice1'


def reader(profile_dir, expected=None):
    return framework_read.run({'profile_dir': profile_dir, 'expected': expected})


@pytest.fixture
def installed(tmp_path):
    windower = tmp_path / 'Windower4'
    (windower / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    roaming, app = tmp_path / 'roaming', tmp_path / 'app'
    roaming.mkdir()
    framework_install.install(str(windower), str(app), profile_id='hk_test', character='Testchar', server=28,
                              source_dir=str(FIXTURE), appdata=str(roaming), read_profile=reader)
    profile = controls_edit.discover_profiles(str(app), str(windower))[0]
    return windower, app, profile


def test_plan_and_commit_writes_validated_file_with_backup(installed, tmp_path):
    windower, app, profile = installed
    path = Path(profile.profile_dir) / 'Hotkeys.lua'
    original = path.read_bytes()
    doc = hp.read_profile_hotkeys(profile.profile_dir)
    doc = hp.set_key(doc, hp.make_chord({'ctrl'}, 'e'), hp.HotkeyEntry('item', ('Echo Drops', '<me>')))
    doc = hp.set_key(doc, hp.make_chord((), 'f12'), hp.HotkeyEntry('ps.cycle', ('idle',)))
    doc = hp.set_key(doc, hp.make_chord({'ctrl'}, '`'), hp.HotkeyEntry('ma', ('Dia', '<t>')), job='RDM')

    plan = hp.plan_hotkeys_save(profile, doc, install_dir=str(app), windower_dir=str(windower), server=28,
                                reader=reader)
    assert isinstance(plan, hp.HotkeysSavePlan), plan
    assert {c.key for c in plan.changes} == {'Ctrl+E', 'F12', 'Ctrl+`'}
    assert plan.revisions_after.get('RDM')

    result = hp.commit_hotkeys_save(plan, str(tmp_path / 'journal'), reader=reader)
    assert path.read_bytes() == plan.candidate
    assert Path(result.backup).read_bytes() == original
    assert hp.read_profile_hotkeys(profile.profile_dir).same_bindings(doc)
    assert reader(profile.profile_dir)['response']['ok'] is True


def test_plan_refusals(installed):
    windower, app, profile = installed
    doc = hp.read_profile_hotkeys(profile.profile_dir)
    kw = dict(install_dir=str(app), windower_dir=str(windower), reader=reader)
    assert 'no hotkey changes' in hp.plan_hotkeys_save(profile, doc, server=28, **kw).reason
    assert 'Server unknown' in hp.plan_hotkeys_save(profile, doc, server=None, **kw).reason
    assert 'another character' in hp.plan_hotkeys_save(profile, hp.set_key(doc, '%f9', hp.HotkeyEntry('ps.help')),
                                                        server=99, **kw).reason
    bad = hp.set_key(doc, '%f9', hp.HotkeyEntry('ps.ring', ('Emporox\'s Ring',)))
    refusal = hp.plan_hotkeys_save(profile, bad, server=28, **kw)
    assert isinstance(refusal, Refusal) and refusal.reason.startswith('F9:')


def test_plan_refuses_when_the_file_changed_since_the_page_read_it(installed):
    windower, app, profile = installed
    base = hp.read_profile_hotkeys(profile.profile_dir)
    path = Path(profile.profile_dir) / 'Hotkeys.lua'
    outside = hp.set_key(base, '%f1', hp.HotkeyEntry('ps.help'))          # someone adds Alt+F1 by hand
    path.write_bytes(hp.render_hotkeys(outside, like=path.read_bytes()))
    mine = hp.set_key(base, '%f9', hp.HotkeyEntry('ps.cycle', ('idle',)))
    kw = dict(install_dir=str(app), windower_dir=str(windower), server=28, reader=reader)
    refusal = hp.plan_hotkeys_save(profile, mine, base=base, **kw)
    assert isinstance(refusal, Refusal) and 'changed outside the app' in refusal.reason
    assert isinstance(hp.plan_hotkeys_save(profile, hp.set_key(outside, '%f9', hp.HotkeyEntry('ps.cycle', ('idle',))),
                                           base=outside, **kw), hp.HotkeysSavePlan)


def test_framework_reader_refusal_is_reported(installed):
    windower, app, profile = installed
    doc = hp.set_key(hp.read_profile_hotkeys(profile.profile_dir), '%f9', hp.HotkeyEntry('ps.weapon', ('Nope',)))
    # ps.weapon with an unknown set reads fine (checked live), so force a reader failure with a fake reader instead.
    calls = []

    def failing(profile_dir, expected=None):
        calls.append(profile_dir)
        result = reader(profile_dir, expected)
        if len(calls) == 2:
            result['response'] = {'ok': False, 'diagnostics': [{'message': 'nope'}]}
        return result

    refusal = hp.plan_hotkeys_save(profile, doc, install_dir=str(app), windower_dir=str(windower), server=28,
                                   reader=failing)
    assert isinstance(refusal, Refusal) and 'wouldn\'t accept' in refusal.reason and 'nope' in refusal.reason


class _Bridge:
    def __init__(self):
        self.sent = []

    def sessions(self):
        return [('Testchar', 28)]

    def send_to(self, character, server, msg):
        self.sent.append((character, server, msg))
        return True


def test_apply_live_states(installed, tmp_path, monkeypatch):
    _windower, _app, profile = installed
    bridge = _Bridge()
    assert 'next log in' in hp.apply_live(bridge, profile, {'RDM': 'ps-rev-1:abc'})
    live = controls_edit.LiveState('nonce1', profile.profile_id, 'Testchar', 28, 'RDM', 'WHM', 'old', None, None,
                                   1, 0.0, 0.0, True)
    monkeypatch.setattr(controls_edit, 'read_live_state', lambda _d: live)
    assert 'work now' in hp.apply_live(bridge, profile, {'RDM': 'ps-rev-1:abc'})
    assert bridge.sent[-1][2].startswith('GS|ps apply nonce1 ') and bridge.sent[-1][2].endswith(' ps-rev-1:abc')
    assert 'isn\'t in this gear profile' in hp.apply_live(bridge, profile, {'BLM': 'x'})


def _add_unknown_hotkey(profile):
    """Hand-edit Hotkeys.lua like a newer framework would: Alt+F12 bound to a command this reader doesn't know."""
    path = Path(profile.profile_dir) / 'Hotkeys.lua'
    raw = path.read_bytes()
    assert b'shared = {}' in raw
    path.write_bytes(raw.replace(b'shared = {}', b"shared = {['!%f12'] = {command = 'ps.brand_new'}}", 1))


def test_unknown_hotkey_reads_with_a_warning_instead_of_failing(installed):
    from vanadiel_nexus.core import framework_adapter
    _windower, _app, profile = installed
    _add_unknown_hotkey(profile)
    response = reader(profile.profile_dir)['response']
    assert response['ok'] is True and response['jobs']
    lines = framework_adapter.warnings_from(response)
    assert lines == ['Hotkeys.lua:1: hotkeys.shared.!%f12: unknown or inapplicable command ps.brand_new']


def test_save_names_an_unknown_key_and_never_adds_a_skipped_one(installed):
    windower, app, profile = installed
    kw = dict(install_dir=str(app), windower_dir=str(windower), server=28)
    clean = hp.set_key(hp.read_profile_hotkeys(profile.profile_dir), '%f9', hp.HotkeyEntry('ps.cycle', ('idle',)))
    _add_unknown_hotkey(profile)
    doc = hp.set_key(hp.read_profile_hotkeys(profile.profile_dir), '%f9', hp.HotkeyEntry('ps.cycle', ('idle',)))
    refusal = hp.plan_hotkeys_save(profile, doc, reader=reader, **kw)   # the page's own check names the key
    assert isinstance(refusal, Refusal) and refusal.reason.startswith('Alt+F12:')
    path = Path(profile.profile_dir) / 'Hotkeys.lua'
    path.write_bytes(path.read_bytes().replace(b"['!%f12'] = {command = 'ps.brand_new'}", b'', 1))
    assert isinstance(hp.plan_hotkeys_save(profile, clean, reader=reader, **kw), hp.HotkeysSavePlan)
    doc = clean

    calls = []

    def new_warning(profile_dir, expected=None):       # the candidate read skips a key the file before didn't
        calls.append(profile_dir)
        result = reader(profile_dir, expected)
        if len(calls) == 2:
            result['response']['diagnostics'].append({'severity': 'warning', 'message': 'hotkeys.shared.f9: nope'})
        return result

    refusal = hp.plan_hotkeys_save(profile, doc, reader=new_warning, **kw)
    assert isinstance(refusal, Refusal) and "wouldn't accept" in refusal.reason and 'f9: nope' in refusal.reason


def test_s42_g13_framework_actions_validate_and_describe_plainly():
    """S42: Every G13 framework command supported by Hotkeys.lua validates cleanly and has plain wording."""
    samples = [
        (hp.HotkeyEntry('ps.enchant', ('Warp Cudgel',)), 'Use Warp Cudgel', 'Items & rings'),
        (hp.HotkeyEntry('ps.step', ('Quickstep',)), 'Quickstep (DNC)', 'Spells & abilities'),
        (hp.HotkeyEntry('ps.qd', ('Fire',)), 'Fire Shot (COR)', 'Spells & abilities'),
        (hp.HotkeyEntry('ps.ready', ('Physical',)), 'Ready: Physical (BST)', 'Spells & abilities'),
        (hp.HotkeyEntry('ps.pact', ('Flaming Crush',)), 'Flaming Crush (SMN)', 'Spells & abilities'),
        (hp.HotkeyEntry('ps.ninjutsu', ('shadows',)), 'Utsusemi (NIN)', 'Spells & abilities'),
        (hp.HotkeyEntry('run.rune.use', ('Ignis',)), 'Use Ignis rune', 'Spells & abilities'),
        (hp.HotkeyEntry('run.rune.select', ('Gelus',)), 'Select Gelus rune', 'Spells & abilities'),
        (hp.HotkeyEntry('ps.mode', ('Weapon',)), 'Switch weapon style', 'Gear & modes'),
        (hp.HotkeyEntry('ps.mode', ('Weapon', 'Sword')), 'Weapon style: Sword', 'Gear & modes'),
        (hp.HotkeyEntry('follow', ('Smalls',)), 'Follow Smalls', 'Overlay & tools'),
        (hp.HotkeyEntry('addon', ('checkparam.self',)), 'Check Gear Stats', 'Overlay & tools'),
    ]
    for entry, expected_name, expected_cat in samples:
        assert hp.validate_entry(entry) == '', f'Rejected valid entry {entry}'
        info = hp.describe(entry)
        assert info.name == expected_name
        assert info.category == expected_cat
        assert info.description and info.description != 'A gear framework command.'

    # Invalid follow character name is rejected cleanly
    assert hp.validate_entry(hp.HotkeyEntry('follow', ('x',))) != ''
    assert hp.validate_entry(hp.HotkeyEntry('follow', ('Bad Name!',))) != ''
    assert hp.validate_entry(hp.HotkeyEntry('addon', ('checkparam.self', 'extra'))) != ''
    assert hp.validate_entry(hp.HotkeyEntry('addon', ('lua c checkparam',))) != ''
    assert hp.validate_entry(hp.HotkeyEntry('addon', ('checkparam.self',), target_character='Smalls')) != ''
    assert hp.validate_entry(hp.HotkeyEntry('addon', ('azuresets.load', 'set name'))) != ''
