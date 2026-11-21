-- One generation owns readiness, the candidate and its observers.
local M={}

function M.new(host,binding,job_id)
    local session={state='idle',generation=0}
    local disposers={}
    local function release(state)
        session.generation=session.generation+1
        session.state=state
        session.candidate=nil
        local pending=disposers
        disposers={}
        for i=#pending,1,-1 do
            local ok,err=pcall(pending[i])
            if not ok then pcall(host.notify,'Could not remove observer. '..tostring(err)) end
        end
    end

    function session.stop()
        if session.state~='stopped' and session.state~='failed' then release('stopped') end
    end

    local function fail(err)
        release('failed')
        session.reason=tostring(err)
        pcall(host.notify,session.reason..'. Correct the configuration and reload.')
    end

    -- While starting, a different main job is pending, not wrong: on a job change GearSwap loads this file
    -- while the game still reports the previous job for a moment (Slice 1 live check, 2026-11-21).
    local function identity(starting)
        local current=host.identity()
        if current.name and current.name~=binding.character then return nil,'character mismatch' end
        if current.server and current.server~=binding.server then return nil,'server mismatch' end
        if current.job_id and current.job_id~=job_id then
            if starting then return nil,nil,'main job mismatch' end
            return nil,'main job mismatch'
        end
        if current.name and current.server and current.job_id then return current end
    end

    function session.use(callback,...)
        if session.state~='ready' then return end
        local generation=session.generation
        local candidate=session.candidate
        local ok,err=pcall(function(...)
            local current,reason=identity()
            if session.generation~=generation then return end
            if not current then error(reason or 'live identity unavailable',0) end
            callback(candidate,current,...)
        end,...)
        if not ok and session.generation==generation then fail(err) end
    end

    function session.start()
        if session.state=='waiting' or session.state=='preparing' or session.state=='ready' then return end
        session.generation=session.generation+1
        local generation=session.generation
        session.state='waiting'
        local function active() return session.generation==generation end
        local function observe(event,callback)
            local dispose=host.observe(event,function(...) if active() then callback(...) end end)
            if not active() then dispose(); return end
            local function once()
                if not dispose then return end
                local cancel=dispose
                dispose=nil
                cancel()
            end
            disposers[#disposers+1]=once
            return once
        end

        local started,next_check,retire_readiness,pending
        local function tick()
            if session.state~='waiting' then return end
            local ok,err=pcall(function()
                local now=host.now()
                if now<next_check then return end
                next_check=math.min(now+0.5,started+10)
                if now-started>10 then error(pending or 'identity unavailable after 10 seconds',0) end
                local matched,reason
                matched,reason,pending=identity(true)
                if not active() then return end
                if reason then error(reason,0) end
                if not matched then
                    if now-started>=10 then error(pending or 'identity unavailable after 10 seconds',0) end
                    return
                end
                session.state='preparing'
                if retire_readiness then retire_readiness() end
                if not active() then return end
                local candidate=host.prepare()
                if not active() then return end
                matched,reason=identity()
                if not active() then return end
                if not matched then error(reason or 'live identity unavailable during setup',0) end
                session.candidate=candidate
                session.state='ready'
            end)
            if not ok and active() then fail(err) end
        end

        local ok,err=pcall(function()
            started=host.now()
            next_check=started
            observe('logout',session.stop)
            if not active() then return end
            observe('job change',function(main_job_id)
                -- Windower can also report a subjob change with the same main job.
                if main_job_id~=job_id then session.stop() end
            end)
            if not active() then return end
            tick()
            if active() and session.state=='waiting' then
                retire_readiness=observe('prerender',tick)
                if session.state=='ready' and retire_readiness then retire_readiness() end
                if active() and session.state=='waiting' then host.notify('waiting for identity (up to 10 seconds)') end
            end
        end)
        if not ok and active() then fail(err) end
    end
    return session
end

return M
