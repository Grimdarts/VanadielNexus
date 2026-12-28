"""Framework dialogs (contract v1.3, extended by v1.4 for framework 1.2.0): GearSwap settings (Shared and per-job
tabs, Lockstyle & Macros), "Use owned item" for single-item sets, and "New set…" for an empty declared set. None
of them writes anything: the Sets page plans the result, shows exactly what changes and saves it in one
transaction.

    GearSwap settings · Fictional
    [ Shared ][ RDM ]
    Shared   Kiting      [x] Kiting set while engaged too ...
             Dual Wield  Haste source [Off ▾]  Wait for an update [5] s
    RDM      Job [RDM ▾]
             RDM settings     Enspell TP limit [0]
             Default modes    Sleep mode [Framework default (Normal) ▾]
             Lockstyle & Macros  Lockstyle [12]  Macro book [3] set [1] ...
                                                   [Cancel]  [Review and save…]

The forms are generated from the reader's `settings_schema` (v1.4) plus the plain-language labels below; with a
1.1.0 reader (no schema) the Shared tab shows the 1.1.0 switches as before.
"""
import re

from PySide6.QtCore import QObject, Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout,
                               QHeaderView, QLineEdit, QListWidget, QListWidgetItem, QScrollArea, QSpinBox,
                               QTableWidget, QTabWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from ..core import settings_edit
from . import keys, theme, widgets
from .equip_grid import SLOT_LABELS

# (feature path, label, gate) for the 1.1.0 switches and numbers shown, in examples/Settings.lua order.
SWITCHES = (
    (('town_idle',), 'Town idle set in towns', 'town_idle'),
    (('kiting', 'engaged'), 'Kiting set while engaged too', 'kiting'),
    (('kiting', 'movement_detect'), 'Kiting set whenever you move (movement detection)', 'kiting'),
    (('sleep_wakeup', 'enabled'), 'Sleep wake-up set', 'sleep_wakeup'),
    (('sleep_wakeup', 'cancel_stoneskin'), 'Cancel Stoneskin first so the wake-up gear works', 'sleep_wakeup'),
    (('received', 'enabled'), 'Received sets while party members cast on you', 'received'),
    (('elemental_belt', ), 'Hachirin-no-Obi / Orpheus\'s Sash choice', 'elemental_belt'),
    (('moonshade', 'enabled'), 'Max-TP earring instead of Moonshade at high TP', 'moonshade'),
    (('lugra', 'enabled'), 'Lugra Earring at night', 'lugra'),
    (('lugra', 'engaged'), 'Lugra Earring while engaged at night too', 'lugra'),
    (('th', 'enabled'), 'Treasure Hunter mode', 'th'),
    (('no_swap_gear', 'enabled'), 'Keep warp, XP and CP rings where you put them', 'no_swap_gear'),
    (('transport_lock', 'enabled'), 'Ask twice before Warp, Escape, Teleport and Recall', 'transport_lock'),
    (('lockstyle', 'enabled'), 'Set your lockstyle when the job loads', 'lockstyle'),
    (('macros', 'enabled'), 'Switch macro book and set on job and subjob change', 'macros'),
)
NUMBERS = (
    (('sleep_wakeup', 'hp_floor'), 'Sleep wake-up only above HP', 'sleep_wakeup'),
    (('moonshade', 'threshold'), 'Max-TP earring from TP', 'moonshade'),
)
UI_MAX = 99999      # spin box cap where the schema has no upper bound (raised to fit a larger saved value)

# Plain-language labels and help for schema keys (v1.4). The schema says what a key is; these say it in player
# words. A key without an entry gets a readable version of its name.
LABELS = {path: (text, '') for path, text, _gate in SWITCHES + NUMBERS}
LABELS.update({
    ('emergency_hp_ws', 'enabled'): ('Use Sanguine Blade at low HP',
                                   'Uses your TP to recover HP when your current sword and job combination can use '
                                   'Sanguine Blade. Undead take damage but give back no HP.'),
    ('emergency_hp_ws', 'hpp'): ('Use at or below this HP (%)', ''),
    ('received', 'timeout'): ('Give up waiting for a party cast after (seconds)', ''),
    ('transport_lock', 'window'): ('Second press counts within (seconds)', ''),
    ('lockstyle', 'delay'): ('Wait before setting lockstyle (seconds)', ''),
    ('th', 'tag_ttl'): ('Forget a Treasure Hunter tag after (seconds)', ''),
    ('weakness', 'enabled'): ('Weakness set while you are weakened', 'Uses your utility.Weakness set after a '
                              'raise. Doom, crisis defense and your locks still come first.'),
    ('cp', 'enabled'): ('Capacity Point set when CP mode is on', 'Uses your utility.CP set (usually a CP cape) '
                        'while you turn CP mode on with //gs c ps mode CP.'),
    ('aftermath', 'enabled'): ('Aftermath sets while your weapon\'s Aftermath is up', ''),
    ('dw_receiver', 'source'): ('Dual Wield tier from', 'Off uses your manual DW tier. GearInfo or HasteInfo '
                                'lets that addon tell GearSwap how much Dual Wield you need.'),
    ('dw_receiver', 'timeout'): ('Ignore the Dual Wield update after (seconds)', ''),
    ('utsu_guard', 'enabled'): ('Don\'t let a weaker Utsusemi replace your shadows', ''),
    ('utsu_guard', 'min_shadows'): ('Keep shadows when you have at least', ''),
    ('ammo_tp_guard', 'enabled'): ('Protect TP when ammo changes', ''),
    ('skillchain_observer', 'enabled'): ('Magic Burst set for your own cast in an open skillchain window', ''),
    ('required_gear', 'enabled'): ('Equip the item a spell needs (Daybreak for Dispelga, a cloak for Impact)', ''),
    ('required_gear', 'allow_weapon_swap'): ('Swap weapons for those spells when Weapon Lock is off',
                                             'With Weapon Lock on, the spell is stopped with a warning instead.'),
    ('enchantment', 'enabled'): ('Use enchanted rings with //gs c ps enchant', ''),
    ('enchantment', 'timeout'): ('Give up on a ring after (seconds)', ''),
    ('enchantment', 'allowed_items'): ('Rings //gs c ps enchant may use', ''),
    ('ammo_warning', 'enabled'): ('Warn when ammo runs low', ''),
    ('ammo_warning', 'threshold'): ('Warn at this many left', ''),
    ('aftermath', 'weapon_ids'): ('Weapons that use the Aftermath sets (empty: the built-in list)', ''),
    ('cor', 'roll_tp_ceiling'): ('Swap roll weapons only at or below this TP', 'Adaptive roll mode, idle only.'),
    ('cor', 'roll_restore_timeout'): ('Put weapons back after a roll within (seconds)', ''),
    ('ammo', 'ranged_id'): ('Ammo for normal ranged attacks (item ID, 0: none)', ''),
    ('ammo', 'accuracy_id'): ('Ammo for ranged accuracy mode (item ID, 0: none)', ''),
    ('ammo', 'ws_id'): ('Ammo for ranged weapon skills (item ID, 0: none)', ''),
    ('ammo', 'magic_id'): ('Ammo for magic weapon skills (item ID, 0: none)', 'Leaden Salute, Wildfire, '
                           'Trueflight, Aeolian Edge, Blade: Ei and Blade: Yu.'),
    ('ammo', 'qd_id'): ('Ammo for Quick Draw (item ID, 0: none)', ''),
    ('ammo', 'melee_ws_id'): ('Ammo for melee weapon skills (item ID, 0: none)', ''),
    ('ammo', 'reserve'): ('Stop choosing ranged ammo at this many left', 'At or below this count the ranged '
                          'ammo above is no longer picked for you.'),
    ('warp_spells', 'delay'): ('Wait before casting Warp or Warp II with Ctrl+W (seconds)', 'Press Ctrl+W again '
                               'within this time to cancel. Warp II also tells your party. 0 casts at once.'),
    ('unpack', 'enabled'): ('Enable Unpack hotkeys', 'Open one ammo pouch, quiver, or toolbag with a hotkey or G13 key.'),
    ('dnc', 'closed_position'): ('Use Closed Position gear', 'Uses your Closed Position set while engaged.'),
    ('run', 'ignore_sird'): ('Spells that skip spell interruption gear', ''),
    ('run', 'embolden_hold'): ('Keep Embolden gear while the buff is active', ''),
    ('run', 'ward_cancel'): ('Cancel a ward when you press it again', ''),
    ('drk', 'spikes_hold'): ('Keep Dread Spikes gear while the buff is active', ''),
    ('drg', 'high_tp'): ('High-TP weapon skill gear threshold (TP)', ''),
    ('nin', 'migawari_notice'): ('Notify when Migawari wears off', ''),
    ('nin', 'nagi_swap'): ('Equip Nagi gear for Mijin Gakure', ''),
    ('nin', 'day_movement'): ('Use daytime movement speed gear while idle', ''),
    ('nin', 'tool_warning'): ('Warn at this many Utsusemi tools left', 'Set to 0 to turn off the warning.'),
    ('rng', 'camouflage_hold'): ('Keep Camouflage gear while the buff is active', ''),
    ('rdm', 'instant_precise_gear'): ('Equip casting gear early during Chainspell or Spontaneity', ''),
    ('rdm', 'quick_magic'): ('Quick Magic on utility spells', 'Uses your Quick Magic set outside Magic Burst mode.'),
    ('rdm', 'self_phalanx_upgrade'): ('Turn self-cast Phalanx II into Phalanx', ''),
    ('rdm', 'latent_refresh_mpp'): ('Idle Refresh gear MP threshold (%)', ''),
    ('rdm', 'enspell_tp_ceiling'): ('Swap Enspell weapons at or below this TP', ''),
    ('rdm', 'buff_weapon_tp_ceiling'): ('Swap buff and Convert weapons at or below this TP', ''),
    ('rdm', 'enfeeble_timers'): ('Enfeebling countdown bars', 'Shows Sleep, Bind, Break, and Gravity in the Timers addon.'),
    ('blm', 'quick_magic'): ('Quick Magic on utility spells', 'Uses your Quick Magic set outside Magic Burst mode.'),
    ('blm', 'spaekona_auto'): ('Use Spaekona body at low MP', 'Applies to Elemental Magic in Normal casting mode.'),
    ('blm', 'spaekona_mpp'): ('Spaekona body MP threshold (%)', 'Swaps at or below this MP percentage.'),
    ('blm', 'latent_dt_hpp'): ('Idle damage taken gear HP threshold (%)', ''),
    ('blm', 'latent_refresh_mpp'): ('Idle Refresh gear MP threshold (%)', ''),
    ('blm', 'mana_wall_hold'): ('Hold Mana Wall gear during WS and abilities', ''),
    ('blm', 'seidr_mpp'): ('Seidr body MP threshold (%)', 'Swaps at or below this MP percentage. Set to 0 to turn it off.'),
    ('sch', 'seidr_mpp'): ('Seidr body MP threshold (%)', 'Swaps at or below this MP percentage. Set to 0 to turn it off.'),
    ('sch', 'latent_refresh_mpp'): ('Idle Refresh gear MP threshold (%)', ''),
    ('sch', 'klimaform_weather_only'): ('Use Klimaform gear only when weather matches the spell', ''),
    ('geo', 'seidr_mpp'): ('Seidr body MP threshold (%)', 'Swaps at or below this MP percentage. Set to 0 to turn it off.'),
    ('geo', 'pet_hpp_floor'): ('Hold Luopan HP gear above this HP (%)', 'Applies when Luopan mode is HoldHP.'),
    ('whm', 'paralyna_no_swap'): ('Skip Paralyna gear swaps while paralyzed', 'Keeps your character from blinking.'),
    ('whm', 'latent_refresh_mpp'): ('Idle Refresh gear MP threshold (%)', ''),
    ('whm', 'devotion_min_hpp'): ('Minimum HP (%) to use Devotion', 'Set to 0 to turn off the HP check.'),
    ('blu', 'replace_stoneskin'): ('Replace old Stoneskin on cast', 'Cancels old Stoneskin as Diamondhide or Magic Barrier lands.'),
    ('blu', 'unbridled_notice'): ('Warn when a spell needs Unbridled Learning', ''),
    ('blu', 'latent_refresh_mpp'): ('Idle Refresh gear MP threshold (%)', ''),
    ('blu', 'crowd_control_timers'): ('Blue Magic sleep and petrify timers', 'Shows countdowns in the Timers addon.'),
    ('blu', 'spellset_macros'): ('Spell set macros', ''),
    ('brd', 'auto_pianissimo'): ('Use Pianissimo for single-target songs', 'Applies when you sing a buff to a party member.'),
    ('brd', 'nightingale_instant'): ('Equip song gear early during Nightingale', ''),
    ('brd', 'troubadour_duration'): ('Use Lullaby duration gear during Troubadour', ''),
    ('brd', 'miracle_cheer'): ('Use Miracle Cheer gear for Ballad', ''),
    ('brd', 'song_timers'): ('Song countdown bars', 'Shows song duration in the Timers addon.'),
    ('geo', 'blaze_hold'): ('Hold Blaze of Glory gloves', 'Keeps the gloves on until your Luopan spawns.'),
    ('geo', 'entrust_self_guard'): ('Block Entrust on yourself', ''),
    ('geo', 'active_luopan_notice'): ('Warn if a Luopan is already out', ''),
    ('geo', 'pet_max_distance'): ('Luopan distance warning (yalms)', ''),
    ('smn', 'lag_retry'): ('Re-equip Blood Pact gear during lag', ''),
    ('smn', 'enticer_merit_tp'): ('Enticer gear maximum pet TP for merit Blood Pacts', ''),
    ('smn', 'enticer_rage_tp'): ('Enticer gear maximum pet TP for other magical Rage Blood Pacts', ''),
    ('smn', 'pet_gear_timeout'): ('Maximum time to hold Blood Pact gear (seconds)', ''),
    ('smn', 'avatar_macros'): ('Avatar macros', ''),
    ('smn', 'siphon_zodiac'): ('Use Zodiac Ring for Elemental Siphon', ''),
    ('smn', 'siphon_command'): ('Enable the Elemental Siphon shortcut', ''),
    # Framework 1.2.25 (melee jobs).
    ('war', 'stance_cancel'): ('Switch between Berserk and Defender in one press', 'Cancels the other stance first.'),
    ('pld', 'latch_seconds'): ('Hold Max HP gear after a Cure-cheat self-Cure (seconds)', 'Set to 0 to turn it off.'),
    ('pld', 'rampart_sird_merits'): ('Skip SIRD gear while Rampart is up', 'Only for fully merited Iron Will.'),
    ('run', 'rayke_gambit_timers'): ('Rayke and Gambit countdown bars', 'Shows them in the Timers addon.'),
    ('drk', 'drain_aspir_downgrade'): ('Cast a lower Drain or Aspir when the tier is on cooldown', ''),
    ('sam', 'meikyo_hold'): ('Hold Meikyo Shisui feet while it is active', ''),
    ('sam', 'meikyo_cancel_low_tp'): ('Cancel Meikyo Shisui after a WS under 1000 TP', ''),
    ('drg', 'dismiss_guard'): ('Block Dismiss when your wyvern is hurt', 'Avoids the long Call Wyvern wait.'),
    ('drg', 'spirit_bond_cancel'): ('Press Spirit Bond again to cancel it', ''),
    ('mnk', 'boost_grace'): ('Hold Boost gear after pressing Boost (seconds)', 'Set to 0 to turn it off.'),
    ('mnk', 'boost_warcry_guard'): ('Warn when Boost and Warcry conflict', ''),
    ('drg', 'breath_hpp', 'mage'): ('Healing Breath trigger HP (%), mage subjob', ''),
    ('drg', 'breath_hpp', 'hybrid'): ('Healing Breath trigger HP (%), hybrid subjob', ''),
    ('drg', 'breath_hpp', 'mage_armet'): ('Trigger HP (%) with HB trigger gear, mage subjob', 'Used when your HB_Trigger set is filled.'),
    ('drg', 'breath_hpp', 'hybrid_armet'): ('Trigger HP (%) with HB trigger gear, hybrid subjob', 'Used when your HB_Trigger set is filled.'),
    # Framework 1.2.26 (ranged and pet jobs, plus the last Batch 4 items).
    ('pld', 'duban_fallback_hp'): ('Low-HP fallback shield for Duban (% max HP)', 'Stages that drain HP only. Set to 0 to turn it off.'),
    ('mnk', 'impetus_hits'): ('Impetus hits before the WS body swaps in', ''),
    ('mnk', 'impetus_accuracy_hits'): ('Impetus hits before the WS body swaps in (WS Accuracy)', ''),
    ('thf', 'sata_feint'): ('Count Feint in Treasure Hunter SATA mode', ''),
    ('nin', 'ni_cancel'): ('Drop 1-2 leftover shadows when casting Utsusemi: Ni', ''),
    ('dnc', 'stance_cancel'): ('Drop Saber Dance for a Waltz, Fan Dance for a Samba', ''),
    ('dnc', 'waltz_full_hp_guard'): ('Block Curing Waltz on a target at full HP', ''),
    ('rng', 'true_shot'): ('True Shot gear at the sweet-spot distance', ''),
    ('rng', 'true_shot_min'): ('True Shot closest distance (yalms)', 'Set to 0 to use the weapon default.'),
    ('rng', 'true_shot_max'): ('True Shot farthest distance (yalms)', 'Set to 0 to use the weapon default.'),
    ('rng', 'shadowbind_timer'): ('Shadowbind countdown bar', 'Shows it in the Timers addon.'),
    ('cor', 'true_shot'): ('True Shot gear at the sweet-spot distance', ''),
    ('cor', 'true_shot_min'): ('True Shot closest distance (yalms)', 'Set to 0 to use the weapon default.'),
    ('cor', 'true_shot_max'): ('True Shot farthest distance (yalms)', 'Set to 0 to use the weapon default.'),
    ('cor', 'light_shot_timer'): ('Light Shot sleep countdown bar', 'Shows it in the Timers addon.'),
    ('bst', 'jug_item_id'): ('Jug broth for Call Beast (item ID, 0: off)', ''),
    ('bst', 'jug_prefer_hq'): ('Prefer HQ broth for Bestial Loyalty', ''),
    ('bst', 'single_fallback_shield'): ('Fallback shield when not dual wielding', ''),
    ('bst', 'loyalty_call_beast_fallback'): ('Use Call Beast when Bestial Loyalty is on cooldown', ''),
    ('pup', 'pet_ws_tp'): ('Automaton WS gear from this pet TP (0: off)', ''),
    ('pup', 'strobe_seconds'): ('Pet enmity gear window after Provoke/Strobe (seconds)', ''),
    ('pup', 'flashbulb_seconds'): ('Pet enmity gear window after Flashbulb (seconds)', ''),
    ('pup', 'oil_item_id'): ('Automaton Oil for Repair and Maintenance (item ID, 0: off)', ''),
    ('pup', 'maneuver_command'): ('Enable the Maneuver refresh shortcut', ''),
    ('bst', 'ready_tp_bonus_below'): ('Use Ready TP Bonus gear below this pet TP', ''),
    ('bst', 'always_swap_moves'): ('Ready moves that can swap weapons', ''),
    ('pup', 'overdrive_hold'): ('Keep Overdrive gear while the buff is active', ''),
})
# Base protections (`protections.*`, framework 1.2.0 schema). No manifest gate: they are always available.
PROTECTION_LABELS = {
    ('crisis_defense',): ('Defensive set while you can\'t act (crisis defense)',
                          'Uses your Defensive set while you are asleep, stunned, petrified or terrified.'),
    ('doom_hold',): ('Hold your Doom set while doomed', 'Uses your utility.Doom set until Doom wears off.'),
    ('ammo_guard',): ('Keep rare ammo from being shot', 'Stops a ranged attack that would fire protected ammo '
                      '(Hauksbok, Animikii).'),
    ('buff_cancel',): ('Cancel the old buff when you recast it', 'Removes Sneak before Spectral Jig and old '
                       'shadows before Utsusemi: Ichi, so the new one lands.'),
    ('buff_cancel', 'monomi'): ('Also cancel Sneak before Monomi: Ichi', ''),
}
RECORD_TITLES = {
    'emergency_hp_ws': 'Emergency HP Recovery',
    'town_idle': 'Town', 'kiting': 'Kiting', 'sleep_wakeup': 'Sleep wake-up', 'received': 'Received sets',
    'elemental_belt': 'Elemental belt', 'moonshade': 'Moonshade / Max TP', 'lugra': 'Lugra Earring',
    'th': 'Treasure Hunter', 'no_swap_gear': 'Items kept in place', 'transport_lock': 'Teleport safety',
    'lockstyle': 'Lockstyle', 'macros': 'Macros', 'weakness': 'Weakness', 'cp': 'Capacity Points',
    'aftermath': 'Aftermath', 'dw_receiver': 'Dual Wield', 'utsu_guard': 'Utsusemi', 'ammo_tp_guard': 'Ammo',
    'skillchain_observer': 'Magic Burst', 'required_gear': 'Spells that need an item',
    'enchantment': 'Enchanted rings', 'ammo_warning': 'Ammo warning', 'ammo': 'Ammo',
    'unpack': 'Unpack pouches, quivers, and toolbags',
}
_WORDS = {'hp': 'HP', 'mp': 'MP', 'tp': 'TP', 'hpp': 'HP %', 'mpp': 'MP %', 'sird': 'SIRD', 'ws': 'WS',
          'hud': 'HUD', 'id': 'ID', 'ids': 'IDs', 'dw': 'DW', 'qd': 'QD', 'ja': 'JA', 'cp': 'CP', 'th': 'TH',
          'sata': 'SA/TA', 'am': 'AM'}
_SCROLL_ENTRIES = 10           # shared rows before the Shared tab scrolls
SMN_AVATARS = (
    'Carbuncle', 'Cait Sith', 'Ifrit', 'Shiva', 'Garuda', 'Titan',
    'Ramuh', 'Leviathan', 'Fenrir', 'Diabolos', 'Alexander', 'Siren',
)
MACRO_MAP_UI = {
    'BLU': {
        'path': ('blu', 'spellset_macros'),
        'title': 'Spell set macros',
        'column': 'Spell set',
        'add_label': 'Add spell set',
        'remove_label': 'Remove selected',
        'placeholder': 'Spell set name',
        'choices': (),
        'caption': 'Switch macro book and set automatically when you load a Blue Magic spell set.',
        'update_note': 'Update the GearSwap framework from Settings to edit spell set macros here.',
    },
    'SMN': {
        'path': ('smn', 'avatar_macros'),
        'title': 'Avatar macros',
        'column': 'Avatar',
        'add_label': 'Add avatar',
        'remove_label': 'Remove selected',
        'placeholder': 'Avatar name',
        'choices': SMN_AVATARS,
        'caption': 'Switch macro book and set automatically when you summon an avatar.',
        'update_note': 'Update the GearSwap framework from Settings to edit avatar macros here.',
    },
}


def plain_words(key: str) -> str:
    words = [w for w in re.split(r'[_\s]+', str(key)) if w]
    text = ' '.join(_WORDS.get(w.casefold(), w) for w in words)
    return text[:1].upper() + text[1:] if text else str(key)


def label_for(path) -> str:
    entry = LABELS.get(tuple(path))
    return entry[0] if entry else plain_words(path[-1])


def help_for(path) -> str:
    entry = LABELS.get(tuple(path))
    return entry[1] if entry else ''


def record_title(key: str) -> str:
    return RECORD_TITLES.get(key) or plain_words(key)


_get = settings_edit._get     # walk a nested dict by path; None when a key is missing


def change_label(label: str) -> str:
    """A SettingsChange label ('features.kiting.engaged', 'PLD features.pld.max_hp_floor', 'COR default RollMode')
    in player words for the save preview."""
    head, _, rest = str(label).partition(' ')
    if label.startswith('features.') and label != 'features.no_swap_gear.items':
        return label_for(tuple(label.split('.')[1:]))
    if head in settings_edit.JOB_CODES and rest.startswith('features.'):
        return f'{head}: {label_for(tuple(rest.split(".")[1:]))}'
    if head in settings_edit.JOB_CODES and rest.startswith('default '):
        mode = rest[len('default '):]
        return f'{head}: default {plain_words(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", mode)).lower()}'
    if label == 'features.no_swap_gear.items':
        return 'Items kept in place'
    if label.startswith('protections.'):
        path = tuple(label.split('.')[1:])
        return PROTECTION_LABELS.get(path, (plain_words(path[-1]), ''))[0]
    return label


# --- schema-driven fields ------------------------------------------------------------------------------------

class _WheelGuard(QObject):
    """Keep the wheel behavior when a framework dialog is used on its own."""

    def eventFilter(self, obj, event):
        return keys.forward_unfocused_wheel(obj, event)


def _guard_wheel(widget):
    widget.setFocusPolicy(Qt.StrongFocus)
    guard = _WheelGuard(widget)
    widget.installEventFilter(guard)
    widget._wheel_guard = guard
    return widget


def make_field(spec, value):
    """A widget for one schema leaf showing `value`; None for a kind the app doesn't edit (map)."""
    kind = spec.get('kind')
    low, high = spec.get('min'), spec.get('max')
    if kind == 'bool':
        widget = QCheckBox()
        widget.setChecked(bool(value))
    elif kind == 'int':
        widget = _guard_wheel(QSpinBox())
        current = int(value if isinstance(value, (int, float)) and not isinstance(value, bool) else (low or 0))
        top = high if high is not None else max(UI_MAX, current)
        widget.setRange(int(low if low is not None else min(0, current)), int(top))
        widget.setValue(current)
    elif kind == 'num':
        widget = _guard_wheel(QDoubleSpinBox())
        widget.setDecimals(2)
        current = float(value if isinstance(value, (int, float)) and not isinstance(value, bool) else (low or 0))
        widget.setRange(float(low if low is not None else min(0.0, current)),
                        float(high if high is not None else max(UI_MAX, current)))
        widget.setValue(current)
    elif kind == 'enum':
        widget = _guard_wheel(QComboBox())
        values = [str(v) for v in spec.get('values') or ()]
        widget.addItems(values)
        if value is not None and str(value) not in values:
            widget.addItem(str(value))      # a hand-written value stays visible and unchanged
        if value is not None:
            widget.setCurrentText(str(value))
    elif kind in ('string_list', 'id_list') and spec.get('values'):
        widget = QListWidget()
        chosen = set(value or ())
        for option in spec['values']:
            item = QListWidgetItem(str(option))
            item.setData(Qt.UserRole, option)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if option in chosen else Qt.Unchecked)
            widget.addItem(item)
        widget.setMaximumHeight(22 * min(6, max(2, len(spec['values']))) + 6)
    elif kind in ('string_list', 'id_list'):
        widget = QLineEdit(', '.join(str(v) for v in value or ()))
        widget.setPlaceholderText('Comma separated' + (' item IDs' if kind == 'id_list' else ' names'))
    else:
        return None
    tip = help_for(spec.get('path') or ())
    if tip:
        widget.setToolTip(tip)
    return widget


def field_value(spec, widget):
    kind = spec.get('kind')
    if kind == 'bool':
        return widget.isChecked()
    if kind == 'int':
        return widget.value()
    if kind == 'num':
        number = widget.value()
        return int(number) if float(number).is_integer() else number
    if kind == 'enum':
        return widget.currentText()
    if isinstance(widget, QListWidget):
        return [widget.item(i).data(Qt.UserRole) for i in range(widget.count())
                if widget.item(i).checkState() == Qt.Checked]
    out = []
    for token in (t.strip() for t in widget.text().split(',')):
        if token:
            out.append(int(token) if kind == 'id_list' and token.isdigit() else token)
    return out


def changed(spec, before, after) -> bool:
    kind = spec.get('kind')
    if kind == 'bool':
        return bool(before) != bool(after)
    if kind in ('string_list', 'id_list'):
        before = list(before or ())
        if spec.get('values'):
            return set(before) != set(after)
        return before != list(after)
    return before != after


def _value_or_default(spec, value):
    """The effective value, or the schema default when the reader returned none for this key."""
    return spec.get('default') if value is None else value


def _field_row(form, spec, widget, text=None) -> None:
    if spec.get('kind') == 'bool':
        widget.setText(text or label_for(spec['path']))
        form.addRow(widget)
    else:
        form.addRow(text or label_for(spec['path']), widget)


class FrameworkSettingsDialog(QDialog):
    """`features`: shared effective values; `gate`: installed manifest features; `jobs`: profile jobs;
    `job_values`: {JOB: {'lockstyle': n or None, 'macros': {...} or None}}; `view`: a
    `settings_edit.SettingsView` from the reader response (None: the 1.1.0 form)."""

    def __init__(self, character, features, gate, jobs, job_values, current_job='', parent=None,
                 kiting_now=None, view=None):
        super().__init__(parent)
        self.setWindowTitle(f'GearSwap settings · {character}')
        self.setMinimumWidth(600)
        self._features = features or {}
        self._gate = set(gate or ())
        self._jobs = list(jobs or [])
        self._view = view or settings_edit.settings_view({'features': self._features})
        self._initial_jobs = {j: dict(job_values.get(j) or {}) for j in self._jobs}
        self._job_state = {j: {'lockstyle': (job_values.get(j) or {}).get('lockstyle'),
                               'macros': _copy_macros((job_values.get(j) or {}).get('macros'))} for j in self._jobs}
        self._feature_state = {}      # {JOB: {path: value}} per-job settings as last shown
        self._macro_map_state = {}    # {JOB: [(name, book, set_no), ...]} per-job macro map rows
        self._mode_state = {}         # {JOB: {Mode: value or None}}
        self._shown_job = None
        self.switches, self.numbers, self.fields = {}, {}, {}
        self.job_fields, self.mode_combos, self.override_notes = {}, {}, {}
        self.protection_fields = {}
        lay = QVBoxLayout(self)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)

        # --- Shared tab
        shared_page = QWidget()
        shared_lay = QVBoxLayout(shared_page)
        shared_lay.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        self.features_box = inner
        flay = QVBoxLayout(inner)
        shown = self._build_shared(flay)
        if kiting_now is not None and 'kiting' in self._gate:
            flay.addWidget(widgets.button('Toggle Kiting now (this session)', 'ghost', kiting_now,
                                          'Sends //gs c ps toggle kiting to the running game. Not saved.'))
        if not shown:
            flay.addWidget(widgets.label('The installed GearSwap framework has no Tier 1 features. Update it from '
                                         'Settings first.', 'Caption', wrap=True))
        if self._view.stale_jobs:
            flay.addWidget(widgets.label(
                f'Settings.lua also has settings for {", ".join(self._view.stale_jobs)}, which this profile '
                "doesn't use. GearSwap skips them.", 'Caption', wrap=True))
        flay.addStretch(1)
        scroll.setWidget(inner)
        shared_lay.addWidget(scroll)
        self.tabs.addTab(shared_page, 'Shared')
        if shown > _SCROLL_ENTRIES or self._jobs:
            self.setMinimumHeight(560)

        # --- Job tab
        job_page = QWidget()
        job_outer = QVBoxLayout(job_page)
        top = QHBoxLayout()
        self.job_combo = _guard_wheel(QComboBox())
        self.job_combo.addItems(self._jobs)
        top.addWidget(widgets.label('Job', 'Caption'))
        top.addWidget(self.job_combo)
        top.addStretch(1)
        job_outer.addLayout(top)
        job_scroll = QScrollArea()
        job_scroll.setWidgetResizable(True)
        job_inner = QWidget()
        jlay = QVBoxLayout(job_inner)
        self.job_box = QGroupBox('Job settings')
        self.job_form = QFormLayout(self.job_box)
        jlay.addWidget(self.job_box)

        self.macro_map_box = QGroupBox('Spell set macros')
        mmlay = QVBoxLayout(self.macro_map_box)
        self.macro_map_caption = widgets.label('', 'Caption', wrap=True)
        mmlay.addWidget(self.macro_map_caption)
        self.macro_map_table = QTableWidget(0, 3)
        self.macro_map_table.setMinimumHeight(120)
        self.macro_map_table.setHorizontalHeaderLabels(['Name', 'Macro book', 'Macro set'])
        mm_header = self.macro_map_table.horizontalHeader()
        mm_header.setSectionResizeMode(0, QHeaderView.Stretch)
        mm_header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        mm_header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.macro_map_table.verticalHeader().hide()
        self.macro_map_table.verticalHeader().setDefaultSectionSize(36)
        mmlay.addWidget(self.macro_map_table)
        self.add_macro_map_btn = widgets.button('Add row', 'ghost', lambda _checked=False: self._add_macro_map_row())
        self.remove_macro_map_btn = widgets.button('Remove selected', 'ghost',
                                                   lambda _checked=False: self._remove_macro_map_row())
        mmlay.addLayout(widgets.hbox(self.add_macro_map_btn, self.remove_macro_map_btn, None))
        self.macro_map_note = widgets.label('', 'Caption', wrap=True)
        self.macro_map_note.hide()
        mmlay.addWidget(self.macro_map_note)
        self.macro_map_box.hide()
        jlay.addWidget(self.macro_map_box)

        self.modes_box = QGroupBox('Default modes')
        self.modes_form = QFormLayout(self.modes_box)
        jlay.addWidget(self.modes_box)

        self.macro_box = QGroupBox('Lockstyle && Macros')
        mlay = QVBoxLayout(self.macro_box)
        mtop = QHBoxLayout()
        self.lockstyle_spin = _guard_wheel(QSpinBox())
        self.lockstyle_spin.setRange(0, settings_edit.LOCKSTYLE_RANGE[1])
        self.lockstyle_spin.setSpecialValueText('None')
        self.book_spin = _guard_wheel(QSpinBox())
        self.book_spin.setRange(0, settings_edit.BOOK_RANGE[1])
        self.book_spin.setSpecialValueText('None')
        self.set_spin = _guard_wheel(QSpinBox())
        self.set_spin.setRange(0, settings_edit.SET_RANGE[1])
        self.set_spin.setSpecialValueText('None')
        for caption, widget in (('Lockstyle set', self.lockstyle_spin), ('Macro book', self.book_spin),
                                ('Set', self.set_spin)):
            mtop.addWidget(widgets.label(caption, 'Caption'))
            mtop.addWidget(widget)
        mtop.addStretch(1)
        mlay.addLayout(mtop)
        self.subjob_table = QTableWidget(0, 3)
        self.subjob_table.setMinimumHeight(100)
        self.subjob_table.setHorizontalHeaderLabels(['Subjob', 'Macro book', 'Set'])
        self.subjob_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.subjob_table.verticalHeader().hide()
        mlay.addWidget(widgets.label('Per subjob (optional): replaces the job\'s macro book and set while that '
                                     'subjob is on.', 'Caption', wrap=True))
        mlay.addWidget(self.subjob_table)
        self.add_sub_btn = widgets.button('Add subjob', 'ghost', self._add_subjob_row)
        self.remove_sub_btn = widgets.button('Remove subjob', 'ghost', self._remove_subjob_row)
        mlay.addLayout(widgets.hbox(self.add_sub_btn, self.remove_sub_btn, None))
        self.macro_note = widgets.label('', 'Caption', wrap=True)
        mlay.addWidget(self.macro_note)
        show_lock, show_macros = 'lockstyle' in self._gate, 'macros' in self._gate
        self.lockstyle_spin.setEnabled(show_lock)
        for widget in (self.book_spin, self.set_spin, self.subjob_table, self.add_sub_btn, self.remove_sub_btn):
            widget.setEnabled(show_macros)
        self.macro_box.setVisible(bool(self._jobs) and (show_lock or show_macros))
        jlay.addWidget(self.macro_box)
        jlay.addStretch(1)
        job_scroll.setWidget(job_inner)
        job_outer.addWidget(job_scroll)
        self.job_tab_index = self.tabs.addTab(job_page, 'Job')
        self.tabs.setTabVisible(self.job_tab_index, bool(self._jobs))

        self.job_combo.currentTextChanged.connect(self._job_changed)
        if current_job in self._jobs:
            self.job_combo.setCurrentText(current_job)
        self._job_changed(self.job_combo.currentText())
        if current_job in self._jobs and not shown:
            self.tabs.setCurrentIndex(self.job_tab_index)

        self.cancel_btn = widgets.button('Cancel', 'ghost', self.reject)
        self.save_btn = widgets.button('Review and save…', 'primary', self.accept)
        lay.addLayout(widgets.hbox(None, self.cancel_btn, self.save_btn))

    # --- shared tab ------------------------------------------------------
    def _shared_specs(self) -> list:
        """(spec, label) rows to show, in order. 1.1.0: the original switches then numbers."""
        schema = self._view.shared_schema
        if self._view.legacy:
            rows = [(schema[path], text) for path, text, gate in SWITCHES if gate in self._gate and path in schema]
            rows += [(schema[path], text) for path, text, gate in NUMBERS if gate in self._gate and path in schema]
            return rows
        out = []
        for path, spec in schema.items():
            if spec.get('source') != 'reader':
                continue                     # only what the installed reader declares
            if spec.get('kind') == 'map' or (spec.get('feature') or path[0]) not in self._gate:
                continue
            if (spec.get('legacy') or ('',))[0] in ('map', 'list'):
                continue
            out.append((spec, None))
        return out

    def _build_shared(self, flay) -> int:
        groups = {}
        for spec, text in self._shared_specs():
            path = spec['path']
            widget = make_field(spec, _value_or_default(spec, _get(self._features, path)))
            if widget is None:
                continue
            key = 'Gear features' if self._view.legacy else record_title(path[0])
            if key not in groups:
                box = QGroupBox(key)
                groups[key] = QFormLayout(box)
                flay.addWidget(box)
            form = groups[key]
            _field_row(form, spec, widget, text)
            note = widgets.label('', 'Caption')
            note.hide()
            form.addRow(note)
            self.override_notes[path] = note
            self.fields[path] = (spec, widget)
            if spec.get('kind') == 'bool':
                self.switches[path] = widget
            elif spec.get('kind') == 'int':
                self.numbers[path] = widget
        self._build_protections(flay)
        return len(self.fields) + len(self.protection_fields)

    def _build_protections(self, flay) -> None:
        """Base protections the reader declares (always available). Only a switch written in Settings.lua can be
        changed here; the others show their current value."""
        schema = self._view.protection_schema or {}
        if self._view.legacy or not schema:
            return
        box = QGroupBox('Protections')
        form = QFormLayout(box)
        unwritten = False
        for path, spec in schema.items():
            value = _get(self._view.protections, path)
            if isinstance(value, dict):          # buff_cancel written as {monomi = ...}: the switch itself is on
                value = True
            widget = QCheckBox(PROTECTION_LABELS.get(path, (plain_words(path[-1]), ''))[0])
            widget.setChecked(bool(spec.get('default') if value is None else value))
            tip = PROTECTION_LABELS.get(path, ('', ''))[1]
            if tip:
                widget.setToolTip(tip)
            if path not in self._view.protection_written:
                widget.setEnabled(False)
                unwritten = True
            form.addRow(widget)
            self.protection_fields[path] = widget
        if unwritten:
            form.addRow(widgets.label('Greyed switches aren\'t written in your Settings.lua yet, so the app leaves '
                                      'them as they are.', 'Caption', wrap=True))
        flay.addWidget(box)

    def _show_overrides(self, job) -> None:
        own = (self._view.overrides or {}).get(job) or set()
        for path, note in self.override_notes.items():
            if path in own:
                note.setText(f'{job} sets its own value in Settings.lua, so this doesn\'t change {job}.')
                note.show()
            else:
                note.hide()

    # --- job tab ---------------------------------------------------------
    def _job_specs(self, job) -> list:
        return [spec for path, spec in (self._view.job_schemas.get(job) or {}).items()
                if spec.get('kind') != 'map' and (spec.get('feature') or path[0]) in self._gate]

    def _job_feature_value(self, job, path):
        state = self._feature_state.get(job)
        if state is not None and path in state:
            return state[path]
        spec = (self._view.job_schemas.get(job) or {}).get(path) or {}
        return _value_or_default(spec, _get(self._view.job_features.get(job) or {}, path))

    def _store_job(self) -> None:
        job = self._shown_job
        if not job:
            return
        lock = self.lockstyle_spin.value() or None
        book, set_no = self.book_spin.value(), self.set_spin.value()
        subjobs = {}
        for row in range(self.subjob_table.rowCount()):
            combo = self.subjob_table.cellWidget(row, 0)
            book_w, set_w = self.subjob_table.cellWidget(row, 1), self.subjob_table.cellWidget(row, 2)
            sub = combo.currentText() if combo else ''
            if sub and book_w.value() and set_w.value():
                subjobs[sub] = {'book': book_w.value(), 'set': set_w.value()}
        macros = None
        if book and set_no:
            macros = {'book': book, 'set': set_no}
            if subjobs:
                macros['subjobs'] = subjobs
        self._job_state[job] = {'lockstyle': lock, 'macros': macros}
        self._feature_state[job] = {path: field_value(spec, widget) for path, (spec, widget) in self.job_fields.items()}
        if self._macro_map_editable(job):
            self._macro_map_state[job] = self._read_macro_map_table()
        self._mode_state[job] = {mode: combo.currentData() for mode, combo in self.mode_combos.items()}

    def _clear_form(self, form) -> None:
        while form.rowCount():
            form.removeRow(0)

    def _job_changed(self, job) -> None:
        self._store_job()
        self._shown_job = job
        self.tabs.setTabText(self.job_tab_index, job or 'Job')
        state = self._job_state.get(job) or {}
        self.lockstyle_spin.setValue(int(state.get('lockstyle') or 0))
        macros = state.get('macros') or {}
        self.book_spin.setValue(int(macros.get('book') or 0))
        self.set_spin.setValue(int(macros.get('set') or 0))
        self.subjob_table.setRowCount(0)
        for sub, pair in sorted((macros.get('subjobs') or {}).items()):
            self._add_subjob_row(sub, pair.get('book'), pair.get('set'))
        self.macro_note.setText('A subjob entry needs the job\'s own macro book and set too.')

        self._clear_form(self.job_form)
        self.job_fields = {}
        current_record = None
        for spec in self._job_specs(job):
            path = spec['path']
            widget = make_field(spec, self._job_feature_value(job, path))
            if widget is None:
                continue
            if path[0] != current_record and len(path) > 1:
                current_record = path[0]
                if current_record != job.lower():
                    self.job_form.addRow(widgets.label(record_title(current_record), 'Caption'))
            if job == 'DRK' and path == ('emergency_hp_ws', 'enabled'):
                widget.setToolTip(
                    'Uses TP to recover a share of the damage dealt by Sanguine Blade with a sword '
                    'or Catastrophe with an eligible scythe. Apocalypse, Bec de Faucon in Dynamis, '
                    'and a charged Crisis Scythe can grant Catastrophe. Undead take damage but give back no HP.'
                )
                _field_row(self.job_form, spec, widget, 'Use Sanguine Blade or Catastrophe at low HP')
            else:
                _field_row(self.job_form, spec, widget)
            self.job_fields[path] = (spec, widget)
        self.job_box.setTitle(f'{job} settings')
        self.job_box.setVisible(bool(self.job_fields))
        self._load_macro_map(job)

        self._clear_form(self.modes_form)
        self.mode_combos = {}
        order = (self._view.mode_order.get(job) or {}) if not self._view.legacy and (
            (job or '').lower() in self._gate) else {}
        saved = self._mode_state.get(job)
        for mode, values in order.items():
            combo = _guard_wheel(QComboBox())
            fallback = (self._view.mode_defaults.get(job) or {}).get(mode) or (values[0] if values else '')
            combo.addItem(f'Framework default ({fallback})', None)
            for value in values:
                combo.addItem(value, value)
            current = saved.get(mode) if saved is not None else (self._view.default_modes.get(job) or {}).get(mode)
            index = combo.findData(current) if current is not None else 0
            combo.setCurrentIndex(max(0, index))
            self.modes_form.addRow(plain_words(re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', mode)), combo)
            self.mode_combos[mode] = combo
        self.modes_box.setVisible(bool(self.mode_combos))
        self._show_overrides(job)

    def _add_subjob_row(self, sub='', book=None, set_no=None) -> None:
        row = self.subjob_table.rowCount()
        self.subjob_table.insertRow(row)
        combo = _guard_wheel(QComboBox())
        combo.addItems([j for j in settings_edit.JOB_CODES if j != self._shown_job])
        if sub:
            sub = str(sub).upper()
            if combo.findText(sub) < 0:     # a hand-written entry (e.g. the main job): keep it, never rename it
                combo.addItem(sub)
            combo.setCurrentText(sub)
        book_w, set_w = _guard_wheel(QSpinBox()), _guard_wheel(QSpinBox())
        book_w.setRange(1, settings_edit.BOOK_RANGE[1])
        set_w.setRange(1, settings_edit.SET_RANGE[1])
        book_w.setValue(int(book or self.book_spin.value() or 1))
        set_w.setValue(int(set_no or 1))
        self.subjob_table.setCellWidget(row, 0, combo)
        self.subjob_table.setCellWidget(row, 1, book_w)
        self.subjob_table.setCellWidget(row, 2, set_w)

    def _remove_subjob_row(self) -> None:
        row = self.subjob_table.currentRow()
        if row < 0:
            row = self.subjob_table.rowCount() - 1
        if row >= 0:
            self.subjob_table.removeRow(row)

    # --- declared macro map table (BLU spellset_macros, SMN avatar_macros) ---
    def _macro_map_editable(self, job) -> bool:
        cfg = MACRO_MAP_UI.get(job)
        if not cfg or self._view.legacy:
            return False
        schema = self._view.job_schemas.get(job) or {}
        if cfg['path'] not in schema:
            return False
        return (job or '').lower() in self._gate and settings_edit.MACRO_MAP_GATE in self._gate

    def _macro_map_initial(self, job):
        """(plain_dict, has_opaque) from the reader's effective features for `job`."""
        cfg = MACRO_MAP_UI.get(job)
        if not cfg:
            return {}, False
        raw = _get(self._view.job_features.get(job) or {}, cfg['path'])
        if not isinstance(raw, dict):
            return {}, False
        plain, opaque = {}, False
        for k, v in raw.items():
            if settings_edit.is_plain_macro_entry(v):
                plain[str(k)] = {'book': int(v['book']), 'set': int(v['set'])}
            else:
                opaque = True
        return plain, opaque

    def _load_macro_map(self, job) -> None:
        cfg = MACRO_MAP_UI.get(job)
        schema = self._view.job_schemas.get(job) or {}
        if not cfg or self._view.legacy or cfg['path'] not in schema or (job or '').lower() not in self._gate:
            self.macro_map_box.hide()
            return
        self.macro_map_box.setTitle(cfg['title'])
        self.macro_map_box.show()
        if not self._macro_map_editable(job):
            self.macro_map_caption.hide()
            self.macro_map_table.hide()
            self.add_macro_map_btn.hide()
            self.remove_macro_map_btn.hide()
            self.macro_map_note.setText(cfg['update_note'])
            self.macro_map_note.show()
            return
        self.macro_map_caption.setText(cfg['caption'])
        self.macro_map_caption.show()
        self.macro_map_table.setHorizontalHeaderLabels([cfg['column'], 'Macro book', 'Macro set'])
        self.add_macro_map_btn.setText(cfg['add_label'])
        self.remove_macro_map_btn.setText(cfg['remove_label'])
        self.macro_map_table.show()
        self.add_macro_map_btn.show()
        self.remove_macro_map_btn.show()
        self.macro_map_table.setRowCount(0)
        plain, opaque = self._macro_map_initial(job)
        rows = self._macro_map_state.get(job)
        if rows is None:
            rows = [(name, pair['book'], pair['set']) for name, pair in sorted(plain.items())]
        for name, book, set_no in rows:
            self._add_macro_map_row(name, book, set_no)
        if opaque:
            self.macro_map_note.setText('Some entries in Settings.lua use a format this table does not edit '
                                        'and will be kept as they are.')
            self.macro_map_note.show()
        else:
            self.macro_map_note.setText('')
            self.macro_map_note.hide()

    def _add_macro_map_row(self, name='', book=1, set_no=1) -> None:
        job = self._shown_job
        cfg = MACRO_MAP_UI.get(job) or {}
        row = self.macro_map_table.rowCount()
        self.macro_map_table.insertRow(row)
        choices = cfg.get('choices') or ()
        if choices:
            name_w = _guard_wheel(QComboBox())
            name_w.setEditable(True)
            name_w.addItem('')
            name_w.addItems(choices)
            if name_w.lineEdit() is not None:
                name_w.lineEdit().setPlaceholderText(cfg.get('placeholder', ''))
            name_w.setCurrentText(str(name or ''))
        else:
            name_w = QLineEdit(str(name or ''))
            name_w.setPlaceholderText(cfg.get('placeholder', ''))
        book_w, set_w = _guard_wheel(QSpinBox()), _guard_wheel(QSpinBox())
        book_w.setRange(settings_edit.BOOK_RANGE[0], settings_edit.BOOK_RANGE[1])
        set_w.setRange(settings_edit.SET_RANGE[0], settings_edit.SET_RANGE[1])
        book_w.setValue(max(settings_edit.BOOK_RANGE[0], min(settings_edit.BOOK_RANGE[1], int(book or 1))))
        set_w.setValue(max(settings_edit.SET_RANGE[0], min(settings_edit.SET_RANGE[1], int(set_no or 1))))
        self.macro_map_table.setCellWidget(row, 0, name_w)
        self.macro_map_table.setCellWidget(row, 1, book_w)
        self.macro_map_table.setCellWidget(row, 2, set_w)

    def _remove_macro_map_row(self) -> None:
        row = self.macro_map_table.currentRow()
        if row < 0:
            row = self.macro_map_table.rowCount() - 1
        if row >= 0:
            self.macro_map_table.removeRow(row)

    def _read_macro_map_table(self) -> list:
        rows = []
        for row in range(self.macro_map_table.rowCount()):
            name_w = self.macro_map_table.cellWidget(row, 0)
            book_w = self.macro_map_table.cellWidget(row, 1)
            set_w = self.macro_map_table.cellWidget(row, 2)
            if isinstance(name_w, QComboBox):
                name = name_w.currentText().strip()
            elif isinstance(name_w, QLineEdit):
                name = name_w.text().strip()
            else:
                name = ''
            rows.append((name, book_w.value() if book_w else 1, set_w.value() if set_w else 1))
        return rows

    def _validate_macro_maps(self):
        """(job, error_message) for the first invalid macro map row, or (None, '')."""
        for job, rows in self._macro_map_state.items():
            if not self._macro_map_editable(job):
                continue
            cfg = MACRO_MAP_UI[job]
            seen = set()
            for name, book, set_no in rows:
                if not name:
                    return job, f'Enter a {cfg["column"].lower()} name for every row, or remove blank rows.'
                if len(name) > settings_edit.NAME_MAX or re.search(r'[\x00-\x1f\x7f]', name):
                    return job, f'{cfg["column"]} names must be plain text up to {settings_edit.NAME_MAX} characters.'
                key = name.casefold()
                if key in seen:
                    return job, f'{name} is listed twice.'
                seen.add(key)
                if not (settings_edit.BOOK_RANGE[0] <= book <= settings_edit.BOOK_RANGE[1]):
                    return job, f'{name}: macro book must be {settings_edit.BOOK_RANGE[0]}–{settings_edit.BOOK_RANGE[1]}.'
                if not (settings_edit.SET_RANGE[0] <= set_no <= settings_edit.SET_RANGE[1]):
                    return job, f'{name}: macro set must be {settings_edit.SET_RANGE[0]}–{settings_edit.SET_RANGE[1]}.'
        return None, ''

    def accept(self) -> None:
        self._store_job()
        bad_job, problem = self._validate_macro_maps()
        if problem:
            if bad_job and bad_job != self._shown_job:
                self.job_combo.setCurrentText(bad_job)
            self.tabs.setCurrentIndex(self.job_tab_index)
            self.macro_map_note.setText(problem)
            self.macro_map_note.show()
            return
        super().accept()

    # --- result ----------------------------------------------------------
    def edits(self) -> list:
        """SettingsEdits for every value the player changed (nothing when unchanged)."""
        self._store_job()
        out = []
        for path, (spec, widget) in self.fields.items():
            value = field_value(spec, widget)
            if changed(spec, _value_or_default(spec, _get(self._features, path)), value):
                out.append(settings_edit.SettingsEdit('feature', path, value))
        for path, widget in self.protection_fields.items():
            before = _get(self._view.protections, path)
            if isinstance(before, dict):
                before = True
            spec = (self._view.protection_schema or {}).get(path) or {}
            before = bool(spec.get('default') if before is None else before)
            if widget.isEnabled() and widget.isChecked() != before:
                out.append(settings_edit.SettingsEdit('protection', path, widget.isChecked()))
        for job in self._jobs:
            for path, value in (self._feature_state.get(job) or {}).items():
                spec = (self._view.job_schemas.get(job) or {}).get(path) or {}
                if changed(spec, _value_or_default(spec, _get(self._view.job_features.get(job) or {}, path)), value):
                    out.append(settings_edit.SettingsEdit('job_feature', path, value, job))
            if self._macro_map_editable(job) and job in self._macro_map_state:
                cfg = MACRO_MAP_UI[job]
                before_plain, _opaque = self._macro_map_initial(job)
                after_plain = {name: {'book': book, 'set': set_no}
                               for name, book, set_no in self._macro_map_state[job] if name}
                if after_plain != before_plain:
                    out.append(settings_edit.SettingsEdit('job_feature', cfg['path'], after_plain, job))
            saved = self._view.default_modes.get(job) or {}
            for mode, value in (self._mode_state.get(job) or {}).items():
                if saved.get(mode) != value:
                    out.append(settings_edit.SettingsEdit('default_mode', (mode,), value, job))
        for job in self._jobs:
            before, after = self._initial_jobs.get(job) or {}, self._job_state.get(job) or {}
            if 'lockstyle' in self._gate and (before.get('lockstyle') or None) != after.get('lockstyle'):
                out.append(settings_edit.SettingsEdit('lockstyle', job=job, value=after.get('lockstyle')))
            if 'macros' in self._gate and _copy_macros(before.get('macros')) != after.get('macros'):
                out.append(settings_edit.SettingsEdit('macros', job=job, value=after.get('macros')))
        return out


def _copy_macros(value):
    if not isinstance(value, dict) or not value.get('book') or not value.get('set'):
        return None
    out = {'book': int(value['book']), 'set': int(value['set'])}
    subs = value.get('subjobs') or {}
    if subs:
        out['subjobs'] = {s: {'book': int(v.get('book')), 'set': int(v.get('set'))} for s, v in subs.items()}
    return out


class NewSetDialog(QDialog):
    """"New set…" (contract v1.4): check free declared destinations to create empty sets.
    `choices` = [(group, path tuple, shown name, applies-when text)]."""

    def __init__(self, job, choices, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f'New empty set · {job}')
        self.resize(520, 460)
        self._choices = list(choices)
        lay = QVBoxLayout(self)
        lay.addWidget(widgets.label('Check the sets you want to create. Add gear to them on the Sets page.',
                                    'Caption', wrap=True))
        self.search = QLineEdit()
        self.search.setPlaceholderText('Filter…')
        self.select_all_btn = widgets.button('Select all', 'ghost', lambda: self._set_all_checked(True))
        self.clear_all_btn = widgets.button('Clear all', 'ghost', lambda: self._set_all_checked(False))
        lay.addWidget(self.search)
        selection_buttons = widgets.FlowLayout()
        selection_buttons.addWidget(self.select_all_btn)
        selection_buttons.addWidget(self.clear_all_btn)
        lay.addLayout(selection_buttons)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setColumnCount(1)
        groups = {}
        for index, (group, _path, name, applies) in enumerate(self._choices):
            parent_item = groups.get(group)
            if parent_item is None:
                parent_item = QTreeWidgetItem([group])
                parent_item.setFlags(parent_item.flags() & ~Qt.ItemIsSelectable)
                self.tree.addTopLevelItem(parent_item)
                groups[group] = parent_item
            item = QTreeWidgetItem([name])
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(0, Qt.Unchecked)
            item.setData(0, Qt.UserRole, index)
            if applies:
                item.setToolTip(0, applies)
            parent_item.addChild(item)
        self.tree.expandAll()
        lay.addWidget(self.tree, 1)
        self.applies = widgets.label('', 'Caption', wrap=True)
        lay.addWidget(self.applies)
        self.cancel_btn = widgets.button('Cancel', 'ghost', self.reject)
        self.create_btn = widgets.button('Review…', 'primary', self.accept)
        self.create_btn.setEnabled(False)
        actions = widgets.FlowLayout()
        actions.addWidget(self.cancel_btn)
        actions.addWidget(self.create_btn)
        lay.addLayout(actions)
        self.tree.currentItemChanged.connect(self._picked)
        self.tree.itemChanged.connect(self._sync_create_btn)
        self.search.textChanged.connect(self._filter)

    def _set_all_checked(self, checked: bool) -> None:
        state = Qt.Checked if checked else Qt.Unchecked
        self.tree.blockSignals(True)
        for i in range(self.tree.topLevelItemCount()):
            group = self.tree.topLevelItem(i)
            for j in range(group.childCount()):
                child = group.child(j)
                if not checked or not child.isHidden():
                    child.setCheckState(0, state)
        self.tree.blockSignals(False)
        self._sync_create_btn()

    def _sync_create_btn(self, *_args) -> None:
        picked = self.choices()
        self.create_btn.setEnabled(bool(picked))
        n = len(picked)
        self.create_btn.setText(f'Review {n} sets…' if n > 1 else 'Review…')

    def _picked(self, item, _previous=None) -> None:
        index = item.data(0, Qt.UserRole) if item is not None else None
        applies = self._choices[index][3] if index is not None else ''
        self.applies.setText(f'Used: {applies}' if applies else '')

    def _filter(self, text) -> None:
        needle = text.strip().casefold()
        for i in range(self.tree.topLevelItemCount()):
            group = self.tree.topLevelItem(i)
            visible = 0
            for j in range(group.childCount()):
                child = group.child(j)
                hit = not needle or needle in child.text(0).casefold() or needle in group.text(0).casefold()
                child.setHidden(not hit)
                visible += hit
            group.setHidden(not visible)

    def select_path(self, path) -> bool:
        """Check and focus the row for `path`."""
        for i in range(self.tree.topLevelItemCount()):
            group = self.tree.topLevelItem(i)
            for j in range(group.childCount()):
                child = group.child(j)
                if tuple(self._choices[child.data(0, Qt.UserRole)][1]) == tuple(path):
                    self.tree.setCurrentItem(child)
                    child.setCheckState(0, Qt.Checked)
                    return True
        return False

    def choices(self) -> list:
        """All checked destination paths, including choices hidden by the filter."""
        checked = []
        for i in range(self.tree.topLevelItemCount()):
            group = self.tree.topLevelItem(i)
            for j in range(group.childCount()):
                child = group.child(j)
                if child.checkState(0) == Qt.Checked:
                    checked.append(tuple(self._choices[child.data(0, Qt.UserRole)][1]))
        return checked

    def choice(self):
        """The first chosen destination path, or None."""
        picked = self.choices()
        return picked[0] if picked else None


class OverlayItemDialog(QDialog):
    """Pick an overlay, a slot and an owned piece. `candidates_for(destination, slot)` -> owned rows."""

    def __init__(self, job, destinations, candidates_for, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f'Use an owned item · {job}')
        self.setMinimumWidth(480)
        self._destinations = list(destinations)
        self._candidates_for = candidates_for
        self._rows = []
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.overlay_combo = QComboBox()
        for destination in self._destinations:
            text = destination.label + (' · has a set' if destination.occupied else '')
            self.overlay_combo.addItem(text)
        self.slot_combo = QComboBox()
        self.item_combo = QComboBox()
        form.addRow('Set', self.overlay_combo)
        form.addRow('Slot', self.slot_combo)
        form.addRow('Owned piece', self.item_combo)
        lay.addLayout(form)
        self.note = widgets.label('', 'Caption', wrap=True)
        lay.addWidget(self.note)
        self.cancel_btn = widgets.button('Cancel', 'ghost', self.reject)
        self.apply_btn = widgets.button('Review and apply…', 'primary', self.accept)
        lay.addLayout(widgets.hbox(None, self.cancel_btn, self.apply_btn))
        self.overlay_combo.currentIndexChanged.connect(self._overlay_changed)
        self.slot_combo.currentIndexChanged.connect(self._slot_changed)
        self._overlay_changed(0)

    def current(self):
        index = self.overlay_combo.currentIndex()
        return self._destinations[index] if 0 <= index < len(self._destinations) else None

    def _overlay_changed(self, _index) -> None:
        destination = self.current()
        self.slot_combo.blockSignals(True)
        self.slot_combo.clear()
        for slot in (destination.slots if destination else ()):
            self.slot_combo.addItem(SLOT_LABELS.get(slot, slot), slot)
        self.slot_combo.blockSignals(False)
        if destination and destination.occupied and not getattr(destination, 'sparse', True):
            text = 'Puts this piece in the set and keeps its other slots.'
        elif destination and destination.occupied:
            text = 'Replaces the set with just this one piece.'
        else:
            text = 'Creates the set with just this one piece.'
        extra = getattr(destination, 'note', '') if destination else ''
        self.note.setText(f'{text} {extra}'.strip())
        self._slot_changed(0)

    def _slot_changed(self, _index) -> None:
        destination, slot = self.current(), self.slot_combo.currentData()
        self._rows = list(self._candidates_for(destination, slot)) if destination and slot else []
        self.item_combo.clear()
        for row in self._rows:
            self.item_combo.addItem(row.get('name', ''))
        self.apply_btn.setEnabled(bool(self._rows))
        if not self._rows:
            known = getattr(destination, 'known', ()) if getattr(destination, 'strict', False) else ()
            self.note.setText(f'This needs {" or ".join(known)}, and you don\'t own one this job can wear.' if known
                              else 'You don\'t own a piece for this slot that this job can wear.')

    def choice(self):
        """(OverlayDestination, slot, owned row) or None."""
        index = self.item_combo.currentIndex()
        if not 0 <= index < len(self._rows):
            return None
        return self.current(), self.slot_combo.currentData(), self._rows[index]


CUSTOM_MODE_LIMIT = 8
_CUSTOM_MODE_RE = re.compile(r'^[A-Za-z][A-Za-z0-9]{0,15}$')
_CUSTOM_MODE_EXAMPLES = {
    'Engaged': 'StoreTP2',
    'Idle': 'Odyssey',
    'WS': 'HighBuff2',
    'Casting': 'QuickCast',
}


def validate_custom_mode_name(
    name: str,
    *,
    job: str,
    family: str,
    family_label: str,
    base_short: str,
    existing_values,
    active_custom,
    removed_custom,
) -> tuple[str, str]:
    """Live validation for AddCustomModeDialog. Returns ('empty' | 'error' | 'ok', message)."""
    active = list(active_custom or ())
    if len(active) >= CUSTOM_MODE_LIMIT:
        return 'error', 'This family already has 8 custom modes.'
    if not name:
        return 'empty', ''
    if not _CUSTOM_MODE_RE.fullmatch(name):
        return 'error', 'Use 1–16 letters or digits and start with a letter.'
    folded = name.casefold()
    for value in removed_custom or ():
        if str(value).casefold() == folded:
            return 'error', f'"{name}" was removed ({value}). Use Restore to put it back in the cycle.'
    for value in existing_values or ():
        if str(value).casefold() == folded:
            return 'error', (
                f'Name already in use: "{name}" clashes with existing {family_label} mode '
                f'{value} (checked without case). Choose a different name.'
            )
    return 'ok', (
        f'Ready: Adds {name} to jobs.{job}.custom_modes.{family} and opens empty slot '
        f'{base_short}.{name}. Falls back to {base_short} until you add gear.'
    )


class AddCustomModeDialog(QDialog):
    """Name a new custom mode for an existing family with live validation (no Lua writes here)."""

    def __init__(
        self,
        character: str,
        job: str,
        family: str,
        family_label: str,
        base_short: str,
        existing_values,
        active_custom,
        removed_custom,
        parent=None,
    ):
        super().__init__(parent)
        self._job = job
        self._family = family
        self._family_label = family_label
        self._base_short = base_short
        self._existing = list(existing_values or ())
        self._active = list(active_custom or ())
        self._removed = list(removed_custom or ())

        self.setWindowTitle(f'Add {family_label} mode — {job}')
        self.setMinimumWidth(460)
        self.setObjectName('AddCustomModeDialog')
        theme.set_style(self,
            f'QDialog#AddCustomModeDialog {{ background: @SURFACE@; border: 1px solid @BORDER@; }}'
        )

        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        intro = widgets.label(
            f'Adds a new value to {character} · {job}\'s {family_label} cycle in Settings.lua '
            f'and creates an empty {base_short}.<Name> slot here.',
            wrap=True,
        )
        theme.set_style(intro, f'color: @MUTED@;')
        lay.addWidget(intro)

        lay.addWidget(widgets.label('Mode name'))
        self.name_edit = QLineEdit()
        self.name_edit.setAccessibleName('Mode name')
        self.name_edit.setMaxLength(32)
        self.name_edit.setPlaceholderText(f'e.g. {_CUSTOM_MODE_EXAMPLES.get(family, "StoreTP2")}')
        lay.addWidget(self.name_edit)

        self.feedback = widgets.label('', wrap=True)
        self.feedback.setObjectName('CustomModeFeedback')
        self.feedback.hide()
        lay.addWidget(self.feedback)

        self.rules_label = widgets.label(
            f'Rules: letters and digits only, 1–16 characters, must start with a letter · '
            f'{len(self._active)} / {CUSTOM_MODE_LIMIT} custom {family_label} modes used. '
            'Backup of Settings.lua kept in .backups/.',
            'Caption',
            wrap=True,
        )
        lay.addWidget(self.rules_label)

        self.cancel_btn = widgets.button('Cancel', 'ghost', self.reject)
        self.add_btn = widgets.button('Add mode', 'primary', self.accept)
        self.add_btn.setDefault(True)
        self.add_btn.setEnabled(False)
        lay.addLayout(widgets.hbox(None, self.cancel_btn, self.add_btn))

        self.name_edit.textChanged.connect(self._validate)
        self._validate(self.name_edit.text())
        self.name_edit.setFocus()

    def _validate(self, text: str) -> None:
        state, message = validate_custom_mode_name(
            text,
            job=self._job,
            family=self._family,
            family_label=self._family_label,
            base_short=self._base_short,
            existing_values=self._existing,
            active_custom=self._active,
            removed_custom=self._removed,
        )
        self._state = state
        self.add_btn.setEnabled(state == 'ok')
        if state == 'error':
            theme.set_style(self.name_edit, f'QLineEdit {{ border: 1px solid @DANGER@; }}')
            theme.set_style(self.feedback,
                f'QLabel#CustomModeFeedback {{ color: @DANGER@; background: @DANGER:0.10@; '
                f'border: 1px solid @DANGER:0.35@; border-radius: 6px; padding: 8px 10px; }}'
            )
            self.feedback.setText(message)
            self.feedback.show()
        elif state == 'ok':
            theme.set_style(self.name_edit, f'QLineEdit {{ border: 1px solid @ACCENT@; }}')
            theme.set_style(self.feedback,
                f'QLabel#CustomModeFeedback {{ color: @SUCCESS@; background: @SUCCESS:0.10@; '
                f'border: 1px solid @SUCCESS:0.35@; border-radius: 6px; padding: 8px 10px; }}'
            )
            self.feedback.setText(message)
            self.feedback.show()
        else:
            self.name_edit.setStyleSheet('')
            self.feedback.clear()
            self.feedback.hide()

    def mode_name(self) -> str:
        return self.name_edit.text() if getattr(self, '_state', '') == 'ok' else ''
