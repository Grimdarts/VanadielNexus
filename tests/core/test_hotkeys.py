"""Conflict rules, against a Windower tree shaped like a real player's (file names from the owner's setup)."""
import os
import re

from vanadiel_nexus.core import hotkeys


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def bind(key, cmd):
    return f"send_command('bind {key} {cmd}')\n"


def make_windower(root):
    gs = os.path.join(root, "addons", "GearSwap")
    write(os.path.join(root, "scripts", "init.txt"),
          "// comment line\nbind f12 showfps\nbind ^f10 drawdistance set 1\n")
    write(os.path.join(root, "settings.xml"), "<settings>\n  <consolekey>Insert</consolekey>\n</settings>\n")
    write(os.path.join(gs, "libs", "Mote-Globals.lua"), bind("f9", "gs c cycle OffenseMode") + bind("^f10", "gs c cycle PDT"))
    # Active job files: each binds the same keys, but only one loads at a time
    write(os.path.join(gs, "data", "Someonesmall_BLU.lua"), bind("^e", "input /item") + bind("f9", "gs c toggle TP"))
    write(os.path.join(gs, "data", "Someonesmall-SMN.lua"), bind("^e", "input /item"))
    write(os.path.join(gs, "data", "Someonesmall-SMN-sets.lua"), bind("@w", "gs c toggle tplock"))
    write(os.path.join(gs, "data", "Someonesmall_SCH.lua"), bind("^e", "input /item"))
    write(os.path.join(gs, "data", "user-globals.lua"), "include('x')\n")
    # Backups GearSwap never loads
    write(os.path.join(gs, "data", "Other LUAs", "SpicyRyan_BLU.lua"), bind("^e", "input /item") + bind("f12", "gs c idle"))
    write(os.path.join(gs, "data", "Other LUAs", "BLU.lua"), bind("^e", "input /item"))
    return root


def by(entries, system_part, key):
    return [e for e in entries if system_part in e["system"] and e["norm_key"] == hotkeys.normalize_hotkey_string(key)]


def test_job_files_never_conflict_with_each_other(tmp_path):
    entries = hotkeys.scan_all_hotkeys_and_conflicts(make_windower(str(tmp_path)))
    for e in by(entries, "Someonesmall", "^e"):
        assert not e["conflict"], e["system"]


def test_subfolder_files_are_inactive_and_never_conflict(tmp_path):
    entries = hotkeys.scan_all_hotkeys_and_conflicts(make_windower(str(tmp_path)))
    spicy = by(entries, "SpicyRyan_BLU", "f12")
    assert spicy and spicy[0]["inactive"] and not spicy[0]["conflict"]
    assert by(entries, "(BLU.lua)", "^e")[0]["inactive"]


def test_character_folder_is_loadable(tmp_path):
    root = make_windower(str(tmp_path))
    data = os.path.join(root, "addons", "GearSwap", "data")
    write(os.path.join(data, "Someonesmall", "Someonesmall_RUN.lua"), bind("^r", "x"))
    scope = hotkeys.classify_gearswap_lua(os.path.join(data, "Someonesmall", "Someonesmall_RUN.lua"), data)
    assert scope == {"scope": "job", "job": "RUN"}


def test_job_file_overriding_mote_default_is_not_a_conflict(tmp_path):
    entries = hotkeys.scan_all_hotkeys_and_conflicts(make_windower(str(tmp_path)))
    blu_f9 = by(entries, "Someonesmall_BLU", "f9")[0]
    mote_f9 = by(entries, "Mote-Globals", "f9")[0]
    game_f9 = by(entries, "FFXI Base Game", "f9")[0]
    # Intentional overrides of FFXI Base Game and Mote-Globals are not conflicts
    assert not blu_f9["conflict"]
    assert blu_f9["override_role"] == "overrides_game"
    assert blu_f9["status_label"] == "Overrides FFXI"
    assert "FFXI Base Game" in blu_f9["override_summary"]
    assert "Mote-Globals" in blu_f9["override_summary"]
    assert not mote_f9["conflict"]
    assert mote_f9["override_role"] == "overrides_game"
    assert not game_f9["conflict"]
    assert game_f9["override_role"] == "overridden"
    assert game_f9["status_label"] == "Overridden"
    assert "Mote-Globals" in game_f9["override_summary"]


def test_job_file_overriding_shared_non_game_key_labels_override(tmp_path):
    root = make_windower(str(tmp_path))
    gs = os.path.join(root, "addons", "GearSwap")
    write(os.path.join(gs, "libs", "Mote-Globals.lua"), bind("^f11", "gs c cycle Kiting"))
    write(os.path.join(gs, "data", "Someonesmall_BLU.lua"), bind("^f11", "gs c toggle Custom"))
    entries = hotkeys.scan_all_hotkeys_and_conflicts(root)
    blu = by(entries, "Someonesmall_BLU", "^f11")[0]
    assert not blu["conflict"]
    assert blu["override_role"] == "overrides_shared"
    assert blu["status_label"] == "Overrides default"
    assert "Mote-Globals" in blu["override_summary"]


def test_two_active_systems_on_game_key_still_conflict_with_each_other(tmp_path):
    root = make_windower(str(tmp_path))
    write(os.path.join(root, "scripts", "init.txt"), "bind f9 input /echo hi\n")
    entries = hotkeys.scan_all_hotkeys_and_conflicts(root)
    init_f9 = by(entries, "init.txt", "f9")[0]
    mote_f9 = by(entries, "Mote-Globals", "f9")[0]
    game_f9 = by(entries, "FFXI Base Game", "f9")[0]
    assert init_f9["conflict"]
    assert "Mote-Globals" in init_f9["conflict_summary"]
    assert "FFXI Base Game" not in init_f9["conflict_summary"]
    assert mote_f9["conflict"]
    assert "init.txt" in mote_f9["conflict_summary"]
    assert not game_f9["conflict"]
    assert game_f9["override_role"] == "overridden"


def test_inactive_file_does_not_override_base_game(tmp_path):
    root = str(tmp_path)
    gs = os.path.join(root, "addons", "GearSwap")
    write(os.path.join(gs, "data", "Other LUAs", "Old_BLU.lua"), bind("f10", "gs c cycle PDT"))
    entries = hotkeys.scan_all_hotkeys_and_conflicts(root)
    game_f10 = by(entries, "FFXI Base Game", "f10")[0]
    assert not game_f10["conflict"]
    assert game_f10["override_role"] == ""
    assert game_f10["status_label"] == "✅ OK (No Conflict)"


def test_init_txt_vs_gearswap_is_a_real_conflict(tmp_path):
    entries = hotkeys.scan_all_hotkeys_and_conflicts(make_windower(str(tmp_path)))
    init = by(entries, "init.txt", "^f10")
    assert init and init[0]["conflict"]
    assert "Mote-Globals" in init[0]["conflict_summary"]


def test_inactive_init_bind_has_no_fake_entries(tmp_path):
    entries = hotkeys.scan_all_hotkeys_and_conflicts(make_windower(str(tmp_path)))
    init_keys = {e["norm_key"] for e in entries if e["system"] == "Windower init.txt"}
    assert init_keys == {hotkeys.normalize_hotkey_string("f12"), hotkeys.normalize_hotkey_string("^f10")}


def test_missing_windower_returns_only_builtin_entries(tmp_path):
    entries = hotkeys.scan_all_hotkeys_and_conflicts(str(tmp_path / "nowhere"))
    assert all(e["system"] in ("FFXI Base Game", "Windower Core (settings.xml)") for e in entries)


def test_console_key_line_is_read_from_settings(tmp_path):
    entries = hotkeys.scan_all_hotkeys_and_conflicts(make_windower(str(tmp_path)))
    core = [e for e in entries if "settings.xml" in e["system"]][0]
    assert core["raw_key"] == "Insert" and core["line_num"] == 2


def test_normalize_modifiers():
    assert hotkeys.normalize_hotkey_string("^f10") == hotkeys.normalize_hotkey_string("Ctrl+F10")
    assert hotkeys.normalize_hotkey_string("!f10") == hotkeys.normalize_hotkey_string("Alt+F10")


def test_disable_and_rebind_edit_the_source_line_with_backup(tmp_path):
    root = make_windower(str(tmp_path))
    entries = hotkeys.scan_all_hotkeys_and_conflicts(root)
    init_f12 = by(entries, "init.txt", "f12")[0]
    assert hotkeys.rebind(init_f12, "Ctrl+F7")
    text = open(os.path.join(root, "scripts", "init.txt")).read()
    assert "bind ^f7 showfps" in text.lower()
    entries = hotkeys.scan_all_hotkeys_and_conflicts(root)
    moved = by(entries, "init.txt", "^f7")[0]
    assert hotkeys.disable_bind(moved)
    assert "// [disabled" in open(os.path.join(root, "scripts", "init.txt")).read()
    assert [f for f in os.listdir(os.path.join(root, "scripts")) if f.endswith(".bak")]


def test_disable_bind_leaves_a_line_that_no_longer_holds_the_bind(tmp_path):
    """A staged move turns off its line later: if the file moved under it, nothing is commented out."""
    path = tmp_path / "RDM.lua"
    path.write_bytes(b"send_command('bind ^f12 gs c cycle idle')\r\nsets.idle = {}\r\n")
    entry = {"raw_key": "^f12", "source_file": str(path), "line_num": 1, "editable_file": True}
    path.write_bytes(b"-- new first line\r\nsend_command('bind ^f12 gs c cycle idle')\r\n")
    assert hotkeys.disable_bind(entry) is False
    assert path.read_bytes() == b"-- new first line\r\nsend_command('bind ^f12 gs c cycle idle')\r\n"


def test_disable_bind_keeps_line_endings_and_other_bytes(tmp_path):
    path = tmp_path / "RDM.lua"
    path.write_bytes(b"send_command('bind ^f12 gs c cycle idle')\r\n-- caf\xe9 (latin-1)\r\n")
    entry = {"raw_key": "^f12", "source_file": str(path), "line_num": 1, "editable_file": True}
    assert hotkeys.disable_bind(entry)
    assert path.read_bytes() == (b"-- [disabled by Vana'diel Nexus] send_command('bind ^f12 gs c cycle idle')\r\n"
                                 b"-- caf\xe9 (latin-1)\r\n")


TWO_BINDS = b"send_command('bind f9 gs c cycle OffenseMode'); send_command('bind f10 gs c cycle HybridMode')\r\n"


def test_disable_bind_on_a_two_bind_line_turns_off_only_that_bind(tmp_path):
    path = tmp_path / "RDM.lua"
    path.write_bytes(TWO_BINDS + b"-- caf\xe9\r\n")
    entry = {"raw_key": "f10", "source_file": str(path), "line_num": 1, "editable_file": True}
    assert hotkeys.disable_bind(entry)
    assert path.read_bytes() == (
        b"send_command('bind f9 gs c cycle OffenseMode'); "
        b"--[=[disabled by Vana'diel Nexus: send_command('bind f10 gs c cycle HybridMode')]=]\r\n"
        b"-- caf\xe9\r\n")
    # The first bind still counts; the turned-off one is gone from the scan's point of view
    line = path.read_bytes().decode("utf-8", "surrogateescape").splitlines()[0]
    assert hotkeys._line_has_bind(line, "f9", True)
    assert not hotkeys._line_has_bind(line, "f10", True)
    # Turning it off twice does nothing
    assert hotkeys.disable_bind(entry) is False


def test_disable_first_of_two_binds_keeps_the_second_working(tmp_path):
    path = tmp_path / "RDM.lua"
    path.write_bytes(TWO_BINDS)
    entry = {"raw_key": "f9", "source_file": str(path), "line_num": 1, "editable_file": True}
    assert hotkeys.disable_bind(entry)
    text = path.read_bytes().decode()
    assert text.startswith("--[=[disabled by Vana'diel Nexus: send_command('bind f9 gs c cycle OffenseMode');]=] ")
    assert text.endswith("send_command('bind f10 gs c cycle HybridMode')\r\n")
    # Lua sees the second statement as code: the scanner still finds f10 and no longer finds f9
    found = [m.group(1) for m in re.finditer(r"bind\s+(\S+)", hotkeys._strip_lua_comments(text))]
    assert found == ["f10"]


def test_scanner_ignores_a_bind_turned_off_inside_a_line(tmp_path):
    root = make_windower(str(tmp_path))
    lua = os.path.join(root, "addons", "GearSwap", "data", "RDM.lua")
    os.makedirs(os.path.dirname(lua), exist_ok=True)
    with open(lua, "wb") as f:
        f.write(TWO_BINDS)
    entries = hotkeys.scan_all_hotkeys_and_conflicts(root)
    f10 = [e for e in entries if e["source_file"] == lua and e["raw_key"] == "f10"][0]
    assert hotkeys.disable_bind(f10)
    keys = [e["raw_key"] for e in hotkeys.scan_all_hotkeys_and_conflicts(root) if e["source_file"] == lua]
    assert keys == ["f9"]


def test_rebind_skips_a_turned_off_copy_of_the_same_key(tmp_path):
    path = tmp_path / "RDM.lua"
    path.write_bytes(b"--[=[disabled by Vana'diel Nexus: send_command('bind f9 gs c a')]=] "
                     b"send_command('bind f9 gs c b')\n")
    entry = {"raw_key": "f9", "source_file": str(path), "line_num": 1, "editable_file": True}
    assert hotkeys.rebind(entry, "Ctrl+F7")
    assert path.read_bytes() == (b"--[=[disabled by Vana'diel Nexus: send_command('bind f9 gs c a')]=] "
                                 b"send_command('bind ^f7 gs c b')\n")


def test_two_binds_in_one_string_are_left_alone(tmp_path):
    """No separate statement to turn off: refuse rather than turn off the other key too."""
    path = tmp_path / "RDM.lua"
    original = b"local s = 'bind f9 gs c a' .. 'bind f10 gs c b'\n"
    path.write_bytes(original)
    entry = {"raw_key": "f10", "source_file": str(path), "line_num": 1, "editable_file": True}
    assert hotkeys.disable_bind(entry) is False
    assert path.read_bytes() == original

def test_base_game_shows_full_chords_with_punctuation_and_blank_slots_omitted(tmp_path):
    root = str(tmp_path)
    write(os.path.join(root, "scripts", "init.txt"), "bind ^%e input /item 'Echo Drops' <me>\nbind ^- echo menu\n")
    entries = hotkeys.scan_all_hotkeys_and_conflicts(root)
    game = {e["norm_key"]: e["action"] for e in entries if e.get("base_game")}
    assert game["J"] == "Menu cursor or camera left"
    assert game["CTRL+J"] == game["ALT+J"] == "Open job abilities"
    assert game["ALT+E"] == game["CTRL+E"] == "Open equipment"
    assert "E" not in game and "" not in game
    assert game["-"] == game["CTRL+-"] == "Open main menu"
    assert game["CTRL+1"] == "Ctrl macro slot 1"
    assert game["ALT+0"] == "Alt macro slot 0"
    assert all("Ranged attack" not in action and "Call for help" not in action for action in game.values())
    assert by(entries, "init.txt", "^%e")[0]["status_label"] == "Overrides FFXI"
    assert by(entries, "init.txt", "^-")[0]["status_label"] == "Overrides FFXI"
    assert hotkeys.to_windower_bind_key("CTRL+-") == "^-"
    assert hotkeys.normalize_hotkey_string("Alt+Numpad+") == "ALT+NUMPAD+"
    assert hotkeys.to_windower_bind_key("ALT+NUMPAD+") == "!numpad+"
