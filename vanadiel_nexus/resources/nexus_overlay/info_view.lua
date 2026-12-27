local View = {}

local widths = {
    boxes = {['In zone'] = 126, Speed = 132, Target = 126, Height = 104, Pet = 126},
    strip = {['In zone'] = 118, Speed = 110, Target = 98, Height = 84, Pet = 98},
}
local labels = {['In zone'] = 'Zone', Speed = 'Spd', Target = 'Dist', Height = 'Ht', Pet = 'Pet'}
local icons = {['In zone'] = 'clock', Speed = 'speed', Target = 'dist', Height = 'dist', Pet = 'dist'}
local readings = {['In zone']='zone', Speed='speed', Target='distance', Height='distance', Pet='distance'}

function View.split(cells, separate)
    local groups = {info={}}
    for _, cell in ipairs(cells) do
        local reading = readings[cell[1]]
        local key = separate[reading] and reading or 'info'
        if not groups[key] then groups[key] = {} end
        local group = groups[key]
        group[#group + 1] = cell
    end
    return groups
end

function View.size(cells, look, scale)
    local strip = look == 'strip'
    local width = (strip and 20 or 8) + math.max(0, #cells - 1) * (strip and 14 or 4)
    for _, entry in ipairs(cells) do
        width = width + widths[strip and 'strip' or 'boxes'][entry[1]]
    end
    return math.floor(width * scale), math.floor((strip and 28 or 34) * scale)
end

function View.read(ffxi, settings, elapsed)
    local cells = {}
    local me = (settings.speed or settings.distance) and ffxi.get_mob_by_target('me')
    if settings.zone then
        local seconds = math.floor(math.max(0, elapsed))
        cells[#cells + 1] = {'In zone', string.format('%d:%02d:%02d', math.floor(seconds / 3600),
            math.floor(seconds / 60) % 60, seconds % 60)}
    end
    if settings.speed then
        cells[#cells + 1] = {'Speed', me and me.movement_speed
            and string.format('%+.0f%%', (me.movement_speed / 5 - 1) * 100) or '--', me and me.movement_speed}
    end
    if settings.distance then
        local target = ffxi.get_mob_by_target('t') or ffxi.get_mob_by_target('st')
        cells[#cells + 1] = {'Target', target and target.distance and target.distance >= 0
            and string.format('%.2f yalms', math.sqrt(target.distance)) or '--'}
        -- Height above or below the target (always shown with distance), then the pet's distance when it is out.
        cells[#cells + 1] = {'Height', target and me and tonumber(target.z) and tonumber(me.z)
            and string.format('%.1fy', math.abs(target.z - me.z)) or '--'}
        local pet = ffxi.get_mob_by_target('pet')
        if pet and pet.distance and pet.distance >= 0 then
            cells[#cells + 1] = {'Pet', string.format('%.2f yalms', math.sqrt(pet.distance))}
        end
    end
    return cells
end

function View.same_cells(a, b)
    if not a or #a ~= #b then return false end
    for i, cell in ipairs(b) do
        local prev = a[i]
        if prev[1] ~= cell[1] or prev[2] ~= cell[2] or prev[3] ~= cell[3] then return false end
    end
    return true
end

function View.draw(view, cells, x, y, theme, scale, see_through, look)
    local strip = look == 'strip'
    local s = scale
    local width, height = View.size(cells, look, scale)
    view:begin(theme, scale, see_through)
    view:panel(x, y, width, height)
    local left = x + (strip and 12 or 4) * s
    if strip then
        view:header(x + 3 * s, y + 3 * s, width - 6 * s, height - 6 * s)
        view:image(x + 6 * s, y + 8 * s, 2 * s, 12 * s, theme.edge, 255)
    end
    for index, entry in ipairs(cells) do
        local name, value, speed = entry[1], entry[2], entry[3]
        local cell = widths[strip and 'strip' or 'boxes'][name] * s
        local color, arrow = theme.text, nil
        if speed and speed ~= 5 then
            local slow = speed < 5
            color = slow and (theme.light and {164, 44, 48} or {248, 113, 113})
                or (theme.light and {31, 118, 58} or {74, 222, 128})
            arrow = slow and '\226\150\188' or '\226\150\178'
        elseif name == 'Target' or name == 'Pet' then
            value = value:gsub(' yalms$', 'y')
        end
        if speed and speed < 5 and strip then
            view:pill(left + (cell / s - 49) * s, y + 5 * s, 46 * s, 18 * s, theme.panel)
        end
        if not strip then
            view:pill(left, y + 4 * s, cell, height - 8 * s, theme.header, view.alpha)
            view:image(left + 7 * s, y + 11 * s, 11 * s, 11 * s,
                speed and color or theme.edge, 255, view.art .. 'glyph_' .. icons[name] .. '.png')
        elseif index > 1 then
            view:image(left - 7 * s, y + 8 * s, s, 12 * s, theme.muted, 75)
        end
        local label_width = (name == 'In zone' and strip and 42 or 27) * s
        view:text(left + (strip and 0 or 22) * s, y + (strip and 7 or 10) * s,
            strip and labels[name]:upper() or labels[name], strip and 10 or 11, theme.muted, strip or theme.light)
        local right, top = left + cell - (strip and 5 or 8) * s, y + (strip and 5 or 8) * s
        local value_width = view:text(right, top,
            value, 13, color, true, cell - label_width - (strip and 7 or 32) * s, true)
        if arrow then
            view:text(right - (value_width or 0), top, arrow, 11, color, true, nil, true, nil, {symbol = true})
        end
        left = left + cell + (strip and 14 or 4) * s
    end
    view:finish()
end

return View
