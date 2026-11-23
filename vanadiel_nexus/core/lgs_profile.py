"""Logitech Gaming Software (LGS) profile XML reader/writer for typed-text G13 keys. Qt-free."""
from dataclasses import dataclass
from datetime import datetime, timezone
import os
import re
import shutil
import tempfile
import uuid
import xml.etree.ElementTree as ET

from .framework_edit import Refusal

LGS_PROFILE_NS = 'http://www.logitech.com/Cassandra/2010.7/Profile'
LGS_MULTIKEY_NS = 'http://www.logitech.com/Cassandra/2010.1/Macros/MultiKey'
LHC_CATEGORY = 'Logitech.Gaming.LeftHandedController'
BANK_TO_SHIFTSTATE = {'M1': '1', 'M2': '2', 'M3': '3'}
SHIFTSTATE_TO_BANK = {'1': 'M1', '2': 'M2', '3': 'M3'}
FINDALL_TEXT = '//findall '
FINDALL_MACRO_NAME = 'Nexus: FindAll'
NEXUS_MACRO_PREFIX = 'Nexus: '

_MAX_LGS_BYTES = 2 * 1024 * 1024
_TYPED_TEXT_RE = re.compile(r'^[A-Za-z0-9/ _-]{1,40}$')
_ENTER_KEYS = frozenset({'ENTER', 'NUMENTER', 'RETURN'})
_GKEY_RE = re.compile(r'^G([1-9]|1[0-9]|2[0-2])$')
_MK_PREFIX = '_lgs_mk'


@dataclass(frozen=True)
class LgsProfileInfo:
    path: str
    name: str
    guid: str
    targets: tuple[str, ...]
    is_ffxi: bool
    typed_text_keys: dict[tuple[str, int], dict]


@dataclass(frozen=True)
class LgsWriteResult:
    profile_path: str
    backup_path: str
    bank: str
    key: int
    text: str


def default_lgs_profiles_dir() -> str:
    """Default per-user Logitech Gaming Software profiles directory on Windows."""
    local_app = os.environ.get('LOCALAPPDATA', '')
    if not local_app:
        return ''
    return os.path.join(local_app, 'Logitech', 'Logitech Gaming Software', 'profiles')


def build_multikey_steps(text: str) -> list[tuple[str, str]]:
    """Convert plain ASCII command prefix into LGS `<multikey>` steps without Enter."""
    if not isinstance(text, str) or not _TYPED_TEXT_RE.match(text):
        raise ValueError('Typed text must be 1 to 40 safe ASCII characters (letters, digits, /, space, -, _).')
    steps: list[tuple[str, str]] = []
    for ch in text:
        if ch == '/':
            steps.extend([('SLASH', 'down'), ('SLASH', 'up')])
        elif ch == ' ':
            steps.extend([('SPACEBAR', 'down'), ('SPACEBAR', 'up')])
        elif ch == '-':
            steps.extend([('MINUS', 'down'), ('MINUS', 'up')])
        elif ch == '_':
            steps.extend([('LSHIFT', 'down'), ('MINUS', 'down'), ('MINUS', 'up'), ('LSHIFT', 'up')])
        elif 'a' <= ch <= 'z':
            k = ch.upper()
            steps.extend([(k, 'down'), (k, 'up')])
        elif 'A' <= ch <= 'Z':
            steps.extend([('LSHIFT', 'down'), (ch, 'down'), (ch, 'up'), ('LSHIFT', 'up')])
        elif '0' <= ch <= '9':
            steps.extend([(ch, 'down'), (ch, 'up')])
        else:
            raise ValueError(f'Unsupported character in typed text: {ch!r}')
    return steps


def decode_multikey_element(multikey_el: ET.Element) -> str | None:
    """Decode an LGS `<multikey>` element back to plain text; returns None if Enter or unknown keys appear."""
    shift = False
    chars: list[str] = []
    for child in multikey_el:
        tag = child.tag.rsplit('}', 1)[-1]
        if tag != 'key':
            return None
        val = (child.attrib.get('value') or '').upper()
        direction = (child.attrib.get('direction') or '').lower()
        if val in _ENTER_KEYS:
            return None
        if val in ('LSHIFT', 'RSHIFT'):
            shift = direction == 'down'
            continue
        if direction != 'down':
            continue
        if val == 'SLASH':
            if shift:
                return None
            chars.append('/')
        elif val == 'SPACEBAR':
            chars.append(' ')
        elif val == 'MINUS':
            chars.append('_' if shift else '-')
        elif len(val) == 1 and 'A' <= val <= 'Z':
            chars.append(val if shift else val.lower())
        elif len(val) == 1 and '0' <= val <= '9' and not shift:
            chars.append(val)
        else:
            return None
    out = ''.join(chars)
    return out if out and _TYPED_TEXT_RE.match(out) else None


def _parse_profile_xml(profile_path: str) -> ET.Element | None:
    if not profile_path or os.path.islink(profile_path) or not os.path.isfile(profile_path):
        return None
    try:
        if os.path.getsize(profile_path) > _MAX_LGS_BYTES:
            return None
        with open(profile_path, 'r', encoding='utf-8') as handle:
            raw = handle.read()
    except (OSError, UnicodeDecodeError):
        return None
    if '<!DOCTYPE' in raw.upper() or '<!ENTITY' in raw.upper():
        return None
    try:
        return ET.fromstring(raw)
    except ET.ParseError:
        return None


def _tag(ns: str, name: str) -> str:
    return f'{{{ns}}}{name}'


def _find_profile_el(root: ET.Element) -> ET.Element | None:
    if root.tag == _tag(LGS_PROFILE_NS, 'profiles'):
        return root.find(_tag(LGS_PROFILE_NS, 'profile'))
    if root.tag.rsplit('}', 1)[-1] == 'profiles':
        for child in root:
            if child.tag.rsplit('}', 1)[-1] == 'profile':
                return child
    return None


def _profile_ns(root: ET.Element) -> str:
    if root.tag.startswith('{'):
        return root.tag[1:].split('}', 1)[0]
    return LGS_PROFILE_NS


def read_typed_text_assignments(profile_path: str) -> dict[tuple[str, int], dict]:
    """Return `{(bank, key): {'text': str, 'name': str, 'guid': str}}` for Nexus typed-text G-keys."""
    root = _parse_profile_xml(profile_path)
    if root is None:
        return {}
    ns = _profile_ns(root)
    profile = _find_profile_el(root)
    if profile is None:
        return {}

    macros_by_guid: dict[str, dict] = {}
    macros_el = profile.find(_tag(ns, 'macros'))
    if macros_el is not None:
        for macro in macros_el.findall(_tag(ns, 'macro')):
            guid = (macro.attrib.get('guid') or '').strip()
            name = macro.attrib.get('name') or ''
            if not guid or not name.startswith(NEXUS_MACRO_PREFIX):
                continue
            mk = macro.find(_tag(LGS_MULTIKEY_NS, 'multikey'))
            if mk is None:
                mk = next((c for c in macro if c.tag.rsplit('}', 1)[-1] == 'multikey'), None)
            if mk is None:
                continue
            decoded = decode_multikey_element(mk)
            if decoded is not None:
                macros_by_guid[guid.upper()] = {'text': decoded, 'name': name, 'guid': guid}

    out: dict[tuple[str, int], dict] = {}
    for assigns in profile.findall(_tag(ns, 'assignments')):
        if assigns.attrib.get('devicecategory') != LHC_CATEGORY:
            continue
        for assign in assigns.findall(_tag(ns, 'assignment')):
            ctx = (assign.attrib.get('contextid') or '').upper()
            shift = str(assign.attrib.get('shiftstate') or '1')
            m_key = _GKEY_RE.match(ctx)
            bank = SHIFTSTATE_TO_BANK.get(shift)
            if not m_key or not bank:
                continue
            guid = (assign.attrib.get('macroguid') or '').strip().upper()
            info = macros_by_guid.get(guid)
            if info:
                out[(bank, int(m_key.group(1)))] = dict(info)
    return out


def discover_lgs_profiles(profiles_dir: str | None = None) -> list[LgsProfileInfo]:
    """Discover LGS profile XMLs, sorted with FFXI / Windower profiles first."""
    base = default_lgs_profiles_dir() if profiles_dir is None else profiles_dir
    if not base or not os.path.isdir(base):
        return []
    out: list[LgsProfileInfo] = []
    try:
        entries = sorted(os.scandir(base), key=lambda e: e.name.casefold())
    except OSError:
        return []
    for entry in entries:
        if not entry.is_file() or not entry.name.lower().endswith('.xml'):
            continue
        root = _parse_profile_xml(entry.path)
        if root is None:
            continue
        ns = _profile_ns(root)
        profile = _find_profile_el(root)
        if profile is None:
            continue
        name = (profile.attrib.get('name') or entry.name).strip()
        guid = (profile.attrib.get('guid') or '').strip()
        targets = tuple(
            (t.attrib.get('path') or '').strip()
            for t in profile.findall(_tag(ns, 'target'))
            if (t.attrib.get('path') or '').strip()
        )
        hay = ' '.join([name, *targets]).casefold()
        is_ffxi = any(tok in hay for tok in ('ffxi', 'final fantasy', 'windower', 'pol.exe'))
        typed = read_typed_text_assignments(entry.path)
        out.append(LgsProfileInfo(
            path=entry.path,
            name=name,
            guid=guid,
            targets=targets,
            is_ffxi=is_ffxi,
            typed_text_keys=typed,
        ))
    out.sort(key=lambda p: (
        0 if p.is_ffxi else (1 if p.name.casefold() == 'default profile' else 2),
        p.name.casefold(),
        p.path.casefold(),
    ))
    return out


def _serialize_lgs_xml(root: ET.Element, ns: str) -> bytes:
    ET.register_namespace('', ns)
    ET.register_namespace(_MK_PREFIX, LGS_MULTIKEY_NS)
    ET.indent(root, space='  ')
    text = ET.tostring(root, encoding='unicode')
    text = text.replace(f' xmlns:{_MK_PREFIX}="{LGS_MULTIKEY_NS}"', '')
    text = text.replace(f'<{_MK_PREFIX}:multikey', f'<multikey xmlns="{LGS_MULTIKEY_NS}"')
    text = text.replace(f'</{_MK_PREFIX}:multikey>', '</multikey>')
    text = text.replace(f'<{_MK_PREFIX}:key', '<key').replace(f'</{_MK_PREFIX}:key>', '</key>')
    if not text.endswith('\n'):
        text += '\n'
    return ('<?xml version="1.0" encoding="utf-8"?>\n' + text).encode('utf-8')


def _backup_profile(profile_path: str, backup_dir: str) -> str:
    os.makedirs(backup_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(profile_path))[0]
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S%f')
    backup_path = os.path.join(backup_dir, f'{stem}.{stamp}.xml')
    shutil.copy2(profile_path, backup_path)
    return backup_path


def _atomic_write_bytes(path: str, payload: bytes) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    fd, tmp_path = tempfile.mkstemp(prefix='.lgs-', suffix='.tmp', dir=parent)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        raise


def set_typed_text_key(
    profile_path: str,
    bank: str,
    key: int,
    text: str = FINDALL_TEXT,
    *,
    backup_dir: str,
    macro_name: str = FINDALL_MACRO_NAME,
) -> LgsWriteResult | Refusal:
    """Bind `bank` + `G<key>` in an LGS profile XML to type `text` without pressing Enter."""
    bank_norm = (bank or '').strip().upper()
    if bank_norm not in BANK_TO_SHIFTSTATE:
        return Refusal(f"Invalid G13 bank '{bank}'.")
    if not 1 <= int(key) <= 22:
        return Refusal(f'Invalid G-key G{key}.')
    try:
        steps = build_multikey_steps(text)
    except ValueError as error:
        return Refusal(str(error))

    if os.path.islink(profile_path):
        return Refusal('Logitech profile path cannot be a symbolic link.')
    root = _parse_profile_xml(profile_path)
    if root is None:
        return Refusal('Could not parse the selected Logitech G13 profile XML.')
    ns = _profile_ns(root)
    profile = _find_profile_el(root)
    if profile is None:
        return Refusal('Selected Logitech XML does not contain a <profile> node.')

    macros_el = profile.find(_tag(ns, 'macros'))
    if macros_el is None:
        macros_el = ET.Element(_tag(ns, 'macros'))
        profile.insert(0, macros_el)

    macro_guid = ''
    for macro in macros_el.findall(_tag(ns, 'macro')):
        if macro.attrib.get('name') != macro_name:
            continue
        mk = macro.find(_tag(LGS_MULTIKEY_NS, 'multikey'))
        if mk is not None and decode_multikey_element(mk) == text:
            macro_guid = (macro.attrib.get('guid') or '').strip()
            break

    if not macro_guid:
        macro_guid = '{' + str(uuid.uuid4()).upper() + '}'
        macro_el = ET.SubElement(
            macros_el,
            _tag(ns, 'macro'),
            {
                'hidden': 'false',
                'name': macro_name,
                'color': '4278246655',
                'guid': macro_guid,
            },
        )
        mk_el = ET.SubElement(macro_el, _tag(LGS_MULTIKEY_NS, 'multikey'))
        for key_val, direction in steps:
            ET.SubElement(mk_el, _tag(LGS_MULTIKEY_NS, 'key'), {'value': key_val, 'direction': direction})

    lhc_assigns = None
    for assigns in profile.findall(_tag(ns, 'assignments')):
        if assigns.attrib.get('devicecategory') == LHC_CATEGORY:
            lhc_assigns = assigns
            break
    if lhc_assigns is None:
        lhc_assigns = ET.Element(_tag(ns, 'assignments'), {'devicecategory': LHC_CATEGORY})
        macros_idx = list(profile).index(macros_el)
        profile.insert(macros_idx + 1, lhc_assigns)

    ctx_id = f'G{int(key)}'
    shift = BANK_TO_SHIFTSTATE[bank_norm]
    existing = None
    for assign in lhc_assigns.findall(_tag(ns, 'assignment')):
        if (assign.attrib.get('contextid') or '').upper() == ctx_id and str(assign.attrib.get('shiftstate') or '1') == shift:
            existing = assign
            break
    if existing is not None:
        existing.set('original', 'false')
        existing.set('backup', 'false')
        existing.set('macroguid', macro_guid)
    else:
        ET.SubElement(
            lhc_assigns,
            _tag(ns, 'assignment'),
            {
                'original': 'false',
                'backup': 'false',
                'contextid': ctx_id,
                'macroguid': macro_guid,
                'shiftstate': shift,
            },
        )

    try:
        backup_path = _backup_profile(profile_path, backup_dir)
        payload = _serialize_lgs_xml(root, ns)
        _atomic_write_bytes(profile_path, payload)
    except OSError as error:
        return Refusal(f'Could not write Logitech profile ({error}).')

    verified = read_typed_text_assignments(profile_path)
    landed = verified.get((bank_norm, int(key)))
    if not landed or landed.get('text') != text:
        try:
            shutil.copy2(backup_path, profile_path)
        except OSError:
            pass
        return Refusal('Logitech profile readback verification failed; original profile restored.')

    return LgsWriteResult(
        profile_path=profile_path,
        backup_path=backup_path,
        bank=bank_norm,
        key=int(key),
        text=text,
    )


def clear_typed_text_key(
    profile_path: str,
    bank: str,
    key: int,
    *,
    backup_dir: str,
) -> LgsWriteResult | Refusal:
    """Remove a Nexus typed-text assignment from `bank` + `G<key>` while preserving non-Nexus LGS binds."""
    bank_norm = (bank or '').strip().upper()
    if bank_norm not in BANK_TO_SHIFTSTATE:
        return Refusal(f"Invalid G13 bank '{bank}'.")
    if not 1 <= int(key) <= 22:
        return Refusal(f'Invalid G-key G{key}.')
    if os.path.islink(profile_path):
        return Refusal('Logitech profile path cannot be a symbolic link.')

    current = read_typed_text_assignments(profile_path)
    if (bank_norm, int(key)) not in current:
        return Refusal(f'{bank_norm} G{key} does not hold a Nexus typed-text assignment in this Logitech profile.')

    root = _parse_profile_xml(profile_path)
    if root is None:
        return Refusal('Could not parse the selected Logitech G13 profile XML.')
    ns = _profile_ns(root)
    profile = _find_profile_el(root)
    if profile is None:
        return Refusal('Selected Logitech XML does not contain a <profile> node.')

    ctx_id = f'G{int(key)}'
    shift = BANK_TO_SHIFTSTATE[bank_norm]
    removed = False
    for assigns in profile.findall(_tag(ns, 'assignments')):
        if assigns.attrib.get('devicecategory') != LHC_CATEGORY:
            continue
        for assign in list(assigns.findall(_tag(ns, 'assignment'))):
            if (assign.attrib.get('contextid') or '').upper() == ctx_id and str(assign.attrib.get('shiftstate') or '1') == shift:
                assigns.remove(assign)
                removed = True
                break
    if not removed:
        return Refusal(f'Could not locate {bank_norm} G{key} assignment to clear.')

    try:
        backup_path = _backup_profile(profile_path, backup_dir)
        payload = _serialize_lgs_xml(root, ns)
        _atomic_write_bytes(profile_path, payload)
    except OSError as error:
        return Refusal(f'Could not update Logitech profile ({error}).')

    verified = read_typed_text_assignments(profile_path)
    if (bank_norm, int(key)) in verified:
        try:
            shutil.copy2(backup_path, profile_path)
        except OSError:
            pass
        return Refusal('Logitech profile readback verification failed; original profile restored.')

    return LgsWriteResult(
        profile_path=profile_path,
        backup_path=backup_path,
        bank=bank_norm,
        key=int(key),
        text='',
    )
