-- Wave 1 RUN routes: runes, enmity/SIRD/Embolden, Tank/Damage/Accuracy, Dimidiation/Resolution.
local M={id=22,am3_weapon='Epeolatry'}
local selected_rune
local active_timers={}

local rune_order={'Ignis','Gelus','Flabra','Tellus','Sulpor','Unda','Lux','Tenebrae'}
local runes={
    ignis='Ignis',gelus='Gelus',flabra='Flabra',tellus='Tellus',
    sulpor='Sulpor',unda='Unda',lux='Lux',tenebrae='Tenebrae',
}
-- Element resisted, key ailments (BG-Wiki Rune Enchantment / Bar-element / Status Effects), and Windower chat colour.
local rune_info={
    Ignis={resists='Ice',ailments='Paralyze, Bind, Frost',colour=167},
    Gelus={resists='Wind',ailments='Silence, Gravity, Choke',colour=207},
    Flabra={resists='Earth',ailments='Slow, Petrify, Rasp',colour=158},
    Tellus={resists='Thunder',ailments='Stun, Shock',colour=204},
    Sulpor={resists='Water',ailments='Poison, Drown',colour=211},
    Unda={resists='Fire',ailments='Amnesia, Addle, Plague, Burn',colour=219},
    Lux={resists='Dark',ailments='Sleep, Blind, Curse, Doom, Bio',colour=1},
    Tenebrae={resists='Light',ailments='Charm, Lullaby, Repose, Dia',colour=160},
}
local function rune_line(name)
    local info=rune_info[name]
    if not info then return 'Selected rune: '..tostring(name)..'.',207 end
    return ('Selected rune: %s (resists %s: %s).'):format(name,info.resists,info.ailments),info.colour
end
local pulse_ailments={
    3,4,5,6,7,8,9,15,20,31,
    'poison','paralysis','blindness','silence','petrification','disease','curse','doom','plague',
    'Poison','Paralysis','Blindness','Silence','Petrification','Disease','Curse','Doom','Plague',
}
local enmity_jas={
    ['Provoke']=true,['Swordplay']=true,['Battuta']=true,['Liement']=true,
    ['Odyllic Subterfuge']=true,['Elemental Sforzo']=true,['Last Resort']=true,
    ['Warcry']=true,['Souleater']=true,['Weapon Bash']=true,['Animated Flourish']=true,
}
local special_jas={
    ['Vallation']=true,['Valiance']=true,['Gambit']=true,['Rayke']=true,
    ['Vivacious Pulse']=true,['Pflug']=true,['One for All']=true,['Lunge']=true,['Swipe']=true,
}
local enmity_spells={
    ['Flash']=true,['Foil']=true,['Stun']=true,['Jettatura']=true,
    ['Blank Gaze']=true,['Geist Wall']=true,['Sheep Song']=true,['Soporific']=true,
}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    commands={
        ['ps.help']={},['ps.status']={},['ps.mode']={},['ps.cycle']={},
        ['ps.weapon']={},['ps.lock']={},['ps.toggle']={},
        ['run.rune.use']={args={type='string',required=true}},
        ['run.rune.select']={args={type='string',required=true}},
        ['run.rune.apply']={},
        ['run.rune.cycle']={},
    },
    mode_order={
        Idle={'Normal','Defensive','Recovery','Refresh','Regen'},
        RunDefense={'Normal','DeathResist','MagicEvasion'},
        Engaged={'Tank','Damage','Accuracy','Defensive'},
        AM3={'Default','AccuracyLite','AccuracyMid','AccuracyFull','CappedHaste'},
        Casting={'Normal','SIRD'},
    },
    mode_defaults={Engaged='Tank',Casting='Normal'},
    help='Use gs c ps status, mode, cycle, weapon, lock, toggle reactions, or rune <use|select|cycle|apply> <element>.',
    destinations={
        {path={'precast','FC','HP'},family='action',sparse=true},
        {path={'precast','FC','Inspiration'},family='action',sparse=true},
        {path={'precast','FC','Enhancing'},family='action',sparse=true},
        {path={'precast','FC','Utsusemi'},family='action',sparse=true},
        {path={'midcast','Phalanx','SIRD'},family='action',sparse=true},
        {path={'midcast','Enhancing','Embolden'},family='action',sparse=true},
        {path={'midcast','FastRecast'},family='action',sparse=true},
        {path={'midcast','Stoneskin'},family='action',sparse=true},
        {path={'midcast','Utsusemi'},family='action',sparse=true},
        {path={'engaged','Battuta'},family='status',sparse=true},
        {path={'engaged','Aftermath','Epeolatry','AM3'},family='status',sparse=true},
        {path={'engaged','Aftermath','Epeolatry','AM3','Accuracy'},family='status',sparse=true},
        {path={'engaged','Aftermath','Epeolatry','AM3','AccuracyLite'},family='status',sparse=true},
        {path={'engaged','Aftermath','Epeolatry','AM3','AccuracyMid'},family='status',sparse=true},
        {path={'engaged','Aftermath','Epeolatry','AM3','AccuracyFull'},family='status',sparse=true},
        {path={'engaged','Aftermath','Epeolatry','AM3','CappedHaste'},family='status',sparse=true},
        {path={'utility','Embolden'},family='utility',sparse=true},
        {path={'utility','Encumbrance'},family='utility',sparse=true},
        {path={'utility','DeathResist'},family='utility',sparse=true},
        {path={'utility','MagicEvasion'},family='utility',sparse=true},
        {path={'precast','JA','Lunge','Tenebrae'},family='action',sparse=true},
        {path={'precast','JA','Swipe','Tenebrae'},family='action',sparse=true},
        {path={'precast','JA','Vivacious Pulse','Status'},family='action',sparse=true},
        {path={'idle','Refresh'},family='status',sparse=true},
        {path={'idle','Regen'},family='status',sparse=true},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'engaged'},family='status'},
        {path={'engaged','Tank'},family='status',variant='Tank'},
        {path={'engaged','Damage'},family='status',variant='Damage'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'precast','FC'},family='action'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Dimidiation'},family='ws'},
        {path={'precast','WS','Dimidiation','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Resolution'},family='ws'},
        {path={'precast','WS','Resolution','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Savage Blade'},family='ws'},
        {path={'precast','WS','Shockwave'},family='ws'},
        {path={'precast','JA','Enmity'},family='action'},
        {path={'precast','JA','Vallation'},family='action'},
        {path={'precast','JA','Valiance'},family='action'},
        {path={'precast','JA','Gambit'},family='action'},
        {path={'precast','JA','Rayke'},family='action'},
        {path={'precast','JA','Vivacious Pulse'},family='action'},
        {path={'precast','JA','Pflug'},family='action'},
        {path={'precast','JA','One for All'},family='action'},
        {path={'precast','JA','Lunge'},family='action'},
        {path={'midcast','Enmity'},family='action'},
        {path={'midcast','SIRD'},family='action'},
        {path={'midcast','Enhancing'},family='action'},
        {path={'midcast','Enhancing','Skill'},family='action'},
        {path={'midcast','Phalanx'},family='action'},
        {path={'midcast','Refresh'},family='action'},
        {path={'midcast','Regen'},family='action'},
        {path={'midcast','Cure'},family='action'},
        {path={'buff','Embolden'},family='action'},
        {path={'utility','Doom'},family='utility'},
    },
}

function M.reset()
    selected_rune=nil
    active_timers={}
end

local function has_pulse_ailment(buffs)
    if not buffs then return false end
    for _,key in ipairs(pulse_ailments) do
        if buffs[key] then return true end
    end
    return false
end

local function item_name(slot_value)
    if type(slot_value)=='table' then return tostring(slot_value.name or '') end
    return type(slot_value)=='string' and slot_value or ''
end

local function gambit_bonus(hands)
    local lower=hands:lower()
    if not lower:find('runeist',1,true) or not lower:find('miton',1,true) then return 0 end
    if lower:find('+3',1,true) or lower:find('+4',1,true) then return 16 end
    if lower:find('+2',1,true) then return 14 end
    if lower:find('+1',1,true) then return 12 end
    return 10
end

local function rayke_bonus(feet)
    local lower=feet:lower()
    if lower:find('futhark boots',1,true) then return 5 end
    return 0
end

function M.aftercast(spell,ctx,env)
    if not (ctx and ctx.settings and ctx.settings.features and ctx.settings.features.run
        and ctx.settings.features.run.rayke_gambit_timers) then return end
    if not spell or spell.interrupted then return end
    local name=spell.english
    if name~='Rayke' and name~='Gambit' then return end
    local eq=ctx.equipment or {}
    local duration=name=='Rayke' and (30+rayke_bonus(item_name(eq.feet)))
        or (60+gambit_bonus(item_name(eq.hands)))
    local target=spell.target
    local target_name=tostring((target and target.name) or 'Target'):gsub('"','')
    local label=('%s [%s]'):format(name,target_name)
    local send=env and env.windower and env.windower.send_command
    if send then
        pcall(send,('timers c "%s" %d down'):format(label,duration))
        if target and target.id then
            active_timers[target.id]=active_timers[target.id] or {}
            active_timers[target.id][label]=send
        end
    end
end

M.events={
    ['action message']=function(_,_,target,_,_,message)
        if message~=6 and message~=20 then return end
        local timers=target and active_timers[target]
        if not timers then return end
        active_timers[target]=nil
        for label,send in pairs(timers) do
            pcall(send,('timers d "%s"'):format(label))
        end
    end,
}

function M.status_summary()
    return 'Rune: '..(selected_rune or 'none')
end

function M.command(verb,arguments,env,notify,_,inform)
    if verb~='rune' then return false end
    inform=inform or function(message) notify(message,207) end
    local sub,element=arguments:match('^(%S+)%s*(.-)%s*$')
    sub=sub and sub:lower()
    if sub=='select' then
        local normalized=element and runes[element:lower()]
        if not normalized then
            notify('Unknown rune "'..tostring(element)..'". Choose Ignis, Gelus, Flabra, Tellus, Sulpor, Unda, Lux, or Tenebrae.')
            return true
        end
        selected_rune=normalized
        local text,colour=rune_line(selected_rune)
        notify(text,colour)
        return true
    elseif sub=='use' then
        local normalized=element and runes[element:lower()]
        if not normalized then
            notify('Unknown rune "'..tostring(element)..'". Choose Ignis, Gelus, Flabra, Tellus, Sulpor, Unda, Lux, or Tenebrae.')
            return true
        end
        env.windower.send_command('input /ja "'..normalized..'" <me>')
        return true
    elseif sub=='cycle' then
        local next_index=1
        if selected_rune then
            for i,name in ipairs(rune_order) do
                if name==selected_rune then next_index=(i%#rune_order)+1; break end
            end
        end
        selected_rune=rune_order[next_index]
        local text,colour=rune_line(selected_rune)
        notify(text,colour)
        return true
    elseif sub=='apply' then
        if not selected_rune then
            notify('No rune selected. Use gs c ps rune select <element> first.')
            return true
        end
        env.windower.send_command('input /ja "'..selected_rune..'" <me>')
        return true
    end
    notify('Use gs c ps rune <use|select|cycle|apply> <element>.')
    return true
end

local function use_sird(context,name)
    if not (context and context.modes and context.modes.Casting=='SIRD') then return end
    for _,ignored in ipairs(context.settings and context.settings.features.run.ignore_sird or {}) do
        if name==ignored or name:sub(1,#ignored+1)==ignored..' ' then return end
    end
    return true
end

local function append_sird(paths,context,name)
    if use_sird(context,name) then
        paths[#paths+1]={'midcast','SIRD'}
    elseif context and context.modes and context.modes.Casting=='SIRD' then
        return paths,false
    end
    return paths,'Casting'
end

function M.action_paths(phase,spell,day_element,weather_element,context)
    if not spell then return end
    if spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill' then
        if phase=='precast' then
            local has_set=context and context.has_set
            local name=spell.english
            if name and (not has_set or has_set({'precast','WS',name})) then
                return {{'precast','WS',name}},'WS'
            end
            return {{'precast','WS'}},'WS'
        end
        return
    end
    if spell.action_type=='Ability' or spell.prefix=='/jobability' then
        if phase~='precast' then return end
        local name=spell.english or ''
        local has_set=context and context.has_set
        if special_jas[name] then
            local key=(name=='Swipe' and (not has_set or not has_set({'precast','JA','Swipe'}))) and 'Lunge' or name
            if not has_set or has_set({'precast','JA',key}) then
                return {{'precast','JA',key}}
            end
            return {{'precast','JA','Enmity'}}
        end
        if enmity_jas[name] then
            return {{'precast','JA','Enmity'}}
        end
        return
    end
    if spell.action_type~='Magic' then return end
    if phase=='precast' then return {{'precast','FC'}} end

    local name=spell.english or ''
    local skill=spell.skill
    local buffs=context and context.buffs
    local has_set=context and context.has_set

    if enmity_spells[name] then
        return append_sird({{'midcast','Enmity'}},context,name)
    end
    if name:match('^Cure') or name=='Wild Carrot' or name=='Healing Breeze' or name=='Pollen' then
        return append_sird({{'midcast','Cure'}},context,name)
    end
    if skill=='Enhancing Magic' or name=='Phalanx' or name=='Temper' or name:match('^Refresh') or name:match('^Regen') then
        local base={'midcast','Enhancing'}
        if name=='Phalanx' and (not has_set or has_set({'midcast','Phalanx'})) then
            base={'midcast','Phalanx'}
        elseif name=='Temper' and (not has_set or has_set({'midcast','Enhancing','Skill'})) then
            base={'midcast','Enhancing','Skill'}
        elseif name:match('^Refresh') and (not has_set or has_set({'midcast','Refresh'})) then
            base={'midcast','Refresh'}
        elseif name:match('^Regen') and (not has_set or has_set({'midcast','Regen'})) then
            base={'midcast','Regen'}
        end
        local paths,mode=append_sird({base},context,name)
        if buffs and (buffs[534] or buffs['embolden'] or buffs['Embolden']) then
            paths[#paths+1]={'buff','Embolden'}
        end
        return paths,mode
    end
end

function M.status_paths(status)
    if status==0 or status=='Idle' then return {{'idle'}} end
    if status==1 or status=='Engaged' then return {{'engaged'}} end
end

function M.action_overlays(phase,spell,ctx,add)
    local name,skill,buffs=spell.english or '',spell.skill,ctx.buffs
    if spell.action_type=='Magic' then
        if phase=='precast' then
            add('precast','FC','HP')
            if skill=='Enhancing Magic' then add('precast','FC','Enhancing') end
            if (buffs[531] or buffs[535]) then add('precast','FC','Inspiration') end
            if name:match('^Utsusemi') then add('precast','FC','Utsusemi') end
        elseif phase=='midcast' then
            if name=='Stoneskin' then add('midcast','Stoneskin') end
            if name:match('^Utsusemi') then add('midcast','Utsusemi') end
            if name=='Phalanx' and use_sird(ctx,name) then add('midcast','Phalanx','SIRD') end
            if skill=='Enhancing Magic' and (buffs[534] or buffs.embolden) then
                add('midcast','Enhancing','Embolden')
            end
        end
    elseif phase=='precast' and (name=='Lunge' or name=='Swipe') and (buffs[530] or buffs.tenebrae) then
        add('precast','JA',name,'Tenebrae')
    elseif phase=='precast' and name=='Vivacious Pulse' and has_pulse_ailment(buffs) then
        add('precast','JA',name,'Status')
    end
end

function M.status_overlays(phase,ctx,add)
    local buffs=ctx.buffs
    if phase=='engaged' and (buffs[570] or buffs.battuta) then add('engaged','Battuta') end
    if buffs.encumbrance then add('utility','Encumbrance') end
    if ctx.modes.RunDefense~='Normal' and ctx.modes.RunDefense then add('utility',ctx.modes.RunDefense) end
    if ctx.settings.features.run.embolden_hold and (buffs[534] or buffs.embolden) then add('utility','Embolden') end
end

return M
