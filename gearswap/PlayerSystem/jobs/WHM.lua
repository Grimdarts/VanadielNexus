-- Wave 2 WHM routes: Afflatus Solace/Misery, Divine Caress Cursna/na, BarElement/BarStatus, Auspice, Light day/weather Cure/Curaga.
local M={id=3}
local light_element=6

local status_removals={
    ['Paralyna']=true,['Silena']=true,['Blindna']=true,['Poisona']=true,
    ['Stona']=true,['Viruna']=true,['Sacrifice']=true,
}
local bar_elements={
    ['Barfira']=true,['Barfire']=true,['Barblizzara']=true,['Barblizzard']=true,
    ['Baraera']=true,['Baraero']=true,['Barstonra']=true,['Barstone']=true,
    ['Barthundra']=true,['Barthunder']=true,['Barwatera']=true,['Barwater']=true,
}
local bar_statuses={
    ['Barsleepra']=true,['Barsleep']=true,['Barpoisonra']=true,['Barpoison']=true,
    ['Barparalyzra']=true,['Barparalyze']=true,['Barblindra']=true,['Barblind']=true,
    ['Barsilencera']=true,['Barsilence']=true,['Barpetra']=true,['Barpetrify']=true,
    ['Barvira']=true,['Barvirus']=true,['Baramnesra']=true,['Baramnesia']=true,
}
local whm_jas={['Benediction']=true,['Devotion']=true,['Martyr']=true}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    commands={
        ['ps.help']={},['ps.status']={},['ps.mode']={},['ps.cycle']={},
        ['ps.weapon']={},['ps.lock']={},['ps.toggle']={},
    },
    mode_order={
        CursnaMode={'Normal','Gambanteinn'},
        CureMode={'Normal','Melee'},
        RegenMode={'Duration','Potency'},
        Idle={'Normal','Defensive','Recovery','Refresh'},
    },
    mode_defaults={Idle='Normal'},
    destinations={
        {path={'precast','FC','Stoneskin'},family='action',sparse=true},
        {path={'precast','FC','Enhancing'},family='action',sparse=true},
        {path={'precast','FC','QuickStatusRemoval'},family='action',sparse=true},
        {path={'midcast','Regen','Duration'},family='action',sparse=true},
        {path={'midcast','Regen','Potency'},family='action',sparse=true},
        {path={'midcast','BoostStat'},family='action',sparse=true},
        {path={'midcast','Cure','Self'},family='action',sparse=true},
        {path={'midcast','Cure','Melee'},family='action',sparse=true},
        {path={'midcast','Cure','Melee','Solace'},family='action',sparse=true},
        {path={'midcast','Cure','Melee','LightDayWeather'},family='action',sparse=true},
        {path={'midcast','Banish','LightDayWeather'},family='action',sparse=true},
        {path={'midcast','Holy','LightDayWeather'},family='action',sparse=true},
        {path={'midcast','Cursna','Gambanteinn'},family='action',sparse=true},
        {path={'midcast','Curaga','Misery'},family='action',sparse=true},
        {path={'midcast','Dark'},family='action',sparse=true},
        {path={'precast','JA','Sublimation'},family='action'},
        {path={'idle','LatentRefresh'},family='status',sparse=true},
        {path={'precast','FC','Impact'},family='action',sparse=true},
        {path={'midcast','Impact'},family='action',sparse=true},

        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'idle','Refresh'},family='status',variant='Refresh'},
        {path={'idle','Sublimation'},family='status'},
        {path={'engaged'},family='status'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'engaged','DW'},family='status'},
        {path={'engaged','DW','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','DW','Defensive'},family='status',variant='Defensive'},
        {path={'precast','FC'},family='action'},
        {path={'precast','FC','Healing'},family='action'},
        {path={'precast','FC','Cure'},family='action'},
        {path={'precast','FC','StatusRemoval'},family='action'},
        {path={'precast','FC','Dispelga'},family='action'},
        {path={'precast','JA','Benediction'},family='action'},
        {path={'precast','JA','Devotion'},family='action'},
        {path={'precast','JA','Martyr'},family='action'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Hexa Strike'},family='ws'},
        {path={'precast','WS','Black Halo'},family='ws'},
        {path={'precast','WS','Judgment'},family='ws'},
        {path={'precast','WS','Mystic Boon'},family='ws'},
        {path={'precast','WS','Realmrazer'},family='ws'},
        {path={'precast','WS','Flash Nova'},family='ws'},
        {path={'precast','WS','Dagan'},family='ws'},
        {path={'midcast','Cure'},family='action'},
        {path={'midcast','Cure','Solace'},family='action'},
        {path={'midcast','Cure','LightDayWeather'},family='action'},
        {path={'midcast','Curaga'},family='action'},
        {path={'midcast','Curaga','LightDayWeather'},family='action'},
        {path={'midcast','Cursna'},family='action'},
        {path={'midcast','StatusRemoval'},family='action'},
        {path={'midcast','Erase'},family='action'},
        {path={'midcast','Esuna'},family='action'},
        {path={'midcast','Enhancing'},family='action'},
        {path={'midcast','Enhancing','Duration'},family='action'},
        {path={'midcast','BarElement'},family='action'},
        {path={'midcast','BarStatus'},family='action'},
        {path={'midcast','Auspice'},family='action'},
        {path={'midcast','Regen'},family='action'},
        {path={'midcast','Refresh'},family='action'},
        {path={'midcast','Stoneskin'},family='action'},
        {path={'midcast','Aquaveil'},family='action'},
        {path={'midcast','ProtectShell'},family='action'},
        {path={'midcast','Divine'},family='action'},
        {path={'midcast','Banish'},family='action'},
        {path={'midcast','Holy'},family='action'},
        {path={'midcast','Repose'},family='action'},
        {path={'midcast','Enfeebling'},family='action'},
        {path={'midcast','Enfeebling','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Dispelga'},family='action'},
        {path={'buff','Divine Caress'},family='action'},
        {path={'buff','Afflatus Solace'},family='action'},
        {path={'buff','Afflatus Misery'},family='action'},
        {path={'utility','Doom'},family='utility'},
    },
}

local function has_buff(buffs,id,name)
    if not buffs then return false end
    return buffs[id] or buffs[name] or buffs[name:lower()]
end

local function paralyna_suppressed(spell,ctx)
    local policy=ctx and ctx.settings and ctx.settings.features.whm
    return policy and policy.paralyna_no_swap and spell and spell.english=='Paralyna'
        and has_buff(ctx.buffs,4,'Paralysis')
end

function M.precast_intercept(spell,ctx,env,notify)
    if not spell or spell.english~='Devotion'
        or not (spell.action_type=='Ability' or spell.type=='JobAbility' or spell.prefix=='/jobability') then
        return false
    end
    local policy=ctx and ctx.settings and ctx.settings.features.whm
    local floor=policy and policy.devotion_min_hpp or 0
    local hpp=ctx and ctx.player and ctx.player.hpp
    if floor>0 and type(hpp)=='number' and hpp<floor then
        env.cancel_spell()
        notify(('Devotion cancelled: HP is %d%% (below %d%% floor).'):format(hpp,floor))
        return true
    end
    return false
end

function M.action_paths(phase,spell,day_element,weather_element,context)
    if not spell then return end
    if paralyna_suppressed(spell,context) then return end
    local name=spell.english or ''
    local has_set=context and context.has_set
    if spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill' then
        if phase=='precast' then
            if name~='' and (not has_set or has_set({'precast','WS',name})) then
                return {{'precast','WS',name}},'WS'
            end
            return {{'precast','WS'}},'WS'
        end
        return
    end
    if spell.action_type=='Ability' or spell.prefix=='/jobability' then
        if phase=='precast' and whm_jas[name] then return {{'precast','JA',name}} end
        return
    end
    if spell.action_type~='Magic' then return end
    local skill=spell.skill
    local buffs=context and context.buffs

    if phase=='precast' then
        if name=='Dispelga' and (not has_set or has_set({'precast','FC','Dispelga'})) then
            return {{'precast','FC','Dispelga'}}
        end
        if name:match('^Cure') or name:match('^Curaga') or name:match('^Cura') then
            if not has_set or has_set({'precast','FC','Cure'}) then return {{'precast','FC','Cure'}} end
            if has_set({'precast','FC','Healing'}) then return {{'precast','FC','Healing'}} end
        elseif status_removals[name] or name=='Cursna' or name=='Erase' or name=='Esuna' then
            if not has_set or has_set({'precast','FC','StatusRemoval'}) then return {{'precast','FC','StatusRemoval'}} end
            if has_set({'precast','FC','Healing'}) then return {{'precast','FC','Healing'}} end
        elseif skill=='Healing Magic' and (not has_set or has_set({'precast','FC','Healing'})) then
            return {{'precast','FC','Healing'}}
        end
        return {{'precast','FC'}}
    end

    if name:match('^Curaga') or name=='Cura' or name:match('^Cura ') then
        local base=(not has_set or has_set({'midcast','Curaga'})) and {'midcast','Curaga'} or {'midcast','Cure'}
        local paths={base}
        if day_element==light_element or weather_element==light_element then
            paths[#paths+1]=(not has_set or has_set({'midcast','Curaga','LightDayWeather'}))
                and {'midcast','Curaga','LightDayWeather'} or {'midcast','Cure','LightDayWeather'}
        end
        return paths
    end
    if name:match('^Cure') or name=='Full Cure' then
        local solace=has_buff(buffs,417,'Afflatus Solace')
        local base=(solace and (not has_set or has_set({'midcast','Cure','Solace'})))
            and {'midcast','Cure','Solace'} or {'midcast','Cure'}
        local paths={base}
        if solace then paths[#paths+1]={'buff','Afflatus Solace'} end
        if day_element==light_element or weather_element==light_element then
            paths[#paths+1]={'midcast','Cure','LightDayWeather'}
        end
        return paths
    end
    if name=='Cursna' then
        local paths={{'midcast','Cursna'}}
        if has_buff(buffs,453,'Divine Caress') then paths[#paths+1]={'buff','Divine Caress'} end
        return paths
    end
    if name=='Erase' then
        return {(not has_set or has_set({'midcast','Erase'})) and {'midcast','Erase'} or {'midcast','StatusRemoval'}}
    end
    if name=='Esuna' then
        local base=(not has_set or has_set({'midcast','Esuna'})) and {'midcast','Esuna'} or {'midcast','StatusRemoval'}
        local paths={base}
        if has_buff(buffs,418,'Afflatus Misery') then paths[#paths+1]={'buff','Afflatus Misery'} end
        return paths
    end
    if status_removals[name] then
        local paths={{'midcast','StatusRemoval'}}
        if has_buff(buffs,453,'Divine Caress') then paths[#paths+1]={'buff','Divine Caress'} end
        return paths
    end
    if bar_elements[name] then
        local base=(not has_set or has_set({'midcast','BarElement'})) and {'midcast','BarElement'}
            or (has_set({'midcast','Enhancing','Duration'}) and {'midcast','Enhancing','Duration'} or {'midcast','Enhancing'})
        local paths={base}
        if has_buff(buffs,417,'Afflatus Solace') then paths[#paths+1]={'buff','Afflatus Solace'} end
        return paths
    end
    if bar_statuses[name] then
        local base=(not has_set or has_set({'midcast','BarStatus'})) and {'midcast','BarStatus'}
            or (has_set({'midcast','Enhancing','Duration'}) and {'midcast','Enhancing','Duration'} or {'midcast','Enhancing'})
        return {base}
    end
    if name=='Auspice' then return {{'midcast','Auspice'}} end
    if name:match('^Regen') then return {{'midcast','Regen'}} end
    if name:match('^Refresh') then return {{'midcast','Refresh'}} end
    if name=='Stoneskin' then return {{'midcast','Stoneskin'}} end
    if name=='Aquaveil' then return {{'midcast','Aquaveil'}} end
    if name:match('^Protect') or name:match('^Shell') then
        return {(not has_set or has_set({'midcast','ProtectShell'})) and {'midcast','ProtectShell'}
            or {'midcast','Enhancing','Duration'}}
    end
    if skill=='Enhancing Magic' then
        return {(not has_set or has_set({'midcast','Enhancing','Duration'})) and {'midcast','Enhancing','Duration'}
            or {'midcast','Enhancing'}}
    end
    if name=='Repose' then return {{'midcast','Repose'}},'Casting' end
    if name:match('^Banish') then return {{'midcast','Banish'}},'Casting' end
    if name:match('^Holy') then return {{'midcast','Holy'}},'Casting' end
    if skill=='Divine Magic' then return {{'midcast','Divine'}},'Casting' end
    if name=='Dispelga' then return {{'midcast','Dispelga'}},'Casting' end
    if skill=='Enfeebling Magic' then return {{'midcast','Enfeebling'}},'Casting' end
end

function M.status_paths(status,context)
    if status==0 or status=='Idle' then
        local mode=context and context.modes and context.modes.Idle or 'Normal'
        local buffs=context and context.buffs
        if mode=='Normal' and has_buff(buffs,187,'Sublimation: Activated') then
            return {{'idle'},{'idle','Sublimation'}}
        end
        return {{'idle'}}
    end
    if status==1 or status=='Engaged' then
        local paths={{'engaged'}}
        local sub=context and context.sub
        local has_set=context and context.has_set
        if (sub=='NIN' or sub=='DNC') and has_set and has_set({'engaged','DW'}) then
            paths[#paths+1]={'engaged','DW'}
        end
        return paths
    end
end

function M.action_overlays(phase,spell,ctx,add)
    local name,buffs=spell.english or '',ctx.buffs
    if spell.action_type~='Magic' or paralyna_suppressed(spell,ctx) then return end
    if phase=='precast' then
        if spell.skill=='Enhancing Magic' then add('precast','FC','Enhancing') end
        if name=='Stoneskin' then add('precast','FC','Stoneskin') end
        if status_removals[name] and name~='Sacrifice' and not has_buff(buffs,453,'Divine Caress') then
            add('precast','FC','QuickStatusRemoval')
        end
    elseif phase=='midcast' then
        if name:match('^Regen') then add('midcast','Regen',ctx.modes.RegenMode)
        elseif name:match('^Boost%-') then add('midcast','BoostStat')
        elseif name:match('^Cure') then
            if spell.target and spell.target.type=='SELF' then add('midcast','Cure','Self') end
            if ctx.modes.CureMode=='Melee' then
                add('midcast','Cure','Melee')
                if buffs['afflatus solace'] then add('midcast','Cure','Melee','Solace') end
                if ctx.day==6 or ctx.weather==6 then add('midcast','Cure','Melee','LightDayWeather') end
            end
        elseif name=='Cursna' and ctx.modes.CursnaMode=='Gambanteinn' then add('midcast','Cursna','Gambanteinn')
        elseif name:match('^Curaga') and buffs['afflatus misery'] then add('midcast','Curaga','Misery')
        elseif spell.skill=='Divine Magic' then
            add('midcast','Divine')
            if ctx.day==6 or ctx.weather==6 then
                if name:match('^Banish') then add('midcast','Banish','LightDayWeather')
                elseif name:match('^Holy') then add('midcast','Holy','LightDayWeather') end
            end
        elseif spell.skill=='Dark Magic' then add('midcast','Dark')
        elseif spell.skill=='Enhancing Magic' then add('midcast','Enhancing','Duration') end
    end
end

function M.status_overlays(phase,ctx,add)
    if phase=='idle' and type(ctx.player.mpp)=='number'
        and ctx.player.mpp<=ctx.settings.features.whm.latent_refresh_mpp then add('idle','LatentRefresh') end
end

return M
