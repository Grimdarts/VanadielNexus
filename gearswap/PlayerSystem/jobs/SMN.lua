-- Wave 1 SMN routes: native Blood Pact two-phase routing, Elemental Siphon, and perpetuation/Favor status.
local M={id=15}
local light_element,dark_element=6,7

local avatar_elements={Ifrit=0,Shiva=1,Garuda=2,Titan=3,Ramuh=4,Leviathan=5,Carbuncle=6,
    ['Cait Sith']=6,Alexander=6,Diabolos=7,Fenrir=7}
local engaged_spirit_elements={['Air Spirit']=2,['Fire Spirit']=0,['Light Spirit']=6}
local engaged_named_pets={Carbuncle=true,['Cait Sith']=true,
    ['Air Spirit']=true,['Fire Spirit']=true,['Light Spirit']=true}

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
    ['Sonic Buffet']=true,['Clarsach Call']=true,['Meteorite']=true,['Ruinous Omen']=true,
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
local astral_flow_pacts={
    ['Inferno']=true,['Diamond Dust']=true,['Aerial Blast']=true,['Earthen Fury']=true,
    ['Judgment Bolt']=true,['Tidal Wave']=true,['Searing Light']=true,['Howling Moon']=true,
    ['Ruinous Omen']=true,['Zantetsuken']=true,['Clarsach Call']=true,
}
local function item_name(item)
    if type(item)=='table' then return item.name end
    return type(item)=='string' and item or ''
end

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    commands={
        ['ps.help']={},['ps.status']={},['ps.mode']={},['ps.cycle']={},
        ['ps.weapon']={},['ps.lock']={},['ps.toggle']={},['ps.siphon']={},
    },
    mode_order={
        Favor={'Normal','MPSaver','AllOut'},
        Conduit={'Normal','Hold'},
        EngagedPerpetuation={'Off','On'},
        Idle={'Normal','Defensive','Recovery','Perpetuation','PetDT'},
        Pact={'Normal','Accuracy','ImpactDebuff'},
    },
    mode_defaults={Idle='Normal',Pact='Normal',EngagedPerpetuation='Off'},
    destinations={
        {path={'precast','BP','Rage'},family='action',sparse=true},
        {path={'precast','BP','Ward'},family='action',sparse=true},
        {path={'idle','Spirit'},family='status',sparse=true},
        {path={'idle','Spirit','Air Spirit'},family='status',sparse=true},
        {path={'idle','Spirit','Fire Spirit'},family='status',sparse=true},
        {path={'idle','Spirit','Light Spirit'},family='status',sparse=true},
        {path={'idle','Avatar','Engaged'},family='status',sparse=true},
        {path={'idle','Perpetuation','Day'},family='status',sparse=true},
        {path={'idle','Perpetuation','Weather'},family='status',sparse=true},
        {path={'idle','Perpetuation','Carbuncle'},family='status',sparse=true},
        {path={'idle','Perpetuation','Cait Sith'},family='status',sparse=true},
        {path={'idle','Perpetuation','Diabolos'},family='status',sparse=true},
        {path={'idle','Perpetuation','Alexander'},family='status',sparse=true},
        {path={'idle','Perpetuation','Ifrit'},family='status',sparse=true},
        {path={'idle','Perpetuation','Shiva'},family='status',sparse=true},
        {path={'idle','Perpetuation','Garuda'},family='status',sparse=true},
        {path={'idle','Perpetuation','Titan'},family='status',sparse=true},
        {path={'idle','Perpetuation','Ramuh'},family='status',sparse=true},
        {path={'idle','Perpetuation','Leviathan'},family='status',sparse=true},
        {path={'idle','Perpetuation','Fenrir'},family='status',sparse=true},
        {path={'idle','AvatarFavor','MPSaver'},family='status',sparse=true},
        {path={'idle','AvatarFavor','AllOut'},family='status',sparse=true},
        {path={'pet_midcast','Spirit','WhiteMagic'},family='pet',sparse=true},
        {path={'pet_midcast','Spirit','Elemental'},family='pet',sparse=true},
        {path={'pet_midcast','Magical','Ifrit'},family='pet',sparse=true},
        {path={'pet_midcast','Magical','Ifrit','Accuracy'},family='pet',sparse=true},
        {path={'pet_midcast','Magical','Merit'},family='pet',sparse=true},
        {path={'pet_midcast','Magical','TPBonus'},family='pet',sparse=true},
        {path={'pet_midcast','Physical','TPBonus'},family='pet',sparse=true},
        {path={'pet_midcast','Physical','AM3'},family='pet',sparse=true},
        {path={'pet_midcast','Ward','Attributes'},family='pet',sparse=true},
        {path={'pet_midcast','Ward','ImpactDebuff'},family='pet',sparse=true},
        {path={'pet_midcast','Hybrid','FlamingCrush'},family='pet',sparse=true},
        {path={'pet_midcast','Rage','AstralFlow'},family='pet',sparse=true},
        {path={'midcast','Summon'},family='action',sparse=true},
        {path={'precast','JA','Astral Flow'},family='action',sparse=true},
        {path={'precast','JA','Apogee'},family='action',sparse=true},
        {path={'precast','JA','Elemental Siphon','Zodiac'},family='action',sparse=true},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'idle','Perpetuation'},family='status',variant='Perpetuation'},
        {path={'idle','PetDT'},family='status',variant='PetDT'},
        {path={'idle','AvatarFavor'},family='status'},
        {path={'engaged'},family='status'},
        {path={'engaged','Perpetuation'},family='status',sparse=true},
        {path={'engaged','Perpetuation','AvatarEngaged'},family='status',sparse=true},
        {path={'engaged','Perpetuation','Weather'},family='status',sparse=true},
        {path={'engaged','Perpetuation','Cait Sith'},family='status',sparse=true},
        {path={'engaged','Perpetuation','Carbuncle'},family='status',sparse=true},
        {path={'engaged','Perpetuation','Air Spirit'},family='status',sparse=true},
        {path={'engaged','Perpetuation','Fire Spirit'},family='status',sparse=true},
        {path={'engaged','Perpetuation','Light Spirit'},family='status',sparse=true},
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
        if phase=='precast' then
            local buffs=context and context.buffs or {}
            if buffs[504] or buffs['astral conduit'] then return end
            return {{'precast','BP'}}
        end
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

function M.action_overlays(phase,spell,ctx,add)
    local name,skill,buffs=spell.english or '',spell.skill,ctx.buffs
    local pet=ctx.pet or {}
    if phase=='precast' and M.pet_action(spell) and not (buffs[504] or buffs['astral conduit']) then
        add('precast','BP',spell.type=='BloodPactWard' and 'Ward' or 'Rage')
    elseif phase=='precast' and name=='Elemental Siphon' and ctx.settings.features.smn.siphon_zodiac then
        add('precast','JA','Elemental Siphon','Zodiac')
    elseif phase=='midcast' and skill=='Summoning Magic' then add('midcast','Summon')
    elseif phase=='pet_midcast' then
        if pet.name and pet.name:match('Spirit$') and skill then
            add('pet_midcast','Spirit',skill=='Elemental Magic' and 'Elemental' or 'WhiteMagic')
        elseif spell.type=='BloodPactRage' then
            if name=='Flaming Crush' then add('pet_midcast','Hybrid','FlamingCrush') end
            if astral_flow_pacts[name] then add('pet_midcast','Rage','AstralFlow') end
            if not hybrid_pacts[name] and not magical_pacts[name]
                and (buffs[272] or buffs['aftermath: lv.3'] or buffs['Aftermath: Lv.3'])
                and item_name(ctx.equipment and ctx.equipment.main):lower()=='nirvana' then
                add('pet_midcast','Physical','AM3')
            end
            if magical_pacts[name] and pet.name=='Ifrit' then add('pet_midcast','Magical','Ifrit') end
            local tp=pet.tp
            local merit={['Meteor Strike']=true,Geocrush=true,['Grand Fall']=true,['Wind Blade']=true,
                ['Heavenly Strike']=true,Thunderstorm=true}
            if merit[name] then add('pet_midcast','Magical','Merit') end
            if not hybrid_pacts[name] and type(tp)=='number' and tp>=0
                and tp<=(merit[name] and ctx.settings.features.smn.enticer_merit_tp or ctx.settings.features.smn.enticer_rage_tp) then
                add('pet_midcast',magical_pacts[name] and 'Magical' or 'Physical','TPBonus')
            end
            if pet.isvalid and pet.name=='Ifrit' and magical_pacts[name] and ctx.modes.Pact=='Accuracy' then
                add('pet_midcast','Magical','Ifrit','Accuracy')
            end
            if name=='Impact' and ctx.modes.Pact=='ImpactDebuff' then add('pet_midcast','Ward','ImpactDebuff') end
        elseif spell.type=='BloodPactWard' and name=="Wind's Blessing" then add('pet_midcast','Ward','Attributes') end
    end
end

function M.status_overlays(phase,ctx,add)
    local pet=ctx.pet
    if not (pet and pet.isvalid) then return end
    local avatar_element=avatar_elements[pet.name]
    local pet_engaged=pet.status=='Engaged' or pet.status==1
    if phase=='engaged' then
        if ctx.modes.EngagedPerpetuation~='On' then return end
        local element=avatar_element or engaged_spirit_elements[pet.name]
        if not element then return end
        add('engaged','Perpetuation')
        if avatar_element and pet_engaged then add('engaged','Perpetuation','AvatarEngaged') end
        if element==ctx.weather then add('engaged','Perpetuation','Weather') end
        if engaged_named_pets[pet.name] then add('engaged','Perpetuation',pet.name) end
        return
    end
    if phase~='idle' or (ctx.modes.Idle~='Normal' and ctx.modes.Idle~='Perpetuation') then return end
    if pet.name and pet.name:match('Spirit$') then
        add('idle','Spirit')
        if engaged_spirit_elements[pet.name] then add('idle','Spirit',pet.name) end
        return
    end
    if pet_engaged then add('idle','Avatar','Engaged') end
    local element=avatar_element
    if element and element==ctx.day then add('idle','Perpetuation','Day') end
    if element and element==ctx.weather then add('idle','Perpetuation','Weather') end
    if pet.name then add('idle','Perpetuation',pet.name) end
    if (ctx.buffs[431] or ctx.buffs["avatar's favor"]) and ctx.modes.Favor~='Normal' and ctx.modes.Favor then
        add('idle','AvatarFavor',ctx.modes.Favor)
    end
end

return M
