-- Each checked readout occupies one cell in the shared themed panel.
local View = {width = 416, height = 38}

function View.read(ffxi, settings, elapsed)
    local cells = {}
    if settings.zone then
        local seconds = math.floor(math.max(0, elapsed))
        cells[#cells + 1] = {'In zone', string.format('%d:%02d:%02d', math.floor(seconds / 3600),
            math.floor(seconds / 60) % 60, seconds % 60)}
    end
    if settings.speed then
        local me = ffxi.get_mob_by_target('me')
        cells[#cells + 1] = {'Speed', me and me.movement_speed
            and string.format('%+.0f%%', (me.movement_speed / 5 - 1) * 100) or '--'}
    end
    if settings.distance then
        local target = ffxi.get_mob_by_target('t') or ffxi.get_mob_by_target('st')
        cells[#cells + 1] = {'Target', target and target.distance and target.distance >= 0
            and string.format('%.2f yalms', math.sqrt(target.distance)) or '--'}
    end
    return cells
end

function View.draw(view, cells, x, y, theme, scale, see_through)
    local size = math.max(1, scale)
    local width, height = math.floor(View.width * size), math.floor(View.height * size)
    local cell = (width - 18) / #cells
    view:begin(theme, scale, see_through)
    view:panel(x, y, width, height)
    view:header(x + 3, y + 3, width - 6, height - 6)
    for index, entry in ipairs(cells) do
        local left = x + 12 + (index - 1) * cell
        view:text(left, y + (height - 15 * scale) / 2, entry[1], 12, theme.muted, false, cell * 0.43)
        view:text(left + cell - 8, y + (height - 16 * scale) / 2, entry[2], 13, theme.text, true,
            cell * 0.57, true)
    end
    view:finish()
end

return View
