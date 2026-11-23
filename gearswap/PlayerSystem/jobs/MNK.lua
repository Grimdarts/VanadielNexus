-- MNK: hand-to-hand and kick routes with Impetus and Footwork after the selected mode.
local M={id=2}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        Idle={'Normal','Defensive','Recovery'},
        Engaged={'Normal','Accuracy','Defensive','SubtleBlow'},
    },
    destinations={
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'engaged'},family='status'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'engaged','SubtleBlow'},family='status',variant='SubtleBlow'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Victory Smite'},family='ws'},
        {path={'precast','WS','Victory Smite','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Howling Fist'},family='ws'},
        {path={'precast','WS','Howling Fist','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Dragon Kick'},family='ws'},
        {path={'precast','WS','Dragon Kick','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Tornado Kick'},family='ws'},
        {path={'precast','WS','Tornado Kick','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Shijin Spiral'},family='ws'},
        {path={'precast','WS','Shijin Spiral','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','FC'},family='action'},
        {path={'precast','JA'},family='action'},
        {path={'precast','JA','Chakra'},family='action'},
        {path={'precast','JA','Boost'},family='action'},
        {path={'precast','JA','Dodge'},family='action'},
        {path={'precast','JA','Focus'},family='action'},
        {path={'precast','JA','Mantra'},family='action'},
        {path={'precast','JA','Chi Blast'},family='action'},
        {path={'precast','JA','Footwork'},family='action'},
        {path={'precast','JA','Impetus'},family='action'},
        {path={'engaged','Impetus'},family='status'},
        {path={'engaged','Footwork'},family='status'},
        {path={'precast','WS','Impetus'},family='ws'},
        {path={'precast','WS','Footwork'},family='ws'},
        {path={'utility','Doom'},family='utility'},
    },
}

local kick_ws={['Tornado Kick']=true,['Dragon Kick']=true}

function M.action_paths(phase,spell,day,weather,ctx)
    if not spell then return end
    local name=spell.english or ''
    if phase=='precast' then
        if spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill' then
            local named={'precast','WS',name}
            local base=(ctx.has_set(named) or (ctx.modes.WS=='Accuracy'
                and ctx.has_set({'precast','WS',name,'Accuracy'}))) and named or {'precast','WS'}
            local paths={base}
            if (ctx.buffs['Impetus'] or ctx.buffs['impetus']) then paths[#paths+1]={'precast','WS','Impetus'} end
            if kick_ws[name] and (ctx.buffs['Footwork'] or ctx.buffs['footwork']) then paths[#paths+1]={'precast','WS','Footwork'} end
            return paths,'WS'
        end
        if spell.action_type=='Ability' or spell.prefix=='/jobability' then
            local path={'precast','JA',name}
            return {ctx.has_set(path) and path or {'precast','JA'}}
        end
        if spell.action_type=='Magic' then
            return {{'precast','FC'}}
        end
    end
end

function M.status_paths(status,ctx)
    if status==0 or status=='Idle' then return {{'idle'}} end
    if status~=1 and status~='Engaged' then return end
    local paths={{'engaged'}}
    if (ctx.buffs['Impetus'] or ctx.buffs['impetus']) then paths[#paths+1]={'engaged','Impetus'} end
    if (ctx.buffs['Footwork'] or ctx.buffs['footwork']) then paths[#paths+1]={'engaged','Footwork'} end
    return paths
end

return M
