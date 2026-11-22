-- DRK: Dark Magic specializations, buff overlays and Caladbolg-specific aftermath.
local M={id=8}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        Idle={'Normal','Defensive','Recovery'},
        Engaged={'Normal','Accuracy','Defensive'},
        Casting={'Normal','MagicAccuracy'},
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
        {path={'precast','WS','Torcleaver'},family='ws'},
        {path={'precast','WS','Torcleaver','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Resolution'},family='ws'},
        {path={'precast','WS','Resolution','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Cross Reaper'},family='ws'},
        {path={'precast','WS','Cross Reaper','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Catastrophe'},family='ws'},
        {path={'precast','WS','Catastrophe','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','FC'},family='action'},
        {path={'precast','JA'},family='action'},
        {path={'precast','JA','Last Resort'},family='action'},
        {path={'precast','JA','Souleater'},family='action'},
        {path={'precast','JA','Scarlet Delirium'},family='action'},
        {path={'precast','JA','Dark Seal'},family='action'},
        {path={'precast','JA','Nether Void'},family='action'},
        {path={'midcast','Drain'},family='action'},
        {path={'midcast','Aspir'},family='action'},
        {path={'midcast','Dread Spikes'},family='action'},
        {path={'midcast','Endark'},family='action'},
        {path={'midcast','Absorb'},family='action'},
        {path={'midcast','Dark'},family='action'},
        {path={'midcast','Dark Seal'},family='action'},
        {path={'midcast','Nether Void'},family='action'},
        {path={'engaged','Last Resort'},family='status'},
        {path={'engaged','Souleater'},family='status'},
        {path={'engaged','Scarlet Delirium'},family='status'},
        {path={'engaged','CaladbolgAM3'},family='status'},
        {path={'midcast','Drain','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Aspir','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Absorb','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Dark','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'utility','Doom'},family='utility'},
    },
}

local spell_sets={['Dread Spikes']='Dread Spikes',Endark='Endark',['Endark II']='Endark'}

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
            local path={'precast','JA',name}
            return {ctx.has_set(path) and path or {'precast','JA'}}
        end
        if spell.action_type=='Magic' then
            return {{'precast','FC'}}
        end
    elseif phase=='midcast' and spell.action_type=='Magic' then
        local family=spell_sets[name] or name:match('^(Drain)') or name:match('^(Aspir)') or name:match('^(Absorb)%-')
        if not family and spell.skill=='Dark Magic' then family='Dark' end
        if not family then return end
        local paths={{'midcast',family}}
        if spell.skill=='Dark Magic' then
            if (ctx.buffs['Dark Seal'] or ctx.buffs['dark seal']) then paths[#paths+1]={'midcast','Dark Seal'} end
            if (ctx.buffs['Nether Void'] or ctx.buffs['nether void']) then paths[#paths+1]={'midcast','Nether Void'} end
        end
        return paths,'Casting'
    end
end

function M.status_paths(status,ctx)
    if status==0 or status=='Idle' then return {{'idle'}} end
    if status~=1 and status~='Engaged' then return end
    local paths={{'engaged'}}
    for _,buff in ipairs({'Last Resort','Souleater','Scarlet Delirium'}) do
        if ctx.buffs[buff] or ctx.buffs[buff:lower()] then paths[#paths+1]={'engaged',buff} end
    end
    if ctx.equipment.main=='Caladbolg' and (ctx.buffs[272] or (ctx.buffs['Aftermath: Lv.3'] or ctx.buffs['aftermath: lv.3'])) then
        paths[#paths+1]={'engaged','CaladbolgAM3'}
    end
    return paths
end

return M
