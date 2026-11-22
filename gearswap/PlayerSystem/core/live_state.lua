local M={}

local function json(value)
    local kind=type(value)
    if kind=='string' then
        return '"'..value:gsub('[%z\1-\31\\"]',function(c)
            if c=='"' or c=='\\' then return '\\'..c end
            return string.format('\\u%04x',c:byte())
        end)..'"'
    end
    if kind=='number' or kind=='boolean' then return tostring(value) end
    assert(kind=='table','invalid live state value')
    local fields={}
    for key,child in pairs(value) do fields[#fields+1]=json(key)..':'..json(child) end
    table.sort(fields)
    return '{'..table.concat(fields,',')..'}'
end

function M.new(folder,windower,notify)
    local path=folder..'/.live/state.json'
    local owned,warned
    local function on_disk()
        local input=io.open(path,'rb')
        if not input then return end
        local body=input:read(8192)
        input:close()
        return body and body:match('"session_nonce"%s*:%s*"([A-Za-z0-9_-]+)"'),true
    end
    return function(state,closing)
        if closing then
            if owned~=state.session_nonce or on_disk()~=owned then return end
        elseif owned==state.session_nonce then
            local seen,present=on_disk()
            if present and seen~=owned then return end
        end
        if windower.dir_exists and windower.create_dir and not windower.dir_exists(folder..'/.live') then
            windower.create_dir(folder..'/.live')
        end
        local output,message=io.open(path,'wb')
        if output then
            local written,write_error=output:write(json(state)..'\n')
            local closed,close_error=output:close()
            if written and closed then
                owned=not closing and state.session_nonce or nil
                return
            end
            message=write_error or close_error
        end
        if not warned then
            warned=true
            notify('Could not publish Apply Now live state: '..tostring(message))
        end
    end
end

return M
