-- Generated entries load this trusted file by absolute path and call install.
local M={}
local supported_jobs={
    RDM=true,RUN=true,SCH=true,BLU=true,SMN=true,GEO=true,BRD=true,COR=true,WHM=true,BLM=true,
    PLD=true,WAR=true,SAM=true,DRK=true,DRG=true,MNK=true,
    THF=true,DNC=true,NIN=true,RNG=true,BST=true,PUP=true,
}

function M.install(env,data_root,binding,services)
    assert(type(data_root)=='string' and data_root:match('^[A-Za-z]:[/\\]'),
        'PlayerSystem requires the absolute GearSwap data path')
    data_root=data_root:gsub('[/\\]+$','')
    local function maintained(path)
        return env.dofile(data_root..'/PlayerSystem/'..path)
    end

    local reader=maintained('core/managed_data.lua')
    local problem=reader.check_binding(binding)
    assert(not problem,problem)
    assert(supported_jobs[binding.job],'unsupported PlayerSystem job')
    binding=reader.copy(binding)
    local job=maintained('jobs/'..binding.job..'.lua')
    local subjob_rune_command
    local lifecycle=maintained('core/lifecycle.lua')
    local windows=maintained('core/windows_profile_files.lua')
    local eligibility=maintained('core/eligibility.lua')
    local route_module=maintained('core/routing.lua')
    local reaction_module=maintained('core/reactions.lua')
    local refresh_module=maintained('core/apply_now.lua')
    local state_module=maintained('core/live_state.lua')
    local controls_module=maintained('modules/controls.lua')
    local overlay_module=maintained('modules/g13_overlay.lua')
    local hotkey_module=maintained('modules/hotkeys.lua')
    local wording=maintained('core/wording.lua')
    local windower=env.windower
    local res=env.gearswap.res
    -- Chat colours: 123 (red) for problems; 207, the colour Windower addons use for ordinary lines, for status.
    -- A line the game has to wrap loses its colour on the second row (live 2026-12-13), so a long message
    -- goes out as several short lines, each with its own colour.
    local CHAT_WIDTH=96
    local function notify(message,colour)
        local line='[PlayerSystem '..binding.profile_id..'/'..binding.job..'] '..message
        while true do
            -- Colour codes take no room on screen, so only visible letters count toward the width.
            local at,seen,open,cut,cut_open=1,0,false,nil,false
            while at<=#line and seen<=CHAT_WIDTH do
                if line:byte(at)==30 then open=line:byte(at+1)~=1; at=at+2
                else
                    seen=seen+1
                    if line:byte(at)==32 and seen>=40 and seen<=CHAT_WIDTH then cut,cut_open=at,open end
                    at=at+1
                end
            end
            if seen<=CHAT_WIDTH or not cut then break end
            windower.add_to_chat(colour or 123,line:sub(1,cut-1)..(cut_open and wording.PLAIN or ''))
            line='  '..(cut_open and wording.POP or '')..line:sub(cut+1)
        end
        windower.add_to_chat(colour or 123,line)
    end
    local function inform(message) notify(message,207) end
    local routing
    -- Mode, weapon and lock changes say what they changed in chat (owner, 2026-12-05: the old job files did).
    local function mode_snapshot()
        local modes={}
        for family,value in pairs(routing.modes or {}) do modes[family]=value end
        local function path(p) return p and table.concat(p,' ') or nil end
        return {modes=modes,weapon=routing.weapon,weapon_lock=routing.weapon_lock and true or false,
            defense=path(routing.defense_selection),defense_lock=path(routing.defense_lock)}
    end
    local function announce_modes(before,candidate)
        local after=mode_snapshot()
        local families={}
        for family in pairs(after.modes) do families[#families+1]=family end
        table.sort(families)
        for _,family in ipairs(families) do
            local value=after.modes[family]
            if value~=before.modes[family] then inform(wording.mode_change(family,value)) end
        end
        -- One weapon lock (owner, 2026-12-06): a picked Weapon Set is locked on, Weapon Lock can freeze the
        -- weapons in hand, and Default (or Weapon Lock again) hands weapons back to the sets.
        if after.weapon~=before.weapon or after.weapon_lock~=before.weapon_lock then
            if after.weapon then
                local id=candidate and candidate.lookup({'weapons',after.weapon})
                local items=id and wording.weapon_items(candidate.resolved.definitions[id])
                inform('Weapon Set: '..wording.pop(after.weapon)..(items and (' ('..items..')') or '')
                    ..', locked on. Weapon Lock or the Default step unlocks it.')
            elseif after.weapon_lock then
                inform('Weapons '..wording.pop('locked')..': your sets will not change the weapons you are holding until you press Weapon Lock again.')
            else
                inform('Weapon Set: '..wording.pop('Default')..' (your sets choose your weapons).')
            end
        end
        if after.defense~=before.defense and after.defense then inform('Defense will use your '..wording.pop(wording.defense(after.defense))..'.') end
        if after.defense_lock~=before.defense_lock then
            inform(after.defense_lock and ('Defense '..wording.pop('locked')..': staying in your '..wording.pop(wording.defense(after.defense_lock))..' until you unlock it.')
                or 'Defense '..wording.pop('unlocked')..': your normal sets are back.')
        end
    end
    local function read_identity()
        local player=windower.ffxi.get_player()
        local info=windower.ffxi.get_info() or {}
        return {name=player and player.name,job_id=player and player.main_job_id,server=info.server,main=binding.job,
            status=player and player.status,sub=player and player.sub_job,sub_id=player and player.sub_job_id,
            info=info,player=player}
    end
    local now=services and services.now or windows.clock()
    local host={now=now,notify=notify,identity=read_identity,
        prepare_clock=services and (services.prepare_clock or services.now) or os.clock}
    local read=services and services.read_profile or windows.new(data_root..'/PlayerProfiles')
    local inputs={'Profile.lua','Equipment.lua','Settings.lua','Hotkeys.lua','Controls.lua',
        'Sets/'..binding.job..'.lua'}

    local shared_events={}
    function host.observe(event,callback)
        if event=='mouse' or event=='unhandled command' then
            local shared=shared_events[event]
            if not shared then
                shared={callbacks={}}
                shared.id=assert(windower.raw_register_event(event,function(...)
                    local handled
                    for i=1,#shared.callbacks do
                        handled=shared.callbacks[i](...) or handled
                        if handled and event=='mouse' then return handled end
                    end
                    return handled
                end),'could not register '..event)
                shared_events[event]=shared
            end
            shared.callbacks[#shared.callbacks+1]=callback
            return function()
                for i,fn in ipairs(shared.callbacks) do
                    if fn==callback then table.remove(shared.callbacks,i); break end
                end
                if #shared.callbacks==0 then
                    windower.unregister_event(shared.id)
                    shared_events[event]=nil
                end
            end
        end
        if event=='outgoing chunk' or event=='incoming chunk' then
            local packet=event=='outgoing chunk' and 0x015 or 0x076
            local extra=event=='incoming chunk' and job.incoming_packets or nil
            local observer=callback
            callback=function(id,...)
                if id==packet or (extra and extra[id]) then observer(id,...) end
            end
        end
        local id=windower.raw_register_event(event,callback)
        assert(id~=nil,'could not register '..event)
        return function() windower.unregister_event(id) end
    end

    local function read_inputs()
        local sources={}
        for _,name in ipairs(inputs) do
            local bytes,problem=read(binding.profile_id,name,2097152)
            if problem then
                if problem.retryable then return nil,problem.message end
                error(problem.message,0)
            end
            sources[name]=bytes
        end
        return sources
    end

    local function prepare(sources,revision,refreshing)
        local profile=reader.profile_document(sources,binding)
        local options=reader.copy(job.options)
        options.profile=profile
        options.job_options=function(code) return maintained('jobs/'..code..'.lua').options end
        assert(env.empty~=nil,'GearSwap empty sentinel unavailable')
        options.empty=env.empty
        options.validate_item=eligibility.validator(res.items,res.bags,env.bit.band,job.id)
        local hotkey_problems={}
        if not refreshing then
            options.hotkey_problem=function(problem) hotkey_problems[#hotkey_problems+1]=problem end
        end
        local candidate=reader.prepare_job(sources,binding.job,options)
        candidate.hotkey_problems=hotkey_problems
        candidate.validate_item=options.validate_item
        candidate.lookup=reader.path_index(candidate.resolved)
        candidate.last_paths={}
        candidate.revision=revision
        if sources['Controls.lua'] then
            local ok,controls=pcall(function()
                return reader.controls(reader.parse(sources['Controls.lua'],'Controls.lua'))
            end)
            if ok then candidate.controls=controls
            elseif refreshing then error(controls,0)
            else notify('Optional controls ignored: '..tostring(controls)) end
        end
        return candidate
    end

    function host.prepare()
        local first,problem=read_inputs()
        if not first then return nil,problem end
        local sources
        sources,problem=read_inputs()
        if not sources then return nil,problem end
        for _,name in ipairs(inputs) do
            if first[name]~=sources[name] then
                return nil,'profile read: '..name..' changed between startup reads'
            end
        end
        return prepare(sources,reader.revision(sources,binding.job))
    end

    function host.prepare_refresh(expected)
        local sources,problem=read_inputs()
        if not sources then return nil,problem end
        local revision=reader.revision(sources,binding.job)
        if revision~=expected then error('files differ from the save',0) end
        return prepare(sources,revision,true)
    end

    local tier=maintained('core/tier1.lua').new(env,job,now,notify)
    local tier2=maintained('core/tier2.lua').new(env,binding.job,now,notify,job.ready_family)
    routing=route_module.new(env,reader,job,notify,tier,tier2,binding.job,wording,inform)
    routing.tier=tier
    local socket=env.gearswap.socket
    local reaction_clock=services and services.now or (socket and socket.gettime) or now
    local reactions=reaction_module.new(env,host.prepare_clock,notify,reaction_clock,
        function(name) inform(wording.emergency_hp_ws:format(name)) end,binding.job)
    local function busy(session)
        return session.in_action or session.in_pet_action
            or env.midaction and env.midaction() or env.pet_midaction and env.pet_midaction()
    end
    local function execute_ready(session,row)
        reactions.manual_command()
        if busy(session) then return false,'Wait until the current action finishes.' end
        local command,reason=tier2.ready_input(row)
        if not command then return false,reason end
        windower.send_command(command)
        return true
    end
    local controls=controls_module.new(env,routing,services,notify,reader.addon_operation,inform,tier2,execute_ready)
    local hotkeys=hotkey_module.new(env,controls,reader.normalize_chord,notify,wording,binding.job,inform)
    local panel=maintained('modules/status_panel.lua').new(env,binding,job,routing,host.observe,
        services and services.now or (socket and socket.gettime) or now,notify,
        services and services.overlay_folder or (data_root..'/PlayerProfiles/'..binding.profile_id..'/.live'),
        services and services.overlay_root or data_root..'/../../VanadielNexus/nexus_overlay/',
        services and services.status_panel)
    host.profile_applied=panel.change
    local overlay=overlay_module.new(env,binding,controls,routing,host.observe,
        services and services.now or (socket and socket.gettime) or now,notify,
        services and services.overlay_folder or (data_root..'/PlayerProfiles/'..binding.profile_id..'/.live'),
        hotkeys.owns_overlay_chord, services and services.overlay_root or data_root..'/../../VanadielNexus/nexus_overlay/',
        maintained('modules/g13_view.lua'))
    local publish=services and services.publish_live
        or state_module.new(data_root..'/PlayerProfiles/'..binding.profile_id,windower,notify)
    local refresh=refresh_module.new(env,binding,host,routing,publish,controls)
    local function finish_action(session)
        session.in_action,session.action_paths,session.action_mode,session.action_spell=false,nil,nil,nil
        session.action_phase=nil
        session.action_deadline=nil
    end
    local function finish_pet_action(session)
        session.in_pet_action,session.pet_paths,session.pet_mode,session.pet_spell=false,nil,nil,nil
        session.pet_deadline,session.pet_retry_at,session.pet_actor,session.pet_gear=nil,nil,nil,nil
    end
    local function track_action(session,paths,mode,spell,phase)
        session.in_action,session.action_paths,session.action_mode,session.action_spell=true,paths,mode,spell
        session.action_phase=phase
        session.action_deadline=host.now()+12
    end
    local request_status_restore,observe_status_thresholds,action_context
    local function conduit()
        local buffs=env.buffactive or {}
        return buffs[504] or buffs['astral conduit']
    end
    local function pet_hold_mode()
        if binding.job=='SMN' and conduit() and routing.modes.Conduit=='Hold' then return 'Conduit' end
        local buffs=env.buffactive or {}
        if binding.job=='BST' and (buffs[498] or buffs.unleash)
            and routing.modes.Unleash=='Hold' then return 'Unleash' end
    end
    local function pet_timeout(candidate)
        if binding.job=='SMN' and not conduit() then return candidate.settings.features.smn.pet_gear_timeout end
        return 8
    end
    local function current_pet_key()
        local pet=env.pet
        if pet and pet.isvalid then return pet.id or pet.index or pet.name end
    end
    local function pet_hold(session)
        local hold=session.pet_hold
        if not hold then return end
        if hold.pet~=current_pet_key() or hold.mode~=pet_hold_mode() then
            session.pet_hold=nil
            return
        end
        return hold
    end

    function host.ready(session,identity)
        finish_action(session)
        finish_pet_action(session)
        session.pet_hold=nil
        routing.reset()
        routing.ready(session.candidate)
        routing.select_subjob(identity.sub)
        tier.reset()
        tier2.reset()
        local stale=session.candidate.stale_settings_jobs or {}
        if #stale>0 then inform('Settings for inactive jobs skipped: '..table.concat(stale,', ')..'.') end
        tier.ready(session.candidate,identity)
        session.status_restore_pending=false
        session.threshold_state,session.threshold_sample=nil,nil
        if job.reset then job.reset() end
        controls.ready(session,identity)
        refresh.ready(session,identity)
        overlay.start(identity)
        panel.start(session.candidate,identity)
        hotkeys.sync(session.candidate,identity)
    end
    function host.stopped(session)
        hotkeys.stop()
        overlay.stop()
        panel.stop()
        controls.stop()
        refresh.stop(session)
        reactions.reset()
        tier.reset()
        tier2.reset()
    end
    local function dead(status)
        return status==2 or status==3 or status=='Dead' or status=='Engaged dead'
    end
    function host.tick(session,identity)
        if dead(identity.status) and tier2.cancel_teleport() then request_status_restore(session) end
        if session.action_deadline and host.now()>=session.action_deadline
            and env.midaction and not env.midaction() then
            finish_action(session)
            refresh.cancelled(session)
        end
        if session.pet_retry_at and host.now()>=session.pet_retry_at then
            session.pet_retry_at=nil
            if session.in_pet_action and session.pet_paths and session.pet_spell then
                windower.send_command('gs c ps route-pet-retry')
            end
        end
        if session.pet_deadline and host.now()>=session.pet_deadline
            and (not env.pet_midaction or not env.pet_midaction()) then
            finish_pet_action(session)
            refresh.cancelled(session)
            request_status_restore(session)
        end
        local tier2_changed=tier2.tick(session.in_action or session.in_pet_action or (env.midaction and env.midaction()))
        if tier2_changed=='roll' and session.action_spell==tier2.finished_roll then finish_action(session) end
        local released=session.pet_hold and not pet_hold(session)
        local threshold_changed=observe_status_thresholds(session,identity)
        local job_changed=job.tick and job.tick(host.now(),select(3,action_context(session.candidate,identity)))
        if tier.tick(session.candidate,identity) or tier2_changed or (routing.restore_pending and not tier2.roll and not tier2.enchant) or released or threshold_changed or job_changed then
            request_status_restore(session)
        end
        refresh.tick(session,identity)
        hotkeys.sync(session.candidate,identity)
        reactions.tick(session.in_action or session.in_pet_action,
            session.candidate.settings.features.emergency_hp_ws,identity.player)
        overlay.tick(identity)
    end
    local session=lifecycle.new(host,binding,job.id)

    local function context_elements(info)
        local world=env.world or {}
        local day=res.days and res.days[info.day]
        -- Use storm-adjusted weather when the cache describes the current weather.
        local weather_id=info.weather
        if weather_id and world.real_weather_id==weather_id then weather_id=world.weather_id or weather_id end
        local weather=res.weather and res.weather[weather_id]
        return day and day.element,weather and weather.element,weather and weather.intensity
    end

    local equipment_resources={}
    local function equipped_resource(slot)
        local name=env.player and env.player.equipment and env.player.equipment[slot]
        if type(name)~='string' then return end
        if equipment_resources[name]==nil then
            equipment_resources[name]=false
            for _,item in pairs(res.items or {}) do
                if item.en==name or item.enl==name then
                    equipment_resources[name]=item
                    break
                end
            end
        end
        return equipment_resources[name] or nil
    end

    local function set_filled(candidate,path)
        local id=path and candidate.lookup(path)
        local set=id and candidate.resolved.definitions[id]
        if not set or type(set.provenance)~='table' then return false end
        for _,provenance in pairs(set.provenance) do
            if not provenance.omitted then return true end
        end
        return false
    end

    action_context=function(candidate,identity,spell)
        local day,weather,intensity=context_elements(identity.info)
        routing.select_subjob(identity.sub)
        local ffxi=windower.ffxi
        local player=identity.player or env.player or {}
        if player.vitals then
            -- The Windower player record keeps vitals nested; GearSwap's user player flattens them.
            local live=player
            player=setmetatable({}, {__index=function(_,key) return live.vitals[key] or live[key] end})
        end
        return day,weather,{
            day=day,weather=weather,intensity=intensity,buffs=env.buffactive or {},
            target=spell and spell.target,pet=env.pet,modes=routing.modes,
            current_target=ffxi.get_mob_by_target and ffxi.get_mob_by_target('t'),
            mob_by_id=ffxi.get_mob_by_id,
            sub=identity.sub,sub_id=identity.sub_id,
            can_dual_wield=tier2.can_dual_wield(identity.sub),
            request_macro=tier.request_macro,
            slot_disabled=routing.slot_disabled,
            player=player,
            equipment=env.player and env.player.equipment or {},
            equipped_resource=equipped_resource,
            equipped_item_id=tier2.equipped_item_id,
            true_shot=tier.true_shot,
            send_command=env.windower and env.windower.send_command,
            status=identity.status,settings=candidate.settings,world=env.world,now=host.now,
            has_set=function(path) return set_filled(candidate,path) end,
        }
    end

    local latent_jobs={RDM=true,BLM=true,BLU=true,SCH=true,WHM=true}
    local observed_job=binding.job:lower()
    observe_status_thresholds=function(session,identity)
        if not latent_jobs[binding.job] and binding.job~='NIN' and binding.job~='PLD' then return end
        local now=host.now()
        if session.threshold_sample and now<session.threshold_sample then return end
        if session.in_action or session.in_pet_action or (env.midaction and env.midaction())
            or (env.pet_midaction and env.pet_midaction()) then return end
        session.threshold_sample=now+1
        local candidate=session.candidate
        local policy=candidate.settings.features[observed_job]
        local previous=session.threshold_state
        local current
        if binding.job=='PLD' then
            local player=identity.player or env.player or {}
            local vitals=player.vitals or player
            local floor=policy and policy.duban_fallback_hp or 0
            if floor>0 and type(vitals.hpp)=='number' and vitals.hpp<=floor
                and set_filled(candidate,{'utility','FallbackShield'}) then
                current='DubanFallback'
            end
        elseif identity.status==0 or identity.status=='Idle' then
            if binding.job=='NIN' then
                local clock=env.world and env.world.time
                if policy.day_movement and type(clock)=='number' then
                    local route=clock>=360 and clock<1080 and 'DayMovement' or 'NightMovement'
                    if set_filled(candidate,{'idle',route}) then current=route end
                end
            else
                local player=identity.player or env.player or {}
                local vitals=player.vitals or player
                local blm_death=binding.job=='BLM' and (routing.modes.Idle=='Death'
                    or routing.modes.DeathMode=='Single' or routing.modes.DeathMode=='Lock')
                if binding.job=='BLM' and not blm_death and type(vitals.hpp)=='number'
                    and vitals.hpp<=policy.latent_dt_hpp and set_filled(candidate,{'idle','LatentDT'}) then
                    current='LatentDT'
                elseif not blm_death and type(vitals.mpp)=='number'
                    and vitals.mpp<=policy.latent_refresh_mpp and set_filled(candidate,{'idle','LatentRefresh'}) then
                    current='LatentRefresh'
                end
            end
        end
        session.threshold_state=current
        return current~=previous
    end

    local function extend_paths(paths,ctx,extend)
        local added
        local function add(...)
            local path={...}
            if #path~=select('#',...) or #path==0 then return end
            if not ctx.has_set(path) then return end
            local key=table.concat(path,'\0')
            for _,entry in ipairs(paths or {}) do if table.concat(entry,'\0')==key then return end end
            if not added then
                paths={unpack(paths or {})}
                added=true
            end
            paths[#paths+1]=path
        end
        extend(add)
        return paths
    end

    local function action_paths(phase,spell,day,weather,ctx)
        local paths,mode=job.action_paths(phase,spell,day,weather,ctx)
        local required_path=tier2.required_path(phase,spell,ctx)
        if required_path then
            paths={unpack(paths or {})}
            local found=false
            for _,path in ipairs(paths) do
                if table.concat(path,'\\0')==table.concat(required_path,'\\0') then found=true; break end
            end
            if not found then paths[#paths+1]=required_path end
        end
        if phase=='midcast' and spell then
            local burst=tier2.burst(ctx.settings,paths,spell,ctx)
            if burst and ctx.has_set(burst) then
                paths={unpack(paths)}
                paths[#paths+1]=burst
            end
        end
        if spell then
            paths=extend_paths(paths,ctx,function(add)
                if phase=='precast' and (spell.action_type=='Ability' or spell.prefix=='/jobability')
                    and spell.english then add('precast','JA',spell.english) end
                if job.action_overlays then job.action_overlays(phase,spell,ctx,add) end
            end)
        end
        return paths,mode
    end

    function routing.status_paths(status,ctx)
        local paths=job.status_paths(status,ctx)
        if not (paths and job.status_overlays and ctx) then return paths end
        local phase=(status==1 or status=='Engaged') and 'engaged' or 'idle'
        return extend_paths(paths,ctx,function(add) job.status_overlays(phase,ctx,add) end)
    end

    local function restore(candidate,identity,status)
        status=status or identity.status
        local _,_,ctx=action_context(candidate,identity)
        ctx.pet_hold=pet_hold(session)
        routing.apply(candidate,routing.status_paths(status,ctx),{restore=true,status=status,tier=ctx})
    end

    request_status_restore=function(session)
        if session.status_restore_pending or session.in_action or session.in_pet_action
            or (env.midaction and env.midaction()) or (env.pet_midaction and env.pet_midaction()) then return end
        session.status_restore_pending=true
        -- GearSwap flushes equip requests inside its native callbacks, including self_command.
        windower.send_command('gs c ps route-status')
    end

    host.owned_events={}
    for event,callback in pairs(job.events or {}) do
        host.owned_events[event]=function(candidate,identity,...)
            local _,_,ctx=action_context(candidate,identity)
            if callback(ctx,...) and (identity.status==1 or identity.status=='Engaged') then
                request_status_restore(session)
            end
        end
    end

    if binding.job=='BLU' then
        host.owned_events['incoming text']=function(candidate,_,original)
            -- Windower's addon logger adds two-byte color codes around its caption and text.
            local line=original:gsub('[\30\31\127].',''):lower()
            local name=line:match('^azuresets: (.+) has been equipped%.$')
                or line:match('^azuresets: (.+) was already equipped%.$')
            if not name then return end
            local macros=candidate.settings.features.blu.spellset_macros
            for key,entry in pairs(macros or {}) do
                if key:lower()==name then
                    tier.request_macro(entry)
                    return
                end
            end
        end
    end

    local tier_events={
        ['outgoing chunk']=function(candidate,_,id,data,_,injected,blocked)
            if candidate.settings.features.kiting.movement_detect and not injected and not blocked then
                return tier.movement(candidate,id,data,busy(session))
            end
        end,
        ['incoming chunk']=function(candidate,_,id,data,_,injected,blocked)
            if not injected and not blocked then tier.party_buffs(candidate,id,data) end
        end,
        ['action']=function(candidate,ctx,action)
            local completed=tier2.action(candidate,action)
            if completed and session.action_spell==tier2.finished_roll then finish_action(session) end
            local changed=tier.action(candidate,ctx,action,busy(session))
            return completed or changed
        end,
        ['action message']=function(_,_,actor,target,_,_,message,param)
            local completed=tier2.action_message(actor,target,param,message)
            if completed and session.action_spell==tier2.finished_roll then finish_action(session) end
            local changed=tier.action_message(actor,target,message)
            return completed or changed
        end,
        ['zone change']=function(_,ctx)
            local changed=tier.zone()
            local cancelled=tier2.cancel_teleport()
            tier2.reset()
            if job.reset then job.reset() end
            session.pet_hold=nil
            if not cancelled then routing.clear_temporary() end
            return cancelled or changed or ctx.has_set({'idle','Town'})
        end,
        ['target change']=function(candidate,ctx)
            return (ctx.modes.TH=='Tag' or ctx.modes.TH=='SATA') and ctx.has_set({'utility','TH'})
                and candidate.settings.features.th.enabled
        end,
    }
    for event,handler in pairs(tier_events) do
        local existing=host.owned_events[event]
        host.owned_events[event]=function(candidate,identity,...)
            if existing then existing(candidate,identity,...) end
            if event=='action' and not tier2.observes(candidate) and not tier.consumes_action(candidate,routing.modes) then return end
            local ctx
            if event~='outgoing chunk' and event~='incoming chunk' and event~='action message' then
                local _,_,action_state=action_context(candidate,identity)
                ctx=action_state
            end
            if handler(candidate,ctx,...) then
                local engaged=identity.status==1 or identity.status=='Engaged'
                if (event~='target change' or engaged)
                    and (event~='outgoing chunk' or not engaged or candidate.settings.features.kiting.engaged) then
                    request_status_restore(session)
                end
            end
        end
    end

    env.get_sets=session.start
    env.file_unload=session.stop
    env.precast=function(spell)
        session.use(function(candidate,identity)
            if tier2.roll then
                tier2.end_roll()
                finish_action(session)
                restore(candidate,identity)
            end
            if tier2.guard(candidate,spell) or tier.transport(candidate,spell) then
                finish_action(session)
                reactions.manual_command()
                if not session.in_pet_action then restore(candidate,identity) end
                return
            end
            local day,weather,ctx=action_context(candidate,identity,spell)
            if job.precast_intercept and job.precast_intercept(spell,ctx,env,notify,inform) then
                finish_action(session)
                reactions.manual_command()
                if not session.in_pet_action then restore(candidate,identity) end
                return
            end
            if job.pet_action and job.pet_action(spell) then session.pet_hold=nil end
            reactions.precast(spell)
            if binding.job=='NIN' then tier2.warn_shihei(candidate,spell) end
            if job.warn_unbridled then job.warn_unbridled(spell,ctx,notify) end
            local paths,mode=action_paths('precast',spell,day,weather,ctx)
            local instant_gear
            if spell and spell.action_type=='Magic' then
                local buffs=ctx.buffs
                local instant=binding.job=='RDM' and candidate.settings.features.rdm.instant_precise_gear
                    and (buffs[48] or buffs.chainspell or buffs[230] or buffs.spontaneity)
                    or binding.job=='BRD' and spell.type=='BardSong'
                    and candidate.settings.features.brd.nightingale_instant and (buffs[347] or buffs.nightingale)
                if instant then
                    local instant_paths,instant_mode=action_paths('midcast',spell,day,weather,ctx)
                    if instant_paths and #instant_paths>0 then
                        paths,mode,instant_gear=instant_paths,instant_mode,true
                    end
                end
            end
            local gear_phase='precast'
            if instant_gear then gear_phase='midcast' end
            track_action(session,paths,mode,spell,gear_phase)
            local followup
            if routing.is_ranged(spell) then
                local mid_paths,mid_mode=action_paths('midcast',spell,day,weather,ctx)
                followup=routing.apply(candidate,mid_paths,{status=identity.status,mode=mid_mode,inspect=true,
                    spell=spell,phase='midcast',tier=ctx})
            end
            local ok=routing.apply(candidate,paths,{status=identity.status,mode=mode,spell=spell,
                precast=true,followup=followup,phase=gear_phase,tier=ctx})
            if ok then
                if routing.buff_cancel(candidate,'precast',spell)=='cancelled' then
                    finish_action(session)
                    restore(candidate,identity)
                end
            else
                finish_action(session)
                restore(candidate,identity)
            end
        end)
    end
    env.filtered_action=function(spell)
        -- Stock GearSwap can reject these spells on a native slot disable before precast.
        session.use(function(candidate,identity)
            if binding.job=='NIN' then tier2.warn_shihei(candidate,spell) end
            if job.warn_unbridled then
                local _,_,ctx=action_context(candidate,identity,spell)
                job.warn_unbridled(spell,ctx,notify)
            end
            if job.filtered_intercept then
                local _,_,ctx=action_context(candidate,identity,spell)
                if job.filtered_intercept(spell,ctx,env,notify,inform) then return end
            end
            if routing.required_slot_disabled(candidate,spell) then
                env.cancel_spell()
                notify(spell.english..' cancelled: a required equipment slot is disabled.')
            end
        end)
    end
    env.midcast=function(spell)
        session.use(function(candidate,identity)
            local day,weather,ctx=action_context(candidate,identity,spell)
            if job.on_midcast then job.on_midcast(spell,ctx) end
            local paths,mode=action_paths('midcast',spell,day,weather,ctx)
            track_action(session,paths,mode,spell,'midcast')
            routing.buff_cancel(candidate,'midcast',spell)
            routing.apply(candidate,paths,{status=identity.status,mode=mode,spell=spell,phase='midcast',tier=ctx})
        end)
    end
    env.aftercast=function(spell)
        session.use(function(candidate,identity)
            finish_action(session)
            reactions.aftercast(spell)
            if job.aftercast then
                local _,_,ctx=action_context(candidate,identity,spell)
                job.aftercast(spell,ctx,env,notify,routing,inform)
            end
            if tier2.enchant and spell and spell.english==tier2.enchant.name
                and (spell.type=='Item' or spell.action_type=='Item' or spell.prefix=='/item') then
                tier2.finish_enchant()
            end
            if tier2.matches_roll(spell) then
                if not spell.interrupted then return end
                tier2.end_roll()
            end
            if session.in_pet_action then
                if session.pet_paths then
                    local _,_,ctx=action_context(candidate,identity,session.pet_spell)
                    routing.apply(candidate,session.pet_paths,{status=identity.status,mode=session.pet_mode,
                        spell=session.pet_spell,phase='pet_midcast',tier=ctx})
                end
                return
            end
            if job.pet_action and job.pet_action(spell) and not (spell and spell.interrupted) then
                session.in_pet_action=true
                session.pet_deadline=host.now()+pet_timeout(candidate)
                return
            end
            refresh.activate(session,identity,true)
            restore(session.candidate,identity)
        end)
    end
    env.pet_midcast=function(spell)
        session.use(function(candidate,identity)
            local day,weather,ctx=action_context(candidate,identity,spell)
            local paths,mode=action_paths('pet_midcast',spell,day,weather,ctx)
            session.pet_hold=nil
            session.in_pet_action,session.pet_paths,session.pet_mode,session.pet_spell=true,paths,mode,spell
            session.pet_actor=current_pet_key()
            session.pet_deadline=host.now()+pet_timeout(candidate)
            session.pet_retry_at=binding.job=='SMN' and candidate.settings.features.smn
                and candidate.settings.features.smn.lag_retry and (host.now()+0.5) or nil
            local context={status=identity.status,mode=mode,spell=spell,phase='pet_midcast',tier=ctx,
                capture_pet=pet_hold_mode()~=nil}
            routing.apply(candidate,paths,context)
            session.pet_gear=context.pet_gear
        end)
    end
    env.pet_aftercast=function(spell)
        session.use(function(candidate,identity)
            local current=session.pet_spell
            if current and spell and (current.english~=spell.english or current.id~=spell.id) then return end
            local mode=pet_hold_mode()
            if mode and current and spell and not spell.interrupted and session.pet_actor
                and session.pet_actor==current_pet_key() and session.pet_gear then
                session.pet_hold={pet=session.pet_actor,mode=mode,gear=session.pet_gear.gear,
                    paths=session.pet_gear.paths}
            end
            finish_pet_action(session)
            if not session.in_action then
                refresh.activate(session,identity,true)
                restore(session.candidate,identity)
            end
        end)
    end
    env.pet_change=function(pet,gain)
        session.use(function(candidate,identity)
            session.pet_hold=nil
            finish_pet_action(session)
            if gain~=false and binding.job=='SMN' then
                local name=(pet and pet.isvalid~=false and pet.name) or (env.pet and env.pet.isvalid and env.pet.name)
                local macros=candidate.settings.features.smn and candidate.settings.features.smn.avatar_macros
                if type(name)=='string' and type(macros)=='table' then
                    local entry=macros[name]
                    if not entry then
                        local lower=name:lower()
                        for k,v in pairs(macros) do
                            if type(k)=='string' and k:lower()==lower then entry=v; break end
                        end
                    end
                    if entry then tier.request_macro(entry) end
                end
            elseif gain==false and binding.job=='SMN' then
                local macros=candidate.settings.features.smn and candidate.settings.features.smn.avatar_macros
                local hub=candidate.settings.macros
                if type(macros)=='table' and next(macros)~=nil and hub and hub.book and hub.set then
                    tier.request_macro(hub)
                end
            end
            if controls.pet_change(session,identity,pet,gain) then
                refresh.publish(session)
                overlay.tick(identity)
            end
            if not session.in_action then restore(candidate,identity) end
        end)
    end
    local function state_changed(status)
        session.use(function(candidate,identity)
            if not busy(session) then restore(candidate,identity,status) end
        end)
    end
    env.status_change=function(status)
        if dead(status) then tier2.cancel_teleport() end
        state_changed(status)
    end
    env.pet_status_change=function() state_changed() end
    local crisis_buff={terror=true,petrification=true,sleep=true,stun=true}
    local buff_names={[2]='sleep',[3]='poison',[4]='paralysis',[5]='blindness',[6]='silence',
        [7]='petrification',[10]='stun',[15]='doom',[19]='sleep',[28]='terror'}
    env.buff_change=function(buff,gain,details)
        local name=(details and buff_names[details.id]) or (type(buff)=='string' and buff:lower()) or ''
        session.use(function(candidate,identity)
            panel.change(candidate,identity)
            reactions.buff_change(name,gain)
            local id=details and details.id or buff
            if not gain then
                if binding.job=='SMN' and (id==504 or name=='astral conduit')
                    or binding.job=='BST' and (id==498 or name=='unleash') then
                    session.pet_hold,session.pet_gear=nil,nil
                elseif binding.job=='NIN' and (id==471 or name=='migawari')
                    and candidate.settings.features.nin.migawari_notice then
                    notify('Migawari wore off.')
                end
            end
            if gain and crisis_buff[name] and session.in_action and env.midaction and not env.midaction() then
                finish_action(session)
                refresh.cancelled(session)
            end
            if not session.in_action and not session.in_pet_action then restore(candidate,identity)
            elseif name=='doom' or crisis_buff[name] then
                if session.in_pet_action then
                    local _,_,ctx=action_context(candidate,identity,session.pet_spell)
                    routing.apply(candidate,session.pet_paths,{status=identity.status,mode=session.pet_mode,
                        spell=session.pet_spell,phase='pet_midcast',tier=ctx})
                else
                    local _,_,ctx=action_context(candidate,identity,session.action_spell)
                    routing.apply(candidate,session.action_paths,{status=identity.status,mode=session.action_mode,
                        spell=session.action_spell,phase=session.action_phase,tier=ctx})
                end
            end
        end)
    end
    env.sub_job_change=function()
        session.use(function(candidate,identity)
            tier.subjob(identity.sub,candidate)
            routing.select_subjob(identity.sub)
            panel.change(candidate,identity)
            controls.refresh(session,identity)
            refresh.tick(session,identity)
            refresh.publish(session)
            if not session.in_action and not session.in_pet_action then restore(candidate,identity) end
        end)
    end
    env.self_command=function(command)
        if type(command)~='string' then return end
        local prefix,args=command:match('^%s*(%S+)%s*(.-)%s*$')
        if prefix and prefix:lower()=='nova' then
            local verb,arguments=args:lower():match('^(%S+)%s*(.*)$')
            if verb=='overlay' or verb=='size' then
                session.use(function(_,identity) overlay.command(verb,arguments,identity) end)
                return
            end
        end
        if prefix and (prefix:lower()=='gearinfo' or prefix:lower()=='hasteinfo') then
            session.use(function(candidate,identity)
                if tier2.receive_dw(candidate,identity,prefix:lower(),args) and not busy(session) then
                    restore(candidate,identity)
                end
            end)
            return
        end
        if not prefix or prefix:lower()~='ps' then
            reactions.manual_command()
            return
        end
        local verb,arguments=args:match('^(%S+)%s*(.*)$')
        verb=verb and verb:lower()
        -- A session that isn't ready still answers status, so a stopped profile never looks silent.
        if verb=='status' and session.state~='ready' then
            if session.state=='failed' then
                notify('Not running: '..tostring(session.reason)..'. Fix it, then //gs reload.')
            elseif session.state=='preparing' then
                inform('Starting: waiting for a consistent profile read.')
            elseif session.state=='waiting' then
                inform('Starting: waiting for character, server and job (up to 10 seconds).')
            else
                notify('Not running: stopped after a job change, logout or unload. //gs reload to start.')
            end
            return
        end
        session.use(function(candidate,identity)
            if verb=='status' then
                local paths={}
                for i,path in ipairs(candidate.last_paths) do paths[i]=table.concat(path,'.') end
                local extra=job.status_summary and job.status_summary()
                inform('Ready. Last applied paths were '..(#paths>0 and table.concat(paths,' -> ') or 'none')
                    ..(extra and (' | '..extra) or '')..'.')
            elseif verb=='help' then
                inform(job.options and job.options.help
                    or 'Use gs c ps status, panel, mode, cycle, weapon, lock, or toggle reactions.')
            elseif verb=='panel' then
                panel.command(arguments:lower())
            elseif verb=='route-status' then
                if session.status_restore_pending then
                    session.status_restore_pending=false
                    if not busy(session) then restore(candidate,identity) end
                end
            elseif verb=='route-pet-retry' then
                if session.in_pet_action and session.pet_paths and session.pet_spell then
                    local _,_,ctx=action_context(candidate,identity,session.pet_spell)
                    routing.apply(candidate,session.pet_paths,{status=identity.status,mode=session.pet_mode,
                        spell=session.pet_spell,phase='pet_midcast',tier=ctx})
                end
            elseif verb=='apply' or verb=='apply-ready' then
                local activated
                if verb=='apply' then activated=refresh.request(session,identity,arguments)
                else activated=refresh.ready_command(session,identity,arguments) end
                if activated then restore(session.candidate,identity) end
            elseif verb=='hotkey' then
                reactions.manual_command()
                hotkeys.press(session,identity,arguments)
            elseif verb=='overlay' and arguments=='' then
                overlay.toggle(identity)
            elseif verb=='ring' then
                reactions.manual_command()
                local ring=tier2.enchant
                if tier2.cancel_warp(arguments) then
                    -- A second Ctrl+W inside the Warp spell's wait: cancelled (said in tier2).
                elseif ring and ring.teleport and (ring.name==arguments or ring.requested==arguments) then
                    tier2.cancel_teleport()
                    inform(ring.name..' cancelled.')
                    if not busy(session) then restore(candidate,identity) end
                elseif not reader.teleport_ring(arguments) then
                    notify('Use gs c ps ring with Warp Ring or a Dim. Ring for Holla, Dem or Mea.')
                elseif dead(identity.status) or busy(session) then
                    inform('Cannot use '..arguments..' right now.')
                else
                    -- I33: the Warp spell first on BLM main or sub; Warp II on a targeted party member.
                    local plan,detail,message,member=tier2.warp_spell(arguments)
                    if plan=='cast' then
                        local warp=candidate.settings.features.warp_spells
                        tier2.start_warp(arguments,detail,message,member,warp and warp.delay)
                    elseif plan=='stop' then
                        inform(detail)
                    else
                        local _,_,ctx=action_context(candidate,identity)
                        local ok,reason=routing.enchant(candidate,arguments,ctx,true,detail)
                        if not ok then inform(reason) end
                    end
                end
            elseif verb=='unpack' then
                reactions.manual_command()
                if not candidate.settings.features.unpack.enabled then
                    notify('Unpacking pouches, quivers, and toolbags is turned off in your settings.')
                elseif arguments=='' then
                    notify('Use gs c ps unpack <item>.')
                elseif dead(identity.status) or busy(session) then
                    notify('Cannot unpack '..arguments..' right now.')
                else
                    local item=arguments:gsub('"','')
                    windower.send_command(('input /item "%s" <me>'):format(item))
                end
            elseif verb=='siphon' then
                reactions.manual_command()
                local ok,reason=routing.supports_command(candidate,'ps.siphon',{},binding.job,identity.sub)
                if not ok then
                    notify(reason)
                elseif dead(identity.status) or busy(session) then
                    notify('Cannot use Elemental Siphon right now.')
                else
                    local day,weather=action_context(candidate,identity)
                    local spirits={[0]='Fire Spirit',[1]='Ice Spirit',[2]='Air Spirit',[3]='Earth Spirit',
                        [4]='Thunder Spirit',[5]='Water Spirit',[6]='Light Spirit',[7]='Dark Spirit'}
                    local spirit=(weather and spirits[weather]) or (day and spirits[day]) or 'Light Spirit'
                    local pet=env.pet
                    if pet and pet.isvalid and pet.name==spirit then
                        windower.send_command('input /ja "Elemental Siphon" <me>; wait 1; input /pet "Release" <me>')
                    elseif pet and pet.isvalid then
                        windower.send_command(('input /pet "Release" <me>; wait 1; input /ma "%s" <me>; wait 4; input /ja "Elemental Siphon" <me>; wait 1; input /pet "Release" <me>'):format(spirit))
                    else
                        windower.send_command(('input /ma "%s" <me>; wait 4; input /ja "Elemental Siphon" <me>; wait 1; input /pet "Release" <me>'):format(spirit))
                    end
                end
            elseif verb=='maneuver' then
                reactions.manual_command()
                local ok,reason=routing.supports_command(candidate,'ps.maneuver',{},binding.job,identity.sub)
                if not ok then
                    notify(reason)
                elseif dead(identity.status) or busy(session) then
                    notify('Cannot refresh a maneuver right now.')
                elseif job.maneuver_refresh then
                    job.maneuver_refresh(env,notify,inform)
                end
            elseif verb=='enchant' then
                if arguments:lower()=='cancel' then
                    tier2.finish_enchant()
                    if not busy(session) then restore(candidate,identity) end
                elseif busy(session) then
                    notify('Wait until the current action finishes before enchanting.')
                else
                    local _,_,ctx=action_context(candidate,identity)
                    local ok,reason=routing.enchant(candidate,arguments,ctx)
                    if not ok then notify(reason) end
                end
            elseif verb=='step' or verb=='qd' or verb=='ready' or verb=='pact' or verb=='ninjutsu' then
                reactions.manual_command()
                if busy(session) then notify('Wait until the current action finishes.')
                else
                    local next_action,reason
                    if verb=='ninjutsu' then next_action,reason=tier2.select_ninjutsu(arguments,identity,routing.modes)
                    else next_action,reason=tier2.select_action(verb,arguments,identity,routing.modes) end
                    if next_action then windower.send_command(next_action) else notify(reason) end
                end
            elseif verb=='toggle' and arguments:lower()=='reactions' then
                inform('Item reactions '..wording.pop(reactions.toggle() and 'on' or 'off')..'.')
            elseif verb=='toggle' and arguments:lower()=='cp' then
                local ok,reason=routing.supports_command(candidate,'ps.toggle',{'cp'})
                if ok then
                    routing.modes.CP=routing.modes.CP=='On' and 'Off' or 'On'
                    panel.change(candidate,identity)
                    inform('CP mode '..wording.pop(routing.modes.CP:lower())..'.')
                    if not busy(session) then restore(candidate,identity) end
                else notify(reason) end
            elseif verb=='toggle' and arguments:lower()=='kiting' then
                local ok,reason=routing.supports_command(candidate,'ps.toggle',{'kiting'})
                if ok then
                    tier.kiting=not tier.kiting
                    panel.change(candidate,identity)
                    inform('Kiting '..wording.pop(tier.kiting and 'on' or 'off')..'.')
                    if not busy(session) then restore(candidate,identity) end
                else notify(reason) end
            elseif verb=='controls' or (verb=='toggle' and arguments:lower()=='controls') then
                local mode=verb=='controls' and arguments:lower() or nil
                if mode~='' and mode~=nil and mode~='on' and mode~='off' and mode~='toggle' then
                    inform('Use gs c ps controls <on|off|toggle>.')
                else
                    controls.toggle(session,identity,mode~='toggle' and mode or nil)
                    refresh.publish(session)
                    overlay.tick(identity)
                end
            elseif verb=='page' then
                if controls.set_page(arguments) then refresh.publish(session) end
            elseif verb=='key' then
                reactions.manual_command()
                controls.press(session,identity,arguments)
            elseif verb=='act' then
                reactions.manual_command()
                controls.receive_act(session,identity,arguments)
            elseif verb=='mode' or verb=='cycle' or verb=='weapon' or verb=='lock'
                or (verb=='toggle' and (arguments:lower()=='weapon' or arguments:lower()=='defense')) then
                reactions.manual_command()
                local _,_,ctx=action_context(candidate,identity)
                ctx.pet_hold=pet_hold(session)
                local is_weapon=verb=='weapon' or verb=='cycle' and arguments:lower()=='weapon'
                local valid_weapon=is_weapon and routing.supports_command(candidate,'ps.'..verb,{arguments},binding.job,identity.sub)
                if valid_weapon and tier2.roll then
                    if tier2.end_roll() and session.action_spell==tier2.finished_roll then finish_action(session) end
                end
                local before=mode_snapshot()
                local ok,reason=routing.command(candidate,verb=='toggle' and 'lock' or verb,
                    arguments,identity.status,session.in_action or session.in_pet_action,session.action_spell,ctx)
                pet_hold(session)
                if not ok then notify(reason) else
                    announce_modes(before,candidate)
                    panel.change(candidate,identity)
                end
            elseif verb=='rune' and identity.sub=='RUN' and binding.job~='RUN' then
                reactions.manual_command()
                -- Reuse only the rune handler. The main job still owns all gear routes and observers.
                if not subjob_rune_command then subjob_rune_command=maintained('jobs/RUN.lua').command end
                subjob_rune_command(verb,arguments,env,notify,identity,inform)
            elseif job.command and job.command(verb,arguments,env,notify,identity,inform) then
                reactions.manual_command()
            else
                reactions.manual_command()
                notify('Unsupported command. Use gs c ps help.')
            end
        end)
    end
    return session
end

return M
