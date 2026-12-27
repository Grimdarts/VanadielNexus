"""Read and edit Treasury's three CSV lists without rewriting the rest of its XML."""
import csv
import fnmatch
import io
import os
import re
import tempfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree
from xml.parsers import expat
from xml.sax.saxutils import escape

LISTS = ("Pass", "Lot", "Drop")
SCOPE = re.compile(r"[A-Za-z]{1,16}\Z")
OPEN_TAG = re.compile(rb"""<(?:[^>"']|"[^"]*"|'[^']*')*>""")
LOOKUP = {name.lower(): name for name in LISTS}
RELOAD_COMMAND = "lua reload treasury"
# Treasury's named groups resolve to item IDs at entry time.
GROUPS = {
    "seals": ((1126, 1127), (2955, 2957)),
    "currency": ((1449, 1457),),
    "geodes": ((3297, 3304),),
    "avatarites": ((3520, 3527),),
    "crystals": ((4096, 4103),),
    "detritus": ((9875, 9876),),
    "heroism": ((9877, 9878),),
    "moldy": ((9773, 9773), (9830, 9841), (9843, 9843), (9868, 9874)),
    "dynad": ((9538, 9543), (9844, 9845)),
    "papers": ((9544, 9763),),
}


def settings_path(windower_dir):
    return next((path / "data" / "settings.xml" for path in Path(windower_dir, "addons").glob("*")
                 if path.name.lower() == "treasury" and (path / "data" / "settings.xml").is_file()), None)


def decode_list(node):
    if len(node):
        raise ValueError(f"Treasury's {node.tag} list contains nested settings.")
    try:
        return tuple(value.strip() for value in next(csv.reader([node.text or ""], strict=True)) if value.strip())
    except csv.Error as error:
        raise ValueError(f"Treasury's {node.tag} list could not be read.") from error


def encode_list(values):
    csv_text = io.StringIO(newline="")
    csv.writer(csv_text, lineterminator="\r\n").writerow(values)
    return escape(csv_text.getvalue().removesuffix("\r\n")).encode("utf-8")


@dataclass(frozen=True)
class XmlSpan:
    start: int
    open_end: int
    close: int
    self_closing: bool


def rule_spans(raw):
    """Byte offsets for scopes and their immediate lists. Unknown markup stays in place."""
    parser = expat.ParserCreate()
    stack = []
    spans = {}

    def start(tag, _attrs):
        index = parser.CurrentByteIndex
        token = OPEN_TAG.match(raw, index)
        if token is None:
            raise ValueError("Couldn't locate a Treasury setting in the XML.")
        stack.append((tag.lower(), index, token.end(), token[0].endswith(b"/>")))

    def end(_tag):
        _name, index, after, empty = stack[-1]
        key = tuple(name for name, *_ in stack[1:])
        relevant = (not key or len(key) == 1 and SCOPE.fullmatch(key[0])
                    or len(key) == 2 and SCOPE.fullmatch(key[0]) and key[1] in LOOKUP)
        if relevant:
            if key in spans:
                raise ValueError("Treasury's settings contain duplicate names or lists.")
            spans[key] = XmlSpan(index, after, after if empty else parser.CurrentByteIndex, empty)
        stack.pop()

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.Parse(raw, True)
    return spans


class RulesFile:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.original = self.path.read_bytes()
        self.original.decode("utf-8-sig")
        declaration = re.match(rb"(?:\xef\xbb\xbf)?<\?xml[^?]*encoding=['\"]([^'\"]+)", self.original)
        if declaration and declaration[1].lower() not in (b"utf-8", b"utf8"):
            raise ValueError("Treasury's settings use a different text encoding.")
        if b"<!DOCTYPE" in self.original:
            raise ValueError("Treasury's settings use a custom XML document type.")
        root = ElementTree.fromstring(self.original)
        if root.tag != "settings":
            raise ValueError("This file is missing Treasury's settings section.")
        self.spans = rule_spans(self.original)
        self.scopes = {}
        self.labels = {}
        self._auto_drop = {}
        for node in root:
            if not SCOPE.fullmatch(node.tag):
                continue
            scope = node.tag.lower()
            self.labels[scope] = node.tag
            for field in node:
                if field.tag.lower() == "autodrop":
                    self._auto_drop[scope] = (field.text or "").strip().lower() == "true"
            self.scopes[scope] = {LOOKUP[field.tag.lower()]: decode_list(field)
                                  for field in node if field.tag.lower() in LOOKUP}
        self.scopes.setdefault("global", {})
        self.changes = {}

    def values(self, scope, kind):
        key = (scope, kind)
        if key in self.changes:
            return self.changes[key]
        if kind in self.scopes.get(scope, {}):
            return self.scopes[scope][kind]
        if scope != "global":
            return self.values("global", kind)
        return ()

    def auto_drop(self, scope):
        """Whether Treasury throws Drop items away for this character. Read only."""
        return self._auto_drop.get(scope, self._auto_drop.get("global", False))

    def set_values(self, scope, kind, values):
        if not SCOPE.fullmatch(scope) or scope != scope.lower() or kind not in LISTS:
            raise ValueError("Choose a Treasury list and character.")
        baseline = self.scopes.get(scope, {}).get(kind)
        if baseline is None:
            baseline = self.values("global", kind) if scope != "global" else ()
        if tuple(values) == baseline:
            self.changes.pop((scope, kind), None)
        else:
            self.changes[scope, kind] = tuple(values)

    def _baseline(self, scope, kind):
        return self.scopes.get(scope, {}).get(kind, self.scopes["global"].get(kind, ()))

    def differences(self):
        for (scope, kind), values in self.changes.items():
            before = self._baseline(scope, kind)
            before_names = {name.lower() for name in before}
            after_names = {name.lower() for name in values}
            yield (scope, kind, tuple(name for name in values if name.lower() not in before_names),
                   tuple(name for name in before if name.lower() not in after_names))

    def _replace(self, span, content):
        raw = self.original
        if not span.self_closing:
            previous = raw[span.open_end:span.close]
            if b"<" in previous and not re.fullmatch(rb"<!\[CDATA\[(?:(?!\]\]>).)*\]\]>", previous, re.S):
                raise ValueError("This Treasury list contains XML markup that needs to be kept.")
            return span.open_end, span.close, content
        opening = raw[span.start:span.open_end - 2]
        closing_name = re.match(rb"<([^\s/>]+)", opening)[1]
        return span.start, span.open_end, opening.rstrip() + b">" + content + b"</" + closing_name + b">"

    def render(self):
        if not self.changes:
            return self.original
        raw = self.original
        ending = b"\r\n" if b"\r\n" in raw else b"\n"
        edits = []
        missing_scopes = []
        missing_lists = defaultdict(list)
        for (scope, kind), values in self.changes.items():
            span = self.spans.get((scope, kind.lower()))
            content = encode_list(values)
            if span:
                edits.append(self._replace(span, content))
            else:
                tag = kind.encode("ascii")
                missing_lists[scope].append(b"        <" + tag + b">" + content + b"</" + tag + b">")
        for scope, entries in missing_lists.items():
            content = ending + ending.join(entries) + ending + b"    "
            span = self.spans.get((scope,))
            if span is None:
                tag = scope.encode("ascii")
                missing_scopes.append(b"    <" + tag + b">" + content + b"</" + tag + b">")
            elif span.self_closing:
                edits.append(self._replace(span, content))
            else:
                edits.append((span.close, span.close, content))
        if missing_scopes:
            root = self.spans[()]
            content = ending + ending.join(missing_scopes) + ending
            if root.self_closing:
                edits.append(self._replace(root, content))
            else:
                edits.append((root.close, root.close, content))
        for start, end, content in sorted(edits, reverse=True):
            raw = raw[:start] + content + raw[end:]
        ElementTree.fromstring(raw)
        return raw

    def save(self):
        if not self.changes:
            raise ValueError("There are no changes to save.")
        output = self.render()
        self.check_current()
        backup = self._write_sibling(self.original, ".bak")
        temporary = self._write_sibling(output, ".pending")
        self.check_current()
        os.replace(temporary, self.path)
        return backup

    def check_current(self):
        if self.path.read_bytes() != self.original:
            raise ValueError("Treasury's file changed. Reopen the editor to see the latest lists.")

    def _write_sibling(self, payload, suffix):
        with tempfile.NamedTemporaryFile(dir=self.path.parent, prefix=self.path.name + ".",
                                         suffix=suffix, delete=False) as file:
            file.write(payload)
            file.flush()
            os.fsync(file.fileno())
            return Path(file.name)


class ItemNames:
    def __init__(self, items):
        self.items = items
        self.by_name = defaultdict(set)
        for item in items.values():
            for name in (item.en, item.enl):
                if name:
                    self.by_name[name.lower()].add(item.id)

    def search(self, query):
        query = query.strip().lower()
        if not query:
            return []
        if query in GROUPS:
            ids = {item_id for first, last in GROUPS[query] for item_id in range(first, last + 1)
                   if item_id in self.items}
        elif "*" in query or "?" in query:
            ids = {item_id for name, choices in self.by_name.items() if fnmatch.fnmatchcase(name, query)
                   for item_id in choices}
        else:
            ids = {item_id for name, choices in self.by_name.items() if query in name for item_id in choices}
        return sorted({self.items[item_id].en for item_id in ids}, key=str.lower)

    def unknown(self, rules):
        """Rules that name no item, so Treasury ignores them. Empty when the item list is missing."""
        return tuple(name for name in rules if name.lower() not in self.by_name) if self.items else ()

    def matches(self, rules, inventory, wishlist):
        ids = set()
        for name in rules:
            ids.update(self.by_name.get(name.lower(), ()))

        def matching_name(row):
            item_id = row.get("item_id")
            name = row.get("name")
            if type(item_id) is int and item_id in self.items:
                return (name or self.items[item_id].en) if item_id in ids else None
            return name if ids & self.by_name.get(str(name or "").lower(), set()) else None

        owned = {f"{name} · {row.get('character') or 'Unknown character'}, {row.get('bag') or 'Unknown bag'}"
                 for row in inventory if (name := matching_name(row))}
        wanted = {name for row in wishlist if (name := matching_name(row))}
        return sorted(owned, key=str.lower), sorted(wanted, key=str.lower)
