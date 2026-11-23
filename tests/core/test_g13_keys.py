"""G13 key setup script (framework 1.0.14, player-owned keys). Fictional Windower folders only."""
import os

import pytest

from vanadiel_nexus.core import g13_keys


@pytest.fixture
def windower(tmp_path):
    (tmp_path / 'scripts').mkdir()
    (tmp_path / 'addons' / 'GearSwap' / 'data').mkdir(parents=True)
    return tmp_path


def test_script_has_three_chords_and_66_aliases_pointing_at_playersystem():
    lines = [l for l in g13_keys.script_text().splitlines() if not l.startswith('//')]
    assert len(lines) == 69
    assert lines[:3] == ['bind !^~f1 gs c ps page M1', 'bind !^~f2 gs c ps page M2', 'bind !^~f3 gs c ps page M3']
    assert 'alias g13_m1g1 gs c ps key M1 1' in lines
    assert 'alias g13_m2g15 gs c ps key M2 15' in lines
    assert lines[-1] == 'alias g13_m3g22 gs c ps key M3 22'


def test_install_writes_script_and_one_exec_line_keeping_init(windower):
    init = windower / 'scripts' / 'init.txt'
    init.write_text('lua load gearswap\nbind ^f10 input /ma "Cure" <me>\n', encoding='utf-8')
    assert g13_keys.status(str(windower))['state'] == 'missing'
    result = g13_keys.install(str(windower))
    assert (windower / 'scripts' / 'nexus-g13.txt').read_text(encoding='utf-8') == g13_keys.script_text()
    assert init.read_text(encoding='utf-8').splitlines() == [
        'lua load gearswap', 'bind ^f10 input /ma "Cure" <me>', 'exec nexus-g13.txt']
    assert len(result['backups']) == 1 and os.path.exists(result['backups'][0])
    st = g13_keys.status(str(windower))
    assert st['state'] == 'current' and st['exec_line'] and st['conflicts'] == []


def test_second_install_changes_nothing(windower):
    g13_keys.install(str(windower))
    assert g13_keys.install(str(windower)) == {'written': [], 'backups': []}
    init = (windower / 'scripts' / 'init.txt').read_text(encoding='utf-8')
    assert init.count('exec nexus-g13.txt') == 1


def test_edited_script_is_reported_and_backed_up_before_rewrite(windower):
    g13_keys.install(str(windower))
    script = windower / 'scripts' / 'nexus-g13.txt'
    script.write_text('alias g13_m1g1 input /ja "Provoke" <t>\n', encoding='utf-8')
    assert g13_keys.status(str(windower))['state'] == 'changed'
    result = g13_keys.install(str(windower))
    assert len(result['backups']) == 1
    with open(result['backups'][0], encoding='utf-8') as f:
        assert 'Provoke' in f.read()
    assert g13_keys.status(str(windower))['state'] == 'current'


def test_existing_exec_line_is_recognised(windower):
    (windower / 'scripts' / 'init.txt').write_text('  exec Nexus-G13.txt\n', encoding='utf-8')
    g13_keys.install(str(windower))
    assert (windower / 'scripts' / 'init.txt').read_text(encoding='utf-8') == '  exec Nexus-G13.txt\n'


def test_commented_out_exec_line_does_not_count(windower):
    (windower / 'scripts' / 'init.txt').write_text('// exec nexus-g13.txt\n', encoding='utf-8')
    assert not g13_keys.status(str(windower))['exec_line']
    g13_keys.install(str(windower))
    assert (windower / 'scripts' / 'init.txt').read_text(encoding='utf-8').splitlines()[-1] == 'exec nexus-g13.txt'


def test_conflicts_find_other_definers_but_not_our_file(windower):
    data = windower / 'addons' / 'GearSwap' / 'data'
    (data / 'Nova-Common.lua').write_text(
        "send_command('alias g13_'..layer:lower()..'g'..i..' gs c nova key')\n", encoding='utf-8')
    (windower / 'scripts' / 'g13.txt').write_text('bind ^!~f2 gs c nova layer M2\n', encoding='utf-8')
    (windower / 'scripts' / 'other.txt').write_text('bind ^!f2 input /echo hi\nalias heal input /ma Cure\n',
                                                    encoding='utf-8')
    ps = windower / 'addons' / 'GearSwap' / 'data' / 'PlayerSystem'
    ps.mkdir()
    (ps / 'controls.lua').write_text("-- mentions alias g13_m1g1 in a comment\n", encoding='utf-8')
    g13_keys.install(str(windower))
    assert g13_keys.find_conflicts(str(windower)) == [
        os.path.join('addons', 'GearSwap', 'data', 'Nova-Common.lua'), os.path.join('scripts', 'g13.txt')]


def test_install_refuses_without_scripts_folder(tmp_path):
    with pytest.raises(ValueError, match='scripts folder'):
        g13_keys.install(str(tmp_path))
