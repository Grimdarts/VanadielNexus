-- In-game Combat Parser board (P26).
-- Reuses pieces.lua + existing overlay art (art/classic/*, material_crystal.png, material_rune.png).
-- Only created/updated on the designated collector character; throttled to at most once per second.
local Board = {}
Board.__index = Board

local WHITE = {255, 255, 255}
local SHADOW = {6, 10, 18}

local WIDTHS = {
    small = 248,
    medium = 348,
    detailed = 524,
}

local VALID_LOOKS = {
    panel = true,
    same = true,
    framed = true,
    ffxi = true,
    ffxiv = true,
    ['ffxiv-legacy'] = true,
}

-- Calm rank colors (Decision 3A): #1 gold, #2 cyan, #3 violet, #4+ slate.
local RANK_COLORS_DARK = {
    {224, 176, 74},
    {34, 211, 238},
    {167, 139, 250},
    {122, 140, 172},
}
local RANK_COLORS_LIGHT = {
    {168, 114, 14},
    {14, 130, 168},
    {114, 72, 200},
    {106, 116, 134},
}

-- Stacked source colors (Detailed size only, Decision 3A).
local SOURCE_ORDER = {'melee', 'weapon_skills', 'skillchains', 'magic_bursts', 'spells', 'ranged', 'abilities'}
local SOURCE_COLORS_DARK = {
    melee = {56, 189, 248},
    weapon_skills = {224, 176, 74},
    skillchains = {244, 114, 182},
    magic_bursts = {167, 139, 250},
    spells = {45, 212, 191},
    ranged = {251, 146, 60},
    abilities = {52, 211, 153},
}
local SOURCE_COLORS_LIGHT = {
    melee = {2, 132, 199},
    weapon_skills = {168, 114, 14},
    skillchains = {190, 24, 93},
    magic_bursts = {109, 40, 217},
    spells = {15, 118, 110},
    ranged = {194, 65, 12},
    abilities = {21, 128, 61},
}

local LEGEND_ITEMS = {
    {key = 'melee', label = 'Melee'},
    {key = 'weapon_skills', label = 'WS'},
    {key = 'skillchains', label = 'SC'},
    {key = 'magic_bursts', label = 'MB'},
    {key = 'spells', label = 'Spell'},
}

local STATUS_DOTS = {
    running = {{52, 211, 153}, {21, 128, 61}},
    paused = {{245, 158, 11}, {180, 83, 9}},
    auto_paused = {{245, 158, 11}, {180, 83, 9}},
    stopped = {{148, 163, 184}, {100, 116, 139}},
}

local GOLD_ACCENT = {{240, 188, 78}, {154, 99, 9}}
local CYAN_ACCENT = {{34, 211, 238}, {3, 105, 161}}
local RESET_WARN_BG = {{217, 119, 6}, {180, 83, 9}}
local RESET_WARN_RIM = {{251, 191, 36}, {245, 158, 11}}

local DEFAULT_THEME = {
    id = 'nexus', name = 'Nexus',
    panel = {17, 25, 41}, header = {32, 48, 74}, edge = {39, 204, 226},
    text = {244, 247, 255}, muted = {184, 199, 221}, outline = {7, 11, 21},
    track = {53, 68, 92}, alpha = 238, light = false,
}

local CLASSIC_SPECS = {
    ffxi = {
        cap_w = 5,
        theme = {
            panel = {28, 35, 62}, header = {42, 52, 86}, edge = {112, 134, 178},
            text = {245, 248, 255}, muted = {196, 208, 230}, outline = {8, 12, 24},
            track = {58, 66, 102}, alpha = 224, light = false,
        },
        rank = {
            {238, 188, 108},
            {134, 172, 238},
            {186, 154, 228},
            {142, 154, 182},
        },
    },
    ffxiv = {
        cap_w = 5,
        theme = {
            panel = {31, 25, 19}, header = {48, 39, 28}, edge = {198, 158, 92},
            text = {255, 248, 232}, muted = {218, 200, 164}, outline = {80, 70, 30},
            track = {62, 50, 38}, alpha = 228, light = false,
        },
        stroke = {80, 70, 30},
        rank = {
            {232, 182, 76},
            {138, 214, 58},
            {220, 122, 146},
            {172, 158, 136},
        },
    },
    ['ffxiv-legacy'] = {
        cap_w = 6,
        theme = {
            panel = {26, 30, 38}, header = {40, 46, 58}, edge = {166, 174, 186},
            text = {242, 246, 252}, muted = {192, 200, 212}, outline = {10, 13, 20},
            track = {50, 54, 62}, alpha = 226, light = false,
        },
        rank = {
            {222, 170, 144},
            {148, 174, 196},
            {178, 164, 198},
            {136, 144, 156},
        },
    },
}

local MATERIALS = {
    crystal = {
        id = 'crystal', name = 'Aether Crystal', mark = 1,
        panel = {23, 36, 54}, header = {36, 61, 87}, edge = {136, 233, 255},
        text = {239, 250, 255}, muted = {181, 225, 237}, outline = {9, 16, 28},
        track = {53, 72, 103}, alpha = 241, light = false,
    },
    brass = {
        id = 'brass', name = 'Forged Brass', mark = 2,
        panel = {41, 36, 32}, header = {64, 54, 43}, edge = {209, 167, 101},
        text = {255, 241, 215}, muted = {226, 195, 147}, outline = {21, 16, 11},
        track = {81, 66, 53}, alpha = 247, light = false,
    },
    runestone = {
        id = 'runestone', name = 'Carved Runestone', mark = 3,
        panel = {20, 48, 45}, header = {41, 67, 63}, edge = {134, 198, 168},
        text = {232, 255, 242}, muted = {184, 217, 201}, outline = {8, 27, 23},
        track = {54, 87, 81}, alpha = 247, light = false,
    },
}

local function shade(theme, pair)
    return pair[theme.light and 2 or 1]
end

local function normalize_scale(raw)
    local n = tonumber(raw)
    if not n then return 1.0 end
    if n > 10 then n = n / 100 end
    return math.max(0.3, math.min(3.5, n))
end

local function comma_int(value)
    local n = math.floor((tonumber(value) or 0) + 0.5)
    local sign = n < 0 and '-' or ''
    local digits = tostring(math.abs(n))
    local out = digits:reverse():gsub('(%d%d%d)', '%1,'):reverse():gsub('^,', '')
    return sign .. out
end

local function compact_num(value)
    local n = tonumber(value) or 0
    if n >= 1000000 then
        return string.format('%.2fM', n / 1000000)
    elseif n >= 100000 then
        return string.format('%.1fk', n / 1000)
    elseif n >= 1000 then
        return string.format('%.1fk', n / 1000)
    end
    return tostring(math.floor(n + 0.5))
end

local function format_clock(seconds)
    local total = math.max(0, math.floor((tonumber(seconds) or 0) + 0.5))
    local hrs = math.floor(total / 3600)
    local mins = math.floor((total % 3600) / 60)
    local secs = total % 60
    if hrs > 0 then
        return string.format('%d:%02d:%02d', hrs, mins, secs)
    end
    return string.format('%02d:%02d', mins, secs)
end

local function resolve_look(look, player_look)
    if not VALID_LOOKS[look] then look = 'framed' end
    if look ~= 'same' then return look end
    if player_look == 'framed' or CLASSIC_SPECS[player_look] then
        return player_look
    end
    return 'framed'
end

local function resolve_theme(self, look, opts)
    local classic = CLASSIC_SPECS[look]
    if classic then
        return classic.theme, nil, classic
    end
    local theme_key = (opts and opts.look == 'same' and opts.player_theme) or (opts and opts.theme) or 'global'
    local global_key = opts and opts.global_theme or 'nexus'
    if look == 'framed' then
        local mat = (self.materials and self.materials[theme_key]) or MATERIALS[theme_key]
        if mat then return mat, mat, nil end
    end
    if type(theme_key) == 'table' and theme_key.panel then
        return theme_key, nil, nil
    end
    local pool = self.themes or {}
    if theme_key ~= 'global' and pool[theme_key] then
        return pool[theme_key], nil, nil
    end
    if pool[global_key] then
        return pool[global_key], nil, nil
    end
    if pool.nexus then
        return pool.nexus, nil, nil
    end
    return DEFAULT_THEME, nil, nil
end

local function draw_material_marks(view, x, y, width, s, edge, theme, material)
    if material.mark == 1 then
        for _, dx in ipairs{8, width / s - 16} do
            view:image(x + dx * s, y, 8 * s, 8 * s, edge, 255, view.art .. 'material_crystal.png')
        end
    elseif material.mark == 2 then
        for _, dx in ipairs{7, width / s - 12} do
            view:pill(x + dx * s, y + s, 5 * s, 5 * s, edge)
            view:image(x + (dx + 2) * s, y + 2 * s, s, 3 * s, theme.track, 255)
        end
    elseif material.mark == 3 then
        for _, dx in ipairs{8, width / s - 16} do
            view:image(x + dx * s, y + s, 8 * s, 7 * s, edge, 255, view.art .. 'material_rune.png')
        end
    end
end

local function draw_classic_bar(view, look, spec, bx, by, bw, bh, fill, tint, box)
    local dir = view.art .. 'classic/' .. look .. '/'
    local cap_w = math.max(3, math.floor(spec.cap_w * bh / 10 + 0.5))
    local mid_w = math.max(1, bw - 2 * cap_w)
    if not box then
        view:image(bx + 1, by + bh, math.max(1, bw - 2), 1, SHADOW, 150)
    end
    view:image(bx, by, cap_w, bh, WHITE, 255, dir .. 'cap_l.png')
    view:image(bx + cap_w, by, mid_w, bh, WHITE, 255, dir .. 'track_mid.png')
    view:image(bx + bw - cap_w, by, cap_w, bh, WHITE, 255, dir .. 'cap_r.png')

    local inset_x = math.max(2, cap_w - 1)
    local inset_y = math.max(1, math.floor(bh * 2 / 10 + 0.5))
    local fill_w = math.max(0, bw - 2 * inset_x)
    local fill_h = math.max(2, bh - 2 * inset_y)
    if fill > 0 then
        local clamped = math.max(0, math.min(1, fill))
        view:image(bx + inset_x, by + inset_y, fill_w * clamped, fill_h, tint, 255, dir .. 'bar_fill.png')
    end
end

local function draw_stacked_bar(view, bx, by, bw, bh, row, leader_damage, theme, box, classic, look)
    local colors = theme.light and SOURCE_COLORS_LIGHT or SOURCE_COLORS_DARK
    local total = tonumber(row.total_damage) or 0
    local denom = leader_damage > 0 and leader_damage or 1
    local ratio = math.max(0, math.min(1, total / denom))

    if classic then
        local dir = view.art .. 'classic/' .. look .. '/'
        local cap_w = math.max(3, math.floor(classic.cap_w * bh / 10 + 0.5))
        local mid_w = math.max(1, bw - 2 * cap_w)
        if not box then
            view:image(bx + 1, by + bh, math.max(1, bw - 2), 1, SHADOW, 150)
        end
        view:image(bx, by, cap_w, bh, WHITE, 255, dir .. 'cap_l.png')
        view:image(bx + cap_w, by, mid_w, bh, WHITE, 255, dir .. 'track_mid.png')
        view:image(bx + bw - cap_w, by, cap_w, bh, WHITE, 255, dir .. 'cap_r.png')
        local inset_x = math.max(2, cap_w - 1)
        local inset_y = math.max(1, math.floor(bh * 2 / 10 + 0.5))
        local fill_w = math.max(0, (bw - 2 * inset_x) * ratio)
        local fill_h = math.max(2, bh - 2 * inset_y)
        local cursor = bx + inset_x
        local dmg = row.damage or {}
        if total > 0 and fill_w >= 1 then
            for _, key in ipairs(SOURCE_ORDER) do
                local val = tonumber(dmg[key]) or 0
                if val > 0 then
                    local seg = math.max(1, math.floor(fill_w * (val / total) + 0.5))
                    local remain = (bx + inset_x + fill_w) - cursor
                    if remain <= 0 then break end
                    if seg > remain then seg = remain end
                    view:image(cursor, by + inset_y, seg, fill_h, colors[key], 255, dir .. 'bar_fill.png')
                    cursor = cursor + seg
                end
            end
        end
        return
    end

    if not box then
        view:pill(bx - 1, by - 1, bw + 2, bh + 2, theme.outline, 220)
    end
    view:pill(bx, by, bw, bh, theme.track, math.max(125, view.alpha))
    local fill_w = math.floor(bw * ratio + 0.5)
    local dmg = row.damage or {}
    if total > 0 and fill_w >= 1 then
        local cursor = bx
        local drawn = 0
        for _, key in ipairs(SOURCE_ORDER) do
            local val = tonumber(dmg[key]) or 0
            if val > 0 then
                local seg = math.max(2, math.floor(fill_w * (val / total) + 0.5))
                local remain = (bx + fill_w) - cursor
                if remain <= 0 then break end
                if seg > remain then seg = remain end
                view:image(cursor, by, seg, bh, colors[key], 255)
                cursor = cursor + seg
                drawn = drawn + 1
            end
        end
        if drawn == 0 then
            view:pill(bx, by, fill_w, bh, colors.melee, 255)
        end
    end
end

local function top_ability_text(row, resources)
    local abilities = row.abilities
    if not abilities then return '-' end
    local best_name, best_avg, best_total = nil, 0, -1
    local function scan(list, table_name, prefix)
        if type(list) ~= 'table' then return end
        for _, entry in ipairs(list) do
            local tot = tonumber(entry.total) or 0
            if tot > best_total then
                best_total = tot
                best_avg = tonumber(entry.average) or 0
                local name = entry.name
                if not name and resources and resources[table_name] and entry.id then
                    local res_row = resources[table_name][entry.id]
                    if res_row then name = res_row.en or res_row.name end
                end
                best_name = name or (prefix .. ' #' .. tostring(entry.id or '?'))
            end
        end
    end
    scan(abilities.weapon_skills, 'weapon_skills', 'WS')
    scan(abilities.spells, 'spells', 'Spell')
    if not best_name or best_total <= 0 then return '-' end
    return best_name .. ' ' .. compact_num(best_avg)
end

local function sort_and_cap_players(players, max_rows, player_id)
    local sorted = {}
    local total_damage = 0
    local sc_mb_damage = 0
    for _, row in ipairs(players or {}) do
        if type(row) == 'table' then
            sorted[#sorted + 1] = row
            total_damage = total_damage + (tonumber(row.total_damage) or 0)
            local d = row.damage or {}
            sc_mb_damage = sc_mb_damage + (tonumber(d.skillchains) or 0) + (tonumber(d.magic_bursts) or 0)
        end
    end
    table.sort(sorted, function(a, b)
        local da, db = tonumber(a.total_damage) or 0, tonumber(b.total_damage) or 0
        if da ~= db then return da > db end
        return (tonumber(a.id) or 0) < (tonumber(b.id) or 0)
    end)

    local shown = {}
    local limit = math.max(1, math.min(18, math.floor(tonumber(max_rows) or 8)))
    local self_seen = false
    for i = 1, math.min(#sorted, limit) do
        local r = sorted[i]
        shown[#shown + 1] = {rank = i, row = r}
        if player_id and r.id == player_id then self_seen = true end
    end
    -- Pin the local player at the bottom if they fell outside Top N in an alliance.
    if player_id and not self_seen and #sorted > limit then
        for i = limit + 1, #sorted do
            if sorted[i].id == player_id then
                shown[limit] = {rank = i, row = sorted[i], pinned = true}
                break
            end
        end
    end
    return shown, #sorted, total_damage, sc_mb_damage
end

function Board.new(config)
    config = config or {}
    local self = setmetatable({
        root = config.root or '',
        pieces_mod = config.pieces,
        images = config.images,
        texts = config.texts,
        themes = config.themes or {},
        materials = config.materials or MATERIALS,
        clock = config.clock or os.clock,
        resources = config.resources,
        -- Single authoritative position owned by the board.
        x = math.floor(tonumber(config.x) or 24),
        y = math.floor(tonumber(config.y) or 260),
        width = 0,
        height = 0,
        visible = false,
        last_draw = -math.huge,
        last_sig = nil,
        view = nil,
        reset_hit = nil,
        run_hit = nil,
        press = nil,
        reset_clicked = nil,
        run_clicked = nil,
        reset_armed_until = nil,
        reset_confirm_seconds = tonumber(config.reset_confirm_seconds) or 3.0,
    }, Board)
    return self
end

function Board:set_position(x, y)
    local nx, ny = math.floor(tonumber(x) or self.x), math.floor(tonumber(y) or self.y)
    if nx ~= self.x or ny ~= self.y then
        local dx, dy = nx - self.x, ny - self.y
        if self.visible and self.view.translate then self.view:translate(dx, dy) end
        for _, hit in pairs{self.reset_hit or false, self.run_hit or false} do
            if hit then hit.x, hit.y = hit.x + dx, hit.y + dy end
        end
        self.x, self.y = nx, ny
        self.last_sig = nil
    end
end

function Board:is_reset_armed(now)
    return self.reset_armed_until ~= nil and (now or self.clock()) < self.reset_armed_until
end

function Board:disarm_reset()
    self.reset_armed_until, self.press, self.reset_clicked, self.run_clicked = nil, nil, nil, nil
end

local function inside(r, x, y)
    return r ~= nil and x >= r.x and x < r.x + r.w and y >= r.y and y < r.y + r.h
end

function Board:hit_reset(x, y)
    return self.visible and inside(self.reset_hit, x, y)
end

-- The Start / Pause button beside Reset (S72).
function Board:hit_run(x, y)
    return self.visible and inside(self.run_hit, x, y)
end

-- Window-thread safe: records click intent only; arming, reset dispatch and drawing happen in input().
function Board:mouse(kind, x, y, blocked)
    if kind == 1 then
        self.press = nil
        if not blocked then
            self.press = self:hit_reset(x, y) and 'reset' or self:hit_run(x, y) and 'run' or nil
            if self.press then return true end
        end
    elseif self.press and (kind == 0 or kind == 2) then
        if kind == 2 then
            local pressed = self.press
            self.press = nil
            if pressed == 'reset' and self:hit_reset(x, y) then self.reset_clicked = true
            elseif pressed == 'run' and self:hit_run(x, y) then self.run_clicked = true end
        end
        return true
    end
end

-- Game-thread step: expires the confirmation window or advances the two-step Reset guard.
-- Start / Pause acts on one click (it loses nothing) and calls on_run('start' or 'pause').
-- Returns (needs_redraw, command_sent); a sent command redraws the board itself.
function Board:input(on_reset, on_run)
    local now = self.clock()
    if self.run_clicked then
        self:disarm_reset()
        if on_run then on_run(self.run_action) end
        return true, true
    end
    local expired = false
    if self.reset_armed_until and now >= self.reset_armed_until then
        self.reset_armed_until = nil
        expired = true
    end
    if self.reset_clicked then
        self.reset_clicked = nil
        if self.reset_armed_until and now < self.reset_armed_until then
            self.reset_armed_until = nil
            if on_reset then on_reset() end
            return true, true
        end
        self.reset_armed_until = now + self.reset_confirm_seconds
        return true, false
    end
    return expired, false
end

function Board:dock_style(opts)
    return resolve_theme(self, resolve_look(opts.look, opts.player_look), opts)
end

function Board:dock_readout(snapshot)
    local seconds = snapshot.active_seconds or 0
    if snapshot.mode == 'stopped' then return 'Ready' end
    if snapshot.mode == 'paused' then return 'Paused' end
    local total = 0
    for _, row in ipairs(snapshot.players or {}) do total = total + (row.total_damage or 0) end
    return compact_num(seconds > 0 and total/seconds or 0)
end

function Board:get_position()
    return self.x, self.y
end

function Board:bounds()
    if not self.visible or self.width <= 0 or self.height <= 0 then return nil end
    return {x = self.x, y = self.y, w = self.width, h = self.height}
end

function Board:layout_bounds(size, scale)
    if type(size) == 'table' then
        scale = size.scale
        size = size.size
    end
    local s = normalize_scale(scale)
    local width = math.floor((WIDTHS[size] or WIDTHS.medium) * s)
    local height = self.width == width and self.height > 0 and self.height
        or math.floor((size == 'small' and 22 or 26) * s)
            + math.floor(38 * s) + math.floor(8 * s) + math.floor(6 * s)
    return {x=self.x, y=self.y, w=width, h=height}
end

function Board:_ensure_view()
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

function Board:hide()
    self.visible = false
    self.reset_hit, self.run_hit = nil, nil
    self:disarm_reset()
    if self.view then self.view:hide() end
end

function Board:destroy()
    self.visible = false
    self.width, self.height = 0, 0
    self.reset_hit, self.run_hit = nil, nil
    self:disarm_reset()
    if self.view then
        self.view:destroy()
        self.view = nil
    end
end

-- Main entry point called by the addon on the collector character only.
-- Throttled to at most once per second unless visual options or state/run_id changed.
function Board:update(snapshot, opts)
    opts = opts or {}
    if opts.enabled == false or opts.hidden == true or type(snapshot) ~= 'table'
        or snapshot.state == 'disabled' then
        if self.visible then self:hide() end
        return false
    end

    if opts.x ~= nil or opts.y ~= nil then
        self:set_position(opts.x, opts.y)
    end

    local size = WIDTHS[opts.size] and opts.size or 'medium'
    local look = resolve_look(opts.look or 'framed', opts.player_look)
    local box = opts.box ~= false
    local scale = normalize_scale(opts.scale)
    local see_through = math.max(0, math.min(60, math.floor(tonumber(opts.see_through) or 0)))
    local default_cap = size == 'small' and 5 or 8
    local max_rows = math.max(1, math.min(18, math.floor(tonumber(opts.max_rows) or default_cap)))
    local font = type(opts.font) == 'string' and opts.font ~= '' and opts.font ~= 'global' and opts.font or 'Segoe UI'
    local mode = snapshot.mode or snapshot.state or 'stopped'
    local run_id = snapshot.run_id or 0
    local interval = tonumber(opts.interval) or 1.0

    local now = self.clock()
    if self.reset_armed_until and now >= self.reset_armed_until then
        self.reset_armed_until = nil
    end
    local reset_armed = self.reset_armed_until ~= nil

    local sig = table.concat({
        size, look, tostring(opts.theme or 'global'), tostring(opts.player_theme or ''),
        tostring(opts.global_theme or 'nexus'),
        tostring(box), string.format('%.3f', scale), tostring(see_through), tostring(max_rows),
        font, tostring(opts.font_override or ''), tostring(self.x), tostring(self.y),
        tostring(mode), tostring(run_id), tostring(reset_armed),
    }, '|')

    if self.visible and not opts.force and sig == self.last_sig and (now - self.last_draw) < interval then
        return false
    end

    local view = self:_ensure_view()
    if not view then return false end
    view.font_override = opts.font_override

    local theme, material, classic = resolve_theme(self, look, opts)
    local s = scale
    local width = math.floor(WIDTHS[size] * s)
    local pad = math.floor((size == 'small' and 9 or 11) * s)
    local x, y = self.x, self.y
    local left, right = x + pad, x + width - pad
    local inner = right - left
    local framed = look == 'framed'
    local text_style = {}
    if font ~= 'Segoe UI' then text_style.font = font end
    if classic and classic.stroke then
        text_style.width = 2
        text_style.stroke = classic.stroke
        text_style.stroke_alpha = box and 180 or 235
    elseif not box then
        text_style.width = 2
        text_style.stroke_alpha = 245
    end

    local players = snapshot.players or {}
    local shown, total_players, total_damage, sc_mb_damage = sort_and_cap_players(players, max_rows, opts.player_id)
    local seconds = tonumber(snapshot.active_seconds) or 0
    local party_dps = seconds > 0 and (total_damage / seconds) or 0
    local collector_name = opts.collector or ''
    local resources = opts.resources or self.resources

    local header_h = math.floor((size == 'small' and 22 or 26) * s)
    local col_h = size == 'small' and 0 or math.floor(16 * s)
    local row_h = math.floor((size == 'small' and 24 or 28) * s)
    local footer_h = math.floor((size == 'small' and 20 or 22) * s)
    local waiting = #shown == 0
    local body_h = waiting and math.floor(38 * s) or (col_h + #shown * row_h + math.floor(6 * s))
    local height = header_h + body_h + (waiting and math.floor(8 * s) or footer_h) + math.floor(6 * s)

    local dot_col = shade(theme, STATUS_DOTS[mode] or STATUS_DOTS.stopped)
    local gold_col = shade(theme, GOLD_ACCENT)
    local cyan_col = shade(theme, CYAN_ACCENT)
    local edge_col = theme.edge

    local btn_w = math.floor((reset_armed and 44 or 42) * s)
    local btn_h = math.floor((size == 'small' and 15 or 16) * s)
    local btn_x = right - btn_w - (material and math.floor(6 * s) or 0)
    local btn_y = y + math.floor((header_h - btn_h) / 2) + math.floor(s)
    self.reset_hit = {x = btn_x, y = btn_y, w = btn_w, h = btn_h}
    -- auto_paused is still on (it counts again at the next fight), so it offers Pause like running does.
    local parser_off = mode == 'stopped' or mode == 'paused'
    self.run_action = parser_off and 'start' or 'pause'
    local run_w = math.floor(42 * s)
    local run_x = btn_x - math.floor(4 * s) - run_w
    self.run_hit = {x = run_x, y = btn_y, w = run_w, h = btn_h}

    view:begin(theme, s, see_through)
    if opts.draggable then
        view:catch_clicks(x, y, width, height)
    else
        view:catch_clicks(run_x, btn_y, btn_x + btn_w - run_x, btn_h)
    end

    -- Outer box / frame / classic / box-OFF treatment
    if box then
        view:panel(x, y, width, height, framed and edge_col or nil)
        if look == 'panel' then
            local inset = math.max(2, math.floor(3 * s))
            view:header(x + inset, y + inset, width - 2 * inset, header_h)
        elseif framed then
            view:image(x + 9 * s, y + 2 * s, width - 18 * s, math.max(1, math.floor(s)), edge_col, 215)
            if material then
                draw_material_marks(view, x, y + 3 * s, width, s, edge_col, theme, material)
            end
        end
    elseif framed then
        local hair_y = y + header_h + math.floor(2 * s)
        local inset = material and (12 * s) or 0
        local hair_w = math.max(1, inner - 2 * inset)
        view:image(left + inset, hair_y + math.max(1, math.floor(s)), hair_w, math.max(1, math.floor(s)), theme.outline, 140)
        view:image(left + inset, hair_y, hair_w, math.max(1, math.floor(s)), edge_col, 225)
        if material then
            draw_material_marks(view, left - 8 * s, hair_y - 4 * s, inner + 16 * s, s, edge_col, theme, material)
        end
    end

    -- Header row
    local dot_sz = math.max(4, math.floor(6 * s))
    local hdr_text_y = y + math.floor((size == 'small' and 5 or 7) * s)
    view:pill(left, hdr_text_y + math.floor(4 * s), dot_sz, dot_sz, dot_col, 255)

    local clock_txt = format_clock(seconds)
    local status_tag = mode == 'paused' and 'PAUSED · '
        or (mode == 'stopped' and waiting and 'STOPPED · ')
        or (mode == 'auto_paused' and not waiting and 'IDLE · ')
        or (waiting and 'READY · ')
        or ''

    local dps_right = run_x - math.floor(7 * s)
    local buttons_w = btn_x + btn_w - run_x
    local mat_margin = material and math.floor(6 * s) or 0
    if size == 'small' then
        local title_txt = 'DPS  ' .. status_tag .. clock_txt
        -- 248 px has no room for the word beside two buttons; the dot and the button already say it.
        if status_tag ~= '' then title_txt = clock_txt end
        local title_max = math.max(math.floor(40 * s), inner - buttons_w - mat_margin - math.floor(66 * s))
        view:text(left + dot_sz + math.floor(5 * s), hdr_text_y, title_txt, 10, theme.text, true, title_max, false, nil, text_style)
        local dps_txt = waiting and (parser_off and 'Off' or 'Waiting') or (compact_num(party_dps) .. '/s')
        view:text(dps_right, hdr_text_y, dps_txt, 10, waiting and theme.muted or gold_col, true, nil, true, nil, text_style)
    else
        -- Two buttons leave less room, so the clock comes first; only Detailed has space for the state or name.
        local title_base = size == 'detailed' and total_players > 0 and ('Parser · Party (' .. total_players .. ')')
            or size == 'detailed' and 'Combat Parser' or 'Parser'
        local suffix = '  ' .. clock_txt
        if status_tag ~= '' and size == 'detailed' then
            suffix = '  ' .. status_tag .. clock_txt
        elseif collector_name ~= '' and size == 'detailed' then
            suffix = suffix .. ' · ' .. collector_name
        end
        local reserve = (size == 'detailed' and 144 or (waiting and 126 or 108)) * s
        local title_max = math.max(math.floor(80 * s), inner - buttons_w - mat_margin - math.floor(reserve))
        view:text(left + dot_sz + math.floor(6 * s), hdr_text_y, title_base .. suffix, 10, theme.text, true, title_max, false, nil, text_style)
        local right_txt = waiting and (parser_off and 'Press Start' or 'Waiting for combat') or ('Alli ' .. comma_int(party_dps) .. '/s')
        view:text(dps_right, hdr_text_y, right_txt, 10, waiting and gold_col or gold_col, true, nil, true, nil, text_style)
    end

    -- Two-step Reset control on the collector's board (calm pill -> amber "Sure?" confirmation).
    local btn_bg = reset_armed and shade(theme, RESET_WARN_BG) or theme.header
    local btn_rim = reset_armed and shade(theme, RESET_WARN_RIM) or edge_col
    local btn_txt_col = reset_armed and WHITE or theme.muted
    local btn_label = reset_armed and 'Sure?' or 'Reset'
    local btn_r = math.max(2, math.floor(3 * s))
    view:rounded(btn_x, btn_y, btn_w, btn_h, btn_bg, reset_armed and 245 or (box and 215 or 195), 'cap', btn_r)
    view:rounded(btn_x, btn_y, btn_w, btn_h, btn_rim, reset_armed and 255 or 155, 'edge', btn_r, true)
    view:text(btn_x + math.floor(6 * s), btn_y + math.floor((btn_h - 13 * s) / 2), btn_label, 8,
        btn_txt_col, reset_armed, btn_w - math.floor(8 * s), false, nil, text_style)

    -- Start / Pause: Start is lit in the accent so a parser that isn't counting is easy to spot.
    view:rounded(run_x, btn_y, run_w, btn_h, theme.header, box and 215 or 195, 'cap', btn_r)
    view:rounded(run_x, btn_y, run_w, btn_h, parser_off and cyan_col or edge_col, parser_off and 255 or 155, 'edge', btn_r, true)
    view:text(run_x + math.floor(6 * s), btn_y + math.floor((btn_h - 13 * s) / 2), parser_off and 'Start' or 'Pause', 8,
        parser_off and cyan_col or theme.muted, parser_off, run_w - math.floor(8 * s), false, nil, text_style)

    local cursor_y = y + header_h + math.floor(4 * s)

    if waiting then
        local msg = parser_off and 'Not counting. Press Start to begin.' or collector_name ~= ''
            and ('Listening on ' .. collector_name .. ' - engage an enemy to begin counting.')
            or 'Waiting for combat - engage an enemy to begin counting.'
        view:text(left, cursor_y + math.floor(8 * s), msg, 9, theme.muted, false, inner, false, nil, text_style)
        view:finish()
        self.width, self.height = width, height
        self.visible = true
        self.last_draw, self.last_sig = now, sig
        return true
    end

    -- Column headers for Medium & Detailed
    if size == 'medium' then
        local x_total = right - math.floor(110 * s)
        local x_share = right - math.floor(54 * s)
        view:text(left, cursor_y, 'PLAYER', 8, theme.muted, true, inner * 0.48, false, nil, text_style)
        view:text(x_total, cursor_y, 'TOTAL', 8, theme.muted, true, nil, true, nil, text_style)
        view:text(x_share, cursor_y, 'SHARE', 8, theme.muted, true, nil, true, nil, text_style)
        view:text(right, cursor_y, 'DPS', 8, theme.muted, true, nil, true, nil, text_style)
        cursor_y = cursor_y + col_h
    elseif size == 'detailed' then
        local x_total = left + math.floor(182 * s)
        local x_pct = left + math.floor(226 * s)
        local x_dps = left + math.floor(278 * s)
        local x_hit = left + math.floor(322 * s)
        local x_crit = left + math.floor(366 * s)
        view:text(left, cursor_y, 'PLAYER', 8, theme.muted, true, math.floor(130 * s), false, nil, text_style)
        view:text(x_total, cursor_y, 'TOTAL', 8, theme.muted, true, nil, true, nil, text_style)
        view:text(x_pct, cursor_y, '%', 8, theme.muted, true, nil, true, nil, text_style)
        view:text(x_dps, cursor_y, 'DPS', 8, theme.muted, true, nil, true, nil, text_style)
        view:text(x_hit, cursor_y, 'HIT%', 8, theme.muted, true, nil, true, nil, text_style)
        view:text(x_crit, cursor_y, 'CRIT%', 8, theme.muted, true, nil, true, nil, text_style)
        view:text(right, cursor_y, 'TOP ABILITY', 8, theme.muted, true, nil, true, nil, text_style)
        cursor_y = cursor_y + col_h
    end

    local leader_dmg = math.max(1, tonumber(shown[1].row.total_damage) or 1)
    local rank_palette = classic and classic.rank or (theme.light and RANK_COLORS_LIGHT or RANK_COLORS_DARK)
    local bar_h = classic and math.floor((size == 'small' and 7 or 8) * s) or math.floor((size == 'small' and 5 or 6) * s)

    for idx, entry in ipairs(shown) do
        local row = entry.row
        local rank = entry.rank
        local dmg = tonumber(row.total_damage) or 0
        local share_pct = total_damage > 0 and (dmg * 100 / total_damage) or 0
        local row_dps = tonumber(row.dps) or (seconds > 0 and dmg / seconds or 0)
        local is_self = opts.player_id and row.id == opts.player_id
        local bar_col = rank_palette[math.min(rank, #rank_palette)]
        local name_col = is_self and cyan_col or theme.text
        local bar_fill = math.max(0, math.min(1, dmg / leader_dmg))

        if size == 'small' then
            local name_txt = string.format('%d. %s', rank, row.name or 'Player')
            local val_txt = string.format('%s (%d%%)', comma_int(row_dps), math.floor(share_pct + 0.5))
            view:text(left, cursor_y, name_txt, 9, name_col, rank == 1 or is_self, inner * 0.54, false, nil, text_style)
            view:text(right, cursor_y, val_txt, 9, theme.text, rank == 1, nil, true, nil, text_style)
            local by = cursor_y + math.floor(15 * s)
            if classic then
                draw_classic_bar(view, look, classic, left, by, inner, bar_h, bar_fill, bar_col, box)
            else
                view:bar(left, by, inner, bar_h, bar_fill, bar_col, nil, nil, not box)
            end
        elseif size == 'medium' then
            local x_total = right - math.floor(110 * s)
            local x_share = right - math.floor(54 * s)
            local prefix = is_self and '* ' or ''
            local job_tag = row.job and (' ' .. row.job) or ''
            view:text(left, cursor_y, prefix .. (row.name or 'Player') .. job_tag, 10, name_col, rank == 1 or is_self,
                inner * 0.46, false, nil, text_style)
            view:text(x_total, cursor_y, compact_num(dmg), 9, theme.text, false, nil, true, nil, text_style)
            view:text(x_share, cursor_y, string.format('%.1f%%', share_pct), 9, theme.muted, false, nil, true, nil, text_style)
            view:text(right, cursor_y, comma_int(row_dps), 10, theme.text, true, nil, true, nil, text_style)
            local by = cursor_y + math.floor(17 * s)
            if classic then
                draw_classic_bar(view, look, classic, left, by, inner, bar_h, bar_fill, bar_col, box)
            else
                view:bar(left, by, inner, bar_h, bar_fill, bar_col, nil, nil, not box)
            end
        else
            local x_total = left + math.floor(182 * s)
            local x_pct = left + math.floor(226 * s)
            local x_dps = left + math.floor(278 * s)
            local x_hit = left + math.floor(322 * s)
            local x_crit = left + math.floor(366 * s)
            local prefix = is_self and '* ' or ''
            local job_tag = row.job and (' ' .. row.job) or ''
            local hits = tonumber(row.hits) or 0
            local misses = tonumber(row.misses) or 0
            local crits = tonumber(row.crits) or 0
            local hit_pct = (hits + misses) > 0 and string.format('%d%%', math.floor(hits * 100 / (hits + misses) + 0.5)) or '-'
            local crit_pct = hits > 0 and string.format('%d%%', math.floor(crits * 100 / hits + 0.5)) or '-'
            local top_ab = top_ability_text(row, resources)

            view:text(left, cursor_y, prefix .. (row.name or 'Player') .. job_tag, 10, name_col, rank == 1 or is_self,
                math.floor(126 * s), false, nil, text_style)
            view:text(x_total, cursor_y, compact_num(dmg), 9, theme.text, false, nil, true, nil, text_style)
            view:text(x_pct, cursor_y, string.format('%.1f%%', share_pct), 9, theme.muted, false, nil, true, nil, text_style)
            view:text(x_dps, cursor_y, comma_int(row_dps), 10, theme.text, true, nil, true, nil, text_style)
            view:text(x_hit, cursor_y, hit_pct, 9, theme.muted, false, nil, true, nil, text_style)
            view:text(x_crit, cursor_y, crit_pct, 9, theme.muted, false, nil, true, nil, text_style)
            view:text(right, cursor_y, top_ab, 9, theme.text, false, math.floor(132 * s), true, nil, text_style)
            local by = cursor_y + math.floor(17 * s)
            draw_stacked_bar(view, left, by, inner, bar_h, row, leader_dmg, theme, box, classic, look)
        end

        cursor_y = cursor_y + row_h
    end

    -- Footer row
    local foot_y = cursor_y + math.floor(4 * s)
    if box then
        view:image(left, foot_y - math.floor(3 * s), inner, math.max(1, math.floor(s)), theme.track, 160)
    end
    if size == 'small' then
        local hidden_count = math.max(0, total_players - #shown)
        local foot = hidden_count > 0
            and string.format('+%d more · %s total', hidden_count, compact_num(total_damage))
            or string.format('%s total · %d active', compact_num(total_damage), total_players)
        view:text(right, foot_y, foot, 8, theme.muted, false, inner, true, nil, text_style)
    elseif size == 'medium' then
        local left_foot = (mode == 'paused' or mode == 'auto_paused')
            and ('Paused · ' .. compact_num(total_damage) .. ' total')
            or string.format('Total %s · %d active', compact_num(total_damage), total_players)
        view:text(left, foot_y, left_foot, 8, theme.muted, false, inner * 0.58, false, nil, text_style)
        view:text(right, foot_y, 'Alli DPS ' .. comma_int(party_dps), 8, theme.muted, false, nil, true, nil, text_style)
    else
        local src_colors = theme.light and SOURCE_COLORS_LIGHT or SOURCE_COLORS_DARK
        local lx = left
        local sw = math.max(3, math.floor(5 * s))
        for _, item in ipairs(LEGEND_ITEMS) do
            view:pill(lx, foot_y + math.floor(4 * s), sw, sw, src_colors[item.key], 255)
            local tw = view:text(lx + sw + math.floor(3 * s), foot_y, item.label, 8, theme.muted, false, nil, false, nil, text_style)
            lx = lx + sw + math.floor(3 * s) + math.max(math.floor(24 * s), tw) + math.floor(8 * s)
        end
        local sc_pct = total_damage > 0 and (sc_mb_damage * 100 / total_damage) or 0
        local right_foot = string.format('Total %s · SC+MB %.1f%%', compact_num(total_damage), sc_pct)
        view:text(right, foot_y, right_foot, 8, theme.muted, false, nil, true, nil, text_style)
    end

    view:finish()
    self.width, self.height = width, height
    self.visible = true
    self.last_draw, self.last_sig = now, sig
    return true
end

return Board
