-- THF: Treasure Hunter tagging follows confirmed player hits and the current target.
local M={id=6}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        Idle={'Normal','Defensive','Recovery'},
        Engaged={'Normal','Accuracy','Defensive'},
        TH={'None','Tag','Fulltime'},
    },
    destinations={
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

local tagged={}
local result_categories={[1]=true,[2]=true,[3]=true,[4]=true,[6]=true,[14]=true}
local function enemy(mob)
    return mob and mob.id and (mob.type=='MONSTER' or mob.spawn_type==16)
end
local action_results={[1]=true,[2]=true,[67]=true,[77]=true,[157]=true,[185]=true,[197]=true,
    [252]=true,[264]=true,[265]=true,[267]=true,[268]=true,[280]=true,[281]=true,[309]=true,
    [317]=true,[352]=true,[353]=true,[576]=true,[577]=true}
local defeat={[6]=true,[20]=true,[113]=true,[406]=true,[605]=true,[646]=true}

function M.reset() tagged={} end

local function on_action(ctx,action)
    if not action or not ctx.player.id or action.actor_id~=ctx.player.id or ctx.modes.TH=='None'
        or not ctx.has_set({'utility','TH'}) then return end
    if not result_categories[action.category] then return end
    local current=ctx.current_target
    local changed=false
    for _,target in ipairs(action.targets or {}) do
        if target.id and not tagged[target.id] then
            local mob=ctx.mob_by_id and ctx.mob_by_id(target.id)
            if enemy(mob) or (enemy(current) and current.id==target.id) then
                for _,result in ipairs(target.actions or {}) do
                    if action_results[result.message] then
                        tagged[target.id]=true
                        if current and current.id==target.id then changed=true end
                        break
                    end
                end
            end
        end
    end
    return changed
end

M.events={
    ['action']=on_action,
    ['action message']=function(_,_,target,_,_,message)
        if defeat[message] then tagged[target]=nil end
    end,
    ['target change']=function(ctx) return ctx.modes.TH=='Tag' and ctx.has_set({'utility','TH'}) end,
    ['zone change']=function() M.reset() end,
}

local function add_tag(paths,ctx,target)
    if not enemy(target) then return paths end
    local mode=ctx.modes.TH
    if mode=='Fulltime' or mode=='Tag' and not tagged[target.id] then paths[#paths+1]={'utility','TH'} end
    return paths
end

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
            return add_tag(paths,ctx,ctx.target),'WS'
        end
        if spell.action_type=='Ability' or spell.prefix=='/jobability' then
            local ja={'precast','JA',name}
            return add_tag({ctx.has_set(ja) and ja or {'precast','JA'}},ctx,ctx.target)
        end
        if spell.action_type=='Magic' then return {{'precast','FC'}} end
        if spell.action_type=='Ranged Attack' or spell.type=='Ranged Attack' or spell.prefix=='/range' then
            return add_tag({{'precast','RA'}},ctx,ctx.target)
        end
    elseif phase=='midcast' and spell.action_type=='Magic' and enemy(ctx.target) then
        return add_tag({{'midcast','Enmity'}},ctx,ctx.target)
    end
end

function M.status_paths(status,ctx)
    if status==0 or status=='Idle' then return {{'idle'}} end
    if status~=1 and status~='Engaged' then return end
    local paths={{'engaged'}}
    add_attack_buffs(paths,{'engaged'},ctx)
    if ctx.modes.TH=='Fulltime' then paths[#paths+1]={'utility','TH'}; return paths end
    return add_tag(paths,ctx,ctx.current_target)
end

return M
