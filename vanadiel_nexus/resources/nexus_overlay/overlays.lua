-- Nexus overlay settings, visibility, and window lifecycle.
local Overlay = {}
Overlay.__index = Overlay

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

function Overlay:decode(parts)
    if (#parts ~= 7 and #parts ~= 9 and #parts ~= 11) or not integer(parts[1], 0, 1) or not integer(parts[2], 0, 1)
        or not self.themes[parts[3]] or (parts[4] ~= 'global' and not self.themes[parts[4]])
        or not integer(parts[5], 80, 150) or not integer(parts[6], 0, 60) then return end
    local key = integer(parts[7], 0, 255)
    if not key or (key ~= 0 and not self.keys[key]) then return end
    local skillchain_theme = parts[9] or 'global'
    if #parts >= 9 and (not integer(parts[8], 0, 1)
        or (skillchain_theme ~= 'global' and not self.themes[skillchain_theme])) then return end
    if #parts == 11 and (not integer(parts[10], 0, 1) or not integer(parts[11], 0, 1)) then return end
    return {everyone = parts[10] ~= '0', hide_in_menus = parts[11] == '1', skillchain = parts[8] == '1', skillchain_theme = skillchain_theme, enabled = parts[1] == '1', check = parts[2] == '1', theme = parts[3], override = parts[4],
        scale = tonumber(parts[5]) / 100, see_through = tonumber(parts[6]), key = key}
end

function Overlay.new(path, resources, clock)
    local self = setmetatable({root = path .. 'nexus_overlay/', data = path .. 'data/',
        ffxi = windower.ffxi, clock = clock, res = resources, themes = {}, keys = {}, next_frame = 0,
        positions = {}, boxes = {}}, Overlay)
    self.pieces = assert(loadfile(self.root .. 'pieces.lua'))()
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
    return self
end

function Overlay:announce(topic, value)
    -- Listen for unhandled command arguments: nexus_overlay, <topic>, on|off.
    windower.send_command('nexus_overlay ' .. topic .. ' ' .. (value and 'on' or 'off'))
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
    if not settings.check and self.state then self.state.pending = {} end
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
            if self.chain_screen then self.chain_screen:destroy() end
            self.chain_state, self.chain_screen = nil, nil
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

function Overlay:reset_target()
    if self.state then self.state:reset() end
    if self.screen then self.screen:hide() end
    self.target_id, self.last_hp, self.drop_at = nil, nil, nil
end

function Overlay:reset()
    self:reset_target()
    if self.chain_state then self.chain_state:reset() end
    if self.chain_screen then self.chain_screen:hide() end
    self.next_frame, self.positions, self.zone_started = 0, {}, nil
    self.drag = nil
    if self.info_screen then self.info_screen:hide() end
end

function Overlay:job_change()
    if self.chain_state then self.chain_state:invalidate_skills() end
end

function Overlay:unload()
    if self.settings.enabled then self:announce('enemy_target_bar', false) end
    if self.settings.skillchain then self:announce('skillchain', false) end
    if self.chain_screen then self.chain_screen:destroy() end
    if self.info_screen then self.info_screen:destroy() end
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
    self.state = self.State.new(self.ffxi, self.res, self.clock)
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

function Overlay:incoming(id, data)
    if id == 0x028 and (self.settings.enabled or self.settings.skillchain) then
        local act = windower.packets.parse_action(data)
        if not act then return end
        if self.settings.enabled then
            self:start_target()
            self.state:action(act)
        end
        if self.settings.skillchain then
            self:start_skillchain()
            self.chain_state:action(act)
        end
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
    if windower.file_exists(dir .. 'ready.txt') then return end
    local extractor = assert(loadfile(self.root .. 'status_icons.lua'))()
    local dat = extractor.find_dat()
    if dat then
        if not windower.dir_exists(self.data) then windower.create_dir(self.data) end
        if not windower.dir_exists(dir) then windower.create_dir(dir) end
        local count = extractor.extract(dat, dir)
        if count and count > 0 then
            local marker = io.open(dir .. 'ready.txt', 'w')
            if marker then marker:write('1\n'); marker:close() end
            return
        end
    end
    windower.add_to_chat(167, '[Nexus] Could not read status icons from your game folder.')
end

function Overlay:icon(id)
    if self.icon_paths[id] == nil then
        local path = self.icon_dir .. id .. '.png'
        self.icon_paths[id] = windower.file_exists(path) and path or false
    end
    return self.icon_paths[id]
end

function Overlay:position(box, player, now, width, height, default_y)
    local cached = self.positions[box]
    local dragging = self.drag and self.drag.box == box and cached and cached.player == player.name
    if not dragging and (not cached or now >= cached.next_read or cached.player ~= player.name) then
        local line = read_line(self.data .. box .. '-position-' .. player.name .. '.lua')
        local x, y
        if line then x, y = line:match('x%s*=%s*(-?[%d.]+)%s*,%s*y%s*=%s*(-?[%d.]+)') end
        cached = {x=tonumber(x) or 24, y=tonumber(y) or default_y, next_read=now + 0.5, player=player.name}
        self.positions[box] = cached
    end
    cached.width, cached.height = width, height
    local info = windower.get_windower_settings()
    return math.max(0, math.min(cached.x, (info.ui_x_res or 1920) - width)),
        math.max(0, math.min(cached.y, (info.ui_y_res or 1080) - height))
end

-- Remember where a box was drawn, so the mouse can find it.
function Overlay:track(box, screen, x, y, width, height)
    self.boxes[box] = {screen = screen, x = x, y = y, width = width, height = height}
    screen:catch_clicks(x, y, width, height)
end

function Overlay:save_position(box)
    local spot = self.positions[box]
    if not spot or not spot.x then return end
    local x, y = math.floor(spot.x + 0.5), math.floor(spot.y + 0.5)
    if not windower.dir_exists(self.data) then windower.create_dir(self.data) end
    local file = io.open(self.data .. box .. '-position-' .. spot.player .. '.lua', 'w')
    if file then
        file:write(string.format('return {x=%d, y=%d}\n', x, y))
        file:close()
    end
    if self.moved then self.moved('nexus.' .. box, x, y) end
end

-- Mouse kinds: 0 move, 1 left down, 2 left up. True keeps the event from the game. A release is only
-- kept when the press was ours, or a camera drag ending over a box would never end.
function Overlay:mouse(kind, x, y, blocked)
    local drag = self.drag
    if drag and kind == 1 then self.drag, drag = nil, nil end   -- the last release never arrived
    if drag then
        local spot = self.positions[drag.box]
        if not spot or spot.player ~= drag.player then self.drag = nil; return kind == 2 end
        if kind == 0 then
            local info = windower.get_windower_settings()
            spot.x = math.max(0, math.min(x - drag.dx, (info.ui_x_res or 1920) - spot.width))
            spot.y = math.max(0, math.min(y - drag.dy, (info.ui_y_res or 1080) - spot.height))
            drag.moved, self.next_frame = true, 0
        elseif kind == 2 then
            self.drag = nil
            if drag.moved then self:save_position(drag.box) end
        end
        return kind == 0 or kind == 2
    end
    if blocked or kind ~= 1 then return end
    for box, area in pairs(self.boxes) do
        if area.screen.count > 0 and x >= area.x and x < area.x + area.width
            and y >= area.y and y < area.y + area.height then
            self.drag = {box = box, dx = x - area.x, dy = y - area.y, player = self.positions[box].player}
            return true
        end
    end
end

function Overlay:hide()
    if self.screen and self.screen.count > 0 then self.screen:hide() end
    if self.chain_screen and self.chain_screen.count > 0 then self.chain_screen:hide() end
    if self.info_screen and self.info_screen.count > 0 then self.info_screen:hide() end
end

function Overlay:frame(layout_active)
    local info_settings = self.small_addons and self.small_addons.settings
    local show_info = info_settings and info_settings.info
        and (info_settings.zone or info_settings.speed or info_settings.distance)
    if not show_info and self.info_screen then
        self.info_screen:destroy()
        self.info_screen, self.zone_started = nil, nil
    end
    if not self.settings.enabled and not self.settings.skillchain and not show_info then return end
    if self.hidden or layout_active then self:hide() end
    local now = self.clock()
    if now < self.next_frame then return end
    self.next_frame = now + 0.05
    local player, info = self.ffxi.get_player(), self.ffxi.get_info()
    if not player or not info or not info.logged_in then self:hide(); return end
    if self.settings.skillchain then
        self:start_skillchain()
        self.chain_state:publish(player, info.zone, now)
        if not self.hidden and not layout_active then self:frame_skillchain(player, now, info.menu_open) end
    end
    if self.settings.enabled and not self.hidden and not layout_active then
        self:frame_target(player, info, now)
    end
    if show_info then
        self.zone_started = self.zone_started or now
        if not self.hidden and not layout_active then self:frame_info(player, now, info_settings) end
    end
end

function Overlay:frame_info(player, now, settings)
    self.info_view = self.info_view or assert(loadfile(self.root .. 'info_view.lua'))()
    self.info_screen = self.info_screen or self.pieces.new(self.root, require('images'), require('texts'))
    local size = math.max(1, self.settings.scale)
    local x, y = self:position('info', player, now, self.info_view.width * size,
        self.info_view.height * size, 510)
    local cells = self.info_view.read(self.ffxi, settings, now - self.zone_started)
    local theme = self.themes[settings.theme] or self.themes[self.settings.theme]
    self.info_view.draw(self.info_screen, cells, x, y, theme, self.settings.scale, self.settings.see_through)
    self:track('info', self.info_screen, x, y, math.floor(self.info_view.width * size),
        math.floor(self.info_view.height * size))
end

function Overlay:frame_skillchain(player, now, menu_open)
    local data = self.chain_state:read(player, now, menu_open)
    if not data then
        if self.chain_screen and self.chain_screen.count > 0 then self.chain_screen:hide() end
        return
    end
    if not self.chain_screen then self.chain_screen = self.pieces.new(self.root, require('images'), require('texts')) end
    data.scale, data.see_through = self.settings.scale, self.settings.see_through
    local size = math.max(1, data.scale)
    data.x, data.y = self:position('skillchain', player, now, self.chain_view.width * size,
        self.chain_view.height(#data.rows) * size, 280)
    data.theme = self.themes[self.settings.skillchain_theme] or self.themes[self.settings.theme]
    self.chain_view.draw(self.chain_screen, data)
    self:track('skillchain', self.chain_screen, data.x, data.y, math.floor(self.chain_view.width * size),
        math.floor(self.chain_view.height(#data.rows) * size))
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
    local level, victim, cast, buffs, debuffs = nil, nil, nil, {}, {}
    if enemy then level, victim, cast, buffs, debuffs = self.state:read(target, pets) end
    local size = math.max(1, self.settings.scale)
    local x, y = self:position('target', player, now, self.view.width * size, 85 + 3 * math.floor(22 * size), 110)
    local theme = self.themes[self.settings.override] or self.themes[self.settings.theme]
    local width, height = self.view.draw(self.screen, {x = x, y = y, theme = theme, scale = self.settings.scale,
        see_through = self.settings.see_through, target = target, claim = self.State.claim(target, members), enemy = enemy,
        level = level, victim = victim, player_id = player.id, cast = cast, now = now,
        trail = self.drop_from and hp + (self.drop_from - hp) * fade or hp, fade = math.floor(fade * 165),
        buffs = buffs, debuffs = debuffs, icon = function(id) return self:icon(id) end})
    self:track('target', self.screen, x, y, width, height)
end

return Overlay
