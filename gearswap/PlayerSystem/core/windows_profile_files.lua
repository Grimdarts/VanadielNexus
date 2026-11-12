-- Read-only profile file service, plain Lua only. Windower 4's GearSwap has no
-- LuaJIT ffi (live check 2026-11-11), so this uses io.open and os.time, which
-- GearSwap provides. Managed sources are returned as bytes for the data reader;
-- they never reach a Lua compiler. Only the five profile files under one profile
-- folder ID can be read, within a byte bound. Plain Lua cannot detect a junction
-- or symbolic link, so a redirected profile folder is read like any other.
local M={}

-- Whole seconds. Readiness waits up to 10 seconds and checks about once a second.
function M.clock()
    return function() return os.time() end
end

local ENOENT=2

function M.new(root)
    assert(type(root)=='string' and root:match('^[A-Za-z]:[/\\]'),'profile root must be an absolute local drive path')
    assert(not root:find('%z'),'NUL in profile path')
    root=root:gsub('\\','/'):gsub('/+$','')
    local allowed={['Profile.lua']=true,['Equipment.lua']=true,['Settings.lua']=true,['Hotkeys.lua']=true,['Sets/RDM.lua']=true}
    return function(profile,name,limit)
        assert(type(profile)=='string' and profile:match('^[A-Za-z0-9_-]+$'),'invalid profile folder ID')
        assert(allowed[name],'unsupported profile filename')
        assert(type(limit)=='number' and limit>=1 and limit<=2097152 and limit==math.floor(limit),'invalid profile read bound')
        local path=root..'/'..profile..'/'..name
        local handle,message,code=io.open(path,'rb')
        if not handle then
            if code==ENOENT then return nil end
            error('profile read: cannot open '..profile..'/'..name..' ('..tostring(message)..')',0)
        end
        local ok,result=pcall(function()
            local size=handle:seek('end')
            if not size then error('profile read: cannot read file size '..name,0) end
            if size>limit then error('profile read: '..profile..'/'..name..' exceeded bytes limit '..limit,0) end
            assert(handle:seek('set'))
            local data=handle:read(limit+1) or ''
            if #data>limit then error('profile read: exceeded bytes limit '..limit,0) end
            return data
        end)
        handle:close()
        if not ok then error(result,0) end
        return result
    end
end
return M
