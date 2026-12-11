"""Selindrile-style GearSwap files read in the sandbox (a friend's setup, 2026-12-10).

Selindrile's include (libs/Sel-Include.lua) re-requires Windower libs that return nothing, has a `"\\/"` escape,
reads an XML settings file through libs/files.lua (`read('*all*')`) and reads job points / merits / buff details
from the player at load time. The real game accepts all of these. These files are made-up stand-ins with the same
shapes, not copies of Selindrile's files.
"""
import pytest

from tests.core.test_gs_worker import FIXTURE, quiet_faulthandler, run, sets_of, tree, write  # noqa: F401

pytest.importorskip('lupa.luajit21', reason='GearSwap sandbox requires lupa (VN_LUA_RUNTIME supported)')

from vanadiel_nexus.core import gs_worker  # noqa: E402

# Like Windower's real queues/tables libs: no return value, globals in _meta, debug.setmetatable at load.
NO_RETURN_LIB = '''
_libs = _libs or {}
_meta = _meta or {}
_meta.Q = _meta.Q or {__class = 'Queue'}
_raw = _raw or {}
debug.setmetatable(false, {__index = function() return nil end})
'''


def test_requiring_a_lib_with_no_return_value_again_gives_its_globals(tree):
    write(tree, 'addons/libs/queues.lua', NO_RETURN_LIB)
    raw = run(tree, '''
local before = _meta
local again = require('queues')
function get_sets()
    sets.A = {head = (before == nil and _meta and _meta.Q.__class == 'Queue' and again == true) and "ok" or "x"}
end''')
    assert not raw.get('error'), raw.get('error_details')
    assert sets_of(raw)['sets.A'].pieces['head'].name == 'ok'


def test_a_job_file_global_is_not_overwritten_by_lib_globals(tree):
    write(tree, 'addons/libs/queues.lua', NO_RETURN_LIB)
    raw = run(tree, '''
_raw = "mine"
require('queues')
function get_sets() sets.A = {head = _raw} end''')
    assert not raw.get('error'), raw.get('error_details')
    assert sets_of(raw)['sets.A'].pieces['head'].name == 'mine'


def test_unknown_escape_reads_as_the_plain_character(tree):
    raw = run(tree, r'''
local cmd = ("\/%s"):format("ja")
function get_sets() sets.A = {head = (cmd == "/ja") and "ok" or cmd} end''')
    assert not raw.get('error'), raw.get('error_details')
    assert sets_of(raw)['sets.A'].pieces['head'].name == 'ok'


def test_plain_escapes_only_touch_unknown_escapes_in_quoted_strings():
    src = r'''local a = "\/x" .. '\/y'
local b = "\\/z" .. "\n\t\"\65\x41\z
  q"
-- "\/" in a comment stays
local c = [[\/ in a long string stays]]'''
    out = gs_worker.windower_syntax(src)
    assert 'local a = "/x" .. \'/y\'\n' in out
    assert r'''"\\/z" .. "\n\t\"\65\x41\z''' in out
    assert r'-- "\/" in a comment stays' in out and r'[[\/ in a long string stays]]' in out
    assert gs_worker.windower_syntax('local d = "plain"') == 'local d = "plain"'


def test_read_all_star_form_reads_the_whole_file(tree):
    write(tree, 'addons/GearSwap/libs/Helper_Settings.xml', '<?xml version="1.1" ?>\n<settings>\n</settings>\n')
    raw = run(tree, '''
local f = io.open(windower.addon_path .. 'libs/Helper_Settings.xml', 'r')
local text = f:read('*all*')
f:close()
local g = io.open(windower.addon_path .. 'libs/Helper_Settings.xml', 'r')
local first, second = g:read('*line'), g:read('l')
function get_sets()
    sets.A = {head = text:find('</settings>') and "ok" or "x", body = second == '<settings>' and first:sub(1, 5)}
end''')
    assert not raw.get('error'), raw.get('error_details')
    pieces = sets_of(raw)['sets.A'].pieces
    assert pieces['head'].name == 'ok' and pieces['body'].name == '<?xml'


def test_player_job_points_merits_and_buff_details_read_at_load(tree):
    raw = run(tree, '''
local p = windower.ffxi.get_player()
local spent = p.job_points[string.lower(player.main_job)].jp_spent
local timer = 30 - 2 * p.merits.sic_recast
local n = 0
for _ in ipairs(player.buff_details) do n = n + 1 end
function get_sets() sets.A = {head = (spent == 0 and timer == 30 and n == 0) and "ok" or "x"} end''')
    assert not raw.get('error'), raw.get('error_details')
    assert sets_of(raw)['sets.A'].pieces['head'].name == 'ok'


def test_string_pack_at_load_does_not_stop_the_read(tree):
    # A friend's newer Sel-Utility.lua (2026-12-11) runs lastlocation = 'fff':pack(0,0,0) at load.
    raw = run(tree, '''
local last = ('fff'):pack(0, 0, 0)
local x = ('fff'):unpack(last)
function get_sets() sets.A = {head = type(last) == 'string' and "ok" or "x"} end''')
    assert not raw.get('error'), raw.get('error_details')
    assert sets_of(raw)['sets.A'].pieces['head'].name == 'ok'


def test_player_bags_are_there_and_empty_at_load(tree):
    # Sel-GlobalItems calls item_owned(), which indexes player.inventory, .wardrobe4, .safe2, .case ...
    raw = run(tree, '''
local owned = player.inventory["Warp Ring"] or player.wardrobe4["Warp Ring"] or player.safe2["Warp Ring"]
    or player.satchel["Warp Ring"] or player.case["Warp Ring"] or player.wardrobe8["Warp Ring"]
function get_sets()
    if owned then sets.Reive = {neck="Adoulin's Refuge +1"} else sets.Reive = {neck="Arciela's Grace +1"} end
end''')
    assert not raw.get('error'), raw.get('error_details')
    assert sets_of(raw)['sets.Reive'].pieces['neck'].name == "Arciela's Grace +1"


def test_selindrile_style_job_reads_gear_from_the_character_gear_file(tree):
    """Shared job file -> library include -> per-character gear file in data/<name>/, like Selindrile's layout."""
    write(tree, 'addons/libs/queues.lua', NO_RETURN_LIB)
    write(tree, 'addons/GearSwap/libs/Helper_Settings.xml', '<?xml version="1.1" ?>\n<settings>\n</settings>\n')
    write(tree, 'addons/GearSwap/libs/Demo-Include.lua', r'''
function init_include()
    require('queues')
    local settings_mt = getmetatable(nil) or _meta.Q
    local f = io.open(windower.addon_path .. 'libs/Helper_Settings.xml', 'r')
    local xml_text = f:read('*all*')
    f:close()
    assert(xml_text:find('<settings>'), 'settings not read')
    local slash = "\/"
    local spent = windower.ffxi.get_player().job_points[player.main_job:lower()].jp_spent
    sets.precast = {}
    sets.idle = {}
    job_setup()
    local loaded, err = pcall(include, player.name .. '_' .. player.main_job .. '_gear.lua')
    if not loaded then error(err) end
    init_gear_sets()
end
init_include()
''')
    write(tree, 'addons/GearSwap/data/Alice/Alice_BLU_Gear.lua', '''
function init_gear_sets()
    sets.idle = {head="Hashishin Kavuk +2", body="Nyame Mail"}
    sets.precast.FC = {body="Pinga Tunic"}
end''')
    raw = run(tree, '''
function get_sets()
    include('Demo-Include.lua')
end
function job_setup()
    for _, buff in ipairs(player.buff_details) do end
end''', name='BLU.lua')
    assert not raw.get('error'), raw.get('error_details')
    found = sets_of(raw)
    assert found['sets.idle'].pieces['head'].name == 'Hashishin Kavuk +2'
    assert found['sets.precast.FC'].pieces['body'].name == 'Pinga Tunic'
    assert any(p.lower().endswith('alice_blu_gear.lua') for p in raw['includes'])
