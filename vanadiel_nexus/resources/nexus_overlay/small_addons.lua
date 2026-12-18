-- Optional game tools. Their switches are stored alongside the addon.
local Tools = {}
Tools.__index = Tools

local player_looks = {saved=true, framed=true, open=true, wide=true,
    ffxiv=true, ffxi=true, ['ffxiv-legacy']=true}
local pet_looks = {saved=true, same=true, ffxiv=true, ffxi=true, ['ffxiv-legacy']=true}
local sizes = {saved=true, full=true, compact=true}
local details = {saved=true, show=true, hide=true}

local function decode_player(line)
    local on, look, size, pet_look, pet_size, theme, down, extra =
        line:match('^player,([01]),([%w-]+),(%a+),([%w-]+),(%a+),([%w_]+),([01]),(%a+)$')
    if not on or not player_looks[look] or not sizes[size] or not pet_looks[pet_look]
        or not (sizes[pet_size] or pet_size == 'same') or not details[extra] then return end
    return {enabled=on=='1', look=look, size=size, pet_look=pet_look, pet_size=pet_size,
        theme=theme, down=down=='1', details=extra}
end

local function decode(line)
    local g13_base, g13 = line:match('^(.*)|(g13,[^|]+)$')
    if g13_base then
        if not g13:match('^g13,[01],%a+,[%w_]+,[01],%d+,%d+$') then return end
        line = g13_base
        -- Keep the G13 section last for older frameworks reading the saved line.
        local base, font = line:match('^(.*)|g13font,(%a[%w %-]*)$')
        if base then
            if #font > 32 then return end
            line = base
        end
    end
    local party_base, party_line = line:match('^(.*)|(party,[^|]+)$')
    local party = {enabled=false, look='game', theme='global'}
    if party_base then
        local on, look, theme = party_line:match('^party,([01]),(%a+),([%w_]+)$')
        if not on or (look ~= 'game' and look ~= 'deck' and look ~= 'stacked') then return end
        party = {enabled=on=='1',look=look,theme=theme}
        line = party_base
    end
    local base, player_line = line:match('^(.*)|(player,[^|]+)$')
    local player = player_line and decode_player(player_line)
    if base then
        if not player then return end
        line = base
    end
    local pattern = '([01]|[01]|[01]|[01]|[01]|[01]|[01])|([%w_]+)|([a-z,-]+)'
    local switches, theme, names = line:match('^' .. pattern .. '$')
    local look = 'boxes'
    local has_look = not switches
    if not switches then
        local selected
        switches, theme, names, selected = line:match('^' .. pattern .. '|(%a+)$')
        if selected == 'strip' then look = selected end
    end
    if not switches or #names > 680 then return end
    local settings = {names = {}, theme = theme, look = look, player = player or {enabled=false}, party = party}
    for _, key in ipairs{'azure', 'invite', 'find', 'info', 'zone', 'speed', 'distance'} do
        settings[key] = switches:sub(1, 1) == '1'
        switches = switches:sub(3)
    end
    for name in names:gmatch('[a-z]+') do settings.names[name] = true end
    return settings, has_look
end

function Tools.new(path, clock)
    local self = setmetatable({dir = path .. 'data/', clock = clock, find_id = 0}, Tools)
    local file = io.open(self.dir .. 'small-addons.txt', 'r')
    if file then self.saved = file:read('*l'); file:close() end
    self.settings = self.saved and decode(self.saved) or decode('0|0|0|0|0|0|0|global|-')
    return self
end

function Tools:configure(line)
    local settings, has_look = decode(line)
    if not settings then return end
    local previous_player = self.saved and self.saved:match('(|player,[^|]+)')
    local previous_party = self.saved and self.saved:match('(|party,[^|]+)')
    local previous_g13 = self.saved and (self.saved:match('(|g13font,[^|]+|g13,[^|]+)$')
        or self.saved:match('(|g13,[^|]+)$'))
    if not has_look then line = line .. '|' .. self.settings.look end
    if previous_player and not line:find('|player,', 1, true) and not line:find('|party,', 1, true) then
        line = line .. previous_player
    end
    if previous_party and not line:find('|party,', 1, true) then line = line .. previous_party end
    if previous_g13 and not line:find('|g13,', 1, true) then line = line .. previous_g13 end
    settings = decode(line) or settings
    if not settings.invite then self.invite = nil end
    if not settings.find then self.find_request = nil end
    if not settings.azure then self.job_due = nil end
    self.settings = settings
    if self.saved == line then return end
    if not windower.dir_exists(self.dir) then windower.create_dir(self.dir) end
    local file = io.open(self.dir .. 'small-addons.txt', 'w')
    if file then
        local written = file:write(line .. '\n')
        if file:close() and written then self.saved = line end
    end
end

function Tools:job_event(delay)
    if self.settings.azure then self.job_due = self.clock() + delay end
end

function Tools:apply_job()
    self.job_due = nil
    local player = windower.ffxi.get_player()
    if not player then return end
    local job = player.main_job .. '/' .. tostring(player.sub_job)
    if job == self.last_job then return end
    self.last_job = job
    local needed = player.main_job == 'BLU' or player.sub_job == 'BLU'
    local loaded = self.requested_azure
    if windower.addon_loaded then loaded = windower.addon_loaded('azuresets') end
    if needed and not loaded then
        windower.send_command('lua load azuresets')
        self.requested_azure = true
    elseif not needed and loaded then
        windower.send_command('lua unload azuresets')
        self.requested_azure = false
    end
end

function Tools:can_join()
    local party = windower.ffxi.get_party()
    return party and party.party1_count == 1 and not party.p1
        and not party.a10 and not party.a20
end

function Tools:party_invite(sender)
    if not self.settings.invite then return end
    self.invite = nil -- Every new invite replaces the last one in the game's prompt.
    if not self.settings.names[sender:lower()] or not self:can_join() then return end
    local now = self.clock()
    self.invite = {sender = sender:lower(), expires = now + 90, next_check = now}
    self:check_invite(now)
end

function Tools:check_invite(now)
    local invite = self.invite
    if now < invite.next_check then return end
    invite.next_check = now + 1
    if now >= invite.expires or not self.settings.names[invite.sender] or not self:can_join() then
        self.invite = nil
        return
    end
    local pool = windower.ffxi.get_items('treasure')
    if type(pool) == 'table' and next(pool) == nil then
        self.invite = nil
        windower.send_command('input /join')
    end
end

local function chat(message)
    if windower.to_shift_jis then message = windower.to_shift_jis(message) end
    windower.add_to_chat(207, '[Nexus] ' .. message)
end

function Tools:find(query, challenge, send)
    if not self.settings.find then return end
    if query == '' then chat('Type //vn find followed by part of an item name.'); return end
    if windower.from_shift_jis then query = windower.from_shift_jis(query) end
    if #query > 100 then chat('Try a shorter item name.'); return end
    if challenge == '' then chat("Open Vana'diel Nexus to search your saved scans."); return end
    self.find_id = self.find_id + 1
    self.find_request = {id = self.find_id, expires = self.clock() + 3}
    send(query, self.find_id)
end

function Tools:find_result(id, lines)
    if not self.find_request or self.find_request.id ~= id then return end
    self.find_request = nil
    for hex in lines:gmatch('%x+') do
        local line = hex:gsub('(%x%x)', function(pair) return string.char(tonumber(pair, 16)) end)
        chat(line:gsub('[%z\1-\31]', ' '))
    end
end

function Tools:reset()
    self.job_due, self.last_job, self.invite, self.find_request = nil, nil, nil, nil
end

function Tools:tick()
    if not (self.job_due or self.invite or self.find_request) then return end
    local now = self.clock()
    if self.job_due and now >= self.job_due then self:apply_job() end
    if self.invite then self:check_invite(now) end
    if self.find_request and now >= self.find_request.expires then
        self.find_request = nil
        chat("Open Vana'diel Nexus to search your saved scans.")
    end
end

return Tools
