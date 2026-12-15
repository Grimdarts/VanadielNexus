local View = {width=460}

local phases = {WAIT={248,113,113}, ['GO!']={74,222,128}, BURST={96,165,250}}
local colors = {
    Fire={'F87171','A62C30'}, Ice={'7DD3FC','205878'}, Wind={'4ADE80','21683A'},
    Earth={'E7B865','755017'}, Lightning={'C084FC','653A98'}, Water={'4D85E8','22447C'},
    Light={'FFFFFF','514A37'}, Dark={'8964C4','432266'},
    Fusion={'FB923C','8C4013'}, Fragmentation={'80DBA7','216546'},
    Distortion={'82CBF6','2C5978'}, Gravitation={'BC9BE8','58407E'},
    Radiance={'FFD75C','795309'}, Umbra={'BD9CED','53377B'},
}
local chain_light = {'FFD75C','795309'}
local violet = {206,178,255}
local purple = {Darkness=true, ['Double Darkness']=true, Gravitation=true, Compression=true}
local amber = {245,158,11}
local ink = {20,19,28}
local centered = {center=true}
local light_pills = {
    Fire={'FCD4CE','84161A','D6847C'}, Ice={'D0F2FF','0E4060','70B2D2'},
    Wind={'CCF2D6','104C26','70B284'}, Earth={'F4D694','4C2E08','B88E4A'},
    Lightning={'E8D6FC','481E76','A480CE'}, Water={'92B4F0','0D2A61','537AC1'},
    Light={'FFFDF6','362E20','BAAC90'}, Dark={'E0CCF4','341458','9A7ABE'},
}
local pill_widths = {Fire=92, Ice=92, Wind=96, Earth=98, Lightning=126, Water=100, Light=94, Dark=96}
local equivalent = {
    Liquefaction='Fire', Induration='Ice', Detonation='Wind', Scission='Earth',
    Impaction='Lightning', Reverberation='Water', Transfixion='Light', Compression='Dark',
    Darkness='Dark', ['Double Light']='Light', ['Double Darkness']='Dark',
}

function View.height(rows)
    return 179 + math.max(1, rows) * 24
end

local function burst_row(view, data, x, y, scale)
    local elements = data.elements
    local count, total = #elements, 0
    for _, element in ipairs(elements) do total = total + pill_widths[element] end
    local left = 14
    for _, element in ipairs(elements) do
        local w
        if count == 4 then w = 408 * pill_widths[element] / total
        elseif count == 2 then w = element == 'Lightning' and 124 or 108
        else w = element == 'Lightning' and 136 or 120 end
        local fill, fg = view.color(colors[element][1]), ink
        local border
        if data.theme.light then
            local shades = light_pills[element]
            fill, fg, border = view.color(shades[1]), view.color(shades[2]), view.color(shades[3])
        elseif element == 'Dark' then
            fill, fg = {72,39,115}, {255,255,255}
        end
        local px, py = x + left * scale, y + 51 * scale
        local radius = math.floor(7 * scale + .5)
        if border then
            view:rounded(px, py, w * scale, 30 * scale, border, 255, 'cap', radius)
        end
        local inset = border and 1 or 0
        view:rounded(px + inset, py + inset, w * scale - 2 * inset, 30 * scale - 2 * inset,
            fill, 255, 'cap', radius - inset)
        local glyph = data.glyphs[element]
        local cx = px + w / 2 * scale
        local label_width = view:text(cx + (glyph and 9 * scale or 0), y + 66 * scale, element, 13,
            fg, true, (w - (glyph and 24 or 8)) * scale, false, fill, centered)
        if glyph then
            view:image(cx - label_width / 2 - 9 * scale, y + 59.5 * scale, 13 * scale, 13 * scale, fg, 255, glyph)
        end
        left = left + w + (count == 4 and 8 or 10)
    end
    if count < 4 then
        view:text(x + 446 * scale, y + 59 * scale, 'MAGIC BURST', 11, data.theme.muted, true, nil, true)
    end
end

function View.draw(view, data)
    local x, y, theme = data.x, data.y, data.theme
    local scale = data.scale
    local chain = data.chain
    local function color(name, light, result)
        if not light and not theme.light and result and purple[name] then return violet end
        local shades = result and (name == 'Light' or name == 'Double Light') and chain_light
            or colors[equivalent[name] or name]
        return shades and view.color(shades[light and 2 or 1]) or theme.text
    end
    local function text(px, py, value, size, rgb, bold, width, right, stroke)
        return view:text(x + px * scale, y + py * scale, value, size, rgb,
            bold, width and width * scale, right, stroke)
    end
    local width = View.width
    local hero = data.hero
    local warning = hero and data.phase == 'BURST' and data.remaining <= 2
    local phase = warning and amber or phases[data.phase]
    local chain_color = chain.result and color(chain.result, theme.light, true) or theme.text
    local height = View.height(#data.rows)
    view:begin(theme, scale, data.see_through, data.opacity)
    view:panel(x, y, width * scale, height * scale, warning and amber or chain.result and chain_color)
    view:header(x + 3 * scale, y + 3 * scale, (width - 6) * scale, 32 * scale)
    text(14, 9, 'SKILLCHAIN', 13, chain_color, true)
    local timer = data.phase .. ' ' .. data.seconds
    view:rounded(x + 362 * scale, y + 8 * scale, 84 * scale, 22 * scale,
        phase, 255, 'cap', math.floor(6 * scale + .5))
    view:text(x + 404 * scale, y + 19 * scale, timer, 11, ink, true, 76 * scale, false, phase, centered)
    if hero then burst_row(view, data, x, y, scale) end
    view:bar(x + 14 * scale, y + (hero and 39 or 40) * scale,
        (width - 28) * scale, (hero and 5 or 4) * scale, data.fill, phase)

    if chain.result then
        local used = text(14, hero and 90 or 53, chain.result, hero and 18 or 20, chain_color, true)
        local label = 'Lv.' .. data.level
        local badge = color(chain.result, false, true)
        local left, middle = x + 22 * scale + used, y + (hero and 103 or 68) * scale
        view:pill(left, middle - 10 * scale, 44 * scale, 20 * scale, badge)
        view:text(left + 22 * scale, middle, label, 11, ink, true, nil, false, badge, centered)
        text(width - 14, hero and 96 or 61, 'Step ' .. chain.step, 11, theme.muted, false, nil, true)
    else
        local left = 14
        for i, name in ipairs(chain.properties) do
            if i > 1 then left = left + text(left, 56, ' · ', 15, theme.muted) / scale end
            left = left + text(left, 56, name, 15, color(name, theme.light), true) / scale
        end
        text(width - 14, 61, 'Opened', 11, theme.muted, false, nil, true)
    end
    local attribution = chain.name .. ' · ' .. chain.move
    if chain.after then attribution = attribution .. ' (after ' .. chain.after .. ')' end
    text(14, hero and 118 or 88, attribution, 12, theme.muted, false, width - 28)
    if not hero then
        text(14, 117, 'Burst', 12, theme.text, true)
        if #data.elements == 0 then text(65, 117, 'Nothing to burst on an opener', 11, theme.muted) end
        local left = 65
        for _, element in ipairs(data.elements) do
            local w = element == 'Lightning' and 90 or 62
            local badge = color(element)
            local text_color = element == 'Dark' and {255,255,255} or ink
            if theme.light then
                text_color = color(element, true)
                badge = element == 'Dark' and {223,204,243} or badge
            end
            if element == 'Dark' and not theme.light then badge = {72,39,115} end
            view:pill(x + left * scale, y + 114 * scale, w * scale, 22 * scale, badge)
            view:text(x + (left + w / 2) * scale, y + 125 * scale, element, 11, text_color, true, nil,
                false, badge, centered)
            left = left + w + 6
        end
    end

    local footer_alpha = hero and not theme.light and math.floor(236 * (1 - data.see_through / 100)) or nil
    view:header(x + 8 * scale, y + (hero and 144 or 145) * scale,
        (width - 16) * scale, (height - (hero and 152 or 153)) * scale, footer_alpha)
    text(16, 150, chain.result and 'KEEP GOING' or 'CLOSE WITH', 11, chain_color, true)
    if data.next then
        view:rounded(x + 376 * scale, y + 148 * scale, 70 * scale, 19 * scale,
            phases[data.next.phase], 255, 'cap', math.floor(5 * scale + .5))
        view:text(x + 411 * scale, y + 157.5 * scale, data.next.phase .. ' ' .. data.next.seconds, 10, ink, true,
            nil, false, phases[data.next.phase], centered)
    end
    if #data.rows == 0 then
        text(16, 174, data.phase == 'BURST' and 'Burst now' or 'No matching weapon skill from your characters', 11, theme.muted)
    end
    for i, row in ipairs(data.rows) do
        local top = (hero and 169 or 171) + (i - 1) * 24
        local fg = row.ready and theme.text or theme.muted
        text(16, top, row.again and '' or row.name, 11, fg, true, 108)
        text(127, top, row.move, 11, fg, false, 115)
        text(244, top, (row.result:gsub('^Double ', 'Dbl. ')) .. ' Lv.' .. row.level, 11,
            color(row.result, theme.light, true), true, 146)
        text(width - 28, top, row.again and '' or 'TP ' .. (row.tp or '—'), 11, fg, false, nil, true)
        view:pill(x + (width - 23) * scale, y + (top + 5) * scale, 8 * scale, 8 * scale,
            row.ready and phases['GO!'] or theme.muted, row.again and 0 or row.ready and 255 or 110)
    end
    view:finish()
end

return View
