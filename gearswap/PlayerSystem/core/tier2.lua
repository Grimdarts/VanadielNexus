-- Shared opt-in equipment policies. Action observations never issue an action.
local M={}
local required={
    Dispelga={main={'Daybreak'}},
    Impact={head=false,body={'Crepuscular Cloak','Twilight Cloak'}},
    ['Honor March']={range={'Marsyas'}},
    ['Aria of Passion']={range={'Loughnashade'}},
}
local dw_tiers={{0,'DW0'},{15,'DW15'},{30,'DW30'},{35,'DW35'},{80,'DWCap'}}
local natural_dw={THF=true,NIN=true,DNC=true}
-- Windower items.en uses abbreviated names for some of these weapons.
local am_names={}
local function aftermath_family(kind,names)
    for name in names:gmatch('[^|]+') do am_names[name]=kind end
end
aftermath_family('tiered',
    'Conqueror|Glanzfaust|Yagrush|Laevateinn|Murgleis|Vajra|Burtgang|Liberator|Aymur|Carnwenhan|'
    ..'Gastraphetes|Kogarasumaru|Nagi|Ryunohige|Nirvana|Tizona|Death Penalty|Kenkonken|Terpsichore|Tupsimati|'
    ..'Verethragna|Twashtar|Almace|Caladbolg|Farsha|Ukonvasara|Redemption|Rhongomiant|Kannagi|Masamune|'
    ..'Gambanteinn|Hvergelmir|Gandiva|Armageddon|Idris|Epeolatry|'
    ..'Godhands|Aeneas|Sequence|Lionheart|Tri-edge|Chango|Anguta|Trishula|Heishi Shorinken|Dojikiri Yasutsuna|'
    ..'Tishtrya|Khatvanga|Fail-Not|Fomalhaut')
aftermath_family('relic',
    'Spharai|Mandau|Excalibur|Ragnarok|Guttler|Bravura|Apocalypse|Gungnir|Kikoku|Amanomurakumo|'
    ..'Mjollnir|Claustrum|Yoichinoyumi|Annihilator')
-- Stage 2 shares its English name and item level with stages 3–5.
-- The shield and instrument have no weapon-skill Aftermath.
local prime_stages={
    ['Varga Purnikawa']={[21533]=true,[21534]=true,[21535]=true},
    ['Mpu Gandring']={[21588]=true,[21589]=true,[21590]=true},
    Caliburnus={[21644]=true,[21645]=true,[21646]=true},
    Helheim={[21652]=true,[21653]=true,[21649]=true},
    Spalirisos={[21728]=true,[21729]=true,[21730]=true},
    Laphria={[21783]=true,[21784]=true,[21785]=true},
    Foenaria={[21835]=true,[21836]=true,[21837]=true},
    ['Gae Buide']={[21889]=true,[21890]=true,[21891]=true},
    Dokoku={[21930]=true,[21931]=true,[21932]=true},
    Kusanagi={[21984]=true,[21985]=true,[21986]=true},
    ['Lorg Mor']={[22001]=true,[22002]=true,[21998]=true},
    Opashoro={[22104]=true,[22105]=true,[22106]=true},
    Pinaka={[22157]=true,[22158]=true,[22163]=true},
    Earp={[22161]=true,[22162]=true,[22164]=true},
}
local chain_elements={
    [288]={[0]=true,[2]=true,[4]=true,[6]=true}, [289]={[1]=true,[3]=true,[5]=true,[7]=true},
    [290]={[3]=true,[7]=true}, [291]={[2]=true,[4]=true}, [292]={[1]=true,[5]=true},
    [293]={[0]=true,[6]=true}, [294]={[7]=true}, [295]={[0]=true}, [296]={[1]=true},
    [297]={[5]=true}, [298]={[6]=true}, [299]={[3]=true}, [300]={[2]=true}, [301]={[4]=true},
}
local elemental_observers={RDM=true,BLM=true,SCH=true,GEO=true,BLU=true}
local available_rings={['Warp Ring']=true,['Dim. Ring (Holla)']=true,['Dim. Ring (Dem)']=true,
    ['Dim. Ring (Mea)']=true,['Echad Ring']=true,['Trizek Ring']=true}
local steps={Quickstep=true,['Box Step']=true,['Stutter Step']=true,['Feather Step']=true}
local ninjutsu={Katon=true,Hyoton=true,Huton=true,Doton=true,Raiton=true,Suiton=true,Utsusemi=true}
local ready_families={physical='Physical',multihit='MultiHit',magic='Magic',magical='Magic',
    magicaccuracy='MagicAccuracy',debuff='MagicAccuracy',physicaldebuff='PhysicalDebuff',support='Support',buff='Support'}
local shot_names={Fire=true,Ice=true,Wind=true,Earth=true,Thunder=true,Water=true,Light=true,Dark=true}
local ring_slots={ring1='left_ring',ring2='right_ring'}
-- Bags a teleport ring may be fetched from (windower.ffxi.get_item) and put back into afterwards.
-- I34 (live 2026-12-12): the game's item timestamps count seconds from 2002-01-01 00:00 Japan time
-- (= 1009810800 Unix). Windower's extdata.lua uses 1009792800, five hours early, which read every
-- teleport cooldown as ready. Checked in game: a Warp Ring used ~12:40 read as ready 18159 s early.
local SERVER_EPOCH=1009810800
local stash_bags={{id=5,name='satchel'},{id=6,name='sack'},{id=7,name='case'}}
local phase_roots={precast='precast',midcast='midcast'}

local function name_of(value)
    return type(value)=='table' and value.name or value
end

local function lower(value)
    return type(value)=='string' and value:lower() or ''
end

function M.new(env,job,now,notify,ready_family)
    local state={}
    local ffxi=env.windower.ffxi
    local resources=env.gearswap.res
    local dw,aftermath_key,chains

    function state.reset()
        state.roll,state.finished_roll,dw,aftermath_key=nil,nil,nil,nil
        chains={}
        state.enchant,state.ammo_notice,state.tool_notice=nil,nil,nil
        state.warp_pending=nil
    end

    local function inventory_count(item,inventory_only)
        if not ffxi.get_items then return end
        local count=0
        for id,bag in pairs(resources.bags or {}) do
            if inventory_only and id==0 or not inventory_only and bag.equippable then
                for _,entry in pairs(ffxi.get_items(id) or {}) do
                    if type(entry)=='table' and entry.id and (entry.count or 0)>0 then
                        local row=resources.items[entry.id]
                        if entry.id==item or type(item)=='string' and row
                            and (lower(row.en)==lower(item) or lower(row.enl)==lower(item)) then
                            count=count+entry.count
                        end
                    end
                end
            end
        end
        return count
    end

    function state.warn_shihei(candidate,spell)
        local threshold=candidate.settings.features.nin.tool_warning
        if threshold==0 or not spell or spell.action_type~='Magic'
            or not (spell.english or ''):match('^Utsusemi: ')
            or state.tool_notice and now()<state.tool_notice then return end
        local shihei,universal=inventory_count(1179,true),inventory_count(2972,true)
        if shihei and shihei+universal<=threshold then
            state.tool_notice=now()+30
            notify(('Utsusemi tools remaining: %d Shihei, %d Shikanofuda.'):format(shihei,universal))
        end
    end

    function state.owns(item)
        return (inventory_count(item) or 0)>0
    end

    -- The main Inventory slot holding this item, if any: get_item moves into it, put_item moves out of it.
    local function in_inventory(item_id)
        local bag=ffxi.get_items and ffxi.get_items(0)
        if type(bag)~='table' then return end
        for index,entry in pairs(bag) do
            if type(entry)=='table' and entry.id==item_id and (entry.count or 0)>0 then return entry.slot or index end
        end
    end

    -- Like the Nexus addon: move_item when this Windower has it, else get_item/put_item via the Inventory.
    local function move(from_bag,to_bag,slot)
        local ok,err
        if type(ffxi.move_item)=='function' then ok,err=pcall(ffxi.move_item,from_bag,to_bag,slot,1)
        elseif to_bag==0 and type(ffxi.get_item)=='function' then ok,err=pcall(ffxi.get_item,from_bag,slot,1)
        elseif from_bag==0 and type(ffxi.put_item)=='function' then ok,err=pcall(ffxi.put_item,to_bag,slot,1)
        else return false,'this Windower cannot move items' end
        if not ok then return false,tostring(err) end
        return true
    end

    local function inventory_full()
        local bag=ffxi.get_items and ffxi.get_items(0)
        return type(bag)=='table' and type(bag.max)=='number' and type(bag.count)=='number' and bag.count>=bag.max
    end

    -- Once a fetched ring is used or given up, put_item moves it back where it came from as soon as
    -- it is off the finger and back in the inventory (after the warp's zone, normally).
    local function release_enchant()
        local ring=state.enchant
        state.enchant=nil
        if ring and ring.fetch then
            state.stash_return={id=ring.id,name=ring.name,bag=ring.fetch,bag_id=ring.fetch_bag,deadline=now()+180}
        end
    end

    function state.required_slots(spell)
        return spell and spell.action_type=='Magic' and required[spell.english]
    end

    function state.required_path(phase,spell,ctx)
        local name=spell and spell.english
        if not (spell and spell.action_type=='Magic' and phase_roots[phase] and required[name]) then return end
        local path={phase,name}
        if phase=='midcast' and (name=='Honor March' or name=='Aria of Passion') then
            path={'midcast','Song',name}
        elseif phase=='precast' then
            path={'precast','FC',name}
        end
        if ctx.has_set(path) then return path end
    end

    function state.required(candidate,context,gear,locked,protected)
        local spell=context.spell
        local policy=candidate.settings.features.required_gear
        local requirements=spell and spell.action_type=='Magic' and required[spell.english]
        if not (requirements and phase_roots[context.phase] and policy.enabled) then return end
        local equipment=context.tier and context.tier.equipment or {}
        local chosen={}
        for slot,names in pairs(requirements) do
            local current=lower(name_of(equipment[slot]))
            local asking=lower(name_of(gear[slot]))
            local choice
            if not names then
                choice=env.empty
                if current=='empty' or equipment[slot]==env.empty then chosen[slot]=nil; choice=nil
                elseif locked(slot) or protected(slot) then return nil,'head is locked' end
            else
                for _,name in ipairs(names) do
                    if lower(name)==current then
                        choice=gear[slot] and asking==current and gear[slot] or equipment[slot]
                        break
                    end
                end
                if not choice then
                    if locked(slot) or protected(slot)
                        or (slot=='main' or slot=='range') and not policy.allow_weapon_swap then
                        return nil,slot..' is locked'
                    end
                    local level=context.tier and context.tier.player.main_job_level
                    for _,name in ipairs(names) do
                        if candidate.validate_item(name,slot) and state.owns(name) then
                            local row
                            for _,item in pairs(resources.items) do if item.en==name then row=item; break end end
                            if not (row and row.level and level and level<row.level)
                                and (asking==lower(name) or not choice) then
                                choice=asking==lower(name) and gear[slot] or name
                            end
                        end
                    end
                    if not choice then return nil,'requires equippable '..table.concat(names,' or ') end
                end
            end
            chosen[slot]=choice
        end
        -- A slot satisfied by current gear must be held even if a base set requests a different item.
        return chosen,nil,requirements
    end

    function state.roll_allowed(context,modes)
        local settings=context.tier.settings.features.cor
        local mode=modes.RollMode
        local tp=context.tier.player.tp
        return mode=='AllowSwap' or mode=='Adaptive'
            and (context.status==0 or context.status=='Idle') and type(tp)=='number'
            and tp>=0 and tp<=settings.roll_tp_ceiling
    end

    function state.is_roll(spell)
        return job=='COR' and spell and (spell.type=='CorsairRoll' or spell.english=='Double-Up')
    end

    function state.start_roll(context)
        state.roll={spell=context.spell,actor=context.tier.player.id,
            deadline=now()+context.tier.settings.features.cor.roll_restore_timeout}
    end

    function state.matches_roll(spell)
        local pending=state.roll
        return pending and spell and (pending.spell==spell
            or pending.spell.id==spell.id and pending.spell.english==spell.english)
    end

    function state.end_roll()
        if not state.roll then return end
        state.finished_roll=state.roll.spell
        state.roll=nil
        return true
    end

    local function observes_burst(candidate)
        if not (elemental_observers[job] and candidate.settings.features.skillchain_observer.enabled) then return end
        local path=job=='BLU' and {'midcast','BlueMagic','Magical','ObservedBurst'}
            or {'midcast','Elemental','ObservedBurst'}
        return candidate.lookup(path)~=nil
    end

    function state.observes(candidate)
        return state.roll or state.enchant or observes_burst(candidate)
    end

    function state.action(candidate,action)
        if action and observes_burst(candidate) then
            for _,target in ipairs(action.targets or {}) do
                for _,result in ipairs(target.actions or {}) do
                    local message=result.add_effect_message
                    local elements=chain_elements[message] or (type(message)=='number' and chain_elements[message-97])
                    if elements and target.id then chains[target.id]={elements=elements,expires=now()+8} end
                end
            end
        end
        local ring=state.enchant
        if ring and ring.sent and action and action.actor_id==ring.actor and action.category==5
            and action.param==ring.id then release_enchant(); return true end
        local pending=state.roll
        if not pending or not pending.actor or not action or action.actor_id~=pending.actor
            or action.category~=6 and action.category~=14 then return end
        local ability=resources.job_abilities and resources.job_abilities[action.param]
        local double_up=pending.spell.english=='Double-Up' and ability and ability.type=='CorsairRoll'
        if action.param~=pending.spell.id and not double_up then return end
        for _,target in ipairs(action.targets or {}) do
            if target.id==pending.actor then
                for _,result in ipairs(target.actions or {}) do
                    local msg=result.message
                    if msg==420 or msg==422 or msg==424 or msg==425 or msg==426 or msg==429 then
                        return state.end_roll()
                    end
                end
            end
        end
    end

    function state.action_message(actor,target,param,message)
        if target and (message==6 or message==20 or message==113) then chains[target]=nil end
        local ring=state.enchant
        if ring and ring.sent and actor==ring.actor and (message==55 or message==56 or message==62) then
            release_enchant()
            return true
        end
        local pending=state.roll
        if pending and pending.actor and actor==pending.actor and (not target or target==0 or target==pending.actor)
            and (not param or param==0 or param==pending.spell.id)
            and (message==429 or message==428 or message==16) then return state.end_roll() end
    end

    function state.can_dual_wield(sub)
        if natural_dw[job] or sub=='NIN' or sub=='DNC' then return true end
        if job~='BLU' or not ffxi.get_abilities then return false end
        local learned=ffxi.get_abilities()
        for _,id in ipairs(learned and learned.job_traits or {}) do if id==18 then return true end end
        return false
    end

    function state.receive_dw(candidate,identity,source,args)
        local policy=candidate.settings.features.dw_receiver
        if lower(policy.source)~=source then return end
        local words={}
        for word in args:gmatch('%S+') do words[#words+1]=word end
        local need=tonumber(words[1])
        if source=='gearinfo' then
            local haste=tonumber(words[2])
            local ma=tonumber(words[4])
            if (#words~=3 and #words~=4) or not haste or not (haste>=0 and haste<=100)
                or (words[3]~='true' and words[3]~='false')
                or (#words==4 and words[4]~='true' and words[4]~='false' and not (ma and ma>=0 and ma<=100)) then return end
        elseif #words~=1 then return end
        if words[1]=='false' and source=='gearinfo' or need==-1 and source=='hasteinfo' then
            dw=nil
            return true
        end
        if not (need and need>=0 and need<=80) then return end
        if not state.can_dual_wield(identity.sub) then return end
        dw={need=need,sub=identity.sub,source=source,at=now(),deadline=now()+policy.timeout}
        return true
    end

    function state.dw_need(candidate,ctx)
        local policy=candidate.settings.features.dw_receiver
        if dw and dw.source==lower(policy.source) and dw.sub==ctx.sub and now()<dw.deadline
            and state.can_dual_wield(ctx.sub) then return dw.need end
    end

    local function buff_active(buffs,id,name)
        if not buffs then return false end
        return buffs[id] or buffs[name] or buffs[name:lower()]
    end

    local function estimate_dw_need(ctx)
        if not state.can_dual_wield(ctx.sub) then return end
        local buffs=ctx.buffs or env.buffactive or {}
        local mh=0
        if buff_active(buffs,33,'Haste') then mh=mh+30 end
        local march=buff_active(buffs,214,'March')
        if march then
            local count=type(march)=='number' and march or 1
            mh=mh+count*15
        end
        if buff_active(buffs,228,'Embrava') then mh=mh+25 end
        if buff_active(buffs,604,'Mighty Guard') then mh=mh+15 end
        if mh>43.75 then mh=43.75 end
        local total_haste=math.min(80,25+mh)
        local total_dw_needed=(1-0.20/(1-total_haste/100))*100
        local trait=0
        if job=='NIN' or job=='DNC' then trait=35
        elseif job=='THF' then trait=30
        elseif ctx.sub=='NIN' then trait=25
        elseif ctx.sub=='DNC' then trait=15
        elseif job=='BLU' then trait=10 end
        return math.max(0,math.ceil(total_dw_needed-trait))
    end

    function state.dw(candidate,ctx,modes)
        local tier=modes.DWTier
        if not tier or tier=='Manual' then return end
        if tier=='Auto' then
            local need=state.dw_need(candidate,ctx) or estimate_dw_need(ctx)
            if not need then return end
            for _,row in ipairs(dw_tiers) do
                if need<=row[1] then tier=row[2]; break end
            end
        elseif not state.can_dual_wield(ctx.sub) then return end
        return {'engaged','DW',tier}
    end

    local function equipped_item(slot)
        if not ffxi.get_items then return end
        local gear=ffxi.get_items('equipment')
        if not gear or not (gear.main_bag or gear.range_bag or gear.left_ring_bag or gear.ring1_bag
            or gear.right_ring_bag or gear.ring2_bag) then
            local holder=ffxi.get_items()
            gear=holder and holder.equipment or {}
        end
        local native=ring_slots[slot] or slot
        local bag,index=gear[native..'_bag'],gear[native]
        if bag==nil then bag,index=gear[slot..'_bag'],gear[slot] end
        if type(bag)=='number' and type(index)=='number' and index>0 then
            return ffxi.get_items(bag,index)
        end
    end

    local function worn(item_id)
        for _,slot in ipairs({'ring1','ring2','main'}) do
            local item=equipped_item(slot)
            if item and item.id==item_id then return true end
        end
        return false
    end

    function state.equipped_item_id(slot)
        local item=equipped_item(slot)
        return item and item.id or nil
    end

    function state.aftermath(candidate,ctx,slot,base)
        local options=candidate.settings.features.aftermath
        if not (options and options.enabled and ctx and ctx.buffs) then return end
        local level
        for n=3,1,-1 do
            if ctx.buffs[269+n] or ctx.buffs['aftermath: lv.'..n] or ctx.buffs['Aftermath: Lv.'..n] then
                level=n
                break
            end
        end
        local relic=not level and (ctx.buffs[273] or ctx.buffs.aftermath or ctx.buffs.Aftermath)
        if relic then level=1 end
        if not level then aftermath_key=nil; return end
        local path={}
        for _,value in ipairs(base) do path[#path+1]=value end
        path[#path+1],path[#path+2]='Aftermath','AM'..level
        local function compatible(source)
            local equipped=equipped_item(source)
            local id=equipped and equipped.id
            local item=id and resources.items[id]
            if not item then return end
            if #(options.weapon_ids or {})>0 then
                for _,entry in ipairs(options.weapon_ids) do if id==entry then return id end end
                return
            end
            local family=am_names[item.en] or am_names[item.enl]
            local prime=prime_stages[item.en]
            if (item.level or 0)>=99 and (relic and family=='relic'
                or not relic and (family=='tiered' or prime and prime[id])) then return id end
        end
        local main,range=compatible('main'),compatible('range')
        local main_key=main and 'main:'..main
        local range_key=range and 'range:'..range
        if aftermath_key==false then return end
        local key=aftermath_key or (slot=='range' and range_key) or main_key or range_key
        if key~=main_key and key~=range_key then aftermath_key=false; return end
        if not key then return end
        if slot=='range' and key~=range_key then return end
        aftermath_key=key
        local generic=candidate.lookup(path) and path or nil
        if level==3 and base[1]=='engaged' and key==main_key then
            local item=resources.items[main]
            return generic,item.en,item.enl
        end
        return generic
    end

    function state.preserve_ready(candidate,spell)
        for _,name in ipairs(candidate.settings.features.bst.always_swap_moves) do
            if spell and spell.english==name then return false end
        end
        return true
    end

    function state.burst(settings,paths,spell,ctx)
        if not (elemental_observers[job] and settings.features.skillchain_observer.enabled
            and spell.target and spell.element) then return end
        local chain=chains[spell.target.id]
        local element=spell.element
        if type(element)=='string' then
            element=({Fire=0,Ice=1,Wind=2,Earth=3,Lightning=4,Water=5,Light=6,Dark=7})[element]
        end
        if not (chain and chain.expires>now() and chain.elements[element]) then return end
        for _,path in ipairs(paths or {}) do
            if job=='BLU' and path[2]=='BlueMagic' and path[3]=='Magical'
                and (ctx.buffs[165] or ctx.buffs['burst affinity'] or ctx.buffs['Burst Affinity']) then
                return {'midcast','BlueMagic','Magical','ObservedBurst'}
            elseif job~='BLU' and path[2]=='Elemental' then
                return {'midcast','Elemental','ObservedBurst'}
            end
        end
    end

    function state.guard(candidate,spell)
        if not spell or spell.english~='Utsusemi: Ichi' then return end
        local policy=candidate.settings.features.utsu_guard
        if not policy.enabled then return end
        local buffs=env.buffactive or {}
        local shadows=(buffs[446] or buffs['copy image (4+)']) and 4
            or (buffs[445] or buffs['copy image (3)']) and 3
        if shadows and shadows>=policy.min_shadows then
            env.cancel_spell()
            notify('Utsusemi: Ichi cancelled to preserve existing shadows.')
            return true
        end
    end

    local function resolve_carried_ammo(candidate,id)
        local item=id and resources.items[id]
        if item and item.en and candidate.validate_item(item.en,'ammo') then
            local count=inventory_count(id)
            if count and count>0 then return item.en end
        end
    end

    -- Known 119 NQ -> HQ jug broth pairs whose IDs are not adjacent; adjacent pairs (damage+1) are matched automatically.
    local jug_hq_map={
        [17912]=17920,[17914]=21444,[17915]=17907,[17916]=21445,[17917]=21490,
        [21446]=21449,[21450]=21496,
    }

    function state.ammo_selection(candidate,context,modes,ranged)
        local spell=context.spell
        if not spell then return end
        local name=spell.english or ''
        local bst=candidate.settings.features.bst
        if bst and context.phase=='precast' and (name=='Bestial Loyalty' or name=='Call Beast')
            and modes.JugMode=='Selected' and bst.jug_item_id and bst.jug_item_id>0 then
            local base_id=bst.jug_item_id
            if name=='Bestial Loyalty' and bst.jug_prefer_hq then
                local hq_id=jug_hq_map[base_id]
                if not hq_id then
                    local base_item=resources.items[base_id]
                    local next_item=resources.items[base_id+1]
                    if base_item and next_item and type(base_item.damage)=='number'
                        and next_item.damage==base_item.damage+1 then
                        hq_id=base_id+1
                    end
                end
                local hq=hq_id and resolve_carried_ammo(candidate,hq_id)
                if hq then return nil,hq end
            end
            return nil,resolve_carried_ammo(candidate,base_id)
        end
        local pup=candidate.settings.features.pup
        if pup and context.phase=='precast' and (name=='Repair' or name=='Maintenance')
            and pup.oil_item_id and pup.oil_item_id>0 then
            return nil,resolve_carried_ammo(candidate,pup.oil_item_id)
        end
        local config=candidate.settings.features.ammo
        if not config then return end
        local category,field
        if spell.type=='CorsairShot' or spell.type=='Corsair Shot' then
            category,field={'precast','JA','Quick Draw','Ammo'},'qd_id'
        elseif spell.type=='WeaponSkill' or spell.prefix=='/weaponskill' then
            local magic=({['Leaden Salute']=true,Wildfire=true,Trueflight=true,
                ['Aeolian Edge']=true,['Blade: Ei']=true,['Blade: Yu']=true})[name]
            local kind=magic and 'Magic' or ranged and 'Ranged' or 'Melee'
            category,field={'precast','WS','Ammo',kind},magic and 'magic_id' or ranged and 'ws_id' or 'melee_ws_id'
        elseif ranged then
            local accuracy=modes.Ranged=='Accuracy' or modes.Ranged=='HighAccuracy'
            category,field={'midcast','RA','Ammo',accuracy and 'Accuracy' or 'Normal'},
                accuracy and 'accuracy_id' or 'ranged_id'
        else return end
        local id=config[field]
        local item=id and resources.items[id]
        if item and item.en and candidate.validate_item(item.en,'ammo') then
            local threshold=ranged and config.reserve or 0
            local count=inventory_count(id)
            if count and count>threshold then return category,item.en end
        end
        return category
    end

    function state.ammo(candidate,context,gear)
        local options=candidate.settings.features.ammo_warning
        if not options.enabled then return end
        local name=name_of(gear.ammo or context.tier.equipment.ammo)
        if not name or name=='empty' or state.ammo_notice and now()<state.ammo_notice then return end
        local count=inventory_count(name)
        if count and count<=options.threshold then
            state.ammo_notice=now()+30
            notify(('%s remaining: %d.'):format(name,count))
        end
    end

    -- Seconds until an enchanted item can be used again, from its extdata (0 = ready now).
    -- Only for enchanted gear: a scroll has no charges or timers (its extdata is all zeros).
    local function wait_of(entry)
        local bytes=entry and entry.extdata
        if type(bytes)~='string' or #bytes<12 then return 0 end
        if bytes:byte(2)==0 then return nil end      -- no charges left
        local a,b,c,d=bytes:byte(5,8)
        local ready=SERVER_EPOCH+a+b*256+c*65536+d*16777216
        return math.max(0,ready-os.time())
    end

    local function wait_text(seconds)
        seconds=math.floor(seconds)
        local h,m=math.floor(seconds/3600),math.floor(seconds%3600/60)
        if h>0 then return ('%dh %02dm'):format(h,m) end
        if m>0 then return ('%dm'):format(m+(seconds%60>0 and 1 or 0)) end
        return ('%ds'):format(math.max(1,seconds))
    end

    -- Where the best copy of a teleport item is: a ready copy you can equip from (Inventory or a
    -- Wardrobe) first, then a ready copy in Satchel/Sack/Case. Without a ready copy: owned plus the
    -- shortest wait (nil wait = no charges left on every copy).
    local function locate_teleport(name,kind)
        local ids={}
        for id,item in pairs(resources.items) do if item.en==name then ids[id]=item end end
        local near,far,owned,soonest
        local function scan(bag_id,bag_name,stash)
            local items=ffxi.get_items and ffxi.get_items(bag_id)
            if type(items)~='table' or items.enabled==false then return end
            for index,entry in pairs(items) do
                local row=type(entry)=='table' and (entry.count or 0)>0 and ids[entry.id]
                if row then
                    owned=true
                    local wait=kind=='item' and 0 or wait_of(entry)
                    if wait==0 then
                        local found={row=row,id=entry.id,bag={id=bag_id,name=bag_name},index=entry.slot or index}
                        if stash then far=far or found else near=near or found end
                    elseif wait and (not soonest or wait<soonest) then soonest=wait end
                end
            end
        end
        if kind=='item' then scan(0,nil,false)
        else
            for id,bag in pairs(resources.bags or {}) do if bag.equippable then scan(id,nil,false) end end
        end
        for _,bag in ipairs(stash_bags) do scan(bag.id,bag.name,true) end
        if near then return near end
        if far then far.fetch=true; return far end
        return nil,owned,soonest
    end

    -- Ctrl+W order (owner, 2026-12-11): Warp Ring, then Warp Cudgel, then an Instant Warp scroll.
    -- A Dim. Ring on cooldown tries the other two, which all lead to Reisenjima.
    local teleport_kinds={['Warp Ring']='ring',['Dim. Ring (Holla)']='ring',['Dim. Ring (Dem)']='ring',
        ['Dim. Ring (Mea)']='ring',['Warp Cudgel']='main',['Instant Warp']='item'}
    local teleport_groups={
        {'Warp Ring','Warp Cudgel','Instant Warp'},
        {'Dim. Ring (Holla)','Dim. Ring (Dem)','Dim. Ring (Mea)'},
    }

    local function teleport_order(args)
        for _,group in ipairs(teleport_groups) do
            for _,name in ipairs(group) do
                if lower(name)==lower(args) then
                    local order={name}
                    for _,other in ipairs(group) do if other~=name then order[#order+1]=other end end
                    return order
                end
            end
        end
        return {args}
    end

    -- I33 (owner, 2026-12-12): Ctrl+W casts the Warp spell first on BLM main or sub, and Warp II on a
    -- targeted party member. Facts from the game's own spell table (Windower res/spells.lua, matches
    -- BG-Wiki): Warp id 261, BLM 17, 100 MP, self only; Warp II id 262, BLM 40, 150 MP, self or party.
    -- Both have recast id = spell id. Silence, Mute and Omerta stop all casting.
    local warp_spells={Warp={id=261,level=17,mp=100},['Warp II']={id=262,level=40,mp=150}}
    local no_cast={{6,'silence','Silenced'},{29,'mute','Muted'},{262,'omerta','under Omerta'}}

    local function blm_level(player)
        if player.main_job_id==4 or player.main_job=='BLM' then return player.main_job_level,'BLM' end
        if player.sub_job_id==4 or player.sub_job=='BLM' then return player.sub_job_level,'/BLM' end
    end

    -- nil when the spell can be cast now, else the reason it can't (player words).
    local function warp_blocked(player,name,job_level)
        local facts=warp_spells[name]
        local row=resources.spells and resources.spells[facts.id]
        local level=row and row.levels and row.levels[4] or facts.level
        local mp=row and row.mp_cost or facts.mp
        if type(job_level)=='number' and job_level<level then
            return ('%s needs BLM level %d'):format(name,level)
        end
        local known=ffxi.get_spells and ffxi.get_spells()
        if type(known)=='table' and not known[facts.id] then return "you haven't learned "..name end
        local vitals=player.vitals or {}
        if type(vitals.mp)=='number' and vitals.mp<mp then
            return ('%s needs %d MP (you have %d)'):format(name,mp,vitals.mp)
        end
        local recasts=ffxi.get_spell_recasts and ffxi.get_spell_recasts()
        local wait=type(recasts)=='table' and tonumber(recasts[row and row.recast_id or facts.id]) or 0
        -- Windower's spell recasts count 1/60 s.
        if wait>0 then return ('%s is on recast (ready in %s)'):format(name,wait_text(wait/60)) end
        local buffs=env.buffactive or {}
        for _,entry in ipairs(no_cast) do
            if buff_active(buffs,entry[1],entry[2]) then return ("you can't cast %s while %s"):format(name,entry[3]) end
        end
    end

    local function party_member(player,target)
        if type(target)~='table' or not target.id or target.id==player.id then return nil end
        local party=ffxi.get_party and ffxi.get_party()
        if type(party)~='table' then return nil end
        for i=1,5 do
            local member=party['p'..i]
            if type(member)=='table' and type(member.mob)=='table' and member.mob.id==target.id then
                return member.name or target.name or 'your party member'
            end
        end
    end

    -- What Ctrl+W should do with the spells before any ring or item:
    -- 'cast', command, message, party member's name (Warp II); 'stop', reason (Warp II target, never fall
    -- back); or 'items', note or nil. Warp II is cast by name, so a target change in the wait can't move it.
    function state.warp_spell(requested)
        local in_group=false
        for _,name in ipairs(teleport_groups[1]) do if lower(name)==lower(requested) then in_group=true end end
        if not in_group then return 'items' end
        local player=ffxi.get_player()
        if type(player)~='table' then return 'items' end
        local job_level,job=blm_level(player)
        if not job then return 'items' end
        local target=ffxi.get_mob_by_target and ffxi.get_mob_by_target('t')
        local member=party_member(player,target)
        if member then
            local why=warp_blocked(player,'Warp II',job_level)
            if why then return 'stop',('Warp II not cast on %s: %s. Nothing else used, so you stay put.'):format(member,why) end
            return 'cast',('input /ma "Warp II" %s'):format(member),('Casting Warp II on %s.'):format(member),member
        end
        local why=warp_blocked(player,'Warp',job_level)
        if why then return 'items',(why:gsub('^%l',string.upper)) end
        return 'cast','input /ma "Warp" <me>','Casting Warp ('..job..').'
    end

    -- Ctrl+W with a Warp spell: say so (party chat for Warp II), cast after WARP_DELAY; the same key
    -- again before then cancels. Returns true when this press cancelled a pending cast.
    -- delay: features.warp_spells.delay (owner, 2026-12-12: shared setting, default 3; 0 casts at once).
    function state.start_warp(requested,command,message,member,delay)
        delay=math.floor(tonumber(delay) or 3)
        if delay<=0 then
            notify(message,207)
            env.windower.send_command(command)
            return
        end
        state.warp_pending={requested=requested,command=command,member=member,deadline=now()+delay}
        local unit=delay==1 and 'second' or 'seconds'
        if member then env.windower.send_command(('input /p Warping %s in %d %s!'):format(member,delay,unit)) end
        notify(('%s in %d %s (press Ctrl+W again to cancel).'):format(message:gsub('%.$',''),delay,unit),207)
    end

    function state.cancel_warp(requested)
        local warp=state.warp_pending
        if not warp or (requested and lower(warp.requested)~=lower(requested)) then return false end
        state.warp_pending=nil
        notify('Warp cancelled.',207)
        if warp.member then env.windower.send_command('input /p Warp cancelled.') end
        return true
    end

    local function start_teleport(candidate,args,locked,note)
        local player=ffxi.get_player()
        if not player or not player.id then return nil,'Character identity is unavailable.' end
        local skipped,any_owned={note},false
        for _,name in ipairs(teleport_order(args)) do
            local kind=teleport_kinds[name]
            local found,owned,wait=locate_teleport(name,kind)
            if owned or found then any_owned=true end
            if not found then
                if owned then
                    skipped[#skipped+1]=wait and ('%s is on cooldown (ready in %s)'):format(name,wait_text(wait))
                        or name..' has no charges left'
                end
            elseif found.fetch and inventory_full() then
                skipped[#skipped+1]=('Inventory is full, so %s cannot come out of your %s'):format(name,found.bag.name)
            else
                local slots=kind=='ring' and {'ring2','ring1'} or kind=='main' and {'main'} or {false}
                local slot
                for _,option in ipairs(slots) do
                    if not option or not locked(option) and candidate.validate_item(name,option) then slot=option; break end
                end
                if slot==nil then
                    skipped[#skipped+1]=kind=='main' and name..' cannot go in your main hand right now (check //gs enable)'
                        or 'Neither ring slot can take '..name..' right now (check //gs enable)'
                else
                    if found.fetch and state.stash_return and state.stash_return.id==found.id then state.stash_return=nil end
                    state.enchant={id=found.id,name=name,slot=slot or nil,actor=player.id,teleport=true,
                        kind=kind,requested=args,deadline=now()+30}
                    if found.fetch then
                        state.enchant.fetch,state.enchant.fetch_bag=found.bag.name,found.bag.id
                        state.enchant.fetch_deadline=now()+5
                        state.enchant.fetch_slot=found.index
                        local moved,err=move(found.bag.id,0,found.index)
                        if not moved then
                            state.enchant=nil
                            skipped[#skipped+1]=name..' could not come out of your '..found.bag.name..': '..err
                        end
                    end
                    if state.enchant then
                        -- Normal colour: the teleport is still going ahead.
                        if #skipped>0 then notify(table.concat(skipped,'; ')..', so using '..name..'.',207)
                        elseif lower(name)~=lower(args) then notify('No '..args..', so using '..name..'.',207) end
                        return state.enchant
                    end
                end
            end
        end
        if not any_owned then
            return nil,(note and note..', and ' or '')..args..' is not in your inventory, wardrobes, Satchel, Sack or Case.'
        end
        return nil,'No teleport ready: '..table.concat(skipped,'; ')..'.'
    end

    function state.start_enchant(candidate,args,locked,teleport,note)
        local policy=candidate.settings.features.enchantment
        if teleport then
            if state.enchant or state.roll then return nil,'Temporary equipment is already active.' end
            return start_teleport(candidate,args,locked,note)
        end
        if not policy.enabled then return nil,'Enchantment is off.' end
        if state.enchant or state.roll then return nil,'Temporary equipment is already active.' end
        local row
        for id,item in pairs(resources.items) do
            if available_rings[item.en] and (tonumber(args)==id or lower(args)==lower(item.en)) then
                local allowed=#policy.allowed_items==0
                for _,selected in ipairs(policy.allowed_items) do if id==selected then allowed=true; break end end
                if allowed and state.owns(id) then row=item; break end
            end
        end
        if not row then return nil,'Select an allowed, accessible enchanted ring.' end
        local player=ffxi.get_player()
        if not player or not player.id then return nil,'Character identity is unavailable.' end
        for _,slot in ipairs({'ring1','ring2'}) do
            if not locked(slot) and candidate.validate_item(row.en,slot) then
                state.enchant={id=row.id,name=row.en,slot=slot,actor=player.id,deadline=now()+policy.timeout}
                return state.enchant
            end
        end
        return nil,'Neither ring slot can equip '..row.en..'.'
    end

    function state.select_ninjutsu(args,identity,modes)
        if job~='NIN' then return nil,'Ninjutsu selection requires NIN.' end
        local request=lower(args)
        if request=='selected' then request=lower(modes.Elemental) end
        if request=='shadows' then request='utsusemi' end
        local family
        for name in pairs(ninjutsu) do if lower(name)==request then family=name; break end end
        if not family then return nil,'Select a ninjutsu family, Selected, or Shadows.' end
        local player=ffxi.get_player()
        local learned=ffxi.get_spells and ffxi.get_spells()
        local recasts=ffxi.get_spell_recasts and ffxi.get_spell_recasts()
        local tiers=family~='Utsusemi' and modes.Proc=='On' and {'Ni'} or {'San','Ni','Ichi'}
        for _,tier in ipairs(tiers) do
            local name=family..': '..tier
            for id,row in pairs(resources.spells or {}) do
                local level=row.levels and row.levels[identity.job_id]
                local recast=recasts and recasts[row.recast_id or id]
                local req=type(level)=='number' and (level>99 and 99 or level) or nil
                if row.en==name and learned and learned[id] and player and req and player.main_job_level
                    and player.main_job_level>=req and type(recast)=='number' and recast<=0 then
                    return ('input /ma "%s" %s'):format(name,family=='Utsusemi' and '<me>' or '<t>')
                end
            end
        end
        return nil,'No matching learned ninjutsu is ready.'
    end

    function state.ready_menu()
        local learned=ffxi.get_abilities and ffxi.get_abilities()
        return learned and learned.pet_commands or {}
    end

    function state.resolve_ready(args,menu)
        if job~='BST' then return nil end
        local request=lower(args)
        local number=tonumber(request)
        local family=ready_families[request]
        local ordinal,indexed=0,nil
        for _,id in ipairs(menu) do
            local row=resources.job_abilities and resources.job_abilities[id]
            if row and row.type=='Monster' and type(row.en)=='string' then
                ordinal=ordinal+1
                if row.en:match("^[A-Za-z0-9 .()?'_-]+$") then
                    if number==id or lower(row.en)==request or request=='default'
                        or (family and ready_family(row.en)==family) then
                        return row
                    end
                    if number==ordinal then indexed=row end
                end
            end
        end
        return indexed
    end

    local function selector_input(row,verb)
        local recasts=ffxi.get_ability_recasts and ffxi.get_ability_recasts()
        local recast=recasts and recasts[row.recast_id]
        if not (type(recast)=='number' and recast<=0) then
            return nil,row.en..' is on recast or its recast is unknown.'
        end
        local player=ffxi.get_player()
        player=player and (player.vitals or player)
        if player and row.mp_cost and verb=='pact' and player.mp and player.mp<row.mp_cost then
            return nil,'Insufficient MP for '..row.en..'.'
        end
        if player and row.tp_cost and row.tp_cost>0 and (not player.tp or player.tp<row.tp_cost) then
            return nil,'Insufficient TP for '..row.en..'.'
        end
        local target=(verb=='ready' or row.targets==1) and '<me>' or '<t>'
        return ('input /%s "%s" %s'):format((verb=='ready' or verb=='pact') and 'pet' or 'ja',row.en,target)
    end

    function state.ready_input(row)
        return selector_input(row,'ready')
    end

    function state.select_action(verb,args,identity,modes)
        local pet_command=verb=='pact'
        if verb=='step' and (job=='DNC' or identity.sub=='DNC') then
            if lower(args)=='main' then args=modes.MainStep or 'Quickstep'
            elseif lower(args)=='alt' then args=modes.AltStep or 'Box Step' end
            local selected
            for name in pairs(steps) do if lower(args)==lower(name) then selected=name; break end end
            if not selected then return nil,'Select Main, Alt, or a named Step.' end
            args=selected
        elseif verb=='qd' and job=='COR' then
            if lower(args)=='main' then args=modes.MainQD
            elseif lower(args)=='alt' then args=modes.AltQD end
            local selected
            for name in pairs(shot_names) do
                if lower(args)==lower(name) or lower(args)==lower(name..' Shot') then selected=name..' Shot'; break end
            end
            if not selected then return nil,'Select Main, Alt, or a Quick Draw element.' end
            args=selected
        elseif verb=='ready' and job=='BST' then
            if not (env.pet and env.pet.isvalid) then return nil,'An active pet is required.' end
            local row=state.resolve_ready(args,state.ready_menu())
            if row then return state.ready_input(row) end
            return nil,'That action is unavailable in the current action menu.'
        elseif verb=='pact' and job=='SMN' then
            if not (env.pet and env.pet.isvalid) then return nil,'An active pet is required.' end
        else return nil,'Selector unavailable for this job.' end
        local learned=ffxi.get_abilities and ffxi.get_abilities()
        local available=learned and learned[pet_command and 'pet_commands' or 'job_abilities']
        for _,id in ipairs(available or {}) do
            local row=resources.job_abilities and resources.job_abilities[id]
            if row and (lower(row.en)==lower(args) or pet_command and tonumber(args)==id) then
                local valid=not pet_command or row.type=='BloodPactRage' or row.type=='BloodPactWard'
                if valid and row.en:match("^[A-Za-z0-9 .()?'_-]+$") then
                    return selector_input(row,verb)
                end
            end
        end
        return nil,'That action is unavailable in the current action menu.'
    end

    -- The ring was used (aftercast) or cancelled by hand: end it the same way as every other ending,
    -- so a ring fetched from Satchel, Sack or Case is still put back (live 2026-12-11: a real warp
    -- cleared the ring in aftercast and it stayed in the inventory).
    function state.finish_enchant()
        if state.enchant then release_enchant() end
    end

    function state.cancel_teleport()
        state.warp_pending=nil
        if not (state.enchant and state.enchant.teleport) then return false end
        release_enchant()
        return true
    end

    function state.tick(busy)
        local warp=state.warp_pending
        if warp and not busy and now()>=warp.deadline then
            state.warp_pending=nil
            env.windower.send_command(warp.command)
        end
        local ring=state.enchant
        if ring then
            if now()>=ring.deadline then release_enchant(); notify('Enchantment timed out.',ring.teleport and 207 or nil); return 'enchant' end
            if ring.fetch and not ring.fetched then
                if in_inventory(ring.id) then
                    ring.fetched=true
                    if ring.equip then ring.equip() end
                elseif now()>=ring.fetch_deadline then
                    release_enchant()
                    notify(('%s did not come out of your %s (slot %s).'):format(ring.name,ring.fetch,tostring(ring.fetch_slot)),207)
                    return 'enchant'
                end
            end
            if ring.kind=='item' then
                -- Instant Warp: nothing to equip, read once it is in the Inventory.
                if not ring.sent and not busy and (not ring.fetch or ring.fetched) then
                    ring.sent=true
                    env.windower.send_command(('input /item "%s" <me>'):format(ring.name))
                end
            elseif not ring.sent and not busy and now()>=(ring.next_check or 0) then
                ring.next_check=now()+0.25
                local item=equipped_item(ring.slot)
                local matched=item and item.id==ring.id
                local wait=matched and wait_of(item)
                if matched and (wait==nil or wait>60) then
                    -- The copy that went on is not the ready one (two Warp Cudgels, say).
                    release_enchant()
                    notify(wait and ('%s is on cooldown (ready in %s).'):format(ring.name,wait_text(wait))
                        or ring.name..' has no charges left.',ring.teleport and 207 or nil)
                    return 'enchant'
                end
                local bytes=item and item.extdata
                -- Use the readiness flags and server timestamps from Windower's enchanted extdata format.
                if item and item.id==ring.id and type(bytes)=='string' and #bytes>=12
                    and bytes:byte(2)>0 and bytes:byte(4)%128>=64 then
                    local function timestamp(offset)
                        local a,b,c,d=bytes:byte(offset,offset+3)
                        return SERVER_EPOCH+a+b*256+c*65536+d*16777216
                    end
                    local wall=os.time()
                    if wall>=timestamp(5) and wall>=timestamp(9) then
                        ring.sent=true
                        env.windower.send_command(('input /item "%s" <me>'):format(ring.name))
                    end
                end
            end
        end
        local back=state.stash_return
        if back and not busy then
            if now()>=back.deadline then state.stash_return=nil
            elseif not state.enchant and now()>=(back.next_check or 0) then
                back.next_check=now()+1
                local index=not worn(back.id) and in_inventory(back.id)
                if index then
                    state.stash_return=nil
                    local moved,err=move(0,back.bag_id,index)
                    if not moved then notify(back.name..' could not go back to your '..back.bag..': '..err) end
                end
            end
        end
        for id,chain in pairs(chains) do if chain.expires<=now() then chains[id]=nil end end
        if state.roll and now()>=state.roll.deadline then state.end_roll(); return 'roll' end
        if dw and now()>=dw.deadline then dw=nil; return 'dw' end
    end

    return state
end

return M
