-- THF: Treasure Hunter tagging follows confirmed player hits and the current target.
local M={id=6}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        WS={'Normal','Accuracy','AttackCapped'},
        Idle={'Normal','Defensive','Recovery'},
        Engaged={'Normal','Accuracy','Defensive'},
        TH={'None','Tag','Fulltime','SATA'},
    },
    destinations={
        {path={'engaged','Ambush'},family='status',sparse=true},
        {path={'engaged','Feint'},family='status',sparse=true},
        {path={'engaged','Conspirator'},family='status',sparse=true},
        {path={'precast','WS','Critical'},family='ws'},
        {path={'precast','WS','AttackCapped'},family='ws'},
        {path={'midcast','RA'},family='action',sparse=true},
        {path={'precast','JA','Waltz'},family='action'},
        {path={'precast','JA','Step'},family='action'},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'engaged'},family='status'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Rudra\'s Storm'},family='ws'},
        {path={'precast','WS','Rudra\'s Storm','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Evisceration'},family='ws'},
        {path={'precast','WS','Evisceration','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Mandalic Stab'},family='ws'},
        {path={'precast','WS','Mandalic Stab','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Savage Blade'},family='ws'},
        {path={'precast','WS','Savage Blade','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Aeolian Edge'},family='ws'},
        {path={'precast','WS','Aeolian Edge','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','FC'},family='action'},
        {path={'precast','RA'},family='action'},
        {path={'precast','JA'},family='action'},
        {path={'precast','JA','Feint'},family='action'},
        {path={'precast','JA','Accomplice'},family='action'},
        {path={'precast','JA','Collaborator'},family='action'},
        {path={'precast','JA','Despoil'},family='action'},
        {path={'precast','JA','Flee'},family='action'},
        {path={'precast','JA','Sneak Attack'},family='action'},
        {path={'precast','JA','Trick Attack'},family='action'},
        {path={'engaged','Sneak Attack'},family='status'},
        {path={'engaged','Trick Attack'},family='status'},
        {path={'precast','WS','Sneak Attack'},family='ws'},
        {path={'precast','WS','Trick Attack'},family='ws'},
        {path={'midcast','Enmity'},family='action'},
        {path={'utility','TH'},family='utility'},
        {path={'utility','Doom'},family='utility'},
    },
}

local function add_attack_buffs(paths,base,ctx)
    for _,buff in ipairs({'Sneak Attack','Trick Attack'}) do
        if ctx.buffs[buff] or ctx.buffs[buff:lower()] then
            paths[#paths+1]={unpack(base)}
            table.insert(paths[#paths],buff)
        end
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
            add_attack_buffs(paths,{'precast','WS'},ctx)
            return paths,'WS'
        end
        if spell.action_type=='Ability' or spell.prefix=='/jobability' then
            local ja={'precast','JA',name}
            return {ctx.has_set(ja) and ja or {'precast','JA'}}
        end
        if spell.action_type=='Magic' then return {{'precast','FC'}} end
        if spell.action_type=='Ranged Attack' or spell.type=='Ranged Attack' or spell.prefix=='/range' then
            return {{'precast','RA'}}
        end
    elseif phase=='midcast' and spell.action_type=='Magic' and ctx.target
        and (ctx.target.type=='MONSTER' or ctx.target.spawn_type==16) then
        return {{'midcast','Enmity'}}
    end
end

function M.status_paths(status,ctx)
    if status==0 or status=='Idle' then return {{'idle'}} end
    if status~=1 and status~='Engaged' then return end
    local paths={{'engaged'}}
    add_attack_buffs(paths,{'engaged'},ctx)
    return paths
end

function M.action_overlays(phase,spell,ctx,add)
    local name,buffs=spell.english or '',ctx.buffs
    if phase=='precast' and name:match('Waltz') then add('precast','JA','Waltz')
    elseif phase=='precast' and (name:match('Step$') or name=='Quickstep') then add('precast','JA','Step')
    elseif phase=='midcast' and (spell.action_type=='Ranged Attack' or spell.prefix=='/range') then add('midcast','RA') end
end

function M.status_overlays(phase,ctx,add)
    if phase~='engaged' then return end
    if ctx.buffs.feint then add('engaged','Feint') end
    if ctx.buffs.conspirator then add('engaged','Conspirator') end
end

return M
