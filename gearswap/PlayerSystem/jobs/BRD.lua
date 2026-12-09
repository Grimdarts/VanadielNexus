-- Wave 2 BRD routes: Potency/Dummy song routing, song families, debuff songs, and Nightingale/Troubadour/Marcato overlays.
local M={id=10}
local light_element=6
local status_removals={
    ['Poisona']=true,['Paralyna']=true,['Blindna']=true,['Silena']=true,
    ['Stona']=true,['Viruna']=true,['Erase']=true,
}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    commands={
        ['ps.help']={},['ps.status']={},['ps.mode']={},['ps.cycle']={},
        ['ps.weapon']={},['ps.lock']={},['ps.toggle']={},
    },
    mode_order={
        BattleMode={'PreserveTP','Normal'},
        SongDWDuration={'Off','IdleOnly'},
        LullabyMode={'Horn','Harp'},
        Song={'Potency','Dummy'},
        SIRD={'Off','On'},
    },
    mode_defaults={Song='Potency'},
    destinations={
        {path={'precast','FC','Song','Dummy'},family='action',sparse=true},
        {path={'midcast','Song','Lullaby','Harp'},family='action',sparse=true},
        {path={'midcast','Song','Lullaby','Horn'},family='action',sparse=true},
        {path={'midcast','Song','Lullaby','Troubadour'},family='action',sparse=true},
        {path={'midcast','Song','DWDuration'},family='action',sparse=true},
        {path={'midcast','Song','Ballad','MiracleCheer'},family='action',sparse=true},
        {path={'midcast','Song','Pianissimo'},family='action',sparse=true},
        {path={'midcast','Song','ClarionCall'},family='action',sparse=true},
        {path={'midcast','StatusRemoval'},family='action',sparse=true},
        {path={'midcast','SIRD'},family='action',sparse=true},
        {path={'midcast','Regen'},family='action',sparse=true},
        {path={'midcast','Refresh'},family='action',sparse=true},
        {path={'midcast','Haste'},family='action',sparse=true},
        {path={'midcast','ProtectShell'},family='action',sparse=true},
        {path={'precast','JA','Pianissimo'},family='action'},
        {path={'precast','JA','Clarion Call'},family='action'},
        {path={'precast','FC','Aria of Passion'},family='action',sparse=true},
        {path={'midcast','Song','Aria of Passion'},family='action',sparse=true},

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
        if has_buff(buffs,347,'Nightingale') then paths[#paths+1]={'buff','Nightingale'} end
        if has_buff(buffs,348,'Troubadour') then paths[#paths+1]={'buff','Troubadour'} end
        if has_buff(buffs,231,'Marcato') then paths[#paths+1]={'buff','Marcato'} end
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
    if status_removals[name] and has_set and has_set({'midcast','StatusRemoval'}) then
        return {{'midcast','StatusRemoval'}}
    end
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
            -- The DW set holds only what changes, laid over the engaged set (Jason, 2026-12-06).
            return {{'engaged'},{'engaged','DW'}}
        end
        return {{'engaged'}}
    end
end

function M.action_overlays(phase,spell,ctx,add)
    local name,buffs=spell.english or '',ctx.buffs
    if phase=='precast' and spell.type=='BardSong' and ctx.modes.Song=='Dummy'
        and name~='Honor March' and name~='Aria of Passion' then add('precast','FC','Song','Dummy') end
    if phase~='midcast' then return end
    if spell.type=='BardSong' or spell.skill=='Singing' then
        if name:match('Lullaby') then
            add('midcast','Song','Lullaby',ctx.modes.LullabyMode)
            if ctx.settings.features.brd.troubadour_duration and buffs.troubadour then
                add('midcast','Song','Lullaby','Troubadour')
            end
        end
        if ctx.modes.Song~='Dummy' and ctx.modes.SongDWDuration=='IdleOnly' and (ctx.status==0 or ctx.status=='Idle') then
            add('midcast','Song','DWDuration')
        end
        if ctx.settings.features.brd.miracle_cheer and name:match('Ballad') then add('midcast','Song','Ballad','MiracleCheer') end
        if buffs.pianissimo then add('midcast','Song','Pianissimo') end
        if buffs['clarion call'] then add('midcast','Song','ClarionCall') end
        if ctx.modes.SIRD=='On' then add('midcast','SIRD') end
    elseif spell.skill=='Enhancing Magic' then
        local stem=name:match('^%S+')
        if stem=='Regen' or stem=='Refresh' or stem=='Haste' then add('midcast',stem)
        elseif name:match('^Protect') or name:match('^Shell') then add('midcast','ProtectShell') end
    end
end

local function is_debuff_song(name)
    return name:find('Lullaby',1,true)~=nil or song_family(name,debuff_families)~=nil
end

local function item_name(item)
    if type(item)=='table' then return item.name end
    return type(item)=='string' and item or ''
end

local instrument_duration_bonus={
    marsyas=0.50,
    gjallarhorn=0.40,
    loughnashade=0.40,
    daurdabla=0.30,
    ['miracle cheer']=0.30,
    ['blurred harp +1']=0.20,
    ['blurred harp']=0.10,
    linos=0.10,
}

local midcast_song

function M.reset()
    midcast_song=nil
end

function M.precast_intercept(spell,ctx,env)
    if not (ctx and ctx.settings and ctx.settings.features.brd.auto_pianissimo) then return false end
    if not spell or spell.action_type~='Magic' then return false end
    if not (spell.type=='BardSong' or spell.skill=='Singing') then return false end
    local name=spell.english or ''
    if name=='' or is_debuff_song(name) then return false end
    local target=spell.target
    if not target or target.type=='SELF' or target.type=='MONSTER' or target.type=='NPC' then return false end
    if not (target.in_party or target.type=='PLAYER') then return false end
    local target_name=target.name
    if type(target_name)~='string' or target_name=='' then return false end
    if ctx.player and ctx.player.name and target_name==ctx.player.name then return false end
    local buffs=ctx.buffs
    if has_buff(buffs,409,'Pianissimo') then return false end
    if has_buff(buffs,16,'Amnesia') or has_buff(buffs,532,'Impairment') then return false end
    local get_recasts=env.windower and env.windower.ffxi and env.windower.ffxi.get_ability_recasts
    if type(get_recasts)=='function' then
        local recasts=get_recasts()
        if type(recasts)=='table' and (recasts[112] or 0)>0 then return false end
    end
    local safe_target=target_name:gsub('["%;]','')
    if safe_target=='' then return false end
    env.cancel_spell()
    env.windower.send_command(('input /ja "Pianissimo" <me>; wait 1; input /ma "%s" %s'):format(name,safe_target))
    return true
end

function M.on_midcast(spell,ctx)
    if not (spell and spell.action_type=='Magic' and (spell.type=='BardSong' or spell.skill=='Singing')) then
        midcast_song=nil
        return
    end
    local buffs=ctx and ctx.buffs
    local equip=ctx and ctx.equipment or {}
    midcast_song={
        name=spell.english or '',
        troubadour=has_buff(buffs,348,'Troubadour') and true or false,
        soul_voice=has_buff(buffs,52,'Soul Voice') and true or false,
        marcato=has_buff(buffs,231,'Marcato') and true or false,
        instrument=item_name(equip.range),
    }
end

local function song_base_duration(name)
    if name:find('Finale',1,true) or name:find('Virelai',1,true) then return nil end
    if name:find('Lullaby',1,true) then return 30 end
    if name:find('Elegy',1,true) then return 120 end
    if name:find('Requiem',1,true) or name:find('Threnody',1,true) then return 60 end
    if name:find('Nocturne',1,true) then return 180 end
    return 120
end

function M.aftercast(spell,ctx,env)
    local recorded=midcast_song
    midcast_song=nil
    if not (ctx and ctx.settings and ctx.settings.features.brd.song_timers) then return end
    if not spell or spell.action_type~='Magic' or spell.interrupted then return end
    if not (spell.type=='BardSong' or spell.skill=='Singing') then return end
    local name=spell.english or ''
    local base=song_base_duration(name)
    if not base then return end
    local buffs=ctx.buffs
    local same=recorded and recorded.name==name
    local troubadour=(same and recorded.troubadour) or has_buff(buffs,348,'Troubadour')
    local soul_voice=(same and recorded.soul_voice) or has_buff(buffs,52,'Soul Voice')
    local marcato=(same and recorded.marcato) or has_buff(buffs,231,'Marcato')
    local inst=(same and recorded.instrument and recorded.instrument~='' and recorded.instrument)
        or item_name(ctx.equipment and ctx.equipment.range)
    local bonus=instrument_duration_bonus[inst:lower()] or 0
    local duration=math.floor(base*(1+bonus)+0.5)
    if troubadour then duration=duration*2 end
    local label=name:gsub('"','')
    if spell.target and spell.target.name and spell.target.type~='SELF' then
        label=label..' ['..tostring(spell.target.name):gsub('"','')..']'
    end
    if soul_voice then label=label..' [SV]' end
    if marcato then label=label..' [Marcato]' end
    if env.windower and env.windower.send_command then
        pcall(env.windower.send_command,('timers c "%s" %d down'):format(label,duration))
    end
end

return M
