-- In-game Stats Overlay view (S76).
-- Renders all five display styles (plain, pills, cards, bars, strip) on a configurable grid with
-- empty cells, group colors, cap color, short/full labels, ~ estimates, -- unknowns, and partial mark.
-- Reuses pieces.lua pools and redraws nothing when snapshot values and opts are unchanged.
-- Zero windower calls inside this module.
local View = {}
View.__index = View

local VALID_STYLES = {
    plain = true,
    pills = true,
    cards = true,
    bars = true,
    strip = true,
}

local GROUP_ORDER = {'offense', 'tempo', 'defense', 'magic', 'upkeep', 'pet'}

local DEFAULT_THEME = {
    id = 'nexus', name = 'Nexus',
    panel = {17, 25, 41}, header = {32, 48, 74}, edge = {39, 204, 226},
    text = {244, 247, 255}, muted = {184, 199, 221}, outline = {7, 11, 21},
    track = {53, 68, 92}, alpha = 238, light = false,
}

local DEFAULT_GROUP_COLORS_DARK = {
    offense = {244, 184, 96},
    tempo   = {56, 217, 240},
    defense = {124, 168, 255},
    magic   = {196, 155, 255},
    upkeep  = {74, 222, 128},
    pet     = {251, 146, 116},
}

local DEFAULT_GROUP_COLORS_LIGHT = {
    offense = {154, 90, 8},
    tempo   = {10, 111, 140},
    defense = {35, 82, 168},
    magic   = {109, 54, 184},
    upkeep  = {24, 122, 64},
    pet     = {178, 68, 38},
}

local DEFAULT_CAP_DARK  = {242, 201, 76}
local DEFAULT_CAP_LIGHT = {156, 102, 6}

local PARTIAL_AMBER_DARK  = {245, 158, 11}
local PARTIAL_AMBER_LIGHT = {180, 83, 9}
local DARK_OUTLINE = {7, 11, 21}

-- Fixed stat catalog matching docs/STATS-AND-BAG-OVERLAYS-SPEC.md (48 stats across 6 groups).
-- wide_val is the widest value a stat normally reaches so Cards columns stay steady during combat.
-- reduction = true marks stats where negative values are good reductions toward a positive cap.
local STAT_META = {
    -- offense
    acc_main      = {group = 'offense', short = 'Acc',     full = 'Accuracy',      unit = '',  wide_val = '1284'},
    acc_sub       = {group = 'offense', short = 'Sub Acc', full = 'Off-Hand Acc',  unit = '',  wide_val = '1284'},
    acc_ranged    = {group = 'offense', short = 'R.Acc',   full = 'Ranged Acc',    unit = '',  wide_val = '1284'},
    att_main      = {group = 'offense', short = 'Atk',     full = 'Attack',        unit = '',  wide_val = '1460'},
    att_sub       = {group = 'offense', short = 'Sub Atk', full = 'Off-Hand Atk',  unit = '',  wide_val = '1460'},
    att_ranged    = {group = 'offense', short = 'R.Atk',   full = 'Ranged Atk',    unit = '',  wide_val = '1460'},
    double_attack = {group = 'offense', short = 'DA',      full = 'Double Attack', unit = '%', wide_val = '100%', cap = 100},
    triple_attack = {group = 'offense', short = 'TA',      full = 'Triple Attack', unit = '%', wide_val = '100%', cap = 100},
    quad_attack   = {group = 'offense', short = 'QA',      full = 'Quad Attack',   unit = '%', wide_val = '100%', cap = 100},
    crit_rate     = {group = 'offense', short = 'Crit',    full = 'Crit Rate',     unit = '%', wide_val = '100%', cap = 100},
    crit_damage   = {group = 'offense', short = 'Crit+',   full = 'Crit Damage',   unit = '%', wide_val = '100%', cap = 100},
    ws_damage     = {group = 'offense', short = 'WSD',     full = 'WS Damage',     unit = '%', wide_val = '100%'},
    subtle_blow   = {group = 'offense', short = 'SB',      full = 'Subtle Blow',   unit = '',  wide_val = '75',   cap = 50},

    -- tempo (Haste and TP)
    haste_total   = {group = 'tempo',   short = 'Haste',   full = 'Total Haste',   unit = '%', wide_val = '~68.75%', cap = 80,    source = 'est'},
    haste_gear    = {group = 'tempo',   short = 'G.Haste', full = 'Gear Haste',    unit = '%', wide_val = '25%',    cap = 25},
    haste_magic   = {group = 'tempo',   short = 'M.Haste', full = 'Magic Haste',   unit = '%', wide_val = '~43.75%', cap = 43.75, source = 'est'},
    haste_ja      = {group = 'tempo',   short = 'J.Haste', full = 'JA Haste',      unit = '%', wide_val = '~25%',   cap = 25,    source = 'est'},
    dual_wield    = {group = 'tempo',   short = 'DW',      full = 'Dual Wield',    unit = '%', wide_val = '100%'},
    dw_needed     = {group = 'tempo',   short = 'DW Need', full = 'DW Needed',     unit = '%', wide_val = '~49%',   source = 'est'},
    martial_arts  = {group = 'tempo',   short = 'MA',      full = 'Martial Arts',  unit = '',  wide_val = '100'},
    store_tp      = {group = 'tempo',   short = 'STP',     full = 'Store TP',      unit = '',  wide_val = '100'},
    tp_per_hit    = {group = 'tempo',   short = 'TP/Hit',  full = 'TP per Hit',    unit = '',  wide_val = '~250',   source = 'est'},
    hits_to_ws    = {group = 'tempo',   short = 'Hits',    full = 'Hits to WS',    unit = '',  wide_val = '~12.5',  source = 'est'},
    snapshot      = {group = 'tempo',   short = 'Snap',    full = 'Snapshot',      unit = '%', wide_val = '70%',    cap = 70},
    rapid_shot    = {group = 'tempo',   short = 'Rapid',   full = 'Rapid Shot',    unit = '%', wide_val = '100%'},

    -- defense
    defense       = {group = 'defense', short = 'Def',     full = 'Defense',       unit = '',  wide_val = '1450'},
    evasion       = {group = 'defense', short = 'Eva',     full = 'Evasion',       unit = '',  wide_val = '1450'},
    magic_evasion = {group = 'defense', short = 'MEva',    full = 'Magic Eva',     unit = '',  wide_val = '1450'},
    dt            = {group = 'defense', short = 'DT',      full = 'Damage Taken',  unit = '%', wide_val = '-50%', cap = 50, reduction = true},
    pdt           = {group = 'defense', short = 'PDT',     full = 'Phys DT',       unit = '%', wide_val = '-50%', cap = 50, reduction = true},
    mdt           = {group = 'defense', short = 'MDT',     full = 'Magic DT',      unit = '%', wide_val = '-50%', cap = 50, reduction = true},
    bdt           = {group = 'defense', short = 'BDT',     full = 'Breath DT',     unit = '%', wide_val = '-50%', cap = 50, reduction = true},
    enmity        = {group = 'defense', short = 'Enm',     full = 'Enmity',        unit = '',  wide_val = '+100'},

    -- magic
    magic_accuracy     = {group = 'magic', short = 'MAcc', full = 'Magic Acc',     unit = '',  wide_val = '1000'},
    magic_attack       = {group = 'magic', short = 'MAB',  full = 'Magic Atk',     unit = '',  wide_val = '1000'},
    magic_damage       = {group = 'magic', short = 'MDmg', full = 'Magic Dmg',     unit = '',  wide_val = '1000'},
    magic_burst        = {group = 'magic', short = 'MB',   full = 'Magic Burst',   unit = '%', wide_val = '40%',   cap = 40},
    fast_cast          = {group = 'magic', short = 'FC',   full = 'Fast Cast',     unit = '%', wide_val = '80%',   cap = 80},
    quick_cast         = {group = 'magic', short = 'QC',   full = 'Quick Cast',    unit = '%', wide_val = '10%',   cap = 10},
    cure_potency       = {group = 'magic', short = 'Cure', full = 'Cure Potency',  unit = '%', wide_val = '50%',   cap = 50},
    spell_interruption = {group = 'magic', short = 'SIRD', full = 'Spell Interr.', unit = '%', wide_val = '-102%', cap = 102, reduction = true},

    -- upkeep (Recovery)
    regen         = {group = 'upkeep',  short = 'Regen',   full = 'Regen',         unit = '',  wide_val = '99'},
    refresh       = {group = 'upkeep',  short = 'Refresh', full = 'Refresh',       unit = '',  wide_val = '99'},

    -- pet
    pet_acc       = {group = 'pet',     short = 'P.Acc',   full = 'Pet Acc',       unit = '',  wide_val = '1284'},
    pet_att       = {group = 'pet',     short = 'P.Atk',   full = 'Pet Atk',       unit = '',  wide_val = '1460'},
    pet_haste     = {group = 'pet',     short = 'P.Haste', full = 'Pet Haste',     unit = '%', wide_val = '25%',   cap = 25},
    pet_dt        = {group = 'pet',     short = 'P.DT',    full = 'Pet DT',        unit = '%', wide_val = '-87.5%', cap = 87.5, reduction = true},
    pet_regen     = {group = 'pet',     short = 'P.Regen', full = 'Pet Regen',     unit = '',  wide_val = '99'},
}

local FONT_WIDTH_FACTORS = {
    ['Georgia']           = 1.18,
    ['Cambria']           = 1.05,
    ['Segoe UI Variable'] = 1.04,
    ['Segoe UI']          = 1.03,
    ['Trebuchet MS']      = 1.00,
    ['Calibri']           = 0.93,
}

local MONO_CHAR_EM = {
    ['Cascadia Code'] = 0.90,
    ['Consolas']      = 0.86,
}

local function estimate_text_w(str, pt_size, font, scale)
    -- Windower draws at a whole point size and adds blank space at both ends of every text.
    local points = math.floor(pt_size * scale + 0.5)
    local mono = MONO_CHAR_EM[font]
    if mono then
        return (#str * mono + 0.5) * points
    end
    local factor = FONT_WIDTH_FACTORS[font] or 1.18
    local em = 0
    for i = 1, #str do
        local ch = str:sub(i, i)
        if ch == ' ' or ch == '.' or ch == ':' or ch == "'" or ch == 'I' or ch == 'i' or ch == 'l' then
            em = em + 0.45
        elseif ch == '-' or ch == '/' then
            em = em + 0.62
        elseif ch == '+' then
            em = em + 0.92
        elseif ch == 'W' or ch == 'M' or ch == '%' or ch == '~' then
            em = em + 1.24
        elseif ch >= '0' and ch <= '9' then
            em = em + 0.84
        elseif ch >= 'A' and ch <= 'Z' then
            em = em + 0.96
        else
            em = em + 0.76
        end
    end
    return (em + 0.5) * points * factor
end

View.STAT_META = STAT_META
View.VALID_STYLES = VALID_STYLES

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

local function parse_rgb(value, fallback)
    if type(value) == 'table' then
        local r, g, b = tonumber(value[1] or value.r), tonumber(value[2] or value.g), tonumber(value[3] or value.b)
        if r and g and b then
            return {
                math.max(0, math.min(255, math.floor(r + 0.5))),
                math.max(0, math.min(255, math.floor(g + 0.5))),
                math.max(0, math.min(255, math.floor(b + 0.5))),
            }
        end
    elseif type(value) == 'string' then
        local hex = value:gsub('^#', '')
        if #hex == 6 and hex:match('^%x+$') then
            return {
                tonumber(hex:sub(1, 2), 16),
                tonumber(hex:sub(3, 4), 16),
                tonumber(hex:sub(5, 6), 16),
            }
        end
    end
    return fallback
end

local function rgb_sig(rgb)
    return rgb[1] .. ',' .. rgb[2] .. ',' .. rgb[3]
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

local function format_number(value)
    local n = tonumber(value)
    if not n then return tostring(value) end
    if n == math.floor(n) then
        return string.format('%d', n)
    end
    local s = string.format('%.2f', n):gsub('0+$', ''):gsub('%.$', '')
    return s
end

local function format_stat_value(id, entry)
    if type(entry) ~= 'table' or entry.value == nil then
        return '--', nil, false
    end
    local meta = STAT_META[id] or {}
    local unit = entry.unit ~= nil and entry.unit or (meta.unit or '')
    local source = entry.source or meta.source
    local prefix = source == 'est' and '~' or ''
    local text = prefix .. format_number(entry.value) .. unit

    local cap = entry.cap ~= nil and tonumber(entry.cap) or meta.cap
    local num = tonumber(entry.value)
    local is_reduction = meta.reduction == true or (cap ~= nil and cap < 0)
    local abs_cap = cap and math.abs(cap) or nil
    local capped = false
    if entry.capped ~= nil then
        capped = entry.capped == true
    elseif num and abs_cap and abs_cap > 0 then
        if is_reduction then
            capped = num <= -abs_cap
        else
            capped = num >= abs_cap
        end
    end

    local ratio = nil
    if num and abs_cap and abs_cap > 0 then
        if is_reduction then
            -- Reduction stats (DT/PDT/MDT/BDT/Pet DT/SIRD): negative values fill toward cap;
            -- increases (>= 0) stay empty.
            ratio = num < 0 and math.max(0, math.min(1, (-num) / abs_cap)) or 0
        else
            ratio = num > 0 and math.max(0, math.min(1, num / abs_cap)) or 0
        end
    end
    return text, ratio, capped
end

local function stat_label(id, entry, full_mode)
    if type(entry) == 'table' then
        if full_mode and entry.full_label then return entry.full_label end
        if not full_mode and entry.short_label then return entry.short_label end
        if entry.label then return entry.label end
    end
    local meta = STAT_META[id]
    if meta then
        return full_mode and meta.full or meta.short
    end
    return tostring(id)
end

local function stat_group(id, entry)
    if type(entry) == 'table' and entry.group then return entry.group end
    local meta = STAT_META[id]
    return meta and meta.group or 'offense'
end

local function normalize_grid(opts)
    local cells = opts and opts.cells or {}
    local max_c, max_r = 0, 0
    local parsed = {}
    for _, cell in ipairs(cells) do
        if type(cell) == 'table' then
            local id = cell.id or cell[1]
            local col = tonumber(cell.col or cell[2])
            local row = tonumber(cell.row or cell[3])
            if id and col and row then
                col, row = math.floor(col), math.floor(row)
                if col >= 1 and col <= 8 and row >= 1 and row <= 20 then
                    parsed[#parsed + 1] = {id = tostring(id), col = col, row = row}
                    if col > max_c then max_c = col end
                    if row > max_r then max_r = row end
                end
            end
        end
    end
    local cols = clamp_int(opts and opts.columns, 1, 8, math.max(1, max_c > 0 and max_c or 3))
    local rows = clamp_int(opts and opts.rows, 1, 20, math.max(1, max_r > 0 and max_r or 1))
    local map = {}
    for _, c in ipairs(parsed) do
        if c.col <= cols and c.row <= rows then
            map[c.row] = map[c.row] or {}
            map[c.row][c.col] = c.id
        end
    end
    return cols, rows, map
end

local function compute_metrics(style, cols, rows, grid, full_mode, scale, box, partial, font)
    local s = scale
    font = type(font) == 'string' and font ~= '' and font ~= 'global' and font or 'Segoe UI'

    if style == 'cards' then
        local inner_pad = math.max(3, math.floor(4 * s))
        local pip_space = math.max(5, math.floor(6 * s))
        local min_col_w = math.floor(38 * s)
        local col_widths = {}
        local col_xs = {}
        local gap_x = math.max(2, math.floor(4 * s))
        local gap_y = math.max(2, math.floor(3 * s))
        local pad_x = math.floor((box and 6 or 2) * s)
        local pad_y = math.floor((box and 5 or 2) * s)
        local row_h = math.floor(32 * s)
        local partial_h = partial and math.floor(18 * s) or 0

        local cursor = 0
        for c = 1, cols do
            local max_w = min_col_w
            for r = 1, rows do
                local id = grid and grid[r] and grid[r][c]
                if id then
                    local meta = STAT_META[id] or {}
                    local lbl = stat_label(id, nil, full_mode):upper()
                    local lbl_w = estimate_text_w(lbl, 8.0, font, s)
                    if meta.cap ~= nil then
                        lbl_w = lbl_w + pip_space
                    end
                    local wval = meta.wide_val or '100%'
                    local val_w = estimate_text_w(wval, 11.0, font, s)
                    local need = math.ceil(math.max(lbl_w, val_w)) + 2 * inner_pad
                    if need > max_w then max_w = need end
                end
            end
            col_widths[c] = max_w
            col_xs[c] = cursor
            cursor = cursor + max_w + (c < cols and gap_x or 0)
        end

        local inner_w = cursor
        local inner_h = rows * row_h + math.max(0, rows - 1) * gap_y
        return {
            s = s,
            pad_x = pad_x,
            pad_y = pad_y,
            inner_pad = inner_pad,
            cell_w = col_widths[1] or min_col_w,
            col_widths = col_widths,
            col_xs = col_xs,
            row_h = row_h,
            gap_x = gap_x,
            gap_y = gap_y,
            partial_h = partial_h,
            strip_pad = 0,
            inner_w = inner_w,
            width = inner_w + 2 * pad_x,
            height = inner_h + 2 * pad_y + partial_h,
        }
    end

    local base_cell_w
    if style == 'pills' then
        base_cell_w = full_mode and 142 or 100
    elseif style == 'strip' then
        base_cell_w = full_mode and 132 or 94
    elseif style == 'bars' then
        base_cell_w = full_mode and 138 or 98
    else -- plain
        base_cell_w = full_mode and 138 or 96
    end

    local base_row_h
    if style == 'bars' then
        base_row_h = 22
    elseif style == 'pills' then
        base_row_h = 20
    elseif style == 'strip' then
        base_row_h = 19
    else -- plain
        base_row_h = 17
    end

    local base_gap_x = style == 'strip' and 0
        or (style == 'pills' and 6 or (style == 'bars' and 10 or 12))
    local base_gap_y = (style == 'pills' or style == 'bars') and 5 or 3
    local pad_x = math.floor((box and 9 or 4) * s)
    local pad_y = math.floor((box and 8 or 4) * s)
    local cell_w = math.floor(base_cell_w * s)
    local row_h = math.floor(base_row_h * s)
    local gap_x = math.floor(base_gap_x * s)
    local gap_y = math.floor(base_gap_y * s)
    local partial_h = partial and math.floor(18 * s) or 0
    local strip_pad = style == 'strip' and math.floor(6 * s) or 0

    local col_widths, col_xs = {}, {}
    for c = 1, cols do
        col_widths[c] = cell_w
        col_xs[c] = (c - 1) * (cell_w + gap_x)
    end

    local inner_w = cols * cell_w + math.max(0, cols - 1) * gap_x + 2 * strip_pad
    local inner_h = rows * row_h + math.max(0, rows - 1) * gap_y
    local width = inner_w + 2 * pad_x
    local height = inner_h + 2 * pad_y + partial_h
    return {
        s = s,
        pad_x = pad_x,
        pad_y = pad_y,
        cell_w = cell_w,
        col_widths = col_widths,
        col_xs = col_xs,
        row_h = row_h,
        gap_x = gap_x,
        gap_y = gap_y,
        partial_h = partial_h,
        strip_pad = strip_pad,
        inner_w = inner_w,
        width = width,
        height = height,
    }
end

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
        y = math.floor(tonumber(config.y) or 320),
        width = 0,
        height = 0,
        visible = false,
        last_sig = nil,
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
    local style = VALID_STYLES[opts.style] and opts.style or 'plain'
    local full_mode = opts.labels == 'full'
    local scale = normalize_scale(opts.scale)
    local box = opts.box == true
    local font = type(opts.font) == 'string' and opts.font ~= '' and opts.font ~= 'global' and opts.font or 'Segoe UI'
    local cols, rows, grid = normalize_grid(opts)
    local m = compute_metrics(style, cols, rows, grid, full_mode, scale, box, opts.partial == true, font)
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

    local style = VALID_STYLES[opts.style] and opts.style or 'plain'
    local full_mode = opts.labels == 'full'
    local scale = normalize_scale(opts.scale)
    local see_through = clamp_int(opts.see_through, 0, 60, 0)
    local box = opts.box == true
    local font = type(opts.font) == 'string' and opts.font ~= '' and opts.font ~= 'global' and opts.font or 'Segoe UI'
    local partial = snapshot.partial == true
    local cols, rows, grid = normalize_grid(opts)
    local stats = type(snapshot.stats) == 'table' and snapshot.stats or {}

    local theme = resolve_theme(self, opts)
    local is_light = theme.light == true
    local default_groups = is_light and DEFAULT_GROUP_COLORS_LIGHT or DEFAULT_GROUP_COLORS_DARK
    local group_colors = {}
    local custom_colors = type(opts.colors) == 'table' and opts.colors or {}
    for _, grp in ipairs(GROUP_ORDER) do
        group_colors[grp] = parse_rgb(custom_colors[grp], default_groups[grp])
    end
    local cap_color = parse_rgb(opts.cap_color, is_light and DEFAULT_CAP_LIGHT or DEFAULT_CAP_DARK)

    -- Build deterministic signature covering all rendered state & options.
    local sig_parts = {
        style, full_mode and 'full' or 'short', string.format('%.3f', scale),
        tostring(see_through), tostring(box), font, tostring(opts.font_override or ''),
        tostring(opts.theme or 'global'), tostring(opts.global_theme or 'nexus'),
        tostring(self.x), tostring(self.y), tostring(cols), tostring(rows),
        tostring(partial), tostring(opts.draggable == true), rgb_sig(cap_color),
    }
    for _, grp in ipairs(GROUP_ORDER) do
        sig_parts[#sig_parts + 1] = rgb_sig(group_colors[grp])
    end
    for r = 1, rows do
        local row_map = grid[r]
        for c = 1, cols do
            local id = row_map and row_map[c]
            if id then
                local entry = stats[id]
                local val_txt, ratio, capped = format_stat_value(id, entry)
                local lbl_txt = stat_label(id, entry, full_mode)
                local grp = stat_group(id, entry)
                sig_parts[#sig_parts + 1] = table.concat({
                    r, c, id, lbl_txt, val_txt, grp, tostring(capped),
                    ratio and string.format('%.3f', ratio) or '-',
                }, ':')
            else
                sig_parts[#sig_parts + 1] = r .. ':' .. c .. ':_'
            end
        end
    end
    local sig = table.concat(sig_parts, '|')

    if self.visible and not opts.force and sig == self.last_sig then
        return false
    end

    local view = self:_ensure_view()
    if not view then return false end
    view.font_override = opts.font_override

    local m = compute_metrics(style, cols, rows, grid, full_mode, scale, box, partial, font)
    local s = m.s
    local x, y = self.x, self.y
    local width, height = m.width, m.height

    -- Crisp legibility over both bright snow and night when box is off.
    local text_style = {}
    if font ~= 'Segoe UI' then text_style.font = font end
    if not box then
        text_style.width = 2
        text_style.stroke = theme.light and theme.outline or DARK_OUTLINE
        text_style.stroke_alpha = 245
    end
    local surface_text_style = {}
    if font ~= 'Segoe UI' then surface_text_style.font = font end

    view:begin(theme, s, see_through)
    if opts.draggable then
        view:catch_clicks(x, y, width, height)
    end

    if box then
        view:panel(x, y, width, height)
        view:image(x + 9 * s, y + 2 * s, math.max(1, width - 18 * s), math.max(1, math.floor(s)), theme.edge, 200)
    end

    local grid_top = y + m.pad_y
    if partial then
        local amber = is_light and PARTIAL_AMBER_LIGHT or PARTIAL_AMBER_DARK
        local badge_w = math.floor(62 * s)
        local badge_h = math.floor(16 * s)
        -- Right above the cells in use. Empty columns and rows would leave it hanging in the air (Found 21).
        local used, first
        for r = 1, rows do
            for c = 1, cols do
                if grid[r] and grid[r][c] then
                    first = first or r
                    used = math.max(used or 0, m.col_xs[c] + m.col_widths[c])
                end
            end
        end
        local badge_x = math.max(x + m.pad_x, x + m.pad_x + (used and used + 2 * m.strip_pad or m.inner_w) - badge_w)
        local badge_y = grid_top + ((first or 1) - 1) * (m.row_h + m.gap_y)
        view:pill(badge_x, badge_y, badge_w, badge_h, theme.panel, 225)
        view:rounded(badge_x, badge_y, badge_w, badge_h, amber, 210, 'edge', 3, true)
        local dot_sz = math.max(3, math.floor(4 * s))
        view:pill(badge_x + math.floor(4 * s), badge_y + math.floor((badge_h - dot_sz) / 2), dot_sz, dot_sz, amber, 255)
        view:text(badge_x + math.floor(11 * s), badge_y, '~partial', 7.5, amber, true,
            badge_w - math.floor(13 * s), false, nil, surface_text_style)
        grid_top = grid_top + m.partial_h
    end

    local pill_alpha = math.max(165, math.floor(theme.alpha * (1 - see_through / 100)))
    local bar_h = math.max(3, math.floor(4 * s))
    local accent_w = math.max(2, math.floor(3 * s))

    for r = 1, rows do
        local row_map = grid[r]
        local ry = grid_top + (r - 1) * (m.row_h + m.gap_y)
        local row_has_cell = false
        if row_map then
            for c = 1, cols do
                if row_map[c] then row_has_cell = true; break end
            end
        end

        if style == 'strip' and row_has_cell then
            local sx = x + m.pad_x
            if not box then
                view:pill(sx - 1, ry - 1, m.inner_w + 2, m.row_h + 2, theme.outline, 200)
            end
            view:pill(sx, ry, m.inner_w, m.row_h, theme.header, box and math.min(200, pill_alpha) or pill_alpha)
        end

        for c = 1, cols do
            local id = row_map and row_map[c]
            if id then
                local entry = stats[id]
                local val_txt, ratio, capped = format_stat_value(id, entry)
                local lbl_txt = stat_label(id, entry, full_mode)
                local grp = stat_group(id, entry)
                local gcol = group_colors[grp] or default_groups.offense
                local val_col = val_txt == '--' and theme.muted or (capped and cap_color or theme.text)

                local cx = x + m.pad_x + m.strip_pad + m.col_xs[c]
                local cw = m.col_widths[c]

                if style == 'plain' then
                    local label_max = math.floor(cw * 0.56)
                    view:text(cx, ry + math.floor(1 * s), lbl_txt, 9.5, gcol, true, label_max, false, nil, text_style)
                    view:text(cx + cw, ry + math.floor(1 * s), val_txt, 10.5, val_col, true, nil, true, nil, text_style)

                elseif style == 'pills' then
                    if not box then
                        view:pill(cx - 1, ry - 1, cw + 2, m.row_h + 2, theme.outline, 205)
                    end
                    view:pill(cx, ry, cw, m.row_h, theme.header, pill_alpha)
                    view:image(cx, ry + math.floor(2 * s), accent_w, math.max(4, m.row_h - math.floor(4 * s)), gcol, 255)
                    local tx = cx + accent_w + math.floor(5 * s)
                    local rx = cx + cw - math.floor(5 * s)
                    local ty = ry + math.floor(3 * s)
                    view:text(tx, ty, lbl_txt, 9.5, theme.muted, true, math.floor(cw * 0.52), false, nil, surface_text_style)
                    view:text(rx, ty, val_txt, 10.5, val_col, true, nil, true, nil, surface_text_style)

                elseif style == 'cards' then
                    if not box then
                        view:pill(cx - 1, ry - 1, cw + 2, m.row_h + 2, theme.outline, 205)
                    end
                    view:pill(cx, ry, cw, m.row_h, theme.header, pill_alpha)
                    local top_h = math.max(2, math.floor(2 * s))
                    view:image(cx + math.floor(2 * s), ry, math.max(4, cw - math.floor(4 * s)), top_h, gcol, 255)
                    local pad_in = m.inner_pad or math.max(3, math.floor(4 * s))
                    local tx = cx + pad_in
                    local pip_reserve = capped and math.max(5, math.floor(6 * s)) or 0
                    view:text(tx, ry + math.floor(2 * s), lbl_txt:upper(), 8.0, theme.muted, true,
                        math.max(12, cw - 2 * pad_in - pip_reserve), false, nil, surface_text_style)
                    if capped then
                        local pip = math.max(3, math.floor(3.5 * s))
                        view:pill(cx + cw - pad_in - pip, ry + math.floor(5 * s), pip, pip, cap_color, 255)
                    end
                    view:text(tx, ry + math.floor(12.5 * s), val_txt, 11.0, val_col, true,
                        math.max(12, cw - 2 * pad_in), false, nil, surface_text_style)

                elseif style == 'bars' then
                    local label_max = math.floor(cw * 0.56)
                    view:text(cx, ry, lbl_txt, 9.5, gcol, true, label_max, false, nil, text_style)
                    view:text(cx + cw, ry, val_txt, 10.5, val_col, true, nil, true, nil, text_style)
                    local by = ry + math.floor(15 * s)
                    if ratio ~= nil then
                        view:bar(cx, by, cw, bar_h, ratio, capped and cap_color or gcol, nil, nil, not box)
                    else
                        view:image(cx, by + math.floor(1.5 * s), cw, math.max(1, math.floor(s)), gcol, 115)
                    end

                elseif style == 'strip' then
                    if c > 1 then
                        view:image(cx - math.floor(1 * s), ry + math.floor(4 * s), 1, math.max(4, m.row_h - math.floor(8 * s)),
                            theme.muted, 70)
                    end
                    local dot_sz = math.max(3, math.floor(4 * s))
                    local pad_in = math.floor(5 * s)
                    view:pill(cx + pad_in, ry + math.floor((m.row_h - dot_sz) / 2), dot_sz, dot_sz, gcol, 255)
                    local tx = cx + pad_in + dot_sz + math.floor(4 * s)
                    local rx = cx + cw - math.floor(5 * s)
                    local ty = ry + math.floor(2.5 * s)
                    view:text(tx, ty, lbl_txt, 9, theme.muted, true, math.floor(cw * 0.50), false, nil, surface_text_style)
                    view:text(rx, ty, val_txt, 10, val_col, true, nil, true, nil, surface_text_style)
                end
            end
        end
    end

    view:finish()
    self.width, self.height = width, height
    self.visible = true
    self.last_sig = sig
    return true
end

return View
