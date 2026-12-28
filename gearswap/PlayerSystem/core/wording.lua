-- Plain-English names for the chat lines players read (owner, 2026-12-06: say what changed in words a player
-- understands, not the names used inside the set files).
local M={}
M.emergency_hp_ws='Low HP: using %s.'

local family_names={
    Idle='Idle gear', Engaged='Melee gear', Casting='Casting gear', WS='Weapon skill gear',
    CP='Capacity Point gear', TH='Treasure Hunter', DWTier='Dual Wield level', Burst='Magic Burst gear',
    SIRD='Spell interruption gear', EnspellMode='Enspell gear', SleepMode='Sleep spell gear',
    Enfeebling='Enfeebling gear', DeathMode='Death gear', Learning='Blue magic learning gear',
    AM3='Aftermath gear', BattleMode='Song casting', SongDWDuration='Song duration while dual wielding',
    LullabyMode='Lullaby instrument', Song='Song gear', Unleash='Unleash', ReadyGear='Ready move gear',
    CorrelationMode='Pet correlation', RewardMode='Reward gear', JugMode='Jug pet', PetMode='Pet gear',
    Wield='Wield style', RollMode='Phantom Roll weapons', MainQD='Main Quick Draw element',
    AltQD='Second Quick Draw element', Ranged='Ranged attack gear', QD='Quick Draw gear',
    Luzaf="Luzaf's Ring", Flurry='Flurry level', AltStep='Second step', MainStep='Main step',
    Enmity='Enmity gear', DrainSwapWeapon='Drain and Aspir weapon swap', Weapon='Weapon style',
    Luopan='Luopan gear', SpecialDefense='Special defense', Elemental='Elemental ninjutsu', Proc='Proc mode',
    Futae='Futae', ExtraDefense='Extra defense', CureCheat='Cure cheat', Shield='Shield',
    MasterStyle='Master melee gear', PetEnmityGear='Pet enmity gear', PetWSGear='Pet weapon skill gear',
    RunDefense='Rune Fencer defense', ImmanenceMode='Immanence gear', HelixMode='Helix gear',
    Regen='Regen gear', Favor="Avatar's Favor gear", Conduit='Conduit', EngagedPerpetuation='Perpetuation gear while fighting',
    Pact='Blood Pact gear', CursnaMode='Cursna gear', CureMode='Cure gear', RegenMode='Regen gear',
    Ambush='Ambush gear', RollGear='Phantom Roll gear',
}

local value_names={
    MagicAccuracy='Magic Accuracy', SIRD='less spell interruption', PDL='Physical Damage Limit',
    DW0='no Dual Wield', DW15='Dual Wield 15', DW30='Dual Wield 30', DW35='Dual Wield 35', DWCap='Dual Wield capped',
    Manual='manual', Auto='automatic', TPGun='TP gun', StoreTP='Store TP', PreserveTP='keep TP (no weapon swaps)',
    AllowSwap='allow weapon swaps', Adaptive='adaptive', PreserveMaster='keep master gear on',
    PetDT='pet takes less damage', PetSurvival='pet survival', ZeroDamage='zero damage',
    DualZeroDamage='zero damage, dual wield', ImpactDebuff='Impact debuff', MPSaver='save MP',
    AllOut='all out', HoldHP='hold luopan HP', CaitSith='Cait Sith', Flurry0='no Flurry', Flurry1='Flurry I',
    Flurry2='Flurry II', SubtleBlow='Subtle Blow', SubtleDD='Subtle Blow (damage)', SubtleTank='Subtle Blow (tank)',
    IdleOnly='only while idle', MPKnockback='MP and knockback', LowHaste='low Haste', LowDamage='low damage',
    DeathResist='Death resistance', MagicEvasion='Magic Evasion', MagicBurst='Magic Burst', Unset='keep what you hold',
    CappedHaste='capped Haste', DualWield='Dual Wield', AttackCapped='attack capped', HighAccuracy='high accuracy',
    HasteCap='capped Haste', ManaWall='Mana Wall', PetTank='pet tank', Single='single target', Lock='locked',
    HighBuff='high buffs',
}

-- "AccuracyLite" -> "Accuracy Lite", "Haste15" -> "Haste 15"
local function split_words(text)
    text=tostring(text)
    text=text:gsub('(%l)(%u)','%1 %2'):gsub('(%a)(%d)','%1 %2')
    return text
end

local setting_names={
    quick_magic='Quick Magic precast on utility spells',
    self_phalanx_upgrade='Turn self-cast Phalanx II into Phalanx',
    enfeeble_timers='Enfeebling countdown bars (Timers addon)',
    unpack='Unpack ammo pouches, quivers, and toolbags (ps unpack)',
    mana_wall_hold='Hold Mana Wall gear across weapon skills and abilities',
    seidr_mpp='Low-MP Seidr body threshold (%)',
    paralyna_no_swap='Skip gear swaps when casting Paralyna while paralyzed',
    devotion_min_hpp='Minimum HP% to allow Devotion (0 = off)',
    replace_stoneskin='Cancel leftover Stoneskin during Diamondhide or Magic Barrier',
    crowd_control_timers='Crowd-control countdown bars (Timers addon)',
    spellset_macros='Macro book and set per Blue Magic spellset',
    auto_pianissimo='Auto-use Pianissimo when casting a buff song on a party member',
    song_timers='Song duration countdown bars (Timers addon)',
    blaze_hold='Hold Blaze of Glory hands until the Luopan appears',
    entrust_self_guard='Block self-targeted Entrust Indicolure casts',
    active_luopan_notice='Warn when a Luopan is already active or out of range',
    pet_max_distance='Luopan out-of-range warning distance (yalms)',
    lag_retry='Re-apply Blood Pact midcast gear once after 0.5s while pending',
    avatar_macros='Macro book and set per summoned avatar',
    siphon_command='Allow manual Elemental Siphon command (ps siphon)',
    stance_cancel='Cancel Berserk when using Defender and vice versa',
    spirit_bond_cancel='Cancel active Spirit Bond on second press',
    latch_seconds='Seconds to hold Max HP gear after a Cure-cheat self-Cure (0 = off)',
    rampart_sird_merits='Skip SIRD gear while Rampart is active (requires full Iron Will merits)',
    rayke_gambit_timers='Rayke and Gambit countdown bars (Timers addon)',
    drain_aspir_downgrade='Cast a lower Drain or Aspir tier when the requested tier is on cooldown',
    meikyo_hold='Hold Meikyo Shisui feet while Meikyo Shisui is active',
    meikyo_cancel_low_tp='Cancel Meikyo Shisui after a weapon skill when TP drops below 1000',
    dismiss_guard='Block Dismiss when your wyvern is below 100% HP',
    boost_grace='Seconds to hold Boost gear after pressing Boost (0 = off)',
    boost_warcry_guard='Warn when Boost and Warcry conflict',
    duban_fallback_hp='Low-HP Duban fallback shield threshold (% max HP, 0 = off)',
    impetus_hits='Impetus hits required before swapping WS body (normal)',
    impetus_accuracy_hits='Impetus hits required before swapping WS body (Accuracy WS)',
    sata_feint='Include Feint in Treasure Hunter SATA mode',
    ni_cancel='Cancel 1-2 remaining shadows when casting Utsusemi: Ni',
    waltz_full_hp_guard='Block Curing Waltz when target is already at 100% HP',
    closed_position='Wear Closed Position gear while engaged',
    true_shot='Equip True Shot gear inside sweet-spot ranged distance',
    true_shot_min='True Shot minimum distance override in yalms (0 = weapon default)',
    true_shot_max='True Shot maximum distance override in yalms (0 = weapon default)',
    shadowbind_timer='Shadowbind 42-second countdown bar (Timers addon)',
    light_shot_timer='Light Shot 60-second sleep countdown bar (Timers addon)',
    jug_item_id='Jug broth item ID for Call Beast and Bestial Loyalty (0 = off)',
    jug_prefer_hq='Prefer HQ jug broth on Bestial Loyalty when carried',
    single_fallback_shield='Equip fallback shield when not dual wielding',
    loyalty_call_beast_fallback='Use Call Beast when Bestial Loyalty is on cooldown',
    pet_ws_tp='Automaton TP threshold for proactive Pet WS gear (0 = off)',
    strobe_seconds='Seconds after Provoke before equipping Pet Enmity gear (Strobe)',
    flashbulb_seconds='Seconds after Flashbulb before equipping Pet Enmity gear',
    oil_item_id='Automaton Oil item ID to equip on Repair and Maintenance (0 = off)',
    maneuver_command='Allow manual Maneuver refresh command (ps maneuver)',
}

function M.setting(key)
    return setting_names[key] or split_words(tostring(key or ''):gsub('_',' '))
end

function M.family(family)
    return family_names[family] or split_words(family)
end

function M.value(value)
    if value==nil then return 'none' end
    return value_names[value] or split_words(value)
end

-- One line for a mode change: "Melee gear: Accuracy." / "Magic Burst gear turned on."
-- The part of a status line to catch at a glance goes out in green, the rest in the line's own colour.
M.POP,M.PLAIN='\30\2','\30\1'
function M.pop(text) return M.POP..tostring(text)..M.PLAIN end

function M.mode_change(family,value)
    if value=='On' then return M.family(family)..' turned '..M.pop('on')..'.' end
    if value=='Off' then return M.family(family)..' turned '..M.pop('off')..'.' end
    return M.family(family)..': '..M.pop(M.value(value))..'.'
end

-- {'idle','Defensive'} or 'idle Defensive' -> "idle defensive set"
function M.defense(path)
    if type(path)=='table' then path=table.concat(path,' ') end
    if not path then return 'defensive set' end
    return (path:gsub('Defensive','defensive')..' set')
end

local slot_words={main='main hand',sub='off-hand',range='ranged',ammo='ammo'}
function M.weapon_items(definition)
    if not definition then return nil end
    local names={}
    for _,slot in ipairs({'main','sub','range'}) do
        local provenance=definition.provenance and definition.provenance[slot]
        local item=definition.equipment and definition.equipment[slot]
        local name=type(item)=='table' and item.name or item
        if provenance and not provenance.omitted then
            if provenance.empty then names[#names+1]='empty '..slot_words[slot]
            elseif type(name)=='string' then names[#names+1]=name end
        end
    end
    if #names==0 then return nil end
    return table.concat(names,' + ')
end

local key_names={['`']='`',['-']='-',['=']='=',escape='Esc',enter='Enter',tab='Tab',space='Space',
    backspace='Backspace',delete='Delete',insert='Insert',home='Home',['end']='End',pageup='Page Up',
    pagedown='Page Down',up='Up',down='Down',left='Left',right='Right'}
-- Windower chord "@%c" -> "Win+C"; "^!f12" -> "Ctrl+Alt+F12"
function M.chord(chord)
    chord=tostring(chord or '')
    local parts={}
    local mods={['^']='Ctrl',['!']='Alt',['@']='Win',['#']='Apps',['~']='Shift'}
    local i=1
    while i<=#chord do
        local c=chord:sub(i,i)
        if mods[c] then parts[#parts+1]=mods[c]
        elseif c~='%' and c~='$' then break end
        i=i+1
    end
    local key=chord:sub(i)
    if key=='' then key=chord end
    local name=key_names[key:lower()] or (#key==1 and key:upper()) or key:upper()
    parts[#parts+1]=name
    return table.concat(parts,'+')
end

local toggle_words={kiting='turn movement-speed gear on or off', cp='turn Capacity Point gear on or off',
    reactions='turn reactions on or off', controls='turn G13 Controls on or off'}
-- What a hotkey does, in words: {command='ps.cycle', args={'idle'}} -> "next Idle gear"
function M.action(action)
    if type(action)~='table' then return 'this action' end
    local command=action.command or ''
    local args=action.args or {}
    local first=args[1] and tostring(args[1]) or ''
    if command=='ps.cycle' then
        if first:lower()=='weapon' then return 'next Weapon Set' end
        local family=({idle='Idle',engaged='Engaged',casting='Casting',ws='WS'})[first:lower()] or first
        return 'next '..M.family(family)
    elseif command=='ps.mode' then return M.family(first)..': '..M.value(args[2])
    elseif command=='ps.weapon' then return 'Weapon Set '..first
    elseif command=='ps.lock' then
        if first:lower()=='weapon' then return 'lock or unlock your weapons' end
        if first:lower()=='defense' then return 'lock or unlock your defensive set' end
        return toggle_words[first:lower()] or ('lock '..first)
    elseif command=='ps.toggle' then return toggle_words[first:lower()] or ('turn '..first..' on or off')
    elseif command=='ps.ring' then return 'use '..first
    elseif command=='ps.unpack' then return 'unpack '..first
    elseif command=='ps.siphon' then return 'summon spirit and use Elemental Siphon'
    elseif command=='ps.maneuver' then return 'refresh shortest active Maneuver'
    elseif command=='run.rune.cycle' then return 'select next rune element'
    elseif command=='ps.overlay' then return 'show or hide the G13 overlay'
    elseif command=='ps.panel' then return 'change the Job Status Panel'
    elseif command=='item' then return 'use '..first
    elseif command=='ma' then return 'cast '..first
    elseif command=='ja' or command=='pet' then return 'use '..first
    elseif command=='ws' then return 'weapon skill '..first
    elseif command=='ps.scholar' then return 'Scholar shortcut '..first
    end
    return command:gsub('^ps%.','')..(first~='' and (' '..first) or '')
end

return M
