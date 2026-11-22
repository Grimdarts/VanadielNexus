-- Wave 1 SMN routes: native Blood Pact two-phase routing, Elemental Siphon, and perpetuation/Favor status.
local M={id=15}
local light_element,dark_element=6,7

local single_hit_pacts={
    ['Punch']=true,['Rock Throw']=true,['Barracuda Dive']=true,['Claw']=true,
    ['Axe Kick']=true,['Shock Strike']=true,['Camisado']=true,['Regal Scratch']=true,
    ['Welt']=true,['Roundhouse']=true,
}
local hybrid_pacts={['Burning Strike']=true,['Flaming Crush']=true}
local magical_pacts={
    ['Meteor Strike']=true,['Geocrush']=true,['Grand Fall']=true,['Wind Blade']=true,
    ['Heavenly Strike']=true,['Thunderstorm']=true,['Holy Mist']=true,['Lunar Bay']=true,
    ['Night Terror']=true,['Nether Blast']=true,['Level ? Holy']=true,['Impact']=true,
    ['Conflag Strike']=true,['Tornado II']=true,['Zantetsuken']=true,['Thunderspark']=true,
    ['Sonic Buffet']=true,['Meteorite']=true,['Ruinous Omen']=true,
    ['Fire II']=true,['Fire IV']=true,['Stone II']=true,['Stone IV']=true,
    ['Water II']=true,['Water IV']=true,['Aero II']=true,['Aero IV']=true,
    ['Blizzard II']=true,['Blizzard IV']=true,['Thunder II']=true,['Thunder IV']=true,
}
local healing_wards={
    ['Healing Ruby']=true,['Healing Ruby II']=true,['Whispering Wind']=true,['Spring Water']=true,
}
local debuff_wards={
    ['Mewing Lullaby']=true,['Eerie Eye']=true,['Lunar Cry']=true,['Lunar Roar']=true,
    ['Nightmare']=true,['Pavor Nocturnus']=true,['Somnolence']=true,['Slowga']=true,
    ['Tidal Roar']=true,['Diamond Storm']=true,['Sleepga']=true,['Shock Squall']=true,
    ['Bitter Elegy']=true,['Lunatic Voice']=true,
}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    commands={
        ['ps.help']={},['ps.status']={},['ps.mode']={},['ps.cycle']={},
        ['ps.weapon']={},['ps.lock']={},['ps.toggle']={},
    },
    mode_order={
        Idle={'Normal','Defensive','Perpetuation','PetDT'},
        Pact={'Normal','Accuracy'},
    },
    mode_defaults={Idle='Normal',Pact='Normal'},
    destinations={
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'idle','Perpetuation'},family='status',variant='Perpetuation'},
        {path={'idle','PetDT'},family='status',variant='PetDT'},
        {path={'idle','AvatarFavor'},family='status'},
        {path={'engaged'},family='status'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'precast','FC'},family='action'},
        {path={'precast','FC','Summoning'},family='action'},
        {path={'precast','BP'},family='action'},
        {path={'precast','JA','Elemental Siphon'},family='action'},
        {path={'precast','JA','Elemental Siphon','LightDarkDay'},family='action'},
        {path={'precast','JA','Mana Cede'},family='action'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Retribution'},family='ws'},
        {path={'precast','WS','Garland of Bliss'},family='ws'},
        {path={'precast','WS','Shattersoul'},family='ws'},
        {path={'precast','WS','Myrkr'},family='ws'},
        {path={'midcast','Cure'},family='action'},
        {path={'midcast','Enhancing'},family='action'},
        {path={'midcast','Stoneskin'},family='action'},
        {path={'midcast','Aquaveil'},family='action'},
        {path={'pet_midcast','Physical'},family='pet'},
        {path={'pet_midcast','Physical','Accuracy'},family='pet',variant='Accuracy'},
        {path={'pet_midcast','Physical','Single'},family='pet'},
        {path={'pet_midcast','Physical','Single','Accuracy'},family='pet',variant='Accuracy'},
        {path={'pet_midcast','Hybrid'},family='pet'},
        {path={'pet_midcast','Magical'},family='pet'},
        {path={'pet_midcast','Magical','Accuracy'},family='pet',variant='Accuracy'},
        {path={'pet_midcast','Ward'},family='pet'},
        {path={'pet_midcast','Ward','Healing'},family='pet'},
        {path={'pet_midcast','Ward','Debuff'},family='pet'},
        {path={'utility','Doom'},family='utility'},
    },
}

function M.pet_action(spell)
    return spell and (spell.type=='BloodPactRage' or spell.type=='BloodPactWard')
end

function M.action_paths(phase,spell,day_element,weather_element,context)
    if not spell then return end
    local name=spell.english or ''
    local has_set=context and context.has_set

    if phase=='pet_midcast' then
        if hybrid_pacts[name] then
            return {{'pet_midcast','Hybrid'}},'Pact'
        end
        if magical_pacts[name] then
            return {{'pet_midcast','Magical'}},'Pact'
        end
        if spell.type=='BloodPactWard' or healing_wards[name] or debuff_wards[name] then
            if healing_wards[name] and (not has_set or has_set({'pet_midcast','Ward','Healing'})) then
                return {{'pet_midcast','Ward','Healing'}},'Pact'
            end
            if debuff_wards[name] and (not has_set or has_set({'pet_midcast','Ward','Debuff'})) then
                return {{'pet_midcast','Ward','Debuff'}},'Pact'
            end
            return {{'pet_midcast','Ward'}},'Pact'
        end
        if single_hit_pacts[name] and (not has_set or has_set({'pet_midcast','Physical','Single'})) then
            return {{'pet_midcast','Physical','Single'}},'Pact'
        end
        return {{'pet_midcast','Physical'}},'Pact'
    end

    if spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill' then
        if phase=='precast' then
            if name~='' and (not has_set or has_set({'precast','WS',name})) then
                return {{'precast','WS',name}},'WS'
            end
            return {{'precast','WS'}},'WS'
        end
        return
    end

    if spell.type=='BloodPactRage' or spell.type=='BloodPactWard' then
        if phase=='precast' then return {{'precast','BP'}} end
        return
    end

    if spell.action_type=='Ability' or spell.prefix=='/jobability' then
        if phase~='precast' then return end
        if name=='Elemental Siphon' then
            local paths={{'precast','JA','Elemental Siphon'}}
            if day_element==light_element or day_element==dark_element then
                paths[#paths+1]={'precast','JA','Elemental Siphon','LightDarkDay'}
            end
            return paths
        end
        if name=='Mana Cede' then return {{'precast','JA','Mana Cede'}} end
        return
    end

    if spell.action_type~='Magic' then return end
    if phase=='precast' then
        if spell.skill=='Summoning Magic' and (not has_set or has_set({'precast','FC','Summoning'})) then
            return {{'precast','FC','Summoning'}}
        end
        return {{'precast','FC'}}
    end

    if name:match('^Cure') or spell.skill=='Healing Magic' then return {{'midcast','Cure'}} end
    if name=='Stoneskin' then return {{'midcast','Stoneskin'}} end
    if name=='Aquaveil' then return {{'midcast','Aquaveil'}} end
    if spell.skill=='Enhancing Magic' then return {{'midcast','Enhancing'}} end
end

function M.status_paths(status,context)
    if status==0 or status=='Idle' then
        local mode=context and context.modes and context.modes.Idle or 'Normal'
        local pet=context and context.pet
        local buffs=context and context.buffs
        local has_set=context and context.has_set
        if mode=='Normal' and pet and pet.isvalid then
            local base={'idle','Perpetuation'}
            if has_set and not has_set(base) then base={'idle'} end
            local paths={base}
            if buffs and (buffs[431] or buffs["avatar's favor"] or buffs["Avatar's Favor"]) then
                paths[#paths+1]={'idle','AvatarFavor'}
            end
            return paths
        end
        return {{'idle'}}
    end
    if status==1 or status=='Engaged' then return {{'engaged'}} end
end

return M
