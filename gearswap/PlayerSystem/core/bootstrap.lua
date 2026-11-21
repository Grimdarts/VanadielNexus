-- Generated entries load this trusted file by absolute path and call install.
local M={}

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
    assert(binding.job=='RDM','unsupported PlayerSystem job')
    binding=reader.copy(binding)
    local job=maintained('jobs/RDM.lua')
    local lifecycle=maintained('core/lifecycle.lua')
    local windows=maintained('core/windows_profile_files.lua')
    local eligibility=maintained('core/eligibility.lua')
    local windower=env.windower
    local res=env.gearswap.res
    local function notify(message)
        windower.add_to_chat(123,'[PlayerSystem '..binding.profile_id..'/'..binding.job..'] '..message)
    end
    local function read_identity()
        local player=windower.ffxi.get_player()
        local info=windower.ffxi.get_info() or {}
        return {name=player and player.name,job_id=player and player.main_job_id,server=info.server,
            status=player and player.status,info=info}
    end
    local now=services and services.now or windows.clock()
    local host={now=now,notify=notify,identity=read_identity}

    function host.observe(event,callback)
        local id=windower.raw_register_event(event,callback)
        assert(id~=nil,'could not register '..event)
        return function() windower.unregister_event(id) end
    end

    function host.prepare()
        local read=services and services.read_profile or windows.new(data_root..'/PlayerProfiles')
        local sources={}
        for _,name in ipairs({'Profile.lua','Equipment.lua','Settings.lua','Hotkeys.lua','Sets/RDM.lua'}) do
            sources[name]=read(binding.profile_id,name,2097152)
        end
        reader.profile_document(sources,binding)
        local options=reader.copy(job.options)
        assert(env.empty~=nil,'GearSwap empty sentinel unavailable')
        options.empty=env.empty
        options.validate_item=eligibility.validator(res.items,res.bags,env.bit.band,job.id)
        local candidate=reader.prepare_job(sources,binding.job,options)
        candidate.lookup=reader.path_index(candidate.resolved)
        candidate.last_paths={}
        return candidate
    end

    local session=lifecycle.new(host,binding,job.id)

    local function apply(candidate,paths)
        if session.candidate~=candidate then return end
        local gear,applied={},{}
        for _,path in ipairs(paths or {}) do
            local id=candidate.lookup(path)
            if id then
                local definition=candidate.resolved.definitions[id]
                for slot,item in pairs(definition.equipment) do
                    gear[slot]=definition.provenance[slot].empty and env.empty or reader.copy(item)
                end
                applied[#applied+1]=path
            end
        end
        candidate.last_paths=applied
        if next(gear) then env.equip(gear) end
    end

    local function restore(candidate,identity,status)
        apply(candidate,job.status_paths(status or identity.status))
    end

    local function context_elements(info)
        local world=env.world or {}
        local day=res.days and res.days[info.day]
        -- Use storm-adjusted weather when the cache describes the current weather.
        local weather_id=info.weather
        if weather_id and world.real_weather_id==weather_id then weather_id=world.weather_id or weather_id end
        local weather=res.weather and res.weather[weather_id]
        return day and day.element,weather and weather.element
    end

    env.get_sets=session.start
    env.file_unload=session.stop
    env.precast=function(spell)
        session.use(function(candidate)
            candidate.in_action=true
            apply(candidate,job.action_paths('precast',spell))
        end)
    end
    env.midcast=function(spell)
        session.use(function(candidate,identity)
            candidate.in_action=true
            local day,weather=context_elements(identity.info)
            apply(candidate,job.action_paths('midcast',spell,day,weather))
        end)
    end
    env.aftercast=function()
        session.use(function(candidate,identity)
            candidate.in_action=false
            restore(candidate,identity)
        end)
    end
    local function state_changed(status)
        session.use(function(candidate,identity)
            if not candidate.in_action then restore(candidate,identity,status) end
        end)
    end
    env.status_change=state_changed
    env.buff_change=function() state_changed() end
    env.sub_job_change=function() state_changed() end
    env.self_command=function(command)
        if type(command)~='string' then return end
        local prefix,args=command:lower():match('^%s*(%S+)%s*(.-)%s*$')
        if prefix~='ps' then return end
        -- A session that isn't ready still answers status, so a stopped profile never looks silent.
        if args=='status' and session.state~='ready' then
            if session.state=='failed' then
                notify('Not running: '..tostring(session.reason)..'. Fix it, then //gs reload.')
            elseif session.state=='waiting' or session.state=='preparing' then
                notify('Starting: waiting for character, server and job (up to 10 seconds).')
            else
                notify('Not running: stopped after a job change, logout or unload. //gs reload to start.')
            end
            return
        end
        session.use(function(candidate)
            if args=='status' then
                local paths={}
                for i,path in ipairs(candidate.last_paths) do paths[i]=table.concat(path,'.') end
                notify('Ready. Last applied paths were '..(#paths>0 and table.concat(paths,' -> ') or 'none')..'.')
            elseif args=='help' then
                notify('Use gs c ps status or gs c ps help.')
            else
                notify('Unsupported command. Use gs c ps help.')
            end
        end)
    end
    return session
end

return M
