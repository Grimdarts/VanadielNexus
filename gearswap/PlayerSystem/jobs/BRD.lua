-- Wave 2 BRD routes: Potency/Dummy song routing, song families, debuff songs, and Nightingale/Troubadour/Marcato overlays.
local M={id=10}
local light_element=6

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    commands={
        ['ps.help']={},['ps.status']={},['ps.mode']={},['ps.cycle']={},
        ['ps.weapon']={},['ps.lock']={},['ps.toggle']={},
    },
    mode_order={
        Song={'Potency','Dummy'},
    },
    mode_defaults={Song='Potency'},
    destinations={
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'engaged'},family='status'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'engaged','DW'},family='status'},
        {path={'engaged','DW','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','DW','Defensive'},family='status',variant='Defensive'},
        {path={'precast','FC'},family='action'},
        {path={'precast','FC','Song'},family='action'},
        {path={'precast','FC','Honor March'},family='action'},
        {path={'precast','FC','Dispelga'},family='action'},
        {path={'precast','JA','Soul Voice'},family='action'},
        {path={'precast','JA','Nightingale'},family='action'},
        {path={'precast','JA','Troubadour'},family='action'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Savage Blade'},family='ws'},
        {path={'precast','WS','Savage Blade','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Mordant Rime'},family='ws'},
        {path={'precast','WS','Mordant Rime','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS',"Rudra's Storm"},family='ws'},
        {path={'precast','WS','Evisceration'},family='ws'},
        {path={'precast','WS','Aeolian Edge'},family='ws'},
        {path={'midcast','Song'},family='action'},
        {path={'midcast','Song','Dummy'},family='action',variant='Dummy'},
        {path={'midcast','Song','Duration'},family='action'},
        {path={'midcast','Song','Honor March'},family='action'},
        {path={'midcast','Song','March'},family='action'},
        {path={'midcast','Song','Minuet'},family='action'},
        {path={'midcast','Song','Madrigal'},family='action'},
        {path={'midcast','Song','Ballad'},family='action'},
        {path={'midcast','Song','Scherzo'},family='action'},
        {path={'midcast','Song','Mazurka'},family='action'},
        {path={'midcast','Song','Paeon'},family='action'},
        {path={'midcast','Song','Carol'},family='action'},
        {path={'midcast','Song','Etude'},family='action'},
        {path={'midcast','Song','Mambo'},family='action'},
        {path={'midcast','Song','Minne'},family='action'},
        {path={'midcast','Song','Prelude'},family='action'},
        {path={'midcast','Song','Hymnus'},family='action'},
        {path={'midcast','Song','Sirvente'},family='action'},
        {path={'midcast','Song','Dirge'},family='action'},
        {path={'midcast','Song','Debuff'},family='action'},
        {path={'midcast','Song','Debuff','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Song','Lullaby'},family='action'},
        {path={'midcast','Song','Horde Lullaby'},family='action'},
        {path={'midcast','Song','Elegy'},family='action'},
        {path={'midcast','Song','Threnody'},family='action'},
        {path={'midcast','Song','Requiem'},family='action'},
        {path={'midcast','Song','Finale'},family='action'},
        {path={'midcast','Song','Virelai'},family='action'},
        {path={'midcast','Song','Nocturne'},family='action'},
        {path={'midcast','Cure'},family='action'},
        {path={'midcast','Cure','LightDayWeather'},family='action'},
        {path={'midcast','Cursna'},family='action'},
        {path={'midcast','Enhancing'},family='action'},
        {path={'midcast','Stoneskin'},family='action'},
        {path={'midcast','Enfeebling'},family='action'},
        {path={'midcast','Dispelga'},family='action'},
        {path={'buff','Nightingale'},family='action'},
        {path={'buff','Troubadour'},family='action'},
        {path={'buff','Marcato'},family='action'},
        {path={'buff','Soul Voice'},family='action'},
        {path={'utility','Doom'},family='utility'},
    },
}

local brd_jas={['Soul Voice']=true,['Nightingale']=true,['Troubadour']=true}
local debuff_families={'Elegy','Threnody','Requiem','Finale','Virelai','Nocturne'}
local buff_families={
    'March','Minuet','Madrigal','Ballad','Scherzo','Mazurka','Paeon',
    'Carol','Etude','Mambo','Minne','Prelude','Hymnus','Sirvente','Dirge',
}

local function has_buff(buffs,id,name)
    if not buffs then return false end
    return buffs[id] or buffs[name] or buffs[name:lower()]
end

local function song_family(name,families)
    for _,family in ipairs(families) do
        if name:find(family,1,true) then return family end
    end
end

function M.action_paths(phase,spell,day_element,weather_element,context)
    if not spell then return end
    local name=spell.english or ''
    local has_set=context and context.has_set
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
        if phase=='precast' and brd_jas[name] then return {{'precast','JA',name}} end
        return
    end
    if spell.action_type~='Magic' then return end
    local skill=spell.skill
    local is_song=spell.type=='BardSong' or skill=='Singing'
    local buffs=context and context.buffs
    local modes=context and context.modes

    if phase=='precast' then
        if name=='Dispelga' and (not has_set or has_set({'precast','FC','Dispelga'})) then
            return {{'precast','FC','Dispelga'}}
        end
        if is_song then
            local paths={has_set and not has_set({'precast','FC','Song'}) and {'precast','FC'} or {'precast','FC','Song'}}
            if name=='Honor March' then paths[#paths+1]={'precast','FC','Honor March'} end
            return paths
        end
        return {{'precast','FC'}}
    end

    if is_song then
        if name:find('Lullaby',1,true) or song_family(name,debuff_families) then
            local paths={{'midcast','Song','Debuff'}}
            if name:find('Horde Lullaby',1,true) then
                paths[#paths+1]=(not has_set or has_set({'midcast','Song','Horde Lullaby'}))
                    and {'midcast','Song','Horde Lullaby'} or {'midcast','Song','Lullaby'}
            elseif name:find('Lullaby',1,true) then
                paths[#paths+1]={'midcast','Song','Lullaby'}
            else
                paths[#paths+1]={'midcast','Song',song_family(name,debuff_families)}
            end
            return paths,'Casting'
        end
        if modes and modes.Song=='Dummy' then
            return {{'midcast','Song'}},'Song'
        end
        local base=(not has_set or has_set({'midcast','Song','Duration'})) and {'midcast','Song','Duration'}
            or {'midcast','Song'}
        local paths={base}
        if name=='Honor March' then
            paths[#paths+1]={'midcast','Song','Honor March'}
        else
            local fam=song_family(name,buff_families)
            if fam then paths[#paths+1]={'midcast','Song',fam} end
        end
        if has_buff(buffs,409,'Nightingale') then paths[#paths+1]={'buff','Nightingale'} end
        if has_buff(buffs,410,'Troubadour') then paths[#paths+1]={'buff','Troubadour'} end
        if has_buff(buffs,455,'Marcato') then paths[#paths+1]={'buff','Marcato'} end
        if has_buff(buffs,52,'Soul Voice') then paths[#paths+1]={'buff','Soul Voice'} end
        return paths,'Song'
    end

    if name:match('^Cure') or name:match('^Curaga') then
        local paths={{'midcast','Cure'}}
        if day_element==light_element or weather_element==light_element then
            paths[#paths+1]={'midcast','Cure','LightDayWeather'}
        end
        return paths
    end
    if name=='Cursna' then return {{'midcast','Cursna'}} end
    if name=='Stoneskin' then return {{'midcast','Stoneskin'}} end
    if skill=='Enhancing Magic' then return {{'midcast','Enhancing'}} end
    if name=='Dispelga' then return {{'midcast','Dispelga'}},'Casting' end
    if skill=='Enfeebling Magic' then return {{'midcast','Enfeebling'}},'Casting' end
end

function M.status_paths(status,context)
    if status==0 or status=='Idle' then return {{'idle'}} end
    if status==1 or status=='Engaged' then
        local sub=context and context.sub
        local has_set=context and context.has_set
        if (sub=='NIN' or sub=='DNC') and has_set and has_set({'engaged','DW'}) then
            return {{'engaged','DW'}}
        end
        return {{'engaged'}}
    end
end

return M
