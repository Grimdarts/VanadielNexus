-- In-game Bag Readout overlay view (S77).
-- Supports row and column layouts, used/total & free formats, gil with comma separators,
-- and green / orange / red free-slot color thresholds.
-- Reuses pieces.lua pools and redraws nothing when snapshot values and opts are unchanged.
-- Zero windower calls inside this module.
local View = {}
View.__index = View

local DEFAULT_THEME = {
    id = 'nexus', name = 'Nexus',
    panel = {17, 25, 41}, header = {32, 48, 74}, edge = {39, 204, 226},
    text = {244, 247, 255}, muted = {184, 199, 221}, outline = {7, 11, 21},
    track = {53, 68, 92}, alpha = 238, light = false,
}

local COLORS_DARK = {
    green  = {74, 222, 128},
    orange = {245, 158, 11},
    red    = {248, 113, 113},
    gold   = {224, 176, 74},
}

local COLORS_LIGHT = {
    green  = {21, 128, 61},
    orange = {180, 83, 9},
    red    = {185, 28, 28},
    gold   = {156, 102, 6},
}

local DARK_OUTLINE = {7, 11, 21}

local SHORT_NAMES = {
    inventory = 'Inv',
    safe      = 'Safe',
    safe2     = 'Safe2',
    storage   = 'Stor',
    temporary = 'Temp',
    locker    = 'Lock',
    satchel   = 'Satc',
    sack      = 'Sack',
    case      = 'Case',
    wardrobe  = 'W1',
    wardrobe2 = 'W2',
    wardrobe3 = 'W3',
    wardrobe4 = 'W4',
    wardrobe5 = 'W5',
    wardrobe6 = 'W6',
    wardrobe7 = 'W7',
    wardrobe8 = 'W8',
    recycle   = 'Rec',
}

local FULL_NAMES = {safe='Mog Safe', safe2='Mog Safe 2', locker='Mog Locker', satchel='Mog Satchel',
    sack='Mog Sack', case='Mog Case'}

local DEFAULT_BAG_ORDER = {
    'inventory', 'safe', 'safe2', 'storage', 'locker', 'satchel', 'sack', 'case',
    'wardrobe', 'wardrobe2', 'wardrobe3', 'wardrobe4', 'wardrobe5', 'wardrobe6',
    'wardrobe7', 'wardrobe8', 'temporary', 'recycle',
}

local MAX_BAGS_PER_ROW = 6

local FONT_WIDTH_FACTORS = {
    ['Georgia']           = 1.15,
    ['Cambria']           = 1.03,
    ['Segoe UI Variable'] = 1.01,
    ['Segoe UI']          = 1.00,
    ['Cascadia Code']     = 1.00,
    ['Trebuchet MS']      = 0.99,
    ['Consolas']          = 0.94,
    ['Calibri']           = 0.91,
}

local function estimate_text_w(str, pt_size, font, scale)
    local factor = FONT_WIDTH_FACTORS[font] or 1.15
    local em = 0
    for i = 1, #str do
        local ch = str:sub(i, i)
        if ch == ' ' or ch == '.' or ch == ',' or ch == '(' or ch == ')' or ch == 'i' or ch == 'l' or ch == 'I' then
            em = em + 0.44
        elseif ch == '/' or ch == '-' then
            em = em + 0.56
        elseif ch == 'W' or ch == 'M' then
            em = em + 1.14
        elseif ch >= '0' and ch <= '9' then
            em = em + 0.78
        elseif ch >= 'A' and ch <= 'Z' then
            em = em + 0.88
        else
            em = em + 0.68
        end
    end
    -- Windower draws at a whole point size and adds blank space at both ends of every text.
    local points = math.floor(pt_size * scale + 0.5)
    return (em + 0.6) * points * factor
end

-- Windower leaves blank space above the letters: the middle of the capitals is 1.31 font sizes down.
local function dot_top(text_y, pip, s)
    return math.floor(text_y + math.floor(9.5 * s + 0.5) * 1.31 - pip / 2 + 0.5)
end

local VALID_SHOW = {both = true, used = true, free = true}

local function normalize_scale(raw)
    local n = tonumber(raw)
    if not n then return 1.0 end
    if n > 10 then n = n / 100 end
    return math.max(0.3, math.min(3.5, n))
end

local function clamp_int(raw, low, high, fallback)
    local n = tonumber(raw)
    if not n then return fallback end
    n = math.floor(n + 0.5)
    if n < low then return low end
    if n > high then return high end
    return n
end

local function comma_int(value)
    local n = math.floor((tonumber(value) or 0) + 0.5)
    local sign = n < 0 and '-' or ''
    local digits = tostring(math.abs(n))
    local out = digits:reverse():gsub('(%d%d%d)', '%1,'):reverse():gsub('^,', '')
    return sign .. out
end

local function resolve_theme(self, opts)
    local theme_key = opts and opts.theme or 'global'
    local global_key = opts and opts.global_theme or 'nexus'
    if type(theme_key) == 'table' and theme_key.panel then
        return theme_key
    end
    local pool = self.themes or {}
    if theme_key ~= 'global' and pool[theme_key] then
        return pool[theme_key]
    end
    if theme_key ~= 'global' and self.materials and self.materials[theme_key] then
        return self.materials[theme_key]
    end
    if pool[global_key] then
        return pool[global_key]
    end
    if pool.nexus then
        return pool.nexus
    end
    return DEFAULT_THEME
end

local function short_label(bag)
    if bag.short and bag.short ~= '' then return bag.short end
    local id = bag.id and tostring(bag.id):lower() or ''
    if SHORT_NAMES[id] then return SHORT_NAMES[id] end
    local lbl = bag.label and tostring(bag.label) or id
    if #lbl > 5 then return lbl:sub(1, 4) end
    return lbl
end

local function full_label(bag)
    -- Eight wardrobes only differ in the number at the end, so that part has to be on screen.
    local wardrobe = bag.id and tostring(bag.id):lower():match('^wardrobe(%d*)$')
    if wardrobe then return 'Wardrobe ' .. (wardrobe == '' and '1' or wardrobe) end
    if bag.label and bag.label ~= '' then return tostring(bag.label) end
    local id = bag.id and tostring(bag.id) or 'Bag'
    return id:sub(1, 1):upper() .. id:sub(2)
end

local function bag_counts(bag)
    local raw_used = tonumber(bag.used)
    local raw_max = tonumber(bag.max)
    if raw_used == nil then
        return nil, raw_max and math.max(0, math.floor(raw_max + 0.5)) or nil, nil
    end
    local used = math.max(0, math.floor(raw_used + 0.5))
    local max_slots = math.max(0, math.floor((raw_max or 0) + 0.5))
    local free = math.max(0, max_slots - used)
    return used, max_slots, free
end

local function format_count(used, max_slots, free, show)
    if used == nil or free == nil then
        return '--'
    end
    if show == 'used' then
        return string.format('%d/%d', used, max_slots)
    elseif show == 'free' then
        return string.format('%d free', free)
    end
    return string.format('%d/%d (%d)', used, max_slots, free)
end

local function pick_tier(free, orange, red)
    if free == nil then return 'unknown' end
    if free <= red then return 'red' end
    if free <= orange then return 'orange' end
    return 'green'
end

local function compute_row_layout(bags, show_gil, gil_txt, scale, box, font)
    local s = scale
    font = type(font) == 'string' and font ~= '' and font ~= 'global' and font or 'Segoe UI'
    local pad_x = math.floor((box and 9 or 4) * s)
    local pad_y = math.floor((box and 6 or 4) * s)
    local gap_x = math.max(6, math.floor(10 * s))
    local gap_y = math.max(2, math.floor(3 * s))
    local row_h = math.floor(18 * s)
    local pip = math.max(4, math.floor(5 * s))
    local lbl_gap = math.max(2, math.floor(3 * s))
    local val_gap = math.max(3, math.floor(4 * s))

    local lines = {}
    local cur = {}
    for _, b in ipairs(bags) do
        local lbl_w = math.ceil(estimate_text_w(b.short, 9.5, font, s))
        local val_w = math.ceil(estimate_text_w(b.text, 10.5, font, s))
        local item_w = pip + lbl_gap + lbl_w + val_gap + val_w
        if #cur >= MAX_BAGS_PER_ROW then
            lines[#lines + 1] = cur
            cur = {}
        end
        cur[#cur + 1] = {
            bag = b,
            lbl_w = lbl_w,
            val_w = val_w,
            width = item_w,
        }
    end
    if #cur > 0 then
        lines[#lines + 1] = cur
    end

    local gil_w = 0
    local gil_line = 0
    if show_gil then
        local txt = (gil_txt and gil_txt ~= '') and gil_txt or '1,234,567 G'
        gil_w = math.ceil(estimate_text_w(txt, 10.5, font, s)) + math.floor(4 * s)
        if #lines == 0 then
            lines[1] = {}
        end
        gil_line = #lines
    end

    local max_line_w = 0
    for idx, line in ipairs(lines) do
        local lw = 0
        for j, item in ipairs(line) do
            lw = lw + item.width + (j > 1 and gap_x or 0)
        end
        if show_gil and idx == gil_line then
            lw = lw + (#line > 0 and gap_x or 0) + gil_w
        end
        if lw > max_line_w then max_line_w = lw end
    end

    local line_count = math.max(1, #lines)
    local total_h = line_count * row_h + math.max(0, line_count - 1) * gap_y
    return {
        s = s,
        pad_x = pad_x,
        pad_y = pad_y,
        gap_x = gap_x,
        gap_y = gap_y,
        row_h = row_h,
        pip = pip,
        lbl_gap = lbl_gap,
        val_gap = val_gap,
        lines = lines,
        gil_w = gil_w,
        gil_line = gil_line,
        width = max_line_w + 2 * pad_x,
        height = total_h + 2 * pad_y,
    }
end

local function compute_col_bounds(bags, show, show_gil, gil_txt, scale, box, font)
    local s, count = scale, #bags
    local pip = math.max(4, math.floor(5 * s))
    local pad_x = math.floor((box and 10 or 5) * s)
    local pad_y = math.floor((box and 7 or 4) * s)
    local base_w = show == 'both' and 192 or 164
    local lbl_w = show_gil and estimate_text_w('Gil', 9.5, font, s) or 0
    local val_w = show_gil and estimate_text_w(gil_txt, 10.5, font, s) or 0
    for _, b in ipairs(bags) do
        lbl_w = math.max(lbl_w, estimate_text_w(b.label, 9.5, font, s))
        val_w = math.max(val_w, estimate_text_w(b.text, 10.5, font, s))
    end
    lbl_w = math.ceil(lbl_w * 1.15)   -- the game drew "Mog Satchel" wider than the estimate and cut it
    local width = math.max(math.floor(base_w * s),
        2 * pad_x + pip + math.floor(6 * s) + lbl_w + math.floor(4 * s) + math.ceil(val_w))
    local row_h = math.floor(18 * s)
    local gap_y = math.floor(2 * s)
    local gil_extra = show_gil and (math.floor(10 * s) + row_h) or 0
    local bags_h = count > 0 and (count * row_h + math.max(0, count - 1) * gap_y) or 0
    local height = 2 * pad_y + bags_h + gil_extra
    if count == 0 and show_gil then
        height = 2 * pad_y + row_h
    end
    return {
        s = s,
        pad_x = pad_x,
        pad_y = pad_y,
        row_h = row_h,
        gap_y = gap_y,
        lbl_w = lbl_w,
        width = width,
        height = height,
    }
end

View.comma_int = comma_int
View.pick_tier = pick_tier

function View.new(config)
    config = config or {}
    return setmetatable({
        root = config.root or '',
        pieces_mod = config.pieces,
        images = config.images,
        texts = config.texts,
        themes = config.themes or {},
        materials = config.materials,
        clock = config.clock or os.clock,
        x = math.floor(tonumber(config.x) or 24),
        y = math.floor(tonumber(config.y) or 520),
        width = 0,
        height = 0,
        visible = false,
        last_sig = nil,
        last_bag_count = nil,
        last_bags = nil,
        last_gil_txt = nil,
        view = nil,
    }, View)
end

function View:_ensure_view()
    if self.view then return self.view end
    local pieces = self.pieces_mod
    if not pieces and self.root ~= '' then
        local loader = loadfile(self.root .. 'pieces.lua')
        if loader then pieces = loader() end
    end
    if not pieces then return nil end
    local images = self.images or require('images')
    local texts = self.texts or require('texts')
    self.view = pieces.new(self.root, images, texts)
    return self.view
end

function View:set_position(x, y)
    local nx = math.floor(tonumber(x) or self.x)
    local ny = math.floor(tonumber(y) or self.y)
    if nx ~= self.x or ny ~= self.y then
        local dx, dy = nx - self.x, ny - self.y
        if self.visible and self.view and self.view.translate then
            self.view:translate(dx, dy)
        end
        self.x, self.y = nx, ny
        self.last_sig = nil
    end
end

function View:get_position()
    return self.x, self.y
end

function View:bounds()
    if not self.visible or self.width <= 0 or self.height <= 0 then return nil end
    return {x = self.x, y = self.y, w = self.width, h = self.height}
end

function View:layout_bounds(opts)
    opts = opts or {}
    local layout = opts.layout == 'column' and 'column' or 'row'
    local show = VALID_SHOW[opts.show] and opts.show or 'both'
    local show_gil = opts.gil ~= false
    local scale = normalize_scale(opts.scale)
    local box = opts.box ~= false
    local font = type(opts.font) == 'string' and opts.font ~= '' and opts.font ~= 'global' and opts.font or 'Segoe UI'

    local sample_bags = {}
    if type(opts.bags) == 'table' then
        for _, bag in ipairs(opts.bags) do
            if type(bag) == 'table' then
                local used, max_slots, free = bag_counts(bag)
                sample_bags[#sample_bags + 1] = {
                    short = short_label(bag), label = full_label(bag),
                    text = format_count(used, max_slots, free, show),
                }
            end
        end
    elseif self.last_bags and (opts.bag_count == nil or tonumber(opts.bag_count) == #self.last_bags) then
        for _, b in ipairs(self.last_bags) do
            sample_bags[#sample_bags + 1] = {
                short = b.short, label = b.label,
                text = format_count(b.used, b.max, b.free, show),
            }
        end
    else
        local hidden = type(opts.hidden) == 'table' and opts.hidden or {}
        local requested = tonumber(opts.bag_count) or self.last_bag_count or 4
        requested = math.max(1, math.floor(requested))
        for _, id in ipairs(DEFAULT_BAG_ORDER) do
            if not hidden[id] then
                sample_bags[#sample_bags + 1] = {
                    short = SHORT_NAMES[id] or id, label = FULL_NAMES[id] or full_label({id = id}),
                    text = format_count(60, 80, 20, show),
                }
                if #sample_bags >= requested then break end
            end
        end
    end

    local gil_txt = self.last_gil_txt or '1,234,567 G'
    local m = layout == 'column'
        and compute_col_bounds(sample_bags, show, show_gil, gil_txt:gsub(' G$', ''), scale, box, font)
        or compute_row_layout(sample_bags, show_gil, gil_txt, scale, box, font)
    return {x = self.x, y = self.y, w = m.width, h = m.height}
end

function View:hide()
    self.visible = false
    self.last_sig = nil
    if self.view then self.view:hide() end
end

function View:destroy()
    self.visible = false
    self.width, self.height = 0, 0
    self.last_sig = nil
    if self.view then
        self.view:destroy()
        self.view = nil
    end
end

function View:update(snapshot, opts)
    opts = opts or {}
    if opts.enabled == false or opts.hidden == true or type(snapshot) ~= 'table' then
        if self.visible then self:hide() end
        return false
    end

    if opts.x ~= nil or opts.y ~= nil then
        self:set_position(opts.x, opts.y)
    end

    local layout = opts.layout == 'column' and 'column' or 'row'
    local show = VALID_SHOW[opts.show] and opts.show or 'both'
    local orange = math.max(0, math.floor((tonumber(opts.orange) or 10) + 0.5))
    local red = math.max(0, math.floor((tonumber(opts.red) or 0) + 0.5))
    local show_gil = opts.gil ~= false and snapshot.gil ~= nil
    local scale = normalize_scale(opts.scale)
    local see_through = clamp_int(opts.see_through, 0, 60, 0)
    local box = opts.box ~= false
    local font = type(opts.font) == 'string' and opts.font ~= '' and opts.font ~= 'global' and opts.font or 'Segoe UI'

    local bags = {}
    if type(snapshot.bags) == 'table' then
        for _, bag in ipairs(snapshot.bags) do
            if type(bag) == 'table' then
                local used, max_slots, free = bag_counts(bag)
                bags[#bags + 1] = {
                    id = tostring(bag.id or ''),
                    short = short_label(bag),
                    label = full_label(bag),
                    used = used,
                    max = max_slots,
                    free = free,
                    tier = pick_tier(free, orange, red),
                    text = format_count(used, max_slots, free, show),
                }
            end
        end
    end

    if #bags == 0 and not show_gil then
        if self.visible then self:hide() end
        return false
    end

    local gil_str = show_gil and comma_int(snapshot.gil) or ''
    local gil_row_txt = show_gil and (gil_str .. ' G') or ''

    -- Build deterministic signature covering all rendered state & options.
    local sig_parts = {
        layout, show, tostring(orange), tostring(red), tostring(show_gil), gil_str,
        string.format('%.3f', scale), tostring(see_through), tostring(box),
        font, tostring(opts.font_override or ''),
        tostring(opts.theme or 'global'), tostring(opts.global_theme or 'nexus'),
        tostring(self.x), tostring(self.y), tostring(opts.draggable == true),
    }
    for i, b in ipairs(bags) do
        sig_parts[#sig_parts + 1] = table.concat({
            i, b.id, b.short, b.label,
            b.used == nil and '-' or tostring(b.used),
            b.max == nil and '-' or tostring(b.max),
            b.tier, b.text,
        }, ':')
    end
    local sig = table.concat(sig_parts, '|')

    if self.visible and not opts.force and sig == self.last_sig then
        return false
    end

    local view = self:_ensure_view()
    if not view then return false end
    view.font_override = opts.font_override

    local theme = resolve_theme(self, opts)
    local palette = theme.light and COLORS_LIGHT or COLORS_DARK

    local text_style = {}
    if font ~= 'Segoe UI' then text_style.font = font end
    if not box then
        text_style.width = 2
        text_style.stroke = theme.light and theme.outline or DARK_OUTLINE
        text_style.stroke_alpha = 245
    end

    local x, y = self.x, self.y
    local m = layout == 'column'
        and compute_col_bounds(bags, show, show_gil, gil_str, scale, box, font)
        or compute_row_layout(bags, show_gil, gil_row_txt, scale, box, font)
    local s = m.s
    local width, height = m.width, m.height

    view:begin(theme, s, see_through)
    if opts.draggable then
        view:catch_clicks(x, y, width, height)
    end

    if box then
        view:panel(x, y, width, height)
        view:image(x + 9 * s, y + 2 * s, math.max(1, width - 18 * s), math.max(1, math.floor(s)), theme.edge, 200)
    end

    local pip = math.max(4, math.floor(5 * s))

    if layout == 'row' then
        for line_idx, line in ipairs(m.lines) do
            local ly = y + m.pad_y + (line_idx - 1) * (m.row_h + m.gap_y)
            local ty = ly + math.floor(1 * s)
            local pip_y = dot_top(ty, pip, s)
            local cursor_x = x + m.pad_x
            for j, item in ipairs(line) do
                local b = item.bag
                if j > 1 then
                    view:image(cursor_x - math.floor(m.gap_x / 2), ly + math.floor(3 * s),
                        1, math.max(6, m.row_h - math.floor(6 * s)), theme.muted, 75)
                end
                local col = b.tier == 'unknown' and theme.muted or palette[b.tier]
                view:pill(cursor_x, pip_y, pip, pip, col, 255)
                local lbl_x = cursor_x + pip + m.lbl_gap
                view:text(lbl_x, ty, b.short, 9.5, theme.muted, true, item.lbl_w + math.floor(4 * s), false, nil, text_style)
                local val_x = lbl_x + item.lbl_w + m.val_gap
                view:text(val_x, ty, b.text, 10.5, col, true, item.val_w + math.floor(4 * s), false, nil, text_style)
                cursor_x = cursor_x + item.width + m.gap_x
            end
            if show_gil and line_idx == m.gil_line then
                if #line > 0 then
                    view:image(cursor_x - math.floor(m.gap_x / 2), ly + math.floor(3 * s),
                        1, math.max(6, m.row_h - math.floor(6 * s)), palette.gold, 130)
                end
                view:text(cursor_x, ty, gil_row_txt, 10.5, palette.gold, true, m.gil_w + math.floor(4 * s), false, nil, text_style)
            end
        end
    else
        local cursor_y = y + m.pad_y
        local left = x + m.pad_x
        local right = x + width - m.pad_x
        local inner = right - left
        for _, b in ipairs(bags) do
            local col = b.tier == 'unknown' and theme.muted or palette[b.tier]
            local pip_y = dot_top(cursor_y + math.floor(1 * s), pip, s)
            view:pill(left, pip_y, pip, pip, col, 255)
            view:text(left + pip + math.floor(6 * s), cursor_y + math.floor(1 * s), b.label, 9.5,
                theme.muted, true, m.lbl_w + math.floor(4 * s), false, nil, text_style)
            view:text(right, cursor_y + math.floor(1 * s), b.text, 10.5, col, true, nil, true, nil, text_style)
            cursor_y = cursor_y + m.row_h + m.gap_y
        end
        if show_gil then
            if #bags > 0 then
                local div_y = cursor_y + math.floor(5 * s)
                if not box then   -- a thin see-through line is lost on bright ground
                    view:image(left, div_y - 1, inner, 3, text_style.stroke, 160)
                end
                view:image(left, div_y, inner, 1, palette.gold, box and 110 or 230)
                cursor_y = cursor_y + math.floor(8 * s)
            end
            view:text(left, cursor_y + math.floor(1 * s), 'Gil', 9.5, theme.muted, true,
                math.floor(inner * 0.35), false, nil, text_style)
            view:text(right, cursor_y + math.floor(1 * s), gil_str, 10.5, palette.gold, true, nil, true, nil, text_style)
        end
    end

    view:finish()
    self.width, self.height = width, height
    self.visible = true
    self.last_sig = sig
    self.last_bag_count = #bags > 0 and #bags or self.last_bag_count
    self.last_bags = #bags > 0 and bags or nil
    self.last_gil_txt = show_gil and gil_row_txt or nil
    return true
end

return View
