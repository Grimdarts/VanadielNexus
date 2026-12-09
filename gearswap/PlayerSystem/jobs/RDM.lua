-- Wave 1 RDM routes: preserves Slice 1 Cure/LightDayWeather and widens to full RDM coverage.
local M={id=5}
local light_element=6
local cures={[1]=true,[2]=true,[3]=true,[4]=true,[5]=true,[6]=true}
local status_removals={
    ['Poisona']=true,['Paralyna']=true,['Blindna']=true,['Silena']=true,
    ['Stona']=true,['Viruna']=true,['Erase']=true,
}

local fast_cast={{'precast','FC'}}
local cure={{'midcast','Cure'}}
local cure_light={{'midcast','Cure'},{'midcast','Cure','LightDayWeather'}}
local idle={{'idle'}}
local engaged={{'engaged'}}

local enspell_spells={
    ['Enfire']=true,['Enfire II']=true,['Enblizzard']=true,['Enblizzard II']=true,
    ['Enaero']=true,['Enaero II']=true,['Enstone']=true,['Enstone II']=true,
    ['Enthunder']=true,['Enthunder II']=true,['Enwater']=true,['Enwater II']=true,
    ['Temper']=true,['Temper II']=true,
}
local enspell_buffs={
    [94]='enfire',[95]='enblizzard',[96]='enaero',[97]='enstone',[98]='enthunder',[99]='enwater',
    [277]='enfire ii',[278]='enblizzard ii',[279]='enaero ii',[280]='enstone ii',[281]='enthunder ii',[282]='enwater ii',
}
local enfeeb_mnd={
    ['Paralyze']=true,['Paralyze II']=true,['Slow']=true,['Slow II']=true,
    ['Addle']=true,['Addle II']=true,['Silence']=true,['Dia']=true,['Dia II']=true,['Dia III']=true,
    ['Inundation']=true,['Distract']=true,['Distract II']=true,['Distract III']=true,
    ['Frazzle']=true,['Frazzle II']=true,['Frazzle III']=true,
}
local enfeeb_int={
    ['Blind']=true,['Blind II']=true,['Gravity']=true,['Gravity II']=true,
    ['Sleep']=true,['Sleep II']=true,['Sleepga']=true,['Bind']=true,['Break']=true,
    ['Poison']=true,['Poison II']=true,['Dispel']=true,
}
local enfeeb_skill={
    ['Frazzle']=true,['Frazzle II']=true,['Frazzle III']=true,
    ['Distract']=true,['Distract II']=true,['Distract III']=true,
}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    commands={
        ['ps.help']={},['ps.status']={},['ps.mode']={},['ps.cycle']={},
        ['ps.weapon']={},['ps.lock']={},['ps.toggle']={},
    },
    mode_order={
        Idle={'Normal','Defensive','Recovery','Refresh'},
        EnspellMode={'Normal','Fencer','ZeroDamage','DualZeroDamage'},
        SleepMode={'Normal','Duration'},
        Enfeebling={'Potency','Skill','Duration','Accuracy','Immunobreak'},
        Burst={'Off','On'},
        SIRD={'Off','On'},
    },
    mode_defaults={Enfeebling='Potency',Burst='Off',SIRD='Off'},
    layered_actions={{action='cure_light_day_weather',paths=cure_light}},
    destinations={
        {path={'precast','FC','Cure'},family='action',sparse=true},
        {path={'precast','FC','Enhancing'},family='action',sparse=true},
        {path={'precast','FC','Elemental'},family='action',sparse=true},
        {path={'precast','FC','Storm'},family='action',sparse=true},
        {path={'precast','FC','QuickMagic'},family='action',sparse=true},
        {path={'midcast','Dark'},family='action',sparse=true},
        {path={'midcast','Drain'},family='action',sparse=true},
        {path={'midcast','Aspir'},family='action',sparse=true},
        {path={'midcast','Stun'},family='action',sparse=true},
        {path={'midcast','Absorb-TP'},family='action',sparse=true},
        {path={'midcast','Cure','Self'},family='action',sparse=true},
        {path={'midcast','Curaga'},family='action',sparse=true},
        {path={'midcast','StatusRemoval'},family='action',sparse=true},
        {path={'midcast','Enfeebling','Stymie'},family='action',sparse=true},
        {path={'midcast','Enfeebling','SleepDuration'},family='action',sparse=true},
        {path={'midcast','Enhancing','Duration'},family='action',sparse=true},
        {path={'midcast','Enhancing','ComposureOther'},family='action',sparse=true},
        {path={'midcast','Enhancing','Spikes'},family='action',sparse=true},
        {path={'midcast','Regen'},family='action',sparse=true},
        {path={'midcast','ProtectShell'},family='action',sparse=true},
        {path={'midcast','BarElement'},family='action',sparse=true},
        {path={'midcast','BarStatus'},family='action',sparse=true},
        {path={'midcast','Storm'},family='action',sparse=true},
        {path={'midcast','Elemental','ObservedBurst'},family='action',sparse=true},
        {path={'idle','Refresh'},family='status',sparse=true},
        {path={'idle','LatentRefresh'},family='status',sparse=true},
        {path={'idle','Sublimation'},family='status',sparse=true},
        {path={'engaged','Enspell','Fencer'},family='status',sparse=true},
        {path={'engaged','Enspell','ZeroDamage'},family='status',sparse=true},
        {path={'engaged','Enspell','DualZeroDamage'},family='status',sparse=true},
        {path={'precast','JA','Convert','Murgleis'},family='action',sparse=true},
        {path={'precast','FC','Impact'},family='action',sparse=true},
        {path={'midcast','Impact'},family='action',sparse=true},
        {path={'precast','FC','Dispelga'},family='action',sparse=true},
        {path={'midcast','Dispelga'},family='action',sparse=true},
        {path={'idle'},family='status'},
        {path={'idle','Defensive'},family='status',variant='Defensive'},
        {path={'idle','Recovery'},family='status',variant='Recovery'},
        {path={'engaged'},family='status'},
        {path={'engaged','Defensive'},family='status',variant='Defensive'},
        {path={'engaged','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','DW'},family='status'},
        {path={'engaged','DW','Defensive'},family='status',variant='Defensive'},
        {path={'engaged','DW','Accuracy'},family='status',variant='Accuracy'},
        {path={'engaged','Enspell'},family='status'},
        {path={'precast','FC'},family='action'},
        {path={'precast','FC','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Savage Blade'},family='ws'},
        {path={'precast','WS','Savage Blade','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Black Halo'},family='ws'},
        {path={'precast','WS','Black Halo','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Sanguine Blade'},family='ws'},
        {path={'precast','WS','Seraph Blade'},family='ws'},
        {path={'precast','WS','Chant du Cygne'},family='ws'},
        {path={'precast','WS','Chant du Cygne','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Requiescat'},family='ws'},
        {path={'midcast','SIRD'},family='action'},
        {path={'midcast','Cure'},family='action'},
        {path={'midcast','Cure','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Cure','LightDayWeather'},family='action'},
        {path={'midcast','Cursna'},family='action'},
        {path={'midcast','Enhancing'},family='action'},
        {path={'midcast','Enhancing','Others'},family='action'},
        {path={'midcast','Enhancing','Skill'},family='action'},
        {path={'midcast','Enhancing','Gain'},family='action'},
        {path={'midcast','Refresh'},family='action'},
        {path={'midcast','Refresh','Others'},family='action'},
        {path={'midcast','Phalanx'},family='action'},
        {path={'midcast','Phalanx','Others'},family='action'},
        {path={'midcast','Stoneskin'},family='action'},
        {path={'midcast','Aquaveil'},family='action'},
        {path={'midcast','Enfeebling'},family='action'},
        {path={'midcast','Enfeebling','Skill'},family='action',variant='Skill'},
        {path={'midcast','Enfeebling','Duration'},family='action',variant='Duration'},
        {path={'midcast','Enfeebling','Accuracy'},family='action',variant='Accuracy'},
        {path={'midcast','Enfeebling','Immunobreak'},family='action',variant='Immunobreak'},
        {path={'midcast','Enfeebling','MND'},family='action'},
        {path={'midcast','Enfeebling','INT'},family='action'},
        {path={'midcast','Enfeebling','Saboteur'},family='action'},
        {path={'midcast','Elemental'},family='action'},
        {path={'midcast','Elemental','MagicAccuracy'},family='action',variant='MagicAccuracy'},
        {path={'midcast','Elemental','MagicBurst'},family='action'},
        {path={'midcast','RA'},family='action'},
        {path={'utility','Doom'},family='utility'},
    },
}

local function has_buff(buffs,id,name)
    if not buffs then return false end
    return buffs[id] or buffs[name] or buffs[name:lower()]
end

local function is_other_target(spell,context)
    local target=(context and context.target) or (spell and spell.target)
    return target and target.type and target.type~='SELF'
end

local function append_sird(paths,context)
    if context and context.modes and context.modes.SIRD=='On' then
        paths[#paths+1]={'midcast','SIRD'}
    end
    return paths
end

function M.action_paths(phase,spell,day_element,weather_element,context)
    if not spell then return end
    if spell.action_type=='Ranged Attack' or spell.type=='Ranged Attack' or spell.prefix=='/range' then
        return {{phase,'RA'}}
    end
    if spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill' then
        if phase=='precast' then
            local has_set=context and context.has_set
            local name=spell.english
            if name and (not has_set or has_set({'precast','WS',name})) then
                return {{'precast','WS',name}},'WS'
            end
            return {{'precast','WS'}},'WS'
        end
        return
    end
    if spell.action_type~='Magic' then return end
    if phase=='precast' then return fast_cast end

    -- Midcast routing.
    local name=spell.english or ''
    local skill=spell.skill
    local buffs=context and context.buffs
    local modes=context and context.modes
    local has_set=context and context.has_set

    if cures[spell.id] or name:match('^Cure') or name:match('^Curaga') then
        if day_element==light_element or weather_element==light_element then
            return append_sird({{'midcast','Cure'},{'midcast','Cure','LightDayWeather'}},context)
        end
        return append_sird({{'midcast','Cure'}},context)
    end
    if name=='Cursna' then
        return append_sird({{'midcast','Cursna'}},context)
    end
    if status_removals[name] and has_set and has_set({'midcast','StatusRemoval'}) then
        return append_sird({{'midcast','StatusRemoval'}},context)
    end

    if skill=='Enhancing Magic' or enspell_spells[name] or name:match('^Refresh')
        or name:match('^Phalanx') or name=='Stoneskin' or name=='Aquaveil' or name:match('^Gain%-') then
        local other=is_other_target(spell,context)
        local paths
        if name:match('^Refresh') then
            paths={other and has_set and has_set({'midcast','Refresh','Others'}) and {'midcast','Refresh','Others'}
                or {'midcast','Refresh'}}
        elseif name:match('^Phalanx') then
            paths={other and has_set and has_set({'midcast','Phalanx','Others'}) and {'midcast','Phalanx','Others'}
                or {'midcast','Phalanx'}}
        elseif name=='Stoneskin' then
            paths={{'midcast','Stoneskin'}}
        elseif name=='Aquaveil' then
            paths={{'midcast','Aquaveil'}}
        elseif name:match('^Gain%-') then
            paths={has_set and has_set({'midcast','Enhancing','Gain'}) and {'midcast','Enhancing','Gain'}
                or {'midcast','Enhancing'}}
        elseif enspell_spells[name] then
            paths={has_set and has_set({'midcast','Enhancing','Skill'}) and {'midcast','Enhancing','Skill'}
                or {'midcast','Enhancing'}}
        elseif other and has_set and has_set({'midcast','Enhancing','Others'}) then
            paths={{'midcast','Enhancing','Others'}}
        else
            paths={{'midcast','Enhancing'}}
        end
        if not has_set or has_set(paths[1]) then
            return append_sird(paths,context)
        end
        return append_sird({{'midcast','Enhancing'}},context)
    end

    if skill=='Enfeebling Magic' or enfeeb_mnd[name] or enfeeb_int[name] then
        local enf_mode=modes and modes.Enfeebling or 'Potency'
        local casting_mode=modes and modes.Casting or 'Normal'
        local paths={{'midcast','Enfeebling'}}
        local chosen_mode='Enfeebling'
        if casting_mode=='MagicAccuracy' and enf_mode=='Potency' then
            chosen_mode='Casting'
            if has_set and has_set({'midcast','Enfeebling','Accuracy'}) then
                paths[#paths+1]={'midcast','Enfeebling','Accuracy'}
            end
        elseif enf_mode=='Potency' then
            if enfeeb_skill[name] and (not has_set or has_set({'midcast','Enfeebling','Skill'})) then
                paths[#paths+1]={'midcast','Enfeebling','Skill'}
            elseif enfeeb_mnd[name] and (not has_set or has_set({'midcast','Enfeebling','MND'})) then
                paths[#paths+1]={'midcast','Enfeebling','MND'}
            elseif enfeeb_int[name] and (not has_set or has_set({'midcast','Enfeebling','INT'})) then
                paths[#paths+1]={'midcast','Enfeebling','INT'}
            end
        end
        if has_buff(buffs,454,'Saboteur') then
            paths[#paths+1]={'midcast','Enfeebling','Saboteur'}
        end
        return append_sird(paths,context),chosen_mode
    end

    if skill=='Elemental Magic' then
        local paths={{'midcast','Elemental'}}
        if modes and modes.Burst=='On' then
            paths[#paths+1]={'midcast','Elemental','MagicBurst'}
        end
        return append_sird(paths,context),'Casting'
    end
end

function M.status_paths(status,context)
    if status==0 or status=='Idle' then return idle end
    if status==1 or status=='Engaged' then
        if not context then return engaged end
        local sub=context.sub
        local has_set=context.has_set
        local paths={engaged[1]}
        if (sub=='NIN' or sub=='DNC') and has_set and has_set({'engaged','DW'}) then
            -- The DW set holds only what changes, laid over the engaged set (Jason, 2026-12-06).
            paths[#paths+1]={'engaged','DW'}
        end
        for id,name in pairs(enspell_buffs) do
            if has_buff(context.buffs,id,name) then
                paths[#paths+1]={'engaged','Enspell'}
                break
            end
        end
        return paths
    end
end

function M.action_overlays(phase,spell,ctx,add)
    local name,skill,buffs=spell.english or '',spell.skill,ctx.buffs
    if phase=='precast' and spell.action_type=='Magic' then
        if name:match('^Cure') or name:match('^Curaga') then add('precast','FC','Cure')
        elseif name:match('storm') then add('precast','FC','Storm')
        elseif skill=='Enhancing Magic' and not (status_removals[name] and ctx.has_set({'midcast','StatusRemoval'})) then add('precast','FC','Enhancing')
        elseif skill=='Elemental Magic' then add('precast','FC','Elemental') end
        if ctx.settings and ctx.settings.features.rdm.quick_magic and ctx.modes.Burst~='On'
            and (name:match('^Raise') or status_removals[name] or name=='Dispel' or name=='Cursna') then
            add('precast','FC','QuickMagic')
        end
    elseif phase=='precast' and name=='Convert' then
        add('precast','JA','Convert','Murgleis')
    elseif phase=='midcast' then
        local self=spell.target and spell.target.type=='SELF'
        if name:match('^Cure') and self then add('midcast','Cure','Self') end
        if name:match('^Curaga') then add('midcast','Curaga') end
        if skill=='Enfeebling Magic' then
            if buffs[494] or buffs.stymie then add('midcast','Enfeebling','Stymie') end
            if ctx.modes.SleepMode=='Duration' and (name:match('^Sleep') or name=='Break') then
                add('midcast','Enfeebling','SleepDuration')
            end
        elseif skill=='Dark Magic' then
            add('midcast','Dark')
            for _,family in ipairs({'Drain','Aspir','Stun','Absorb-TP'}) do
                if name==family or name:sub(1,#family+1)==family..' ' then add('midcast',family) end
            end
        elseif skill=='Enhancing Magic' and not (status_removals[name] and ctx.has_set({'midcast','StatusRemoval'})) then
            local is_skill_or_potency=name:match('^Phalanx') or name=='Stoneskin' or name=='Aquaveil'
                or name:match('^Gain%-') or enspell_spells[name]
            local has_refresh=name:match('^Refresh') and (ctx.has_set({'midcast','Refresh'})
                or (not self and ctx.has_set({'midcast','Refresh','Others'})))
            if not is_skill_or_potency and not has_refresh then
                add('midcast','Enhancing','Duration')
            end
            if not self and (buffs[419] or buffs.composure) then add('midcast','Enhancing','ComposureOther') end
            if name:match('Spikes$') then add('midcast','Enhancing','Spikes') end
            if name:match('^Regen') then add('midcast','Regen')
            elseif name:match('^Protect') or name:match('^Shell') then add('midcast','ProtectShell')
            elseif name:match('storm') then add('midcast','Storm')
            elseif name:match('^Bar') then
                local normalized=name:gsub('ra$','')
                local elements={Barfire=true,Barblizzard=true,Baraero=true,Barstone=true,Barthunder=true,Barwater=true,
                    Barfira=true,Barblizzara=true,Baraera=true,Barstonra=true,Barthundra=true,Barwatera=true}
                add('midcast',(elements[name] or elements[normalized]) and 'BarElement' or 'BarStatus')
            end
        end
    end
end

function M.status_overlays(phase,ctx,add)
    if phase=='idle' then
        local mpp=ctx.player.mpp
        if type(mpp)=='number' and mpp<=ctx.settings.features.rdm.latent_refresh_mpp then add('idle','LatentRefresh') end
        if ctx.buffs[187] then add('idle','Sublimation') end
    elseif ctx.modes.EnspellMode~='Normal' and ctx.modes.EnspellMode and ctx.buffs then
        local enspell=false
        for id,name in pairs(enspell_buffs) do
            if has_buff(ctx.buffs,id,name) then enspell=true; break end
        end
        if enspell then
            add('engaged','Enspell',ctx.modes.EnspellMode)
        end
    end
end

local enfeeble_timer_durations={
    ['Sleep']=60,['Sleep II']=90,['Sleepga']=60,
    ['Bind']=60,['Break']=30,['Gravity']=120,['Gravity II']=120,
}
local midcast_enfeeble

function M.reset()
    midcast_enfeeble=nil
end

function M.precast_intercept(spell,ctx,env)
    if not (ctx and ctx.settings and ctx.settings.features.rdm.self_phalanx_upgrade) then return false end
    if spell and spell.action_type=='Magic' and spell.english=='Phalanx II'
        and spell.target and spell.target.type=='SELF' then
        env.cancel_spell()
        env.windower.send_command('input /ma "Phalanx" <me>')
        return true
    end
    return false
end

function M.on_midcast(spell,ctx)
    if not (spell and spell.action_type=='Magic' and enfeeble_timer_durations[spell.english]) then
        midcast_enfeeble=nil
        return
    end
    local buffs=ctx and ctx.buffs
    midcast_enfeeble={
        name=spell.english,
        saboteur=has_buff(buffs,454,'Saboteur') and true or false,
        composure=has_buff(buffs,419,'Composure') and true or false,
    }
end

function M.aftercast(spell,ctx,env)
    local recorded=midcast_enfeeble
    midcast_enfeeble=nil
    if not (ctx and ctx.settings and ctx.settings.features.rdm.enfeeble_timers) then return end
    if not spell or spell.action_type~='Magic' or spell.interrupted then return end
    local name=spell.english
    local base=enfeeble_timer_durations[name]
    if not base then return end
    local buffs=ctx.buffs
    local saboteur=(recorded and recorded.name==name and recorded.saboteur) or has_buff(buffs,454,'Saboteur')
    local composure=(recorded and recorded.name==name and recorded.composure) or has_buff(buffs,419,'Composure')
    local duration=base
    if saboteur then duration=duration*2 end
    if composure then duration=math.floor(duration*1.2+0.5) end
    local target_name=(spell.target and spell.target.name) or 'Target'
    target_name=tostring(target_name):gsub('"','')
    if env.windower and env.windower.send_command then
        pcall(env.windower.send_command,('timers c "%s [%s]" %d down'):format(name,target_name,duration))
    end
end

return M
