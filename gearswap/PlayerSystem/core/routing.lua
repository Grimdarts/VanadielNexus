local M={}
local weapon_slots={main=true,sub=true,range=true,ammo=true}
local crisis_buffs={{28,'terror'},{7,'petrification'},{2,'sleep'},{19,'sleep'},{10,'stun'}}
local shadow_buffs={{446,'copy image (4+)'},{445,'copy image (3)'},{444,'copy image (2)'},{66,'copy image'}}
local DEFAULT_WEAPON='Default'
local mode_names={idle='Idle',engaged='Engaged',casting='Casting',ws='WS'}
local default_mode_labels={idle='Idle',engaged='Engaged',casting='Casting',ws='WS',defense='Defense'}

function M.new(env,reader,job,notify,tier,tier2,job_code,wording,inform)
    inform=inform or function(message) notify(message,207) end
    local state={}
    local order,defaults=reader.modes(job_code or '',job.options or {})
    local starting_modes
    local temporary={}
    local enchant_slot
    local cp_worn={}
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
        for slot in pairs(cp_worn) do cp_worn[slot]=nil end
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
    local function has_gear(set)
        if not set or type(set.provenance)~='table' then return false end
        for _,provenance in pairs(set.provenance) do
            if not provenance.omitted then return true end
        end
        return false
    end
    local function filled(candidate,path)
        local set=definition(candidate,path)
        return has_gear(set) and set or nil
    end
    local function selected_weapon(candidate)
        return state.weapon and definition(candidate,{'weapons',state.weapon})
    end
    -- Weapon Sets and the subjob (owner, 2026-12-06): a set whose off-hand is a weapon is a dual-wield
    -- set and is offered only while the subjob (or main job) can dual wield. A shield, a grip or an
    -- empty off-hand fits every subjob. An optional subjobs = {...} on the set narrows it further.
    local offhand_kinds={}
    local function offhand_is_weapon(item)
        local name=type(item)=='table' and item.name or item
        if type(name)~='string' then return false end
        local key=name:lower()
        if offhand_kinds[key]==nil then
            offhand_kinds[key]=false
            local res=env.gearswap and env.gearswap.res and env.gearswap.res.items or {}
            for _,row in pairs(res) do
                local en,enl=row.en or row.english,row.enl or row.english_log
                if (en and en:lower()==key) or (enl and enl:lower()==key) then
                    local skill=tonumber(row.skill)
                    if row.category=='Weapon' and skill and skill>=2 and skill<=12 and not row.shield_size then
                        offhand_kinds[key]=true
                        break
                    end
                end
            end
        end
        return offhand_kinds[key]
    end
    function state.weapon_dual_wield(set)
        local provenance=set and set.provenance and set.provenance.sub
        if not provenance or provenance.omitted or provenance.empty then return false end
        return offhand_is_weapon(set.equipment.sub)
    end
    local function can_dual_wield()
        if not current_subjob then return true end
        if tier2 and tier2.can_dual_wield then return tier2.can_dual_wield(current_subjob) end
        return current_subjob=='NIN' or current_subjob=='DNC'
    end
    -- nil when the set fits the current subjob, otherwise the reason it does not.
    function state.weapon_misfit(candidate,name)
        local set=definition(candidate,{'weapons',name})
        if not set then return 'There is no Weapon Set called "'..tostring(name)..'" for '..(job_code or 'this job')..'.' end
        local sub=current_subjob
        if sub and type(set.subjobs)=='table' and #set.subjobs>0 then
            local listed=false
            for _,code in ipairs(set.subjobs) do if code==sub then listed=true end end
            if not listed then
                return 'Weapon Set '..name..' is only for /'..table.concat(set.subjobs,', /')..', and your subjob is /'..sub..'.'
            end
        end
        if state.weapon_dual_wield(set) and not can_dual_wield() then
            local hint=job_code=='BLU' and 'set blue magic that gives Dual Wield, or use /NIN or /DNC' or 'use /NIN or /DNC'
            return 'Weapon Set '..name..' dual wields, and /'..tostring(sub)..' cannot dual wield ('..hint..').'
        end
    end
    local function weapon_names(candidate,fitting)
        local names={}
        for _,entry in pairs(candidate.resolved.paths) do
            if #entry.path==2 and entry.path[1]=='weapons' and type(entry.path[2])=='string'
                and (not fitting or not state.weapon_misfit(candidate,entry.path[2])) then
                names[#names+1]=entry.path[2]
            end
        end
        table.sort(names)
        return names
    end
    state.weapon_names=weapon_names
    -- Gear the CP layer put on. While CP is off, no_swap_gear does not hold these pieces, so the
    -- normal set takes them off; a piece worn by hand is not in this list and stays protected.
    local function no_swap(candidate,slot)
        if not tier.no_swap(candidate,slot) then return false end
        local worn=cp_worn[slot]
        if worn and state.modes.CP~='On' then
            local equipment=env.player and env.player.equipment or {}
            local names={ear1='left_ear',ear2='right_ear',ring1='left_ring',ring2='right_ring'}
            local item=equipment[slot] or equipment[names[slot]]
            local name=type(item)=='table' and item.name or item
            if type(name)=='string' and tier.item_key(name)==worn then return false end
            cp_worn[slot]=nil
        end
        return true
    end
    local function native_disabled(slot)
        local host=env.gearswap
        local aliases={ring1='lring',ring2='rring',ear1='lear',ear2='rear'}
        local slot_id=host.slot_map and (host.slot_map[slot] or host.slot_map[aliases[slot]])
        return slot_id~=nil and (host.disable_table and host.disable_table[slot_id]
            or host.encumbrance_table and host.encumbrance_table[slot_id])
    end
    state.slot_disabled=native_disabled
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

    function state.enchant(candidate,args,ctx,teleport,note)
        local function locked(slot)
            -- A teleport ring is a deliberate exit: only a GearSwap disable holds its slot. The
            -- defense lock and no_swap gear yield, and restore puts the worn ring back afterwards.
            if teleport then return native_disabled(slot) end
            local defense=definition(candidate,state.defense_lock)
            return native_disabled(slot) or no_swap(candidate,slot)
                or defense and defense.provenance[slot] and not defense.provenance[slot].omitted
        end
        local ring,reason=tier2.start_enchant(candidate,args,locked,teleport,note)
        if not ring then return nil,reason end
        -- An Instant Warp scroll has nothing to equip: tier2 reads it once it is in the Inventory.
        if not ring.slot then return true end
        enchant_slot=ring.slot
        local current=ctx.equipment[ring.slot=='ring1' and 'left_ring' or ring.slot=='ring2' and 'right_ring' or ring.slot]
        temporary[ring.slot]=current and current~='empty' and current or env.empty
        state.restore_pending=true
        ring.equip=function()
            if ring.teleport then
                -- The game's own /equip (as the pre-Nexus luas did): live, GearSwap's equip of a
                -- Warp or Dim. Ring was ignored by the server while /equip worked (2026-12-10).
                env.windower.send_command(('input /equip %s "%s"'):format(ring.slot,ring.name))
            else
                env.equip({[ring.slot]=ring.name})
            end
        end
        -- A ring still on its way from Satchel, Sack or Case is equipped by tier2 when it lands.
        if not ring.fetch then ring.equip() end
        return true
    end

    function state.apply(candidate,paths,context)
        local gear,applied={},{}
        if state.weapon and not context.inspect and selected_weapon(candidate) then
            local misfit=state.weapon_misfit(candidate,state.weapon)
            if misfit then
                state.weapon=nil
                inform(misfit..' Weapon Set: '..(wording and wording.pop('Default') or 'Default')..' (your sets choose your weapons).')
            end
        end
        local weapon=selected_weapon(candidate)
        -- Picking a Weapon Set locks it on; Win+W can also freeze the weapons in hand.
        local weapons_held=state.weapon_lock or weapon~=nil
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
        -- Keep the engaged weapons in a fight (owner, 2026-12-06): on Default a spell or ability set may name its
        -- own weapon, but while engaged that swap would wipe TP, so main, sub and range stay as they are.
        -- RDM's buff_weapon_tp_ceiling setting still lets a buff or Convert weapon swap in at or under that TP.
        local rdm_low_tp_swap=rdm and spell and not preserve_buff
            and (spell.english=='Convert' or spell.skill=='Enhancing Magic')
        local brd_song=job_code=='BRD' and spell and (spell.type=='BardSong' or spell.skill=='Singing')
        local brd_allow_song_weapon=brd_song and state.modes.BattleMode=='Normal'
        local whm_melee_hold=job_code=='WHM' and state.modes.CureMode=='Melee' and not context.deliberate_weapon
        local fighting=not context.restore and not context.deliberate_weapon and not rdm_low_tp_swap
            and not brd_allow_song_weapon
            and (status_base(context.status)=='engaged' or whm_melee_hold)
        local function layer(path,only_weapons)
            local set=definition(candidate,path)
            if not set then return end
            local preserve=preserve_buff and (path[1]=='precast' or path[1]=='midcast')
                or preserve_enspell and path[1]=='engaged' and path[2]=='Enspell'
                or preserve_ready and (path[1]=='precast' or path[1]=='pet_midcast')
            local keep_tp=(fighting and (path[1]=='precast' or path[1]=='midcast') and path[2]~='RA')
                or (whm_melee_hold and not only_weapons and path[1]=='idle')
            for slot,provenance in pairs(set.provenance) do
                if not provenance.omitted and (not only_weapons or weapon_slots[slot])
                    and (not preserve or not weapon_slots[slot])
                    and not (keep_tp and (slot=='main' or slot=='sub' or (slot=='range' and not brd_song))) then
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
            local casting=context.phase=='midcast' and context.spell and context.spell.action_type=='Magic'
            local variant=context.mode~=false and state.modes[family]
            if context.mode==false and casting
                and reader.extra_mode(job_code,'Casting',state.modes.Casting,candidate.settings,job.options) then
                family,variant='Casting',state.modes.Casting
            end
            local idle_default=(job.options and job.options.mode_defaults or {}).Idle or 'Normal'
            local town={'idle','Town'}
            local town_default=#base==1 and base[1]=='idle' and variant==idle_default and tier.town(candidate,context)
            if town_default and definition(candidate,town) then
                -- The Town set holds only what changes, laid over idle (owner, 2026-12-06: as DW over engaged).
                layer(base)
                base=town
            elseif variant and variant~='Normal' then
                local qualified=reader.copy(base)
                qualified[#qualified+1]=variant
                -- A mode set holds only what changes, laid over its base set (owner, 2026-12-08: SCH
                -- Regen.Duration listed 5 slots and Regen V went off in fast-cast gear), as Town and DW are.
                local extra=reader.extra_mode(job_code,family,variant,candidate.settings,job.options)
                if extra and filled(candidate,qualified) or not extra and definition(candidate,qualified) then
                    if definition(candidate,base) then layer(base) end
                    base=qualified
                elseif (family=='WS' or family=='Casting' and casting)
                    and extra
                    and (variant~='MagicBurst' or context.spell and
                        (context.spell.skill=='Elemental Magic' or base[3]=='Magical' or base[3]=='Elemental')) then
                    local generic=reader.mode_destination(family,variant)
                    if filled(candidate,generic) then
                        layer(base)
                        base=generic
                    end
                end
            end
            layer(base)
            for i=2,#paths do
                local path=paths[i]
                -- A DW set is laid over the engaged set (owner, 2026-12-06), and follows the same variant.
                if variant and variant~='Normal' and #path==2 and path[1]=='engaged' and path[2]=='DW' then
                    local qualified={'engaged','DW',variant}
                    if definition(candidate,qualified) then path=qualified end
                end
                layer(path)
            end
        end
        if base then
            for _,family in ipairs(state.custom_utility or {}) do
                local value=state.modes[family]
                if reader.extra_mode(job_code,family,value,candidate.settings) then
                    layer(reader.mode_destination(family,value))
                end
            end
        end
        if not context.restore then
            if tier.fotia(context.spell) then layer({'overlay','Fotia'}) end
            layer(tier.belt(candidate,context))
            local moonshade=lower_name(gear.ear1)=='moonshade earring' and 'ear1'
                or lower_name(gear.ear2)=='moonshade earring' and 'ear2'
            if moonshade and tier.max_tp(candidate,state.weapon,context.spell,context) then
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
                if features.cp.enabled and state.modes.CP=='On' then
                    local cp=definition(candidate,{'utility','CP'})
                    layer({'utility','CP'})
                    for slot,provenance in pairs(cp and cp.provenance or {}) do
                        local name=not provenance.omitted and not provenance.empty and tier.item_key(cp.equipment[slot])
                        if name then cp_worn[slot]=name end
                    end
                end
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
            if tier.kite(candidate,engaged) then layer({'utility','Kiting'}) end
            if not (env.midaction and env.midaction()) and not (env.pet_midaction and env.pet_midaction()) then
                layer(tier.received(candidate))
            end
        end
        if context.capture_pet and next(gear) then
            context.pet_gear={gear={},paths=reader.copy(applied)}
            for slot,item in pairs(gear) do
                if not native_disabled(slot) and not no_swap(candidate,slot)
                    and not (weapons_held and weapon_slots[slot]) then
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
                    if filled(candidate,path) then priority(path)
                    else warning('crisis','Crisis defense has no declared defensive set.') end
                    break
                end
            end
        end
        if tier.sleep(candidate,context,state.cancel_buff) then optional({'utility','SleepWakeUp'}) end
        if protections.doom_hold and active('doom',15) then priority({'utility','Doom'}) end
        if weapons_held then
            gear.main,gear.sub,gear.range=nil,nil,nil
            if weapon and weapon.provenance.ammo and not weapon.provenance.ammo.omitted then gear.ammo=nil end
        end
        if weapon and (context.restore or context.deliberate_weapon) then
            layer({'weapons',state.weapon},true)
            if context.deliberate_weapon then
                for slot in pairs(temporary) do
                    if weapon_slots[slot] and gear[slot] then temporary[slot]=nil end
                end
            end
        end
        for slot in pairs(gear) do
            if slot~=enchant_slot and no_swap(candidate,slot) then gear[slot]=nil end
        end
        if tier2 and context.tier and not context.inspect then
            local equipment=context.tier.equipment
            local function locked(slot)
                -- A picked Weapon Set still lets required gear (Dispelga's Daybreak) and the Phantom Roll
                -- weapon swap in for one action; restore puts the set back. Weapon Lock blocks them.
                return native_disabled(slot) or held[slot]
                    or state.weapon_lock and (slot=='main' or slot=='sub' or slot=='range')
            end
            local function protected(slot) return no_swap(candidate,slot) end
            local function temporary_equip(slot,item)
                if not temporary[slot] then
                    temporary[slot]=(equipment[slot]~='empty' and equipment[slot]) or env.empty
                end
                gear[slot]=item
                state.restore_pending=true
            end
            local ring=tier2.enchant
            if ring and ring.slot then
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
                        -- The weapon a Warp Cudgel replaced comes back even under Weapon Lock.
                        local free=not locked(slot) or slot==enchant_slot and not native_disabled(slot)
                        if free and (slot==enchant_slot or not protected(slot)) and gear[slot]==nil then gear[slot]=item end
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
        if state.modes.CP~='On' then
            -- CP gear is being replaced: from now on a piece worn by hand is protected again.
            for slot in pairs(cp_worn) do if gear[slot]~=nil then cp_worn[slot]=nil end end
        end
        if next(gear) then env.equip(gear) end
        return true
    end

    local wards={Vallation=531,Valiance=535}
    local war_stances={Berserk=56,Defender=57}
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
        if job_code=='WAR' and phase=='precast' and candidate.settings.features.war.stance_cancel
            and (spell.action_type=='Ability' or spell.prefix=='/jobability')
            and war_stances[name] then
            for stance,id in pairs(war_stances) do
                if stance~=name and active(stance:lower(),id) then state.cancel_buff(id) end
            end
            return
        end
        if job_code=='DNC' and phase=='precast' and candidate.settings.features.dnc.stance_cancel
            and (spell.action_type=='Ability' or spell.prefix=='/jobability') then
            if (spell.type=='Waltz' or (name and name:match(' Waltz'))) and active('saber dance',410) then
                state.cancel_buff(410)
                return
            elseif (spell.type=='Samba' or (name and name:match(' Samba'))) and active('fan dance',411) then
                state.cancel_buff(411)
                return
            end
        end
        if job_code=='DRG' and phase=='precast' and candidate.settings.features.drg.spirit_bond_cancel
            and (spell.action_type=='Ability' or spell.prefix=='/jobability')
            and name=='Spirit Bond' and active('spirit bond',619) then
            if state.cancel_buff(619) then
                if env.cancel_spell then env.cancel_spell() end
                return 'cancelled'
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
        elseif job_code=='NIN' and phase=='midcast' and spell.english=='Utsusemi: Ni'
            and candidate.settings.features.nin and candidate.settings.features.nin.ni_cancel then
            if not active('copy image (4+)',446) and not active('copy image (3)',445) then
                if active('copy image (2)',444) then id=444
                elseif active('copy image',66) then id=66 end
            end
        elseif job_code=='BLU' and phase=='midcast' and candidate.settings.features.blu.replace_stoneskin
            and (name=='Diamondhide' or name=='Magic Barrier') and active('stoneskin',37) then
            id=37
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

    local job_name=job_code or 'this job'
    local function wording_family(family) return wording and wording.family(family) or family end
    local function no_weapon_sets()
        return job_name..' has no Weapon Sets yet, so there is nothing to cycle. Add one to Sets/'..job_name
            ..'.lua (a set with path {\'weapons\', \'Name\'}) or on the Sets page in Vana\'diel Nexus.'
    end
    local function no_cp()
        return job_name..' has no Capacity Point set, so CP gear cannot be turned on. Add a CP set (Utility > CP) in Vana\'diel Nexus.'
    end
    local function no_kiting()
        return job_name..' has no Kiting set, so movement-speed gear cannot be turned on. Add a Kiting set (Utility > Kiting) in Vana\'diel Nexus.'
    end
    local function no_defense(side)
        local which=side=='idle' and 'an Idle Defensive set' or side=='engaged' and 'an Engaged Defensive set'
            or 'a defensive set (Idle Defensive or Engaged Defensive)'
        return job_name..' has no '..which:gsub('^an? ','')..' yet. Add '..which..' in Vana\'diel Nexus.'
    end
    local function unknown_mode(family,value)
        if family and (order[family] or family=='TH') then
            return '"'..tostring(value)..'" is not one of the choices for '..wording_family(family)..'.'
        end
        return 'This job has no "'..tostring(family or value)..'" gear mode.'
    end
    local function choices(candidate,family)
        if family=='TH' then
            local enabled=candidate.settings.features.th.enabled and filled(candidate,{'utility','TH'})
            local custom=candidate.settings.custom_modes and candidate.settings.custom_modes.TH
            if custom and #custom>0 then
                local values=enabled and reader.copy(th_choices) or {'None'}
                for _,value in ipairs(custom) do values[#values+1]=value end
                return values
            end
            if enabled then return th_choices end
            return
        end
        return order[family]
    end

    function state.configure_modes(candidate)
        order,defaults=reader.modes(job_code or '',job.options or {},candidate.settings.custom_modes)
        state.mode_order,state.mode_defaults=order,defaults
        state.custom_utility={}
        starting_modes=reader.copy(defaults)
        for family,value in pairs(candidate.settings.default_modes or {}) do starting_modes[family]=value end
        for family in pairs(candidate.settings.custom_modes or {}) do
            if family~='Engaged' and family~='Idle' and family~='Casting' and family~='WS' then
                state.custom_utility[#state.custom_utility+1]=family
            end
        end
        table.sort(state.custom_utility)
        for family,values in pairs(order) do
            if family=='TH' then values=choices(candidate,'TH') or {} end
            local allowed={}
            for _,value in ipairs(values) do allowed[value]=true end
            if not allowed[state.modes[family]] then state.modes[family]=starting_modes[family] end
            for _,modes in pairs(pairing_values) do
                if not allowed[modes[family]] then modes[family]=nil end
            end
        end
        if not choices(candidate,'TH') then state.modes.TH=nil end
    end

    function state.ready(candidate)
        state.configure_modes(candidate)
        for family,value in pairs(candidate.settings.default_modes or {}) do
            starting_modes[family]=value
            state.modes[family]=value
        end
        state.modes.TH=choices(candidate,'TH') and starting_modes.TH or nil
    end

    function state.refresh_safe(candidate)
        if state.weapon and not selected_weapon(candidate) then return nil,'selected Weapon Set is missing' end
        if state.defense_lock and not filled(candidate,state.defense_lock) then return nil,'Defense Lock set is missing' end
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
                if not filled(candidate,path) then return nil,no_defense(value:lower()) end
                state.defense_selection=path
                if state.defense_lock then state.defense_lock=path end
            elseif selected then
                state.modes[family]=selected
            else
                return nil,unknown_mode(family,value)
            end
        elseif name=='cycle' then
            local family=labels[args:lower()]
            local available=family and choices(candidate,family)
            if args:lower()=='weapon' or args:lower()=='weapondw' then
                -- Default first, then the Weapon Sets that fit this subjob (owner, 2026-12-06). Win+F8 cycles
                -- the single-weapon sets and Win+Shift+F8 ("weapondw") the dual-wield ones, each with Default.
                if #weapon_names(candidate)==0 then return nil,no_weapon_sets() end
                local want_dw=args:lower()=='weapondw'
                local function is_dw(name) return state.weapon_dual_wield(definition(candidate,{'weapons',name})) end
                local steps,owned={DEFAULT_WEAPON},0
                for _,name in ipairs(weapon_names(candidate)) do
                    if is_dw(name)==want_dw then owned=owned+1 end
                end
                for _,name in ipairs(weapon_names(candidate,true)) do
                    if is_dw(name)==want_dw then steps[#steps+1]=name end
                end
                if #steps==1 and want_dw then
                    if owned==0 then
                        return nil,job_name..' has no dual-wield Weapon Sets (a Weapon Set with a weapon in the '
                            ..'off-hand). Next Weapon Set (Win+F8) cycles your other Weapon Sets.'
                    end
                    return nil,'/'..tostring(current_subjob)..' cannot dual wield, so none of '..job_name
                        ..'\'s dual-wield Weapon Sets fit. '
                        ..(job_code=='BLU' and 'Set blue magic that gives Dual Wield.' or 'Change to /NIN or /DNC.')
                elseif #steps==1 then
                    if owned==0 then
                        return nil,'All of '..job_name..'\'s Weapon Sets dual wield: Next DW Weapon Set '
                            ..'(Win+Shift+F8) cycles them.'
                    end
                    return nil,'None of '..job_name..'\'s single-weapon Weapon Sets fit /'..tostring(current_subjob)..'.'
                end
                local current=state.weapon or DEFAULT_WEAPON
                local next_weapon=steps[2]
                for i,value in ipairs(steps) do
                    if value==current then next_weapon=steps[i%#steps+1]; break end
                end
                return state.command(candidate,'weapon',next_weapon,status,in_action,action_spell,status_context)
            end
            if not available then return nil,'This job has no "'..args..'" gear to cycle.' end
            local next_value=available[1]
            for i,value in ipairs(available) do
                if value==state.modes[family] then next_value=available[i%#available+1]; break end
            end
            state.modes[family]=next_value
        elseif name=='weapon' and args:lower()=='next' and not definition(candidate,{'weapons',args}) then
            -- The app's "Next Weapon Set" G13 action sends "weapon next".
            return state.command(candidate,'cycle','weapon',status,in_action,action_spell,status_context)
        elseif name=='weapon' and args:lower()=='nextdw' and not definition(candidate,{'weapons',args}) then
            -- "Next DW Weapon Set" (G13) sends "weapon nextdw".
            return state.command(candidate,'cycle','weapondw',status,in_action,action_spell,status_context)
        elseif name=='weapon' and args:lower()==DEFAULT_WEAPON:lower() and not definition(candidate,{'weapons',args}) then
            state.weapon,state.weapon_lock=nil,nil
        elseif name=='weapon' then
            local misfit=state.weapon_misfit(candidate,args)
            if misfit then return nil,misfit end
            state.weapon,state.weapon_lock=args,nil
            restore.deliberate_weapon=true
        elseif name=='lock' and args:lower()=='weapon' then
            -- One lock (owner, 2026-12-06): locked (a set picked or weapons frozen) -> back to Default;
            -- unlocked -> freeze the weapons in hand.
            if state.weapon or state.weapon_lock then state.weapon,state.weapon_lock=nil,nil
            else state.weapon_lock=true end
        elseif name=='lock' and args:lower()=='defense' then
            if state.defense_lock then state.defense_lock=nil
            else
                local path=state.defense_selection or {status_base(status),'Defensive'}
                if not filled(candidate,path) then return nil,no_defense(path[1]) end
                state.defense_lock=path
            end
        else
            return nil,'That mode or lock command is not one this framework knows.'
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
            if not family then return false,'This job has no "'..tostring(args[1])..'" gear mode.' end
            if family=='Defense' then
                local side=args[2] and tostring(args[2]):lower()
                if side and side~='idle' and side~='engaged' then return false,'Defense can only be idle or engaged, not "'..tostring(args[2])..'".' end
                local has_idle=filled(candidate,{'idle','Defensive'})~=nil
                local has_eng=filled(candidate,{'engaged','Defensive'})~=nil
                if (side=='idle' and not has_idle) or (side=='engaged' and not has_eng) or (not side and not has_idle and not has_eng) then
                    return false,no_defense(side)
                end
                return true
            end
            local available=choices(candidate,family)
            if not available then return false,'This job has no "'..tostring(args[1])..'" gear mode.' end
            if #args==2 then
                local choice=tostring(args[2]):lower()
                if family=='TH' and job.id==16 then choice=({on='fulltime',off='none'})[choice] or choice end
                for _,option in ipairs(available) do
                    if option:lower()==choice then return true end
                end
                return false,'"'..tostring(args[2])..'" is not one of the choices for '..wording_family(family)..'.'
            end
            return true
        elseif command=='ps.cycle' then
            local raw=tostring(args[1] or ''):lower()
            if raw=='weapon' or raw=='weapondw' then
                for _,entry in pairs(candidate.resolved.paths) do
                    if #entry.path==2 and entry.path[1]=='weapons' and type(entry.path[2])=='string' then return true end
                end
                return false,no_weapon_sets()
            end
            local family=labels[raw]
            if not (family and choices(candidate,family)) then return false,'This job has no "'..tostring(args[1])..'" gear to cycle.' end
            return true
        elseif command=='ps.ring' then
            return reader.teleport_ring(args[1]),'"'..tostring(args[1])..'" is not a teleport ring this framework can use.'
        elseif command=='ps.enchant' then
            if candidate.settings.features.enchantment.enabled then return true end
            return false,'Item enchantments are turned off in your settings.'
        elseif command=='ps.unpack' then
            if not candidate.settings.features.unpack.enabled then
                return false,'Unpacking pouches, quivers, and toolbags is turned off in your settings.'
            end
            if type(args[1])~='string' or args[1]=='' then
                return false,'Choose an ammo pouch, quiver, or toolbag to unpack.'
            end
            return true
        elseif command=='ps.step' then
            if main_job=='DNC' or sub_job=='DNC' then return true end
            return false,'Steps only work when Dancer is your main job or subjob.'
        elseif command=='ps.qd' then
            if main_job=='COR' then return true end
            return false,'Quick Draw only works on Corsair.'
        elseif command=='ps.ready' then
            if main_job=='BST' then return true end
            return false,'Ready moves only work on Beastmaster.'
        elseif command=='ps.pact' then
            if main_job=='SMN' then return true end
            return false,'Blood Pacts only work on Summoner.'
        elseif command=='ps.siphon' then
            if main_job~='SMN' then return false,'Elemental Siphon only works on Summoner.' end
            if not (candidate.settings.features.smn and candidate.settings.features.smn.siphon_command) then
                return false,'The Elemental Siphon shortcut is turned off in your settings.'
            end
            return true
        elseif command=='ps.maneuver' then
            if main_job~='PUP' then return false,'Maneuver refresh only works on Puppetmaster.' end
            if not (candidate.settings.features.pup and candidate.settings.features.pup.maneuver_command) then
                return false,'The Maneuver shortcut is turned off in your settings.'
            end
            return true
        elseif command=='ps.ninjutsu' then
            if main_job=='NIN' then return true end
            return false,'Ninjutsu shortcuts only work on Ninja.'
        elseif command=='ps.rune' then
            if main_job=='RUN' then return true end
            return false,'Rune shortcuts only work on Rune Fencer.'
        elseif command=='ps.weapon' and tostring(args[1] or ''):lower()=='next' and not definition(candidate,{'weapons',args[1]}) then
            return state.supports_command(candidate,'ps.cycle',{'weapon'},main_job,sub_job)
        elseif command=='ps.weapon' and tostring(args[1] or ''):lower()=='nextdw' and not definition(candidate,{'weapons',args[1]}) then
            return state.supports_command(candidate,'ps.cycle',{'weapondw'},main_job,sub_job)
        elseif command=='ps.weapon' then
            local name=tostring(args[1] or '')
            if name:lower()==DEFAULT_WEAPON:lower() and not definition(candidate,{'weapons',name}) then return true end
            local misfit=state.weapon_misfit(candidate,name)
            if misfit then return false,misfit end
            return true
        elseif command=='ps.lock' or command=='ps.toggle' then
            local target=tostring(args[1] or ''):lower()
            if target=='weapon' or target=='reactions' or target=='controls' then return true end
            if command=='ps.toggle' and target=='kiting' then
                if filled(candidate,{'utility','Kiting'}) then return true end
                return false,no_kiting()
            end
            if command=='ps.toggle' and target=='cp' then
                if candidate.settings.features.cp.enabled and filled(candidate,{'utility','CP'}) then return true end
                return false,no_cp()
            end
            if target=='defense' then
                if state.defense_selection or filled(candidate,{'idle','Defensive'}) or filled(candidate,{'engaged','Defensive'}) then
                    return true
                end
                return false,no_defense()
            end
            return false,'"'..tostring(args[1])..'" is not something that can be locked or turned on and off.'
        elseif command=='ps.scholar' then
            if main_job=='SCH' or sub_job=='SCH' then return true end
            return false,'Scholar shortcuts only work when Scholar is your main job or subjob.'
        elseif command=='run.rune.use' or command=='run.rune.select' or command=='run.rune.apply' or command=='run.rune.cycle' then
            if main_job=='RUN' or sub_job=='RUN' then return true end
            return false,'Rune commands only work when Rune Fencer is your main job or subjob.'
        elseif command=='ps.overlay' or command=='ps.help' or command=='ps.status' then
            return true
        elseif command=='ps.panel' then
            local value=tostring(args[1] or 'toggle'):lower()
            if value=='on' or value=='off' or value=='toggle' or value=='reset' then return true end
            return false,'Use gs c ps panel on|off|toggle|reset.'
        end
        return false,'"'..tostring(command)..'" is not a command this framework knows. Update the framework from Vana\'diel Nexus if the app is newer.'
    end

    state.DEFAULT_WEAPON=DEFAULT_WEAPON
    return state
end

return M
