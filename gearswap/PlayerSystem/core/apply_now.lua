local M={}

local function clock_sample(clock)
    local ok,value=pcall(clock)
    if ok and type(value)=='number' and value>=0 and value<math.huge then return value end
end

function M.new(env,binding,host,routing,publish,controls)
    local runtime={}
    local request,prepared,started,last_clock,next_attempt,read_problem,expires
    local nonce,sequence,next_heartbeat,identity
    local publish_warning
    local function write(session,closing)
        if not nonce or not identity then return end
        sequence=sequence+1
        local now=host.now()
        local acknowledgment=request and {request_no=request.request_no,revision=request.revision,
            state=request.state,reason=request.reason}
        local controls_state=not closing and controls and controls.live_state and controls.live_state() or nil
        local ok,problem=pcall(publish,{schema=1,kind='live_state',session_nonce=nonce,profile_id=binding.profile_id,
            character=binding.character,server=binding.server,main=binding.job,sub=identity.sub,
            active_revision=session.candidate and session.candidate.revision,request=acknowledgment,
            controls=controls_state,
            seq=sequence,heartbeat_at=closing and 0 or now,updated_at=now},closing)
        if not ok and not publish_warning then
            publish_warning=true
            host.notify('Could not publish Apply Now live state: '..tostring(problem))
        end
        next_heartbeat=now+2
    end
    function runtime.publish(session)
        write(session)
    end
    local function reject(session,reason)
        request.state,request.reason='rejected',reason
        prepared=nil
        write(session)
    end

    function runtime.ready(session,current)
        identity=current
        nonce=string.format('%x-%s-%s',math.floor(host.now()),
            tostring({}):match('0x(%x+)') or '0', tostring(clock_sample(host.prepare_clock()) or 0):gsub('[^%w]',''))
        sequence,request,prepared=0,nil,nil
        publish_warning=nil
        write(session)
    end

    function runtime.stop(session)
        if nonce then
            if request and request.state=='pending' then
                request.state,request.reason='rejected','session ended'
            end
            write(session,true)
        end
        nonce,request,prepared,identity=nil,nil,nil,nil
    end

    local function try_prepare(session)
        local now=clock_sample(host.prepare_clock)
        if read_problem then
            if not now or not last_clock or now<last_clock then
                reject(session,read_problem..' (preparation clock unavailable or went backwards)')
                return
            end
            if now-started>=2 then reject(session,read_problem..' (profile read deadline expired)'); return end
            last_clock=now
            if now<next_attempt then return end
        end
        local ok,candidate,problem=pcall(host.prepare_refresh,request.revision)
        if not ok then reject(session,tostring(candidate)); return end
        if problem then read_problem=problem end
        if read_problem then
            local after=clock_sample(host.prepare_clock)
            if not after or not last_clock or after<last_clock then
                reject(session,read_problem..' (preparation clock unavailable or went backwards)')
                return
            end
            if after-started>=2 then reject(session,read_problem..' (profile read deadline expired)'); return end
            last_clock,next_attempt=after,after+0.05
        end
        if candidate then
            local safe,why=routing.refresh_safe(candidate)
            if not safe then reject(session,why); return end
            prepared=candidate
        end
    end

    function runtime.activate(session,current,aftercast)
        if not request or request.state~='pending' then return false end
        identity=current
        if current.sub_id~=request.expected_sub_id then reject(session,'job changed'); return false end
        if host.now()>=expires then reject(session,'no safe moment'); return false end
        if not prepared or session.in_pet_action or (not aftercast and
            (session.in_action or not env.midaction or env.midaction())) then
            return false
        end
        local safe,why=routing.refresh_safe(prepared)
        if not safe then reject(session,why); return false end
        session.candidate=prepared
        if routing.configure_modes then routing.configure_modes(prepared) end
        prepared=nil
        request.state='active'
        if controls and controls.refresh then controls.refresh(session,current) end
        if host.profile_applied then host.profile_applied(session.candidate,current) end
        write(session)
        return true
    end

    function runtime.request(session,current,args)
        local token,number,sub,revision=args:match('^([%w_-]+)%s+(%d+)%s+(%d+)%s+(ps%-rev%-1:[0-9a-f]+)$')
        if token~=nonce or not revision or #revision~=73 then return false end
        number,sub=tonumber(number),tonumber(sub)
        if number<1 or number>9007199254740991 or sub~=current.sub_id then return false end
        if request and number<=request.request_no then
            if number==request.request_no and revision==request.revision and sub==request.expected_sub_id then
                write(session)
            end
            return false
        end
        if request and request.state=='pending' then reject(session,'newer save exists') end
        identity=current
        request={request_no=number,expected_sub_id=sub,revision=revision,state='pending'}
        prepared,read_problem=nil,nil
        started=clock_sample(host.prepare_clock)
        last_clock,next_attempt=started,started
        expires=host.now()+12
        try_prepare(session)
        if runtime.activate(session,current) then return true end
        if request.state=='pending' then write(session) end
        return false
    end

    function runtime.tick(session,current)
        local sub_changed=identity and identity.sub_id~=current.sub_id
        identity=current
        if request and request.state=='pending' then
            if sub_changed or current.sub_id~=request.expected_sub_id then reject(session,'job changed')
            elseif host.now()>=expires then reject(session,'no safe moment')
            elseif not prepared then
                try_prepare(session)
                if prepared and not session.in_action and not session.in_pet_action and env.midaction and not env.midaction() then
                    env.windower.send_command('gs c ps apply-ready '..nonce..' '..request.request_no)
                end
            end
        end
        if sub_changed and controls and controls.refresh then controls.refresh(session,current) end
        if sub_changed or host.now()>=next_heartbeat then write(session) end
    end

    function runtime.ready_command(session,current,args)
        if request and args==nonce..' '..request.request_no then return runtime.activate(session,current) end
        return false
    end

    function runtime.cancelled(session)
        if request and request.state=='pending' then reject(session,'no safe moment') end
    end

    return runtime
end

return M
