local View = {}
local prefixes = {'p','a1','a2'}

local function clamp(value, max)
    return math.max(0, math.min(1, (value or 0)/max))
end

function View.read(ffxi, zone, classic, show_target, jobs)
    local party = ffxi.get_party() or {}
    local count = math.max(1, math.min(6, tonumber(party.party1_count) or 1))
    local members = {}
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
                members[#members+1] = {
                    name=member.name, job=job, group=group, slot=slot,
                    hpp=local_member and (member.hpp or (mob and mob.hpp)) or nil,
                    mpp=local_member and member.mpp or nil,
                    tp=local_member and member.tp or nil,
                }
            end
        end
    end
    local target = show_target and (ffxi.get_mob_by_target('st') or ffxi.get_mob_by_target('t')) or nil
    return {members=members,count=count,target=target and target.hpp ~= nil and target or nil}
end

function View.game_anchors(group, slot, count, w, h)
    if group == 1 then return w-118, h-34-20*(count-1-slot) end
    return w-118, h+(group == 2 and -389 or -288)+16*slot
end

function View.size(data, look, scale)
    local s = math.max(1,scale)
    local wide = look == 'stacked'
    local height = (data.target and 48 or 8) + math.max(1,#data.members)*(wide and 42 or 34)
    return math.floor((wide and 376 or 338)*s), math.floor(height*s)
end

function View.game_draw(view, data, width, height, theme, scale)
    local style = {font='Segoe UI',width=1,stroke=theme.outline,stroke_alpha=185,alpha=185,italic=true}
    if data.target then
        view:text(width-104,height-51-20*data.count,data.target.hpp .. '%',10,
            {115,166,213},true,nil,true,nil,style)
    end
    for _, member in ipairs(data.members) do
        if member.tp ~= nil then
            local x,y=View.game_anchors(member.group,member.slot,data.count,width,height)
            view:text(x,y,tostring(member.tp),member.group==1 and 10 or 8,
                member.tp>=1000 and {0,255,0} or {255,255,255},true,nil,false,nil,style)
        end
    end
end

local function hp_color(value, theme)
    if value and value <= 25 then return theme.light and {164,44,48} or {249,108,112} end
    if value and value <= 50 then return theme.light and {151,95,14} or {249,202,91} end
    return theme.light and {31,118,58} or {98,210,121}
end

local function meter(view, value, x, y, w, label, theme, color, s)
    view:text(x,y,label,9,theme.muted,true)
    view:bar(x+20*s,y+4*s,w-60*s,5*s,clamp(value,100),color)
    view:text(x+w-1,y,value and value .. '%' or '-',10,theme.text,true,36*s,true)
end

function View.panel_draw(view, data, x, y, theme, scale, look)
    local s = math.max(1,scale)
    local width,height = View.size(data,look,scale)
    local wide = look == 'stacked'
    local pad = 4*s
    local inside = width-2*pad
    view:panel(x,y,width,height)
    if data.target then
        local target = data.target
        view:header(x+pad,y+pad,inside,42*s)
        view:text(x+12*s,y+9*s,'Target',10,theme.muted,true)
        view:text(x+56*s,y+7*s,target.name or 'Target',13,theme.text,true,inside-108*s)
        view:text(x+width-12*s,y+7*s,target.hpp .. '%',13,theme.text,true,50*s,true)
        view:bar(x+12*s,y+31*s,width-24*s,6*s,clamp(target.hpp,100),hp_color(target.hpp,theme))
        y=y+40*s
    end
    local row = (wide and 42 or 34)*s
    local mp = theme.light and {44,102,161} or {120,186,245}
    for i, member in ipairs(data.members) do
        local top=y+pad+(i-1)*row
        local low=member.hpp and member.hpp<=25
        local hp=hp_color(member.hpp,theme)
        view:pill(x+pad,top,inside,row-2*s,(wide or i%2==0) and theme.header or theme.panel,view.alpha)
        if low or member.slot==0 then view:pill(x+6*s,top+5*s,3*s,row-12*s,low and hp or theme.edge) end
        local name_width=(wide and 118 or 86)*s
        view:text(x+12*s,top+2*s,(low and '! ' or '') .. (member.name or 'Party member'),12,
            low and hp or theme.text,true,name_width-7*s)
        if member.job then view:text(x+12*s,top+(wide and 22 or 17)*s,member.job,10,theme.muted,true) end
        local start=x+12*s+name_width
        local meter_width=x+width-83*s-start
        meter(view,member.hpp,start,top+(wide and 5 or 2)*s,meter_width,'HP',theme,hp,s)
        meter(view,member.mpp,start,top+(wide and 23 or 17)*s,meter_width,
            member.mpp and member.mpp<=20 and '! MP' or 'MP',theme,mp,s)
        local tp=member.tp
        local ready=tp and tp>=1000
        local tp_color=(tp or 0)>=2000 and {251,146,60} or {255,214,123}
        if ready then view:pill(x+width-74*s,top+(row-22*s)/2,66*s,22*s,tp_color) end
        view:text(x+width-14*s,top+(ready and (row-16*s)/2 or 3*s),
            ready and tostring(tp) or (tp and tostring(tp) or '-'),12,
            ready and {21,19,28} or theme.muted,true,62*s,true,ready and tp_color or nil)
        if not ready and tp then
            view:bar(x+width-70*s,top+row-10*s,58*s,3*s,clamp(tp,1000),theme.muted)
        end
    end
end

return View
