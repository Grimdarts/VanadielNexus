-- Shared edge rail, input and slide controller for the parser and G13.
local Dock = {}
Dock.__index = Dock
local edges = {left=true, right=true, top=true, bottom=true}
local tabs = {arrow=true, label=true, live=true}
local inward_dir = {left='right', right='left', top='down', bottom='up'}
local outward_dir = {left='left', right='right', top='up', bottom='down'}
local dot_colors = {
    running = {{52, 211, 153}, {21, 128, 61}},
    paused = {{245, 158, 11}, {180, 83, 9}},
    auto_paused = {{245, 158, 11}, {180, 83, 9}},
    stopped = {{148, 163, 184}, {100, 116, 139}},
}

local function draw_arrow(layer, dir, cx, cy, depth, rgb)
    local d = math.max(4, math.floor(depth + 0.5))
    local half = math.floor(d / 2)
    cx, cy = math.floor(cx + 0.5), math.floor(cy + 0.5)
    if dir == 'left' then
        local left = cx - half
        for i = 0, d - 1 do
            layer:image(left + i, cy - i, 1, 2 * i + 1, rgb, 255)
        end
    elseif dir == 'right' then
        local left = cx - half
        for i = 0, d - 1 do
            layer:image(left + (d - 1 - i), cy - i, 1, 2 * i + 1, rgb, 255)
        end
    elseif dir == 'up' then
        local top = cy - half
        for i = 0, d - 1 do
            layer:image(cx - i, top + i, 2 * i + 1, 1, rgb, 255)
        end
    else
        local top = cy - half
        for i = 0, d - 1 do
            layer:image(cx - i, top + (d - 1 - i), 2 * i + 1, 1, rgb, 255)
        end
    end
end

local function draw_status_dot(layer, x, cy, size, mode, theme)
    local pair = dot_colors[mode]
    if not pair then return 0 end
    local d = math.max(5, math.floor(size + 0.5))
    local col = pair[theme.light and 2 or 1]
    local dy = math.floor(cy - d / 2 + 0.5)
    layer:pill(x, dy, d, d, col, 255)
    if mode == 'auto_paused' and d >= 6 then
        local inset = math.max(1, math.floor(d / 4))
        layer:pill(x + inset, dy + inset, d - 2 * inset, d - 2 * inset, theme.panel, 255)
    end
    return d
end

function Dock.decode(line)
    local on, edge, tab, slide, auto = (line or ''):match('^([01]),(%a+),(%a+),(%a+),?([01]?)$')
    if not on or not edges[edge] or not tabs[tab] or (slide ~= 'instant' and slide ~= 'smooth') then return end
    return {enabled=on=='1', edge=edge, tab=tab, smooth=slide=='smooth', auto=auto=='1'}
end

function Dock.new(options)
    local self = setmetatable(options, Dock)
    self.offsets = {}
    local file = io.open(self.path, 'r')
    if file then
        self.docked = file:read('*l') ~= 'open'
        for line in file:lines() do
            local edge, offset = line:match('^(%a+) (%d+)$')
            if edges[edge] and #offset <= 6 then self.offsets[edge] = tonumber(offset) end
        end
        file:close()
    else
        self.docked = true
    end
    return self
end

function Dock:save()
    if not self.windower.dir_exists(self.dir) then self.windower.create_dir(self.dir) end
    local file = io.open(self.path, 'w')
    if not file then return end
    file:write(self.docked and 'docked\n' or 'open\n')
    for _, edge in ipairs{'left', 'right', 'top', 'bottom'} do
        if self.offsets[edge] then file:write(edge, ' ', self.offsets[edge], '\n') end
    end
    file:close()
end

function Dock:conceal()
    if self.hit then self.layer:hide() end
    self.hit, self.drag, self.animation, self.progress = nil, nil, nil, nil
    self.paint, self.painted_at = nil, nil
end

function Dock:toggle(intent)
    local docked = intent == 'close' or (intent ~= 'open' and not self.docked)
    if docked == self.docked then return end
    local from = self.progress or (self.docked and 0 or 1)
    local target = docked and 0 or 1
    self.docked = docked
    self:save()
    if self.config.smooth and self.hit and from ~= target then
        self.animation = {start=self.clock(), from=from, target=target}
    else
        self.progress, self.animation = target, nil
    end
end

function Dock:step()
    local a = self.animation
    if not a then return end
    local t = math.max(0, math.min(1, (self.clock() - a.start) / 0.25))
    self.progress = a.from + (a.target - a.from) * (1 - (1 - t)^3)
    if t == 1 then self.animation = nil end
end

local function clamp(value, low, high)
    return math.max(low, math.min(value, high))
end

function Dock:geometry(width, height)
    local screen = self.windower.get_windower_settings()
    local sw, sh = screen.ui_x_res or 1920, screen.ui_y_res or 1080
    local edge, tab = self.config.edge, self.config.tab
    local vertical = edge == 'left' or edge == 'right'
    local reverse = edge == 'right' or edge == 'bottom'
    local scale = self.scale
    local tw, th
    if not self.docked then
        -- Slim tuck handle flush on the board's edge while open (still wide/tall enough for click-catching).
        tw = math.floor((vertical and 18 or 48) * scale)
        th = math.floor((vertical and 42 or 18) * scale)
    elseif vertical then
        tw = math.floor((tab == 'arrow' and 22
            or tab == 'label' and (self.label == 'G13' and 54 or 66)
            or (self.label == 'G13' and 122 or 78)) * scale)
        th = math.floor(26 * scale)
    else
        tw = math.floor((tab == 'arrow' and 40
            or tab == 'label' and (self.label == 'G13' and 56 or 68)
            or (self.label == 'G13' and 124 or 80)) * scale)
        th = math.floor(22 * scale)
    end
    local rail, span = vertical and sh or sw, vertical and th or tw
    local low = rail >= span + 48 and 24 or 0
    local high = math.max(low, rail - span - low)
    local offset = clamp(self.offsets[edge] or math.floor((rail-span)/2), low, high)
    local other = self.other
    if other and other.edge == edge and offset < other.offset + other.span + 6
        and offset + span + 6 > other.offset then
        local before, after = other.offset - span - 6, other.offset + other.span + 6
        if before >= low and (after > high or offset-before < after-offset) then offset = before
        elseif after <= high then offset = after end
    end
    local progress = self.progress or (self.docked and 0 or 1)
    local across, depth, tab_depth = vertical and sw or sh, vertical and width or height, vertical and tw or th
    local distance = math.floor((reverse and math.min(depth, across) or depth) * progress + 0.5)
    local panel_cross = reverse and across-distance or distance-depth
    local panel_span = vertical and height or width
    local panel_along = clamp(offset, 0, math.max(0, rail - panel_span))
    local tab_along = not self.docked and panel_span >= span
        and clamp(offset, panel_along, panel_along + panel_span - span) or offset
    local tab_cross = clamp(reverse and across-distance-tab_depth or distance, 0, across-tab_depth)
    self.rail = {edge=edge, offset=offset, span=span, low=low, high=high, vertical=vertical}
    self.hit = {x=vertical and tab_cross or tab_along, y=vertical and tab_along or tab_cross, w=tw, h=th}
    return vertical and panel_cross or panel_along, vertical and panel_along or panel_cross
end

local function clean_readout(value, mode)
    if type(value) ~= 'string' then return nil, mode end
    local text, inferred = value, mode
    if text:sub(1, 3) == '●' then
        text = text:sub(4):gsub('^%s+', '')
        inferred = inferred or 'running'
    elseif text:sub(1, 3) == '○' then
        text = text:sub(4):gsub('^%s+', '')
        inferred = inferred or 'auto_paused'
    end
    return text, inferred
end

function Dock:draw()
    local h, cfg = self.hit, self.config
    local raw_label = self.docked and (cfg.tab == 'label' and self.label
        or cfg.tab == 'live' and (self.readout or self.label)) or nil
    local label, dot_mode = clean_readout(raw_label, self.docked and cfg.tab == 'live' and self.combat_mode or nil)
    local key = table.concat({h.w,h.h,tostring(self.docked),label or '',tostring(dot_mode or ''),cfg.tab,cfg.edge,
        self.scale,self.font,tostring(self.theme),tostring(self.box),self.see}, '|')
    local previous = self.painted_at
    self.painted_at = h
    if self.paint == key then
        if h.x ~= previous.x or h.y ~= previous.y then
            self.layer:translate(h.x-previous.x,h.y-previous.y)
            self.layer:catch_clicks(h.x,h.y,h.w,h.h)
        end
        return
    end
    self.paint = key
    local dir = (self.docked and inward_dir or outward_dir)[cfg.edge]
    local layer, theme, s = self.layer, self.theme, self.scale
    layer:begin(theme, s, self.see)
    local panel_alpha = self.box and layer.alpha or 185
    local rim_alpha = self.box and math.min(255, layer.alpha + 38) or 155
    layer:rounded(h.x, h.y, h.w, h.h, theme.panel, panel_alpha, 'cap', 4)
    layer:rounded(h.x, h.y, h.w, h.h, theme.edge, rim_alpha, 'edge', 4, true)
    local vertical = self.rail.vertical
    local inset = math.min(4, math.floor(math.min(h.w, h.h) / 4))
    if vertical then
        local ax = cfg.edge == 'left' and h.x + h.w - 2 or h.x
        layer:image(ax, h.y + inset, 2, math.max(1, h.h - 2 * inset), theme.edge, 210)
    else
        local ay = cfg.edge == 'top' and h.y + h.h - 2 or h.y
        layer:image(h.x + inset, ay, math.max(1, h.w - 2 * inset), 2, theme.edge, 210)
    end
    local arrow_d = math.max(4, math.floor((self.docked and 4.5 or 4) * s + 0.5))
    local cy = h.y + h.h / 2
    if not label then
        draw_arrow(layer, dir, h.x + h.w / 2, cy, arrow_d, theme.text)
    else
        local cursor = h.x + math.floor(7 * s)
        local arrow_w = (dir == 'up' or dir == 'down') and (2 * arrow_d - 1) or arrow_d
        draw_arrow(layer, dir, cursor + arrow_w / 2, cy, arrow_d, theme.text)
        cursor = cursor + arrow_w + math.floor(5 * s)
        if dot_mode then
            local d = draw_status_dot(layer, cursor, cy, 6 * s, dot_mode, theme)
            if d > 0 then cursor = cursor + d + math.floor(5 * s) end
        end
        local max_w = math.max(8, h.x + h.w - cursor - math.floor(5 * s))
        local ty = h.y + math.floor((h.h - 15 * s) / 2)
        layer:text(cursor, ty, label, 9, theme.text, true, max_w, false, nil, {font=self.font})
    end
    layer:finish()
    layer:catch_clicks(h.x,h.y,h.w,h.h)
end

-- Window-thread input records intent. Drawing and writes are handled by the caller's game tick.
function Dock:mouse(kind, x, y, blocked)
    local hit, drag = self.hit, self.drag
    if not hit then return end
    local axis = self.rail.vertical and y or x
    if kind == 1 then
        self.drag = nil
        if not blocked and x >= hit.x and x < hit.x+hit.w and y >= hit.y and y < hit.y+hit.h then
            self.drag = {start=axis, offset=self.rail.offset, rail=self.rail}
            return true
        end
    elseif drag and not drag.released and (kind == 0 or kind == 2) then
        local delta = axis - drag.start
        if drag.moved or math.abs(delta) >= 4 then
            drag.moved = true
            drag.offset_now = math.floor(clamp(drag.offset+delta, drag.rail.low, drag.rail.high))
        end
        drag.released = kind == 2
        return true
    end
end

function Dock:input()
    local drag = self.drag
    if not drag then return end
    local changed = drag.moved and self.offsets[drag.rail.edge] ~= drag.offset_now
    if changed then self.offsets[drag.rail.edge] = drag.offset_now end
    if drag.released then
        self.drag = nil
        if drag.moved then self:save() else return true, true end
    end
    return changed
end

-- Auto-open only after a complete fight and a quiet grace period. A manual choice
-- cancels pending work and holds through the current fight or idle phase.
function Dock:combat(mode, manual)
    local previous = self.combat_mode
    self.combat_mode = mode
    if manual then
        self.quiet_since = nil
        self.manual_fight = mode == 'running'
        return
    end
    if not self.config.auto or (mode ~= 'running' and mode ~= 'auto_paused') then
        self.quiet_since, self.manual_fight = nil, nil
    elseif mode == 'running' and previous ~= 'running' then
        self.quiet_since, self.manual_fight = nil, nil
        self:toggle('close')
    elseif mode == 'auto_paused' and previous == 'running' and not self.manual_fight then
        self.quiet_since = self.clock()
    elseif self.quiet_since and self.clock() - self.quiet_since >= 3 then
        self.quiet_since = nil
        self:toggle('open')
    end
end

return Dock
