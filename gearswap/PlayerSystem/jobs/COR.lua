-- Wave 2 COR routes: Phantom Roll/Luzaf, Quick Draw modes & weather, Flurry preshot, TripleShot/Aftermath midshot, Elemental WS.
local M={id=17}

local shot_elements={
    ['Fire Shot']=0,['Ice Shot']=1,['Wind Shot']=2,['Earth Shot']=3,
    ['Thunder Shot']=4,['Water Shot']=5,['Light Shot']=6,['Dark Shot']=7,
}
local special_rolls={
    ["Caster's Roll"]=true,["Courser's Roll"]=true,["Blitzer's Roll"]=true,
    ["Tactician's Roll"]=true,["Allies' Roll"]=true,
}
local cor_jas={
    ['Wild Card']=true,['Random Deal']=true,['Snake Eye']=true,
    ['Fold']=true,['Triple Shot']=true,['Crooked Cards']=true,
}
local ws_weather={['Leaden Salute']=7,['Wildfire']=0}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    commands={
        ['ps.help']={},['ps.status']={},['ps.mode']={},['ps.cycle']={},
        ['ps.weapon']={},['ps.lock']={},['ps.toggle']={},
    },
    mode_order={
        Engaged={'Normal','Accuracy','Defensive','Safe','SubtleBlow','PDL'},
        Idle={'Normal','Defensive','Recovery','Regen','Refresh','TPGun'},
        RollMode={'Adaptive','PreserveTP','AllowSwap'},
        RollGear={'Normal','Duration','Recast'},
        WS={'Normal','Accuracy','HighBuff','PDL'},
        MainQD={'Light','Dark','Fire','Ice','Wind','Earth','Thunder','Water'},
        AltQD={'Dark','Light','Fire','Ice','Wind','Earth','Thunder','Water'},
        Ranged={'Normal','Accuracy','Crit','StoreTP','HighAccuracy'},
        QD={'Damage','Accuracy','StoreTP','Enhance','TH'},
        Luzaf={'On','Off'},
        Flurry={'Auto','Flurry0','Flurry1','Flurry2'},
    },
    mode_defaults={Ranged='Normal',QD='Damage',Luzaf='On',Flurry='Auto',RollGear='Normal'},
    destinations={
        {path={'midcast','RA','Ammo','Normal'},family='action',sparse=true},
        {path={'midcast','RA','Ammo','Accuracy'},family='action',sparse=true},
        {path={'precast','WS','Ammo','Ranged'},family='ws',sparse=true},
        {path={'precast','WS','Ammo','Magic'},family='ws',sparse=true},
        {path={'precast','WS','Ammo','Melee'},family='ws',sparse=true},
        {path={'precast','JA','Quick Draw','Ammo'},family='action',sparse=true},
        {path={'idle','Regen'},family='status',sparse=true},
        {path={'idle','Refresh'},family='status',sparse=true},
        {path={'idle','TPGun'},family='status',sparse=true},
        {path={'engaged','Safe'},family='status',sparse=true},
        {path={'engaged','SubtleBlow'},family='status',sparse=true},
        {path={'engaged','PDL'},family='status',sparse=true},
        {path={'precast','JA','Double-Up','LowEnmity'},family='action',sparse=true},
        {path={'precast','JA','Fold','DoubleBust'},family='action',sparse=true},
        {path={'precast','JA','Quick Draw','Enhance'},family='action',sparse=true},
        {path={'precast','JA','Quick Draw','TH'},family='action',sparse=true},
        {path={'precast','JA','Quick Draw','Elemental'},family='action',sparse=true},
        {path={'precast','JA','Waltz','Self'},family='action',sparse=true},
        {path={'precast','JA','Waltz','Other'},family='action',sparse=true},
        {path={'precast','JA','Step'},family='action',sparse=true},
        {path={'precast','JA','Phantom Roll','Duration'},family='action',sparse=true},
        {path={'precast','JA','Phantom Roll','Recast'},family='action',sparse=true},
        {path={'midcast','RA','TripleShot','Critical'},family='action',sparse=true},
        {path={'midcast','RA','TrueShot'},family='action',sparse=true},
        {path={'midcast','RA','StoreTP'},family='action',sparse=true},
        {path={'midcast','RA','HighAccuracy'},family='action',sparse=true},
        {path={'precast','WS','MaxTP'},family='ws',sparse=true},
        {path={'precast','WS','HighBuff'},family='ws',variant='HighBuff',sparse=true},
        {path={'precast','WS','PDL'},family='ws',variant='PDL',sparse=true},
        {path={'precast','JA','Phantom Roll','Weapon'},family='action',sparse=true},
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
        {path={'precast','FC','Utsusemi'},family='action'},
        {path={'precast','RA'},family='action'},
        {path={'precast','RA','Flurry1'},family='action',variant='Flurry1'},
        {path={'precast','RA','Flurry2'},family='action',variant='Flurry2'},
        {path={'precast','JA','Phantom Roll'},family='action'},
        {path={'precast','JA','Phantom Roll','Luzaf'},family='action'},
        {path={'precast','JA','Phantom Roll','CrookedCards'},family='action'},
        {path={'precast','JA',"Caster's Roll"},family='action'},
        {path={'precast','JA',"Courser's Roll"},family='action'},
        {path={'precast','JA',"Blitzer's Roll"},family='action'},
        {path={'precast','JA',"Tactician's Roll"},family='action'},
        {path={'precast','JA',"Allies' Roll"},family='action'},
        {path={'precast','JA','Quick Draw'},family='action'},
        {path={'precast','JA','Quick Draw','Damage'},family='action',variant='Damage'},
        {path={'precast','JA','Quick Draw','Accuracy'},family='action',variant='Accuracy'},
        {path={'precast','JA','Quick Draw','StoreTP'},family='action',variant='StoreTP'},
        {path={'precast','JA','Quick Draw','Weather'},family='action'},
        {path={'precast','JA','Wild Card'},family='action'},
        {path={'precast','JA','Random Deal'},family='action'},
        {path={'precast','JA','Snake Eye'},family='action'},
        {path={'precast','JA','Fold'},family='action'},
        {path={'precast','JA','Triple Shot'},family='action'},
        {path={'precast','JA','Crooked Cards'},family='action'},
        {path={'precast','WS'},family='ws'},
        {path={'precast','WS','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Leaden Salute'},family='ws'},
        {path={'precast','WS','Leaden Salute','Weather'},family='ws'},
        {path={'precast','WS','Wildfire'},family='ws'},
        {path={'precast','WS','Wildfire','Weather'},family='ws'},
        {path={'precast','WS','Last Stand'},family='ws'},
        {path={'precast','WS','Last Stand','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Savage Blade'},family='ws'},
        {path={'precast','WS','Savage Blade','Accuracy'},family='ws',variant='Accuracy'},
        {path={'precast','WS','Aeolian Edge'},family='ws'},
        {path={'precast','WS','Hot Shot'},family='ws'},
        {path={'precast','WS','Evisceration'},family='ws'},
        {path={'precast','WS','Requiescat'},family='ws'},
        {path={'midcast','RA'},family='action'},
        {path={'midcast','RA','Accuracy'},family='action',variant='Accuracy'},
        {path={'midcast','RA','Crit'},family='action',variant='Crit'},
        {path={'midcast','RA','TripleShot'},family='action'},
        {path={'midcast','RA','Aftermath'},family='action'},
        {path={'midcast','Cure'},family='action'},
        {path={'midcast','Utsusemi'},family='action'},
        {path={'utility','Doom'},family='utility'},
    },
}

local function has_buff(buffs,id,name)
    if not buffs then return false end
    return buffs[id] or buffs[name] or buffs[name:lower()]
end

local landed_sleep={[127]=true,[236]=true,[237]=true,[277]=true,[278]=true,[320]=true}

M.events={
    action=function(ctx,action)
        local cor=ctx and ctx.settings and ctx.settings.features and ctx.settings.features.cor
        if not (cor and cor.light_shot_timer and ctx.send_command) then return end
        if not (action and ctx.player and action.actor_id==ctx.player.id
            and action.category==6 and action.param==131) then return end
        for _,target in ipairs(action.targets or {}) do
            for _,act in ipairs(target.actions or {}) do
                if landed_sleep[act.message] then
                    local mob=(ctx.mob_by_id and target.id and ctx.mob_by_id(target.id)) or ctx.current_target
                    local tname=tostring((mob and mob.name) or 'Target'):gsub('"','')
                    pcall(ctx.send_command,('timers c "Light Shot [%s]" 60 down'):format(tname))
                    return
                end
            end
        end
    end,
}

function M.action_paths(phase,spell,day_element,weather_element,context)
    if not spell then return end
    local name=spell.english or ''
    local has_set=context and context.has_set
    local buffs=context and context.buffs
    local modes=context and context.modes

    if spell.action_type=='Ranged Attack' or spell.type=='Ranged Attack' or spell.prefix=='/range' then
        if phase=='precast' then
            local flurry_mode=modes and modes.Flurry or 'Auto'
            if flurry_mode=='Flurry0' then
                return {{'precast','RA'}}
            end
            if flurry_mode~='Auto' then
                return {{'precast','RA'}},'Flurry'
            end
            if has_buff(buffs,581,'Flurry II') and (not has_set or has_set({'precast','RA','Flurry2'})) then
                return {{'precast','RA','Flurry2'}}
            end
            if has_buff(buffs,265,'Flurry') and (not has_set or has_set({'precast','RA','Flurry1'})) then
                return {{'precast','RA','Flurry1'}}
            end
            return {{'precast','RA'}}
        end
        local paths={{'midcast','RA'}}
        if has_buff(buffs,467,'Triple Shot') then paths[#paths+1]={'midcast','RA','TripleShot'} end
        if has_buff(buffs,272,'Aftermath: Lv.3') or has_buff(buffs,271,'Aftermath: Lv.2')
            or has_buff(buffs,270,'Aftermath: Lv.1') then
            paths[#paths+1]={'midcast','RA','Aftermath'}
        end
        return paths,'Ranged'
    end

    if spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill' then
        if phase=='precast' then
            local ws_mode=modes and modes.WS or 'Normal'
            local has_named_variant=ws_mode~='Normal' and has_set and has_set({'precast','WS',name,ws_mode})
            local base=(name~='' and (not has_set or has_set({'precast','WS',name}) or has_named_variant))
                and {'precast','WS',name} or {'precast','WS'}
            local paths={base}
            if (ws_mode=='HighBuff' or ws_mode=='PDL') and base[3]==name and not has_named_variant
                and (not has_set or has_set({'precast','WS',ws_mode})) then
                paths[#paths+1]={'precast','WS',ws_mode}
            end
            local elem=ws_weather[name]
            if elem and (day_element==elem or weather_element==elem) and (not has_set or has_set({'precast','WS',name,'Weather'})) then
                paths[#paths+1]={'precast','WS',name,'Weather'}
            end
            return paths,'WS'
        end
        return
    end

    if spell.type=='CorsairRoll' or spell.action_type=='Ability' or spell.prefix=='/jobability'
        or spell.type=='CorsairShot' then
        if phase~='precast' then return end
        if spell.type=='CorsairRoll' or name:match('Roll$') or name=='Double-Up' then
            local paths={{'precast','JA','Phantom Roll'}}
            local roll_gear=modes and modes.RollGear or 'Normal'
            if roll_gear=='Duration' and (not has_set or has_set({'precast','JA','Phantom Roll','Duration'})) then
                paths[#paths+1]={'precast','JA','Phantom Roll','Duration'}
            elseif roll_gear=='Recast' and name~='Double-Up'
                and (not has_set or has_set({'precast','JA','Phantom Roll','Recast'})) then
                paths[#paths+1]={'precast','JA','Phantom Roll','Recast'}
            end
            if not modes or modes.Luzaf=='On' then
                paths[#paths+1]={'precast','JA','Phantom Roll','Luzaf'}
            end
            if special_rolls[name] and (not has_set or has_set({'precast','JA',name})) then
                paths[#paths+1]={'precast','JA',name}
            end
            if name~='Double-Up' and has_buff(buffs,601,'Crooked Cards') then
                paths[#paths+1]={'precast','JA','Phantom Roll','CrookedCards'}
            end
            return paths
        end
        if spell.type=='CorsairShot' or shot_elements[name] then
            local qd_mode=modes and modes.QD or 'Damage'
            local paths={{'precast','JA','Quick Draw'}}
            local use_mode='QD'
            if (name=='Light Shot' or name=='Dark Shot') and qd_mode=='Damage'
                and (not has_set or has_set({'precast','JA','Quick Draw','Accuracy'})) then
                paths[1]={'precast','JA','Quick Draw','Accuracy'}
                use_mode=nil
            end
            local elem=shot_elements[name]
            if elem and (day_element==elem or weather_element==elem) then
                paths[#paths+1]={'precast','JA','Quick Draw','Weather'}
            end
            return paths,use_mode
        end
        if cor_jas[name] then return {{'precast','JA',name}} end
        return
    end

    if spell.action_type~='Magic' then return end
    if phase=='precast' then
        if name:match('^Utsusemi') and (not has_set or has_set({'precast','FC','Utsusemi'})) then
            return {{'precast','FC','Utsusemi'}}
        end
        return {{'precast','FC'}}
    end
    if name:match('^Utsusemi') then return {{'midcast','Utsusemi'}} end
    if name:match('^Cure') or name:match('^Curaga') or name=='Wild Carrot' or name=='Healing Breeze' then
        return {{'midcast','Cure'}}
    end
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
    local name,skill,buffs=spell.english or '',spell.skill,ctx.buffs
    local bust_count=tonumber(buffs[309]) or tonumber(buffs.Bust) or tonumber(buffs.bust) or 0
    if phase=='precast' and name=='Double-Up' then add('precast','JA','Double-Up','LowEnmity')
    elseif phase=='precast' and name=='Fold' and bust_count>=2 then add('precast','JA','Fold','DoubleBust')
    elseif phase=='precast' and name:match('Waltz') then
        add('precast','JA','Waltz',spell.target and spell.target.type=='SELF' and 'Self' or 'Other')
    elseif phase=='precast' and (name:match('Step$') or name=='Quickstep') then add('precast','JA','Step')
    elseif phase=='precast' and shot_elements[name] and name~='Light Shot' and name~='Dark Shot' then
        add('precast','JA','Quick Draw','Elemental')
    elseif phase=='midcast' and (spell.action_type=='Ranged Attack' or spell.prefix=='/range') then
        if ctx.true_shot and ctx.true_shot(ctx,'cor') then add('midcast','RA','TrueShot') end
        if ctx.equipment.range=='Armageddon' and has_buff(buffs,272,'Aftermath: Lv.3')
            and has_buff(buffs,467,'Triple Shot') then add('midcast','RA','TripleShot','Critical') end
    end
end

return M
