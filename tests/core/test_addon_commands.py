from vanadiel_nexus.core import addon_commands


def test_verified_commands_take_precedence(tmp_path):
    (tmp_path / 'README.md').write_text('//gearswap imaginary', encoding='utf-8')
    rows, source = addon_commands.commands_for({'name': 'GearSwap', 'folder': tmp_path})
    assert ('//gs reload', 'Reloads your current GearSwap profile.') in rows
    assert source == 'Verified list (GearSwap.lua)'
    assert addon_commands.commands_for({'name': 'GearSwap', 'kind': 'plugins'}) == ([], '')


def test_documented_commands_then_declarations_with_cache_refresh(tmp_path):
    addon = {'name': 'Demo', 'folder': tmp_path}
    lua = tmp_path / 'Demo.lua'
    lua.write_text("_addon.commands = {'demo', 'dm'}\n-- no help here", encoding='utf-8')
    assert addon_commands.commands_for(addon) == (
        [('//demo', ''), ('//dm', '')], 'Demo.lua command declaration',
    )
    readme = tmp_path / 'README.md'
    readme.write_bytes(b'\xff\n- `//demo status` - Shows summary.\n//other unknown\n')
    rows, source = addon_commands.commands_for(addon)
    assert rows == [('//demo status', 'Shows summary.')]
    assert source.casefold() == 'readme.md'
    readme.write_bytes(b'x' * (addon_commands.MAX_BYTES + 1))
    lua.write_text(
        "_addon.command = 'dm'\nlocal help = [[Usage:\n //dm help -- Print help\n]]",
        encoding='utf-8',
    )
    rows, source = addon_commands.commands_for(addon)
    assert [command for command, _ in rows] == ['//dm help']
    assert source == 'Demo.lua help'


def test_odd_files_or_paths_do_not_surface_commands(tmp_path):
    (tmp_path / 'readme.md').mkdir()
    (tmp_path / 'Demo.lua').write_bytes(b"\x00_addon.commands = {'demo'}")
    assert addon_commands.commands_for({'name': 'Demo', 'folder': tmp_path}) == ([], '')
    assert addon_commands.commands_for({'name': '../Demo', 'folder': tmp_path}) == ([], '')


def test_readme_command_sections_and_clean_descriptions(tmp_path):
    (tmp_path / 'README.md').write_text(
        'Abbreviation: //dm\n\n'
        '## Commands\n'
        '* STATUS\n'
        'Shows **current** <b>status</b> and a [guide](https://example.com).\n'
        '* `//dm reset` Reports a fresh result.\n'
        '//dm report          Reports to current chatmode\n'
        '| `//dm save <name>` | Saves a result. |\n'
        '//dm clear: Clear the totals.\n'
        '//dm check -- Check the totals.\n'
        '//lua load dm\n'
        '## Setup\n'
        'Reopen - Does not belong to the command list.\n',
        encoding='utf-8',
    )
    rows, _ = addon_commands.commands_for({'name': 'Demo', 'folder': tmp_path})
    assert rows == [
        ('//dm STATUS', 'Shows current status and a guide.'),
        ('//dm reset', 'Reports a fresh result.'),
        ('//dm report', 'Reports to current chatmode'),
        ('//dm save <name>', 'Saves a result.'),
        ('//dm clear', 'Clear the totals.'),
        ('//dm check', 'Check the totals.'),
    ]


def test_lua_help_reads_literal_calls_and_table_without_running(tmp_path):
    (tmp_path / 'Demo.lua').write_text(
        "_addon.commands = {'dm', 'demo'}\n"
        "-- log('//dm fake - Commented out')\n"
        "local example = \"log('//dm fake - Inside an unrelated string')\"\n"
        "error('must never execute')\n"
        "windower.add_to_chat(207, '//dm show - Shows the display.')\n"
        "log('dm hide: Hides the display.')\n"
        "local help = {'Commands:', 'report <target> - Sends a report.', "
        "'//dm save - ' .. description, '//lua load dm'}\n",
        encoding='utf-8',
    )
    rows, source = addon_commands.commands_for({'name': 'Demo', 'folder': tmp_path})
    assert rows == [
        ('//dm show', 'Shows the display.'),
        ('//dm hide', 'Hides the display.'),
        ('//dm report <target>', 'Sends a report.'),
    ]
    assert source == 'Demo.lua help'


def test_local_descriptions_are_at_most_160_characters(tmp_path):
    (tmp_path / 'help.txt').write_text('//demo show: ' + 'word ' * 100, encoding='utf-8')
    rows, _ = addon_commands.commands_for({'name': 'Demo', 'folder': tmp_path})
    assert rows[0][0] == '//demo show'
    assert len(rows[0][1]) <= 160 and rows[0][1].endswith('…')


def test_headings_prose_and_code_strings_are_not_commands(tmp_path):
    folder = tmp_path / 'Sample'
    folder.mkdir()
    (folder / 'Sample.lua').write_text(
        "_addon.commands = {'sample'}\n"
        "windower.add_to_chat(207, 'sample native=')\n"
        "windower.add_to_chat(207, 'sample hide: valid_pet(')\n", encoding='utf-8')
    row = {'name': 'Sample', 'folder': str(folder)}
    assert addon_commands.commands_for(row)[0] == [('//sample', '')]
    (folder / 'readme.md').write_text(
        'Unzip `Sample` and put it in addons.\n\n## Commands\n\n| Command | What it does |\n|---|---|\n'
        '| `//sample hide` | Hides the box |\n', encoding='utf-8')
    assert addon_commands.commands_for(row)[0] == [('//sample hide', 'Hides the box')]
