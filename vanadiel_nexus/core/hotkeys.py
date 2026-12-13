"""Hotkeys: scan FFXI / Windower / GearSwap / addon binds and flag conflicts that can actually happen in game."""
import io
import os
import re


_MARKERS = {"^": "CTRL", "!": "ALT", "~": "SHIFT", "@": "WIN", "#": "APPS"}
_MODIFIER_ORDER = tuple(_MARKERS.values())
_MODIFIER_WORD = re.compile(r"^(CTRL|CONTROL|ALT|SHIFT|SHFT|WIN|WINDOWS|SUPER|APPS)\s*[-+]\s*", re.I)
_MODIFIER_ALIASES = {"CONTROL": "CTRL", "SHFT": "SHIFT", "WINDOWS": "WIN", "SUPER": "WIN"}
_KEY_ALIASES = {"SYSRQ": "PRINTSCREEN", "PRINT": "PRINTSCREEN", "PRTSC": "PRINTSCREEN",
                "INS": "INSERT", "DEL": "DELETE", "ESC": "ESCAPE", "MINUS": "-", "EQUALS": "=",
                "COMMA": ",", "PERIOD": ".", "LBRACKET": "[", "RBRACKET": "]"}


def split_hotkey(raw_key: str) -> tuple[tuple[str, ...], str]:
    """Physical modifiers and key, preserving punctuation such as the minus in Ctrl+-."""
    key = (raw_key or "").strip()
    modifiers = set()
    while key and key[0] in "^!@~#%$":
        if key[0] in _MARKERS:
            modifiers.add(_MARKERS[key[0]])
        key = key[1:]
    while match := _MODIFIER_WORD.match(key):
        word = match[1].upper()
        modifiers.add(_MODIFIER_ALIASES.get(word, word))
        key = key[match.end():]
    key = key.strip().upper()
    return tuple(mod for mod in _MODIFIER_ORDER if mod in modifiers), _KEY_ALIASES.get(key, key)


def normalize_hotkey_string(raw_key: str) -> str:
    """Convert a Windower bind or displayed key into a canonical full key combination."""
    mods, key = split_hotkey(raw_key)
    return "+".join((*mods, key)) if key else ""


def to_windower_bind_key(norm_key: str) -> str:
    """Convert a canonical combination such as CTRL+F10 back to Windower syntax."""
    mods, key = split_hotkey(norm_key)
    return "".join(marker for marker in "^!@#~" if _MARKERS[marker] in mods) + key.lower() if key else ""


# Assignments shown in the captured compact keyboard menus. Blank slots have no entry.
_COMPACT_MOVEMENT = {
    "W": "Move forward", "S": "Move back", "A": "Move left", "D": "Move right",
    "I": "Menu cursor or camera up", "K": "Menu cursor or camera down",
    "J": "Menu cursor or camera left", "L": "Menu cursor or camera right",
    ".": "Zoom in", ",": "Zoom out", "Y": "Confirm", "N": "Cancel",
    "V": "Change view", "R": "Autorun", "H": "Heal", "F": "Select window",
    "-": "Open main menu", "Z": "Toggle walk or run", "]": "Show or hide windows", "[": "Take screenshot",
}
_SHORTCUT_COMMANDS = {
    "A": "Attack", "I": "Open items", "M": "Open magic", "J": "Open job abilities",
    "W": "Open weapon skills", "B": "Open pet commands", "Y": "Confirm", "N": "Cancel",
    "-": "Open main menu", "F": "Select window", "]": "Show or hide windows", "[": "Take screenshot",
    "Z": "Toggle walk or run", ".": "Zoom in", ",": "Zoom out", "E": "Open equipment",
    "V": "Change view", "H": "Heal", "C": "Check target", "S": "Open Say chat", "P": "Open Party chat",
    "T": "Start a tell", "L": "Open Linkshell chat", "R": "Reply to a tell", "U": "Open Unity chat",
    "X": "Open Linkshell 2 chat", "Q": "Assist",
}
_COMMON_GAME_KEYS = {"UP": "Menu cursor or camera up", "DOWN": "Menu cursor or camera down",
                     "LEFT": "Menu cursor or camera left", "RIGHT": "Menu cursor or camera right",
                     "ENTER": "Confirm", "ESCAPE": "Cancel or close window"}


def base_game_entries() -> list:
    """Read-only reference rows independent of a Windower scan or installed profile."""
    base_game_binds = [
        ("F1", "Target Party Member 1 (Self)", "FFXI Base Game", "FFXI Client (built-in default)", "Built-in client key (hardcoded in FFXI). Intentionally overridden when bound in Windower or GearSwap."),
        ("F2", "Target Party Member 2", "FFXI Base Game", "FFXI Client (built-in default)", "Built-in client party target key (hardcoded in FFXI)."),
        ("F3", "Target Party Member 3", "FFXI Base Game", "FFXI Client (built-in default)", "Built-in client party target key (hardcoded in FFXI)."),
        ("F4", "Target Party Member 4", "FFXI Base Game", "FFXI Client (built-in default)", "Built-in client party target key (hardcoded in FFXI)."),
        ("F5", "Target Party Member 5", "FFXI Base Game", "FFXI Client (built-in default)", "Built-in client party target key (hardcoded in FFXI)."),
        ("F6", "Target Party Member 6", "FFXI Base Game", "FFXI Client (built-in default)", "Built-in client party target key (hardcoded in FFXI)."),
        ("F7", "Target Self", "FFXI Base Game", "FFXI Client (built-in default)", "Built-in client self-target key (hardcoded in FFXI)."),
        ("F8", "Target Nearest NPC / Monster", "FFXI Base Game", "FFXI Client (built-in default)", "Built-in client NPC target key. If bound in Windower or GearSwap, that bind overrides FFXI's default."),
        ("F9", "Target Nearest PC (Player)", "FFXI Base Game", "FFXI Client (built-in default)", "Built-in client PC target key. Standard Mote GearSwap intentionally binds F9 to cycle OffenseMode."),
        ("F10", "Target Alliance / Window Shortcut", "FFXI Base Game", "FFXI Client (built-in default)", "Built-in client key. Standard GearSwap intentionally binds F10 for defense mode or custom job toggles."),
        ("F11", "Target first member of the first allied party", "FFXI Base Game",
         "FFXI Client (built-in default)", "Used when you are in an alliance."),
        ("F12", "Target first member of the second allied party", "FFXI Base Game",
         "FFXI Client (built-in default)", "Used when you are in an alliance."),
    ]
    game_system = "FFXI Base Game"
    help_text = "Check Key Assignment in the game to see your own keys."
    base_game_binds.extend((key, action, game_system, "FFXI Client (common default)", help_text)
                           for key, action in _COMMON_GAME_KEYS.items())
    base_game_binds.extend((key, action, game_system, "FFXI Client (Compact movement reference)", help_text)
                           for key, action in _COMPACT_MOVEMENT.items())
    for modifier in ("CTRL", "ALT"):
        base_game_binds.extend((f"{modifier}+{key}", action, game_system,
                                "FFXI Client (Shortcut Commands reference)", help_text)
                               for key, action in _SHORTCUT_COMMANDS.items())
        base_game_binds.extend((f"{modifier}+{key}", f"{modifier.title()} macro slot {key}", game_system,
                                "FFXI Client (macro palette)", help_text) for key in "1234567890")
    return [{"raw_key": key, "norm_key": normalize_hotkey_string(key), "system": system,
             "source_file": source, "line_num": 0, "action": action, "how_to_fix": help_text,
             "editable_file": False, "base_game": True}
            for key, action, system, source, help_text in base_game_binds]


def scan_all_hotkeys_and_conflicts(windower_dir: str) -> list:
    """
    Scans and aggregates hotkeys across all 4 FFXI / Windower layers:
    1. FFXI Base Game Default Hotkeys
    2. Windower scripts/init.txt
    3. GearSwap Lua files (Mote-Include & job .lua files)
    4. Windower Addons & Plugins (settings.xml, binder.xml, etc.)
    """
    _forget_source_text()                # a new scan reads every file again
    entries = []
    init_path = os.path.join(windower_dir, "scripts", "init.txt")
    settings_path = os.path.join(windower_dir, "settings.xml")
    gs_data_dir = os.path.join(windower_dir, "addons", "GearSwap", "data")
    gs_libs_dir = os.path.join(windower_dir, "addons", "GearSwap", "libs")

    entries.extend(base_game_entries())

    # 2. Windower scripts/init.txt (only what the player's file actually binds)
    if os.path.isfile(init_path):
        try:
            with open(init_path, "r", encoding="utf-8", errors="ignore") as f:
                init_lines = f.readlines()
                init_digest = hash("".join(init_lines))
                for idx, line in enumerate(init_lines, start=1):
                    s = line.strip()
                    if not s or s.startswith("//") or s.startswith(";"):
                        continue
                    m = re.match(r"^bind\s+(\S+)\s+(.+)$", s, re.IGNORECASE)
                    if m:
                        rk, cmd = m.group(1), m.group(2).strip()
                        nk = normalize_hotkey_string(rk)
                        entries.append({
                            "raw_key": rk,
                            "norm_key": nk,
                            "system": "Windower init.txt",
                            "source_file": init_path,
                            "line_num": idx,
                            "line_text": line.rstrip("\r\n"),
                            "source_digest": init_digest,
                            "action": cmd,
                            "how_to_fix": (
                                f"Edit {init_path} (Line {idx}) to change or comment out 'bind {rk} {cmd}', "
                                f"then type '//unbind {rk}' in the Windower console."
                            ),
                            "editable_file": True
                        })
        except Exception:
            pass

    # 3. GearSwap Lua hotkeys (GearSwap/data and libs)
    lua_search_paths = []
    if os.path.isdir(gs_data_dir):
        for root_d, dirs, files in os.walk(gs_data_dir):
            # The app's own backups (PlayerProfiles/<name>/.backups and its archive) are never loaded by GearSwap
            dirs[:] = [d for d in dirs if not d.lower().endswith(".backups")]
            for fn in files:
                if fn.lower().endswith(".lua"):
                    lua_search_paths.append(os.path.join(root_d, fn))
    if os.path.isdir(gs_libs_dir):
        for fn in os.listdir(gs_libs_dir):
            if fn.lower().endswith(".lua"):
                lua_search_paths.append(os.path.join(gs_libs_dir, fn))

    for lpath in lua_search_paths:
        lua_scope = classify_gearswap_lua(lpath, gs_data_dir)
        try:
            # Same decoding as the editor (_edit_lua_bind), so a scanned row always finds itself again.
            with open(lpath, "r", encoding="utf-8", errors="surrogateescape", newline="") as f:
                text = f.read()
        except OSError:
            continue
        # Only real string literals in code that start with 'bind': not text inside comments or other strings
        starts, digest = _lua_parsed(text)[3], _digest(text)
        for b in _lua_parsed(text)[1]:
            rk, cmd, idx = b["key"], b["action"], b["line"]
            end = starts[idx] if idx < len(starts) else len(text)
            entries.append({
                "raw_key": rk,
                "norm_key": normalize_hotkey_string(rk),
                "system": f"GearSwap Lua ({os.path.basename(lpath)})",
                "source_file": lpath,
                "line_num": idx,
                "bind_col": b["col"],
                # The whole physical line: lets a rescan tell two identical binds apart by what's around them
                "line_text": text[starts[idx - 1]:end].rstrip("\r\n") if 0 < idx <= len(starts) else "",
                "source_digest": digest,    # same file text as the last scan: nothing in it moved
                "action": cmd,
                "how_to_fix": (
                    f"Defined in {lpath} (Line {idx}). Edit 'send_command(\"bind {rk} ...\")' in that .lua file, "
                    f"then run '//gs r' in game."
                ),
                "editable_file": True,
                "job": lua_scope["job"],
                "inactive": lua_scope["scope"] == "inactive",
                "gearswap": True,
            })

    # 4. Windower console key, read from settings.xml
    console_key, console_line = "Insert", 0
    if os.path.isfile(settings_path):
        try:
            with open(settings_path, "r", encoding="utf-8", errors="ignore") as f:
                for idx, line in enumerate(f, start=1):
                    m = re.search(r"<consolekey>\s*([^<]+?)\s*</consolekey>", line, re.IGNORECASE)
                    if m:
                        console_key, console_line = m.group(1), idx
                        break
        except OSError:
            pass
    entries.append({
        "raw_key": console_key,
        "norm_key": normalize_hotkey_string(console_key),
        "system": "Windower Core (settings.xml)",
        "source_file": settings_path,
        "line_num": console_line,
        "action": f"Toggle Windower console (<consolekey>{console_key}</consolekey>)",
        "how_to_fix": f"Configured in {settings_path} under <consolekey>. Close FFXI before editing settings.xml.",
        "editable_file": os.path.isfile(settings_path)
    })

    compute_hotkey_conflicts(entries)

    # Sort so conflicts appear at the top, files GearSwap never loads at the bottom, then F1-F12 order
    def _sort_key(item):
        c_rank = 0 if item["conflict"] else (2 if item.get("inactive") else 1)
        return (c_rank, item["norm_key"], item["system"])

    entries.sort(key=_sort_key)
    return entries


_JOB_TOKEN_RE = re.compile(
    r"(?:^|[_\-\s])(WAR|MNK|WHM|BLM|RDM|THF|PLD|DRK|BST|BRD|RNG|SAM|NIN|DRG|SMN|BLU|COR|PUP|DNC|SCH|GEO|RUN)"
    r"\d*(?=[_\-\s.]|$)",
    re.IGNORECASE,
)


def classify_gearswap_lua(lua_path: str, gs_data_dir: str) -> dict:
    """
    Works out when GearSwap would actually load a .lua file:
      - job:   only while that job is active (e.g. Name_BLU.lua, Name-SMN-sets.lua, BLU.lua)
      - shared: loaded alongside every job (user-globals.lua, libs/Mote-*.lua, include libs)
      - inactive: in a subfolder GearSwap never searches (backups, exports, "Other LUAs", ...)
    GearSwap only looks in data/, data/<character>/ and data/common/.
    """
    try:
        rel = os.path.relpath(lua_path, gs_data_dir)
    except ValueError:
        rel = os.path.basename(lua_path)
    parts = rel.replace("\\", "/").split("/")
    fname = parts[-1]
    if rel.startswith("..") or len(parts) == 1:
        loadable = True  # data/ root or libs/
    elif len(parts) == 2:
        folder = parts[0]
        folder_dir = os.path.join(gs_data_dir, folder)
        try:
            siblings = [f for f in os.listdir(folder_dir) if f.lower().endswith(".lua")]
        except OSError:
            siblings = [fname]
        try:
            root_files = [f for f in os.listdir(gs_data_dir) if f.lower().endswith(".lua")]
        except OSError:
            root_files = []
        # A character folder is named after a character: its files (or the root's) start with "<Name>_"/"<Name>-"
        name_re = re.compile(rf"^{re.escape(folder)}[_\-]", re.IGNORECASE)
        loadable = folder.lower() == "common" or any(name_re.match(s) for s in siblings + root_files)
    else:
        loadable = False

    if not loadable:
        return {"scope": "inactive", "job": ""}
    jobs = _JOB_TOKEN_RE.findall(os.path.splitext(fname)[0])
    if jobs:
        return {"scope": "job", "job": jobs[-1].upper()}
    return {"scope": "shared", "job": ""}


def _is_base_game_override(overrider: dict, target: dict) -> bool:
    """True when an active Windower/GearSwap bind intentionally replaces a hardcoded FFXI client key."""
    return (
        not overrider.get("inactive")
        and not target.get("inactive")
        and not overrider.get("base_game")
        and bool(target.get("base_game"))
    )


def _is_job_overriding_shared_gs(overrider: dict, target: dict) -> bool:
    """True when an active job GearSwap file intentionally overrides a shared GearSwap default."""
    return (
        not overrider.get("inactive")
        and not target.get("inactive")
        and bool(overrider.get("gearswap"))
        and bool(target.get("gearswap"))
        and bool(overrider.get("job"))
        and not target.get("job")
    )


def _can_load_together(a: dict, b: dict) -> bool:
    if a.get("inactive") or b.get("inactive"):
        return False
    # Two different job files are never loaded at the same time
    if a.get("job") and b.get("job") and a["job"] != b["job"]:
        return False
    # A Windower/GearSwap bind replacing a hardcoded FFXI client key is an intentional override
    if _is_base_game_override(a, b) or _is_base_game_override(b, a):
        return False
    # A job file rebinding a shared GearSwap default (e.g. Mote-Globals F9) is a deliberate override
    if _is_job_overriding_shared_gs(a, b) or _is_job_overriding_shared_gs(b, a):
        return False
    return True


def compute_hotkey_conflicts(entries: list):
    """Flags a bind only when another system binds the same key AND both conflict in game.

    Intentional overrides (Windower/GearSwap over FFXI Base Game defaults, or a job .lua over
    a shared GearSwap library) are labeled with override_role/override_summary instead of conflict.
    """
    by_norm = {}
    for e in entries:
        by_norm.setdefault(e["norm_key"], []).append(e)

    for e in entries:
        same_key = [g for g in by_norm.get(e["norm_key"], []) if g is not e and g["system"] != e["system"]]
        rivals = [g for g in same_key if _can_load_together(e, g)]
        overrides_game = [g for g in same_key if _is_base_game_override(e, g)]
        overrides_shared = [g for g in same_key if _is_job_overriding_shared_gs(e, g)]
        overridden_by_active = [g for g in same_key if _is_base_game_override(g, e)]

        if overridden_by_active:
            e["override_role"] = "overridden"
            e["override_summary"] = "  ||  ".join(f"{g['system']} -> '{g['action']}'" for g in overridden_by_active)
        elif overrides_game or overrides_shared:
            e["override_role"] = "overrides_game" if overrides_game else "overrides_shared"
            e["override_summary"] = "  ||  ".join(
                f"{g['system']} -> '{g['action']}'" for g in overrides_game + overrides_shared
            )
        else:
            e["override_role"] = ""
            e["override_summary"] = ""

        if rivals:
            e["conflict"] = True
            e["conflict_count"] = len(rivals) + 1
            e["status_label"] = f"⚠️ CONFLICT ({len(rivals) + 1} systems)"
            e["conflict_summary"] = "  ||  ".join(f"{g['system']} -> '{g['action']}'" for g in rivals)
        else:
            e["conflict"] = False
            e["conflict_count"] = 1
            if e.get("inactive"):
                e["status_label"] = "💤 Not Loaded (subfolder)"
            elif e["override_role"] == "overridden":
                e["status_label"] = "Overridden"
            elif e["override_role"] == "overrides_game":
                e["status_label"] = "Overrides FFXI"
            elif e["override_role"] == "overrides_shared":
                e["status_label"] = "Overrides default"
            else:
                e["status_label"] = "✅ OK (No Conflict)"
            e["conflict_summary"] = "None"

def _script_line_matches(line: str, entry: dict) -> bool:
    """True when this Windower script line still binds the entry's key to the entry's action. Read the way
    the scan reads init.txt (bytes that aren't UTF-8 dropped), so a row always finds its own line again, and
    a line that now binds the same key to something else is left alone."""
    if not _line_has_bind(line, entry.get("raw_key", "")):
        return False
    action = entry.get("action")
    if action in (None, ""):
        return True
    clean = line.encode("utf-8", "surrogateescape").decode("utf-8", "ignore").strip()
    m = re.match(r"^bind\s+(\S+)\s+(.+)$", clean, re.IGNORECASE)
    return m is not None and m.group(1).lower() == entry.get("raw_key", "").lower() \
        and m.group(2).strip() == action.strip()


# Source text kept between scans, so a redraw that asks about every bind reads each file once. A scan clears it
# (an edit that keeps the size and time stamp is seen at the next scan), and fresh=True always reads the disk.
_SOURCE_TEXT: dict = {}


def _forget_source_text() -> None:
    _SOURCE_TEXT.clear()


def _digest(text: str) -> int:
    """In-process fingerprint of a file's text. CRLF counts as LF: changing line endings moves no line."""
    return hash(text.replace("\r\n", "\n"))


def source_digest_now(path: str):
    """The source_digest a scan of this file would give right now (None when it can't be read)."""
    try:
        if path.lower().endswith(".lua"):
            return _digest(_read_source(path, fresh=True))
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return hash(f.read())
    except OSError:
        return None


def peer_rows(entry: dict) -> list:
    """The binds in this entry's file as a scan would read them right now, with only the fields that tell
    two binds apart (file, system, key, action, line, column, line text). [] when the file can't be read."""
    path, system = entry.get("source_file", ""), entry.get("system", "")
    base = {"source_file": path, "system": system}
    try:
        if path.lower().endswith(".lua"):
            with open(path, "r", encoding="utf-8", errors="surrogateescape", newline="") as f:
                text = f.read()
            starts = _lua_parsed(text)[3]
            rows = []
            for b in _lua_parsed(text)[1]:
                idx = b["line"]
                end = starts[idx] if idx < len(starts) else len(text)
                rows.append(dict(base, raw_key=b["key"], action=b["action"], line_num=idx, bind_col=b["col"],
                                 line_text=text[starts[idx - 1]:end].rstrip("\r\n")
                                 if 0 < idx <= len(starts) else ""))
            return rows
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
    except OSError:
        return []
    rows = []
    for idx, line in enumerate(lines, start=1):
        s = line.strip()
        m = None if not s or s.startswith(("//", ";")) else re.match(r"^bind\s+(\S+)\s+(.+)$", s, re.IGNORECASE)
        if m:
            rows.append(dict(base, raw_key=m.group(1), action=m.group(2).strip(), line_num=idx,
                             line_text=line.rstrip("\r\n")))
    return rows


def _text_digest(path: str, text: str) -> int:
    """The source_digest of `text` (as _read_source gives it) for this file: what a scan of those bytes reads."""
    if path.lower().endswith(".lua"):
        return _digest(text)
    # Scripts are scanned as UTF-8 with bad bytes dropped and every kind of line break read as LF.
    plain = text.encode("utf-8", "surrogateescape").decode("utf-8", "ignore")
    return hash(plain.replace("\r\n", "\n").replace("\r", "\n"))


def _read_source(path: str, fresh: bool = True) -> str:
    """The file's text with its own line endings; bytes that aren't UTF-8 kept via surrogateescape."""
    st = os.stat(path)
    stamp = (st.st_size, st.st_mtime_ns, st.st_ino)
    kept = None if fresh else _SOURCE_TEXT.get(path)
    if kept is not None and kept[0] == stamp:
        return kept[1]
    with open(path, "r", encoding="utf-8", errors="surrogateescape", newline="") as f:
        text = f.read()
    if len(_SOURCE_TEXT) > 500:
        _SOURCE_TEXT.clear()
    _SOURCE_TEXT[path] = (stamp, text)
    return text


def _replace_source(path: str, before: str, new_text: str) -> bool:
    """Backs the file up, then writes new_text only if the file and its backup still hold exactly the bytes
    that were read as `before`. An edit made by another program while Nexus was backing up is left in place
    (False) instead of being overwritten by a rewrite of the older text."""
    from .windower import backup_file

    want = before.encode("utf-8", "surrogateescape")
    kept_path = backup_file(path)
    try:
        with open(path, "rb") as f:
            now = f.read()
        kept = want
        if kept_path:
            with open(kept_path, "rb") as f:
                kept = f.read()
    except OSError:
        return False
    if now != want or kept != want:
        return False
    _SOURCE_TEXT.pop(path, None)
    with open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(new_text)
    return True


def _edit_bind_line(entry: dict, transform, write: bool = True, fresh: bool = True,
                    expect_digest=None, written: dict = None) -> bool:
    """Windower scripts: applies transform(line) -> new line to the entry's source line, after a backup.
    write=False only reports whether the edit would be made; with fresh=False it may use the text from the
    last read since the scan. With expect_digest, the text read here must have that source_digest; `written`
    gets path -> the source_digest of what was written."""
    path, line_num = entry.get("source_file", ""), int(entry.get("line_num") or 0)
    if not entry.get("editable_file") or not os.path.isfile(path) or line_num < 1:
        return False
    # newline="" and surrogateescape keep the file's own line endings and any bytes that aren't UTF-8.
    text = _read_source(path, fresh=fresh or write)
    if expect_digest is not None and _text_digest(path, text) != expect_digest:
        return False                     # the file changed since it was checked: the line may be another bind
    lines = io.StringIO(text, newline="").readlines()
    if line_num > len(lines) or not _script_line_matches(lines[line_num - 1], entry):
        return False                     # the file changed since the scan: this line isn't that bind any more
    new_line = transform(lines[line_num - 1])
    if new_line == lines[line_num - 1]:
        return False
    if not write:
        return True
    lines[line_num - 1] = new_line
    if not _replace_source(path, text, "".join(lines)):
        return False
    if written is not None:
        written[path] = _text_digest(path, "".join(lines))
    return True


# ---- Lua source: a small lexer, so binds are read and edited from real string literals in code ----

_LONG_OPEN_RE = re.compile(r"\[(=*)\[")
_EOL_RE = re.compile(r"[\r\n]")
_LONG_BREAK_RE = re.compile(r"\r\n|\n\r|\r|\n")
_LONG_FIRST_BREAK_RE = re.compile(r"\A(?:\r\n|\n\r|\r|\n)")
# The action may hold a line break: LuaJIT accepts an escaped newline, and the key is still bound.
_BIND_VALUE_RE = re.compile(r"\s*bind\s+([~!@^%$a-zA-Z0-9_-]+)\s+(.*\S)\s*", re.IGNORECASE | re.DOTALL)


def _lua_lex(text: str) -> list:
    """(kind, start, end) for every comment ('comment'), quoted string ('str') and long string ('lstr') in
    Lua source, across lines. Everything between them is code."""
    toks, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == "-" and text.startswith("--", i):
            m = _LONG_OPEN_RE.match(text, i + 2)
            if m:
                close = "]" + m.group(1) + "]"
                end = text.find(close, m.end())
                end = n if end == -1 else end + len(close)
            else:
                eol = _EOL_RE.search(text, i)
                end = n if eol is None else eol.start()
            toks.append(("comment", i, end))
            i = end
            continue
        if c in "'\"":
            j = i + 1
            while j < n and text[j] != c and text[j] not in "\r\n":
                if text[j] != "\\":
                    j += 1
                elif text.startswith(("\r\n", "\n\r"), j + 1):
                    j += 3                   # an escaped line break is one break, even as CRLF
                elif text.startswith("z", j + 1):
                    j += 2                   # \z skips the whitespace after it, line breaks included
                    while j < n and text[j] in " \t\r\n\f\v":
                        j += 1
                else:
                    j += 2
            closed = j < n and text[j] == c
            end = j + 1 if closed else min(j, n)
            # An unfinished quote (Lua won't run the file) is kept as a string, but never read as a bind.
            toks.append(("str" if closed else "ustr", i, end))
            i = end
            continue
        if c == "[":
            m = _LONG_OPEN_RE.match(text, i)
            if m:
                close = "]" + m.group(1) + "]"
                end = text.find(close, m.end())
                # An unfinished long string (Lua won't run the file) is kept as a string, never read as a bind.
                kind = "ulstr" if end == -1 else "lstr"
                end = n if end == -1 else end + len(close)
                toks.append((kind, i, end))
                i = end
                continue
        i += 1
    return toks


def _lua_mask(text: str, toks: list, strings: bool = True) -> str:
    """Same length as text: comments blanked to spaces; with strings=True every string literal becomes
    '"___"' too, so only code is left to look at. Line breaks are kept, so positions still line up."""
    chars = list(text)
    for kind, s, e in toks:
        if kind == "comment":
            fill = " "
        elif strings:
            fill = "_"
        else:
            continue
        for k in range(s, e):
            if chars[k] not in "\r\n":
                chars[k] = fill
        if kind != "comment":
            chars[s] = '"'
            if e - 1 > s and chars[e - 1] not in "\r\n":
                chars[e - 1] = '"'
    return "".join(chars)


def _strip_lua_comments(text: str) -> str:
    """The code part of Lua source: comments (line, block and multi-line block) blanked to spaces, so
    positions still match. '--' inside a string, quoted or long, is kept."""
    return _lua_mask(text, _lua_lex(text), strings=False)


def _lua_string_value(text: str, kind: str, s: int, e: int):
    """The text of a string literal as Lua sees it, or None when LuaJIT would refuse a quoted string's escapes."""
    raw = text[s:e]
    if kind == "lstr":
        m = _LONG_OPEN_RE.match(raw)
        close = "]" + m.group(1) + "]"
        body = raw[m.end():len(raw) - len(close)] if raw.endswith(close) and len(raw) >= m.end() + len(close) \
            else raw[m.end():]
        # LuaJIT reads every line break in a long string (CRLF, LFCR, CR or LF) as one LF, and skips a break
        # straight after the opening bracket. Only the value changes: source offsets come from the token.
        return _LONG_BREAK_RE.sub("\n", _LONG_FIRST_BREAK_RE.sub("", body, count=1))
    body = raw[1:-1] if len(raw) >= 2 and raw[-1] == raw[0] else raw[1:]
    # Escapes stand for bytes (\195\169 is one 'é', as in LuaJIT), so build bytes and decode once at the end.
    out, pos = bytearray(), 0
    for m in _LUA_ESCAPE_RE.finditer(body):
        out += body[pos:m.start()].encode("utf-8", "surrogateescape")
        piece = _lua_unescape(m)
        if piece is None:
            return None
        out += piece
        pos = m.end()
    out += body[pos:].encode("utf-8", "surrogateescape")
    return out.decode("utf-8", "surrogateescape")


# Every backslash is matched, valid escape or not; _lua_unescape says which ones LuaJIT refuses.
_LUA_ESCAPE_RE = re.compile(r"\\(?:(\r\n|\n\r|\r|\n)|(z)[ \t\r\n\f\v]*|x([0-9a-fA-F]{0,2})|([0-9]{1,3})"
                            r"|(u)(\{[0-9a-fA-F]*\}?)?|(.)|$)", re.S)
_LUA_SIMPLE_ESCAPES = {"a": "\a", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v",
                       "\\": "\\", "'": "'", '"': '"'}


def _lua_unescape(m):
    """The bytes one escape in a quoted Lua string stands for (\\094 is '^', \\z skips ASCII space), or None for
    an escape LuaJIT refuses: \\256, \\xA, \\u{}, a surrogate, past U+10FFFF, \\q, a backslash at the end."""
    brk, z, hexa, dec, u, uni, other = m.groups()
    if brk is not None:
        return b"\n"
    if z is not None:
        return b""
    if hexa is not None:
        return bytes([int(hexa, 16)]) if len(hexa) == 2 else None
    if dec is not None:
        return bytes([int(dec)]) if int(dec) < 256 else None
    if u is not None:
        if not uni or len(uni) < 3 or not uni.endswith("}"):
            return None
        code = int(uni[1:-1], 16)
        if code > 0x10FFFF or 0xD800 <= code <= 0xDFFF:
            return None
        return chr(code).encode("utf-8")
    if other is not None and other in _LUA_SIMPLE_ESCAPES:
        return _LUA_SIMPLE_ESCAPES[other].encode()
    return None


def _line_starts(text: str) -> list:
    """Offsets where each line starts, split the way readlines(newline='') splits (\r\n, \r or \n)."""
    starts = [0]
    for m in re.finditer(r"\r\n|\r|\n", text):
        if m.end() < len(text):
            starts.append(m.end())
    return starts


# Parse results per exact file text, so every row of one file (a redraw asks about each) shares one parse.
_LUA_PARSED: dict = {}


def _lua_parsed(text: str) -> tuple:
    """(toks, binds, mask, line starts) for this text. Keyed by the text itself, so any edit is a new entry.
    Callers must not change what they get back."""
    got = _LUA_PARSED.get(text)
    if got is None:
        if len(_LUA_PARSED) > 160:
            _LUA_PARSED.clear()
        toks = _lua_lex(text)
        got = (toks, _lua_binds(text, toks), _lua_mask(text, toks), _line_starts(text))
        _LUA_PARSED[text] = got
    return got


def _lua_binds(text: str, toks: list = None) -> list:
    """Every string literal in code whose text is 'bind <key> <action>': key, action, 1-based line, column
    and the token itself. A one-line literal counts wherever it is (binds are often built indirectly); one
    whose action runs over several lines counts only when it is the argument of a send_command call (with or
    without brackets, as obj:send_command or windower.send_command too).
    A literal that is only part of a value (joined with '..', or ('...'):upper()) doesn't count by itself:
    when the whole send_command argument is made of literals, '..' and :upper()/:lower(), the command it
    sends is worked out and listed instead ("computed": Turn off leaves those alone). After the file
    declares its own send_command (local function send_command, local x, send_command, function send_command,
    or a global send_command = ...)
    plain send_command(...) calls are that function, not Windower's, and are skipped; windower.send_command
    still counts. (Block scope isn't tracked: the declaration counts to the end of the file.)"""
    from bisect import bisect_right
    toks = _lua_lex(text) if toks is None else toks
    starts = _line_starts(text)
    mask = _lua_mask(text, toks)
    str_ends = {te: ts for k, ts, te in toks if k in ("str", "lstr")}
    shadow_from = len(mask) + 1
    for shadow in _SHADOW_RE.finditer(mask):
        if shadow.group(0).startswith("send_command"):
            # A global assignment `send_command = ...`, but not a table field `{send_command = f}`
            b = _skip_space_back(mask, shadow.start())
            if b > 0 and mask[b - 1] in "{,":
                continue
        shadow_from = shadow.start()
        break

    def shadowed(start):
        return start > shadow_from and mask.startswith("send_command", start)

    def place(s):
        line = bisect_right(starts, s)
        return line, s - starts[line - 1]

    found = []
    for kind, s, e in toks:
        if kind in ("comment", "ustr", "ulstr"):
            continue
        value = _lua_string_value(text, kind, s, e)
        m = value is not None and _BIND_VALUE_RE.fullmatch(value)
        if not m:
            continue
        head = _call_head(mask, s)
        if head is not None and head[1] and shadowed(head[0]):
            continue
        if _literal_is_operand(mask, s, str_ends):
            continue
        if ("\n" in m.group(2) or "\r" in m.group(2)) and head is None:
            continue
        line, col = place(s)
        found.append({"key": m.group(1), "action": m.group(2).strip(), "line": line, "col": col,
                      "tok": (kind, s, e)})
    by_start = {ts: (k, ts, te) for k, ts, te in toks if k in ("str", "lstr")}
    for call in _CALL_OPEN_RE.finditer(mask):
        head = _send_command_before(mask, _skip_space_back(mask, call.start() + len("send_command")))
        if head is None or (head[1] and shadowed(head[0])):
            continue
        folded = _fold_lua_string(text, mask, by_start, call.end())
        if folded is None:
            continue
        value, first, ops, end = folded
        m = ops and _BIND_VALUE_RE.fullmatch(value)
        nxt = mask[end:].lstrip()[:1]
        if not m or nxt not in (")", ","):
            continue
        line, col = place(first[1])
        found.append({"key": m.group(1), "action": m.group(2).strip(), "line": line, "col": col,
                      "tok": first, "computed": True})
    found.sort(key=lambda b: b["tok"][1])
    return found


# A declaration that makes plain send_command(...) a function of the file's own.
_SHADOW_RE = re.compile(r"(?<![\w.:])(?:local\s+function\s+|function\s+|local\s+(?:[A-Za-z_]\w*\s*(?:<\s*\w+\s*>)?"
                        r"\s*,\s*)*)send_command(?!\w)|(?<![\w.:])send_command\s*=(?!=)")
_CALL_OPEN_RE = re.compile(r"(?<![\w])send_command\s*\(")
_NOT_CALLEE_WORDS = {"and", "or", "not", "return", "in", "then", "do", "else", "elseif", "if", "while",
                     "until", "local", "repeat", "end"}


def _follows_callee(mask: str, j: int) -> bool:
    """True when the code just before position j (spaces skipped) can be called: a name that isn't a keyword,
    or a closing ')' / ']' / quote. A literal there is a bracket-less call argument: f'x', f[[x]]."""
    j = _skip_space_back(mask, j)
    if j == 0:
        return False
    if mask[j - 1] in ")]\"'":
        return True
    k = j
    while k > 0 and _is_ident_char(mask[k - 1]):
        k -= 1
    word = mask[k:j]
    return bool(word) and not word[0].isdigit() and word not in _NOT_CALLEE_WORDS


def _ends_with_word(mask: str, j: int, word: str) -> bool:
    return mask[:j].endswith(word) and (j == len(word) or not _is_ident_char(mask[j - len(word) - 1]))


_LUA_NUMBER_RE = re.compile(r"(?:0[xX][0-9a-fA-F]*(?:\.[0-9a-fA-F]*)?(?:[pP][+-]?\d+)?"
                            r"|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)(?:[uU]?[lL][lL]|[iI])?")


def _truthy_atom_start(mask: str, end: int, str_ends: dict):
    """Where a value that is always true ends at `end` (exclusive) starts: a string literal, a number (0 is
    true in Lua), `true`, or one of those in brackets of its own. None for anything else."""
    s = str_ends.get(end)
    if s is not None:
        return s
    if end > 0 and mask[end - 1] == ")":
        depth, p = 0, end - 1
        while p >= 0:
            if mask[p] == ")":
                depth += 1
            elif mask[p] == "(":
                depth -= 1
                if depth == 0:
                    break
            p -= 1
        if p < 0 or _follows_callee(mask, p):
            return None                  # f(...) is a call: its result isn't known
        inner_start, inner_end = _skip_space_fwd(mask, p + 1), _skip_space_back(mask, end - 1)
        if inner_end > inner_start and _truthy_atom_start(mask, inner_end, str_ends) == inner_start:
            return p
        return None
    k = end
    while k > 0 and (_is_ident_char(mask[k - 1]) or mask[k - 1] == "."):
        k -= 1
    word = mask[k:end]
    if word == "true" or (word[:1].isdigit() or (word[:1] == "." and word[1:2].isdigit())) \
            and _LUA_NUMBER_RE.fullmatch(word):
        return k
    return None


def _literal_is_operand(mask: str, s: int, str_ends: dict = None) -> bool:
    """True when the literal starting at s is joined with '..' or has a method/index applied, maybe through
    brackets of its own, or is an operand of not/and/or whose value can't be it: its text isn't the value
    that gets used. A bracket-less call argument (f'x' .. y) isn't: what follows applies to the call."""
    if _follows_callee(mask, s):
        return False
    j = _skip_space_back(mask, s)
    opens = 0
    while j > 0 and mask[j - 1] == "(":
        opens += 1
        j = _skip_space_back(mask, j - 1)
    grouping = opens
    if opens:
        k = j
        while k > 0 and _is_ident_char(mask[k - 1]):
            k -= 1
        word = mask[k:j]
        if (word and word not in _NOT_CALLEE_WORDS) or (j > 0 and mask[j - 1] in ")]\"'"):
            grouping -= 1              # the outer '(' calls a function: the literal is its argument
    if grouping == opens and mask[:j].endswith(".."):
        return True
    if grouping == opens and _ends_with_word(mask, j, "not"):
        return True                      # not 'x' is false
    if grouping == opens and _ends_with_word(mask, j, "or") and str_ends:
        # 'a' or 'x': a string is always true, so 'x' is never used (unless 'a' is itself a call argument)
        # The literal must be the whole left side: in `c and 'a' or 'x'` the left side is `c and 'a'`.
        left_end = _skip_space_back(mask, j - 2)
        left = _truthy_atom_start(mask, left_end, str_ends)
        if left is not None:
            b = _skip_space_back(mask, left)
            starts_expr = b == 0 or (mask[b - 1] in "(,={;" and mask[b - 2:b] not in ("==", "~=", "<=", ">=")) or \
                any(_ends_with_word(mask, b, w) for w in ("return", "then", "do", "else", "in", "end", "until"))
            plain_literal = str_ends.get(left_end) == left
            if starts_expr and not (plain_literal and _literal_is_operand(mask, left, str_ends)):
                return True
    m = _MASKED_STRING_RE.match(mask, s)
    end = s + 1 if m is None else m.end()
    for _ in range(grouping):
        nxt = _skip_space_fwd(mask, end)
        if not mask.startswith(")", nxt):
            break
        end = nxt + 1
    rest = mask[_skip_space_fwd(mask, end):]
    if re.match(r"and(?!\w)", rest):
        return True                      # 'x' and y gives y
    return rest.startswith(("..", "[")) or (rest[:1] in (".", ":") and not rest.startswith("::"))


def _skip_space_fwd(mask: str, j: int) -> int:
    while j < len(mask) and mask[j].isspace():
        j += 1
    return j


def _fold_lua_string(text: str, mask: str, by_start: dict, pos: int):
    """Reads a string expression at pos made only of literals, brackets, '..' and :upper()/:lower() on a
    bracketed value. (value, first literal token, operations used, end) or None for anything else."""
    def term(p):
        p = _skip_space_fwd(mask, p)
        tok = by_start.get(p)
        if tok is not None:
            v = _lua_string_value(text, tok[0], tok[1], tok[2])
            return None if v is None else (v, tok, 0, tok[2])
        if not mask.startswith("(", p):
            return None
        inner = concat(p + 1)
        if inner is None:
            return None
        v, first, ops, p = inner
        p = _skip_space_fwd(mask, p)
        if not mask.startswith(")", p):
            return None
        p += 1
        while True:
            m = _METHOD_RE.match(mask, _skip_space_fwd(mask, p))
            if m is None:
                return v, first, ops, p
            v = v.translate(_ASCII_UPPER if m.group(1) == "upper" else _ASCII_LOWER)   # LuaJIT changes ASCII only
            ops += 1
            p = m.end()

    def concat(p):
        left = term(p)
        if left is None:
            return None
        v, first, ops, p = left
        while True:
            q = _skip_space_fwd(mask, p)
            if not mask.startswith("..", q) or mask.startswith("...", q):
                return v, first, ops, p
            right = term(q + 2)
            if right is None:
                return None
            v, ops, p = v + right[0], ops + right[2] + 1, right[3]

    return concat(pos)


_METHOD_RE = re.compile(r":\s*(upper|lower)\s*\(\s*\)")
_ASCII_UPPER = str.maketrans("abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
_ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def _line_has_bind(line: str, raw_key: str, is_lua: bool = False) -> bool:
    """True when `line` still binds `raw_key` (as the scanner saw it). In Lua, only string literals in code count."""
    if not raw_key:
        return False
    if is_lua:
        return any(b["key"].lower() == raw_key.lower() for b in _lua_binds(line))
    return re.search(r"\bbind\s+" + re.escape(raw_key) + r"(?=[\s'\"]|$)", line, re.IGNORECASE) is not None


def _pick_lua_bind(binds: list, entry: dict):
    """The one bind in `binds` this entry means, or None when the file changed or it can't be told apart."""
    line_num, raw_key = int(entry.get("line_num") or 0), (entry.get("raw_key") or "").lower()
    cands = [b for b in binds if b["line"] == line_num and b["key"].lower() == raw_key]
    for field, value in (("action", entry.get("action")), ("col", entry.get("bind_col"))):
        if value not in (None, "") and len(cands) > 1:
            narrowed = [b for b in cands if b[field] == value]
            cands = narrowed or cands
    if len(cands) == 1 and entry.get("action") not in (None, "") and cands[0]["action"] != entry["action"]:
        return None                      # same key on that line, but a different bind now
    return cands[0] if len(cands) == 1 else None


def _edit_lua_bind(entry: dict, op, write: bool = True, text: str = None,
                   expect_digest=None, written: dict = None) -> bool:
    """Lua files: op(text, toks, bind) -> new text (or None to refuse) for the one bind this entry means.
    The whole file is lexed, so comments and strings that run over several lines are read correctly.
    write=False only reports whether the edit would be made; `text` (dry runs only) is the file as just read.
    With expect_digest, the text read here must have that source_digest; `written` gets path -> the
    source_digest of what was written."""
    path = entry.get("source_file", "")
    if not entry.get("editable_file") or not os.path.isfile(path) or int(entry.get("line_num") or 0) < 1:
        return False
    if text is None or write:
        text = _read_source(path)
    if expect_digest is not None and _text_digest(path, text) != expect_digest:
        return False                     # the file changed since it was checked: the line may be another bind
    toks, binds = _lua_parsed(text)[:2]
    bind = _pick_lua_bind(binds, entry)
    if bind is None:
        return False
    new_text = op(text, toks, bind)
    if new_text is None or new_text == text:
        return False
    if not write:
        return True
    if not _replace_source(path, text, new_text):
        return False
    if written is not None:
        written[path] = _text_digest(path, new_text)
    return True


def _is_ident_char(c: str) -> bool:
    return c.isalnum() or c == "_"


def _skip_space_back(mask: str, j: int) -> int:
    while j > 0 and mask[j - 1].isspace():
        j -= 1
    return j


def _call_head(mask: str, s: int):
    """The send_command call whose argument is the string literal starting at s, as (start, plain, parens),
    or None. parens is how many '(' open before the literal (0 for send_command'...'; 2 for send_command(('...'))).
    `mask` is _lua_mask output, so comments are spaces and any gap of comments and line breaks is skipped.
    Lua's call forms all count: send_command(...), send_command'...', send_command[[...]], with spaces
    anywhere. plain=True for send_command / windower.send_command, which Turn off can remove (start is where
    the statement begins); False for another object's send_command (obj:send_command, a.send_command)."""
    j = _skip_space_back(mask, s)
    parens = 0
    while j > 0 and mask[j - 1] == "(":
        parens += 1
        j = _skip_space_back(mask, j - 1)
    if parens:
        # The literal must be the whole argument: send_command(('x')) counts; send_command([[x]] == y) and
        # send_command(('x'):len()) don't. A first argument followed by more (',') still counts, as before.
        after, nxt = _after_literal(mask, s)
        if after < parens and not (after == parens - 1 and nxt == ","):
            return None
    head = _send_command_before(mask, j)
    return None if head is None else (head[0], head[1], parens)


def _send_command_before(mask: str, j: int):
    """(start, plain) when the code just before position j (spaces already skipped) is a send_command name a
    call can follow, else None. See _call_head for plain."""
    name = "send_command"
    k = j - len(name)
    if k < 0 or mask[k:j] != name or (k > 0 and _is_ident_char(mask[k - 1])):
        return None
    q = _skip_space_back(mask, k)
    if q == 0 or mask[q - 1] not in ".:" or mask[q - 2:q] == "::":   # '::' ends a LuaJIT label, not obj:
        # `local send_command`, `goto send_command` and `function send_command` name something: what follows
        # on the next line is a statement of its own, not a call.
        # The keyword can only end right there, so search just the last 8 characters (the lookbehind still sees
        # the character before them): searching from 0 made every call rescan the whole file so far.
        end = _skip_name_list_back(mask, q)
        if _NAMING_KEYWORD_RE.search(mask, max(0, end - len("function")), end):
            return None
        return (k, True)
    if mask[q - 1] == ".":
        r = _skip_space_back(mask, q - 1)
        w = r - len("windower")
        if w >= 0 and mask[w:r] == "windower" and (w == 0 or not _is_ident_char(mask[w - 1])):
            before = _skip_space_back(mask, w)
            if before == 0 or mask[before - 1] not in ".:":
                return (w, True)
    return (q - 1, False)


def _skip_name_list_back(mask: str, q: int) -> int:
    """Where a `a, b, ` list of names (with LuaJIT <attribs>) ends before position q, so `local x, send_command`
    is read as naming send_command too. q itself when no ',' comes before it."""
    while True:
        j = _skip_space_back(mask, q)
        if j == 0 or mask[j - 1] != ",":
            return j
        j = _skip_space_back(mask, j - 1)
        if j > 0 and mask[j - 1] == ">":         # local x <const>, y
            lt = mask.rfind("<", 0, j - 1)
            if lt == -1:
                return j
            j = _skip_space_back(mask, lt)
        k = j
        while k > 0 and _is_ident_char(mask[k - 1]):
            k -= 1
        if k == j:
            return j
        q = k


_NAMING_KEYWORD_RE = re.compile(r"(?<![\w])(?:local|goto|function)\Z")
_MASKED_STRING_RE = re.compile(r"'[^']*'|\"[^\"]*\"|\[(=*)\[.*?\]\1\]", re.DOTALL)
_CLOSE_PARENS_RE = re.compile(r"(?:\s*\))*")


def _after_literal(mask: str, s: int):
    """(how many ')' follow the literal starting at s with only spaces between, the next code character after
    those ')'). Masked strings keep their delimiters, so the literal's end is found in the mask itself."""
    m = _MASKED_STRING_RE.match(mask, s)
    end = s + 1 if m is None else m.end()
    closed = _CLOSE_PARENS_RE.match(mask, end)
    return closed.group(0).count(")"), mask[closed.end():].lstrip()[:1]


# Code that would still need the call as a value: removing it there would break the Lua.
# (A LuaJIT label `::name::` ends in ':' too, but it's a statement of its own, so '::' doesn't count.)
_BAD_BEFORE_RE = re.compile(
    r"(?:[(\[{,=<>~+\-*/%^#.]|(?<!:):|(?<![\w])(?:and|or|not|if|elseif|while|until|return|in|local|function|for))\Z")
# (`do` after a call starts a block of its own; `while`/`for ... in` before it are caught by _BAD_BEFORE_RE.)
_BAD_AFTER_RE = re.compile(r"(?:[.:(\[{)\]}'\"=~<>+\-*/%^#,]|(?:and|or|then)(?![\w]))")


def _disable_lua_span(text: str, toks: list, bind: dict):
    """(statement start, end, mask, line starts) of the send_command statement Turn off would remove, or None
    when it can't be removed on its own. _disable_lua_op always changes the text when this isn't None."""
    if bind.get("computed"):
        return None                      # the command is worked out from several pieces: leave the code alone
    _kind, s, e = bind["tok"]
    parsed = _LUA_PARSED.get(text)
    if parsed is not None and parsed[0] is toks:
        mask, starts = parsed[2], parsed[3]
    else:
        mask, starts = _lua_mask(text, toks), _line_starts(text)
    head = _call_head(mask, s)
    if head is None or not head[1]:
        return None
    stmt_start = head[0]
    tail = re.compile(r"(?:\s*\)){%d}(?:[ \t]*;)?" % head[2]).match(mask, e)
    if tail is None:
        return None
    stmt_end = tail.end()
    # Only the last few characters before and after matter (the longest word checked is 8 letters).
    b = _skip_space_back(mask, stmt_start)
    a = _skip_space_fwd(mask, stmt_end)
    if _BAD_BEFORE_RE.search(mask[max(0, b - 16):b]) or _BAD_AFTER_RE.match(mask, a):
        return None
    return stmt_start, stmt_end, mask, starts


def _disable_lua_op(text: str, toks: list, bind: dict):
    """Turns off the send_command statement holding this bind (with or without brackets). A line that is
    only that statement is commented out with '--'; otherwise the statement itself is wrapped in a block
    comment, which may run over several lines. None when the call isn't a statement of its own (inside an
    if test, an assignment, ...) so removing it would change other code or break the file."""
    span = _disable_lua_span(text, toks, bind)
    if span is None:
        return None
    stmt_start, stmt_end, mask, starts = span
    from bisect import bisect_right
    line_start = starts[bisect_right(starts, stmt_start) - 1]
    eol = _EOL_RE.search(text, line_start)
    line_end = len(text) if eol is None else eol.start()
    # Is the line's start inside a comment or string that began on an earlier line? Then a leading '--'
    # would only be text inside it: wrap the statement itself instead.
    starts_inside = any(ts < line_start < te for _k, ts, te in toks)
    # A comment or string that opens on this line and runs past its end (a trailing --[=[ ...) would lose
    # its opener to a leading '--' and leave its body as code: wrap the statement instead.
    runs_on = any(line_start <= ts < line_end < te for _k, ts, te in toks)
    one_line = stmt_end <= line_end
    if one_line and not starts_inside and not runs_on and not mask[line_start:stmt_start].strip() \
            and not mask[stmt_end:line_end].strip():
        return text[:line_start] + "-- [disabled by Vana'diel Nexus] " + text[line_start:]
    stmt = text[stmt_start:stmt_end].rstrip()
    level = "="
    while ("]" + level + "]") in stmt:
        level += "="
    wrapped = f"--[{level}[disabled by Vana'diel Nexus: {stmt}]{level}]"
    return text[:stmt_start] + wrapped + text[stmt_start + len(stmt):]


def disable_bind(entry: dict, expect_digest=None, written: dict = None) -> bool:
    """Turns off this bind in its file. In a .lua file only this bind's send_command(...) is turned off
    ('--' in front when it's alone on its line); if that call can't be removed on its own without touching
    other code, nothing changes (False). In Windower scripts the line is commented out with '//'.
    With expect_digest, nothing changes (False) unless the file still reads as that source_digest, checked
    on the very text that gets edited. `written` gets path -> the source_digest of what was written, so a
    second edit of the same file can check against Nexus's own output rather than a fresh read."""
    if expect_digest is not None and source_digest_now(entry.get("source_file", "")) != expect_digest:
        return False
    if entry.get("source_file", "").lower().endswith(".lua"):
        return _edit_lua_bind(entry, _disable_lua_op, expect_digest=expect_digest, written=written)
    return _edit_bind_line(entry, _disable_script_line, expect_digest=expect_digest, written=written)


def _disable_script_line(line: str) -> str:
    return "// [disabled by Vana'diel Nexus] " + line


_CAN_DISABLE_CACHE: dict = {}


def _can_disable_lua(entry: dict, path: str, text: str) -> bool:
    """Dry run of _edit_lua_bind(entry, _disable_lua_op) on text just read, sharing the file's parse."""
    if not entry.get("editable_file") or not os.path.isfile(path) or int(entry.get("line_num") or 0) < 1:
        return False
    toks, binds = _lua_parsed(text)[:2]
    bind = _pick_lua_bind(binds, entry)
    return bind is not None and _disable_lua_span(text, toks, bind) is not None


def can_disable_bind(entry: dict, fresh: bool = False) -> bool:
    """True when disable_bind would turn this bind off right now; nothing is written. A Windower script line
    can be commented out while it still holds that bind; a .lua call can't when it's part of other code.
    The page asks for every row on each redraw, so each file is read once per scan and answers are kept per
    file content (a hash of its text); fresh=True reads the file from disk again (Apply does)."""
    import hashlib

    path = entry.get("source_file", "")
    if not path.lower().endswith(".lua"):
        try:
            return _edit_bind_line(entry, _disable_script_line, write=False, fresh=fresh)
        except OSError:
            return False
    try:
        text = _read_source(path, fresh=fresh)
    except OSError:
        return False
    digest = hashlib.blake2b(text.encode("utf-8", "surrogateescape"), digest_size=16).digest()
    key = (path, digest, entry.get("line_num"), entry.get("raw_key"), entry.get("action"),
           entry.get("bind_col"), bool(entry.get("editable_file")))
    if fresh:
        _CAN_DISABLE_CACHE.pop(key, None)
    if key not in _CAN_DISABLE_CACHE:
        if len(_CAN_DISABLE_CACHE) > 2000:
            _CAN_DISABLE_CACHE.clear()
        _CAN_DISABLE_CACHE[key] = _can_disable_lua(entry, path, text)
    return _CAN_DISABLE_CACHE[key]


def rebind(entry: dict, new_key: str) -> bool:
    """Moves the bind to new_key (any format normalize_hotkey_string accepts) in its source file."""
    wkey = to_windower_bind_key(normalize_hotkey_string(new_key))
    raw_key = entry.get("raw_key", "")
    if entry.get("source_file", "").lower().endswith(".lua"):
        def op(text, _toks, bind):
            _kind, s, e = bind["tok"]
            m = re.compile(r"(?:['\"]|\[=*\[(?:\r\n|\n|\r)?)\s*bind\s+(" + re.escape(bind["key"]) + r")(?=\s)",
                           re.IGNORECASE).match(text, s, e)
            return None if m is None else text[:m.start(1)] + wkey + text[m.end(1):]
        return _edit_lua_bind(entry, op)
    pattern = re.compile(r"(bind\s+)" + re.escape(raw_key) + r"(?=\s)", re.IGNORECASE)

    def transform(line):
        m = pattern.search(line)
        return line if m is None else line[:m.start()] + m.group(1) + wkey + line[m.end():]
    return _edit_bind_line(entry, transform)
