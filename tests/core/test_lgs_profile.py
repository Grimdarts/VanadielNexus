"""Unit tests for Logitech Gaming Software (LGS) profile XML typed-text macro reader/writer."""
import xml.etree.ElementTree as ET

import pytest

from vanadiel_nexus.core import lgs_profile as lp
from vanadiel_nexus.core.framework_edit import Refusal


SAMPLE_FFXI_XML = """<?xml version="1.0" encoding="utf-8"?>
<profiles xmlns="http://www.logitech.com/Cassandra/2010.7/Profile">
  <profile launchable="1" lock="0" gpasupported="0" name="FFXI" gameid="" guid="{5D3DF9B6-625F-4211-9CED-7792BA187278}" gkeysdk="0">
    <description>Final Fantasy 11</description>
    <target path="C:\\USERS\\TEST\\GAMES\\WINDOWER4\\WINDOWER.EXE"/>
    <signature key="" executable="" name="" value=""/>
    <macros>
      <macro hidden="false" name="UserCustom" color="4278246655" guid="{11111111-1111-1111-1111-111111111111}">
        <multikey xmlns="http://www.logitech.com/Cassandra/2010.1/Macros/MultiKey">
          <key value="A" direction="down"/>
          <key value="A" direction="up"/>
        </multikey>
      </macro>
    </macros>
    <assignments devicecategory="Logitech.Gaming.LeftHandedController">
      <assignment original="false" backup="false" contextid="G2" macroguid="{11111111-1111-1111-1111-111111111111}" shiftstate="1"/>
    </assignments>
    <backlight devicemodel="Logitech.Gaming.LeftHandedController.G13">
      <mode color="#0055ff" shiftstate="1"/>
    </backlight>
    <script>function OnEvent(event, arg)
    if arg &lt;= 3 then OutputLogMessage("ok\\n") end
end</script>
  </profile>
</profiles>
"""


def test_build_multikey_steps_for_findall_never_emits_enter():
    steps = lp.build_multikey_steps('//findall ')
    keys = [k for k, _d in steps]
    assert 'ENTER' not in keys
    assert 'NUMENTER' not in keys
    assert 'RETURN' not in keys
    assert steps[:4] == [('SLASH', 'down'), ('SLASH', 'up'), ('SLASH', 'down'), ('SLASH', 'up')]
    assert steps[-2:] == [('SPACEBAR', 'down'), ('SPACEBAR', 'up')]

    with pytest.raises(ValueError):
        lp.build_multikey_steps('//findall\n')


def test_discover_write_preserve_and_clear_lgs_profile(tmp_path):
    prof_dir = tmp_path / 'profiles'
    prof_dir.mkdir()
    backup_dir = tmp_path / 'backups'
    ffxi_path = prof_dir / 'ffxi.xml'
    other_path = prof_dir / 'other.xml'
    ffxi_path.write_text(SAMPLE_FFXI_XML, encoding='utf-8')
    other_path.write_text(
        SAMPLE_FFXI_XML
        .replace('name="FFXI"', 'name="OtherGame"')
        .replace('Final Fantasy 11', 'Other Game')
        .replace('WINDOWER4\\WINDOWER.EXE', 'OTHER\\OTHER.EXE'),
        encoding='utf-8',
    )

    discovered = lp.discover_lgs_profiles(str(prof_dir))
    assert [p.name for p in discovered] == ['FFXI', 'OtherGame']
    assert discovered[0].is_ffxi is True and discovered[1].is_ffxi is False

    res = lp.set_typed_text_key(
        str(ffxi_path), 'M1', 15, '//findall ', backup_dir=str(backup_dir),
    )
    assert isinstance(res, lp.LgsWriteResult)
    assert (backup_dir / res.backup_path.split('\\')[-1].split('/')[-1]).is_file()

    # Round-trip readback confirms exact typed text without Enter, plus existing script/macro preservation
    assigned = lp.read_typed_text_assignments(str(ffxi_path))
    assert assigned[('M1', 15)]['text'] == '//findall '
    written_text = ffxi_path.read_text(encoding='utf-8')
    assert '<multikey xmlns="http://www.logitech.com/Cassandra/2010.1/Macros/MultiKey">' in written_text
    assert 'ENTER' not in written_text
    assert 'if arg &lt;= 3 then' in written_text
    assert 'UserCustom' in written_text
    assert 'contextid="G2"' in written_text

    # Clearing user's own non-Nexus key G2 is refused cleanly
    refuse_user = lp.clear_typed_text_key(str(ffxi_path), 'M1', 2, backup_dir=str(backup_dir))
    assert isinstance(refuse_user, Refusal)

    # Clearing Nexus key M1 G15 succeeds and leaves G2 intact
    cleared = lp.clear_typed_text_key(str(ffxi_path), 'M1', 15, backup_dir=str(backup_dir))
    assert isinstance(cleared, lp.LgsWriteResult)
    assert ('M1', 15) not in lp.read_typed_text_assignments(str(ffxi_path))
    assert 'contextid="G2"' in ffxi_path.read_text(encoding='utf-8')
