local View = {width=460}

local phases = {WAIT={248,113,113}, ['GO!']={74,222,128}, BURST={96,165,250}}
local colors = {
    Fire={'F87171','A62C30'}, Ice={'7DD3FC','205878'}, Wind={'4ADE80','21683A'},
    Earth={'E7B865','755017'}, Lightning={'C084FC','653A98'}, Water={'60A5FA','24598D'},
    Light={'FFFFFF','514A37'}, Dark={'8964C4','432266'},
    Fusion={'FB923C','8C4013'}, Fragmentation={'80DBA7','216546'},
    Distortion={'82CBF6','2C5978'}, Gravitation={'BC9BE8','58407E'},
    Radiance={'FFD75C','795309'}, Umbra={'BD9CED','53377B'},
}
local chain_light = {'FFD75C','795309'}
local equivalent = {
    Liquefaction='Fire', Induration='Ice', Detonation='Wind', Scission='Earth',
    Impaction='Lightning', Reverberation='Water', Transfixion='Light', Compression='Dark',
    Darkness='Dark', ['Double Light']='Light', ['Double Darkness']='Dark',
}

function View.height(rows)
    return 171 + math.max(1, rows) * 24
end

function View.draw(view, data)
    local x, y, theme = data.x, data.y, data.theme
    local scale = math.max(1, data.scale)
    local chain = data.chain
    local function color(name, light, result)
        local shades = result and (name == 'Light' or name == 'Double Light') and chain_light
            or colors[equivalent[name] or name]
        return shades and view.color(shades[light and 2 or 1]) or theme.text
    end
    local function text(px, py, value, size, rgb, bold, width, right, stroke)
        return view:text(x + px * scale, y + py * scale, value, size, rgb,
            bold, width and width * scale, right, stroke)
    end
    local width = View.width
    local function pill(px, py, w, h, label, rgb, ink)
        local left = x + px * scale
        view:pill(left, y + py * scale, w * scale, h * scale, rgb)
        local used = text(px + 7, py + 2, label, 11, ink, true, w - 13, false, rgb)
        return used / scale
    end
    local ink = {20, 19, 28}
    local phase = phases[data.phase]
    local chain_color = chain.result and color(chain.result, theme.light, true) or theme.text
    local height = View.height(#data.rows)
    view:begin(theme, data.scale, data.see_through, data.opacity)
    view:panel(x, y, width * scale, height * scale, chain.result and chain_color)
    view:header(x + 3 * scale, y + 3 * scale, (width - 6) * scale, 32 * scale)
    text(14, 9, 'SKILLCHAIN', 13, chain_color, true)
    pill(width - 91, 8, 77, 22, data.phase .. ' ' .. data.seconds, phase, ink)
    view:bar(x + 14 * scale, y + 40 * scale, (width - 28) * scale, 4 * scale, data.fill, phase)

    if chain.result then
        local used = text(14, 53, chain.result, 20, chain_color, true)
        local label = 'Lv.' .. data.level
        local badge = color(chain.result, false, true)
        pill(22 + used / scale, 57, 47, 22, label, badge, ink)
        text(width - 14, 61, 'Step ' .. chain.step, 11, theme.muted, false, nil, true)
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
    text(14, 88, attribution, 12, theme.muted, false, width - 28)
    text(14, 117, 'Burst', 12, theme.text, true)
    if #data.elements == 0 then
        text(65, 117, 'Nothing to burst on an opener', 11, theme.muted)
    end
    local left = 65
    for _, element in ipairs(data.elements) do
        local w = element == 'Lightning' and 80 or 51
        local badge = color(element)
        local text_color = element == 'Dark' and {255,255,255} or ink
        if theme.light then
            text_color = color(element, true)
            badge = element == 'Dark' and {223,204,243} or badge
        end
        if element == 'Dark' and not theme.light then badge = {72,39,115} end
        pill(left, 114, w, 22, element, badge, text_color)
        left = left + w + 6
    end

    view:header(x + 8 * scale, y + 145 * scale, (width - 16) * scale, (height - 153) * scale)
    text(16, 150, chain.result and 'KEEP GOING' or 'CLOSE WITH', 11, chain_color, true)
    if #data.rows == 0 then
        text(16, 174, data.phase == 'BURST' and 'Burst now' or 'No matching weapon skill from your characters', 11, theme.muted)
    end
    for i, row in ipairs(data.rows) do
        local top = 171 + (i - 1) * 24
        local fg = row.ready and theme.text or theme.muted
        text(16, top, row.name, 11, fg, true, 86)
        text(106, top, row.move, 11, fg, false, 125)
        text(235, top, '→ ' .. row.result .. ' Lv.' .. row.level, 11,
            row.ready and color(row.result, theme.light, true) or theme.muted, true, 137)
        text(width - 28, top, 'TP ' .. (row.tp or '—'), 11, fg, false, nil, true)
        view:pill(x + (width - 23) * scale, y + (top + 5) * scale, 8 * scale, 8 * scale,
            row.ready and phases['GO!'] or theme.muted, row.ready and 255 or 110)
    end
    view:finish()
end

return View
