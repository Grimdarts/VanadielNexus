-- Wave 2 BLM routes: Free/MAcc/Spaekona casting, MagicBurst, Elemental/Death Weather, Death, Mana Wall, Elemental Debuffs.
local M={id=4}
local dark_element=7

local element_names={Fire=0,Ice=1,Wind=2,Earth=3,Lightning=4,Thunder=4,Water=5,Light=6,Dark=7}
local spell_elements={
    Fire=0,Firaga=0,Firaja=0,Flare=0,Pyro=0,Burn=0,
    Blizzard=1,Blizzaga=1,Blizzaja=1,Freeze=1,Choke=2,
    Aero=2,Aeroga=2,Aeroja=2,Tornado=2,
    Stone=3,Stonega=3,Stoneja=3,Quake=3,Rasp=3,
    Thunder=4,Thundaga=4,Thundaja=4,Burst=4,Shock=4,
    Water=5,Waterga=5,Waterja=5,Flood=5,Drown=5,
    Frost=1,Comet=7,Meteor=7,Impact=7,Death=7,
}
local elemental_debuffs={Burn=true,Frost=true,Choke=true,Rasp=true,Shock=true,Drown=true}
local blm_jas={['Mana Wall']=true,['Manafont']=true,['Elemental Seal']=true,['Cascade']=true}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    commands={
        ['ps.help']={},['ps.status']={},['ps.mode']={},['ps.cycle']={},
        ['ps.weapon']={},['ps.lock']={},['ps.toggle']={},
    },
    mode_order={
        Idle={'Normal','Defensive','Recovery','Refresh','ManaWall','Death'},
        Casting={'Normal','MagicAccuracy','Spaekona'},
        Burst={'Off','On'},
    },
    mode_defaults={Idle='Normal',Casting='Normal',Burst='Off'},
    destinations={
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'idle','Refresh'},family='status',variant='Refresh'},
        {path={'idle','ManaWall'},family='status',variant='ManaWall'},
        {path={'idle','Death'},family='status',variant='Death'},
        {path={'engaged'},family='status'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'precast','FC'},family='action'},
        {path={'precast','FC','Elemental'},family='action'},
        {path={'precast','FC','Impact'},family='action'},
        {path={'precast','FC','Death'},family='action'},
        {path={'precast','FC','Dispelga'},family='action'},
        {path={'precast','JA','Mana Wall'},family='action'},
        {path={'precast','JA','Manafont'},family='action'},
        {path={'precast','JA','Elemental Seal'},family='action'},
        {path={'precast','JA','Cascade'},family='action'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Myrkr'},family='ws'},
        {path={'precast','WS','Vidohunir'},family='ws'},
        {path={'precast','WS','Shattersoul'},family='ws'},
        {path={'precast','WS','Cataclysm'},family='ws'},
        {path={'precast','WS','Earth Crusher'},family='ws'},
        {path={'midcast','Elemental'},family='action'},
        {path={'midcast','Elemental','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Elemental','Spaekona'},family='action',variant='Spaekona'},
        {path={'midcast','Elemental','MagicBurst'},family='action'},
        {path={'midcast','Elemental','Weather'},family='action'},
        {path={'midcast','Elemental','Debuff'},family='action'},
        {path={'midcast','Death'},family='action'},
        {path={'midcast','Death','MagicBurst'},family='action'},
        {path={'midcast','Impact'},family='action'},
        {path={'midcast','Dispelga'},family='action'},
        {path={'midcast','Dark'},family='action'},
        {path={'midcast','DrainAspir'},family='action'},
        {path={'midcast','Stun'},family='action'},
        {path={'midcast','Stun','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Enfeebling'},family='action'},
        {path={'midcast','Enfeebling','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Enhancing'},family='action'},
        {path={'midcast','Stoneskin'},family='action'},
        {path={'midcast','Aquaveil'},family='action'},
        {path={'midcast','Cure'},family='action'},
        {path={'buff','Mana Wall'},family='action'},
        {path={'buff','Manawell'},family='action'},
        {path={'buff','Elemental Seal'},family='action'},
        {path={'utility','Doom'},family='utility'},
    },
}

local function has_buff(buffs,id,name)
    if not buffs then return false end
    return buffs[id] or buffs[name] or buffs[name:lower()]
end

local function spell_element(spell,name)
    if type(spell.element)=='number' then return spell.element end
    if type(spell.element)=='string' and element_names[spell.element] then return element_names[spell.element] end
    local stem=name:match('^(%S+)') or name
    return spell_elements[stem]
end

local function append_mana_wall(paths,buffs)
    if has_buff(buffs,437,'Mana Wall') then paths[#paths+1]={'buff','Mana Wall'} end
    return paths
end

function M.action_paths(phase,spell,day_element,weather_element,context)
    if not spell then return end
    local name=spell.english or ''
    local has_set=context and context.has_set
    local buffs=context and context.buffs
    local modes=context and context.modes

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
        if phase=='precast' and blm_jas[name] then return {{'precast','JA',name}} end
        return
    end
    if spell.action_type~='Magic' then return end
    local skill=spell.skill

    if phase=='precast' then
        if name=='Impact' and (not has_set or has_set({'precast','FC','Impact'})) then
            return {{'precast','FC','Impact'}}
        end
        if name=='Death' and (not has_set or has_set({'precast','FC','Death'})) then
            return {{'precast','FC','Death'}}
        end
        if name=='Dispelga' and (not has_set or has_set({'precast','FC','Dispelga'})) then
            return {{'precast','FC','Dispelga'}}
        end
        if skill=='Elemental Magic' and (not has_set or has_set({'precast','FC','Elemental'})) then
            return {{'precast','FC','Elemental'}}
        end
        return {{'precast','FC'}}
    end

    if name=='Impact' then return append_mana_wall({{'midcast','Impact'}},buffs),'Casting' end
    if name=='Dispelga' then return append_mana_wall({{'midcast','Dispelga'}},buffs),'Casting' end
    if name=='Death' then
        local paths={{'midcast','Death'}}
        if modes and modes.Burst=='On' then paths[#paths+1]={'midcast','Death','MagicBurst'} end
        if day_element==dark_element or weather_element==dark_element then
            paths[#paths+1]={'midcast','Elemental','Weather'}
        end
        return append_mana_wall(paths,buffs)
    end
    if elemental_debuffs[name] then
        local base=(not has_set or has_set({'midcast','Elemental','Debuff'})) and {'midcast','Elemental','Debuff'}
            or {'midcast','Elemental'}
        return append_mana_wall({base},buffs),'Casting'
    end
    if skill=='Elemental Magic' then
        local burst=modes and modes.Burst=='On'
        local casting=modes and modes.Casting or 'Normal'
        local spaekona={'midcast','Elemental','Spaekona'}
        local use_spaekona=casting=='Spaekona' and (not has_set or has_set(spaekona))
        local paths={use_spaekona and spaekona or {'midcast','Elemental'}}
        if burst then
            paths[#paths+1]={'midcast','Elemental','MagicBurst'}
            if use_spaekona then paths[#paths+1]=spaekona end
        end
        local elem=spell_element(spell,name)
        if elem and (day_element==elem or weather_element==elem) then
            paths[#paths+1]={'midcast','Elemental','Weather'}
        end
        if has_buff(buffs,229,'Manawell') then paths[#paths+1]={'buff','Manawell'} end
        if has_buff(buffs,79,'Elemental Seal') then paths[#paths+1]={'buff','Elemental Seal'} end
        return append_mana_wall(paths,buffs),'Casting'
    end
    if name=='Stun' then return append_mana_wall({{'midcast','Stun'}},buffs),'Casting' end
    if name:match('^Drain') or name:match('^Aspir') then
        return append_mana_wall({{'midcast','DrainAspir'}},buffs),'Casting'
    end
    if skill=='Dark Magic' then return append_mana_wall({{'midcast','Dark'}},buffs),'Casting' end
    if skill=='Enfeebling Magic' then return append_mana_wall({{'midcast','Enfeebling'}},buffs),'Casting' end
    if name=='Stoneskin' then return {{'midcast','Stoneskin'}} end
    if name=='Aquaveil' then return {{'midcast','Aquaveil'}} end
    if skill=='Enhancing Magic' then return {{'midcast','Enhancing'}} end
    if name:match('^Cure') or name:match('^Curaga') then return {{'midcast','Cure'}} end
end

function M.status_paths(status,context)
    if status==0 or status=='Idle' then
        local buffs=context and context.buffs
        local mode=context and context.modes and context.modes.Idle or 'Normal'
        local has_set=context and context.has_set
        local base={'idle'}
        if mode=='Refresh' or mode=='Death' then
            local variant={'idle',mode}
            if not has_set or has_set(variant) then base=variant end
        elseif mode=='Normal' and has_buff(buffs,437,'Mana Wall')
            and has_set and has_set({'idle','ManaWall'}) then
            base={'idle','ManaWall'}
        end
        return append_mana_wall({base},buffs)
    end
    if status==1 or status=='Engaged' then
        return append_mana_wall({{'engaged'}},context and context.buffs)
    end
end

return M
