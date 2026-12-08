-- WAR: single-wield Fencer, weapon style, and buff-aware melee routes.
local M={id=1}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    mode_order={
        Idle={'Normal','Defensive','Recovery'},
        Engaged={'Normal','Accuracy','Defensive','SubtleDD','SubtleTank','PDL','Crit'},
        Weapon={'Unset','Greataxe','Sword','Polearm','Club'},
    },
    destinations={
        {path={'precast','JA','Defender'},family='action'},
        {path={'precast','JA','Retaliation'},family='action'},
        {path={'precast','JA','Restraint'},family='action'},
        {path={'precast','JA',"Warrior's Charge"},family='action'},
        {path={'precast','JA','Brazen Rush'},family='action'},
        {path={'precast','WS','Mighty Strikes'},family='ws'},
        {path={'precast','WS',"Warrior's Charge"},family='ws'},
        {path={'precast','WS','Brazen Rush'},family='ws'},
        {path={'precast','WS','Mighty Charge'},family='ws'},
        {path={'precast','WS','Fimbulvetr'},family='ws'},
        {path={'precast','WS','Disaster'},family='ws'},
        {path={'precast','WS','Steel Cyclone'},family='ws'},
        {path={'precast','WS','Full Break'},family='ws'},
        {path={'precast','WS','Armor Break'},family='ws'},
        {path={'precast','WS','Cloudsplitter'},family='ws'},
        {path={'precast','WS','Decimation'},family='ws'},
        {path={'precast','WS','Black Halo'},family='ws'},
        {path={'precast','WS','Stardiver'},family='ws'},
        {path={'engaged','DualWield'},family='status',sparse=true},
        {path={'engaged','TwoHanded'},family='status',sparse=true},
        {path={'engaged','Fencer'},family='status',sparse=true},
        {path={'engaged','SubtleDD'},family='status',sparse=true},
        {path={'engaged','SubtleTank'},family='status',sparse=true},
        {path={'engaged','PDL'},family='status',sparse=true},
        {path={'engaged','Crit'},family='status',sparse=true},
        {path={'engaged',"Warrior's Charge"},family='status',sparse=true},
        {path={'engaged','Mighty Strikes'},family='status',sparse=true},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'engaged'},family='status'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Upheaval'},family='ws'},
        {path={'precast','WS','Upheaval','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Ukko\'s Fury'},family='ws'},
        {path={'precast','WS','Ukko\'s Fury','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Savage Blade'},family='ws'},
        {path={'precast','WS','Savage Blade','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Impulse Drive'},family='ws'},
        {path={'precast','WS','Impulse Drive','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Judgment'},family='ws'},
        {path={'precast','WS','Judgment','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','FC'},family='action'},
        {path={'precast','JA'},family='action'},
        {path={'precast','JA','Warcry'},family='action'},
        {path={'precast','JA','Berserk'},family='action'},
        {path={'precast','JA','Aggressor'},family='action'},
        {path={'precast','JA','Blood Rage'},family='action'},
        {path={'precast','JA','Tomahawk'},family='action'},
        {path={'precast','JA','Provoke'},family='action'},
        {path={'precast','JA','Mighty Strikes'},family='action'},
        {path={'precast','WS','Fencer'},family='ws'},
        {path={'engaged','Weapon','Greataxe'},family='status'},
        {path={'engaged','Weapon','Sword'},family='status'},
        {path={'engaged','Weapon','Polearm'},family='status'},
        {path={'engaged','Weapon','Club'},family='status'},
        {path={'engaged','Restraint'},family='status'},
        {path={'engaged','Retaliation'},family='status'},
        {path={'utility','Doom'},family='utility'},
    },
}

-- Windower resource skill IDs for dagger, sword, axe, katana, and club; and 2H weapons.
local single_hand={[2]=true,[3]=true,[5]=true,[9]=true,[11]=true}
local two_hand={[4]=true,[6]=true,[7]=true,[8]=true,[10]=true,[12]=true}

local function fencer(ctx)
    if not ctx.equipped_resource then return false end
    local main=ctx.equipped_resource('main')
    if not main or not single_hand[main.skill] then return false end
    local sub=ctx.equipment.sub
    if not sub or sub=='' or sub=='empty' then return true end
    local offhand=ctx.equipped_resource('sub')
    return offhand and offhand.shield_size and offhand.shield_size>0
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
            if ctx.has_set({'precast','WS','Fencer'}) and fencer(ctx) then paths[#paths+1]={'precast','WS','Fencer'} end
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
    if ctx.modes.Weapon~='Unset' then paths[#paths+1]={'engaged','Weapon',ctx.modes.Weapon} end
    if (ctx.buffs['Restraint'] or ctx.buffs['restraint']) then paths[#paths+1]={'engaged','Restraint'} end
    if (ctx.buffs['Retaliation'] or ctx.buffs['retaliation']) then paths[#paths+1]={'engaged','Retaliation'} end
    return paths
end

function M.action_overlays(phase,spell,ctx,add)
    local name,buffs=spell.english or '',ctx.buffs
    if phase~='precast' or (spell.type~='WeaponSkill' and spell.prefix~='/weaponskill') then return end
    if buffs["warrior's charge"] then add('precast','WS',"Warrior's Charge") end
    if buffs['brazen rush'] then add('precast','WS','Brazen Rush') end
    if buffs['mighty strikes'] then add('precast','WS','Mighty Strikes') end
    if buffs["warrior's charge"] and buffs['mighty strikes'] then add('precast','WS','Mighty Charge') end
end

function M.status_overlays(phase,ctx,add)
    if phase~='engaged' then return end
    local main=ctx.equipped_resource and ctx.equipped_resource('main')
    if main then
        if two_hand[main.skill] then
            add('engaged','TwoHanded')
        elseif single_hand[main.skill] then
            local sub=ctx.equipment and ctx.equipment.sub
            local offhand=(sub and sub~='' and sub~='empty') and ctx.equipped_resource('sub') or nil
            if not sub or sub=='' or sub=='empty' or (offhand and offhand.shield_size and offhand.shield_size>0) then
                add('engaged','Fencer')
            elseif offhand and single_hand[offhand.skill] then
                add('engaged','DualWield')
            end
        end
    end
    if ctx.buffs["warrior's charge"] then add('engaged',"Warrior's Charge") end
    if ctx.buffs['mighty strikes'] then add('engaged','Mighty Strikes') end
end

return M
