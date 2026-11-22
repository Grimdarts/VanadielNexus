-- Read-only profile file service, plain Lua only. Windower 4's GearSwap has no
-- LuaJIT ffi (live check 2026-11-11), so this uses GearSwap's plain Lua I/O.
-- Managed sources are returned as bytes for the data reader and never reach
-- a Lua compiler. Only named profile inputs under one profile
-- folder ID can be read, within a byte bound. Plain Lua cannot detect a junction
-- or symbolic link, so a redirected profile folder is read like any other.
local M={}

-- Whole seconds. Readiness waits up to 10 seconds and checks about once a second.
function M.clock()
    return function() return os.time() end
end

local ENOENT,EACCES=2,13

local function io_failure(operation,name,message,code)
    local detail='profile read: cannot '..operation..' '..name..' ('..tostring(message)
        ..', Lua error '..tostring(code or 'unavailable')..')'
    return nil,{message=detail,retryable=code==EACCES and operation~='close'}
end

function M.new(root)
    assert(type(root)=='string' and root:match('^[A-Za-z]:[/\\]'),'profile root must be an absolute local drive path')
    assert(not root:find('%z'),'NUL in profile path')
    root=root:gsub('\\','/'):gsub('/+$','')
    local allowed={['Profile.lua']=true,['Equipment.lua']=true,['Settings.lua']=true,
        ['Hotkeys.lua']=true,['Controls.lua']=true}
    for job in ('WAR MNK WHM BLM RDM THF PLD DRK BST BRD RNG SAM NIN DRG SMN BLU COR PUP DNC SCH GEO RUN'):gmatch('%S+') do
        allowed['Sets/'..job..'.lua']=true
    end
    return function(profile,name,limit)
        assert(type(profile)=='string' and profile:match('^[A-Za-z0-9_-]+$'),'invalid profile folder ID')
        assert(allowed[name],'unsupported profile filename')
        assert(type(limit)=='number' and limit>=1 and limit<=2097152 and limit==math.floor(limit),'invalid profile read bound')
        local path=root..'/'..profile..'/'..name
        local handle,message,code=io.open(path,'rb')
        if not handle then
            if code==ENOENT then return nil end
            return io_failure('open',name,message,code)
        end
        local ok,data,read_message,read_code=pcall(handle.read,handle,limit+1)
        local closed,close_message,close_code=handle:close()
        if not ok then return io_failure('read',name,data) end
        if read_message~=nil or read_code~=nil then
            return io_failure('read',name,read_message,read_code)
        end
        if not closed then return io_failure('close',name,close_message,close_code) end
        -- Plain Lua returns nil without an error on EOF, including an empty file.
        data=data or ''
        if #data>limit then error('profile read: '..name..' exceeded bytes limit '..limit,0) end
        return data
    end
end
return M
