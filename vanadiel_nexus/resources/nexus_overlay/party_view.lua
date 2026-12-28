local View = {}
local prefixes = {'p','a1','a2'}

local function clamp(value, max)
    return math.max(0, math.min(1, (value or 0)/max))
end

function View.read(ffxi, zone, classic, show_target, jobs, extras, player, settings, design, casts, now, zones)
    local party = ffxi.get_party() or {}
    if extras then extras:sync(party, zone) end
    local count = math.max(1, math.min(6, tonumber(party.party1_count) or 1))
    local members = {}
    local main, sub, pet
    if not classic then
        main, sub = ffxi.get_mob_by_target('t'), ffxi.get_mob_by_target('st')
        pet = design and design.snap and ffxi.get_mob_by_target('pet')
    end
    for group=1,(classic and 3 or 1) do
        for slot=0,(group == 1 and count - 1 or 5) do
            local member = party[prefixes[group] .. slot]
            if member then
                local local_member = member.zone == zone
                local mob = local_member and member.mob or nil
                local job = local_member and (member.main_job or (mob and mob.main_job)) or nil
                if type(job) == 'number' then
                    local entry = jobs and jobs[job]
                    job = entry and entry.ens
                end
                local row = {
                    name=member.name, job=job, group=group, slot=slot,
                    hpp=local_member and (member.hpp or (mob and mob.hpp)) or nil,
                    mpp=local_member and member.mpp or nil,
                    tp=local_member and member.tp or nil,
                }
                members[#members+1] = row
                if not classic then
                    local id = local_member and tonumber(mob and mob.id or member.id
                        or (slot == 0 and player and player.id)) or nil
                    local vitals = slot == 0 and player and player.vitals
                    row.id, row.remote = id, not local_member
                    local place = row.remote and zones and (tonumber(member.zone) or 0) > 0 and zones[member.zone]
                    row.place = place and place.en or nil
                    row.dead = local_member and (row.hpp == 0 or member.hp == 0 or (mob and mob.status == 2))
                    row.trust = mob and mob.is_npc
                    if local_member and not row.dead then
                        row.hp, row.mp = member.hp or (vitals and vitals.hp), member.mp or (vitals and vitals.mp)
                    end
                    row.targeted, row.subtargeted = id and main and main.id == id, id and sub and sub.id == id
                    local cast = id and casts and casts[id]
                    row.cast = not row.dead and cast and cast.zone == zone and now < cast.expires and cast or nil
                    if row.dead then row.hpp, row.mpp, row.tp = nil, nil, nil end
                end
                if extras then
                    local own = group == 1 and slot == 0 and player or nil
                    if settings.jobs then row.tile = extras:member_job(member, own) end
                    if settings.buffs and (own or local_member) and group == 1 then
                        row.buffs = extras:member_buffs(member, own)
                    end
                end
            end
        end
    end
    local target = show_target and (ffxi.get_mob_by_target('st') or ffxi.get_mob_by_target('t')) or nil
    local allies = (tonumber(party.party2_count) or 0) + (tonumber(party.party3_count) or 0) > 0
    return {members=members,count=count,allies=allies,pet=pet ~= nil and pet ~= false,target=target and target.hpp ~= nil
        and {name=target.name,hpp=target.hpp} or nil}
end

function View.same_rows(a, b)
    if not a or a.count ~= b.count or a.pet ~= b.pet or #a.members ~= #b.members then return false end
    local old, target = a.target, b.target
    if (old ~= nil) ~= (target ~= nil) or (old and (old.name ~= target.name or old.hpp ~= target.hpp)) then
        return false
    end
    for i, row in ipairs(b.members) do
        local prev = a.members[i]
        if prev.group ~= row.group or prev.slot ~= row.slot or prev.name ~= row.name or prev.job ~= row.job
            or prev.hpp ~= row.hpp or prev.mpp ~= row.mpp or prev.tp ~= row.tp or prev.tile ~= row.tile
            or prev.buffs ~= row.buffs or prev.id ~= row.id or prev.dead ~= row.dead or prev.remote ~= row.remote
            or prev.place ~= row.place
            or prev.hp ~= row.hp or prev.mp ~= row.mp or prev.trust ~= row.trust
            or prev.targeted ~= row.targeted or prev.subtargeted ~= row.subtargeted
            or prev.cast ~= row.cast then return false end
    end
    return true
end

-- Native FFXI party list geometry in Windower UI coordinates (ui_x_res x ui_y_res).
-- Windower scales both pos() and font sizes by (y_res / ui_y_res) automatically, so the native
-- party window always occupies fixed UI-pixel dimensions regardless of display resolution or uiscale:
--   Party 1 row pitch: 20 UI px (top 10 px name + HP bar, bottom 10 px TP pocket + MP bar)
--   Alliance 2/3 row pitch: 16 UI px
--   TP pocket spans x = [ui_w - 122, ui_w - 78] (center ui_w - 102) and y = [bottom - 10, bottom]
function View.game_metrics(screen, fallback_w, fallback_h)
    local s = type(screen) == 'table' and screen or {}
    local ui_w = tonumber(s.ui_x_res) or tonumber(fallback_w) or tonumber(s.x_res) or 1920
    local ui_h = tonumber(s.ui_y_res) or tonumber(fallback_h) or tonumber(s.y_res) or 1080
    local x_res = tonumber(s.x_res) or ui_w
    local y_res = tonumber(s.y_res) or ui_h
    return {
        ui_w = ui_w,
        ui_h = ui_h,
        ui_scale_x = ui_w > 0 and (x_res / ui_w) or 1,
        ui_scale_y = ui_h > 0 and (y_res / ui_h) or 1,
        row_h = 20,
        ally_row_h = 16,
        tp_center_x = ui_w - 102,
        tp_bottom_center_y = ui_h - 31,
        ally1_top_center_y = ui_h - 383,
        ally2_top_center_y = ui_h - 282,
        target_x = ui_w - 104,
        target_base_y = ui_h - 51,
    }
end

function View.game_anchors(group, slot, count, w, h)
    local m = type(w) == 'table' and View.game_metrics(w) or View.game_metrics(nil, w, h)
    if group == 1 then
        return m.tp_center_x, m.tp_bottom_center_y - m.row_h * (count - 1 - slot)
    end
    local base = group == 2 and m.ally1_top_center_y or m.ally2_top_center_y
    return m.tp_center_x, base + m.ally_row_h * slot
end

function View.game_draw(view, data, width, height, theme, scale, screen)
    local m = View.game_metrics(screen, width, height)
    -- Native FFXI rows are fixed at 20 UI px (10 UI px TP pocket), so cap font scale at 1.0 to keep
    -- digits inside each member's row even when the user increases Nexus's overlay scale slider.
    local prev_scale = view.scale
    view.scale = View.extras_scale('game', scale)
    local base_style = {font='Segoe UI', width=1, stroke=theme.outline, stroke_alpha=200, alpha=235, italic=true}
    local tp_style = {font='Segoe UI', width=1, stroke=theme.outline, stroke_alpha=200, alpha=235, italic=true, center=true}
    if data.target then
        view:text(m.target_x, m.target_base_y - m.row_h * data.count, data.target.hpp .. '%', 9,
            {115,166,213}, true, nil, true, nil, base_style)
    end
    view:pad('text', 1)
    for i, member in ipairs(data.members) do
        if member.tp ~= nil then
            local x, y = View.game_anchors(member.group, member.slot, data.count, m.ui_w, m.ui_h)
            view:text(x, y, tostring(member.tp), member.group == 1 and 8 or 7,
                member.tp >= 1000 and {0,255,0} or {255,255,255}, true, nil, false, nil, tp_style)
        end
        view:pad('text', 1 + i)
    end
    view.scale = prev_scale
end

local white, crimson, violet = {255,255,255}, {255,92,98}, {190,166,255}
local dark_red, pink = {166,32,40}, {246,208,208}
local gold, orange, dark_ink = {255,232,134}, {251,146,52}, {22,16,12}
local light_gold_mark, light_orange_mark = {139,89,9}, {164,68,16}
local centered = {center=true}
local centered_x = {center_x=true,width=0}
local centered_x_outline = {center_x=true,width=2}
local plain = {width=0}
local outlined = {width=2}
local marks = {crystal=true,brass=true,rune=true,tactician=true}
local hp_colors = {match={236,134,146}, crystal={76,226,184}, brass={126,204,108},
    rune={112,224,168}, tactician={84,204,132}}
local mp_colors = {match={222,208,114}, crystal={108,214,255}, brass={126,182,224}, rune={130,218,232}}

-- Where chat Window 2 ends, counted from the right edge. A full-size screen leaves much more room than a small one:
-- the owner's Window 2 ends 468 from the edge at 1920 wide (Found 25).
function View.chat2_room(screen_w)
    return screen_w >= 1900 and 456 or 324
end

function View.panel_geometry(data, design, scale, jobs, widths)
    local wide = design.layout == 'wide'
    local base = wide and (design.style == 'tactician' and 253 or 247) or 148
    local extra, name_x = 0, wide and (jobs and 28 or 9) or (jobs and 13 or 6)
    local room = base - (wide and 139 or 44) - name_x
    for _, member in ipairs(data.members) do
        local name = member.name or 'Party member'
        extra = math.max(extra, math.ceil((widths[name] or #name*5*scale) - room*scale))
    end
    local base_width = math.floor(base*scale)
    return {w=base_width+extra, base=base_width, h=math.floor((37+20*(data.count-1))*scale),
        name_x=name_x, wide=wide, overhang=jobs and not wide and math.floor(8*scale) or 0}
end

-- Whether a free panel lies over any part of the game's own party list, the target line above it, or the alliance lists.
function View.over_game_list(data, x, y, w, h, sw, sh)
    local top = data.allies and sh-392 or sh-72-20*(data.count-1)
    return x < sw and x+w > sw-163 and y < sh and y+h > top
end

local function frame(view,x,y,w,h,color,alpha)
    view:image(x,y,w,1,color,alpha)
    view:image(x,y+h-1,w,1,color,alpha)
    view:image(x,y+1,1,h-2,color,alpha)
    view:image(x+w-1,y+1,1,h-2,color,alpha)
end

-- Native pet bar measured at 4K, in UI coordinates relative to the bottom-right.
local pet_plate = {left=240, top=39, bottom=24}

local function shell(view,data,x,y,geo,design,s,sw,sh)
    local theme, style = view.theme, design.style
    if style ~= 'nobox' then
        if geo.solid then view:image(x,y,geo.w,geo.h,theme.panel,255) end
        view:pad('image',1)
        local radius = style=='glass' and 5 or 2
        view:rounded(x,y,geo.w,geo.h,theme.panel,view.alpha,'panel',radius)
        view:rounded(x,y,geo.w,geo.h,theme.edge,math.min(255,view.alpha+25),'edge',radius,true)
        view:image(x+2,y+2,geo.w-4,9*s,theme.header,view.alpha)
    end
    view:image(x+2,y+10*s,geo.w-4,1,theme.edge,view.alpha)
    if marks[style] then
        local path = view.art .. 'party_mark_' .. style .. '.png'
        view:image(x+4*s,y+2,7*s,7*s,theme.edge,255,path)
        view:image(x+geo.w-11*s,y+2,7*s,7*s,theme.edge,255,path)
        view:image(x+3,y+geo.h-3,geo.w-6,1,theme.edge,view.alpha)
    end
    local title = style == 'match' and (data.count == 1 and 'Solo' or 'Party')
        or (data.count == 1 and 'SOLO' or 'PARTY')
    local heading = style == 'nobox' and outlined or plain
    view:text(x+13*s,y,title,6,theme.muted,true,nil,nil,nil,heading)
    local right = x+geo.w
    local header_end = right-(marks[style] and 13 or 6)*s
    if geo.wide then
        view:text(right-88*s,y,'HP',6,theme.muted,true,nil,true,nil,heading)
        view:text(right-44*s,y,'MP',6,theme.muted,true,nil,true,nil,heading)
        view:text(header_end,y,'TP',6,theme.muted,true,nil,true,nil,heading)
    else
        view:text(header_end,y,'HP / MP',6,theme.muted,true,nil,true,nil,heading)
    end
    if data.pet and design.snap and x > sw-pet_plate.left then
        local px, py = sw-pet_plate.left, sh-pet_plate.top
        local w, h = x-px, pet_plate.top-pet_plate.bottom
        view:image(px,py,w,h,theme.panel,255)
        view:image(px,py,w,1,theme.edge,255)
        view:image(px,py+h-1,w,1,theme.edge,255)
        view:image(px,py+1,1,h-2,theme.edge,255)
    elseif design.snap then
        for _=1,4 do view:image(0,0,0,0,theme.panel,0) end
    end
end

local function meter(view,x,y,w,h,value,color,danger,style)
    if style == 'nobox' and not danger then
        local ink = view.theme.light and view.theme.text or view.theme.outline
        view:image(x-1,y-1,w+2,h+2,ink,255)
    end
    view:image(x,y,w,h,danger and not view.theme.light and {16,12,16} or view.theme.track,255)
    local filled = math.floor(w*clamp(value,100))
    if filled > 0 then
        view:image(x,y,filled,h,color,255)
        if style == 'match' or style == 'brass' then view:image(x,y,filled,1,white,95) end
        if danger then
            local notch_color = view.theme.light and view.theme.text or view.theme.outline
            for notch=3,math.min(filled-1,14),4 do view:image(x+notch,y,1,h,notch_color,210) end
        end
    end
    if danger then frame(view,x-1,y,w+2,h+1,color,255) end
end

local function badge(view,x,y,w,h,face,fill,rim)
    local path = view.art..'party_'..face..'_face.png'
    view:image(x,y,w,h,rim,255,path)
    view:image(x+1,y+1,w-2,h-2,fill,255,path)
end

local function tp_marks(view,x,y,s,tp,shape,accent)
    local theme = view.theme
    local gold_mark, orange_mark = theme.light and light_gold_mark or gold, theme.light and light_orange_mark or orange
    local size = math.max(1,math.floor(7*s))
    local bar_y, bar_h = y+math.floor(s),math.floor(4*s)
    if shape == 'bar' then
        view:image(x-1,bar_y-1,3*(size+1)+1,bar_h+2,theme.light and theme.text or theme.outline,255)
    end
    for slot=0,2 do
        local amount, sx = tp-1000*slot, x+slot*(size+1)
        local tint = amount > 0 and (slot == 2 and gold_mark or slot == 1 and orange_mark or accent) or theme.muted
        if tp >= 3000 then tint = gold_mark elseif tp >= 2000 and amount >= 1000 then tint = orange_mark end
        if shape == 'bar' then
            view:image(sx,bar_y,size,bar_h,theme.track,255)
            local filled = math.floor(size*clamp(amount,1000))
            if filled > 0 then view:image(sx,bar_y,filled,bar_h,tint,255) end
        else
            local state = amount <= 0 and 'empty' or amount >= 1000 and 'full' or 'part'
            view:image(sx,y,size,size,amount > 0 and tint or theme.muted,amount > 0 and 255 or 185,
                view.art .. 'tp_' .. shape .. '_' .. state .. '.png')
        end
    end
end

-- Every member uses the same number of pieces whatever their state, so one change never moves the others.
local row_images, helmet_images, mark_images, cast_images = 30, 3, 4, 3
View.panel_images = 25+6*(row_images+mark_images)

function View.panel_draw(view,data,x,y,geo,design,s,widths,sw,sh)
    shell(view,data,x,y,geo,design,s,sw,sh)
    local theme, style = view.theme, design.style
    local measure = style=='nobox' and outlined or plain
    local danger = theme.light and dark_red or crimson
    local low_row = theme.light and pink or {82,22,26}
    local tp_accent = style=='match' and {120,247,142} or theme.edge
    if theme.id=='nexus' then tp_accent = gold end
    local tp_back = {}
    local tp_base = theme.light and theme.text or theme.outline
    for i=1,3 do tp_back[i] = math.floor(tp_base[i]*.8+tp_accent[i]*.2) end
    local tp_ink = tp_accent
    if theme.light then
        tp_ink = {}
        for i=1,3 do tp_ink[i] = math.floor(tp_accent[i]*.42+148) end
    end
    for _, member in ipairs(data.members) do
        local top, right = y+math.floor((11+20*member.slot)*s), x+geo.w
        local first, words = view.used.image, view.used.text
        local low = member.hpp and not member.dead and member.hpp <= 25
        local hp = low and danger or member.hpp and member.hpp <= 50
            and (theme.light and {153,92,18} or {249,202,88})
            or hp_colors[style] or (theme.light and {29,119,67} or {92,214,124})
        if style ~= 'nobox' then
            if low or member.slot%2==1 or member.targeted or member.subtargeted then
                view:image(x+2,top,geo.w-4,20*s,low and low_row
                    or member.subtargeted and not theme.light and {44,34,78} or theme.header,view.alpha)
            end
            if member.targeted or member.subtargeted then
                frame(view,x+2,top,geo.w-4,math.floor(20*s),member.targeted and theme.edge or violet,255)
            end
        end
        view:pad('image',first+5)
        if member.slot == 0 then
            if geo.wide then
                view:image(x+3*s,top+4*s,3*s,12*s,gold,255)
            else
                local offset = geo.overhang > 0 and 10 or 3
                view:image(x+offset*s,top+13*s,4*s,4*s,gold,255,view.art..'party_leader.png')
            end
        end
        view:pad('image',first+6)
        local name = member.name or 'Party member'
        -- Segoe UI's descenders extend half a UI pixel farther than the HP digits.
        local measured = view:text(x+geo.name_x*s,top+(geo.wide and 3 or -4)*s,name,geo.wide and 8 or 7,
            low and danger or (member.dead or member.remote) and theme.muted or theme.text,
            true,nil,nil,nil,measure)
        if measured then widths[name] = measured end
        if member.dead or member.remote then
            view:text(right-6*s,top+9*s,member.dead and 'KO' or member.place or 'Other zone',7,
                member.dead and danger or theme.muted,true,
                geo.wide and 130*s or geo.w-(geo.name_x+6)*s,true)
        else
            local raid = geo.wide and style == 'tactician'
            local hp_x = geo.wide and not raid and right-135*s or x+geo.name_x*s
            local hp_right = geo.wide and right-88*s or right-6*s
            if member.hpp then
                if raid then
                    view:image(hp_x,top+1,hp_right-hp_x,17*s,theme.track,160)
                    view:image(hp_x,top+1,(hp_right-hp_x)*clamp(member.hpp,100),17*s,hp,54)
                end
                meter(view,hp_x,top+(raid and 17 or geo.wide and 12 or 9)*s,hp_right-hp_x,
                    (raid and 2 or 3)*s,member.hpp,hp,low,style)
                local value = member.hp and tostring(member.hp) or member.hpp..'%'
                view:text(hp_right,top+(geo.wide and -1 or -3)*s,(low and '! ' or '')..value,7,
                    low and danger or theme.text,true,nil,true,nil,measure)
            end
            view:pad('image',first+18)
            view:pad('text',words+2)
            if member.mpp then
                local mp_x = geo.wide and right-82*s or x+71*s
                local mp_right = geo.wide and right-44*s or right-6*s
                -- Stacked: the bar stops before the number, which was hard to read on top of it (Found 20).
                meter(view,mp_x,top+(geo.wide and 12 or 15)*s,mp_right-mp_x-(geo.wide and 0 or 28*s),3*s,
                    member.mpp,mp_colors[style] or (theme.light and {38,97,160} or {110,184,248}),false,style)
                local value = member.mp and tostring(member.mp) or member.mpp..'%'
                view:text(mp_right,top+(geo.wide and -1 or 7)*s,value,7,
                    theme.text,true,nil,true,nil,measure)
            end
            view:pad('image',first+21)
            view:pad('text',words+3)
            if member.tp then
                local tp = member.tp
                local tx, ty = geo.wide and right-33*s or x+44*s, top+12*s
                local cx, cy = geo.wide and right-21*s or x+28*s, top+(geo.wide and -1 or 9)*s
                local ink = theme.muted
                if tp >= 1000 then
                    local half_width = (geo.wide and 17 or 13)*s
                    local fill, rim = tp >= 3000 and gold or tp >= 2000 and orange or tp_back,
                        tp >= 2000 and gold or tp_ink
                    badge(view,cx-half_width,top+(geo.wide and 1 or 12)*s,2*half_width,
                        (geo.wide and 10 or 7)*s,'tp',fill,rim)
                    ink = tp >= 2000 and dark_ink or tp_ink
                end
                view:pad('image',first+23)
                tp_marks(view,tx,ty,s,tp,design.tp_symbol,tp_accent)
                local tp_text = style=='nobox' and tp<1000 and centered_x_outline or centered_x
                view:text(cx,cy,tostring(tp),6,ink,true,nil,nil,nil,tp_text)
            end
        end
        view:pad('image',first+row_images)
        view:pad('text',words+4)
    end
end

function View.extras_scale(look, scale)
    return math.max(0.3, math.min(look == 'game' and 1 or 3.5, tonumber(scale) or 1))
end

function View.extras_geometry(_, scale)
    local s = View.extras_scale('game', scale)
    return {size=math.floor(10.5*s*96/72 + 0.5),ally_size=math.floor(9*s*96/72 + 0.5)}
end

local function job_tile(view, job, x, y, size, theme, path_for, tile_theme)
    if not job then return end
    local path, headpiece = path_for(job)
    if path then
        if headpiece and tile_theme then
            local fill = tile_theme.header
            if not tile_theme.light then
                fill = {}
                for channel = 1, 3 do
                    fill[channel] = math.floor(tile_theme.header[channel] * .78 + tile_theme.text[channel] * .22 + .5)
                end
            end
            view:pill(x, y, size, size, fill)
            view:rounded(x, y, size, size, tile_theme.edge, 255, 'edge', 4, true)
            x, y, size = x + 1, y + 1, size - 2
        end
        view:image(x, y, size, size, {255,255,255}, 255, path)
    else
        view:text(x, y, job, 6, theme.text, true)
    end
end

local function buff_row(view, list, left, right, y, size, screen_w, settings, theme, icon)
    if not list or #list == 0 then return end
    local step = size + 2
    local left_room, right_room = math.max(0, left - 4), math.max(0, screen_w - 4 - right)
    local on_left = settings.side == 'left' or (settings.side == 'auto' and left_room > right_room)
    local room = on_left and left_room or right_room
    local count = math.min(#list, settings.max, math.floor(room / step))
    local overflow = count < #list
    local label_width = math.ceil(size * 2)
    if overflow then count = math.min(count, math.max(0, math.floor((room - label_width) / step))) end
    local total_width = count * step + (overflow and label_width or 0)
    if total_width > room then return end
    local x = on_left and (left - total_width) or right
    for i = 1, count do
        local path = icon(list[i])
        if path then
            view:image(x, y, size, size, {255,255,255}, 255, path)
        else
            view:text(x, y, '?', 8, theme.muted, true)
        end
        x = x + step
    end
    if overflow then view:text(x, y, '+' .. (#list - count), 8, theme.text, true) end
end

function View.draw_extras(view, data, _, _, screen_w, screen_h, theme, scale, look, settings, job_path, icon,
    geometry, tile_theme)
    geometry = geometry or View.extras_geometry(look, scale)
    local function position(member)
        local tx,ty = View.game_anchors(member.group,member.slot,data.count,screen_w,screen_h)
        local size = member.group == 1 and geometry.size or geometry.ally_size
        local name_x = tx-20
        return name_x-size-3, ty-(member.group == 1 and 6 or 4)-size/2,size,name_x
    end
    for _,member in ipairs(data.members) do
        local x,y,size = position(member)
        job_tile(view,member.tile,x,y,size,theme,job_path,settings.tile and tile_theme)
    end
    for _,member in ipairs(data.members) do
        local x,y,size,name_x = position(member)
        buff_row(view,member.buffs,(member.tile and x or name_x)-3,
            name_x+math.min(96,math.ceil(#(member.name or '')*7))+3,y,size,screen_w,settings,theme,icon)
    end
end

local cast_colors = {spell={117,232,255}, ability={142,238,155}, skill={255,218,122}}
local cast_labels = {spell='· ', ability='+ ', skill='» '}

local function draw_cast(view, cast, anchor, edge, top, s)
    local value = cast_labels[cast.kind] .. cast.name
    local width = math.min(math.floor(92*s), math.ceil(((#cast.name+2)*4+10)*s), math.floor(anchor-edge))
    if width < 12*s then return anchor end
    local x, y = anchor-width, top+3*s
    local tint = cast_colors[cast.kind]
    badge(view,x,y,width,14*s,'cast',{13,22,33},tint)
    view:text(x+4*s,y+1,value,6,tint,true,width-8*s,nil,nil,plain)
    if cast.duration and cast.duration > 0 then
        local h = math.max(1,math.floor(s))
        local progress = clamp((view.party_progress_time or cast.started)-cast.started,cast.duration)
        local node = view:image(x+2,y+12*s,math.max(1,math.floor((width-4)*progress)),h,tint,255)
        view.party_progress[#view.party_progress+1] = {node=node,cast=cast,width=width-4,height=h}
    end
    return x-4*s
end

function View.advance_progress_clock(view, now)
    if view.party_progress_time and now < view.party_progress_time+.1 then return end
    view.party_progress_time = now
    return true
end

function View.update_progress(view, now)
    if not view.party_progress or #view.party_progress==0 or not View.advance_progress_clock(view,now) then return end
    for _, meter in ipairs(view.party_progress) do
        local cast = meter.cast
        view:image_width(meter.node, meter.width*clamp(now-cast.started,cast.duration), meter.height)
    end
end

local function panel_buffs(view, member, anchor, edge, y, size, max, left, icon, harmful)
    local list = member.buffs
    if not list or #list == 0 then return end
    local step, label = size+2, math.max(16,size+4)
    local room = left and anchor-edge or edge-anchor
    local count = math.max(0,math.min(max,#list,math.floor(room/step)))
    if count < #list then count = math.max(0,math.min(count,math.floor((room-label)/step))) end
    for i=1,count do
        local x = left and anchor-size or anchor
        local id = list[i]
        local path = icon(id)
        local bad = harmful(id)
        view:image(x,y,size,size,bad and crimson or view.theme.panel,255,
            bad and view.art..'icon_rim.png' or nil)
        view:image(x+1,y+1,size-2,size-2,path and white or view.theme.muted,255,
            path or view.art..'party_unknown.png')
        anchor = anchor+(left and -step or step)
    end
    if count < #list and (left and anchor-edge or edge-anchor) >= label then
        local x = left and anchor-label or anchor
        badge(view,x,y,label,size,'tp',view.theme.header,view.theme.edge)
        view:text(x+math.floor(label/2),y+math.floor(size/2),'+'..(#list-count),6,view.theme.text,
            true,nil,nil,nil,centered)
    end
end

function View.panel_extras(view,data,x,y,geo,design,s,sw,settings,job_path,icon,harmful,tile_theme)
    local theme = view.theme
    local function row_top(member) return y+math.floor((11+member.slot*20)*s) end
    local left = x-geo.overhang
    local arrow = left-16*s
    local size = math.floor(16*s)
    local function helmet(member, jx, jy)
        local path, headpiece
        if member.tile then path,headpiece = job_path(member.tile) end
        if path and headpiece and settings.tile then
            local fill = tile_theme.header
            if not tile_theme.light then
                fill = {}
                for c=1,3 do fill[c]=math.floor(tile_theme.header[c]*.78+tile_theme.text[c]*.22+.5) end
            end
            view:image(jx,jy,size,size,fill,255,view.art..'icon_well.png')
            view:image(jx,jy,size,size,tile_theme.edge,255,view.art..'icon_rim.png')
            view:image(jx+1,jy+1,size-2,size-2,white,255,path)
        elseif path then
            view:image(jx,jy,size,size,white,255,path)
        else
            view:image(jx,jy,size,size,theme.header,255,view.art..'icon_well.png')
            local mark = member.remote and 'party_away.png' or 'tp_diamond_full.png'
            view:image(jx+math.floor((size-7*s)/2),jy+math.floor((size-7*s)/2),
                7*s,7*s,theme.muted,255,view.art..mark)
            if member.tile then view:text(jx+size/2,jy+size/2,member.tile,5,theme.text,true,nil,nil,nil,centered) end
        end
    end
    -- Everything that can cover a helmet or arrow is drawn before this pass.
    for _,member in ipairs(data.members) do
        local top = row_top(member)
        local jx, jy = geo.wide and x+8*s or left, top+2*s
        local jobs = settings and settings.jobs
        local first, words = view.used.image, view.used.text
        if jobs then
            helmet(member,jx,jy)
            first = first+helmet_images
            view:pad('image',first)
            view:pad('text',words+1)
        end
        local both = member.targeted and member.subtargeted
        local aw = math.floor((both and 7 or 14)*s)
        local framed = jobs or design.style=='nobox'
        if member.targeted then
            view:image(arrow+(both and 8 or 1)*s,top+3*s,aw,14*s,
                white,255,view.art..'ptr_'..design.style..'.png')
            if framed then
                view:image(jx,jy,size,size,theme.edge,255,view.art..'party_target_frame.png')
            end
        else
            view:ready(view.art..'ptr_'..design.style..'.png')
            if framed then view:ready(view.art..'party_target_frame.png') end
        end
        view:pad('image',first+2)
        if member.subtargeted then
            view:image(arrow+(both and 0 or 1)*s,top+3*s,aw,14*s,white,255,view.art..'ptr_sub.png')
            if framed then
                view:image(jx,jy,size,size,violet,255,view.art..'party_sub_frame.png')
            end
        else
            view:ready(view.art..'ptr_sub.png')
            if framed then view:ready(view.art..'party_sub_frame.png') end
        end
        view:pad('image',first+mark_images)
    end
    if not design.casting and not (settings and settings.buffs) then return end
    local left_edge = design.snap and design.chat2 and math.max(0,sw-View.chat2_room(sw)) or 0
    local right = x+geo.w+4*s
    local attach = arrow-4*s
    local starts = {}
    for i,member in ipairs(data.members) do
        local first, words = view.used.image, view.used.text
        -- Chat Window 2 clips buffs, while the casting badge can use space up to the screen edge.
        starts[i] = member.cast and draw_cast(view,member.cast,math.min(attach,sw),0,row_top(member),s) or attach
        if design.casting then
            view:pad('image',first+cast_images)
            view:pad('text',words+1)
        end
    end
    if settings and settings.buffs then
        local most = settings.max
        if design.snap then most = math.max(0,math.min(most,math.floor((attach-left_edge)/(math.floor(14*s)+2)))) end
        for i,member in ipairs(data.members) do
            local first, words = view.used.image, view.used.text
            local on_left = design.snap or member.cast or settings.side=='left'
                or (settings.side=='auto' and attach >= sw-right)
            panel_buffs(view,member,on_left and starts[i] or right,on_left and left_edge or sw,
                row_top(member)+3*s,math.floor(14*s),settings.max,on_left,icon,harmful)
            view:pad('image',first+2*most+2)
            view:pad('text',words+1)
        end
    end
end

return View
