"""General reader for item description stat text (plan section 6, decision D2). Pure, no Qt.

Reads the published stat families listed in `docs/STAT-FAMILIES.md`. Every span of the description is
consumed by at most one rule: spans the hash-pinned rules in `equipment_effects` already claimed are
passed in and skipped. Text nothing recognises stays unknown, never zero.

Scope rules:
- A recipient prefix (Pet:, Avatar:, Wyvern:, Automaton:, Luopan:) starts a block; its recipient carries to
  the end of the block. A prefix in the middle of a line splits the line there.
- A condition prefix (Latent effect:, Set:, Aftermath:, Unity Ranking:, day/weather and similar) starts a
  conditional block. A trigger word in a line (while, when, vs., during, against) makes that line and the
  rest of its block conditional. Conditional effects go to a separate list and never into totals.
- Any other "Something:" prefix is an ambiguous block: all of it is unknown, for every recipient ('*').
- A block runs until the next line that starts with a recipient, condition or unknown prefix.
"""
from dataclasses import dataclass
import re

PCT, PTS = 'percentage points', 'points'
TICK_MP, TICK_HP, TICK_TP = 'MP per 3-second tick', 'HP per 3-second tick', 'TP per 3-second tick'

_ATTRS = ('HP', 'MP', 'STR', 'DEX', 'VIT', 'AGI', 'INT', 'MND', 'CHR')
_COMBAT_SKILLS = ('Hand-to-Hand', 'Dagger', 'Sword', 'Great Sword', 'Axe', 'Great Axe', 'Scythe', 'Polearm',
                  'Katana', 'Great Katana', 'Club', 'Staff', 'Archery', 'Marksmanship', 'Throwing',
                  'Guarding', 'Evasion', 'Shield', 'Parrying')
_MAGIC_SKILLS = ('Divine', 'Healing', 'Enhancing', 'Enfeebling', 'Elemental', 'Dark', 'Summoning',
                 'Blue', 'Geomancy', 'Handbell')
_OTHER_SKILLS = ('Ninjutsu', 'Singing', 'String instrument', 'Stringed instrument', 'Wind instrument')

# (stat key, unit, label regex). Labels are matched case-insensitively and longest label first.
FAMILIES = (
    *[(a.lower(), PTS, re.escape(a)) for a in _ATTRS],
    ('accuracy', PTS, 'Accuracy'), ('attack', PTS, 'Attack'),
    ('ranged_accuracy', PTS, 'Ranged Accuracy'), ('ranged_attack', PTS, 'Ranged Attack'),
    ('magic_accuracy', PTS, 'Magic Accuracy'), ('mab', PTS, '"?Magic Atk\\. Bonus"?'),
    ('magic_damage', PTS, 'Magic Damage'),
    ('evasion', PTS, 'Evasion'), ('magic_evasion', PTS, 'Magic Evasion'), ('mdb', PTS, '"?Magic Def\\. Bonus"?'),
    ('dt', PCT, 'Damage taken'), ('pdt', PCT, 'Physical damage taken'), ('mdt', PCT, 'Magic Damage taken'),
    ('breath_dt', PCT, 'Breath damage taken'),
    ('haste', PCT, 'Haste'), ('fast_cast', PCT, '"Fast Cast"'),
    ('cure_potency', PCT, '"Cure" potency'), ('cure_received', PCT, '"Cure" potency received'),
    ('enmity', PTS, 'Enmity'), ('refresh', TICK_MP, '"Refresh"'), ('regen', TICK_HP, '"Regen"'),
    ('regain', TICK_TP, '"Regain"'),
    ('store_tp', PTS, '"Store TP"'), ('dual_wield', PTS, '"Dual Wield"'),
    ('double_attack', PCT, '"Double Attack"'), ('triple_attack', PCT, '"Triple Attack"'),
    ('critical_rate', PCT, 'Critical hit rate'), ('wsd', PCT, 'Weapon skill damage'),
    ('conserve_mp', PTS, '"Conserve MP"'), ('all_magic_skills', PTS, 'All magic skills'),
    *[(s.lower().replace('-', '_').replace(' ', '_') + '_skill', PTS, re.escape(s) + ' skill')
      for s in _COMBAT_SKILLS + _OTHER_SKILLS],
    *[(s.lower() + '_magic_skill', PTS, re.escape(s) + ' magic skill') for s in _MAGIC_SKILLS],
)

# A label starts a token: not inside a word or quote, and not the tail of a longer unknown label
# ("Breath damage taken" must not read as "Damage taken").
_START = r'(?<![\w"\'.])(?<![A-Za-z] )'
_VALUE = r'\s*([+-])\s?(\d+)(%?)(?![\d～~%])'
_PATTERNS = sorted(
    [(stat, unit, re.compile(_START + '(?:' + label + ')' + _VALUE, re.I)) for stat, unit, label in FAMILIES]
    + [('defense', PTS, re.compile(_START + r'DEF:\s*()(\d+)()(?![\d～~%])', re.I)),
       ('spell_interruption', PCT, re.compile(_START + r'Spell interruption rate down\s*()(\d+)(%)(?![\d～~])',
                                              re.I))],
    key=lambda p: -len(p[2].pattern))

RECIPIENTS = ('Pet', 'Avatar', 'Wyvern', 'Automaton', 'Luopan')
_RECIPIENT = re.compile(r'(?:^|(?<=\s))(' + '|'.join(RECIPIENTS) + r'):\s*')
_CONDITION = re.compile(
    r'^(Latent effect|Set(?: Bonus)?|Aftermath(?: Lv\.?\s*\d)?|Unity Ranking|Daytime|Nighttime|Night|Day|Weather'
    r'|(?:Fire|Ice|Wind|Earth|Lightning|Thunder|Water|Light|Dark)(?:s?day| weather)'
    r'|Dynamis(?: \([A-Z]\))?|Assault|Besieged|Campaign|Reives?|Domain Invasion|Odyssey|Sortie'
    r'|Salvage|Abyssea|Voidwatch|Ambuscade|Omen|Escha|Unity)\s*:\s*', re.I)
_ANY_PREFIX = re.compile(r'^([A-Z][A-Za-z0-9 .\'"()-]{0,40}):(?!\s*\d)')
_TRIGGER = re.compile(r'(?<!\w)(while|when|vs\.|during|against)(?!\w)', re.I)
# I-29: crafting, fishing and point-gain text is not a combat stat. It is listed (recipient 'none'), so it touches
# no stat's total and never turns an unrelated stat into "unknown".
NOT_COMBAT = 'Not a combat stat (not counted)'
# I-32: the game wraps long description text. A line that ends mid-phrase ("... and", "... of") or a next
# line that starts in lower case ("duration +15") is one line, not two broken halves.
_DANGLING = re.compile(r'(?:(?<!\w)(?:and|or|of|to|the|a|an|with|on|in|for|by|from)|,)\s*$')
_MULTI_ATTACK = ('double_attack', 'triple_attack')
_NOT_COMBAT = re.compile(
    r'synthesis|\bcrafting\b|Woodworking|Smithing|Goldsmithing|Clothcraft|Leathercraft|Bonecraft|Alchemy|'
    r'Cooking|Fishing|Chocobo|Experience point|Exp\. point|Capacity point|Cap\. Point', re.I)


@dataclass(frozen=True)
class StatLine:
    stat: str
    recipient: str
    unit: str
    value: int
    raw: str
    line: int
    span: tuple
    condition: str = ''


@dataclass(frozen=True)
class UnknownText:
    raw: str
    line: int
    recipient: str          # '*' when the block's recipient is itself unknown
    condition: str = ''
    reason: str = 'Unrecognised description text'


@dataclass(frozen=True)
class StatRead:
    effects: tuple          # unconditional StatLines: these count
    conditional: tuple      # StatLines and UnknownTexts under a condition: never counted
    unknown: tuple          # unconditional UnknownTexts: the stats they could touch are unknown

    @property
    def complete(self) -> bool:
        return not self.unknown


def _read_segment(text, offset, line_no, claimed, recipient, condition, effects, conditional, unknown):
    """Match stat labels in text[offset:], skipping claimed spans; report what's left."""
    taken = [(s, e) for (ln, s, e) in claimed if ln == line_no]
    consumed = list(taken)
    found = []
    for stat, unit, pattern in _PATTERNS:
        for m in pattern.finditer(text, offset):
            span = m.span()
            if any(span[0] < e and span[1] > s for s, e in consumed):
                continue
            # I-32: some items write '"Triple Attack"+2' without the % (the Japanese text says 2%).
            if (m[3] == '%') != (unit == PCT) and not (stat in _MULTI_ATTACK and not m[3]):
                continue
            consumed.append(span)
            sign = -1 if m[1] == '-' or stat == 'spell_interruption' else 1
            found.append(StatLine(stat, recipient, unit, sign * int(m[2]), m[0], line_no, span, condition))
    found.sort(key=lambda s: s.span)
    (conditional if condition else effects).extend(found)
    rest = list(text)
    for s, e in consumed:
        rest[s:e] = ' ' * (e - s)
    leftover = ' '.join(''.join(rest[offset:]).split())
    if leftover:
        if _NOT_COMBAT.search(leftover):
            item = UnknownText(leftover, line_no, 'none', condition, NOT_COMBAT)
        else:
            item = UnknownText(leftover, line_no, recipient, condition)
        (conditional if condition else unknown).append(item)


def _join_wrapped(lines, claimed) -> list:
    """I-32: join a wrapped line onto the line before it. The joined line keeps the first line's index and the
    second becomes empty, so spans claimed on the first line keep their positions; a line with claimed spans,
    a prefix or a trigger word ("vs.", "when") anywhere in it is never moved: joining it would make the line
    before it conditional too, so its stats would stop counting."""
    claimed_lines = {ln for ln, _s, _e in claimed}
    out = list(lines)
    last = None   # the line a continuation would join
    for i, line in enumerate(out):
        text = line.strip()
        if (last is not None and text and i not in claimed_lines and not _TRIGGER.search(text)
                and not (_CONDITION.match(line) or _RECIPIENT.match(line) or _ANY_PREFIX.match(line))
                and (_DANGLING.search(out[last]) or text[0].islower())):
            out[last] = out[last].rstrip() + ' ' + text
            out[i] = ''
            continue
        last = i if text else None
    return out


def read_description(description: str, *, claimed=frozenset()) -> StatRead:
    """claimed: {(line index, start, end)} spans of raw lines already consumed by another rule."""
    effects, conditional, unknown = [], [], []
    recipient, condition, ambiguous = 'master', '', False
    for line_no, line in enumerate(_join_wrapped((description or '').splitlines(), claimed)):
        if not line.strip():
            continue
        cond = _CONDITION.match(line)
        rec = _RECIPIENT.match(line)
        other = None if (cond or rec) else _ANY_PREFIX.match(line)
        offset = 0
        if cond:
            recipient, condition, ambiguous = 'master', cond[1], False
            offset = cond.end()
        elif rec:
            recipient, condition, ambiguous = rec[1].casefold(), '', False
            offset = rec.end()
        elif other:
            recipient, condition, ambiguous = '*', '', True
        if ambiguous:
            if any(ln == line_no and s == 0 and e >= len(line) for ln, s, e in claimed):
                continue
            unknown.append(UnknownText(line.strip(), line_no, '*', '', 'Ambiguous block'))
            continue
        if not condition and _TRIGGER.search(line, offset):
            condition = _TRIGGER.search(line, offset)[1]
        # Mid-line recipient prefixes split the line.
        cuts = [m for m in _RECIPIENT.finditer(line, offset) if m.start() > offset]
        pieces = [(offset, cuts[0].start() if cuts else len(line), recipient)]
        for i, m in enumerate(cuts):
            pieces.append((m.end(), cuts[i + 1].start() if i + 1 < len(cuts) else len(line), m[1].casefold()))
        for start, end, who in pieces:
            # Mask text outside this piece so matches and leftovers stay inside it.
            masked = ' ' * start + line[start:end] + ' ' * (len(line) - end)
            _read_segment(masked, start, line_no, claimed, who, condition if who == recipient else '',
                          effects, conditional, unknown)
        recipient = pieces[-1][2]
        if cuts:
            condition = ''   # a new recipient block starts unconditional
    return StatRead(tuple(effects), tuple(conditional), tuple(unknown))
