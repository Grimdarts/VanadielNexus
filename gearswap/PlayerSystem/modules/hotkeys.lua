-- Own only the chords bound by the active profile.
local M={}

function M.new(env,controls,normalize,notify)
    local bound,warned={},{}
    local last_candidate,last_sub
    local send=env.windower.send_command
    local hotkeys={}

    function hotkeys.sync(candidate,identity)
        if last_candidate==candidate and last_sub==identity.sub_id then return end
        local desired={}
        for _,problem in ipairs(candidate.hotkey_problems) do
            if not warned[problem] then notify('Hotkey skipped: '..problem); warned[problem]=true end
        end
        for chord,action in pairs(candidate.hotkeys) do
            local ok,reason=controls.supports_hotkey(candidate,action)
            if ok then
                desired[chord]=action
            else
                local problem='Hotkey '..chord..' skipped: '..reason
                if not warned[problem] then notify(problem); warned[problem]=true end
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
        bound,warned={},{}
        last_candidate,last_sub=nil,nil
    end

    function hotkeys.owns_overlay_chord()
        return bound['!f12']~=nil or bound['!%f12']~=nil
    end

    function hotkeys.press(session,identity,chord)
        hotkeys.sync(session.candidate,identity)
        local action=bound[normalize(chord)]
        if not action then notify('Hotkey '..chord..' is not assigned.'); return end
        -- Also enforce the chat guard if called through a self command.
        if chord:find('%',1,true) and identity.info.chat_open then return end
        local ok,reason=controls.dispatch_hotkey(session,action)
        if not ok then notify('Hotkey '..chord..': '..reason) end
    end

    return hotkeys
end
return M
