local M={}
local weapon_slots={main=true,sub=true,range=true,ammo=true}
local crisis_buffs={{28,'terror'},{7,'petrification'},{2,'sleep'},{19,'sleep'},{10,'stun'}}
local shadow_buffs={{446,'copy image (4+)'},{445,'copy image (3)'},{444,'copy image (2)'},{66,'copy image'}}
local mode_names={idle='Idle',engaged='Engaged',casting='Casting',ws='WS'}
local default_mode_labels={idle='Idle',engaged='Engaged',casting='Casting',ws='WS',defense='Defense'}

function M.new(env,reader,job,notify,tier,tier2,job_code)
    local state={}
    local order,defaults=reader.modes(job_code or '',job.options or {})
    local starting_modes
    local temporary={}
    local enchant_slot
    function state.clear_temporary()
        temporary={}
        enchant_slot=nil
        state.restore_pending=false
    end
    local th_choices=job.id==6 and {'None','Tag','Fulltime','SATA'} or {'None','Tag','Fulltime'}
    local pairing_modes=job.options and job.options.pairing_modes or {}
    local pairing_values,current_subjob
    local labels=reader.copy(default_mode_labels)
    for family in pairs(order) do labels[family:lower()]=family end
    if order.Weapon then labels.weaponstyle='Weapon' end

    function state.reset()
        starting_modes=reader.copy(defaults)
        state.modes=reader.copy(defaults)
        state.clear_temporary()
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
            state.modes[family]=pairing_values[subjob][family] or starting_modes[family]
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
        local aliases={ring1='lring',ring2='rring',ear1='lear',ear2='rear'}
        local slot_id=host.slot_map and (host.slot_map[slot] or host.slot_map[aliases[slot]])
        return slot_id~=nil and (host.disable_table and host.disable_table[slot_id]
            or host.encumbrance_table and host.encumbrance_table[slot_id])
    end
    function state.required_slot_disabled(candidate,spell)
        if not candidate.settings.features.required_gear.enabled then return false end
        for slot in pairs(tier2.required_slots(spell) or {}) do
            if native_disabled(slot) then return true end
        end
        return false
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

    function state.enchant(candidate,args,ctx,teleport)
        local function locked(slot)
            local defense=definition(candidate,state.defense_lock)
            return native_disabled(slot) or tier.no_swap(candidate,slot)
                or defense and defense.provenance[slot] and not defense.provenance[slot].omitted
        end
        local ring,reason=tier2.start_enchant(candidate,args,locked,teleport)
        if not ring then return nil,reason end
        enchant_slot=ring.slot
        local current=ctx.equipment[ring.slot=='ring1' and 'left_ring' or 'right_ring']
        temporary[ring.slot]=current and current~='empty' and current or env.empty
        state.restore_pending=true
        env.equip({[ring.slot]=ring.name})
        return true
    end

    function state.apply(candidate,paths,context)
        local gear,applied={},{}
        local weapon=selected_weapon(candidate)
        local info=context.tier or {}
        local spell=context.spell
        local tp=info.player and info.player.tp
        local rdm=candidate.settings.features.rdm
        local preserve_buff=rdm and not context.restore and spell
            and (spell.english=='Convert' or spell.skill=='Enhancing Magic')
            and (type(tp)~='number' or tp>rdm.buff_weapon_tp_ceiling)
        local preserve_enspell=rdm and context.restore
            and (type(tp)~='number' or tp>rdm.enspell_tp_ceiling)
        local preserve_ready=tier2 and job_code=='BST' and spell and job.pet_action(spell)
            and state.modes.ReadyGear=='PreserveMaster' and tier2.preserve_ready(candidate,spell)
        local function layer(path,only_weapons)
            local set=definition(candidate,path)
            if not set then return end
            local preserve=preserve_buff and (path[1]=='precast' or path[1]=='midcast')
                or preserve_enspell and path[1]=='engaged' and path[2]=='Enspell'
                or preserve_ready and (path[1]=='precast' or path[1]=='pet_midcast')
            for slot,provenance in pairs(set.provenance) do
                if not provenance.omitted and (not only_weapons or weapon_slots[slot])
                    and (not preserve or not weapon_slots[slot]) then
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
            local variant=context.mode~=false and state.modes[family]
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
            for i=2,#paths do layer(paths[i]) end
        end
        if not context.restore then
            layer(tier.belt(candidate,context))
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
                end
            end
        end
        if tier2 and context.tier and context.phase and not context.restore then
            local ammo_path,ammo=tier2.ammo_selection(candidate,context,state.modes,state.is_ranged(context.spell))
            layer(ammo_path)
            if ammo then gear.ammo=ammo end
        end
        if tier.lugra(candidate,context,engaged) then layer({'overlay','Lugra'}) end
        local th_target=context.restore and info.current_target or nil
        if not context.restore and context.spell then th_target=context.spell.target end
        local action_th=not context.restore and context.spell and
            (context.phase=='midcast' or context.phase=='precast' and context.spell.action_type~='Magic')
        if (context.restore and engaged or action_th)
            and tier.th(candidate,state.modes.TH,th_target,env.buffactive or {},context.restore and engaged) then
            layer({'utility','TH'})
        end
        if tier2 and context.tier then
            local features=candidate.settings.features
            if context.restore then
                if engaged then layer(tier2.dw(candidate,context.tier,state.modes)) end
                local aftermath,main,long_name=tier2.aftermath(candidate,context.tier,'main',{status_base(context.status)})
                layer(aftermath)
                local weapon=job.am3_weapon
                if weapon and (weapon==main or weapon==long_name) then
                    layer({'engaged','Aftermath',weapon,'AM3'})
                    local variant=state.modes.AM3
                    if variant=='Default' then variant=state.modes.Engaged=='Accuracy' and 'Accuracy' or nil end
                    if variant=='Auto' then variant=job.am3_auto(tier2.dw_need(candidate,context.tier)) end
                    if variant then layer({'engaged','Aftermath',weapon,'AM3',variant}) end
                end
                if features.cp.enabled and state.modes.CP=='On' then layer({'utility','CP'}) end
                if features.weakness.enabled and active('weakness',1) then layer({'utility','Weakness'}) end
                local hold=context.tier.pet_hold
                if hold and state.modes[hold.mode]=='Hold' and not context.deliberate_weapon then
                    for slot,item in pairs(hold.gear) do gear[slot]=item end
                    for _,path in ipairs(hold.paths) do applied[#applied+1]=path end
                end
            elseif base and base[1]=='midcast' and base[2]=='RA' then
                layer(tier2.aftermath(candidate,context.tier,'range',{'midcast','RA'}))
            end
        end
        if context.restore then
            if tier.kite(candidate,engaged) then optional({'utility','Kiting'}) end
            if state.weapon then layer({'weapons',state.weapon},true) end
            if not (env.midaction and env.midaction()) and not (env.pet_midaction and env.pet_midaction()) then
                optional(tier.received(candidate))
            end
        end
        if context.capture_pet and next(gear) then
            context.pet_gear={gear={},paths=reader.copy(applied)}
            for slot,item in pairs(gear) do
                if not native_disabled(slot) and not tier.no_swap(candidate,slot)
                    and not (state.weapon_lock and weapon_slots[slot]) then
                    context.pet_gear.gear[slot]=item
                end
            end
        end
        local held={}
        local function priority(path)
            local set=definition(candidate,path)
            if set then
                for slot,provenance in pairs(set.provenance) do
                    if not provenance.omitted then held[slot]=true end
                end
            end
            layer(path)
        end
        if state.defense_lock then priority(state.defense_lock) end
        local protections=candidate.settings.protections
        if protections.crisis_defense then
            for _,buff in ipairs(crisis_buffs) do
                if active(buff[2],buff[1]) then
                    local path=state.defense_selection or {status_base(context.status),'Defensive'}
                    if definition(candidate,path) then priority(path)
                    else warning('crisis','Crisis defense has no declared defensive set.') end
                    break
                end
            end
        end
        if tier.sleep(candidate,context,state.cancel_buff) then optional({'utility','SleepWakeUp'}) end
        if protections.doom_hold and active('doom',15) then priority({'utility','Doom'}) end
        if state.weapon_lock then
            gear.main,gear.sub,gear.range=nil,nil,nil
            if weapon and weapon.provenance.ammo and not weapon.provenance.ammo.omitted then gear.ammo=nil end
        end
        if context.deliberate_weapon and state.weapon then
            layer({'weapons',state.weapon},true)
            for slot in pairs(temporary) do
                if weapon_slots[slot] and gear[slot] then temporary[slot]=nil end
            end
        end
        for slot in pairs(gear) do
            if slot~=enchant_slot and tier.no_swap(candidate,slot) then gear[slot]=nil end
        end
        if tier2 and context.tier and not context.inspect then
            local equipment=context.tier.equipment
            local function locked(slot)
                return native_disabled(slot) or held[slot]
                    or state.weapon_lock and (slot=='main' or slot=='sub' or slot=='range')
            end
            local function protected(slot) return tier.no_swap(candidate,slot) end
            local function temporary_equip(slot,item)
                if not temporary[slot] then
                    temporary[slot]=(equipment[slot]~='empty' and equipment[slot]) or env.empty
                end
                gear[slot]=item
                state.restore_pending=true
            end
            local ring=tier2.enchant
            if ring then
                if ring.teleport then
                    gear[ring.slot]=nil
                elseif held[ring.slot] or native_disabled(ring.slot) then tier2.enchant=nil
                else gear[ring.slot]=nil end
            end
            if context.restore then
                if tier2.roll or tier2.enchant then
                    for slot in pairs(temporary) do gear[slot]=nil end
                else
                    for slot,item in pairs(temporary) do
                        if not locked(slot) and (slot==enchant_slot or not protected(slot)) and gear[slot]==nil then gear[slot]=item end
                    end
                    state.clear_temporary()
                end
            elseif context.phase then
                if context.precast and state.is_ranged(context.spell) then tier2.ammo(candidate,context,gear) end
                local forced,reason,requirements=tier2.required(candidate,context,gear,locked,protected)
                if reason then
                    env.cancel_spell()
                    notify(context.spell.english..' cancelled: '..reason..'.')
                    return false
                end
                for slot in pairs(requirements or {}) do
                    local item=forced[slot]
                    if item and item~=equipment[slot] and not locked(slot) and not protected(slot) then
                        temporary_equip(slot,item)
                    else gear[slot]=nil end
                end
                if context.precast and tier2.is_roll(context.spell) then
                    -- Only the explicit roll overlay may change weapons. Other roll layers still supply armor.
                    for _,slot in ipairs({'main','sub','range'}) do gear[slot]=nil end
                    if tier2.roll_allowed(context,state.modes) then
                        local path={'precast','JA','Phantom Roll','Weapon'}
                        local set=definition(candidate,path)
                        local changes={}
                        if set then
                            for _,slot in ipairs({'main','sub','range'}) do
                                local provenance=set.provenance[slot]
                                if provenance and not provenance.omitted then
                                    local item=provenance.empty and env.empty or set.equipment[slot]
                                    if locked(slot) or protected(slot) then changes=nil; break end
                                    if lower_name(item)~=lower_name(equipment[slot]) then changes[slot]=item end
                                end
                            end
                        end
                        if changes and next(changes) then
                            for slot,item in pairs(changes) do temporary_equip(slot,item) end
                            tier2.start_roll(context)
                            applied[#applied+1]=path
                        end
                    end
                end
            end
        end
        if context.tier and candidate.settings.features.ammo_tp_guard.enabled and not context.deliberate_weapon
            and not state.is_ranged(context.spell) and gear.ammo and not (context.spell and context.spell.type=='CorsairShot')
            and type(context.tier.player.tp)=='number' and context.tier.player.tp>0 then
            local range=context.tier.equipped_resource and context.tier.equipped_resource('range')
            if range and (range.skill==25 or range.skill==26 or range.skill=='Archery' or range.skill=='Marksmanship') then
                gear.ammo=nil
            end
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

    local wards={Vallation=531,Valiance=535}
    function state.buff_cancel(candidate,phase,spell)
        local enabled=candidate.settings.protections.buff_cancel
        if not enabled or not spell then return end
        local name=spell.english
        if job_code=='RUN' and phase=='precast' and candidate.settings.features.run.ward_cancel
            and (spell.action_type=='Ability' or spell.prefix=='/jobability')
            and (wards[name] or name=='Liement') then
            for ward,id in pairs(wards) do
                if ward~=name and active(ward:lower(),id) then state.cancel_buff(id) end
            end
            return
        end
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
        for family,value in pairs(candidate.settings.default_modes or {}) do
            starting_modes[family]=value
            state.modes[family]=value
        end
        state.modes.TH=choices(candidate,'TH') and starting_modes.TH or nil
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
            local status_paths=state.status_paths or job.status_paths
            state.apply(candidate,not in_action and status_paths(status,status_context),restore)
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
        elseif command=='ps.ring' then
            return reader.teleport_ring(args[1]),'Unsupported teleport ring.'
        elseif command=='ps.enchant' then
            return candidate.settings.features.enchantment.enabled
        elseif command=='ps.step' then
            return main_job=='DNC' or sub_job=='DNC'
        elseif command=='ps.qd' then
            return main_job=='COR'
        elseif command=='ps.ready' then
            return main_job=='BST'
        elseif command=='ps.pact' then
            return main_job=='SMN'
        elseif command=='ps.ninjutsu' then
            return main_job=='NIN'
        elseif command=='ps.rune' then
            return main_job=='RUN'
        elseif command=='ps.weapon' then
            if not definition(candidate,{'weapons',args[1]}) then return false,'Unknown Weapon Set '..tostring(args[1])..'.' end
            return true
        elseif command=='ps.lock' or command=='ps.toggle' then
            local target=tostring(args[1] or ''):lower()
            if target=='weapon' or target=='reactions' or target=='controls'
                or command=='ps.toggle' and target=='kiting' then return true end
            if command=='ps.toggle' and target=='cp' then
                if candidate.settings.features.cp.enabled and definition(candidate,{'utility','CP'}) then return true end
                return false,'CP mode needs an enabled CP feature and a CP set.'
            end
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
        elseif command=='ps.overlay' or command=='ps.help' or command=='ps.status' then
            return true
        end
        return false,'Unsupported command '..tostring(command)..'.'
    end

    return state
end

return M
