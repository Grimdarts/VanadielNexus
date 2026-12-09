-- Wave 2 BLM routes: Free/MAcc/Spaekona casting, MagicBurst, Elemental/Death Weather, Death, Mana Wall, Elemental Debuffs.
local M={id=4}
local dark_element=7

local element_names={Fire=0,Ice=1,Wind=2,Earth=3,Lightning=4,Thunder=4,Water=5,Light=6,Dark=7}
local spell_elements={
    Fire=0,Firaga=0,Firaja=0,Flare=0,Pyro=0,Burn=0,
    Blizzard=1,Blizzaga=1,Blizzaja=1,Freeze=1,Choke=2,
    Aero=2,Aeroga=2,Aeroja=2,Tornado=2,
    Stone=3,Stonega=3,Stoneja=3,Quake=3,Rasp=3,
    Thunder=4,Thundaga=4,Thundaja=4,Burst=4,Shock=4,
    Water=5,Waterga=5,Waterja=5,Flood=5,Drown=5,
    Frost=1,Comet=7,Meteor=7,Impact=7,Death=7,
}
local elemental_debuffs={Burn=true,Frost=true,Choke=true,Rasp=true,Shock=true,Drown=true}
local blm_jas={['Mana Wall']=true,['Manafont']=true,['Elemental Seal']=true,['Cascade']=true}
local status_removals={
    ['Poisona']=true,['Paralyna']=true,['Blindna']=true,['Silena']=true,
    ['Stona']=true,['Viruna']=true,['Erase']=true,
}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    commands={
        ['ps.help']={},['ps.status']={},['ps.mode']={},['ps.cycle']={},
        ['ps.weapon']={},['ps.lock']={},['ps.toggle']={},
    },
    mode_order={
        DeathMode={'Off','Single','Lock'},
        Idle={'Normal','Defensive','Recovery','Refresh','ManaWall','Death'},
        Casting={'Normal','MagicAccuracy','Spaekona','Occult','Proc'},
        Burst={'Off','On'},
    },
    mode_defaults={Idle='Normal',Casting='Normal',Burst='Off'},
    destinations={
        {path={'precast','FC','DeathReserve'},family='action',sparse=true},
        {path={'precast','FC','QuickMagic'},family='action',sparse=true},
        {path={'precast','FC','Cure'},family='action',sparse=true},
        {path={'precast','FC','Enhancing'},family='action',sparse=true},
        {path={'precast','FC','Storm'},family='action',sparse=true},
        {path={'precast','FC','Impact','DeathReserve'},family='action',sparse=true},
        {path={'midcast','Elemental','DeathReserve'},family='action',sparse=true},
        {path={'midcast','Elemental','Occult'},family='action',sparse=true},
        {path={'midcast','Elemental','Proc'},family='action',sparse=true},
        {path={'midcast','Elemental','Ja'},family='action',sparse=true},
        {path={'midcast','Elemental','Seidr'},family='action',sparse=true},
        {path={'midcast','Helix'},family='action',sparse=true},
        {path={'midcast','Refresh'},family='action',sparse=true},
        {path={'midcast','ProtectShell'},family='action',sparse=true},
        {path={'midcast','Cure','LightDayWeather'},family='action',sparse=true},
        {path={'midcast','Cursna'},family='action',sparse=true},
        {path={'midcast','Curaga'},family='action',sparse=true},
        {path={'midcast','StatusRemoval'},family='action',sparse=true},
        {path={'midcast','Enhancing','Duration'},family='action',sparse=true},
        {path={'midcast','Regen'},family='action',sparse=true},
        {path={'midcast','Impact','MagicAccuracy'},family='action',sparse=true},
        {path={'idle','LatentRefresh'},family='status',sparse=true},
        {path={'idle','LatentDT'},family='status',sparse=true},
        {path={'idle','Sublimation'},family='status',sparse=true},
        {path={'midcast','Elemental','ObservedBurst'},family='action',sparse=true},


        {path={'midcast','Elemental','Comet'},family='action',sparse=true},
        {path={'midcast','Elemental','Comet','MagicBurst'},family='action',sparse=true},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'idle','Refresh'},family='status',variant='Refresh'},
        {path={'idle','ManaWall'},family='status',variant='ManaWall'},
        {path={'idle','Death'},family='status',variant='Death'},
        {path={'engaged'},family='status'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'precast','FC'},family='action'},
        {path={'precast','FC','Elemental'},family='action'},
        {path={'precast','FC','Impact'},family='action'},
        {path={'precast','FC','Death'},family='action'},
        {path={'precast','FC','Dispelga'},family='action'},
        {path={'precast','JA','Mana Wall'},family='action'},
        {path={'precast','JA','Manafont'},family='action'},
        {path={'precast','JA','Elemental Seal'},family='action'},
        {path={'precast','JA','Cascade'},family='action'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Myrkr'},family='ws'},
        {path={'precast','WS','Vidohunir'},family='ws'},
        {path={'precast','WS','Shattersoul'},family='ws'},
        {path={'precast','WS','Cataclysm'},family='ws'},
        {path={'precast','WS','Earth Crusher'},family='ws'},
        {path={'midcast','Elemental'},family='action'},
        {path={'midcast','Elemental','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Elemental','Spaekona'},family='action',variant='Spaekona'},
        {path={'midcast','Elemental','MagicBurst'},family='action'},
        {path={'midcast','Elemental','Weather'},family='action'},
        {path={'midcast','Elemental','Debuff'},family='action'},
        {path={'midcast','Death'},family='action'},
        {path={'midcast','Death','MagicBurst'},family='action'},
        {path={'midcast','Impact'},family='action'},
        {path={'midcast','Dispelga'},family='action'},
        {path={'midcast','Dark'},family='action'},
        {path={'midcast','DrainAspir'},family='action'},
        {path={'midcast','Stun'},family='action'},
        {path={'midcast','Stun','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Enfeebling'},family='action'},
        {path={'midcast','Enfeebling','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Enhancing'},family='action'},
        {path={'midcast','Stoneskin'},family='action'},
        {path={'midcast','Aquaveil'},family='action'},
        {path={'midcast','Cure'},family='action'},
        {path={'buff','Mana Wall'},family='action'},
        {path={'buff','Manawell'},family='action'},
        {path={'buff','Elemental Seal'},family='action'},
        {path={'utility','Doom'},family='utility'},
    },
}

local function has_buff(buffs,id,name)
    if not buffs then return false end
    return buffs[id] or buffs[name] or buffs[name:lower()]
end

local function spell_element(spell,name)
    if type(spell.element)=='number' then return spell.element end
    if type(spell.element)=='string' and element_names[spell.element] then return element_names[spell.element] end
    local stem=name:match('^(%S+)') or name
    return spell_elements[stem]
end

local function append_mana_wall(paths,buffs)
    if has_buff(buffs,437,'Mana Wall') then paths[#paths+1]={'buff','Mana Wall'} end
    return paths
end

function M.action_paths(phase,spell,day_element,weather_element,context)
    if not spell then return end
    local name=spell.english or ''
    local has_set=context and context.has_set
    local buffs=context and context.buffs
    local modes=context and context.modes
    local policy=context and context.settings and context.settings.features.blm

    if spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill' then
        if phase=='precast' then
            local paths=(name~='' and (not has_set or has_set({'precast','WS',name})))
                and {{'precast','WS',name}} or {{'precast','WS'}}
            if policy and policy.mana_wall_hold then append_mana_wall(paths,buffs) end
            return paths,'WS'
        end
        return
    end
    if spell.action_type=='Ability' or spell.prefix=='/jobability' then
        if phase=='precast' and blm_jas[name] then
            local paths={{'precast','JA',name}}
            if policy and policy.mana_wall_hold then append_mana_wall(paths,buffs) end
            return paths
        end
        return
    end
    if spell.action_type~='Magic' then return end
    local skill=spell.skill

    if phase=='precast' then
        local paths
        if name=='Impact' and (not has_set or has_set({'precast','FC','Impact'})) then
            paths={{'precast','FC','Impact'}}
        elseif name=='Death' and (not has_set or has_set({'precast','FC','Death'})) then
            paths={{'precast','FC','Death'}}
        elseif name=='Dispelga' and (not has_set or has_set({'precast','FC','Dispelga'})) then
            paths={{'precast','FC','Dispelga'}}
        elseif skill=='Elemental Magic' and (not has_set or has_set({'precast','FC','Elemental'})) then
            paths={{'precast','FC','Elemental'}}
        else
            paths={{'precast','FC'}}
        end
        return append_mana_wall(paths,buffs)
    end

    if name=='Impact' then return append_mana_wall({{'midcast','Impact'}},buffs),'Casting' end
    if name=='Dispelga' then return append_mana_wall({{'midcast','Dispelga'}},buffs),'Casting' end
    if name=='Death' then
        local paths={{'midcast','Death'}}
        if modes and modes.Burst=='On' then paths[#paths+1]={'midcast','Death','MagicBurst'} end
        if day_element==dark_element or weather_element==dark_element then
            paths[#paths+1]={'midcast','Elemental','Weather'}
        end
        return append_mana_wall(paths,buffs)
    end
    if elemental_debuffs[name] then
        local base=(not has_set or has_set({'midcast','Elemental','Debuff'})) and {'midcast','Elemental','Debuff'}
            or {'midcast','Elemental'}
        return append_mana_wall({base},buffs),'Casting'
    end
    if skill=='Elemental Magic' then
        local burst=modes and modes.Burst=='On'
        local casting=modes and modes.Casting or 'Normal'
        local spaekona={'midcast','Elemental','Spaekona'}
        local policy=context and context.settings and context.settings.features.blm
        local mpp=context and context.player and context.player.mpp
        local auto=casting=='Normal' and policy and policy.spaekona_auto and type(mpp)=='number'
            and mpp<=policy.spaekona_mpp and not (modes and modes.DeathMode and modes.DeathMode~='Off')
        local use_spaekona=(casting=='Spaekona' or auto) and (not has_set or has_set(spaekona))
        local paths={{'midcast','Elemental'}}
        if auto and not burst and use_spaekona then paths[#paths+1]=spaekona end
        if burst then
            paths[#paths+1]={'midcast','Elemental','MagicBurst'}
            if use_spaekona then paths[#paths+1]=spaekona end
        end
        if name=='Comet' then
            paths[#paths+1]={'midcast','Elemental','Comet'}
            if burst then paths[#paths+1]={'midcast','Elemental','Comet','MagicBurst'} end
        end
        local elem=spell_element(spell,name)
        if elem and (day_element==elem or weather_element==elem) then
            paths[#paths+1]={'midcast','Elemental','Weather'}
        end
        if has_buff(buffs,229,'Manawell') then paths[#paths+1]={'buff','Manawell'} end
        if has_buff(buffs,79,'Elemental Seal') then paths[#paths+1]={'buff','Elemental Seal'} end
        return append_mana_wall(paths,buffs),'Casting'
    end
    if name=='Stun' then return append_mana_wall({{'midcast','Stun'}},buffs),'Casting' end
    if name:match('^Drain') or name:match('^Aspir') then
        return append_mana_wall({{'midcast','DrainAspir'}},buffs),'Casting'
    end
    if skill=='Dark Magic' then return append_mana_wall({{'midcast','Dark'}},buffs),'Casting' end
    if skill=='Enfeebling Magic' then return append_mana_wall({{'midcast','Enfeebling'}},buffs),'Casting' end
    if status_removals[name] and has_set and has_set({'midcast','StatusRemoval'}) then
        return append_mana_wall({{'midcast','StatusRemoval'}},buffs)
    end
    if name=='Stoneskin' then return append_mana_wall({{'midcast','Stoneskin'}},buffs) end
    if name=='Aquaveil' then return append_mana_wall({{'midcast','Aquaveil'}},buffs) end
    if skill=='Enhancing Magic' then return append_mana_wall({{'midcast','Enhancing'}},buffs) end
    if name:match('^Cure') or name:match('^Curaga') then return append_mana_wall({{'midcast','Cure'}},buffs) end
end

function M.status_paths(status,context)
    if status==0 or status=='Idle' then
        local buffs=context and context.buffs
        local modes=context and context.modes
        local mode=modes and modes.Idle or 'Normal'
        local has_set=context and context.has_set
        local paths={{'idle'}}
        if modes and (modes.DeathMode=='Single' or modes.DeathMode=='Lock') and mode~='Death'
            and has_set and has_set({'idle','Death'}) then
            paths[#paths+1]={'idle','Death'}
        elseif mode=='Normal' and has_buff(buffs,437,'Mana Wall')
            and has_set and has_set({'idle','ManaWall'}) then
            paths[#paths+1]={'idle','ManaWall'}
        end
        return append_mana_wall(paths,buffs)
    end
    if status==1 or status=='Engaged' then
        return append_mana_wall({{'engaged'}},context and context.buffs)
    end
end

function M.action_overlays(phase,spell,ctx,add)
    local name,buffs=spell.english or '',ctx.buffs
    if spell.action_type~='Magic' then return end
    local policy=ctx.settings and ctx.settings.features.blm
    local reserve=ctx.modes.DeathMode and ctx.modes.DeathMode~='Off'
    if phase=='precast' then
        if reserve then add('precast','FC','DeathReserve') end
        if reserve and name=='Impact' then add('precast','FC','Impact','DeathReserve') end
        if name:match('^Cure') or name:match('^Curaga') then add('precast','FC','Cure')
        elseif name:match('storm') then add('precast','FC','Storm')
        elseif spell.skill=='Enhancing Magic' and not (status_removals[name] and ctx.has_set({'midcast','StatusRemoval'})) then add('precast','FC','Enhancing') end
        if policy and policy.quick_magic and ctx.modes.Burst~='On' and not reserve
            and (name:match('^Raise') or status_removals[name] or name=='Dispel' or name=='Cursna') then
            add('precast','FC','QuickMagic')
        end
    elseif phase=='midcast' then
        if name:match('helix') then add('midcast','Helix')
        elseif spell.skill=='Elemental Magic' then
            if reserve then add('midcast','Elemental','DeathReserve') end
            if name:match('ja$') then add('midcast','Elemental','Ja') end
            local mpp=ctx.player and ctx.player.mpp
            if not reserve and policy and policy.seidr_mpp>0 and type(mpp)=='number' and mpp<=policy.seidr_mpp then
                add('midcast','Elemental','Seidr')
            end
        elseif spell.skill=='Enhancing Magic' and not (status_removals[name] and ctx.has_set({'midcast','StatusRemoval'})) then
            add('midcast','Enhancing','Duration')
            if name:match('^Refresh') then add('midcast','Refresh')
            elseif name:match('^Regen') then add('midcast','Regen')
            elseif name:match('^Protect') or name:match('^Shell') then add('midcast','ProtectShell') end
        end
        if name=='Impact' and ctx.modes.Casting=='MagicAccuracy' then add('midcast','Impact','MagicAccuracy') end
        if name=='Cursna' then add('midcast','Cursna')
        elseif name:match('^Curaga') then add('midcast','Curaga')
        elseif name:match('^Cure') and (ctx.day==6 or ctx.weather==6) then add('midcast','Cure','LightDayWeather') end
    end
end

function M.status_overlays(phase,ctx,add)
    if phase~='idle' or ctx.modes.Idle=='Death'
        or ctx.modes.DeathMode=='Single' or ctx.modes.DeathMode=='Lock' then return end
    local hpp,mpp=ctx.player.hpp,ctx.player.mpp
    local policy=ctx.settings.features.blm
    if type(hpp)=='number' and hpp<=policy.latent_dt_hpp and ctx.has_set({'idle','LatentDT'}) then add('idle','LatentDT')
    elseif type(mpp)=='number' and mpp<=policy.latent_refresh_mpp then add('idle','LatentRefresh') end
    if ctx.buffs[187] then add('idle','Sublimation') end
end

function M.aftercast(spell,ctx,env,notify,routing)
    if spell and spell.english=='Death' and not spell.interrupted
        and routing and routing.modes and routing.modes.DeathMode=='Single' then
        routing.modes.DeathMode='Off'
    end
end

return M
