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

function Overlay:decode(parts)
    if (#parts ~= 7 and #parts ~= 9 and #parts ~= 11 and #parts ~= 12 and #parts ~= 15)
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
    if #parts == 15 and (not enemy_looks[parts[13]] or not integer(parts[14], 0, 1)
        or not integer(parts[15], 0, 1)) then return end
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
    }
end

function Overlay.new(path, resources, clock)
    local self = setmetatable({root = path .. 'nexus_overlay/', data = path .. 'data/',
        ffxi = windower.ffxi, clock = clock, res = resources, themes = {}, bar_materials = {}, keys = {}, next_frame = 0,
        positions = {}, boxes = {}}, Overlay)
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
    for kind, screen in pairs{target = self.screen, skillchain = self.chain_screen, info = self.info_screen,
            player = self.player_screen, party = self.party_screen} do
        screen.font_override = self:font_override(kind)
    end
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
    if self.info_screen then self.info_screen:hide() end
    if self.player_state then self.player_state:reset() end
    if self.player_screen then self.player_screen:hide() end
    if self.party_screen then self.party_screen:hide() end
end

function Overlay:job_change()
    if self.chain_state then self.chain_state:invalidate_skills() end
    if self.player_state then self.player_state:reset() end
end

function Overlay:unload()
    if self.settings.enabled then self:announce('enemy_target_bar', false) end
    if self.settings.skillchain then self:announce('skillchain', false) end
    self:clear_chain_box()
    if self.info_screen then self.info_screen:destroy() end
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
    local bars = self.small_addons and self.small_addons.settings.player
    if bars and bars.enabled and self.player_state and (id == 0x067 or id == 0x068 or id == 0x044) then
        local player = self.ffxi.get_player()
        if player then self.player_state:incoming(id, data, player, require('packets')) end
    end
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

function Overlay:position(box, player, now, width, height, default_y, default_x, above, below)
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
    cached.width, cached.height = width, height
    local info = windower.get_windower_settings()
    return math.max(0, math.min(cached.saved and cached.x or default_x or cached.x, (info.ui_x_res or 1920) - width)),
        math.max(above or 0, math.min(cached.saved and cached.y or default_y, (info.ui_y_res or 1080) - height - (below or 0)))
end

-- Remember where a box was drawn, so the mouse can find it.
-- The saved spot is the corner of the area, unless the box says otherwise (a pet bar above your own).
function Overlay:track(box, screen, x, y, width, height, spot_x, spot_y)
    self.boxes[box] = {screen = screen, x = x, y = y, width = width, height = height,
        spot_x = spot_x or x, spot_y = spot_y or y}
    screen:catch_clicks(x, y, width, height)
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
    self:stop_glow()
    if self.screen and self.screen.count > 0 then self.screen:hide() end
    if self.chain_screen and self.chain_screen.count > 0 then self.chain_screen:hide() end
    if self.info_screen and self.info_screen.count > 0 then self.info_screen:hide() end
    if self.player_screen and self.player_screen.count > 0 then self.player_screen:hide() end
    if self.party_screen and self.party_screen.count > 0 then self.party_screen:hide() end
end

function Overlay:frame(layout_active)
    local info_settings = self.small_addons and self.small_addons.settings
    local show_info = info_settings and info_settings.info
        and (info_settings.zone or info_settings.speed or info_settings.distance)
    if not show_info and self.info_screen then
        self.info_screen:destroy()
        self.info_screen, self.zone_started = nil, nil
    end
    local bars = info_settings and info_settings.player
    local show_player = bars and bars.enabled
    local party = info_settings and info_settings.party
    local show_party = party and party.enabled
    if not show_party and self.party_screen then
        self.party_screen:destroy()
        self.party_screen = nil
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
    if not player or not info or not info.logged_in then self:hide(); return end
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
    for _, screen in pairs{self.screen or false, self.chain_screen or false, self.info_screen or false,
            self.player_screen or false, self.party_screen or false} do
        if screen and screen.count > 0 and screen.restless then self.next_frame = 0 end
    end
end

function Overlay:frame_info(player, now, settings)
    self.info_view = self.info_view or assert(loadfile(self.root .. 'info_view.lua'))()
    self.info_screen = self.info_screen or self.pieces.new(self.root, require('images'), require('texts'))
    self.info_screen.font_override = self:font_override('info')
    local cells = self.info_view.read(self.ffxi, settings, now - self.zone_started)
    local width, height = self.info_view.size(cells, settings.look, self.settings.scale)
    local x, y = self:position('info', player, now, width, height, 510)
    local theme = self.themes[settings.theme] or self.themes[self.settings.theme]
    self.info_view.draw(self.info_screen, cells, x, y, theme, self.settings.scale, self.settings.see_through, settings.look)
    self:track('info', self.info_screen, x, y, width, height)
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

function Overlay:resolve_enemy_look(player)
    local look = self.settings.enemy_look or 'panel'
    if look ~= 'same' then return look end
    local bars = self.small_addons and self.small_addons.settings.player
    local p_look = bars and bars.look or 'saved'
    if p_look == 'saved' then
        local profile = player and self:ensure_player_profile(player)
        p_look = profile and profile.look or 'framed'
    end
    if p_look == 'ffxi' or p_look == 'ffxiv' or p_look == 'ffxiv-legacy' or p_look == 'framed' then
        return p_look
    end
    return 'framed'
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
    local scale = self.settings.scale
    local s = math.max(1, scale)
    local screen = windower.get_windower_settings()
    local width, height = view.size(design.look, design.compact)
    local down = design.down or self.player_import.classic[design.look] or self.player_import.classic[design.pet_look]
    local is_classic = self.player_import.classic[design.look]
    local pet_scale = math.max(1, scale * legacy.pet_size)
    local pet_width, pet_h = view.size(design.pet_look, design.pet_compact, true)
    pet_width, pet_h = pet_width * pet_scale, pet_h * pet_scale
    local default_x = is_classic and ((screen.ui_x_res or 1920) - width*s)/2 + legacy.x or 24
    local offset = pet and (pet_h + 3*s) or 0
    local default_y = is_classic and ((screen.ui_y_res or 1080) - 60 + legacy.y) or 565
    local x,y = self:position('player',player,now,width*s,height*s,default_y,default_x,
        down and 0 or offset,down and not is_classic and offset or 0)
    self.player_screen = self.player_screen or self.pieces.new(self.root,require('images'),require('texts'))
    self.player_screen.font_override = self:font_override('player')
    local layer = self.player_screen
    local left, top, right, bottom = x, y, x + width*s, y + height*s
    layer:begin(theme,scale,self.settings.see_through)
    view.draw(layer,player.vitals or player,x,y,theme,scale,self.settings.see_through,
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

function Overlay:frame_party(player, info, now, settings)
    local view = self.party_view or assert(loadfile(self.root .. 'party_view.lua'))()
    self.party_view = view
    self.party_screen = self.party_screen or self.pieces.new(self.root,require('images'),require('texts'))
    self.party_screen.font_override = self:font_override('party')
    local layer, scale = self.party_screen, self.settings.scale
    local game_list = settings.look == 'game'
    local data = view.read(self.ffxi,info.zone,game_list,game_list or not self.settings.enabled,
        self.res and self.res.jobs)
    local theme = self.themes[settings.theme] or self.themes[self.settings.theme]
    layer:begin(theme,scale,self.settings.see_through)
    if game_list then
        local screen = windower.get_windower_settings()
        local w,h = screen.ui_x_res or 1920,screen.ui_y_res or 1080
        -- Always on the game's own party list: a spot saved by dragging a panel look must not move it (I44).
        view.game_draw(layer,data,w,h,theme,scale)
        self.boxes.party = nil   -- the game's own party list is here, and a click picks a member
        if layer.catcher then layer.catcher.object:hide() end
    else
        local w,h = view.size(data,settings.look,scale)
        local x,y = self:position('party',player,now,w,h,115,24)
        view.panel_draw(layer,data,x,y,theme,scale,settings.look)
        self:track('party', layer, x, y, w, h)
    end
    layer:finish()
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
    -- The box has its own size on top of the size for every overlay.
    local size = self.settings.scale * self.settings.skillchain_size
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
    local level, victim, cast, buffs, debuffs = nil, nil, nil, {}, {}
    if enemy then level, victim, cast, buffs, debuffs = self.state:read(target, pets) end
    local size = math.max(1, self.settings.scale)
    local x, y = self:position('target', player, now, self.view.width * size, 85 + 3 * math.floor(22 * size), 110)
    local look = self:resolve_enemy_look(player)
    local material = look == 'framed' and self.bar_materials[self.settings.override] or nil
    local theme = material or self.themes[self.settings.override] or self.themes[self.settings.theme]
    local width, height = self.view.draw(self.screen, {x = x, y = y, theme = theme, material = material,
        look = look, box = self.settings.boxes.enemy, always_red = self.settings.enemy_always_red,
        scale = self.settings.scale, see_through = self.settings.see_through, target = target,
        claim = self.State.claim(target, members), enemy = enemy, level = level, victim = victim,
        player_id = player.id, cast = cast, now = now,
        trail = self.drop_from and hp + (self.drop_from - hp) * fade or hp, fade = math.floor(fade * 165),
        buffs = buffs, debuffs = debuffs, icon = function(id) return self:icon(id) end})
    self:track('target', self.screen, x, y, width, height)
end

return Overlay
