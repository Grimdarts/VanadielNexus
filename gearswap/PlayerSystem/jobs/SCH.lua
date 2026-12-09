-- Wave 1 SCH routes: Arts-aware stratagem shortcuts, Regen Duration/Potency, Helix & Magic Burst.
local M={id=20}
local light_element=6
local elements={Fire=0,Ice=1,Wind=2,Earth=3,Lightning=4,Water=5,Light=6,Dark=7}
local status_removals={
    ['Poisona']=true,['Paralyna']=true,['Blindna']=true,['Silena']=true,
    ['Stona']=true,['Viruna']=true,['Erase']=true,
}

local stratagems={
    cost={light='Penury',dark='Parsimony'},
    speed={light='Celerity',dark='Alacrity'},
    aoe={light='Accession',dark='Manifestation'},
    power={light='Rapture',dark='Ebullience'},
    duration={light='Perpetuance',requires='Light Arts'},
    accuracy={light='Altruism',dark='Focalization'},
    enmity={light='Tranquility',dark='Equanimity'},
    skillchain={dark='Immanence',requires='Dark Arts'},
}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    commands={
        ['ps.help']={},['ps.status']={},['ps.mode']={},['ps.cycle']={},
        ['ps.weapon']={},['ps.lock']={},['ps.toggle']={},
        ['ps.scholar']={args={type='string',required=true}},
    },
    mode_order={
        ImmanenceMode={'Normal','SIRD','LowDamage'},
        HelixMode={'Potency','Duration'},
        Idle={'Normal','Defensive','Recovery','Refresh'},
        Regen={'Duration','Potency'},
        Burst={'Off','On'},
    },
    mode_defaults={Idle='Normal',Regen='Duration',Burst='Off'},
    help='Use gs c ps status, mode, cycle, weapon, lock, toggle reactions, or scholar <shortcut>.',
    destinations={
        {path={'idle','Refresh'},family='status',sparse=true},
        {path={'idle','LatentRefresh'},family='status',sparse=true},
        {path={'idle','SublimationFull'},family='status',sparse=true},
        {path={'precast','FC','Cure'},family='action',sparse=true},
        {path={'precast','FC','Enhancing'},family='action',sparse=true},
        {path={'precast','FC','Elemental'},family='action',sparse=true},
        {path={'precast','FC','Storm'},family='action',sparse=true},
        {path={'midcast','Elemental','Weather'},family='action',sparse=true},
        {path={'midcast','Elemental','Seidr'},family='action',sparse=true},
        {path={'midcast','Elemental','ObservedBurst'},family='action',sparse=true},
        {path={'midcast','Helix','Potency'},family='action',sparse=true},
        {path={'midcast','Helix','Duration'},family='action',sparse=true},
        {path={'midcast','Helix','Light'},family='action',sparse=true},
        {path={'midcast','Helix','Dark'},family='action',sparse=true},
        {path={'midcast','Helix','Klimaform'},family='action',sparse=true},
        {path={'midcast','Kaustra','Klimaform'},family='action',sparse=true},
        {path={'midcast','Elemental','Immanence','SIRD'},family='action',sparse=true},
        {path={'midcast','Elemental','Immanence','LowDamage'},family='action',sparse=true},
        {path={'midcast','Helix','Immanence','SIRD'},family='action',sparse=true},
        {path={'midcast','Helix','Immanence','LowDamage'},family='action',sparse=true},
        {path={'midcast','Grimoire','LightArts'},family='action',sparse=true},
        {path={'midcast','Grimoire','DarkArts'},family='action',sparse=true},
        {path={'midcast','Grimoire','Penury'},family='action',sparse=true},
        {path={'midcast','Grimoire','Parsimony'},family='action',sparse=true},
        {path={'midcast','Grimoire','Celerity'},family='action',sparse=true},
        {path={'midcast','Grimoire','Alacrity'},family='action',sparse=true},
        {path={'midcast','Enhancing','Duration'},family='action',sparse=true},
        {path={'midcast','Storm'},family='action',sparse=true},
        {path={'midcast','Storm','Stormsurge'},family='action',sparse=true},
        {path={'midcast','Refresh'},family='action',sparse=true},
        {path={'midcast','Phalanx'},family='action',sparse=true},
        {path={'midcast','ProtectShell'},family='action',sparse=true},
        {path={'midcast','Haste'},family='action',sparse=true},
        {path={'midcast','Curaga'},family='action',sparse=true},
        {path={'midcast','StatusRemoval'},family='action',sparse=true},
        {path={'precast','JA','Tabula Rasa'},family='action',sparse=true},
        {path={'precast','JA','Enlightenment'},family='action',sparse=true},
        {path={'precast','JA','Sublimation'},family='action',sparse=true},
        {path={'precast','WS','Omniscience'},family='ws'},
        {path={'precast','WS','Cataclysm'},family='ws'},
        {path={'precast','FC','Impact'},family='action',sparse=true},
        {path={'midcast','Impact'},family='action',sparse=true},
        {path={'precast','FC','Dispelga'},family='action',sparse=true},
        {path={'midcast','Dispelga'},family='action',sparse=true},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'idle','Sublimation'},family='status'},
        {path={'engaged'},family='status'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'precast','FC'},family='action'},
        {path={'precast','FC','Grimoire'},family='action'},
        {path={'precast','FC','CelerityAlacrity'},family='action'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Shattersoul'},family='ws'},
        {path={'precast','WS','Myrkr'},family='ws'},
        {path={'midcast','Cure'},family='action'},
        {path={'midcast','Cure','LightDayWeather'},family='action'},
        {path={'midcast','Cure','Rapture'},family='action'},
        {path={'midcast','Cursna'},family='action'},
        {path={'midcast','Enhancing'},family='action'},
        {path={'midcast','Enhancing','Perpetuance'},family='action'},
        {path={'midcast','Regen'},family='action'},
        {path={'midcast','Regen','Duration'},family='action',variant='Duration'},
        {path={'midcast','Regen','Potency'},family='action',variant='Potency'},
        {path={'midcast','Stoneskin'},family='action'},
        {path={'midcast','Aquaveil'},family='action'},
        {path={'midcast','Elemental'},family='action'},
        {path={'midcast','Elemental','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Elemental','MagicBurst'},family='action'},
        {path={'midcast','Elemental','Ebullience'},family='action'},
        {path={'midcast','Elemental','Klimaform'},family='action'},
        {path={'midcast','Helix'},family='action'},
        {path={'midcast','Helix','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Helix','MagicBurst'},family='action'},
        {path={'midcast','Enfeebling'},family='action'},
        {path={'midcast','Enfeebling','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','DrainAspir'},family='action'},
        {path={'midcast','Stun'},family='action'},
        {path={'midcast','Stun','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Kaustra'},family='action'},
        {path={'utility','Doom'},family='utility'},
    },
}

local function active_buff(buffs,id,name)
    if not buffs then return false end
    return buffs[id] or buffs[name] or buffs[name:lower()]
end

local function weather_matches(spell,ctx)
    local name=spell.english or ''
    local raw_element=name=='Kaustra' and 7 or spell.element
    local element=type(raw_element)=='string' and elements[raw_element] or raw_element
    return element~=nil and (ctx.intensity or 0)>0 and ctx.weather==element
end

local function current_arts(env)
    local buffs=env and env.buffactive or {}
    local add_white=active_buff(buffs,401,'Addendum: White')
    local add_black=active_buff(buffs,402,'Addendum: Black')
    local light=add_white or active_buff(buffs,358,'Light Arts')
    local dark=add_black or active_buff(buffs,359,'Dark Arts')
    return light,add_white,dark,add_black
end

local function ja_on_cooldown(env,recast_id)
    local get_recasts=env and env.windower and env.windower.ffxi and env.windower.ffxi.get_ability_recasts
    if type(get_recasts)~='function' then return false end
    local recasts=get_recasts()
    local remaining=recasts and recasts[recast_id]
    return type(remaining)=='number' and remaining>0
end

function M.command(verb,arguments,env,notify,_,inform)
    if verb~='scholar' then return false end
    inform=inform or function(message) notify(message,207) end
    local shortcut=(arguments:match('^(%S+)') or ''):lower()
    local light,add_white,dark,add_black=current_arts(env)
    if shortcut=='light' then
        if add_white then
            inform('Addendum: White is already active.')
        elseif light then
            if ja_on_cooldown(env,231) then notify('No stratagem charge is ready for Addendum: White.')
            else env.windower.send_command('input /ja "Addendum: White" <me>') end
        else
            if ja_on_cooldown(env,228) then notify('Light Arts is on recast.')
            else env.windower.send_command('input /ja "Light Arts" <me>') end
        end
        return true
    elseif shortcut=='dark' then
        if add_black then
            inform('Addendum: Black is already active.')
        elseif dark then
            if ja_on_cooldown(env,231) then notify('No stratagem charge is ready for Addendum: Black.')
            else env.windower.send_command('input /ja "Addendum: Black" <me>') end
        else
            if ja_on_cooldown(env,232) then notify('Dark Arts is on recast.')
            else env.windower.send_command('input /ja "Dark Arts" <me>') end
        end
        return true
    elseif shortcut=='addendum' then
        if add_white or add_black then
            inform('Addendum is already active.')
        elseif light then
            if ja_on_cooldown(env,231) then notify('No stratagem charge is ready for Addendum: White.')
            else env.windower.send_command('input /ja "Addendum: White" <me>') end
        elseif dark then
            if ja_on_cooldown(env,231) then notify('No stratagem charge is ready for Addendum: Black.')
            else env.windower.send_command('input /ja "Addendum: Black" <me>') end
        else
            notify('No Arts is active; activate Light Arts or Dark Arts first.')
        end
        return true
    end
    local entry=stratagems[shortcut]
    if not entry then
        notify('Unknown scholar shortcut "'..shortcut..'".')
        return true
    end
    local ability=light and entry.light or dark and entry.dark
    if not ability then
        if not light and not dark then
            notify('No Arts is active for "'..shortcut..'"; activate Light Arts or Dark Arts first.')
        else
            notify('"'..shortcut..'" requires '..(entry.requires or 'matching Arts')..'.')
        end
        return true
    end
    if ja_on_cooldown(env,231) then
        notify('Stratagem "'..ability..'" has no charge ready.')
        return true
    end
    env.windower.send_command('input /ja "'..ability..'" <me>')
    return true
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
    if spell.action_type~='Magic' then return end
    local buffs=context and context.buffs
    local modes=context and context.modes
    local skill=spell.skill
    local name=spell.english or ''

    if phase=='precast' then
        local paths={{'precast','FC'}}
        local light=active_buff(buffs,358,'Light Arts') or active_buff(buffs,401,'Addendum: White')
        local dark=active_buff(buffs,359,'Dark Arts') or active_buff(buffs,402,'Addendum: Black')
        local aligned=(light and (skill=='Healing Magic' or skill=='Enhancing Magic' or skill=='Divine Magic'))
            or (dark and (skill=='Elemental Magic' or skill=='Enfeebling Magic' or skill=='Dark Magic'))
        if aligned then paths[#paths+1]={'precast','FC','Grimoire'} end
        if active_buff(buffs,362,'Celerity') or active_buff(buffs,363,'Alacrity') then
            paths[#paths+1]={'precast','FC','CelerityAlacrity'}
        end
        return paths
    end

    -- Midcast routing.
    local has_set=context and context.has_set
    if status_removals[name] and has_set and has_set({'midcast','StatusRemoval'}) then
        return {{'midcast','StatusRemoval'}}
    end
    if name:match('^Cure') or name:match('^Curaga') or skill=='Healing Magic' then
        if name=='Cursna' then return {{'midcast','Cursna'}} end
        local paths={{'midcast','Cure'}}
        if day_element==light_element or weather_element==light_element then
            paths[#paths+1]={'midcast','Cure','LightDayWeather'}
        end
        if active_buff(buffs,364,'Rapture') then
            paths[#paths+1]={'midcast','Cure','Rapture'}
        end
        return paths
    end
    if name:match('^Regen') then
        local paths={{'midcast','Regen'}}
        if active_buff(buffs,469,'Perpetuance') then
            paths[#paths+1]={'midcast','Enhancing','Perpetuance'}
        end
        return paths,'Regen'
    end
    if name=='Stoneskin' or name=='Aquaveil' or skill=='Enhancing Magic' then
        local base={'midcast','Enhancing'}
        if name=='Stoneskin' then base={'midcast','Stoneskin'}
        elseif name=='Aquaveil' then base={'midcast','Aquaveil'} end
        local paths={base}
        if active_buff(buffs,469,'Perpetuance') then
            paths[#paths+1]={'midcast','Enhancing','Perpetuance'}
        end
        return paths
    end
    if name=='Kaustra' then
        local paths={{'midcast','Kaustra'}}
        if active_buff(buffs,365,'Ebullience') then
            paths[#paths+1]={'midcast','Elemental','Ebullience'}
        end
        return paths,'Casting'
    end
    if name:match('helix') then
        local paths={{'midcast','Helix'}}
        if modes and modes.Burst=='On' then
            paths[#paths+1]={'midcast','Helix','MagicBurst'}
        end
        if active_buff(buffs,365,'Ebullience') then
            paths[#paths+1]={'midcast','Elemental','Ebullience'}
        end
        return paths,'Casting'
    end
    if name=='Stun' then
        return {{'midcast','Stun'}},'Casting'
    end
    if name:match('^Drain') or name:match('^Aspir') then
        return {{'midcast','DrainAspir'}},'Casting'
    end
    if skill=='Elemental Magic' then
        local paths={{'midcast','Elemental'}}
        if modes and modes.Burst=='On' then
            paths[#paths+1]={'midcast','Elemental','MagicBurst'}
        end
        if active_buff(buffs,365,'Ebullience') then
            paths[#paths+1]={'midcast','Elemental','Ebullience'}
        end
        return paths,'Casting'
    end
    if skill=='Enfeebling Magic' then
        return {{'midcast','Enfeebling'}},'Casting'
    end
end

function M.status_paths(status,context)
    if status==0 or status=='Idle' then
        local buffs=context and context.buffs
        local mode=context and context.modes and context.modes.Idle or 'Normal'
        if (mode=='Normal' or mode=='Refresh') and active_buff(buffs,187,'Sublimation: Activated') then
            return {{'idle'},{'idle','Sublimation'}}
        end
        return {{'idle'}}
    end
    if status==1 or status=='Engaged' then return {{'engaged'}} end
end

function M.action_overlays(phase,spell,ctx,add)
    local name,skill,buffs=spell.english or '',spell.skill,ctx.buffs
    if spell.action_type~='Magic' then return end
    if phase=='precast' then
        if name:match('^Cure') or name:match('^Curaga') then add('precast','FC','Cure')
        elseif name:match('storm') then add('precast','FC','Storm')
        elseif skill=='Enhancing Magic' then add('precast','FC','Enhancing')
        elseif skill=='Elemental Magic' and not name:match('helix') then add('precast','FC','Elemental') end
        return
    end
    if phase~='midcast' then return end
    if skill=='Elemental Magic' or name=='Kaustra' then
        local helix=name:match('helix')
        local policy=ctx.settings.features.sch
        local weather_match=weather_matches(spell,ctx)
        local klimaform=active_buff(buffs,407,'Klimaform') and (not policy.klimaform_weather_only or weather_match)
        if helix then
            if ctx.modes.HelixMode then add('midcast','Helix',ctx.modes.HelixMode) end
            if name:match('^Lumino') then add('midcast','Helix','Light')
            elseif name:match('^Nocto') then add('midcast','Helix','Dark') end
            if klimaform then add('midcast','Helix','Klimaform') end
        elseif name=='Kaustra' then
            if klimaform then add('midcast','Kaustra','Klimaform') end
        else
            if weather_match then add('midcast','Elemental','Weather') end
            if klimaform then add('midcast','Elemental','Klimaform') end
        end
        local mpp=ctx.player.mpp
        if not helix and name~='Kaustra' and policy.seidr_mpp>0 and type(mpp)=='number' and mpp<=policy.seidr_mpp then
            add('midcast','Elemental','Seidr')
        end
        if (buffs[470] or buffs.immanence) and ctx.modes.ImmanenceMode~='Normal' and ctx.modes.ImmanenceMode then
            add('midcast',helix and 'Helix' or 'Elemental','Immanence',ctx.modes.ImmanenceMode)
        end
    elseif skill=='Enhancing Magic' then
        if not (name:match('^Regen') or name=='Stoneskin' or name=='Aquaveil'
            or name:match('^Phalanx') or name:match('storm') or name=='Erase') then
            add('midcast','Enhancing','Duration')
        end
        if name:match('storm') then add('midcast','Storm'); add('midcast','Storm','Stormsurge')
        elseif name:match('^Refresh') then add('midcast','Refresh')
        elseif name:match('^Phalanx') then add('midcast','Phalanx')
        elseif name:match('^Protect') or name:match('^Shell') then add('midcast','ProtectShell')
        elseif name:match('^Haste') then add('midcast','Haste') end
    end
    if active_buff(buffs,358,'Light Arts') or active_buff(buffs,401,'Addendum: White') then
        add('midcast','Grimoire','LightArts')
    elseif active_buff(buffs,359,'Dark Arts') or active_buff(buffs,402,'Addendum: Black') then
        add('midcast','Grimoire','DarkArts')
    end
    for _,entry in ipairs({{360,'Penury'},{361,'Parsimony'}}) do
        if active_buff(buffs,entry[1],entry[2]) then add('midcast','Grimoire',entry[2]) end
    end
    if weather_matches(spell,ctx) then
        for _,entry in ipairs({{362,'Celerity'},{363,'Alacrity'}}) do
            if active_buff(buffs,entry[1],entry[2]) then add('midcast','Grimoire',entry[2]) end
        end
    end
    if name:match('^Curaga') then add('midcast','Curaga') end
end

function M.status_overlays(phase,ctx,add)
    if phase~='idle' then return end
    local mpp=ctx.player.mpp
    if type(mpp)=='number' and mpp<=ctx.settings.features.sch.latent_refresh_mpp then
        add('idle','LatentRefresh')
    end
    if ctx.buffs[188] then add('idle','SublimationFull') end
end

return M
