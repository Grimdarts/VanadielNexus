-- Wave 2 GEO routes: Geomancy/Indicolure, Entrust, Bolster/BoG/Ecliptic overlays, Luopan idle, Elemental Burst.
local M={id=21}
local light_element=6

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    commands={
        ['ps.help']={},['ps.status']={},['ps.mode']={},['ps.cycle']={},
        ['ps.weapon']={},['ps.lock']={},['ps.toggle']={},
    },
    mode_order={
        Luopan={'Normal','HoldHP'},
        Idle={'Normal','Defensive','Recovery','PetDT','Refresh'},
        Burst={'Off','On'},
    },
    mode_defaults={Idle='Normal',Burst='Off'},
    destinations={
        {path={'idle','Defensive','Pet'},family='status',sparse=true},
        {path={'idle','Pet','Indi'},family='status',sparse=true},
        {path={'idle','Indi'},family='status',sparse=true},
        {path={'idle','Pet','Refresh'},family='status',sparse=true},
        {path={'engaged','Pet'},family='status',sparse=true},
        {path={'utility','PetHP'},family='utility',sparse=true},
        {path={'utility','LockedEnfeebles'},family='utility',sparse=true},
        {path={'midcast','Elemental','Seidr'},family='action',sparse=true},
        {path={'midcast','Geomancy','BlazeOfGlory'},family='action',sparse=true},
        {path={'precast','FC','Cure'},family='action',sparse=true},
        {path={'precast','JA','Collimated Fervor'},family='action'},
        {path={'precast','JA','Theurgic Focus'},family='action'},
        {path={'precast','JA','Widened Compass'},family='action'},
        {path={'precast','JA','Lasting Emanation'},family='action'},
        {path={'precast','JA','Dematerialize'},family='action'},
        {path={'midcast','Elemental','ObservedBurst'},family='action',sparse=true},


        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'idle','PetDT'},family='status',variant='PetDT'},
        {path={'idle','Pet'},family='status'},
        {path={'engaged'},family='status'},
        {path={'engaged','DW'},family='status',sparse=true},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'precast','FC'},family='action'},
        {path={'precast','FC','Geomancy'},family='action'},
        {path={'precast','FC','Impact'},family='action'},
        {path={'precast','FC','Dispelga'},family='action'},
        {path={'precast','JA','Bolster'},family='action'},
        {path={'precast','JA','Full Circle'},family='action'},
        {path={'precast','JA','Life Cycle'},family='action'},
        {path={'precast','JA','Radial Arcana'},family='action'},
        {path={'precast','JA','Mending Halation'},family='action'},
        {path={'precast','JA','Concentric Pulse'},family='action'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Judgment'},family='ws'},
        {path={'precast','WS','Judgment','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Black Halo'},family='ws'},
        {path={'precast','WS','Hexa Strike'},family='ws'},
        {path={'precast','WS','Exudation'},family='ws'},
        {path={'precast','WS','Flash Nova'},family='ws'},
        {path={'midcast','Geomancy'},family='action'},
        {path={'midcast','Indicolure'},family='action'},
        {path={'midcast','Indicolure','Entrust'},family='action'},
        {path={'midcast','Cure'},family='action'},
        {path={'midcast','Cure','LightDayWeather'},family='action'},
        {path={'midcast','Curaga'},family='action'},
        {path={'midcast','Cursna'},family='action'},
        {path={'midcast','Enhancing'},family='action'},
        {path={'midcast','Enhancing','Duration'},family='action'},
        {path={'midcast','Refresh'},family='action'},
        {path={'midcast','Stoneskin'},family='action'},
        {path={'midcast','Aquaveil'},family='action'},
        {path={'midcast','Enfeebling'},family='action'},
        {path={'midcast','Enfeebling','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Impact'},family='action'},
        {path={'midcast','Dispelga'},family='action'},
        {path={'midcast','Elemental'},family='action'},
        {path={'midcast','Elemental','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Elemental','MagicBurst'},family='action'},
        {path={'midcast','Dark'},family='action'},
        {path={'midcast','DrainAspir'},family='action'},
        {path={'midcast','Stun'},family='action'},
        {path={'buff','Bolster'},family='action'},
        {path={'buff','Blaze of Glory'},family='action'},
        {path={'buff','Ecliptic Attrition'},family='action'},
        {path={'utility','Doom'},family='utility'},
    },
}

local geo_jas={
    ['Bolster']=true,['Full Circle']=true,['Life Cycle']=true,
    ['Radial Arcana']=true,['Mending Halation']=true,['Concentric Pulse']=true,
}

local function has_buff(buffs,id,name)
    if not buffs then return false end
    return buffs[id] or buffs[name] or buffs[name:lower()]
end

function M.action_paths(phase,spell,day_element,weather_element,context)
    if not spell then return end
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
        if phase=='precast' and geo_jas[name] then return {{'precast','JA',name}} end
        return
    end
    if spell.action_type~='Magic' then return end
    local skill=spell.skill
    local buffs=context and context.buffs
    local modes=context and context.modes

    if phase=='precast' then
        if name=='Impact' and (not has_set or has_set({'precast','FC','Impact'})) then
            return {{'precast','FC','Impact'}}
        end
        if name=='Dispelga' and (not has_set or has_set({'precast','FC','Dispelga'})) then
            return {{'precast','FC','Dispelga'}}
        end
        if (skill=='Geomancy' or name:match('^Geo%-') or name:match('^Indi%-'))
            and (not has_set or has_set({'precast','FC','Geomancy'})) then
            return {{'precast','FC','Geomancy'}}
        end
        return {{'precast','FC'}}
    end

    if name:match('^Indi%-') or skill=='Handbell' then
        local base=(not has_set or has_set({'midcast','Indicolure'})) and {'midcast','Indicolure'}
            or {'midcast','Geomancy'}
        local paths={base}
        local target=(context and context.target) or spell.target
        if has_buff(buffs,584,'Entrust') or (target and target.type and target.type~='SELF') then
            paths[#paths+1]={'midcast','Indicolure','Entrust'}
        end
        return paths
    end
    if skill=='Geomancy' or name:match('^Geo%-') then
        local paths={{'midcast','Geomancy'}}
        if has_buff(buffs,513,'Bolster') then paths[#paths+1]={'buff','Bolster'} end
        if has_buff(buffs,569,'Blaze of Glory') then paths[#paths+1]={'buff','Blaze of Glory'} end
        if has_buff(buffs,516,'Ecliptic Attrition') then paths[#paths+1]={'buff','Ecliptic Attrition'} end
        return paths
    end
    if name:match('^Curaga') or name:match('^Cura') then
        if not has_set or has_set({'midcast','Curaga'}) then return {{'midcast','Curaga'}} end
        return {{'midcast','Cure'}}
    end
    if name:match('^Cure') then
        local paths={{'midcast','Cure'}}
        if day_element==light_element or weather_element==light_element then
            paths[#paths+1]={'midcast','Cure','LightDayWeather'}
        end
        return paths
    end
    if name=='Cursna' then return {{'midcast','Cursna'}} end
    if name=='Stoneskin' then return {{'midcast','Stoneskin'}} end
    if name=='Aquaveil' then return {{'midcast','Aquaveil'}} end
    if name:match('^Refresh') then return {{'midcast','Refresh'}} end
    if skill=='Enhancing Magic' then
        if not has_set or has_set({'midcast','Enhancing','Duration'}) then
            return {{'midcast','Enhancing','Duration'}}
        end
        return {{'midcast','Enhancing'}}
    end
    if name=='Impact' then return {{'midcast','Impact'}},'Casting' end
    if name=='Dispelga' then return {{'midcast','Dispelga'}},'Casting' end
    if skill=='Enfeebling Magic' then return {{'midcast','Enfeebling'}},'Casting' end
    if skill=='Elemental Magic' then
        local paths={{'midcast','Elemental'}}
        if modes and modes.Burst=='On' then paths[#paths+1]={'midcast','Elemental','MagicBurst'} end
        return paths,'Casting'
    end
    if name=='Stun' then return {{'midcast','Stun'}},'Casting' end
    if name:match('^Drain') or name:match('^Aspir') then return {{'midcast','DrainAspir'}},'Casting' end
    if skill=='Dark Magic' then return {{'midcast','Dark'}},'Casting' end
end

function M.status_paths(status,context)
    if status==0 or status=='Idle' then
        local mode=context and context.modes and context.modes.Idle or 'Normal'
        local pet=context and context.pet
        local has_set=context and context.has_set
        if mode=='Normal' and pet and pet.isvalid then
            if not has_set or has_set({'idle','Pet'}) then return {{'idle','Pet'}} end
            if has_set({'idle','PetDT'}) then return {{'idle','PetDT'}} end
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
    if phase=='precast' and name:match('^Cure') then add('precast','FC','Cure') end
    if phase~='midcast' then return end
    if name:match('^Geo%-') and has_buff(buffs,569,'Blaze of Glory') then add('midcast','Geomancy','BlazeOfGlory') end
    if spell.skill=='Enfeebling Magic' and ctx.slot_disabled and ctx.slot_disabled('head') then
        add('utility','LockedEnfeebles')
    end
    local mpp=ctx.player.mpp
    local threshold=ctx.settings.features.geo.seidr_mpp
    if spell.skill=='Elemental Magic' and threshold>0 and type(mpp)=='number' and mpp<=threshold then
        add('midcast','Elemental','Seidr')
    end
end

function M.status_overlays(phase,ctx,add)
    local has_pet=ctx.pet and ctx.pet.isvalid
    if phase=='idle' and has_buff(ctx.buffs,612,'Colure Active') then
        if has_pet and ctx.has_set({'idle','Pet','Indi'}) then add('idle','Pet','Indi')
        else add('idle','Indi') end
    end
    if ctx.settings.features.geo.blaze_hold and has_buff(ctx.buffs,569,'Blaze of Glory') then
        add('buff','Blaze of Glory')
        add('midcast','Geomancy','BlazeOfGlory')
    end
    if not has_pet then return end
    if phase=='engaged' then add('engaged','Pet')
    elseif ctx.modes.Idle=='Defensive' then add('idle','Defensive','Pet')
    elseif ctx.modes.Idle=='Refresh' then add('idle','Pet','Refresh') end
    local hpp=ctx.pet.hpp
    if ctx.modes.Luopan=='HoldHP' and type(hpp)=='number' and hpp>ctx.settings.features.geo.pet_hpp_floor then
        add('utility','PetHP')
    end
end

local luopan_jas={
    ['Full Circle']=true,['Life Cycle']=true,['Radial Arcana']=true,['Mending Halation']=true,
    ['Concentric Pulse']=true,['Ecliptic Attrition']=true,['Lasting Emanation']=true,['Dematerialize']=true,
}

local function pet_distance(ctx,env)
    if ctx.pet and type(ctx.pet.distance)=='number' then return ctx.pet.distance end
    local get_mob=env.windower and env.windower.ffxi and env.windower.ffxi.get_mob_by_target
    if type(get_mob)=='function' then
        local mob=get_mob('pet')
        if mob and type(mob.distance)=='number' and mob.distance>=0 then return math.sqrt(mob.distance) end
    end
end

function M.precast_intercept(spell,ctx,env,notify)
    if not (spell and ctx and ctx.settings) then return false end
    local geo=ctx.settings.features.geo
    local name=spell.english or ''
    if geo.entrust_self_guard and spell.action_type=='Magic'
        and (name:match('^Indi%-') or spell.skill=='Handbell')
        and has_buff(ctx.buffs,584,'Entrust') then
        local target=spell.target
        if target and (target.type=='SELF' or (ctx.player and ctx.player.name and target.name==ctx.player.name)) then
            env.cancel_spell()
            if notify then notify('Entrust cannot target yourself. Target a party member.') end
            return true
        end
    end
    if geo.active_luopan_notice and ctx.pet and ctx.pet.isvalid then
        local max_d=geo.pet_max_distance or 50
        local dist=pet_distance(ctx,env)
        local is_geo=spell.action_type=='Magic' and name:match('^Geo%-')
        local is_pet_ja=(spell.action_type=='Ability' or spell.prefix=='/jobability') and luopan_jas[name]
        if (is_geo or is_pet_ja) and dist and max_d>0 and dist>max_d then
            if notify then notify(('Your Luopan is %.0f yalms away (over %d yalms).'):format(dist,max_d)) end
        elseif is_geo then
            if notify then notify('A Luopan is already active. Use Full Circle before casting '..name..'.') end
        end
    end
    return false
end

return M
