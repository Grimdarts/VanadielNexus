-- PLD: HP-preserving Fast Cast, shield selection and spell-specific enmity/SIRD routes.
local M={id=7}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        ExtraDefense={'Off','Knockback','MP','MPKnockback'},
        CureCheat={'Off','Latch'},
        Idle={'Normal','Defensive','Recovery'},
        Engaged={'Tank','Damage','Accuracy','Defensive'},
        Casting={'Normal','SIRD'},
        Shield={'Unset','Ochain','Aegis','Srivatsa','Duban','Priwen'},
    },
    mode_defaults={Engaged='Tank'},
    destinations={
        {path={'precast','FC','Enhancing'},family='action',sparse=true},
        {path={'midcast','Enmity'},family='action',sparse=true},
        {path={'midcast','BlueMagic'},family='action',sparse=true},
        {path={'midcast','Cocoon'},family='action',sparse=true},
        {path={'midcast','Utsusemi'},family='action',sparse=true},
        {path={'midcast','Cure','Self','MaxHP'},family='action',sparse=true},
        {path={'midcast','Phalanx','SIRD'},family='action',sparse=true},
        {path={'midcast','Protect'},family='action',sparse=true},
        {path={'midcast','FastRecast'},family='action',sparse=true},
        {path={'idle','MaxHP'},family='status',sparse=true},
        {path={'idle','Shield','Priwen'},family='status',sparse=true},
        {path={'engaged','MaxHP'},family='status',sparse=true},
        {path={'utility','Cover'},family='utility',sparse=true},
        {path={'utility','Rampart'},family='utility',sparse=true},
        {path={'utility','FallbackShield'},family='utility',sparse=true},
        {path={'utility','Knockback'},family='utility',sparse=true},
        {path={'utility','MP'},family='utility',sparse=true},
        {path={'utility','MPKnockback'},family='utility',sparse=true},
        {path={'precast','WS','Chant du Cygne'},family='ws'},
        {path={'precast','WS','Sanguine Blade'},family='ws'},
        {path={'precast','WS','Knights of Round'},family='ws'},
        {path={'precast','WS','Imperator'},family='ws'},
        {path={'precast','WS','Realmrazer'},family='ws'},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'engaged'},family='status'},
        {path={'engaged','Tank'},family='status',variant='Tank'},
        {path={'engaged','Damage'},family='status',variant='Damage'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Savage Blade'},family='ws'},
        {path={'precast','WS','Savage Blade','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Atonement'},family='ws'},
        {path={'precast','WS','Atonement','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Requiescat'},family='ws'},
        {path={'precast','WS','Requiescat','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','FC'},family='action'},
        {path={'precast','FC','HP'},family='action'},
        {path={'precast','JA'},family='action'},
        {path={'precast','JA','Enmity'},family='action'},
        {path={'precast','JA','Sentinel'},family='action'},
        {path={'precast','JA','Rampart'},family='action'},
        {path={'precast','JA','Shield Bash'},family='action'},
        {path={'precast','JA','Chivalry'},family='action'},
        {path={'precast','JA','Fealty'},family='action'},
        {path={'precast','JA','Holy Circle'},family='action'},
        {path={'precast','JA','Invincible'},family='action'},
        {path={'precast','JA','Palisade'},family='action'},
        {path={'precast','JA','Majesty'},family='action'},
        {path={'precast','JA','Provoke'},family='action'},
        {path={'midcast','Cure'},family='action'},
        {path={'midcast','Cure','Self'},family='action'},
        {path={'midcast','Cure','Other'},family='action'},
        {path={'midcast','SIRD'},family='action'},
        {path={'midcast','Phalanx'},family='action'},
        {path={'midcast','Flash'},family='action'},
        {path={'midcast','Reprisal'},family='action'},
        {path={'midcast','Crusade'},family='action'},
        {path={'midcast','Enhancing'},family='action'},
        {path={'idle','Shield','Ochain'},family='status'},
        {path={'idle','Shield','Aegis'},family='status'},
        {path={'idle','Shield','Srivatsa'},family='status'},
        {path={'idle','Shield','Duban'},family='status'},
        {path={'utility','Doom'},family='utility'},
    },
}

local enmity={Sentinel=true,Rampart=true,['Shield Bash']=true,Provoke=true,Palisade=true,Invincible=true}
local spell_sets={Phalanx='Phalanx',['Phalanx II']='Phalanx',Flash='Flash',Reprisal='Reprisal',Crusade='Crusade'}
local blue_enmity={Jettatura=true,['Blank Gaze']=true,['Geist Wall']=true,['Sheep Song']=true,Soporific=true}
-- Prime Shield (Stage 1) and Stage 2 Duban carry the HP drain ("Slowly devours your soul"); Stages 3-5 do not.
local duban_draining={[26491]=true,[26492]=true}
local latch_until
local duban_fallback_active

local function skip_sird(ctx)
    local pld=ctx.settings and ctx.settings.features and ctx.settings.features.pld
    return pld and pld.rampart_sird_merits and (ctx.buffs[623] or ctx.buffs.rampart or ctx.buffs.Rampart)
end

local function is_self_target(ctx)
    return ctx.target and (ctx.target.type=='SELF' or (ctx.target.id and ctx.target.id==ctx.player.id))
end

function M.reset()
    latch_until=nil
    duban_fallback_active=nil
end

function M.tick(now)
    if latch_until and now>=latch_until then
        latch_until=nil
        return true
    end
end

function M.aftercast(spell,ctx)
    if not spell or spell.interrupted or spell.action_type~='Magic' then return end
    local name=spell.english or ''
    if not name:match('^Cure ?[IV]*$') then return end
    if ctx.modes.CureCheat~='Latch' or not is_self_target(ctx) then return end
    local seconds=ctx.settings and ctx.settings.features and ctx.settings.features.pld
        and ctx.settings.features.pld.latch_seconds or 0
    if seconds>0 and ctx.now then latch_until=ctx.now()+seconds end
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

            return paths,'WS'
        end
        if spell.action_type=='Ability' or spell.prefix=='/jobability' then
            local named={'precast','JA',name}
            if ctx.has_set(named) then return {named} end
            if enmity[name] and ctx.has_set({'precast','JA','Enmity'}) then
                return {{'precast','JA','Enmity'}}
            end
            return {{'precast','JA'}}
        end
        if spell.action_type=='Magic' then
            if ctx.has_set({'precast','FC','HP'}) then return {{'precast','FC','HP'}} end
            return {{'precast','FC'}}
        end
    elseif phase=='midcast' and spell.action_type=='Magic' then
        local family=spell_sets[name]
        if name:match('^Cure ?[IV]*$') then family='Cure' end
        if not family and blue_enmity[name] then family='Enmity' end
        if not family and spell.skill=='Enhancing Magic' then family='Enhancing' end
        local sird=ctx.modes.Casting=='SIRD' and not skip_sird(ctx)
        if not family then
            if sird then return {{'midcast','SIRD'}} end
            return
        end
        local paths={{'midcast',family}}
        if family=='Cure' then
            paths[#paths+1]={'midcast','Cure',is_self_target(ctx) and 'Self' or 'Other'}
        end
        if sird then paths[#paths+1]={'midcast','SIRD'} end
        if skip_sird(ctx) then return paths,false end
        return paths
    end
end

function M.status_paths(status,ctx)
    local base
    if status==0 or status=='Idle' then base='idle' end
    if status==1 or status=='Engaged' then base='engaged' end
    if not base then return end
    local paths={{base}}
    if ctx and ctx.modes.Shield~='Unset' then paths[#paths+1]={'idle','Shield',ctx.modes.Shield} end
    return paths
end

function M.action_overlays(phase,spell,ctx,add)
    local name,buffs=spell.english or '',ctx.buffs
    if spell.action_type~='Magic' then return end
    if phase=='precast' and spell.skill=='Enhancing Magic' then add('precast','FC','Enhancing') end
    if phase~='midcast' then return end
    if name=='Cocoon' then add('midcast','BlueMagic'); add('midcast','Cocoon')
    elseif name:match('^Utsusemi') then add('midcast','Utsusemi')
    elseif name:match('^Protect') then add('midcast','Protect')
    elseif name:match('^Phalanx') and ctx.modes.Casting=='SIRD' and not skip_sird(ctx) then add('midcast','Phalanx','SIRD')
    elseif name:match('^Cure') and ctx.modes.CureCheat=='Latch'
        and spell.target and spell.target.type=='SELF' then add('midcast','Cure','Self','MaxHP') end
end

function M.status_overlays(phase,ctx,add)
    local mode=ctx.modes.ExtraDefense
    if mode and mode~='Off' then add('utility',mode) end
    if ctx.buffs.cover then add('utility','Cover') end
    if ctx.buffs.rampart then add('utility','Rampart') end
    if latch_until then
        if ctx.modes.CureCheat=='Latch' and ctx.now and ctx.now()<latch_until then
            if phase=='idle' or phase=='engaged' then add(phase,'MaxHP') end
        else
            latch_until=nil
        end
    end
    local pld=ctx.settings and ctx.settings.features and ctx.settings.features.pld
    local floor=pld and pld.duban_fallback_hp or 0
    local hpp=ctx.player and ctx.player.hpp
    if floor>0 and type(hpp)=='number' and hpp<=floor and ctx.has_set({'utility','FallbackShield'}) then
        local sub_id=ctx.equipped_item_id and ctx.equipped_item_id('sub')
        if duban_draining[sub_id]
            or (duban_fallback_active and (ctx.modes.Shield=='Duban' or ctx.modes.Shield=='Unset')) then
            duban_fallback_active=true
            add('utility','FallbackShield')
        else
            duban_fallback_active=nil
        end
    else
        duban_fallback_active=nil
    end
end

return M
