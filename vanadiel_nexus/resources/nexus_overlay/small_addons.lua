-- Optional game tools. Their switches are stored alongside the addon.
local Tools = {}
Tools.__index = Tools

local player_looks = {saved=true, framed=true, open=true, wide=true,
    ffxiv=true, ffxi=true, ['ffxiv-legacy']=true}
local pet_looks = {saved=true, same=true, ffxiv=true, ffxi=true, ['ffxiv-legacy']=true}
local sizes = {saved=true, full=true, compact=true}
local details = {saved=true, show=true, hide=true}
local board_sizes = {small=true, medium=true, detailed=true}
local board_looks = {panel=true, same=true, framed=true, ffxi=true, ffxiv=true, ['ffxiv-legacy']=true}
local board_rows = {['5']=true, ['8']=true, ['12']=true, ['18']=true}

-- Session settings stay in memory. The shared small-addons.txt is also read by older GearSwap versions.
function Tools:configure_parser_board(line)
    if self.parser_board_wire == line then return false end
    local base, scale = line:match('^(.*),(%d+)$')
    if base then
        scale = tonumber(scale)
        if scale < 30 or scale > 350 then return false end
    end
    local on, size, look, theme, box, rows, font = (base or line):match(
        '^parserboard,([01]),(%a+),([%w-]+),([%w_]+),([01]),(%d+),([A-Za-z][A-Za-z0-9 %-]*)$')
    if not on or not board_sizes[size] or not board_looks[look] or not board_rows[rows]
        or #font > 32 then return false end
    self.parser_board_wire = line
    self.parser_board = {enabled=on=='1', size=size, look=look, theme=theme, box=box=='1',
        max_rows=tonumber(rows), font=font, scale=scale}
    return true
end

local function number_in(value, minimum, maximum)
    local n = value and value:match('^%d+$') and tonumber(value)
    if n and n >= minimum and n <= maximum then return n end
end

local function flag(value)
    return value == '0' or value == '1'
end

local function rgb(hex)
    if not hex or not hex:match('^%x%x%x%x%x%x$') then return end
    return {tonumber(hex:sub(1, 2), 16), tonumber(hex:sub(3, 4), 16), tonumber(hex:sub(5, 6), 16)}
end

local stat_styles = {plain=true, pills=true, cards=true, bars=true, strip=true}
local stat_groups = {'offense', 'tempo', 'defense', 'magic', 'upkeep', 'pet'}

function Tools:configure_stat_overlay(line)
    if line:sub(1, 5) == 'loot,' then return self:configure_loot(line) end
    -- menus,stats,bags,loot: 1 hides that overlay while a game menu is open
    if line:sub(1, 6) == 'menus,' then
        local stats, bags, loot = line:match('^menus,([01]),([01]),([01])$')
        if stats then return 'menus', {stats=stats=='1', bags=bags=='1', loot=loot=='1'} end
        return
    end
    local fields = {}
    for value in (line .. ','):gmatch('([^,]*),') do fields[#fields + 1] = value end
    local kind = fields[1]
    local stats = kind == 'stats'
    if not stats and kind ~= 'bags' then return end
    if #fields ~= (stats and 15 or 13) then return end
    self.stat_overlay_wire = self.stat_overlay_wire or {}
    if self.stat_overlay_wire[kind] == line then return end
    local enabled, theme, font, scale, see, box
    if stats then
        enabled, theme, font, scale, see, box = fields[3], unpack(fields, 8, 12)
    else
        enabled, theme, font, scale, see, box = fields[2], unpack(fields, 8, 12)
    end
    scale, see = number_in(scale, 30, 350), number_in(see, 0, 60)
    if not (flag(enabled) and flag(box) and scale and see and theme:match('^[%w_]+$')
        and #theme <= 32 and #font <= 32 and font:match('^%a[%w %-]*$')) then return end
    local cfg = {enabled=enabled=='1', theme=theme, font=font, scale=scale, see_through=see, box=box=='1'}
    if stats then
        cfg.job, cfg.style, cfg.labels = fields[2], fields[4], fields[5]
        cfg.columns, cfg.rows = number_in(fields[6], 1, 8), number_in(fields[7], 1, 20)
        if not ((cfg.job == '*' or cfg.job:match('^[A-Z][A-Z][A-Z]$')) and stat_styles[cfg.style]
            and (cfg.labels == 'short' or cfg.labels == 'full') and cfg.columns and cfg.rows) then return end
        -- '-' means the player chose no color: the view uses the one that suits its theme.
        if fields[14] ~= '-' and not rgb(fields[14]) then return end
        cfg.colors, cfg.cap_color, cfg.cells = {}, rgb(fields[14]), {}
        local i = 0
        for hex in (fields[13] .. ':'):gmatch('([^:]*):') do
            i = i + 1
            local color = rgb(hex)
            if (not color and hex ~= '-') or not stat_groups[i] then return end
            cfg.colors[stat_groups[i]] = color
        end
        if i ~= #stat_groups then return end
        local used, occupied = {}, {}
        if fields[15] ~= '-' then
            for cell in (fields[15] .. ';'):gmatch('([^;]*);') do
                local id, col, row = cell:match('^([a-z_]+):(%d+):(%d+)$')
                col, row = number_in(col, 1, cfg.columns), number_in(row, 1, cfg.rows)
                if not (id and col and row) or used[id] then return end
                local key = (row - 1) * cfg.columns + col
                if occupied[key] then return end
                used[id], occupied[key] = true, true
                cfg.cells[#cfg.cells + 1] = {id=id, col=col, row=row}
            end
        end
    else
        cfg.layout, cfg.show = fields[3], fields[4]
        cfg.orange = number_in(fields[5], 0, 80)
        cfg.red = cfg.orange and number_in(fields[6], 0, cfg.orange)
        if not (cfg.orange and cfg.red and flag(fields[7]) and (cfg.layout == 'row' or cfg.layout == 'column')
            and (cfg.show == 'both' or cfg.show == 'used' or cfg.show == 'free')) then return end
        cfg.gil, cfg.hidden = fields[7]=='1', {}
        if fields[13] ~= '-' then
            for id in (fields[13] .. ':'):gmatch('([^:]*):') do
                if not id:match('^[a-z][a-z0-9]*$') then return end
                cfg.hidden[id] = true
            end
        end
    end
    self.stat_overlay_wire[kind], self[kind .. '_options'] = line, cfg
    return kind, cfg
end

-- loot,on,pool,got,gil,crystals,seconds,theme,font,size,see-through
function Tools:configure_loot(line)
    local on, pool, got, gil, crystals, seconds, theme, font, scale, see = line:match(
        '^loot,([01]),([01]),([01]),([01]),([01]),(%d+),([%w_]+),(%a[%w %-]*),(%d+),(%d+)$')
    seconds, scale, see = number_in(seconds, 0, 300), number_in(scale, 30, 350), number_in(see, 0, 60)
    if not (seconds and scale and see) or #theme > 32 or #font > 32 then return end
    self.stat_overlay_wire = self.stat_overlay_wire or {}
    if self.stat_overlay_wire.loot == line then return end
    self.stat_overlay_wire.loot = line
    return 'loot', {enabled=on=='1', pool=pool=='1', got=got=='1', gil=gil=='1', crystals=crystals=='1',
        seconds=seconds, theme=theme, font=font, scale=scale, see_through=see}
end

local function decode_player(line)
    local on, look, size, pet_look, pet_size, theme, down, extra =
        line:match('^player,([01]),([%w-]+),(%a+),([%w-]+),(%a+),([%w_]+),([01]),(%a+)$')
    if not on or not player_looks[look] or not sizes[size] or not pet_looks[pet_look]
        or not (sizes[pet_size] or pet_size == 'same') or not details[extra] then return end
    return {enabled=on=='1', look=look, size=size, pet_look=pet_look, pet_size=pet_size,
        theme=theme, down=down=='1', details=extra}
end

local function decode_panel(line,font)
    local on,theme,size,see,box,lines=line:match('^panel,([01]),([%w_]+),(%d+),(%d+),([01]),([01])$')
    size,see=tonumber(size),tonumber(see)
    if not on or not size or size<30 or size>350 or see<0 or see>60 or #font>32 then return end
    return {enabled=on=='1',theme=theme,size=size,see=see,box=box=='1',job_lines=lines=='1',font=font}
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
        line = line:match('^(.*)|g13recasts,[01]$') or line
        local marker_base, marker = line:match('^(.*)|g13marker,(%a+)$')
        if marker_base then
            if marker ~= 'top' and marker ~= 'left' then return end
            line = marker_base
        end
        line = line:match('^(.*)|g13box,[01]$') or line
    end
    local panel_base,panel_line,panel_font=line:match('^(.*)|(panel,[^|]+)|panelfont,(%a[%w %-]*)$')
    local panel
    if panel_base then
        panel=decode_panel(panel_line,panel_font)
        if not panel then return end
        line=panel_base
    end
    local timer_base, timers = line:match('^(.*)|debufftimers,([01])$')
    line = timer_base or line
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
    local settings = {names = {}, theme = theme, look = look, player = player or {enabled=false}, party = party,
        enemy_bar_debuff_timers = timers ~= '0', panel=panel}
    for _, key in ipairs{'azure', 'invite', 'find', 'info', 'zone', 'speed', 'distance'} do
        settings[key] = switches:sub(1, 1) == '1'
        switches = switches:sub(3)
    end
    for name in names:gmatch('[a-z]+') do settings.names[name] = true end
    return settings, has_look
end

function Tools.new(path, clock)
    local self = setmetatable({dir = path .. 'data/', clock = clock, find_id = 0}, Tools)
    local loader = loadfile(path .. 'nexus_overlay/dock.lua')
    if loader then self.dock_module = loader() end
    local file = io.open(self.dir .. 'small-addons.txt', 'r')
    if file then self.saved = file:read('*l'); file:close() end
    self.settings = self.saved and decode(self.saved) or decode('0|0|0|0|0|0|0|global|-')
    return self
end

function Tools:configure_parser_dock(line)
    if self.parser_dock_wire == line then return false end
    self.parser_dock_wire = line
    self.parser_dock = self.dock_module and self.dock_module.decode(line and line:sub(12))
    return true
end

function Tools:configure_g13_dock(line)
    if not line or self.g13_dock_wire == line or not self.dock_module then return end
    local values = line:sub(9)
    if values ~= '0' and not self.dock_module.decode(values) then return end
    if not windower.dir_exists(self.dir) then windower.create_dir(self.dir) end
    local file = io.open(self.dir .. 'g13-dock-settings.txt', 'w')
    if not file then return end
    local written = file:write(values .. '\n')
    if file:close() and written then self.g13_dock_wire = line end
end

function Tools:configure(line)
    local settings, has_look = decode(line)
    if not settings then return end
    local previous_player = self.saved and self.saved:match('(|player,[^|]+)')
    local previous_party = self.saved and self.saved:match('(|party,[^|]+)')
    local previous_panel = self.saved and self.saved:match('(|panel,[^|]+|panelfont,[^|]+)')
    local previous_g13 = self.saved and (self.saved:match('(|g13font,[^|]+|g13,[^|]+)$')
        or self.saved:match('(|g13,[^|]+)$'))
    local previous_recasts = previous_g13 and self.saved:match('(|g13recasts,[01])|g13')
    if previous_recasts then previous_g13 = previous_recasts .. previous_g13 end
    local previous_polish = previous_g13 and self.saved:match('(|g13box,[01]|g13marker,%a+)|g13')
    if previous_polish then previous_g13 = previous_polish .. previous_g13 end
    if not has_look then line = line .. '|' .. self.settings.look end
    if previous_player and not line:find('|player,', 1, true) and not line:find('|party,', 1, true) then
        line = line .. previous_player
    end
    if previous_party and not line:find('|party,', 1, true) then line = line .. previous_party end
    if previous_g13 and not line:find('|g13,', 1, true) then line = line .. previous_g13 end
    local previous_timers = self.saved and self.saved:match('(|debufftimers,[01])')
    if previous_timers and not line:find('|debufftimers,', 1, true) then
        local at = line:find('|panel,', 1, true) or line:find('|g13', 1, true) or #line + 1
        line = line:sub(1, at - 1) .. previous_timers .. line:sub(at)
    end
    if previous_panel and not line:find('|panel,', 1, true) then
        local at = line:find('|g13', 1, true) or #line + 1
        line = line:sub(1, at - 1) .. previous_panel .. line:sub(at)
    end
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
        if file:close() and written then
            self.saved = line
            local panel_wire = line:match('(|panel,[^|]+|panelfont,[^|]+)')
            if panel_wire ~= previous_panel and windower.send_command then
                windower.send_command('nexus_overlay panel_settings changed')
            end
        end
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

-- A find result reads at a glance: item in green, quantity in orange, place in pink, the rest in the line's own
-- light blue. The game's second colour is a blue too, so it did not stand out (Found 22).
local ITEM, COUNT, PLACE, PLAIN = '\30\2', '\30\8', '\30\5', '\30\1'
local function find_colors(line)
    local item, count, place, age = line:match('^(.+) ×(%d+) · (.+) · (.-)$')
    if not item then return line end
    return ITEM .. item .. COUNT .. ' ×' .. count .. PLAIN .. ' · ' .. PLACE .. place .. PLAIN .. ' · ' .. age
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
        line = line:gsub('[%z\1-\31]', ' ')
        chat(find_colors(line))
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
