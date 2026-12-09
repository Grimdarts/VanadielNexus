-- DNC: Waltz targets, steps, sambas and jigs. Shared protections cancel Sneak for a requested Spectral Jig.
local M={id=19}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        AltStep={'Box Step','Quickstep','Stutter Step','Feather Step'},
        MainStep={'Quickstep','Box Step','Stutter Step','Feather Step'},
        Idle={'Normal','Defensive','Recovery'},
        Engaged={'Normal','Accuracy','Defensive','LowHaste'},
    },
    destinations={
        {path={'utility','SaberDance'},family='utility',sparse=true},
        {path={'utility','FanDance'},family='utility',sparse=true},
        {path={'utility','ClosedPosition'},family='utility',sparse=true},
        {path={'utility','ClimacticFlourish'},family='utility',sparse=true},
        {path={'precast','JA','Contradance'},family='action'},
        {path={'precast','JA','Grand Pas'},family='action'},
        {path={'precast','JA','No Foot Rise'},family='action'},
        {path={'precast','JA','Trance'},family='action'},
        {path={'precast','JA','Reverse Flourish'},family='action'},
        {path={'precast','JA','Animated Flourish'},family='action'},
        {path={'precast','JA','Violent Flourish'},family='action'},
        {path={'precast','JA','Desperate Flourish'},family='action'},
        {path={'precast','JA','Wild Flourish'},family='action'},
        {path={'precast','JA','Feather Step'},family='action'},
        {path={'precast','JA','Presto'},family='action'},
        {path={'precast','JA','Waltz','Safe'},family='action',sparse=true},
        {path={'precast','JA','Healing Waltz','Self'},family='action',sparse=true},
        {path={'precast','WS','Skillchain'},family='ws',sparse=true},
        {path={'precast','WS','Aeolian Edge'},family='ws'},
        {path={'precast','WS','Shark Bite'},family='ws'},
        {path={'precast','WS','Dancing Edge'},family='ws'},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'engaged'},family='status'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'engaged','LowHaste'},family='status',variant='LowHaste'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Rudra\'s Storm'},family='ws'},
        {path={'precast','WS','Rudra\'s Storm','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Pyrrhic Kleos'},family='ws'},
        {path={'precast','WS','Pyrrhic Kleos','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Evisceration'},family='ws'},
        {path={'precast','WS','Evisceration','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','FC'},family='action'},
        {path={'precast','JA'},family='action'},
        {path={'precast','JA','Waltz'},family='action'},
        {path={'precast','JA','Waltz','Self'},family='action'},
        {path={'precast','JA','Waltz','Other'},family='action'},
        {path={'precast','JA','Step'},family='action'},
        {path={'precast','JA','Samba'},family='action'},
        {path={'precast','JA','Jig'},family='action'},
        {path={'precast','JA','Jig','Spectral Jig'},family='action'},
        {path={'precast','JA','Jig','Chocobo Jig'},family='action'},
        {path={'precast','JA','Climactic Flourish'},family='action'},
        {path={'precast','JA','Striking Flourish'},family='action'},
        {path={'precast','JA','Building Flourish'},family='action'},
        {path={'precast','JA','Ternary Flourish'},family='action'},
        {path={'precast','WS','Climactic Flourish'},family='ws'},
        {path={'precast','WS','Striking Flourish'},family='ws'},
        {path={'precast','WS','Building Flourish'},family='ws'},
        {path={'precast','WS','Ternary Flourish'},family='ws'},
        {path={'utility','Doom'},family='utility'},
    },
}

local flourishes={'Climactic Flourish','Striking Flourish','Building Flourish','Ternary Flourish'}
local wild_flourish_until

local function building_active(buffs)
    return buffs and (buffs[375] or buffs['Building Flourish'] or buffs['building flourish'])
end

function M.reset()
    wild_flourish_until=nil
end

function M.precast_intercept(spell,ctx,env,notify)
    local dnc=ctx and ctx.settings and ctx.settings.features and ctx.settings.features.dnc
    if not (dnc and dnc.waltz_full_hp_guard and spell) then return end
    local name=spell.english or ''
    if not name:match('^Curing Waltz') then return end
    local target=ctx.target or spell.target
    local is_self=target and (target.type=='SELF' or (target.id and ctx.player and target.id==ctx.player.id))
    local hpp=is_self and (ctx.player and ctx.player.hpp or (target and target.hpp)) or (target and target.hpp)
    if type(hpp)=='number' and hpp>=100 then
        if env and env.cancel_spell then env.cancel_spell() end
        if notify then notify('Curing Waltz blocked: target is already at 100% HP.') end
        return true
    end
end

function M.aftercast(spell,ctx)
    if not spell or spell.interrupted then return end
    local name=spell.english or ''
    if name=='Wild Flourish' and ctx and ctx.now then
        wild_flourish_until=ctx.now()+10
    elseif spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill' then
        wild_flourish_until=nil
    end
end

function M.action_paths(phase,spell,day,weather,ctx)
    if not spell then return end
    local name=spell.english or ''
    if phase=='precast' then
        if spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill' then
            local named={'precast','WS',name}
            local base=(ctx.has_set(named) or (ctx.modes.WS=='Accuracy'
                and ctx.has_set({'precast','WS',name,'Accuracy'}))) and named or {'precast','WS'}
            local paths={base}
            for _,name in ipairs(flourishes) do
                if ctx.buffs[name] or ctx.buffs[name:lower()] then paths[#paths+1]={'precast','WS',name} end
            end
            return paths,'WS'
        end
        if spell.action_type=='Ability' or spell.prefix=='/jobability' then
            if spell.type=='Waltz' or name:match(' Waltz') then
                local target=ctx.target
                local self=target and (target.type=='SELF' or (target.id and target.id==ctx.player.id))
                return {{'precast','JA','Waltz'},{'precast','JA','Waltz',self and 'Self' or 'Other'}}
            end
            if spell.type=='Step' or name:match(' Step$') then return {{'precast','JA','Step'}} end
            if spell.type=='Samba' or name:match(' Samba') then return {{'precast','JA','Samba'}} end
            if spell.type=='Jig' or name:match(' Jig') then
                local jig=name=='Chocobo Jig II' and 'Chocobo Jig' or name
                return {{'precast','JA','Jig'},{'precast','JA','Jig',jig}}
            end
            local path={'precast','JA',name}
            return {ctx.has_set(path) and path or {'precast','JA'}}
        end
        if spell.action_type=='Magic' then
            return {{'precast','FC'}}
        end
    end
end

function M.status_paths(status)
    if status==0 or status=='Idle' then return {{'idle'}} end
    if status==1 or status=='Engaged' then return {{'engaged'}} end
end

function M.action_overlays(phase,spell,ctx,add)
    local name,buffs=spell.english or '',ctx.buffs
    if phase~='precast' then return end
    if name=='Healing Waltz' and spell.target and spell.target.type=='SELF' then
        add('precast','JA','Healing Waltz','Self')
    end
    if (spell.type=='Waltz' or name:match(' Waltz')) and ctx.player and type(ctx.player.hpp)=='number'
        and ctx.player.hpp<=50 then
        add('precast','JA','Waltz','Safe')
    end
    if spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill' then
        local wild_armed=wild_flourish_until and ctx.now and ctx.now()<wild_flourish_until
        if building_active(buffs) or wild_armed then
            add('precast','WS','Skillchain')
        end
    end
end

function M.status_overlays(phase,ctx,add)
    for _,buff in ipairs({{'saber dance','SaberDance'},{'fan dance','FanDance'},
        {'climactic flourish','ClimacticFlourish'}}) do
        if ctx.buffs[buff[1]] then add('utility',buff[2]) end
    end
    if phase=='engaged' and ctx.settings.features.dnc.closed_position then add('utility','ClosedPosition') end
end

return M
