-- Nexus overlay settings, visibility, and window lifecycle.
local Overlay = {}
Overlay.__index = Overlay
local burst_looks = {veil=true, lattice=true, astral=true, off=true}
local burst_sizes = {small=.70, normal=1, large=1.42}
local enemy_looks = {panel=true, same=true, framed=true, ffxi=true, ffxiv=true, ['ffxiv-legacy']=true}
local mages = {BLM=true, SCH=true, GEO=true, RDM=true, SMN=true, BLU=true, WHM=true}

local bar_materials = {
    crystal={name='Aether Crystal', mark=1, panel='172436', header='243D57', edge='88E9FF', text='EFFAFF',
        muted='B5E1ED', outline='09101C', track='354867', alpha=241},
    brass={name='Forged Brass', mark=2, panel='292420', header='40362B', edge='D1A765', text='FFF1D7',
        muted='E2C393', outline='15100B', track='514235', alpha=247},
    runestone={name='Carved Runestone', mark=3, panel='14302D', header='29433F', edge='86C6A8', text='E8FFF2',
        muted='B8D9C9', outline='081B17', track='365751', alpha=247},
}

local function read_line(path)
    local file = io.open(path, 'r')
    if not file then return end
    local line = file:read('*l')
    file:close()
    return line
end

local function split(line)
    local parts = {}
    for value in line:gmatch('[^|]+') do parts[#parts + 1] = value end
    return parts
end

local function integer(value, low, high)
    if not value or not value:match('^%d+$') then return end
    local n = tonumber(value)
    if n and n >= low and n <= high then return n end
end

local info_slots = {
    {reading='info', box='info', label='Info line'},
    {reading='zone', box='info_zone_time', label='Time in zone'},
    {reading='speed', box='info_speed', label='Speed'},
    {reading='distance', box='info_distance', label='Distance'},
}

local function parse_info_pills(line)
    local zone,speed,distance = (line or ''):match('^([01])|([01])|([01])$')
    if zone then return {zone=zone=='1',speed=speed=='1',distance=distance=='1'} end
end

function Overlay:decode(parts)
    if (#parts ~= 7 and #parts ~= 9 and #parts ~= 11 and #parts ~= 12 and #parts ~= 15 and #parts ~= 16)
        or not integer(parts[1], 0, 1) or not integer(parts[2], 0, 1)
        or not self.themes[parts[3]]
        or (parts[4] ~= 'global' and not self.themes[parts[4]] and not self.bar_materials[parts[4]])
        or not integer(parts[5], 80, 150) or not integer(parts[6], 0, 60) then return end
    local key = integer(parts[7], 0, 255)
    if not key or (key ~= 0 and not self.keys[key]) then return end
    local skillchain_theme = parts[9] or 'global'
    if #parts >= 9 and (not integer(parts[8], 0, 1)
        or (skillchain_theme ~= 'global' and not self.themes[skillchain_theme])) then return end
    if #parts >= 11 and (not integer(parts[10], 0, 1) or not integer(parts[11], 0, 1)) then return end
    if #parts >= 12 and not integer(parts[12], 50, 150) then return end
    if #parts >= 15 and (not enemy_looks[parts[13]] or not integer(parts[14], 0, 1)
        or not integer(parts[15], 0, 1)) then return end
    if #parts == 16 and not integer(parts[16], 60, 160) then return end
    return {
        skillchain_size = (tonumber(parts[12]) or 100) / 100,
        everyone = parts[10] ~= '0',
        hide_in_menus = parts[11] == '1',
        skillchain = parts[8] == '1',
        skillchain_theme = skillchain_theme,
        enabled = parts[1] == '1',
        check = parts[2] == '1',
        theme = parts[3],
        override = parts[4],
        scale = tonumber(parts[5]) / 100,
        see_through = tonumber(parts[6]),
        key = key,
        enemy_look = parts[13] or 'panel',
        boxes = {enemy = parts[14] ~= '0'},
        enemy_always_red = parts[15] == '1',
        enemy_hp_length = (tonumber(parts[16]) or 100) / 100,
    }
end

function Overlay.new(path, resources, clock)
    local self = setmetatable({root = path .. 'nexus_overlay/', data = path .. 'data/',
        ffxi = windower.ffxi, clock = clock, res = resources, themes = {}, bar_materials = {}, keys = {}, next_frame = 0,
        positions = {}, boxes = {}, info_screens = {}}, Overlay)
    self.pieces = assert(loadfile(self.root .. 'pieces.lua'))()
    for key, material in pairs(bar_materials) do
        local tokens = {}
        for field, value in pairs(material) do
            tokens[field] = field == 'name' and value
                or (type(value) == 'string' and self.pieces.color(value) or value)
        end
        self.bar_materials[key] = tokens
    end
    local file = assert(io.open(self.root .. 'themes.json', 'r'))
    local palette = file:read('*a')
    file:close()
    -- Windower's JSON reader handles objects here, but can drop items from arrays of objects.
    for key, theme in pairs(assert(require('json').parse(palette))) do
        for _, name in ipairs{'panel', 'header', 'edge', 'text', 'muted', 'outline', 'track'} do
            theme[name] = self.pieces.color(theme[name])
        end
        self.themes[key] = theme
    end
    for _, code in ipairs{0x57, 0x58, 0xC5, 0x46, 0xD2, 0xC7, 0xCF} do self.keys[code] = true end
    for code = 0x3B, 0x44 do self.keys[code] = true end
    self.settings = assert(self:decode(split('0|1|nexus|global|100|0|0')))
    self.saved = read_line(self.data .. 'overlay-look.txt')
    if self.saved then self.settings = self:decode(split(self.saved)) or self.settings end
    local party_bars = read_line(self.data .. 'party-bars.txt')
    if party_bars then
        local parts = split(party_bars)
        if #parts == 6 and table.concat(parts, '|') == party_bars then
            self.party_bars_saved = self:apply_party_bars(unpack(parts))
        end
    end
    self.info_pills_saved = read_line(self.data .. 'info-pills.txt')
    self.info_separate = parse_info_pills(self.info_pills_saved) or {}
    self:configure_overlay_sizes(read_line(self.data .. 'overlay-sizes.txt'), true)
    self.burst = {look='veil', motion=true, burst=false, go=false, size=1}
    self.burst_saved = read_line(self.data .. 'burst-look.txt')
    if self.burst_saved then
        local parts = split(self.burst_saved)
        if #parts == 3 or #parts == 5 then self:configure_burst(unpack(parts)) end
    end
    return self
end

function Overlay:announce(topic, value)
    -- Listen for unhandled command arguments: nexus_overlay, <topic>, on|off.
    windower.send_command('nexus_overlay ' .. topic .. ' ' .. (value and 'on' or 'off'))
end

-- S53: another addon can ask (nexus_overlay <topic>|all query) and hear the current state again,
-- so an addon that loads after Nexus doesn't miss the "on" sent at load.
function Overlay:announce_state(topic)
    local all = topic == 'all'
    if all or topic == 'enemy_target_bar' then self:announce('enemy_target_bar', self.settings.enabled) end
    if all or topic == 'skillchain' then self:announce('skillchain', self.settings.skillchain) end
    if all or topic == 'clean_screen' then self:announce('clean_screen', self.hidden) end
end

function Overlay:load()
    if self.settings.enabled then self:announce('enemy_target_bar', true) end
    if self.settings.skillchain then self:announce('skillchain', true) end
end

function Overlay:configure(parts)
    local settings = self:decode(parts)
    if not settings then return end
    local before = self.settings
    self.settings = settings
    self.next_frame = 0
    if not settings.check and self.state then self.state.quiet = {} end
    if settings.enabled ~= before.enabled then
        self:announce('enemy_target_bar', settings.enabled)
        if not settings.enabled then
            self:reset_target()
            if self.screen then self.screen:destroy(); self.screen = nil end
            self.state = nil
        end
    end
    if settings.skillchain ~= before.skillchain then
        self:announce('skillchain', settings.skillchain)
        if not settings.skillchain then
            self:clear_chain_box()
            self.chain_state = nil
        end
    end
    local value = table.concat(parts, '|')
    if value ~= self.saved then
        if not windower.dir_exists(self.data) then windower.create_dir(self.data) end
        local file = io.open(self.data .. 'overlay-look.txt', 'w')
        if file then
            local written = file:write(value .. '\n')
            if file:close() and written then self.saved = value end
        end
    end
end

-- Stop showing the glow, but keep its pieces for the next burst.
function Overlay:stop_glow()
    if not self.glow then return end
    self.glow:hide()
    self.glow, self.glow_chain = nil, nil
end

-- The glow and the box go together: Windower draws in the order things are made, and the glow is behind.
function Overlay:clear_chain_box()
    if self.glow_pool then self.glow_pool:destroy() end
    if self.chain_screen then self.chain_screen:destroy() end
    self.glow_pool, self.glow, self.glow_chain, self.chain_screen = nil, nil, nil, nil
    self.boxes.skillchain = nil
end

-- Made when a chain opens, so nothing has to be made when it lands.
function Overlay:make_chain_box(mage)
    if mage and self.burst.look ~= 'off' and not self.glow_pool then
        self:clear_chain_box()
        self.BurstGlow = self.BurstGlow or assert(loadfile(self.root .. 'burst_glow.lua'))()
        self.glow_pool = self.BurstGlow.new(self.root .. 'burst/', require('images'), self.burst.look, self.burst.motion)
    end
    if not self.chain_screen then
        self.chain_screen = self.pieces.new(self.root, require('images'), require('texts'))
        self.chain_screen:reserve(176, 56)   -- enough for a burst with ten weapon skills
    end
    self.chain_screen.font_override = self:font_override('skillchain')
end

-- The owner's font per overlay (F22). Segoe UI is the default, so it leaves a look's own font alone.
function Overlay:set_fonts(fonts)
    self.fonts = fonts
    for kind, screen in pairs{target = self.screen, skillchain = self.chain_screen,
            player = self.player_screen, party = self.party_screen} do
        screen.font_override = self:font_override(kind)
    end
    for _, screen in pairs(self.info_screens) do screen.font_override = self:font_override('info') end
end

function Overlay:font_override(kind)
    local font = self.fonts and self.fonts[kind]
    if font and font ~= 'Segoe UI' then return font end
end

function Overlay:configure_burst(look, motion, burst, go, size)
    if not burst_looks[look] or not integer(motion, 0, 1) or not integer(burst, 0, 1) then return end
    local value = table.concat({look, motion, burst}, '|')
    if go == nil and size == nil then
        go, size = burst, 'normal'
    else
        if not integer(go, 0, 1) or not burst_sizes[size] then return end
        value = value .. '|' .. go .. '|' .. size
    end
    motion = motion == '1'
    if look ~= self.burst.look or motion ~= self.burst.motion then self:clear_chain_box() end
    self.burst = {look=look, motion=motion, burst=burst == '1', go=go == '1', size=burst_sizes[size]}
    if value ~= self.burst_saved then
        if not windower.dir_exists(self.data) then windower.create_dir(self.data) end
        local file = io.open(self.data .. 'burst-look.txt', 'w')
        if file then
            local written = file:write(value .. '\n')
            if file:close() and written then self.burst_saved = value end
        end
    end
end

function Overlay:reset_target()
    if self.state then self.state:reset() end
    if self.screen then self.screen:hide() end
    self.target_id, self.last_hp, self.drop_at = nil, nil, nil
end

function Overlay:reset()
    self:reset_target()
    self:clear_chain_box()
    if self.chain_state then self.chain_state:reset() end
    self.next_frame, self.positions, self.zone_started = 0, {}, nil
    self.drag = nil
    self:hide_info()
    if self.player_state then self.player_state:reset() end
    if self.player_screen then self.player_screen:hide() end
    if self.party_screen then self.party_screen:hide() end
    self.party_roster, self.party_casts = nil, nil
end

function Overlay:job_change()
    if self.chain_state then self.chain_state:invalidate_skills() end
    if self.player_state then self.player_state:reset() end
    self.party_roster = nil
end

function Overlay:unload()
    self:save_party_jobs()
    if self.settings.enabled then self:announce('enemy_target_bar', false) end
    if self.settings.skillchain then self:announce('skillchain', false) end
    self:clear_chain_box()
    self:drop_info()
    if self.player_screen then self.player_screen:destroy() end
    if self.party_screen then self.party_screen:destroy() end
    if self.hidden then self:announce('clean_screen', false) end
    if self.screen then self.screen:destroy() end
end

function Overlay:key(dik, pressed, blocked)
    if not pressed and self.key_down == dik then
        self.key_down = nil
        return true
    end
    if blocked or not pressed or dik ~= self.settings.key or dik == 0 then return end
    if self.key_down == dik then return true end
    if windower.has_focus and not windower.has_focus() then return end
    local info = self.ffxi.get_info()
    if not info or not info.logged_in or info.chat_open then return end
    self.key_down = dik
    self.hidden = not self.hidden
    if self.hidden then self:hide() end
    self:announce('clean_screen', self.hidden)
    self.next_frame = 0
    return true
end

function Overlay:start_target()
    if self.state then return end
    self.State = self.State or assert(loadfile(self.root .. 'target_state.lua'))()
    self.view = self.view or assert(loadfile(self.root .. 'target_view.lua'))()
    local durations = assert(loadfile(self.root .. 'debuff_durations.lua'))()
    self.state = self.State.new(self.ffxi, self.res, self.clock, durations)
end

function Overlay:start_skillchain()
    if self.chain_state then return end
    local State = assert(loadfile(self.root .. 'skillchain_state.lua'))()
    local rules = assert(loadfile(self.root .. 'skillchain_rules.lua'))()
    local timing = assert(loadfile(self.root .. 'skillchain_timing.lua'))()
    self.chain_view = self.chain_view or assert(loadfile(self.root .. 'skillchain_view.lua'))()
    self.chain_state = State.new(self.ffxi, self.res, self.clock, rules, timing)
end

function Overlay:ipc(message)
    if not self.settings.skillchain or not self.chain_state then return end
    local info = self.ffxi.get_info()
    if info and info.logged_in then self.chain_state:ipc(message, info.zone) end
end

local function raw_action_actor(data)
    if type(data) == 'table' then return data.actor_id end -- offline decoded packets
    if type(data) ~= 'string' or #data < 9 then return end
    local a,b,c,d = data:byte(6,9)
    return a+256*b+65536*c+16777216*d
end

function Overlay:party_cast_member(actor)
    if not actor or actor <= 0 then return end
    local party = self.ffxi.get_party() or {}
    local info = self.ffxi.get_info()
    if not info or not info.logged_in then return end
    for slot=0,math.min(6,tonumber(party.party1_count) or 1)-1 do
        local member = party['p'..slot]
        if member and member.zone == info.zone and (self:party_reader().actor_id(member) == actor
            or (slot == 0 and not member.mob and self.ffxi.get_player
                and (self.ffxi.get_player() or {}).id == actor)) then return info.zone end
    end
end

function Overlay:party_action(act, zone, check_member)
    if not act.actor_id then return end
    local category = act.category
    local kind, resource, id
    if category == 8 and act.param == 24931 then
        local first = act.targets and act.targets[1]
        local action = first and first.actions and first.actions[1]
        kind, resource, id = 'spell', self.res.spells, action and action.param
    elseif category == 3 then
        kind, resource, id = 'skill', self.res.weapon_skills, act.param
    elseif category == 11 then
        kind, resource, id = 'skill', self.res.monster_abilities, act.param
    elseif category == 6 or category == 14 or category == 15 then
        kind, resource, id = 'ability', self.res.job_abilities, act.param
    elseif category ~= 4 and category ~= 8 then return end
    local actor = act.actor_id
    if self.party_casts then self.party_casts[actor] = nil end
    local entry = kind and resource and resource[id]
    if not entry or not entry.en then return end
    if check_member then zone = self:party_cast_member(actor) end
    if not zone then return end
    local now = self.clock()
    local duration = kind == 'spell' and tonumber(entry.cast_time) or nil
    self.party_casts = self.party_casts or {}
    self.party_casts[actor] = {kind=kind,name=entry.en,zone=zone,started=now,duration=duration,
        expires=now+(kind == 'spell' and math.min(60,math.max(3,(duration or 0)+2)) or 2.5)}
end

function Overlay:incoming(id, data, blocked, get_action)
    if not blocked then self:party_incoming(id, data) end
    local bars = self.small_addons and self.small_addons.settings.player
    if bars and bars.enabled and self.player_state and (id == 0x067 or id == 0x068 or id == 0x044) then
        local player = self.ffxi.get_player()
        if player then self.player_state:incoming(id, data, player, require('packets')) end
    end
    if id == 0x028 then
        local party = self.small_addons and self.small_addons.settings.party
        local casting = party and party.enabled and self:party_design(party).casting
        local combat_view = self.settings.enabled or self.settings.skillchain
        local zone = casting and not combat_view and self:party_cast_member(raw_action_actor(data))
        if not combat_view and not zone then return end
        local act
        if get_action then act = get_action() else act = windower.packets.parse_action(data) end
        if not act then return end
        if self.settings.enabled then
            self:start_target()
            self.state:action(act)
        end
        if self.settings.skillchain then
            self:start_skillchain()
            self.chain_state:action(act)
        end
        if casting then self:party_action(act,zone,combat_view) end
    elseif self.settings.enabled and (id == 0x029 or id == 0x0F4 or id == 0x0F5) then
        self:start_target()
        return self.state:chunk(id, data)
    end
end

function Overlay:outgoing(id, data, injected, blocked)
    if self.state and id == 0x0DD and not injected and not blocked and #data >= 13 and data:byte(13) == 0 then
        local a, b, c, d = data:byte(5, 8)
        self.state:manual_check(a + 256 * b + 65536 * c + 16777216 * d)
    end
end

function Overlay:load_icons()
    if self.icon_paths then return end
    local dir = self.data .. 'overlay-icons/'
    self.icon_dir, self.icon_paths = dir, {}
    local extractor = assert(loadfile(self.root .. 'status_icons.lua'))()
    local dat = extractor.find_dat(self.root .. '../../')
    local stamp = dat and extractor.fingerprint(dat)
    local ready = read_line(dir .. 'ready.txt')
    if stamp and ready == stamp then return end
    if not dat and (ready or windower.file_exists and windower.file_exists(dir .. 'ready.txt')) then return end
    if dat then
        if not windower.dir_exists(self.data) then windower.create_dir(self.data) end
        if not windower.dir_exists(dir) then windower.create_dir(dir) end
        local count = extractor.extract(dat, dir)
        if count and count > 0 then
            local marker = io.open(dir .. 'ready.txt', 'w')
            if marker then marker:write((stamp or '1') .. '\n'); marker:close() end
            return
        end
    end
    if windower.add_to_chat then
        windower.add_to_chat(167, '[Nexus] Could not read status icons from your game folder.')
    end
end

function Overlay:icon(id)
    if self.icon_paths[id] == nil then
        local path = self.icon_dir .. id .. '.png'
        self.icon_paths[id] = windower.file_exists(path) and path or false
    end
    return self.icon_paths[id]
end

function Overlay:position(box, player, now, width, height, default_y, default_x, above, below, screen)
    local cached = self.positions[box]
    local dragging = self.drag and self.drag.box == box and cached and cached.player == player.name
    if not dragging and (not cached or now >= cached.next_read or cached.player ~= player.name) then
        local line = read_line(self.data .. box .. '-position-' .. player.name .. '.lua')
        local x, y
        if line then x, y = line:match('x%s*=%s*(-?[%d.]+)%s*,%s*y%s*=%s*(-?[%d.]+)') end
        cached = {x=tonumber(x) or default_x or 24, y=tonumber(y) or default_y,
            saved=x ~= nil and y ~= nil, next_read=now + 0.5, player=player.name}
        self.positions[box] = cached
    end
    local info = screen or windower.get_windower_settings()
    local max_y = math.max(0, (info.ui_y_res or 1080) - height)
    return math.max(0, math.min(cached.saved and cached.x or default_x or cached.x, (info.ui_x_res or 1920) - width)),
        math.max(math.min(above or 0, max_y), math.min(cached.saved and cached.y or default_y, max_y - (below or 0)))
end

-- Remember where a box was drawn, so the mouse can find it.
-- The saved spot is the corner of the area, unless the box says otherwise (a pet bar above your own).
function Overlay:track(box, screen, x, y, width, height, spot_x, spot_y)
    self.boxes[box] = {screen = screen, x = x, y = y, width = width, height = height,
        spot_x = spot_x or x, spot_y = spot_y or y}
    screen:catch_clicks(x, y, width, height)
end

function Overlay:layout_area(id)
    local key = id:match('^nexus%.(%a+)$')
    if key ~= 'target' and key ~= 'skillchain' and key ~= 'player' and key ~= 'party' then return end
    local area = self.boxes[key]
    if area and area.screen.count > 0 then return area end
end

function Overlay:save_spot(box, player, x, y)
    x, y = math.floor(x + 0.5), math.floor(y + 0.5)
    if not windower.dir_exists(self.data) then windower.create_dir(self.data) end
    local file = io.open(self.data .. box .. '-position-' .. player .. '.lua', 'w')
    if file then
        file:write(string.format('return {x=%d, y=%d}\n', x, y))
        file:close()
    end
    if self.moved then self.moved('nexus.' .. box, x, y) end
end

-- The parser board owns its position. Use the same saved-spot reader and drag limits.
function Overlay:parser_position(player)
    return self:position('parser', player, self.clock(), 0, 0, 260, 24)
end

function Overlay:parser_mouse(board, player, kind, x, y, blocked, move)
    if kind == 1 then self.parser_drag = nil end
    local drag = self.parser_drag
    if not drag and board and board.mouse and board:mouse(kind, x, y, blocked) then
        return true
    end
    local area = board and board:bounds()
    if drag then
        if kind == 2 then self.parser_drag = nil end
        if area and board == drag.board then
            if kind == 0 then
                move(x - drag.dx, y - drag.dy, area)
                drag.moved = true
            elseif kind == 2 and drag.moved then
                local px, py = board:get_position()
                self:save_spot('parser', player, px, py)
            end
        end
        return kind == 0 or kind == 2
    end
    if area and not self.drag and not blocked and kind == 1 and x >= area.x and x < area.x + area.w
        and y >= area.y and y < area.y + area.h then
        if board.disarm_reset then board:disarm_reset() end
        self.parser_drag = {board=board, dx=x-area.x, dy=y-area.y}
        return true
    end
end

function Overlay:clamp_parser_position(x, y, area)
    local info = windower.get_windower_settings()
    return math.max(0, math.min(x, (info.ui_x_res or 1920) - area.w)),
        math.max(0, math.min(y, (info.ui_y_res or 1080) - area.h))
end

-- Mouse kinds: 0 move, 1 left down, 2 left up. True keeps the event from the game. A release is only
-- kept when the press was ours, or a camera drag ending over a box would never end.
function Overlay:mouse(kind, x, y, blocked)
    local drag = self.drag
    if drag and kind == 1 then self.drag, drag = nil, nil end   -- the last release never arrived
    if drag then
        local spot = self.positions[drag.box]
        local area = self.boxes[drag.box]
        if not spot or not area or spot.player ~= drag.player then self.drag = nil; return kind == 2 end
        if kind == 0 then
            local info = windower.get_windower_settings()
            local left, top = area.spot_x - area.x, area.spot_y - area.y
            spot.x = left + math.max(0, math.min(x - drag.dx - left, (info.ui_x_res or 1920) - area.width))
            spot.y = top + math.max(0, math.min(y - drag.dy - top, (info.ui_y_res or 1080) - area.height))
            spot.saved, drag.moved, self.next_frame = true, true, 0
        elseif kind == 2 then
            self.drag = nil
            if drag.moved then self:save_spot(drag.box, spot.player, spot.x, spot.y) end
        end
        return kind == 0 or kind == 2
    end
    if blocked or kind ~= 1 then return end
    for box, area in pairs(self.boxes) do
        if area.screen.count > 0 and x >= area.x and x < area.x + area.width
            and y >= area.y and y < area.y + area.height then
            self.drag = {box = box, dx = x - area.spot_x, dy = y - area.spot_y, player = self.positions[box].player}
            return true
        end
    end
end

function Overlay:hide()
    if self.stats_host then self.stats_host:hide() end
    self:stop_glow()
    if self.screen and self.screen.count > 0 then self.screen:hide() end
    if self.chain_screen and self.chain_screen.count > 0 then self.chain_screen:hide() end
    self:hide_info()
    if self.player_screen and self.player_screen.count > 0 then self.player_screen:hide() end
    if self.party_screen and self.party_screen.count > 0 then self.party_screen:hide() end
end

local party_layouts = {stacked=true, wide=true, numbers=true}
local party_styles = {glass='hex', match='bar', crystal='diamond', brass='gear', rune='rune',
    tactician='chevron', nobox='bar'}
local party_symbols = {auto=true, hex=true, diamond=true, gear=true, rune=true, chevron=true, bar=true}
local old_party_designs = {
    game={layout='numbers', style='glass', chat2=true, tp_symbol='hex'},
    deck={layout='stacked', style='glass', chat2=true, tp_symbol='hex'},
    stacked={layout='wide', style='glass', chat2=true, tp_symbol='hex'},
}

function Overlay:party_design(settings)
    return self.party_bars or old_party_designs[settings.look] or old_party_designs.game
end

function Overlay:apply_party_bars(layout, style, snap, casting, chat2, symbol)
    symbol = symbol or 'auto'
    if not party_layouts[layout] or not party_styles[style] or not party_symbols[symbol]
        or not integer(snap, 0, 1) or not integer(casting, 0, 1) or not integer(chat2, 0, 1) then return end
    local wire = table.concat({layout, style, snap, casting, chat2, symbol}, '|')
    if self.party_bars_wire == wire then return wire end
    self.party_bars_wire = wire
    self.party_bars = {layout=layout, style=style,
        snap=snap == '1' and style ~= 'nobox' and layout ~= 'numbers',
        casting=casting == '1' and layout ~= 'numbers', chat2=chat2 == '1',
        tp_symbol=symbol == 'auto' and party_styles[style] or symbol}
    if not self.party_bars.casting then self.party_casts = nil end
    self.next_frame = 0
    return wire
end

function Overlay:configure_party_bars(...)
    local wire = self:apply_party_bars(...)
    if not wire or wire == self.party_bars_saved or not self.data then return end
    if not windower.dir_exists(self.data) then windower.create_dir(self.data) end
    local file = io.open(self.data .. 'party-bars.txt', 'w')
    if file then
        local written = file:write(wire .. '\n')
        if file:close() and written then self.party_bars_saved = wire end
    end
end

function Overlay:configure_party_extras(jobs, buffs, maximum, side, set, tile, theme, directory, entries)
    local cap = integer(maximum, 4, 32)
    if not cap or not integer(jobs, 0, 1) or not integer(buffs, 0, 1)
        or (side ~= 'auto' and side ~= 'left' and side ~= 'right') then return end
    if set then
        if (set ~= 'artifact' and set ~= 'relic' and set ~= 'empyrean') or not integer(tile, 0, 1)
            or (theme ~= 'party' and not self.themes[theme]) then return end
        if directory ~= '-' and not directory:match('^%a:/') and directory:sub(1, 2) ~= '//' then return end
    end
    local previous = self.party_extras or {}
    if previous.jobs == (jobs == '1') and previous.buffs == (buffs == '1')
        and previous.max == cap and previous.side == side and previous.set == set
        and previous.tile == (tile == '1') and previous.theme == theme
        and previous.directory == directory and previous.entries == entries then return end
    local headpieces = {}
    if jobs == '1' and directory and directory ~= '-' then
        for job, id in entries:gmatch('(%u%u%u):(%d+)') do
            if integer(id, 1, 65535) then
                local path = directory .. '/' .. id .. '.png'
                if windower.file_exists(path) then headpieces[job] = path end
            end
        end
    end
    self.party_extras = {jobs=jobs == '1', buffs=buffs == '1', max=cap, side=side,
        set=set, tile=tile == '1', theme=theme, directory=directory, entries=entries, headpieces=headpieces}
    if previous.buffs and buffs == '0' then self.party_roster = nil end
    self.next_frame = 0
end

function Overlay:party_options()
    local party = self.small_addons and self.small_addons.settings.party
    local options = self.party_extras
    if party and party.enabled and options and (options.jobs or options.buffs) then return options end
end

-- The target bar shows party members' own buffs, so it needs the party's buff list even with party bars off.
function Overlay:target_wants_buffs()
    return self.settings.enabled and self.settings.everyone
end

function Overlay:party_reader()
    self.PartyState = self.PartyState or assert(loadfile(self.root .. 'party_state.lua'))()
    return self.PartyState
end

-- The game names a member's job on a join, a zone or an HP change, not on an addon reload. Keep what it said:
-- in memory when the roster starts over, and in a small file while the addon reloads.
local jobs_age = 120
function Overlay:party_jobs_path()
    local player = self.ffxi.get_player and self.ffxi.get_player()
    return player and player.name and self.data and self.data .. 'party-jobs-' .. player.name .. '.txt'
end

function Overlay:new_party_roster()
    if not self.party_known then
        self.party_known = {}
        local path = self:party_jobs_path()
        local file = path and io.open(path, 'r')
        if file then
            local age = os.time() - (tonumber(file:read('*l')) or 0)
            if age >= 0 and age <= jobs_age then
                for line in file:lines() do
                    local key, job, sub = line:match('^([^|]+)|(%d+)|(%d*)$')
                    if key then self.party_known[tonumber(key) or key] = {job=tonumber(job), sub=tonumber(sub)} end
                end
            end
            file:close()
        end
    end
    return self:party_reader().new(self.party_known)
end

function Overlay:save_party_jobs()
    if not self.party_known or not next(self.party_known) then return end
    local path = self:party_jobs_path()
    if not path then return end
    if not windower.dir_exists(self.data) then windower.create_dir(self.data) end
    local file = io.open(path, 'w')
    if not file then return end
    file:write(os.time(), '\n')
    for key, told in pairs(self.party_known) do
        file:write(key, '|', told.job, '|', told.sub or '', '\n')
    end
    file:close()
end

function Overlay:party_incoming(id, data)
    if id == 0x00A or id == 0x00B then
        self.party_roster, self.party_casts = nil, nil
        return
    end
    if id ~= 0x0DD and id ~= 0x0DF and id ~= 0x076 then return end
    local options = self:party_options()
    local host = self.stats_host
    local estimate = host and host.casters and host.estimate
    local on_target = id == 0x076 and self:target_wants_buffs()
    local display = on_target or options and (options.buffs or id ~= 0x076)
    if not estimate and not display then return end
    local reader = self:party_reader()
    local update = reader.decode(id, data, id ~= 0x076 and require('packets').parse or nil)
    if not update then return end
    if estimate then estimate:party_update(update) end
    if display then
        local info = self.ffxi.get_info()
        if not info or not info.logged_in then return end
        self.party_roster = self.party_roster or self:new_party_roster()
        self.party_roster:sync(self.ffxi.get_party() or {}, info.zone)
        self.party_roster:update(update, info.zone, on_target or options and options.buffs)
    end
end

function Overlay:frame(layout_active)
    local info_settings = self.small_addons and self.small_addons.settings
    local show_info = info_settings and info_settings.info
        and (info_settings.zone or info_settings.speed or info_settings.distance)
    if not show_info and self.info_screens and (self.zone_started or next(self.info_screens)) then
        self:drop_info()
        self.zone_started = nil
    end
    local bars = info_settings and info_settings.player
    local show_player = bars and bars.enabled
    local party = info_settings and info_settings.party
    local show_party = party and party.enabled
    if not self:party_options() and not self:target_wants_buffs() then self.party_roster = nil end
    if not show_party or not self:party_design(party).casting then self.party_casts = nil end
    if not show_party and self.party_screen then
        self.party_screen:destroy()
        self.party_screen, self.boxes.party = nil, nil
    end
    if not show_player and self.player_screen then
        self.player_screen:destroy()
        self.player_screen, self.player_state, self.player_profile = nil, nil, nil
    end
    if not self.settings.enabled and not self.settings.skillchain and not show_info and not show_player and not show_party then return end
    if self.hidden or layout_active then self:hide() end
    local now = self.clock()
    if now < self.next_frame then return end
    self.next_frame = now + 0.05
    local player, info = self.ffxi.get_player(), self.ffxi.get_info()
    if not player or not info or not info.logged_in then
        self.party_casts = nil
        self:hide()
        return
    end
    if self.settings.skillchain then
        self:start_skillchain()
        self.chain_state:publish(player, info.zone, now)
        if not self.hidden and not layout_active then self:frame_skillchain(player, now, info.menu_open) end
    end
    if self.settings.enabled and not self.hidden and not layout_active then
        self:frame_target(player, info, now)
    end
    if show_player and not self.hidden and not layout_active and player.status ~= 4 then
        self:frame_player(player, now, bars)
    elseif self.player_screen and self.player_screen.count > 0 then
        self.player_screen:hide()
    end
    if show_party and not self.hidden and not layout_active and player.status ~= 4 then
        self:frame_party(player,info,now,party)
    elseif self.party_screen and self.party_screen.count > 0 then
        self.party_screen:hide()
    end
    if show_info then
        self.zone_started = self.zone_started or now
        if not self.hidden and not layout_active then self:frame_info(player, now, info_settings) end
    end
    -- A new text can only be measured once it has been drawn. Finish placing it on the very next draw.
    for _, screen in pairs{self.screen or false, self.chain_screen or false,
            self.player_screen or false, self.party_screen or false} do
        if screen and screen.count > 0 and screen.restless then self.next_frame = 0 end
    end
end

function Overlay:configure_info_pills(line)
    local separate = parse_info_pills(line)
    if not separate then return end
    local current = self.info_separate
    if separate.zone ~= current.zone or separate.speed ~= current.speed or separate.distance ~= current.distance then
        self.info_separate = separate
        self.next_frame = 0
    end
    if line == self.info_pills_saved then return end
    if not windower.dir_exists(self.data) then windower.create_dir(self.data) end
    local file = io.open(self.data .. 'info-pills.txt', 'w')
    if file then
        local written = file:write(line .. '\n')
        if file:close() and written then self.info_pills_saved = line end
    end
end

function Overlay:configure_overlay_sizes(line, loading)
    if line ~= self.overlay_sizes_wire then
        local info, player, party, target, skillchain
        if line then
            local i, p, t, e, s = line:match('^overlaysizes,(%d+),(%d+),(%d+),(%d+),(%d+)$')
            if i then
                info, player, party = integer(i, 30, 350), integer(p, 30, 350), integer(t, 30, 350)
                target, skillchain = integer(e, 30, 350), integer(s, 30, 350)
                if not (info and player and party and target and skillchain) then return end
            else
                i, p, t = line:match('^overlaysizes,(%d+),(%d+),(%d+)$')
                info, player, party = integer(i, 70, 150), integer(p, 70, 150), integer(t, 70, 150)
                if not (info or i == '0') or not (player or p == '0') or not (party or t == '0') then return end
            end
        end
        self.info_scale = info and info/100
        self.player_scale = player and player/100
        self.party_scale = party and party/100
        self.target_scale = target and target/100
        self.skillchain_scale = skillchain and skillchain/100
        self.overlay_sizes_wire, self.next_frame = line, 0
    end
    if loading then
        self.overlay_sizes_saved = line
    elseif line and line ~= self.overlay_sizes_saved and self.data then
        if not windower.dir_exists(self.data) then windower.create_dir(self.data) end
        local file = io.open(self.data .. 'overlay-sizes.txt', 'w')
        if file then
            local written = file:write(line .. '\n')
            if file:close() and written then self.overlay_sizes_saved = line end
        end
    end
end

function Overlay:hide_info()
    for _, layer in pairs(self.info_screens) do
        if layer.count > 0 then layer:hide() end
    end
end

function Overlay:drop_info()
    for box, layer in pairs(self.info_screens) do
        layer:destroy()
        self.info_screens[box], self.boxes[box] = nil, nil
    end
end

function Overlay:has_info_pills(settings)
    local split = self.info_separate
    return settings and settings.info and ((settings.zone and split.zone) or (settings.speed and split.speed)
        or (settings.distance and split.distance))
end

function Overlay:info_cells(settings, now)
    self.info_view = self.info_view or assert(loadfile(self.root .. 'info_view.lua'))()
    return self.info_view.read(self.ffxi, settings, now - (self.zone_started or now))
end

function Overlay:info_bounds(slot, index, cells, player, now, settings, screen)
    local width, height = self.info_view.size(cells, settings.look, self.info_scale or self.settings.scale)
    local y = 510
    if index > 1 then
        y = math.min(y, (screen.ui_y_res or 1080) - height) - (index - 1) * (height + 4)
    end
    local x, top = self:position(slot.box, player, now, width, height, y, nil, nil, nil, screen)
    return x, top, width, height
end

function Overlay:draw_info(box, cells, settings, x, y, width, height)
    local layer = self.info_screens[box]
    if not layer then
        layer = self.pieces.new(self.root, require('images'), require('texts'))
        self.info_screens[box] = layer
    end
    local font = self:font_override('info')
    local theme = self.themes[settings.theme] or self.themes[self.settings.theme]
    local scale, see = self.info_scale or self.settings.scale, self.settings.see_through
    local prev = layer.info_frame
    if layer.count > 0 and not layer.restless and layer.catcher.cell_w and prev and prev.x == x and prev.y == y
        and prev.look == settings.look and prev.scale == scale and prev.see == see
        and prev.theme == theme and prev.font == font and self.info_view.same_cells(prev.cells, cells) then return end
    layer.font_override = font
    self.info_view.draw(layer, cells, x, y, theme, scale, see, settings.look)
    self:track(box, layer, x, y, width, height)
    layer.info_frame = {cells=cells,x=x,y=y,look=settings.look,scale=scale,see=see,theme=theme,font=font}
    if layer.restless then self.next_frame = 0 end
end

function Overlay:frame_info(player, now, settings)
    local cells = self:info_cells(settings, now)
    local groups = self:has_info_pills(settings) and self.info_view.split(cells, self.info_separate)
    local screen = windower.get_windower_settings()
    for index, slot in ipairs(info_slots) do
        local group = groups and groups[slot.reading] or (not groups and index == 1 and cells)
        if group and #group > 0 then
            self:draw_info(slot.box, group, settings, self:info_bounds(slot, index, group, player, now, settings, screen))
        else
            local layer = self.info_screens[slot.box]
            if layer then
                layer:destroy()
                self.info_screens[slot.box], self.boxes[slot.box] = nil, nil
            end
        end
    end
end

function Overlay:info_layout_items(items)
    local settings = self.small_addons and self.small_addons.settings
    if not settings or not settings.info or not (settings.zone or settings.speed or settings.distance) then return end
    local player = self.ffxi.get_player()
    if not player then return end
    local now, screen = self.clock(), windower.get_windower_settings()
    local cells = self:info_cells(settings, now)
    local groups = self.info_view.split(cells, self.info_separate)
    for index, slot in ipairs(info_slots) do
        local group = groups[slot.reading]
        if group and #group > 0 then
            local x,y,w,h = self:info_bounds(slot, index, group, player, now, settings, screen)
            items[#items+1] = {id='nexus.' .. slot.box,label=slot.label,x=x,y=y,w=w,h=h,
                info_box=slot.box,player=player.name}
        end
    end
    return true
end

function Overlay:move_info(item, x, y)
    local player = self.ffxi.get_player()
    if not player or player.name ~= item.player then return end
    x,y = self:clamp_parser_position(x, y, item)
    self:save_spot(item.info_box, item.player, x, y)
    self.positions[item.info_box], self.next_frame = nil, 0
end

function Overlay:ensure_player_profile(player)
    if self.player_profile and self.player_profile.name == player.name then return self.player_profile end
    self.player_import = self.player_import or assert(loadfile(self.root .. 'player_settings.lua'))()
    local addons = self.root .. '../../'
    local ok_xml, xml_lib = pcall(require, 'xml')
    if ok_xml and xml_lib then
        self.player_profile = self.player_import.load(self.data, addons, player.name,
            xml_lib, windower.dir_exists, function(path)
                if not windower.dir_exists(path) then windower.create_dir(path) end
            end)
    else
        self.player_profile = {look = 'framed'}
    end
    self.player_profile.name = player.name
    return self.player_profile
end

function Overlay:resolve_enemy_look(player, with_theme)
    local look = self.settings.enemy_look or 'panel'
    if look ~= 'same' then return look end
    local bars = self.small_addons and self.small_addons.settings.player
    local p_look = bars and bars.look or 'saved'
    if p_look == 'saved' then
        local profile = player and self:ensure_player_profile(player)
        p_look = profile and profile.look or 'framed'
    end
    look = 'framed'
    if p_look == 'ffxi' or p_look == 'ffxiv' or p_look == 'ffxiv-legacy' or p_look == 'framed' then
        look = p_look
    end
    if not with_theme then return look end
    local theme = bars and bars.theme or 'global'
    if p_look ~= 'framed' and self.bar_materials[theme] then theme = 'global' end
    return look, theme
end

function Overlay:frame_player(player, now, settings)
    if not self.player_view then
        self.player_view = assert(loadfile(self.root .. 'player_view.lua'))()
        self.player_import = self.player_import or assert(loadfile(self.root .. 'player_settings.lua'))()
        self.player_state_type = assert(loadfile(self.root .. 'player_state.lua'))()
    end
    if not self.player_profile or self.player_profile.name ~= player.name or not self.player_state then
        self:ensure_player_profile(player)
        self.player_state = self.player_state_type.new(self.ffxi)
    end
    local legacy, view = self.player_profile, self.player_view
    local design = view.resolve(settings, legacy)
    local pet = self.player_state:read_pet(player)
    if pet then
        local details = design.details == 'show' or (design.details == 'saved' and legacy.extras)
        pet.line = details and self.player_state:job_line(pet, player, legacy.charge) or nil
    end
    local material = self.bar_materials[design.theme]
    local theme = material or self.themes[design.theme] or self.themes[self.settings.theme]
    local s = self.player_scale or self.settings.scale
    local screen = windower.get_windower_settings()
    local width, height = view.size(design.look, design.compact)
    local down = design.down or self.player_import.classic[design.look] or self.player_import.classic[design.pet_look]
    local is_classic = self.player_import.classic[design.look]
    local pet_scale = s * legacy.pet_size
    local pet_width, pet_h = view.size(design.pet_look, design.pet_compact, true)
    pet_width, pet_h = pet_width * pet_scale, pet_h * pet_scale
    local default_x = is_classic and ((screen.ui_x_res or 1920) - width*s)/2 + legacy.x or 24
    local offset = pet and (pet_h + 3*s) or 0
    local above = pet and not down and math.max(0, offset - legacy.pet_y) or 0
    local below = pet and down and math.max(0, offset + legacy.pet_y) or 0
    local default_y = is_classic and ((screen.ui_y_res or 1080) - 60 + legacy.y) or 565
    local x,y = self:position('player',player,now,width*s,height*s,default_y,default_x,above,below,screen)
    self.player_screen = self.player_screen or self.pieces.new(self.root,require('images'),require('texts'))
    self.player_screen.font_override = self:font_override('player')
    local layer = self.player_screen
    local left, top, right, bottom = x, y, x + width*s, y + height*s
    layer:begin(theme,s,self.settings.see_through)
    view.draw(layer,player.vitals or player,x,y,theme,s,self.settings.see_through,
        design.look,design.compact,legacy,self.player_import.geometry,false,material)
    if pet then
        local px = math.max(0, math.min(x+(width*s-pet_width)/2+legacy.pet_x,(screen.ui_x_res or 1920)-pet_width))
        local py = down and y+(height+3)*s or y-offset
        py = math.max(0, math.min(py+legacy.pet_y, (screen.ui_y_res or 1080)-pet_h))
        layer.scale = pet_scale
        view.draw(layer,pet,px,py,theme,pet_scale,self.settings.see_through,
            design.pet_look,design.pet_compact,legacy,self.player_import.geometry,true,
            design.pet_look == 'framed' and material)
        left, top = math.min(left, px), math.min(top, py)
        right, bottom = math.max(right, px + pet_width), math.max(bottom, py + pet_h)
    end
    layer:finish()
    self:track('player', layer, left, top, right - left, bottom - top, x, y)
end

local game_party_theme = {
    panel={24,27,34}, header={36,40,48}, edge={182,190,204}, text={246,248,255},
    muted={176,184,198}, outline={6,8,12}, track={44,48,58}, alpha=255,
}
local party_materials = {crystal='crystal',brass='brass',rune='runestone'}

function Overlay:frame_party(player, info, now, settings)
    local view = self.party_view or assert(loadfile(self.root .. 'party_view.lua'))()
    self.party_view = view
    self.party_screen = self.party_screen or self.pieces.new(self.root,require('images'),require('texts'))
    local layer, design = self.party_screen, self:party_design(settings)
    local native = design.layout == 'numbers'
    local pinned = native or design.snap
    local scale = design.snap and 1 or view.extras_scale(native and 'game' or 'panel',self.party_scale or self.settings.scale)
    local font = design.snap and 'Segoe UI' or self:font_override('party')
    local extras = self:party_options()
    if extras then self.party_roster = self.party_roster or self:new_party_roster() end
    local casts = design.casting and self.party_casts or nil
    local data = view.read(self.ffxi,info.zone,native,native,self.res and self.res.jobs,
        extras and self.party_roster,player,extras,design,casts,now,self.res and self.res.zones)
    if casts then
        local live = {}
        for _, member in ipairs(data.members) do
            if member.cast then live[member.id] = true end
        end
        for id in pairs(casts) do if not live[id] then casts[id] = nil end end
    end
    local theme = self.themes.nexus or self.themes[self.settings.theme]
    if native or design.style == 'glass' or design.style == 'nobox' then
        theme = self.themes[settings.theme] or self.themes[self.settings.theme] or theme
    elseif design.style == 'match' then
        theme = game_party_theme
    elseif design.style == 'tactician' then
        theme = self.themes.vanadiel or theme
    elseif party_materials[design.style] then
        theme = self.bar_materials[party_materials[design.style]] or theme
    end
    local screen = windower.get_windower_settings()
    local metrics = view.game_metrics(screen)
    local sw, sh = metrics.ui_w, metrics.ui_h
    local x,y,spot_x,geo = 0,0,0,nil
    local prev = layer.party_frame
    local widths = prev and prev.font == font and prev.scale == scale
        and prev.player == player.name and prev.widths or {}
    if not native then
        geo = view.panel_geometry(data,design,scale,extras and extras.jobs,widths)
        if pinned then
            x,y = sw-15-geo.w,sh-15-geo.h
        else
            spot_x,y = self:position('party',player,now,geo.base,geo.h,115,24,nil,nil,screen)
            x = math.floor(math.max(geo.overhang+20*scale,spot_x+geo.base-geo.w))
            x = math.min(x,math.max(0,sw-geo.w))
            y = math.floor(y)
        end
        -- See-through over the game's own party list makes both hard to read.
        geo.solid = pinned or view.over_game_list(data,x-geo.overhang,y,geo.w+geo.overhang,geo.h,sw,sh)
    end
    local solid = geo and geo.solid or false
    local see = solid and 0 or self.settings.see_through
    local w,h = geo and geo.w, geo and geo.h
    if layer.count > 0 and not layer.restless and (pinned or (layer.catcher and layer.catcher.cell_w))
        and prev and prev.x == x and prev.y == y and prev.sw == sw and prev.sh == sh
        and prev.w == w and prev.h == h and prev.player == player.name and prev.design == design
        and prev.scale == scale and prev.see == see and prev.solid == solid and prev.theme == theme and prev.font == font
        and prev.extras == extras and view.same_rows(prev.data,data) then
        if casts then view.update_progress(layer,now) end
        return
    end
    layer.font_override = font
    layer:begin(theme,scale,see)
    if solid then layer.alpha = 255 end
    if layer.reserve and (not prev or prev.design ~= design or prev.extras ~= extras) then
        local images, texts = native and 0 or view.panel_images, native and 19 or 28
        if extras and extras.jobs then
            images = images + (native and (next(extras.headpieces or {}) and 288 or 18) or 18)
            texts = texts + (native and 18 or 6)
        end
        if design.casting then images,texts = images+18,texts+6 end
        if extras and extras.buffs then
            local cap = extras.max
            if design.snap and design.chat2 then
                cap = math.min(cap,math.max(0,math.floor((view.chat2_room(sw)-15-geo.base-geo.overhang-20)/16)))
            end
            images = images + 6*(native and cap or 2*cap+2)
            texts = texts + 6*(native and cap+1 or 1)
        end
        layer:reserve(images,texts)
    end
    local function job_path(job)
        local headpiece = extras.headpieces and extras.headpieces[job]
        if headpiece then return headpiece,true end
        self.party_job_paths = self.party_job_paths or {}
        local path = self.party_job_paths[job]
        if path == nil then
            path = self.root .. 'art/jobs/' .. job .. '.png'
            path = windower.file_exists(path) and path or false
            self.party_job_paths[job] = path
        end
        return path
    end
    local function icon(id)
        self:load_icons()
        return self:icon(id)
    end
    local tile_theme = extras and self.themes[extras.theme] or theme
    layer.party_progress = {}
    if native then
        view.game_draw(layer,data,sw,sh,theme,scale,screen)
        if extras then view.draw_extras(layer,data,x,y,sw,sh,theme,scale,'game',extras,job_path,icon,nil,tile_theme) end
    else
        view.panel_draw(layer,data,x,y,geo,design,scale,widths,sw,sh)
        local harmful = extras and extras.buffs and self:party_reader().harmful
        if casts then view.advance_progress_clock(layer,now) end
        view.panel_extras(layer,data,x,y,geo,design,scale,sw,extras,job_path,icon,harmful,tile_theme)
    end
    if pinned then
        self.boxes.party = nil
        if self.drag and self.drag.box == 'party' then self.drag = nil end
        layer:drop_catcher()
    else
        self:track('party',layer,x-geo.overhang,y,w+geo.overhang,h,spot_x,y)
    end
    layer:finish()
    layer.party_frame = {data=data,x=x,y=y,w=w,h=h,sw=sw,sh=sh,player=player.name,design=design,
        scale=scale,see=see,solid=solid,theme=theme,font=font,extras=extras,widths=widths}
end

function Overlay:frame_skillchain(player, now, menu_open)
    local data = self.chain_state:read(player, now, menu_open)
    if not data then
        self:stop_glow()
        if self.chain_screen and self.chain_screen.count > 0 then self.chain_screen:hide() end
        return
    end
    local chain, phase = data.chain, data.phase
    local burst, mage = data.burst, mages[player.main_job]
    local function play(cue, started)
        if self.burst[cue] and windower.play_sound and now - started <= .30 then
            pcall(windower.play_sound, self.root .. 'burst/' .. cue .. '.wav')
        end
    end
    if burst and not chain.burst_seen and burst.remaining > 0 and (mage or phase == 'BURST') then
        chain.burst_seen = true
        play('burst', burst.started)
    end
    if phase ~= chain.seen_phase then
        chain.seen_phase = phase
        if phase == 'GO!' and data.remaining > 0 then play('go', data.started) end
    end
    -- On a mage job the burst takes over the box from the moment the skillchain lands. Whether the chain
    -- can go on (WAIT or GO!) moves down beside the weapon skills.
    local hero = burst and mage and self.burst.look ~= 'off' and #data.elements > 0
    if hero and (phase == 'BURST' or burst.remaining > 0) then
        if phase ~= 'BURST' then data.next = {phase=phase, seconds=data.seconds} end
        data.phase, data.seconds, data.fill = 'BURST', math.ceil(burst.remaining), burst.fill
        data.remaining = burst.remaining
    end
    self:make_chain_box(mage)
    if self.glow and (not hero or self.glow_chain ~= chain) then self:stop_glow() end
    -- Only the older wire expresses the box size as a multiplier of the shared size.
    local size = self.skillchain_scale or self.settings.scale * self.settings.skillchain_size
    data.scale, data.see_through = size, self.settings.see_through
    local height = self.chain_view.height(#data.rows)
    data.x, data.y = self:position('skillchain', player, now, self.chain_view.width * size,
        height * size, 280)
    if hero and not self.glow and burst.remaining > 0 then
        self.glow, self.glow_chain = self.glow_pool, chain
        self.glow:start(data.elements, burst.started, burst.ends)
    end
    if self.glow then
        if burst.remaining > 0 or self.burst.motion and now < burst.ends + .30 then
            self.glow:update(now, data.x, data.y, self.chain_view.width, height, size, self.burst.size)
        else
            self.glow:hide()
        end
        data.hero, data.glyphs = true, self.glow.glyphs
    end
    data.theme = self.themes[self.settings.skillchain_theme] or self.themes[self.settings.theme]
    self.chain_view.draw(self.chain_screen, data)
    self:track('skillchain', self.chain_screen, data.x, data.y, math.floor(self.chain_view.width * size),
        math.floor(height * size))
end

-- The game tells you the buffs of yourself and of party members in your zone, and of nobody else: not the rest
-- of an alliance, other players, or trusts. For them, and until the game has sent a member's list, show nothing.
local nothing = {}
function Overlay:player_buffs(target, player, info)
    if target.hpp == 0 then return nothing, nothing end
    local party = self.ffxi.get_party() or {}
    local own, member = target.id == player.id and player or nil, nil
    for slot = 0, 5 do
        local row = party['p' .. slot]
        if row and row.mob and row.mob.id == target.id and row.zone == info.zone then member = row end
    end
    if not own and not member then return nothing, nothing end
    self.party_roster = self.party_roster or self:new_party_roster()
    self.party_roster:sync(party, info.zone)
    local list = self.party_roster:member_buffs(member or player, own)
    if not list then return nothing, nothing end
    local rows = self.target_buffs
    if not rows or rows.list ~= list then
        rows = {list=list, good={}, bad={}}
        local harmful = self:party_reader().harmful
        for _, id in ipairs(list) do
            local row = harmful(id) and rows.bad or rows.good
            row[#row+1] = id
        end
        self.target_buffs = rows
    end
    return rows.good, rows.bad
end

function Overlay:frame_target(player, info, now)
    -- The sub-target comes first, then the target, then a battle target that is still alive.
    self:start_target()
    local members, pets = self.state:party()
    local target, enemy
    for _, which in ipairs{'st', 't', 'bt'} do
        local mob = not target and self.ffxi.get_mob_by_target(which)
        if mob then
            local hostile = self.State.is_enemy(mob, pets)
            if hostile and (which ~= 'bt' or (mob.hpp or 0) > 0)
                or not hostile and which ~= 'bt' and self.settings.everyone then
                target, enemy = mob, hostile
            end
        end
    end
    if not target or not target.hpp or (info.menu_open and self.settings.hide_in_menus) then
        if self.screen and self.screen.count > 0 then self.screen:hide() end
        self.target_id = nil
        return
    end
    if not self.screen then self.screen = self.pieces.new(self.root, require('images'), require('texts')) end
    self.screen.font_override = self:font_override('target')
    self:load_icons()
    if enemy and self.settings.check and target.hpp > 0 and not info.chat_open then
        self.state:check(target, function(mob)
            local packets = require('packets')
            packets.inject(packets.new('outgoing', 0x0DD, {
                ['Target'] = mob.id, ['Target Index'] = mob.index, ['Check Type'] = 0,
            }))
        end)
    end
    local hp = target.hpp
    if self.target_id ~= target.id then
        self.target_id, self.last_hp, self.drop_at = target.id, hp, nil
    elseif hp < self.last_hp then
        self.drop_at, self.drop_from = now, self.last_hp
    elseif hp > self.last_hp then
        self.drop_at = nil
    end
    self.last_hp = hp
    local fade = self.drop_at and math.max(0, 1 - (now - self.drop_at) / 0.85) or 0
    local level, victim, cast, buffs, debuffs, labels
    if enemy then
        local settings = self.small_addons and self.small_addons.settings
        level, victim, cast, buffs, debuffs, labels = self.state:read(target, pets,
            not settings or settings.enemy_bar_debuff_timers ~= false)
    else
        buffs, debuffs = self:player_buffs(target, player, info)
    end
    local look, player_theme = self:resolve_enemy_look(player, true)
    local override = player_theme or self.settings.override
    local material = look == 'framed' and self.bar_materials[override] or nil
    local theme = material or self.themes[override] or self.themes[self.settings.theme]
    local width, height, x, y = self.view.draw(self.screen, {theme = theme, material = material,
        look = look, box = self.settings.boxes.enemy, always_red = self.settings.enemy_always_red,
        hp_length = self.settings.enemy_hp_length, scale = self.target_scale or self.settings.scale,
        see_through = self.settings.see_through, target = target,
        claim = self.State.claim(target, members), enemy = enemy, level = level, victim = victim,
        player_id = player.id, cast = cast, now = now,
        trail = self.drop_from and hp + (self.drop_from - hp) * fade or hp, fade = math.floor(fade * 165),
        buffs = buffs, debuffs = debuffs, debuff_labels = labels, wrap = not enemy, icon = function(id) return self:icon(id) end},
        self, player)
    self:track('target', self.screen, x, y, width, height)
end

return Overlay
