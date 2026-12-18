-- G13 layout using the same Windower drawing pieces as the other Nexus overlays.
local View={}
local rows={7,7,5,3}
local colors = {
    heal={{74,222,128},{31,118,58}}, buff={{56,189,248},{36,89,141}},
    enfeeble={{248,113,113},{164,44,48}}, ws={{249,202,91},{151,95,14}},
    utility={{148,163,184},{84,67,49}},
}

local function clean(text)
    return (tostring(text or ''):gsub('[%c]',' '):gsub('\\','/'))
end

function View.wrap(text, width, measure)
    text=clean(text)
    if measure(text)<=width then return text end
    local last, first
    for split in text:gmatch('()%s+') do
        if measure(text:sub(1,split-1))<=width then last=split else break end
    end
    if last then
        first=text:sub(1,last-1)
        return first,text:sub(last):gsub('^%s+','')
    end
    for split in text:gmatch('()[%z\1-\127\194-\244][\128-\191]*') do
        if measure(text:sub(1,split-1))<=width then last=split else break end
    end
    if last and last>1 then return text:sub(1,last-1),text:sub(last) end
    return text
end

function View.metrics(look,size,text_scale)
    local small=look=='flat'
    local scale=(size/7)*text_scale
    local key_w,key_h=small and 70 or 76,small and 34 or 42
    return scale,key_w,key_h,7*(key_w+4)+8,4*(key_h+4)+56
end

function View.same_page(previous,current)
    if not previous or previous.page~=current.page or previous.page_name~=current.page_name then return false end
    for i=1,22 do
        local a,b=previous.labels[i],current.labels[i]
        if a~=b and (not a or not b or a.label~=b.label or a.available~=b.available
            or a.category~=b.category) then return false end
    end
    return true
end

function View.draw(layer, config, size, x, y, theme, opacity, job, sub, modes, state, kite, measure)
    local flat=config.look=='flat'
    local style={font=config.font}
    local function text(px,py,value,pixels,color,bold,width,align_right,stroke)
        layer:text(px,py,value,pixels,color,bold,width,align_right,stroke,style)
    end
    local s,kw,kh,w,h=View.metrics(config.look,size,config.scale)
    local gap=4*s
    layer:begin(theme,s,config.see,opacity)
    layer:panel(x,y,w*s,h*s)
    layer:header(x+gap,y+gap,(w-8)*s,24*s)
    text(x+10*s,y+8*s,'Nexus',11,theme.edge,true,50*s)
    text(x+61*s,y+8*s,job..'/'..(sub or '--'),11,theme.text,true,70*s)
    local bank_x=x+137*s
    for i=1,3 do
        local bank='M'..i
        local active=state.page==bank
        local label=active and state.page_name and state.page_name~='' and bank..' '..clean(state.page_name) or bank
        local bank_w=active and 109 or 26
        layer:pill(bank_x,y+7*s,bank_w*s,18*s,active and theme.edge or theme.panel)
        text(bank_x+4*s,y+8*s,label,10,active and theme.panel or theme.muted,true,(bank_w-8)*s,
            false,active and theme.edge or nil)
        bank_x=bank_x+(bank_w+4)*s
    end
    local modes_label='Idle '..modes.Idle..'   TP '..modes.Engaged
    if kite then modes_label=modes_label..'   Kite' end
    if modes.TH and modes.TH~='None' and modes.TH~='Off' then modes_label=modes_label..'   TH '..modes.TH end
    text(x+(w-10)*s,y+8*s,modes_label,10,theme.muted,true, (w-322)*s,true)

    local n=0
    for row,count in ipairs(rows) do
        local cy=y+(31+(row-1)*(kh+4))*s
        local left=x+(w-count*(kw+4)+4)*s/2
        for column=1,count do
            n=n+1
            local cx=left+(column-1)*(kw+4)*s
            local slot=state.labels[n]
            local face=slot and theme.header or theme.panel
            layer:pill(cx,cy,kw*s,kh*s,face,slot and layer.alpha or math.floor(layer.alpha*.75))
            if not flat then layer:image(cx+5*s,cy+(kh-3)*s,(kw-10)*s,2*s,theme.outline,190) end
            if slot and config.stripes then
                layer:image(cx+5*s,cy+s,(kw-10)*s,2*s,
                    (colors[slot.category] or colors.utility)[theme.light and 2 or 1],255)
            end
            text(cx+5*s,cy+3*s,'G'..n,9,theme.muted,true)
            if slot then
                local width=(kw-10)*s
                local font=flat and 9 or 10
                local first,second=View.wrap(slot.label,width,function(text) return measure(text,font*s) end)
                while second and measure(second,font*s)>width and font>8 do
                    font=font-1
                    first,second=View.wrap(slot.label,width,function(text) return measure(text,font*s) end)
                end
                local ink=slot.available and theme.text or theme.muted
                text(cx+5*s,cy+14*s,first,font,ink,true,width)
                if second then text(cx+5*s,cy+(flat and 23 or 26)*s,second,font,ink,true,width) end
            end
        end
    end
    local footer=y+(h-21)*s
    layer:header(x+gap,footer,(w-8)*s,17*s)
    text(x+(w-10)*s,footer+1*s,config.mode=='popup' and 'Alt+F12 to pin' or 'Alt+F12 to hide',
        10,theme.muted,false,127*s,true)
    layer:finish()
    return w*s,h*s
end

function View.activity(layer,config,size,x,y,theme,opacity,state)
    local s,kw,kh,w,h=View.metrics(config.look,size,config.scale)
    layer:begin(theme,s,config.see,opacity)
    local key=state.key
    if key then
        for row,count in ipairs(rows) do
            if key<=count then
                local left=x+(w-count*(kw+4)+4)*s/2
                local top=y+(31+(row-1)*(kh+4))*s
                layer:rounded(left+(key-1)*(kw+4)*s,top,kw*s,kh*s,theme.edge,255,'edge',4,true)
                break
            end
            key=key-count
        end
    end
    layer:text(x+10*s,y+(h-20)*s,'Last: '..clean(state.last or '--'),10,theme.muted,false,(w-150)*s,
        nil,nil,{font=config.font})
    layer:finish()
end

return View
