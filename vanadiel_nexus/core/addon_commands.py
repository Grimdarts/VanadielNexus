"""Read-only command lists for installed Windower addons."""

import os
import re
import stat
from collections.abc import Mapping
from functools import lru_cache
from html import unescape
from pathlib import Path

MAX_BYTES = 128 * 1024
MAX_COMMANDS = 40
_NAME = re.compile(r'[a-zA-Z0-9_-]{1,64}')
_DOC_FILES = ('help.md', 'help.txt', 'help', 'readme.md', 'readme.txt', 'readme.rst', 'readme')
_DECLARATION = re.compile(
    r"""^[ \t]*_addon\.commands?\s*=\s*(?:\{([^{}]{1,1024})\}|(['"])([\w-]+)\2)""", re.M,
)
_ALIAS = re.compile(r"""(['"])([a-zA-Z0-9_-]{1,64})\1""")
_PREFIX = re.compile(r'^\s*(?:\|\s*)?(?:[-*+]\s+|\d+[.)]\s+)?')
_ARGUMENTS = re.compile(r'''[a-zA-Z0-9_<>\[\]() ?*.'"@:#/=,|+\-]*''')
_SEPARATOR = re.compile(r'\s+(?:--?|[–—]|\|)\s*|:\s+| {2,}|\t+')
_DESCRIPTION_PREFIX = re.compile(r'^(?:--?|[–—:|])\s*')
_SECTION = re.compile(r'(?:[\w -]+ - )?(?:command(?:s| list)?|usage|syntax|help)\s*:?', re.I)
_ABBREVIATION = re.compile(r'^\s*(?:[-*]\s+)?Abbreviation:\s*`?//([\w-]+)', re.I | re.M)
_EXPLICIT = re.compile(r'(//)?([a-zA-Z0-9_-]{1,64})(?:\s+(.*))?$')
_BARE_ARGS = re.compile(r'(?:<[^<>]+>|\[[^\[\]]+\]|\([^()]+\)|--[\w-]+|\.\.\.)(?:\s+|$)')
# A table heading or a sentence, not something a player can type.
_NOT_A_COMMAND = re.compile(r'(?:^|\s)commands?$|(?<!\.\.)[.:,;]$', re.I)
_SENTENCE = re.compile(r'[A-Z][^=({]*\s\S')
_GUIDANCE = 'See the addon help for details.'
_LUA_TOKEN = re.compile(
    r"""(?P<long>(?:--)?\[(?P<equals>=*)\[(?P<body>.*?)\](?P=equals)\])"""
    r"""|(?P<comment>--[^\r\n]*)"""
    r"""|(?P<quote>"(?:\\.|[^"\\\r\n])*"|'(?:\\.|[^'\\\r\n])*')"""
    r"""|\w+|\.\.|[^\s]""", re.S,
)

# Checked against each addon's command handler in the Windower distribution.
# Source file names are given with each result so the screen can show provenance.
_BUILTIN = {
    'azuresets': ('azuresets.lua', (
        ('//aset set <set name> [clearfirst|preservetraits]', 'Equips the spells in a saved Blue Magic set.'),
        ('//aset add <slot> <spell>', 'Sets a Blue Magic spell in the chosen slot.'),
        ('//aset save <set name>', 'Saves your equipped Blue Magic spells as a set.'),
        ('//aset delete <set name>', 'Deletes a saved Blue Magic set.'),
        ('//aset currentlist', 'Lists your equipped Blue Magic spells.'),
        ('//aset setlist', 'Lists saved Blue Magic sets.'),
        ('//aset spelllist <set name>', 'Shows the spells in a saved set.'),
        ('//aset removeall', 'Unsets all equipped Blue Magic spells.'),
        ('//aset help', 'Shows the AzureSets commands in chat.'),
    )),
    'battlemod': ('battlemod.lua', (
        ('//bm help', 'Shows the Battlemod commands in chat.'),
        ('//bm simplify', 'Toggles shorter custom battle messages.'),
        ('//bm condensetargets', 'Toggles combining battle messages with similar targets.'),
        ('//bm condensedamage', 'Toggles combining damage messages within an attack round.'),
        ('//bm sumdamage', 'Switches between a damage total and individual hits in condensed messages.'),
        ('//bm showownernames', 'Toggles pet owner names in battle messages.'),
        ('//bm showrollinfo', 'Toggles lucky and unlucky roll information.'),
        ('//bm reload', 'Reloads Battlemod settings.'),
    )),
    'cancel': ('cancel.lua', (
        ('//cancel <buff name or ID>', 'Removes a matching buff from your character.'),
    )),
    'checkparam': ('checkparam.lua', (
        ('//cp', 'Shows configured stat totals from your equipped gear.'),
    )),
    'distance': ('distance.lua', (
        ('//distance save', 'Saves your current Distance display settings.'),
    )),
    'equipviewer': ('equipviewer.lua', (
        ('//ev pos <x> <y>', 'Moves the equipment display to the given coordinates.'),
        ('//ev size <pixels>', 'Sets the equipment icon size in pixels.'),
        ('//ev scale <factor>', 'Sets the equipment icon size relative to 32 pixels.'),
        ('//ev opacity <value>', 'Sets equipment icon opacity.'),
        ('//ev transparency <value>', 'Sets equipment icon transparency.'),
        ('//ev background <red> <green> <blue> [alpha]', 'Sets the background color and optional opacity.'),
        ('//ev ammocount', 'Toggles the ammunition count.'),
        ('//ev encumbrance', 'Toggles markers on encumbered equipment slots.'),
        ('//ev hideonzone', 'Toggles hiding the display during zoning.'),
        ('//ev hideoncutscene', 'Toggles hiding the display during cutscenes.'),
        ('//ev justify', 'Switches the ammunition count between left and right alignment.'),
        ('//ev gamepath <path or default>', 'Sets the FFXI folder used to read equipment icons.'),
    )),
    'findall': ('findAll.lua', (
        ('//findall <item>', 'Searches saved inventories for matching items.'),
        ('//findall <item> --export=<file>', 'Saves matching inventory results to a CSV file.'),
    )),
    'gearswap': ('GearSwap.lua', (
        ('//gs c <command>', 'Passes a command to your GearSwap profile.'),
        ('//gs equip <set>', 'Equips a set from your loaded profile.'),
        ('//gs load <file>', 'Loads the named GearSwap profile.'),
        ('//gs reload', 'Reloads your current GearSwap profile.'),
        ('//gs showswaps', 'Toggles gear swap messages in chat.'),
        ('//gs help', 'Lists GearSwap commands in chat.'),
    )),
    'itemizer': ('itemizer.lua', (
        ('//get <item> [bag] [count]', 'Moves an item from a bag into Inventory.'),
        ('//put <item> <bag> [count]', 'Moves an item from Inventory into the chosen bag.'),
        ('//move <item> [source] <destination> [count]', 'Moves an item between bags.'),
        ('//stack', 'Combines partial item stacks in available bags.'),
    )),
    'organizer': ('organizer.lua', (
        ('//org freeze [bag] [file]', 'Saves current bag contents to a snapshot.'),
        ('//org get [bag] [file]', 'Moves items into the bags specified by a saved snapshot.'),
        ('//org tidy [bag] [file]', 'Moves items outside the snapshot out of active inventory.'),
        ('//org organize [bag] [file]', 'Gets the items in the snapshot, then tidies active inventory.'),
    )),
    'pointwatch': ('pointwatch.lua', (
        ('//pw show', 'Shows the Pointwatch display.'),
        ('//pw hide', 'Hides the Pointwatch display.'),
        ('//pw pos <x> <y>', 'Moves the display to the given coordinates.'),
        ('//pw size <points>', 'Changes the text size.'),
        ('//pw reload', 'Reloads the Pointwatch addon.'),
    )),
    'porter': ('porter.lua', (
        ('//porter', 'Shows items on slips where you have stored at least one item.'),
        ('//porter owned', 'Lists only the items you have stored on slips.'),
        ('//porter <slip number> [page] [owned]', 'Shows items on a slip, optionally limited to those you have stored.'),
        ('//porter find', 'Shows which bags contain your storage slips.'),
    )),
    'rolltracker': ('rolltracker.lua', (
        ('//rt help', 'Shows the RollTracker commands in chat.'),
        ('//rt autostop', 'Toggles stopping Double-Up when you land on a lucky roll.'),
        ('//rt luckyinfo', 'Toggles lucky and unlucky number information.'),
        ('//rt channel <roll|warn> <number>', 'Sets the chat channel number for roll or warning messages.'),
        ('//rt color <roll|bonus|lucky|unlucky|warn> <number>', 'Sets the chat color for a roll message type.'),
    )),
    'scoreboard': ('scoreboard.lua', (
        ('//sb help', 'Shows the Scoreboard commands in chat.'),
        ('//sb visible', 'Toggles the Scoreboard display.'),
        ('//sb pos <x> <y>', 'Moves the Scoreboard display to the given coordinates.'),
        ('//sb reset', 'Clears the recorded combat totals.'),
        ('//sb report [channel] [tell target]', 'Reports damage to chat.'),
        ('//sb reportstat <stat> [player] [channel] [tell target]', 'Reports a selected combat stat to chat.'),
        ('//sb stat <stat> [player]', 'Displays a selected combat stat using the current filters.'),
        ('//sb filter show', 'Shows the current mob filters.'),
        ('//sb filter add <mob pattern>', 'Adds a mob name or pattern to the filters.'),
        ('//sb filter clear', 'Clears the mob filters.'),
        ('//sb set <flag> <value>', 'Changes a Scoreboard setting.'),
    )),
    'send': ('send.lua', (
        ('//send <character> <command>', 'Runs a command on the named Windower character.'),
        ('//send @all <command>', 'Runs a command on all your connected Windower characters.'),
    )),
    'skillchains': ('Skillchains.lua', (
        ('//sc move', 'Shows the display so you can drag it to a new position.'),
        ('//sc ws [on|off]', 'Controls display of weapon skill follow-ups.'),
        ('//sc ma [on|off]', 'Controls display of magic follow-ups.'),
        ('//sc hidews [on|off]', 'Controls hiding weapon skill suggestions on Beastmaster.'),
        ('//sc save', 'Saves the Skillchains settings.'),
    )),
    'superwarp': ('superwarp.lua', (
        ('//sw help', 'Lists supported warp commands in chat.'),
        ('//sw <destination>', 'Finds a matching destination and attempts the warp.'),
        ('//sw hp <zone> [home point number]', 'Attempts a warp to a Home Point in the chosen zone.'),
        ('//sw wp <zone> [waypoint number]', 'Attempts a warp to a Waypoint in the chosen zone.'),
        ('//sw sg <zone>', 'Attempts a warp to the Survival Guide in the chosen zone.'),
        ('//sw cancel', 'Cancels the active Superwarp operation.'),
        ('//sw reset', 'Attempts to clear a stuck warp menu.'),
        ('//sw default', 'Switches between the legacy and newer default Home Points.'),
    )),
    'treasury': ('Treasury.lua', (
        ('//tr help', 'Shows the Treasury commands in chat.'),
        ('//tr lot add <item>', 'Adds an item to your automatic lot list.'),
        ('//tr pass add <item>', 'Adds an item to your automatic pass list.'),
        ('//tr lot remove <item>', 'Removes an item from your automatic lot list.'),
        ('//tr pass remove <item>', 'Removes an item from your automatic pass list.'),
        ('//tr lot list', 'Shows your automatic lot list.'),
        ('//tr pass list', 'Shows your automatic pass list.'),
        ('//tr done', 'Passes on treasure you have yet to lot or pass on.'),
        ('//tr autostack', 'Toggles automatic stacking of items.'),
    )),
    'vanadielnexus': ('VanadielNexus.lua', (
        ('//vn scan', 'Scans bags and storage slips and sends the scan to Nexus.'),
        ('//vn find <item>', 'Searches Nexus for the named item.'),
        ('//vn parse start', 'Starts or resumes the combat parser.'),
        ('//vn parse pause', 'Pauses the combat parser.'),
        ('//vn parse reset', 'Clears the current combat parse.'),
        ('//vn parse report <p|l|l2>', 'Posts a combat report to the selected chat channel.'),
        ('//vn stats [on|off|toggle|reset]', 'Shows, hides, or resets the stats overlay.'),
        ('//vn bags [on|off|toggle|reset]', 'Shows, hides, or resets the bag overlay.'),
        ('//vn loot', 'Shows everything in the treasure pool as pop-ups again.'),
        ('//vn loot [on|off|toggle|reset]', 'Shows, hides, or resets the loot pop-ups.'),
        ('//vn dock <parser|g13> [open|close|toggle]', 'Opens or closes a docked overlay.'),
        ('//vn layout', 'Enters or leaves overlay layout editing.'),
        ('//vn layout save', 'Saves the current overlay layout.'),
        ('//vn layout cancel', 'Closes layout editing without saving.'),
        ('//vn move <from bag> <to bag> <item ID> <count>', 'Moves items between Satchel, Sack, and Case.'),
        ('//vn move status [ID]', 'Checks a bag move.'),
        ('//vn move cancel [ID]', 'Cancels an active bag move.'),
    )),
    'xipivot': ('XIPivot.lua', (
        ('//pivot status', 'Shows the current DAT overlay setup and diagnostics.'),
        ('//pivot add <relative overlay path>', 'Registers a folder to search for DAT overlays.'),
        ('//pivot remove <relative overlay path>', 'Unregisters a DAT overlay folder.'),
        ('//pivot help', 'Shows the XIPivot commands in chat.'),
    )),
}


def _signature(path: Path) -> tuple | None:
    try:
        info = path.lstat()
    except (OSError, ValueError):
        return None
    if (not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES
            or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        return None
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


@lru_cache(maxsize=192)
def _read(path: Path, signature: tuple) -> str:
    try:
        # Use no-follow and nonblocking opens where available, and verify the opened file.
        flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0)
        flags |= getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
        with os.fdopen(os.open(path, flags), 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or (info.st_dev, info.st_ino) != signature[:2]:
                return ''
            raw = stream.read(MAX_BYTES + 1)
    except (OSError, ValueError):
        return ''
    if len(raw) > MAX_BYTES or b'\x00' in raw:
        return ''
    return raw.decode('utf-8-sig', errors='replace')


def _read_file(path: Path) -> str:
    signature = _signature(path)
    return _read(path, signature) if signature else ''


def _description(text: str) -> str:
    text = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'<[^>]*>', '', unescape(text))
    text = re.sub(r'`+|\*+|~~+|(?<!\w)_+|_+(?!\w)', '', text)
    text = ' '.join(text.strip().strip('|>#').split())
    return text if len(text) <= 160 else text[:159].rstrip() + '…'


def _example(line: str, aliases: frozenset[str], default_alias: str, implicit: bool,
             *, literal: bool = False) -> tuple[str, str] | None:
    prefix = _PREFIX.match(line)
    line = line[prefix.end():].strip().lstrip('*')
    quoted = re.match(r'^(`+)(.+?)\1(.*)$', line)
    if quoted:
        command, description = quoted[2], quoted[3]
    else:
        command, *after = _SEPARATOR.split(line.strip('*'), maxsplit=1)
        description = after[0] if after else ''
    command = command.strip().rstrip('|*').strip()
    match = _EXPLICIT.fullmatch(command)
    if not match or len(command) > 150 or _NOT_A_COMMAND.search(command):
        return None
    slashes, name, args = match.groups()
    if not _ARGUMENTS.fullmatch(args or ''):
        return None
    if slashes:
        if name.casefold() == 'lua' or name.casefold() not in aliases:
            return None
    elif name.casefold() in aliases and (implicit or (args and (quoted or literal))):
        command = '//' + command
    elif implicit:
        # An unprefixed example must look like syntax, a list entry or a labeled row.
        listed = not args and bool(prefix[0].strip())
        placeholders = args and ''.join(m[0] for m in _BARE_ARGS.finditer(args)).strip() == args
        if not (quoted or description or listed or command.isupper() or placeholders):
            return None
        command = f'//{default_alias} {command}'
    else:
        return None
    return command, _description(_DESCRIPTION_PREFIX.sub('', description.strip().lstrip('*').strip()))


@lru_cache(maxsize=96)
def _examples(text: str, aliases: frozenset[str], default_alias: str, *,
              literal: bool = False) -> tuple[tuple[str, str], ...]:
    rows: dict[str, tuple[str, str]] = {}
    if abbreviation := _ABBREVIATION.search(text):
        default_alias = abbreviation[1].casefold()
        aliases = aliases | {default_alias}
    section = False
    after_abbreviation = False
    pending = None
    for line in text.splitlines():
        heading = line.strip().strip('#*').strip()
        if _ABBREVIATION.match(line):
            after_abbreviation = True
            pending = None
            continue
        if _SECTION.fullmatch(heading) or line.lstrip().startswith('#'):
            section = bool(_SECTION.fullmatch(heading))
            after_abbreviation = False
            pending = None
            continue
        if not heading or heading.startswith('```') or re.fullmatch(r'[=-]{3,}', heading):
            continue
        implicit = section or (after_abbreviation and (
            line.lstrip().startswith('`') or bool(_SEPARATOR.search(line.lstrip()))))
        row = _example(line, aliases, default_alias, implicit, literal=literal)
        if row:
            command, description = row
            key = command.casefold()
            if key not in rows or not rows[key][1]:
                rows[key] = row
            pending = key if not rows[key][1] else None
        elif pending:
            following = _PREFIX.sub('', line, count=1)
            if not following.startswith(('/', '`', '|')) and not following.rstrip().endswith(':'):
                rows[pending] = rows[pending][0], _description(following)
            pending = None
        if len(rows) == MAX_COMMANDS:
            break
    return tuple((command, description or _GUIDANCE) for command, description in rows.values())


@lru_cache(maxsize=64)
def _lua_help(lua: str, aliases: frozenset[str], default_alias: str) -> tuple[tuple[str, str], ...]:
    # Tokenize comments and strings as units so apparent code inside them is never followed.
    tokens = [m for m in _LUA_TOKEN.finditer(lua) if not m['comment'] and not m[0].startswith('--')]
    words = [m[0] for m in tokens]
    lines = []
    rows = {}
    for i, token in enumerate(tokens):
        if token['long']:
            if re.search(r'\b(?:usage|help|commands?)\b', token['body'], re.I) or '//' in token['body']:
                for row in _examples(token['body'], aliases, default_alias, literal=True):
                    rows.setdefault(row[0].casefold(), row)
        elif token['quote']:
            log = words[max(0, i - 2):i] in (['log', '('], ['print', '('])
            chat = i >= 4 and words[i-4:i-2] == ['add_to_chat', '('] and words[i-1] == ','
            table = i > 0 and words[i-1] in ('{', ',') and words[i+1:i+2] in ([','], ['}'])
            if log or chat or table:
                value = re.sub(r'''\\([nrt'"\\])''', lambda m: {'n': '\n', 'r': '\n', 't': '\t'}.get(
                    m[1], m[1]), token[0][1:-1])
                lines.extend(value.splitlines())
    # Other strings in the code are not help: keep described rows, and only when there are at least two.
    printed = [row for row in _examples('\n'.join(lines), aliases, default_alias, literal=True)
               if _SENTENCE.match(row[1]) and row[1] != _GUIDANCE]
    for row in printed if len(printed) > 1 else ():
        rows.setdefault(row[0].casefold(), row)
    return tuple(rows.values())[:MAX_COMMANDS]


@lru_cache(maxsize=96)
def _declared_aliases(lua: str) -> tuple[str, ...]:
    declaration = _DECLARATION.search(_LUA_TOKEN.sub(
        lambda token: ' ' if token['long'] or token['comment'] else token[0], lua,
    ))
    return tuple(dict.fromkeys(
        (match[2] for match in _ALIAS.finditer(declaration[1])) if declaration and declaration[1]
        else (declaration[3],) if declaration else (),
    ))[:MAX_COMMANDS]


def commands_for(addon: Mapping) -> tuple[list[tuple[str, str]], str]:
    """Return (command/description rows, source label) for an Addons scan row."""
    name = addon.get('name', '')
    if addon.get('kind', 'addons') != 'addons' or not isinstance(name, str) or not _NAME.fullmatch(name):
        return [], ''
    key = name.casefold()
    if key in _BUILTIN:
        file, rows = _BUILTIN[key]
        return list(rows), f'Verified list ({file})'

    folder = addon.get('folder')
    if not folder:
        return [], ''
    try:
        root = Path(folder).resolve(strict=True)
    except (OSError, ValueError, TypeError, RuntimeError):
        return [], ''
    lua_file = root / f'{name}.lua'
    lua = _read_file(lua_file)
    aliases = _declared_aliases(lua)
    allowed = frozenset({key, *(alias.casefold() for alias in aliases)})
    default_alias = aliases[0] if aliases else key

    docs = None
    for filename in _DOC_FILES:
        path = root / filename
        if os.name != 'nt' and not path.exists():
            path = root / ('README' if filename.startswith('readme') else 'HELP')
            path = path.with_suffix(Path(filename).suffix)
        if rows := _examples(_read_file(path), allowed, default_alias):
            if any(description != _GUIDANCE for _, description in rows):
                return list(rows), path.name
            docs = docs or (rows, path.name)
    if rows := _lua_help(lua, allowed, default_alias):
        if not docs or any(description != _GUIDANCE for _, description in rows):
            return list(rows), f'{lua_file.name} help'
    if docs:
        rows, source = docs
        return list(rows), source
    if aliases:
        return [(f'//{alias}', '') for alias in aliases], f'{lua_file.name} command declaration'
    return [], ''
