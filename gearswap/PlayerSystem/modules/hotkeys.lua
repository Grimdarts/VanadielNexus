-- Own only the chords bound by the active profile.
local M={}

function M.new(env,controls,normalize,notify,wording,job_code,inform)
    inform=inform or function(message) notify(message,207) end
    local bound,problem_warned={},{}
    local session_warned
    if type(env.gearswap)=='table' then
        env.gearswap._ps_hotkey_warned=env.gearswap._ps_hotkey_warned or {}
        session_warned=env.gearswap._ps_hotkey_warned
    else
        session_warned={}
    end
    local last_candidate,last_sub
    local send=env.windower.send_command
    local hotkeys={}
    local function key_name(chord) return wording and wording.chord(chord) or chord end
    local function what(action) return wording and wording.action(action) or 'this action' end
    local details={
        ['unsupported key chord']='Windower cannot bind that key combination',
        ['duplicate equivalent key chord']='the same key is set twice',
        ['wrong number of action arguments']='the action has too many or too few parts',
        ['unsafe action argument']='the action contains a ; or " character, which is not allowed',
        ['unsupported teleport ring']='that is not a teleport ring the framework can use',
        ['invalid follow character']='that is not a valid character name to follow',
        ['invalid action target']='that target is not one the game accepts',
        ['command takes no arguments']='that action does not take any extra words',
        ['remove marker must be true']='"remove" must be set to true',
    }
    -- "Hotkeys.lua:6:29: hotkeys.shared.^b: unknown or inapplicable command x" -> a sentence a player can act on.
    local function plain_problem(problem)
        local file,line,chord,detail=tostring(problem):match('^([^:]+):(%d+):%d+: hotkeys%.%w+%.(.-): (.*)$')
        if not file then return 'Hotkey skipped: '..tostring(problem) end
        chord=chord:gsub('%.%w+$','')
        local command=detail:match('^unknown or inapplicable command (.+)$')
        local why=command and ('the framework does not know the command "'..command..'", or it does not apply to '
            ..(job_code or 'this job')..". If Vana'diel Nexus is newer, update the framework from the app")
            or details[detail] or detail
        return 'Hotkey '..key_name(chord)..' is skipped ('..file..', line '..line..'): '..why..'.'
    end

    function hotkeys.sync(candidate,identity)
        if last_candidate==candidate and last_sub==identity.sub_id then return end
        local desired={}
        for _,problem in ipairs(candidate.hotkey_problems) do
            if not problem_warned[problem] then notify(plain_problem(problem)); problem_warned[problem]=true end
        end
        for chord,action in pairs(candidate.hotkeys) do
            local ok,reason=controls.supports_hotkey(candidate,action)
            if ok then
                desired[chord]=action
            else
                local problem='Hotkey '..key_name(chord)..' ('..what(action)..') is off on '..(job_code or 'this job')
                    ..': '..tostring(reason)
                if not session_warned[problem] then inform(problem); session_warned[problem]=true end
            end
        end
        for chord in pairs(bound) do
            if not desired[chord] then send('unbind '..chord); bound[chord]=nil end
        end
        for chord,action in pairs(desired) do
            if not bound[chord] then
                send('bind '..chord..' gs c ps hotkey '..chord)
            end
            bound[chord]=action
        end
        last_candidate,last_sub=candidate,identity.sub_id
    end

    function hotkeys.stop()
        for chord in pairs(bound) do send('unbind '..chord) end
        bound,problem_warned={},{}
        last_candidate,last_sub=nil,nil
    end

    function hotkeys.owns_overlay_chord()
        return bound['!f12']~=nil or bound['!%f12']~=nil
    end

    function hotkeys.press(session,identity,chord)
        hotkeys.sync(session.candidate,identity)
        local action=bound[normalize(chord)]
        if not action then notify('Nothing is assigned to '..key_name(chord)..' on this job.'); return end
        -- Also enforce the chat guard if called through a self command.
        if chord:find('%',1,true) and identity.info.chat_open then return end
        local ok,reason=controls.dispatch_hotkey(session,action)
        if not ok then notify(key_name(chord)..' ('..what(action)..'): '..tostring(reason)) end
    end

    return hotkeys
end
return M
