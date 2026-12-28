"""Read declarative controls from installed addons and route commands to their character."""
import json
import logging
import re
import string
import time
from dataclasses import dataclass, fields, replace
from pathlib import Path

MAX_BYTES = 256 * 1024
LIVE_SECONDS = 15
MISSING_GRACE_SECONDS = 2
STOPPED_PAGE_SECONDS = 10     # an unloaded addon keeps its page this long, so a reload doesn't drop it
STALE_PAGE_SECONDS = 600      # no word at all (crash, long load): Offline first, then the page goes
KINDS = {"title", "section", "line", "switch", "number", "button"}
TONES = {"on", "off", "warn", "alert", "dim", "normal"}
ACTIONS = {"click", "minus", "plus"}
MAX_CHOICES = 40
# Optional layout words. Anything else is ignored, so an addon may use words a newer Nexus knows.
# main: the big switch at the top. beside: a button next to it. top: a notice there. head: in its group's title line.
ROLES = {"main", "beside", "top", "head"}
WORD = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,31}")
CLICK = re.compile(r"[A-Za-z0-9 _.\-+':]{1,120}")
CHARACTER = re.compile(r"[A-Za-z]{1,32}")
# An addon may draw its own sidebar icon: SVG path data in a 24x24 box, nothing else.
ICON_PATH = re.compile(r"[Mm][MmLlHhVvCcSsQqTtAaZz0-9 ,.\-]{1,2000}")
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class PanelRow:
    id: str
    kind: str
    label: str
    value: str = ""
    on: bool | None = None
    tone: str = "normal"
    click: str | None = None
    minus: str | None = None
    plus: str | None = None
    role: str = ""                              # one of ROLES, or ''
    heading: bool = False                       # starts a new group, whatever its kind
    cell: tuple[str, str] | None = None         # (line, column) in its group's table
    choices: tuple[tuple[str, str], ...] = ()   # (label, command) for a drop-down; the value is the current one


@dataclass(frozen=True)
class PanelSection:
    id: str
    title: str
    rows: tuple[PanelRow, ...]
    tab: str = ""


@dataclass(frozen=True)
class PanelItem:
    """A row with the section it came from: what a click needs to find it again."""
    section_id: str
    row: PanelRow


@dataclass(frozen=True)
class PanelGroup:
    """A titled block on the page."""
    tab: str
    title: str
    items: tuple[PanelItem, ...]
    head: tuple[PanelItem, ...] = ()            # controls in the title line


@dataclass(frozen=True)
class PanelLayout:
    main: PanelItem | None
    beside: tuple[PanelItem, ...]
    top: tuple[PanelItem, ...]
    groups: tuple[PanelGroup, ...]

    @property
    def tabs(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(group.tab for group in self.groups))


@dataclass(frozen=True)
class AddonPanel:
    path: Path
    addon: str
    title: str
    command: str
    character: str
    job: str
    updated: int
    running: bool
    sections: tuple[PanelSection, ...]
    icon: str = ""          # SVG path data, or '' for the standard panel icon
    leader: bool = False    # the character the others follow: its name gets a star

    def is_live(self, now: float | None = None) -> bool:
        age = (time.time() if now is None else now) - self.updated
        return self.running and 0 <= age < LIVE_SECONDS


def _text(data: dict, key: str, *, limit=512) -> str:
    value = data[key]
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(key)
    # JSON allows escaped lone surrogates, which Qt cannot display.
    value.encode("utf-8")
    return value


def _rows(items: list) -> tuple[PanelRow, ...]:
    if not isinstance(items, list):
        raise ValueError("rows")
    rows = []
    ids = set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("row")
        row = PanelRow(**{field.name: item[field.name] for field in fields(PanelRow) if field.name in item})
        if row.kind not in KINDS or row.tone not in TONES or (row.on is not None and type(row.on) is not bool):
            raise ValueError("row type")
        if not _text(item, "id") or row.id in ids:
            raise ValueError("row id")
        _text(item, "label")
        _text({"value": row.value}, "value")
        for action in ACTIONS:
            value = getattr(row, action)
            if value is not None and not isinstance(value, str):
                raise ValueError("action")
        cell = row.cell
        if cell is not None:
            if not isinstance(cell, list) or len(cell) != 2:
                raise ValueError("cell")
            cell = tuple(_text({"cell": part}, "cell", limit=80) for part in cell)
        choices = row.choices
        if not isinstance(choices, (list, tuple)) or len(choices) > MAX_CHOICES or any(
                not isinstance(c, list) or len(c) != 2 for c in choices):
            raise ValueError("choices")
        choices = tuple(tuple(_text({"choice": part}, "choice", limit=120) for part in c) for c in choices)
        ids.add(row.id)
        rows.append(replace(row, role=row.role if isinstance(row.role, str) and row.role in ROLES else "",
                            heading=row.heading is True, cell=cell, choices=choices))
    return tuple(rows)


def read_panel(path: Path) -> AddonPanel | None:
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return None
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict) or type(data.get("format")) is not int or data["format"] != 1:
            return None
        character = _text(data, "character")
        if not CHARACTER.fullmatch(character) or path.stem.casefold() != f"nexus_panel_{character.casefold()}":
            return None
        updated = data["updated"]
        running = data.get("running", True)
        if type(updated) is not int or not 0 <= updated < 10**12 or type(running) is not bool:
            return None
        if not isinstance(data["sections"], list):
            return None
        sections = tuple(PanelSection(_text(s, "id"), _text(s, "title"), _rows(s["rows"]),
                                      _text({"tab": s.get("tab", "")}, "tab", limit=40))
                         for s in data["sections"])
        if any(not s.id for s in sections) or len({s.id for s in sections}) != len(sections):
            return None
        addon, title = _text(data, "addon", limit=80), _text(data, "title", limit=80)
        if not addon.strip() or not title.strip():
            return None
        icon = data.get("icon")
        if not isinstance(icon, str) or not ICON_PATH.fullmatch(icon):
            icon = ""
        return AddonPanel(path, addon, title, _text(data, "command"), character, _text(data, "job"),
                          updated, running, sections, icon, data.get("leader") is True)
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return None


def _title(text: str) -> str:
    """Headings in capitals are toned down for the page. Short ones are job names (RDM, WHM)."""
    return string.capwords(text) if text.isupper() and len(text) > 3 else text


def layout(panel: AddonPanel) -> PanelLayout:
    """Sort a panel's rows into the page: what sits at the top, then titled groups under their tabs. Every row
    ends up somewhere. An addon that says nothing about layout gets one tab, with its own headings as groups."""
    main, beside, top, groups = None, [], [], []
    tabs = [section.tab for section in panel.sections if section.tab]
    for section in panel.sections:
        tab = section.tab or (tabs[0] if tabs else "")
        title, items, head = _title(section.title), [], []

        def close():
            if items or head:
                groups.append(PanelGroup(tab, title, tuple(items), tuple(head)))

        for row in section.rows:
            item = PanelItem(section.id, row)
            if row.role == "main" and main is None:
                main = item
            elif row.role == "beside":
                beside.append(item)
            elif row.role == "top":
                top.append(item)
            elif row.role == "head":
                head.append(item)
            elif row.heading or row.kind in ("title", "section"):
                close()
                title, items, head = _title(row.label), [], []
                if row.click or row.minus or row.plus or row.value:
                    head.append(item)
            else:
                items.append(item)
        close()
    return PanelLayout(main, tuple(beside), tuple(top), tuple(groups))


def favorite_key(row: PanelRow) -> str:
    """What a starred setting is remembered by: its command, which stays put when rows move or change their
    wording. '' for a row that isn't a setting."""
    command = row.click or row.minus or row.plus or ""
    return re.sub(r" (?:show|hide|on|off|up|down)$", "", command.strip().casefold())


def _keeps_page(panel: AddonPanel, now: float | None = None) -> bool:
    age = (time.time() if now is None else now) - panel.updated
    return age < (STALE_PAGE_SECONDS if panel.running else STOPPED_PAGE_SECONDS)


class PanelCatalog:
    """Poll the configured installation. Read only new or changed snapshots."""

    def __init__(self):
        self._cache = {}

    def scan(self, windower_dir: str, now: float | None = None) -> dict[str, list[AddonPanel]]:
        now = time.monotonic() if now is None else now
        cache = {}
        groups = {}
        if windower_dir:
            root = Path(windower_dir) / "addons"
            for path in sorted(root.glob("*/data/nexus_panel_*.json")):
                try:
                    stat = path.stat()
                except OSError:
                    continue
                stamp = (stat.st_mtime_ns, stat.st_size, stat.st_ino)
                cached = self._cache.get(path)
                panel = cached[1] if cached and cached[0] == stamp else read_panel(path)
                if panel is not None:
                    cache[path] = (stamp, panel, now)
            # Addons that can't replace a file atomically leave it missing for an
            # instant between two renames. Keep the last snapshot through that gap
            # so the card and the page don't flicker away.
            for path, entry in self._cache.items():
                if path not in cache and now - entry[2] < MISSING_GRACE_SECONDS:
                    cache[path] = entry
            for path in sorted(cache):
                groups.setdefault(path.parent.parent.name.casefold(), []).append(cache[path][1])
        self._cache = cache
        return {key: panels for key, panels in groups.items() if any(_keeps_page(p) for p in panels)}


def character_session(bridge, character: str) -> dict | None:
    matches = [s for s in bridge.sessions() if s["character"].casefold() == character.casefold()]
    return matches[0] if len(matches) == 1 else None


def _log_refusal(message: str, log_dir: Path | None) -> None:
    log.warning(message)
    if log_dir is not None:
        # The windowed executable has no stderr. Keep a local record without file-supplied text.
        try:
            with (log_dir / "addon-panel.log").open("a", encoding="utf-8") as stream:
                stream.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
        except OSError:
            pass


def _command(row: PanelRow, action: str) -> str | None:
    if action.startswith("choice:"):
        return dict(row.choices).get(action.removeprefix("choice:"))
    return getattr(row, action) if action in ACTIONS else None


def send_action(bridge, panel: AddonPanel, section_id: str, row: PanelRow, action: str,
                *, log_dir: Path | None = None) -> str | None:
    """Return a player-facing reason when a click could not be sent. Action: one of ACTIONS, or choice:<label>."""
    click = _command(row, action)
    if not WORD.fullmatch(panel.command) or not click or not click.strip() or not CLICK.fullmatch(click):
        _log_refusal("Refused an invalid addon panel command", log_dir)
        return "That control sent an invalid command."

    current = read_panel(panel.path)
    if current is None or not current.is_live():
        return f"{panel.character}'s addon panel is offline."
    if (current.addon, current.character, current.command) != (panel.addon, panel.character, panel.command):
        _log_refusal("Refused a command after the addon panel identity changed", log_dir)
        return "The addon panel changed. Try again."
    current_row = next((r for s in current.sections if s.id == section_id for r in s.rows if r.id == row.id), None)
    if current_row is None or _command(current_row, action) != click:
        return "That control changed. Try again."

    session = character_session(bridge, panel.character)
    if session is None or not bridge.send_to(panel.character, session["server"], f"CMD|{panel.command} {click}"):
        return f"Connect {panel.character}'s game to use this control."
    return None
