local View = {}
View.width = 390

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

local function shade(theme, color)
    return color[theme.light and 2 or 1]
end

local function percent(hp)
    return math.max(0, math.min(100, hp or 0))
end

local function icons(ids, paths)
    local row = {}
    for _, id in ipairs(ids) do
        local path = paths(id)
        if path then row[#row + 1] = path end
    end
    return row
end

function View.draw(view, data)
    local t, scale, theme = data.target, data.scale, data.theme
    local width = math.floor(View.width * math.max(1, scale))
    local line = math.floor(22 * math.max(1, scale))
    local x, y = data.x, data.y
    local left, right = x + 11, x + width - 11
    local buffs = icons(data.buffs, data.icon)
    local debuffs = icons(data.debuffs, data.icon)
    local status_height = 25
    local inner = width - 22
    local tile = 21
    local icon_step = 25
    local bars_y = y + line + 13
    local row_y = bars_y + 17
    local height = row_y - y + 5 + (data.victim and line or 0) + (data.cast and line or 0)
        + (#buffs > 0 and status_height or 0) + (#debuffs > 0 and status_height or 0)
    local hp = percent(t.hpp)
    local name_color = data.claim == 'dead' and shade(theme, dead)
        or claims[data.claim] and shade(theme, claims[data.claim]) or theme.text

    view:begin(theme, scale, data.see_through)
    view:panel(x, y, width, height)
    view:header(x + 3, y + 3, width - 6, line + 5)
    view:text(left, y + 5, t.name, 14, name_color, true, width * 0.53)
    view:text(left + width * 0.55, y + 7,
        data.enemy and string.format('%s   %03X', data.level and ('Lv.' .. data.level) or 'Lv. ?', t.index) or '',
        11, theme.muted, false, width * 0.28)
    view:text(right, y + 5, hp .. '%', 13, theme.text, true, nil, true)
    local health = hp <= 25 and red or hp <= 50 and yellow or green
    view:bar(left, bars_y, inner, 9, hp / 100, shade(theme, health), data.trail / 100, data.fade)

    if data.victim then
        local bar_x = left + inner * 0.62
        local you = data.victim.id == data.player_id
        view:text(left, row_y, 'Targeting ' .. (you and 'you' or data.victim.name), 11,
            you and shade(theme, red) or theme.text, true, inner * 0.59)
        view:bar(bar_x, row_y + 5 * scale, right - bar_x, 6, percent(data.victim.hpp) / 100, shade(theme, blue))
        row_y = row_y + line
    end
    if data.cast then
        local cast = data.cast
        local progress = cast.duration > 0 and math.min(1, (data.now - cast.start) / cast.duration) or 1
        local bar_x = left + inner * 0.62
        view:text(left, row_y, cast.label .. ' ' .. cast.name, 11, shade(theme, gold), false, inner * 0.59)
        view:bar(bar_x, row_y + 5 * scale, right - bar_x, 6, progress, shade(theme, gold))
        row_y = row_y + line
    end
    local function status_row(label, paths, tint)
        if #paths == 0 then return end
        local start = left + math.floor(62 * math.max(1, scale))
        view:text(left, row_y + 2, label, 11, theme.muted)
        for i = 1, math.min(#paths, math.floor((right - start + 4) / icon_step)) do
            view:icon_tile(start + (i - 1) * icon_step, row_y, tile, tint, paths[i])
        end
        row_y = row_y + status_height
    end
    status_row('Buffs', buffs, shade(theme, green))
    status_row('Debuffs', debuffs, shade(theme, red))
    view:finish()
    return width, height
end

return View
