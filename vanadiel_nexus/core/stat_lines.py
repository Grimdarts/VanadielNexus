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
_STATUSES = ('Sleep', 'Poison', 'Paralyze', 'Blind', 'Silence', 'Petrify', 'Virus', 'Curse', 'Stun', 'Bind',
             'Gravity', 'Slow', 'Charm', 'Amnesia', 'Death', 'Plague', 'Terror')
_ELEMENTS = ('Fire', 'Ice', 'Wind', 'Earth', 'Lightning', 'Water', 'Light', 'Dark')
# Short forms some descriptions use ("Mag. Acc.+18"). A bare short form never follows another abbreviation
# ("Rng. Acc." is not Accuracy).
_NOT_AFTER_ABBR = r'(?<!\. )'

# (stat key, unit, label regex). Labels are matched case-insensitively and longest label first.
FAMILIES = (
    *[(a.lower(), PTS, re.escape(a)) for a in _ATTRS],
    # I-32: "HP+7%" is a share of max HP, a different stat from HP+7.
    ('hp_percent', PCT, 'HP'), ('mp_percent', PCT, 'MP'),
    ('accuracy', PTS, 'Accuracy|' + _NOT_AFTER_ABBR + r'Acc\.'),
    ('attack', PTS, 'Attack|' + _NOT_AFTER_ABBR + r'Atk\.'),
    ('ranged_accuracy', PTS, r'Ranged Accuracy|Ranged Acc\.|Rng\. Acc\.'), ('ranged_attack', PTS, 'Ranged Attack'),
    ('magic_accuracy', PTS, r'Magic Accuracy|Magic Acc\.|Mag\. Acc\.'), ('mab', PTS, '"?Magic Atk\\. Bonus"?|Magic Attack Bonus'),
    ('magic_damage', PTS, 'Magic Damage'),
    ('evasion', PTS, 'Evasion|' + _NOT_AFTER_ABBR + r'Eva\.'), ('magic_evasion', PTS, r'Magic Evasion|Mag\. Eva\.|Magic Eva\.'),
    ('mdb', PTS, '"?Magic Def\\. Bonus"?'),
    ('dt', PCT, 'Damage taken'), ('pdt', PCT, 'Physical damage taken'), ('mdt', PCT, 'Magic Damage taken'),
    ('breath_dt', PCT, 'Breath damage taken'),
    ('haste', PCT, 'Haste'), ('fast_cast', PCT, '"?Fast Cast"?'),
    ('cure_potency', PCT, '"Cure" potency'), ('cure_received', PCT, '"Cure" potency received'),
    ('enmity', PTS, 'Enmity'), ('refresh', TICK_MP, '"Refresh"'), ('regen', TICK_HP, '"Regen"'),
    ('regain', TICK_TP, '"Regain"'),
    ('store_tp', PTS, '"Store TP"'), ('dual_wield', PTS, '"Dual Wield"'),
    ('double_attack', PCT, '"Double Attack"'), ('triple_attack', PCT, '"Triple Attack"'),
    ('critical_rate', PCT, 'Critical hit rate'), ('wsd', PCT, 'Weapon skill damage'),
    ('conserve_mp', PTS, '"Conserve MP"'), ('all_magic_skills', PTS, 'All magic skills|Magic skills'),
    *[(s.lower().replace('-', '_').replace(' ', '_') + '_skill', PTS, re.escape(s) + ' skill')
      for s in _COMBAT_SKILLS + _OTHER_SKILLS],
    *[(s.lower() + '_magic_skill', PTS, re.escape(s) + ' magic skill') for s in _MAGIC_SKILLS],
    # I-32 (owner 2026-11-22): every stat line on a piece is understood.
    ('counter', PCT, '"Counter"'), ('subtle_blow', PTS, '"?Subtle Blow"?'),
    ('subtle_blow_ii', PTS, '"Subtle Blow II"'), ('inquartata', PCT, '"?Inquartata"?'),
    ('movement_speed', PCT, 'Movement speed'),
    *[('resist_' + s.lower(), PTS, '"Resist ' + s + '"') for s in _STATUSES],
    ('resist_all_status', PTS, 'Resistance to all status ailments|All status ailment resistance'),
    *[(e.lower() + '_resistance', PTS, e) for e in _ELEMENTS],
    ('all_elements_resistance', PTS, r'Resist all elements|All elemental resistances|Res\. all ele\.'),
    ('resist_death', PTS, '"Death" resistance'),
    ('magic_accuracy_skill', PTS, 'Magic Accuracy skill'),
    ('magic_burst_damage', PCT, 'Magic burst damage'), ('magic_burst_damage_ii', PCT, 'Magic burst damage II'),
    ('pdl', PCT, 'Physical damage limit'), ('critical_hit_damage', PCT, 'Critical hit damage'),
    ('magic_critical_rate', PCT, 'Magic Critical hit rate'), ('quadruple_attack', PCT, '"Quadruple Attack"'),
    ('snapshot', PTS, '"Snapshot"'), ('rapid_shot', PTS, '"Rapid Shot"'),
    ('weapon_skill_accuracy', PTS, 'Weapon Skill Accuracy'), ('treasure_hunter', PTS, '"Treasure Hunter"'),
    ('conserve_tp', PTS, '"Conserve TP"'), ('skillchain_bonus', PCT, '"Skillchain Bonus"'),
    ('tp_bonus', PTS, '(?<!" )"?TP Bonus"?'),   # not '"Efflux" TP Bonus' (that ability's own bonus)
    ('enhancing_duration', PCT, 'Enhancing magic duration'),
    ('blood_pact_delay', PTS, '"Blood Pact" ability delay'), ('blood_pact_damage', PTS, '"Blood Pact" damage'),
    ('perpetuation_cost', PTS, 'Avatar perpetuation cost'), ('waltz_potency', PCT, '"Waltz" potency'),
    ('kick_attacks', PTS, '"Kick Attacks"'), ('zanshin', PTS, '"Zanshin"'),
    ('cure_casting_time', PCT, '"Cure" spellcasting time'),
    ('cure_received', PCT, 'Potency of "Cure" effect received'), ('cure_potency_ii', PCT, '"Cure" potency II'),
    ('geomancy_skill', PTS, 'Geomancy skill'), ('handbell_skill', PTS, 'Handbell skill'),
    ('defense', PTS, 'DEF'), ('mdb', PTS, r'"M\. Def\. B\."'),
    ('pdt_ii', PCT, 'Physical damage taken II'), ('mdt_ii', PCT, 'Magic damage taken II'),
    ('shield_block', PTS, 'Chance of successful block'), ('enemy_critical_rate', PCT, 'Enemy critical hit rate'),
    ('magic_critical_hit_damage', PCT, 'Magic critical hit damage'),
    ('spell_interruption', PCT, 'Spell interruption rate'), ('song_duration', PCT, 'Song effect duration'),
    ('enfeebling_duration', PCT, 'Enfeebling magic duration'), ('enfeebling_effect', PTS, 'Enfeebling magic effect'),
    ('drain_aspir_potency', PCT, '"Drain" and "Aspir" potency'),
    ('blood_pact_delay_ii', PTS, '"Blood Pact" ability delay II|"Blood Pact" recast time II'),
    ('regen_received', PTS, 'Potency of "Regen" effects received'),
    ('cursna_received', PTS, 'Potency of "Cursna" effects received'),
    ('damage_taken_to_mp', PCT, r'Converts (?=\d+% of damage taken to MP)'),
    ('quick_magic', PCT, r'Occ\. quickens spellcasting'), ('phantom_roll', PTS, 'Phantom Roll'),
    ('level', PTS, r'Lv\.?'),
    *[(e.lower() + '_mab', PTS, e + r' Elemental "Magic Atk\. Bonus"') for e in _ELEMENTS],
    ('attack_percent', PCT, 'Attack'),
    *[('weapon_skill_' + a.lower(), PCT, 'Weapon skill ' + a) for a in _ATTRS[2:]],
    ('enspell_damage', PTS, 'Sword enhancement spell damage'), ('magic_absorb', PCT, 'Absorbs magic damage taken'),
    ('breath_damage', PCT, 'Breath Damage dealt'), ('elemental_resistance_spells', PTS, 'Elemental resistance spells'),
    ('killer_effects', PTS, '"Killer" effects'), ('monster_correlation', PTS, 'Monster correlation effects'),
    ('vallation_valiance_duration', PTS,
     '"Vallation" and "Valiance" effect duration|"Valiance" and "Vallation" effect duration'),
)
_UNITS = {}
for _stat, _unit, _label in FAMILIES:
    _UNITS.setdefault(_stat, _unit)
# Rates the game sometimes writes without the % ('"Triple Attack"+2' is 2%; the Japanese text shows the %).
_PERCENT_OPTIONAL = frozenset({'double_attack', 'triple_attack', 'quadruple_attack', 'fast_cast', 'counter',
                               'inquartata', 'magic_burst_damage', 'magic_burst_damage_ii', 'magic_critical_rate',
                               'drain_aspir_potency', 'skillchain_bonus'})

# A label starts a token: not inside a word or quote, and not the tail of a longer unknown label
# ("Breath damage taken" must not read as "Damage taken").
_START = r'(?<![\w"\'.])(?<![A-Za-z] )'
_VALUE = r'\s*([+-])\s?(\d+)(%?)(?![\d～~%])'
_PATTERNS = sorted(
    [(stat, unit, re.compile(_START + '(?:' + label + ')' + _VALUE, re.I)) for stat, unit, label in FAMILIES]
    + [('defense', PTS, re.compile(r'(?<![\w"\'.])DEF:\s*()(\d+)()(?![\d～~%])', re.I)),
       ('spell_interruption', PCT, re.compile(_START + r'Spell interruption rate down\s*()(\d+)(%)(?![\d～~])',
                                              re.I))],
    key=lambda p: -len(p[2].pattern))

def _slug(text):
    return re.sub(r'[^a-z0-9]+', '_', text.casefold()).strip('_')


_GENERAL_VALUE = r'\s*(?P<sign>[+-])\s?(?P<n>\d+)(?P<pct>%?)(?![\d～~%])'
# Other spellings of stats the reader already counts (and the game's own typo "Refesh").
_SAME_STAT = {'quad_attack': 'quadruple_attack', 'm_atk_bon': 'mab', 'm_atk_b': 'mab', 'mag_atk_bonus': 'mab',
              'mag_def_bonus': 'mdb', 'mag_def_bon': 'mdb', 'magic_def_bonus': 'mdb', 'refesh': 'refresh'}


def _named_key(m):
    key = _slug(m['name'])
    key = _SAME_STAT.get(key, key)
    what = (m['what'] or '').replace('effect duration', 'duration').replace('spellcasting', 'casting')
    return key + ('_' + _slug(what) if what else '')


_GENERAL = (
    (re.compile(_START + r'"(?P<name>[A-Z][^"\n]{0,30})"(?:\s+(?P<what>effect duration|duration|potency|received|'
                r'recast delay|recast|spellcasting time|casting time|damage|attack|effect|TP [Bb]onus))?' + _GENERAL_VALUE),
     _named_key),
    (re.compile(_START + r'(?P<name>[A-Z][A-Za-z ]{1,30}?) (?:spell)?(?P<what>casting time|recast delay)'
                + _GENERAL_VALUE),
     lambda m: _slug(m['name']) + '_' + _slug(m['what'])),
    # 'Converts 3% of damage taken to MP', 'Converts damage taken to TP +20'
    (re.compile(_START + r'Converts (?P<n>\d+)(?P<pct>%) of (?P<name>(?:physical |magic )?damage taken) to '
                r'(?P<what>MP|HP|TP)(?P<sign>)'),
     lambda m: _slug(m['name']) + '_to_' + m['what'].lower()),
    (re.compile(_START + r'Converts (?P<name>(?:physical |magic )?damage taken) to (?P<what>MP|HP|TP)'
                + _GENERAL_VALUE),
     lambda m: _slug(m['name']) + '_to_' + m['what'].lower()),
    # 'Summoning magic interruption rate down 100%' (stored as -100, like spell_interruption)
    (re.compile(_START + r'(?P<name>[A-Z][A-Za-z ]{1,30}?) interruption rate (?P<down>down)\s*(?P<sign>)'
                r'(?P<n>\d+)(?P<pct>%)(?![\d～~])'),
     lambda m: _slug(m['name']) + '_interruption'),
)

RECIPIENTS = ('Summoned Pet', 'Pet', 'Avatar', 'Wyvern', 'Automaton', 'Luopan')
_RECIPIENT = re.compile(r'(?:^|(?<=\s))(' + '|'.join(RECIPIENTS) + r'):\s*')
_CONDITION = re.compile(
    r'^(Latent effect|Set(?: Bonus)?(?: \([^)\n]{1,30}\))?|Aftermath[^:\n]{0,30}|Unity Ranking|Daytime|Nighttime|Night|Day|Weather'
    r'|(?:Fire|Ice|Wind|Earth|Lightning|Thunder|Water|Light|Dark)(?:s?day| weather)'
    r'|Dynamis(?: \([A-Z]\))?|Assault|Besieged|Campaign|Reives?|Domain Invasion|Odyssey|Sortie'
    r'|Salvage|Abyssea|Voidwatch|Ambuscade|Omen|Escha|Unity'
    # I-32: a job ability heading ('"Hasso": Haste+5%') applies only while the ability is up; places and times.
    r'|"[^"\n]{1,30}"|Seigan|Costume|Dusk to dawn|Evening to early morning|In [A-Za-z\' .-]{1,40}?'
    # Bonuses for one slot, one mode or one avatar, and day/weather wordings.
    r'|(?:Right|Left) (?:ear|ring)|Main hand|Sub hand|Grimoire|Sphere|Parry|While [A-Za-z\' .-]{1,40}?'
    r'|Depending on (?:day|weather|day or weather)|Same elemental magic as weather(?:/day)?'
    r'|New Moon[^:\n]{0,40}|Full Moon[^:\n]{0,40}'
    r'|Carbuncle|Cait Sith|Ifrit|Shiva|Garuda|Titan|Ramuh|Leviathan|Fenrir|Diabolos|Siren|Atomos|Alexander|Odin'
    r')\s*:\s*', re.I)
# 'DMG:+10' is a weapon's damage, not a heading (I-32: it made whole descriptions unreadable).
_ANY_PREFIX = re.compile(r'^([A-Z][A-Za-z0-9 .\'"()-]{0,40}):(?!\s*[+-]?\d)')
# Whole lines that describe something other than a stat: listed once, they touch no counted stat.
_LINE_INFO = re.compile(r'^(?:Additional effect[^:\n]{0,40}|Enchantment|Dispense|Physical damage(?: taken)?'
                        r'|Maximum (?:bonus|duration))\s*:', re.I)
ON_HIT = 'On-hit or use effect (not a counted stat)'
WEAPON = 'Weapon damage and delay (not added to totals)'
NOT_COUNTED = 'Not a counted stat'
# Spans read as information after the stat labels: (pattern, reason).
_INFO = (
    (re.compile(r'DMG:\s*[+-]?\d+(?:\s*Delay:\s*[+-]?\d+)?|Delay:\s*[+-]?\d+'), WEAPON),
    (re.compile(r'Cannot equip [A-Za-z ]{0,20}?(?:gear|wear|Earrings?|Rings?)|(?<![\w])(?:or|and) '
                r'(?:Headgear|Handgear|Footgear|Legwear|Leggear)\b', re.I), NOT_COUNTED),
    (re.compile(r'^\s*Lv\. \d+\s*$'), NOT_COUNTED),     # item level
)
# A leftover that is one of these, and nothing else, is understood (Option 2, the owner 2026-11-22).
_NAMES_ONE = re.compile(r'(?:Enhances|Adds|Augments) ("[^"]+") effect(?: [IVX]+)?|'
                        r'(?:Increases|Decreases|Reduces|Enhances) ([A-Za-z" ]+?)', re.I)
_NO_STAT = re.compile(r'"[^"]+"(?: \([^)]+\))?|\([^)]+\)|Converts \d+ (?:HP|MP) to (?:HP|MP)'
                      r'|This item cannot currently be equipped\.?|Able to cast "[^"]+"|Give gift to party member'
                      # A whole sentence with no number is the item's own description text, not a stat.
                      r'|[A-Z][^0-9+%\n]*\.', re.I)
_TRIGGER = re.compile(r'(?<!\w)(while|when|vs\.|during|against)(?!\w)', re.I)
# I-29: crafting, fishing and point-gain text is not a combat stat. It is listed (recipient 'none'), so it touches
# no stat's total and never turns an unrelated stat into "unknown".
NOT_COMBAT = 'Not a combat stat (not counted)'
# I-32: the game wraps long description text. A line that ends mid-phrase ("... and", "... of") or a next
# line that starts in lower case ("duration +15") is one line, not two broken halves.
_DANGLING = re.compile(r'(?:(?<!\w)(?:and|or|of|to|the|a|an|with|on|in|for|by|from)|,)\s*$')
_NOT_COMBAT = re.compile(
    r'synthesis|\bcrafting\b|Woodworking|Smithing|Goldsmithing|Clothcraft|Leathercraft|Bonecraft|Alchemy|'
    r'Cooking|Fishing|Chocobo|Experience point|Exp\. point|Capacity point|Cap\. Point|\bmining\b|\blogging\b|'
    r'harvesting|clamming|goldfish|obtaining crystals|skill gain rate|\bBait\b', re.I)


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
    stats: tuple = ()       # Option 2: the only stats this text can change; empty = any stat of its recipient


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
            if (m[3] == '%') != (unit == PCT) and not (stat in _PERCENT_OPTIONAL and not m[3]):
                continue
            consumed.append(span)
            sign = -1 if m[1] == '-' or stat == 'spell_interruption' else 1
            found.append(StatLine(stat, recipient, unit, sign * int(m[2]), m[0], line_no, span, condition))
    # After every listed label: a named trait or ability with a number ('"Reward"+15', '"Jig" duration +10%') and
    # casting-time/recast lines count under their own name.
    for pattern, key in _GENERAL:
        for m in pattern.finditer(text, offset):
            span = m.span()
            if any(span[0] < e and span[1] > s for s, e in consumed):
                continue
            consumed.append(span)
            sign = -1 if m['sign'] == '-' or m.groupdict().get('down') else 1
            stat = key(m)
            found.append(StatLine(stat, recipient, _UNITS.get(stat) or (PCT if m['pct'] else PTS),
                                  sign * int(m['n']), m[0], line_no, span, condition))
    found.sort(key=lambda s: s.span)
    (conditional if condition else effects).extend(found)
    info = []
    for pattern, reason in _INFO:
        for m in pattern.finditer(text, offset):
            if any(m.start() < e and m.end() > s for s, e in consumed):
                continue
            consumed.append(m.span())
            info.append((m.start(), UnknownText(m[0], line_no, 'none', condition, reason)))
    rest = list(text)
    for s, e in consumed:
        rest[s:e] = ' ' * (e - s)
    leftover = ' '.join(''.join(rest[offset:]).split())
    items = [item for _start, item in sorted(info, key=lambda pair: pair[0])]
    if leftover:
        items.append(classify(leftover, line_no, recipient, condition))
    (conditional if condition else unknown).extend(items)


def stat_for_label(text):
    """The counted stat whose label is exactly this text ('movement speed', '"Fast Cast"'), else None."""
    text = text.strip()
    for stat, _unit, label in FAMILIES:
        if re.fullmatch('(?:' + label + ')', text, re.I):
            return stat
    return None


def classify(leftover, line_no, recipient, condition=''):
    """Unread text: crafting (no stat), one named stat, a known non-stat line, or unknown for every stat."""
    if _NOT_COMBAT.search(leftover):
        return UnknownText(leftover, line_no, 'none', condition, NOT_COMBAT)
    named = _NAMES_ONE.fullmatch(leftover)
    if named:
        stat = stat_for_label(named[1] or named[2])
        if stat:
            return UnknownText(leftover, line_no, recipient, condition, 'Amount not given', (stat,))
        if named[1]:     # Enhances "Counterstance" effect: an ability, not a counted stat
            return UnknownText(leftover, line_no, 'none', condition, NOT_COUNTED)
    if _NO_STAT.fullmatch(leftover):
        return UnknownText(leftover, line_no, 'none', condition, NOT_COUNTED)
    return UnknownText(leftover, line_no, recipient, condition)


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
                and not (_CONDITION.match(line) or _RECIPIENT.match(line) or _ANY_PREFIX.match(line)
                         or _LINE_INFO.match(line))
                and (_DANGLING.search(out[last]) or text[0].islower())):
            out[last] = out[last].rstrip() + ' ' + text
            out[i] = ''
            continue
        last = i if text else None
    return out


# I-32: the game often writes a heading after the DEF on one line ('DEF:18 Latent Effect:').
_MID_HEADING = re.compile(r'(?<=\S)\s+(?=(?:Latent effect|Enchantment|Dispense|Sphere|Set(?: Bonus)?|Grimoire'
                          r'|Aftermath[^:\n]{0,30}|Unity Ranking|Additional effect[^:\n]{0,40}|Main hand|Sub hand'
                          r'|(?:Right|Left) (?:ear|ring))\s*:)', re.I)


def _split_headings(lines, claimed):
    """(line index, text) pairs; a line with a heading in the middle becomes two (claimed lines stay whole)."""
    claimed_lines = {ln for ln, _s, _e in claimed}
    for line_no, line in enumerate(lines):
        if line_no in claimed_lines:
            yield line_no, line
            continue
        start = 0
        for m in _MID_HEADING.finditer(line):
            yield line_no, line[start:m.start()]
            start = m.end()
        yield line_no, line[start:]


def read_description(description: str, *, claimed=frozenset()) -> StatRead:
    """claimed: {(line index, start, end)} spans of raw lines already consumed by another rule."""
    effects, conditional, unknown = [], [], []
    recipient, condition, ambiguous = 'master', '', False
    for line_no, line in _split_headings(_join_wrapped((description or '').splitlines(), claimed), claimed):
        if not line.strip():
            continue
        if _LINE_INFO.match(line):
            recipient, condition, ambiguous = 'master', '', False
            if not any(ln == line_no and s == 0 and e >= len(line) for ln, s, e in claimed):
                unknown.append(UnknownText(line.strip(), line_no, 'none', '', ON_HIT))
            continue
        cond = _CONDITION.match(line)
        rec = _RECIPIENT.match(line)
        other = None if (cond or rec) else _ANY_PREFIX.match(line)
        offset = 0
        if cond:
            recipient, condition, ambiguous = 'master', cond[1].strip('"'), False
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
