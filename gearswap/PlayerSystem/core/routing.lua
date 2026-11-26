local M={}
local weapon_slots={main=true,sub=true,range=true,ammo=true}
local crisis_buffs={{28,'terror'},{7,'petrification'},{2,'sleep'},{19,'sleep'},{10,'stun'}}
local shadow_buffs={{446,'copy image (4+)'},{445,'copy image (3)'},{444,'copy image (2)'},{66,'copy image'}}
local mode_names={idle='Idle',engaged='Engaged',casting='Casting',ws='WS'}
local default_mode_order={
    Idle={'Normal','Defensive','Recovery'}, Engaged={'Normal','Accuracy','Defensive'},
    Casting={'Normal','MagicAccuracy'}, WS={'Normal','Accuracy'},
}
local default_mode_labels={idle='Idle',engaged='Engaged',casting='Casting',ws='WS',defense='Defense'}

function M.new(env,reader,job,notify,tier)
    local state={}
    local order=reader.copy(default_mode_order)
    local th_choices=job.id==6 and {'None','Tag','Fulltime','SATA'} or {'None','Tag','Fulltime'}
    local pairing_modes=job.options and job.options.pairing_modes or {}
    local pairing_values,current_subjob
    local labels=reader.copy(default_mode_labels)
    for family,choices in pairs((job.options and job.options.mode_order) or {}) do
        order[family]=reader.copy(choices)
        labels[family:lower()]=family
    end

    function state.reset()
        state.modes={Idle='Normal',Engaged='Normal',Casting='Normal',WS='Normal'}
        for family,choices in pairs(order) do
            if choices[1] and not state.modes[family] then state.modes[family]=choices[1] end
        end
        for family,value in pairs((job.options and job.options.mode_defaults) or {}) do
            state.modes[family]=value
        end
        pairing_values,current_subjob={},nil
        state.warned={}
        state.weapon,state.weapon_lock,state.defense_selection,state.defense_lock=nil,nil,nil,nil
    end
    state.reset()

    function state.select_subjob(subjob)
        if not subjob or subjob==current_subjob then return end
        for family in pairs(pairing_modes) do
            if current_subjob then pairing_values[current_subjob][family]=state.modes[family] end
        end
        current_subjob=subjob
        pairing_values[subjob]=pairing_values[subjob] or {}
        for family in pairs(pairing_modes) do
            state.modes[family]=pairing_values[subjob][family] or order[family][1]
        end
    end

    local function warning(key,message)
        if state.warned[key] then return end
        state.warned[key]=true
        notify(message)
    end
    local function active(name,id)
        local buffs=env.buffactive or {}
        return (id and buffs[id]) or buffs[name]
    end
    local function status_base(status)
        return (status==1 or status=='Engaged') and 'engaged' or 'idle'
    end
    local function definition(candidate,path)
        local id=path and candidate.lookup(path)
        return id and candidate.resolved.definitions[id]
    end
    local function selected_weapon(candidate)
        return state.weapon and definition(candidate,{'weapons',state.weapon})
    end
    local function native_disabled(slot)
        local host=env.gearswap
        local slot_id=host.slot_map and host.slot_map[slot]
        return slot_id~=nil and host.disable_table and host.disable_table[slot_id]
    end
    function state.is_ranged(spell)
        if not spell then return false end
        local ws=spell.type=='WeaponSkill' or spell.action_type=='WeaponSkill' or spell.prefix=='/weaponskill'
        local resources=env.gearswap.res.weapon_skills
        local skill=spell.skill or (ws and resources and resources[spell.id] and resources[spell.id].skill)
        return spell.action_type=='Ranged Attack' or spell.type=='Ranged Attack'
            or spell.prefix=='/range' or (ws and (skill==25 or skill==26 or skill=='Archery' or skill=='Marksmanship'))
    end
    local function protected(candidate,item)
        local item_name=type(item)=='table' and item.name or item
        if type(item_name)~='string' then return end
        for _,name in ipairs(candidate.settings.protections.protected_ammo) do
            if item_name:lower()==name:lower() then return name end
        end
    end

    local function lower_name(item)
        local name=type(item)=='table' and item.name or item
        return type(name)=='string' and name:lower() or nil
    end

    function state.apply(candidate,paths,context)
        local gear,applied={},{}
        local weapon=selected_weapon(candidate)
        local function layer(path,only_weapons)
            local set=definition(candidate,path)
            if not set then return end
            for slot,provenance in pairs(set.provenance) do
                if not provenance.omitted and (not only_weapons or weapon_slots[slot]) then
                    gear[slot]=provenance.empty and env.empty or reader.copy(set.equipment[slot])
                end
            end
            applied[#applied+1]=path
        end
        local base=paths and paths[1]
        local engaged=status_base(context.status)=='engaged'
        local function optional(path)
            if not path then return end
            if definition(candidate,path) then layer(path)
            elseif not context.inspect then warning(table.concat(path,'.'),
                table.concat(path,'.')..' has no declared set.') end
        end
        if base then
            local family=context.mode or mode_names[base[1]] or 'Casting'
            local variant=state.modes[family]
            local idle_default=(job.options and job.options.mode_defaults or {}).Idle or 'Normal'
            local town={'idle','Town'}
            local town_default=#base==1 and base[1]=='idle' and variant==idle_default and tier.town(candidate,context)
            if town_default and definition(candidate,town) then
                base=town
            elseif variant and variant~='Normal' then
                local qualified=reader.copy(base)
                qualified[#qualified+1]=variant
                if definition(candidate,qualified) then base=qualified end
            end
            layer(base)
            if town_default and not definition(candidate,town) then optional(town) end
            for i=2,#paths do layer(paths[i]) end
        end
        if not context.restore then
            optional(tier.belt(candidate,context))
            local moonshade=lower_name(gear.ear1)=='moonshade earring' and 'ear1'
                or lower_name(gear.ear2)=='moonshade earring' and 'ear2'
            if moonshade and tier.max_tp(candidate,state.weapon,context.spell) then
                local path={'overlay','MaxTP'}
                local overlay=definition(candidate,path)
                if overlay then
                    local replacement=overlay.equipment.ear1 or overlay.equipment.ear2
                    local other=moonshade=='ear1' and 'ear2' or 'ear1'
                    local equipped=env.player and env.player.equipment or {}
                    local other_item=gear[other] or equipped[other]
                        or equipped[other=='ear1' and 'left_ear' or 'right_ear']
                    local name=lower_name(replacement)
                    if name and name~=lower_name(other_item) and name~='moonshade earring' then
                        gear[moonshade]=reader.copy(replacement)
                        applied[#applied+1]=path
                    end
                else
                    optional(path)
                end
            end
        end
        if tier.lugra(candidate,context,engaged) then optional({'overlay','Lugra'}) end
        local info=context.tier or {}
        local th_target=context.restore and info.current_target or nil
        if not context.restore and context.spell then th_target=context.spell.target end
        local action_th=not context.restore and context.spell and
            (context.phase=='midcast' or context.phase=='precast' and context.spell.action_type~='Magic')
        if (context.restore and engaged or action_th)
            and tier.th(candidate,state.modes.TH,th_target,env.buffactive or {},context.restore and engaged) then
            layer({'utility','TH'})
        end
        if context.restore then
            if tier.kite(candidate,engaged) then optional({'utility','Kiting'}) end
            if state.weapon then layer({'weapons',state.weapon},true) end
            if not (env.midaction and env.midaction()) and not (env.pet_midaction and env.pet_midaction()) then
                optional(tier.received(candidate))
            end
        end
        if state.defense_lock then layer(state.defense_lock) end
        local protections=candidate.settings.protections
        if protections.crisis_defense then
            for _,buff in ipairs(crisis_buffs) do
                if active(buff[2],buff[1]) then
                    local path=state.defense_selection or {status_base(context.status),'Defensive'}
                    if definition(candidate,path) then layer(path)
                    else warning('crisis','Crisis defense has no declared defensive set.') end
                    break
                end
            end
        end
        if tier.sleep(candidate,context,state.cancel_buff) then optional({'utility','SleepWakeUp'}) end
        if protections.doom_hold and active('doom',15) then layer({'utility','Doom'}) end
        if state.weapon_lock then
            gear.main,gear.sub,gear.range=nil,nil,nil
            if weapon and weapon.provenance.ammo and not weapon.provenance.ammo.omitted then gear.ammo=nil end
        end
        if context.deliberate_weapon and state.weapon then layer({'weapons',state.weapon},true) end
        for slot in pairs(gear) do
            if tier.no_swap(candidate,slot) then gear[slot]=nil end
        end
        if context.inspect then return gear end
        if protections.ammo_guard and state.is_ranged(context.spell) then
            local name=protected(candidate,gear.ammo)
            if context.precast then
                local equipped=env.player and env.player.equipment and env.player.equipment.ammo
                name=name or protected(candidate,equipped)
                    or (context.followup and protected(candidate,context.followup.ammo))
                if name then
                    env.cancel_spell()
                    notify('Ranged action cancelled: protected ammo '..name..'.')
                    return false
                end
            elseif name then
                -- The action may already be committed. Leave its existing ammo intact.
                gear.ammo=nil
            end
        end
        for slot in pairs(gear) do
            if native_disabled(slot) then gear[slot]=nil end
        end
        candidate.last_paths=applied
        if next(gear) then env.equip(gear) end
        return true
    end

    function state.buff_cancel(candidate,phase,spell)
        local enabled=candidate.settings.protections.buff_cancel
        if not enabled or not spell then return end
        local id
        if phase=='precast' and (spell.english=='Spectral Jig'
            or (spell.english=='Monomi: Ichi' and type(enabled)=='table' and enabled.monomi)) and active('sneak',71) then
            id=71
        elseif phase=='midcast' and spell.english=='Utsusemi: Ichi' then
            for _,shadow in ipairs(shadow_buffs) do
                if active(shadow[2],shadow[1]) then id=shadow[1]; break end
            end
        end
        if not id then return end
        if state.cancel_buff(id) and spell.english=='Spectral Jig' and env.cast_delay then env.cast_delay(0.2) end
    end

    function state.cancel_buff(id)
        local packets=env.windower and env.windower.packets
        if not packets or type(packets.inject_outgoing)~='function' then
            warning('cancel','Buff cancellation requires Windower packet injection.')
            return
        end
        local ok,result=pcall(packets.inject_outgoing,0x0F1,
            string.char(0xF1,0x04,0,0,id%256,math.floor(id/256),0,0))
        if not ok or result==false then
            warning('cancel','Buff cancellation could not inject the Windower packet.')
            return
        end
        return true
    end

    local function choices(candidate,family)
        if family=='TH' then
            if candidate.settings.features.th.enabled and definition(candidate,{'utility','TH'}) then return th_choices end
            return
        end
        return order[family]
    end

    function state.ready(candidate)
        labels.th='TH'
        state.modes.TH=choices(candidate,'TH') and 'None' or nil
    end

    function state.refresh_safe(candidate)
        if state.weapon and not selected_weapon(candidate) then return nil,'selected Weapon Set is missing' end
        if state.defense_lock and not definition(candidate,state.defense_lock) then return nil,'Defense Lock set is missing' end
        return true
    end

    function state.command(candidate,name,args,status,in_action,action_spell,status_context)
        local restore={restore=not in_action,status=status,spell=action_spell,tier=status_context}
        if name=='mode' then
            local family,value=args:match('^(%S+)%s+(.+)$')
            if not family and args:lower()=='th' then
                return state.command(candidate,'cycle',args,status,in_action,action_spell,status_context)
            end
            family=family and labels[family:lower()]
            local selected
            local available=choices(candidate,family)
            if available then
                value=value:lower()
                if family=='TH' and job.id==16 then
                    value=({on='fulltime',off='none'})[value] or value
                end
                for _,option in ipairs(available) do
                    if option:lower()==value then selected=option; break end
                end
            end
            if family=='Defense' and (value:lower()=='idle' or value:lower()=='engaged') then
                local path={value:lower(),'Defensive'}
                if not definition(candidate,path) then return nil,'Defensive set is missing.' end
                state.defense_selection=path
                if state.defense_lock then state.defense_lock=path end
            elseif selected then
                state.modes[family]=selected
            else
                return nil,'Unsupported mode or value.'
            end
        elseif name=='cycle' then
            local family=labels[args:lower()]
            local available=family and choices(candidate,family)
            if args:lower()=='weapon' then
                local weapons={}
                for _,entry in pairs(candidate.resolved.paths) do
                    if #entry.path==2 and entry.path[1]=='weapons' and type(entry.path[2])=='string' then
                        weapons[#weapons+1]=entry.path[2]
                    end
                end
                table.sort(weapons)
                if #weapons==0 then return nil,'No Weapon Sets are declared.' end
                local next_weapon=weapons[1]
                for i,value in ipairs(weapons) do
                    if value==state.weapon then next_weapon=weapons[i%#weapons+1]; break end
                end
                return state.command(candidate,'weapon',next_weapon,status,in_action,action_spell,status_context)
            end
            if not available then return nil,'Unsupported cycle mode.' end
            local next_value=available[1]
            for i,value in ipairs(available) do
                if value==state.modes[family] then next_value=available[i%#available+1]; break end
            end
            state.modes[family]=next_value
        elseif name=='weapon' then
            if not definition(candidate,{'weapons',args}) then return nil,'Unknown Weapon Set '..args..'.' end
            state.weapon=args
            restore.deliberate_weapon=true
        elseif name=='lock' and args:lower()=='weapon' then
            state.weapon_lock=not state.weapon_lock
        elseif name=='lock' and args:lower()=='defense' then
            if state.defense_lock then state.defense_lock=nil
            else
                local path=state.defense_selection or {status_base(status),'Defensive'}
                if not definition(candidate,path) then return nil,'Defensive set is missing.' end
                state.defense_lock=path
            end
        else
            return nil,'Unsupported mode or lock command.'
        end
        if not in_action or restore.deliberate_weapon then
            state.apply(candidate,not in_action and job.status_paths(status,status_context),restore)
        end
        return true
    end

    function state.supports_command(candidate,command,args,main_job,sub_job)
        args=args or {}
        if command=='ps.mode' then
            local raw=tostring(args[1] or ''):lower()
            local family=labels[raw]
            if not family then return false,'Unsupported mode '..tostring(args[1])..'.' end
            if family=='Defense' then
                local side=args[2] and tostring(args[2]):lower()
                if side and side~='idle' and side~='engaged' then return false,'Unsupported defense mode '..tostring(args[2])..'.' end
                local has_idle=definition(candidate,{'idle','Defensive'})~=nil
                local has_eng=definition(candidate,{'engaged','Defensive'})~=nil
                if (side=='idle' and not has_idle) or (side=='engaged' and not has_eng) or (not side and not has_idle and not has_eng) then
                    return false,'Defensive set is missing.'
                end
                return true
            end
            local available=choices(candidate,family)
            if not available then return false,'Unsupported mode '..tostring(args[1])..'.' end
            if #args==2 then
                local choice=tostring(args[2]):lower()
                if family=='TH' and job.id==16 then choice=({on='fulltime',off='none'})[choice] or choice end
                for _,option in ipairs(available) do
                    if option:lower()==choice then return true end
                end
                return false,'Unsupported mode value '..tostring(args[2])..'.'
            end
            return true
        elseif command=='ps.cycle' then
            local raw=tostring(args[1] or ''):lower()
            if raw=='weapon' then
                for _,entry in pairs(candidate.resolved.paths) do
                    if #entry.path==2 and entry.path[1]=='weapons' and type(entry.path[2])=='string' then return true end
                end
                return false,'No Weapon Sets are declared.'
            end
            local family=labels[raw]
            if not (family and choices(candidate,family)) then return false,'Unsupported cycle mode '..tostring(args[1])..'.' end
            return true
        elseif command=='ps.weapon' then
            if not definition(candidate,{'weapons',args[1]}) then return false,'Unknown Weapon Set '..tostring(args[1])..'.' end
            return true
        elseif command=='ps.lock' or command=='ps.toggle' then
            local target=tostring(args[1] or ''):lower()
            if target=='weapon' or target=='reactions' or target=='controls'
                or command=='ps.toggle' and target=='kiting' then return true end
            if target=='defense' then
                if state.defense_selection or definition(candidate,{'idle','Defensive'}) or definition(candidate,{'engaged','Defensive'}) then
                    return true
                end
                return false,'Defensive set is missing.'
            end
            return false,'Unsupported lock/toggle target '..tostring(args[1])..'.'
        elseif command=='ps.scholar' then
            if main_job=='SCH' or sub_job=='SCH' then return true end
            return false,'Scholar shortcuts require SCH main or subjob.'
        elseif command=='run.rune.use' or command=='run.rune.select' or command=='run.rune.apply' then
            if main_job=='RUN' or sub_job=='RUN' then return true end
            return false,'Rune commands require RUN main or subjob.'
        elseif command=='ps.help' or command=='ps.status' then
            return true
        end
        return false,'Unsupported command '..tostring(command)..'.'
    end

    return state
end

return M
