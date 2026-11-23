-- PLD: HP-preserving Fast Cast, shield selection and spell-specific enmity/SIRD routes.
local M={id=7}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        Idle={'Normal','Defensive','Recovery'},
        Engaged={'Tank','Damage','Accuracy','Defensive'},
        Casting={'Normal','SIRD'},
        Shield={'Unset','Ochain','Aegis','Srivatsa','Duban'},
    },
    mode_defaults={Engaged='Tank'},
    destinations={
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
        if not family and spell.skill=='Enhancing Magic' then family='Enhancing' end
        local paths={family and {'midcast',family} or {'midcast','SIRD'}}
        if family=='Cure' then
            local is_self=ctx.target and (ctx.target.type=='SELF' or (ctx.target.id and ctx.target.id==ctx.player.id))
            paths[#paths+1]={'midcast','Cure',is_self and 'Self' or 'Other'}
        end
        if family and ctx.modes.Casting=='SIRD' then paths[#paths+1]={'midcast','SIRD'} end
        if family or ctx.modes.Casting=='SIRD' then return paths end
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

return M
