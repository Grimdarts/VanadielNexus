local View = {}
View.width = 390

local white = {255, 255, 255}
local shadow = {6, 10, 18}
local trail_tint = {220, 226, 238}

local claims = {
    party = {{255, 171, 167}, {126, 25, 32}},
    other = {{222, 184, 255}, {85, 43, 126}},
}
local dead = {{197, 202, 212}, {77, 81, 94}}
local gold = {{255, 214, 123}, {109, 61, 9}}
local green = {{98, 210, 121}, {31, 118, 58}}
local yellow = {{249, 202, 91}, {151, 95, 14}}
local red = {{249, 108, 112}, {164, 44, 48}}
local blue = {{120, 186, 245}, {44, 102, 161}}

local classic_specs = {
    ffxi = {
        cap_w = 5,
        theme = {
            panel = {28, 35, 62}, header = {42, 52, 86}, edge = {112, 134, 178},
            text = {245, 248, 255}, muted = {196, 208, 230}, outline = {8, 12, 24},
            track = {58, 66, 102}, alpha = 224, light = false,
        },
        hp = {green = {104, 222, 124}, yellow = {250, 202, 88}, red = {242, 92, 98}},
        victim_fg = 'tp_fg.png',
        cast_fg = 'mp_fg.png',
    },
    ffxiv = {
        cap_w = 5,
        theme = {
            panel = {31, 25, 19}, header = {48, 39, 28}, edge = {198, 158, 92},
            text = {255, 248, 232}, muted = {218, 200, 164}, outline = {80, 70, 30},
            track = {62, 50, 38}, alpha = 228, light = false,
        },
        hp = {green = {138, 214, 58}, yellow = {248, 188, 42}, red = {236, 76, 84}},
        victim_tint = {106, 186, 238},
        cast_fg = 'tp_fg.png',
        stroke = {80, 70, 30},
    },
    ['ffxiv-legacy'] = {
        cap_w = 6,
        theme = {
            panel = {26, 30, 38}, header = {40, 46, 58}, edge = {166, 174, 186},
            text = {242, 246, 252}, muted = {192, 200, 212}, outline = {10, 13, 20},
            track = {50, 54, 62}, alpha = 226, light = false,
        },
        hp = {green = {104, 222, 124}, yellow = {250, 202, 88}, red = {242, 92, 98}},
        victim_fg = 'tp_fg.png',
        cast_fg = 'mp_fg.png',
    },
}

local function shade(theme, color)
    return color[theme.light and 2 or 1]
end

local function percent(hp)
    return math.max(0, math.min(100, hp or 0))
end

local function icons(ids, paths, labels)
    local row = {}
    for _, id in ipairs(ids) do
        local path = paths(id)
        if path then row[#row + 1] = {path = path, timer = labels and labels[id]} end
    end
    return row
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
    else
        for _, dx in ipairs{8, width / s - 16} do
            view:image(x + dx * s, y + s, 8 * s, 7 * s, edge, 255, view.art .. 'material_rune.png')
        end
    end
end

local function draw_classic_bar(view, look, spec, bx, by, bw, bh, fill, tint, fg_file, trail, fade, box)
    local dir = view.art .. 'classic/' .. look .. '/'
    local cap_w = math.max(3, math.floor(spec.cap_w * bh / 12 + 0.5))
    local mid_w = math.max(1, bw - 2 * cap_w)
    if not box then
        view:image(bx + 1, by + bh, math.max(1, bw - 2), 1, shadow, 150)
    end
    view:image(bx, by, cap_w, bh, white, 255, dir .. 'cap_l.png')
    view:image(bx + cap_w, by, mid_w, bh, white, 255, dir .. 'track_mid.png')
    view:image(bx + bw - cap_w, by, cap_w, bh, white, 255, dir .. 'cap_r.png')

    local inset_x = math.max(2, cap_w - 1)
    local inset_y = math.max(1, math.floor(bh * 2 / 12 + 0.5))
    local fill_w = math.max(0, bw - 2 * inset_x)
    local fill_h = math.max(2, bh - 2 * inset_y)
    if trail and fade and fade > 0 then
        view:image(bx + inset_x, by + inset_y, fill_w * trail, fill_h, trail_tint, fade, dir .. 'bar_fill.png')
    end
    if fill > 0 then
        if fg_file then
            view:image(bx + inset_x, by + inset_y, fill_w * fill, fill_h, white, 255, dir .. fg_file)
        else
            view:image(bx + inset_x, by + inset_y, fill_w * fill, fill_h, tint, 255, dir .. 'bar_fill.png')
        end
    end
end

function View.draw(view, data, host, player)
    local t, s = data.target, data.scale
    local look = data.look or 'panel'
    local box = data.box ~= false
    local classic = classic_specs[look]
    local framed = look == 'framed'
    local theme = classic and classic.theme or data.theme
    local material = framed and data.material or nil

    local base_width = math.floor(View.width * s)
    local line = math.floor(22 * s)
    local pad = math.floor(11 * s)
    local base_inner = base_width - 2 * pad
    local hp_len = math.max(0.6, math.min(1.6, tonumber(data.hp_length) or 1))
    local hp_w = math.max(1, math.floor(base_inner * hp_len + 0.5))
    local width = math.max(base_width, hp_w + 2 * pad)
    local status = view.target_status
    if not status or status.buffs ~= data.buffs or status.debuffs ~= data.debuffs
        or status.labels ~= data.debuff_labels then
        status = {buffs = data.buffs, debuffs = data.debuffs, labels = data.debuff_labels,
            buff_icons = icons(data.buffs, data.icon), debuff_icons = icons(data.debuffs, data.icon, data.debuff_labels)}
        view.target_status = status
    end
    local buffs, debuffs = status.buff_icons, status.debuff_icons
    local tile = math.floor(24 * s)
    local icon_step = math.floor(30 * s)
    local status_height = math.floor(36 * s)
    local per_row = math.max(1, math.floor((width - 2 * pad - math.floor(62 * s) + math.floor(6 * s)) / icon_step))
    -- A player's buffs go on as many lines as they need. An enemy's stay on one.
    local wrap_step = math.floor(28 * s)
    local function status_size(count)
        if count == 0 then return 0 end
        return status_height + (data.wrap and math.ceil(count / per_row) - 1 or 0) * wrap_step
    end
    local hp_bar_h = classic and math.floor(12 * s) or math.floor(9 * s)
    local sub_bar_h = classic and math.floor(10 * s) or math.floor(6 * s)
    local bars_top = line + math.floor(13 * s)
    local row_top = bars_top + hp_bar_h + math.floor(8 * s)
    local height = row_top + math.floor(5 * s)
        + (data.victim and line or 0) + (data.cast and line or 0)
        + status_size(#buffs) + status_size(#debuffs)
    local x, y = data.x, data.y
    if host then x, y = host:position('target', player, data.now, width, height, 110) end
    local left, right = x + pad, x + width - pad
    local inner = right - left
    local bars_y, row_y = y + bars_top, y + row_top

    local hp = percent(t.hpp)
    local low = framed and hp > 0 and hp <= 25
    local warn = shade(theme, red)
    local edge = low and warn or theme.edge
    local name_color = data.claim == 'dead' and shade(theme, dead)
        or claims[data.claim] and shade(theme, claims[data.claim]) or theme.text
    local display_name = (low and '! ' or '') .. t.name
    local text_style
    if classic and classic.stroke then
        text_style = {width = 2, stroke = classic.stroke, stroke_alpha = box and 180 or 235}
    elseif not box then
        text_style = {width = 2, stroke_alpha = 245}
    end

    view:begin(theme, s, data.see_through)
    if box then
        view:panel(x, y, width, height, framed and edge or nil)
        if look == 'panel' then
            view:header(x + 3, y + 3, width - 6, line + 5)
        elseif framed then
            view:image(x + 9 * s, y + 2 * s, width - 18 * s, math.max(1, math.floor(s)), edge, 215)
            if material then
                draw_material_marks(view, x, y + 3 * s, width, s, edge, theme, material)
            end
        end
    elseif framed then
        local hair_y = y + line + math.floor(8 * s)   -- F27: clear of the name's baseline
        local inset = material and (12 * s) or 0
        local hair_w = math.max(1, inner - 2 * inset)
        view:image(left + inset, hair_y + math.max(1, math.floor(s)), hair_w, math.max(1, math.floor(s)), theme.outline, 140)
        view:image(left + inset, hair_y, hair_w, math.max(1, math.floor(s)), edge, 225)
        if material then
            draw_material_marks(view, left - 8 * s, hair_y - 4 * s, inner + 16 * s, s, edge, theme, material)
        end
    end

    -- F27: with no box, Framed's line sits under the name, so the top row rides a little higher.
    local lift = (framed and not box) and math.floor(3 * s) or 0
    view:text(left, y + math.floor(5 * s) - lift, display_name, 14, name_color, true, width * 0.53, false, nil, text_style)
    view:text(left + width * 0.55, y + math.floor(7 * s) - lift,
        data.enemy and string.format('%s   %03X', data.level and ('Lv.' .. data.level) or 'Lv. ?', t.index) or '',
        11, theme.muted, false, width * 0.28, false, nil, text_style)
    view:text(right, y + math.floor(5 * s) - lift, hp .. '%', 13, low and warn or theme.text, true, nil, true, nil, text_style)

    local hp_key = (data.always_red or hp <= 25) and 'red' or hp <= 50 and 'yellow' or 'green'
    if classic then
        draw_classic_bar(view, look, classic, left, bars_y, hp_w, hp_bar_h,
            hp / 100, classic.hp[hp_key], nil, (data.trail or hp) / 100, data.fade, box)
    else
        local health = hp_key == 'red' and red or hp_key == 'yellow' and yellow or green
        view:bar(left, bars_y, hp_w, hp_bar_h, hp / 100, shade(theme, health),
            (data.trail or hp) / 100, data.fade, not box)
        if low then
            local fill_px = math.floor(hp_w * (hp / 100))
            local stripe_w = math.max(1, math.floor(s))
            for stripe = 4, fill_px - 2, math.max(4, math.floor(6 * s)) do
                view:image(left + stripe, bars_y, stripe_w, hp_bar_h, theme.outline, 135)
            end
        end
    end

    if data.victim then
        local bar_x = left + inner * 0.62
        local you = data.victim.id == data.player_id
        view:text(left, row_y, 'Targeting ' .. (you and 'you' or data.victim.name), 11,
            you and shade(theme, red) or theme.text, true, inner * 0.59, false, nil, text_style)
        if classic then
            draw_classic_bar(view, look, classic, bar_x, row_y + math.floor(4 * s), right - bar_x, sub_bar_h,
                percent(data.victim.hpp) / 100, classic.victim_tint, classic.victim_fg, nil, 0, box)
        else
            view:bar(bar_x, row_y + 5 * s, right - bar_x, sub_bar_h,
                percent(data.victim.hpp) / 100, shade(theme, blue), nil, nil, not box)
        end
        row_y = row_y + line
    end
    if data.cast then
        local cast = data.cast
        local progress = cast.duration > 0 and math.min(1, (data.now - cast.start) / cast.duration) or 1
        local bar_x = left + inner * 0.62
        view:text(left, row_y, cast.label .. ' ' .. cast.name, 11, shade(theme, gold), false, inner * 0.59, false, nil, text_style)
        if classic then
            draw_classic_bar(view, look, classic, bar_x, row_y + math.floor(4 * s), right - bar_x, sub_bar_h,
                progress, nil, classic.cast_fg, nil, 0, box)
        else
            view:bar(bar_x, row_y + 5 * s, right - bar_x, sub_bar_h,
                progress, shade(theme, gold), nil, nil, not box)
        end
        row_y = row_y + line
    end
    local function status_row(label, entries, tint)
        if #entries == 0 then return end
        local start = left + math.floor(62 * s)
        view:text(left, row_y + math.floor(4 * s), label, 11, theme.muted, false, nil, false, nil, text_style)
        for i = 1, data.wrap and #entries or math.min(#entries, per_row) do
            local entry, tile_x = entries[i], start + (i - 1) % per_row * icon_step
            view:icon_tile(tile_x, row_y + math.floor((i - 1) / per_row) * wrap_step, tile, tint, entry.path)
            if entry.timer then
                -- The existing text pool forwards changes only. No timer strings are formatted here.
                local inset = math.floor((tile - #entry.timer * 5 * s) / 2)
                view:text(tile_x + inset, row_y + tile + math.floor(s), entry.timer, 9,
                    theme.text, false, nil, false, nil, text_style)
            end
        end
        row_y = row_y + status_size(#entries)
    end
    status_row('Buffs', buffs, shade(theme, green))
    status_row('Debuffs', debuffs, shade(theme, red))
    view:finish()
    return width, height, x, y
end

return View
