-- Wave 1 RUN routes: runes, enmity/SIRD/Embolden, Tank/Damage/Accuracy, Dimidiation/Resolution.
local M={id=22}
local selected_rune

local runes={
    ignis='Ignis',gelus='Gelus',flabra='Flabra',tellus='Tellus',
    sulpor='Sulpor',unda='Unda',lux='Lux',tenebrae='Tenebrae',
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
    },
    mode_order={
        Engaged={'Tank','Damage','Accuracy'},
        Casting={'Normal','SIRD'},
    },
    mode_defaults={Engaged='Tank',Casting='Normal'},
    help='Use gs c ps status, mode, cycle, weapon, lock, toggle reactions, or rune <use|select|apply> <element>.',
    destinations={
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
end

function M.status_summary()
    return 'Rune: '..(selected_rune or 'none')
end

function M.command(verb,arguments,env,notify)
    if verb~='rune' then return false end
    local sub,element=arguments:match('^(%S+)%s*(.-)%s*$')
    sub=sub and sub:lower()
    if sub=='select' then
        local normalized=element and runes[element:lower()]
        if not normalized then
            notify('Unknown rune "'..tostring(element)..'". Choose Ignis, Gelus, Flabra, Tellus, Sulpor, Unda, Lux, or Tenebrae.')
            return true
        end
        selected_rune=normalized
        notify('Selected rune: '..selected_rune..'.')
        return true
    elseif sub=='use' then
        local normalized=element and runes[element:lower()]
        if not normalized then
            notify('Unknown rune "'..tostring(element)..'". Choose Ignis, Gelus, Flabra, Tellus, Sulpor, Unda, Lux, or Tenebrae.')
            return true
        end
        env.windower.send_command('input /ja "'..normalized..'" <me>')
        return true
    elseif sub=='apply' then
        if not selected_rune then
            notify('No rune selected. Use gs c ps rune select <element> first.')
            return true
        end
        env.windower.send_command('input /ja "'..selected_rune..'" <me>')
        return true
    end
    notify('Use gs c ps rune <use|select|apply> <element>.')
    return true
end

local function append_sird(paths,context)
    if context and context.modes and context.modes.Casting=='SIRD' then
        paths[#paths+1]={'midcast','SIRD'}
    end
    return paths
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
        return append_sird({{'midcast','Enmity'}},context),'Casting'
    end
    if name:match('^Cure') or name=='Wild Carrot' or name=='Healing Breeze' or name=='Pollen' then
        return append_sird({{'midcast','Cure'}},context),'Casting'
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
        local paths=append_sird({base},context)
        if buffs and (buffs[534] or buffs['embolden'] or buffs['Embolden']) then
            paths[#paths+1]={'buff','Embolden'}
        end
        return paths,'Casting'
    end
end

function M.status_paths(status)
    if status==0 or status=='Idle' then return {{'idle'}} end
    if status==1 or status=='Engaged' then return {{'engaged'}} end
end

return M
