local View = {}
local classic = {ffxiv=true, ffxi=true, ['ffxiv-legacy']=true}
local materials = {crystal=true, brass=true, runestone=true}
local white = {255,255,255}
local keys = {'hp','mp','tp'}
local labels = {'HP','MP','TP'}

function View.resolve(settings, legacy)
    local look = settings.look == 'saved' and legacy.look or settings.look
    local compact = settings.size == 'compact' or (settings.size == 'saved' and legacy.compact)
    local pet_look = settings.pet_look == 'saved' and legacy.pet_look or settings.pet_look
    local pet_compact = settings.pet_size == 'compact'
        or (settings.pet_size == 'same' and compact)
        or (settings.pet_size == 'saved' and ((legacy.has_pet_settings and legacy.pet_compact)
            or (not legacy.has_pet_settings and compact)))
    local theme = settings.theme
    if look ~= 'framed' and materials[theme] then theme = 'global' end
    return {look=look, compact=compact, pet_look=pet_look == 'same' and look or pet_look,
        pet_compact=pet_compact, theme=theme, down=settings.down, details=settings.details}
end

function View.size(look, compact, pet)
    if classic[look] then return compact and 422 or 472, pet and 49 or 24 end
    local base = look == 'wide' and 380 or 350
    return base - (compact and 42 or 0), pet and (compact and 47 or 58) or (compact and 36 or 50)
end

local function percent(value, max)
    if value == nil or not max or max <= 0 then return 0 end
    return math.max(0, math.min(1, value / max))
end

local function stats(v, pet)
    local geo = pet and v.job == 'GEO'
    local smn = pet and v.job == 'SMN'
    local function meter(key, available)
        if not available then return {value='-', fill=0} end
        local value, pct = v[key], v[key .. 'p']
        if pct == nil and value ~= nil and v['max_' .. key] and v['max_' .. key] > 0 then
            pct = value * 100 / v['max_' .. key]
        end
        return {value=value and tostring(value) or (pct and pct .. '%' or '-'), fill=percent(pct,100), pct=pct}
    end
    return {meter('hp', true), meter('mp', not (geo or smn)),
        {value=not geo and v.tp and tostring(v.tp) or '-', fill=not geo and percent(v.tp,3000) or 0,
            tp=not geo and v.tp or nil}}
end

local function colors(theme, meters)
    local hp, tp = meters[1].pct, meters[3].tp or 0
    local low = hp and hp <= 25
    local warn = theme.light and {164,44,48} or {249,108,112}
    local health = low and warn or (theme.light and {31,118,58} or {98,210,121})
    local mana = theme.light and {44,102,161} or {120,186,245}
    local ready = tp >= 3000 and {255,222,125}
        or tp >= 2000 and (theme.light and {184,69,13} or {249,115,22})
        or tp >= 1000 and (theme.light and {142,87,7} or {242,188,56})
        or (theme.light and {106,96,81} or {86,118,150})
    return {health,mana,ready}, low
end

local function draw_classic(view, meters, v, x, y, theme, s, look, compact, legacy, geometry, pet)
    local w, bar, gap, offset = geometry(legacy, compact, pet)
    local dir = view.art .. 'classic/' .. look .. '/'
    local top = pet and 24 or 0
    local style = {font=legacy.font, alpha=legacy.text_alpha, width=legacy.stroke_width,
        stroke_alpha=look == 'ffxiv' and 150 or legacy.stroke_alpha,
        stroke=look == 'ffxiv' and {80,70,30} or legacy.stroke}
    view:image(x,y+top*s,w*s,24*s,white,255,dir .. (compact and 'bar_compact.png' or 'bar_bg.png'))
    local px = {15,25+bar+gap,35+2*(bar+gap)}
    for i, meter in ipairs(meters) do
        if i == 1 or not pet or v.job ~= 'GEO' then
            local ready = i == 3 and (meter.tp or 0) >= 1000
            local fill = i == 3 and percent(meter.tp,1000) or meter.fill
            local dim = i == 3 and not ready and (pet or legacy.dim)
            view:image(x+(px[i]+offset)*s,y+(top+2)*s,bar*s*fill,8*s,white,dim and 180 or 255,
                dir .. keys[i] .. '_fg.png')
            view:text(x+(px[i]+bar/2+legacy.text_offset)*s,y+(top+2)*s,meter.value,legacy.size,
                ready and legacy.full_tp or legacy.color,false,bar*s,false,nil,style)
        end
    end
    if pet then
        view:text(x+15*s,y+2*s,v.name,legacy.pet_name_size,legacy.color,false,w*s*.34,false,nil,style)
        if v.line then
            view:text(x+(w-15)*s,y+2*s,v.line,legacy.pet_name_size-1,legacy.color,false,w*s*.59,true,nil,style)
        end
    end
end

local function draw_themed(view, meters, v, x, y, theme, s, look, compact, w, h, pet, material)
    local palette, low = colors(theme, meters)
    local edge = low and palette[1] or theme.edge
    if look ~= 'open' then view:panel(x,y,w*s,h*s,edge) end
    if look == 'framed' and material then
        view:image(x+9*s,y+2*s,(w-18)*s,s,edge,215)
        if material.mark == 1 then
            for _, dx in ipairs{8,w-16} do
                view:image(x+dx*s,y+3*s,8*s,8*s,edge,255,view.art .. 'material_crystal.png')
            end
        elseif material.mark == 2 then
            for _, dx in ipairs{7,w-12} do
                view:pill(x+dx*s,y+4*s,5*s,5*s,edge)
                view:image(x+(dx+2)*s,y+5*s,s,3*s,theme.track,255)
            end
        else
            for _, dx in ipairs{8,w-16} do
                view:image(x+dx*s,y+4*s,8*s,7*s,edge,255,view.art .. 'material_rune.png')
            end
        end
    end
    if pet then
        if look == 'wide' then view:header(x+4*s,y+3*s,(w-8)*s,21*s) end
        view:text(x+9*s,y+4*s,(low and '! ' or '') .. v.name,12,low and edge or theme.text,true,w*s*.36)
        if v.line then view:text(x+(w-9)*s,y+4*s,v.line,compact and 9 or 10,theme.muted,false,w*s*.59,true) end
    end
    local left = 8
    local inset = pet and 21 or 2
    local available = w-16
    local hp_only = pet and v.job == 'GEO'
    for i, meter in ipairs(meters) do
        if i==1 or not hp_only then
            local fraction = hp_only and 1 or (look == 'wide' and (i==1 and .46 or .27) or 1/3)
            local cell = available*fraction
            local bar_x, width = x+left*s,(cell-5)*s
            local label = (i==1 and low and '! ' or '') .. labels[i]
            if look == 'open' then view:pill(bar_x,y+(inset+2)*s,width,(h-inset-5)*s,theme.panel,view.alpha) end
            view:text(bar_x+3*s,y+(inset+2)*s,label,11,i==1 and low and edge or theme.muted,true)
            view:text(bar_x+width-3*s,y+(inset+1)*s,meter.value,13,
                i==3 and (meter.tp or 0)>=1000 and palette[3] or theme.text,true,width-32*s,true)
            local by, bh = y+(h-12)*s,(compact and 5 or 7)*s
            view:bar(bar_x,by,width,bh,meter.fill,palette[i])
            if i==1 and low then
                for stripe = 4, math.floor((cell-5)*meter.fill)-2, 6 do
                    view:image(bar_x+stripe*s,by,s,bh,theme.outline,135)
                end
                if not compact and not pet then view:text(bar_x+3*s,y+21*s,'LOW',9,edge,true) end
            end
            if i==3 then
                for tick=1,2 do view:image(bar_x+width*tick/3,by,s*2,bh,theme.outline,255) end
            end
            left=left+cell
        end
    end
end

function View.draw(view, v, x, y, theme, scale, see, look, compact, legacy, geometry, pet, material)
    local s = math.max(1, scale)
    local w,h = View.size(look,compact,pet)
    local meters = stats(v,pet)
    if classic[look] then
        draw_classic(view,meters,v,x,y,theme,s,look,compact,legacy,geometry,pet)
    else
        draw_themed(view,meters,v,x,y,theme,s,look,compact,w,h,pet,material)
    end
end

return View
