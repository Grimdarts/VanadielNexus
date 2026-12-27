-- G13 layout using the same Windower drawing pieces as the other Nexus overlays.
local View={}
local rows={7,7,5,3}
local header_h,grid_top,footer_h=48,56,18
local colors={
    ws={{224,176,74},{154,99,9}},
    spell={{34,211,238},{3,105,161}},
    ja={{52,211,153},{21,128,61}},
    pet={{251,113,133},{190,18,60}},
    item={{251,146,60},{194,65,12}},
    addon={{129,140,248},{67,56,202}},
    mode={{192,132,252},{126,34,206}},
    utility={{148,163,184},{84,67,49}},
    -- Legacy spell school aliases map to unified spell cyan (9A).
    heal={{34,211,238},{3,105,161}},
    buff={{34,211,238},{3,105,161}},
    enfeeble={{34,211,238},{3,105,161}},
}
local legend_items={
    {'ws','WS'},{'spell','Spell'},{'ja','JA'},{'pet','Pet'},
    {'item','Item'},{'addon','Addon'},{'mode','Mode'},
}
local recast_amber={{251,191,36},{154,52,18}}
local recast_bg={{11,16,32},{232,206,174}}
local recast_bar={{251,191,36},{180,83,9}}

local function clean(text)
    return (tostring(text or ''):gsub('[%c]',' '):gsub('\\','/'))
end

-- Windower reports the size a text had a draw or two ago, so a fresh text cannot be measured in time to place it
-- (Found 24). Work the width out instead: Segoe UI advances for characters 32-126, in hundredths of the letter size.
local advances={
    [true]='2833495957878529373746712740274457575757575757575757272771717144957064627453527177324465519679766176655659726799666161374437714231546248625438626028285628926061626240443960548055544837333771',
    [false]='2728395954828023303042682240223954545454545454545454222268686845966457627051496971273658479075755675605352696293595557303830684227515946595231595724245024865759595935423457487246484530243068'}
local font_factor={['Georgia']=1.15,['Cambria']=1.05,['Trebuchet MS']=1.07,['Calibri']=0.98}
local mono={['Cascadia Code']=0.59,['Consolas']=0.55}

function View.text_width(text,points,font,bold)
    local em,letters=0,0
    local table_=advances[bold==true]
    for i=1,#text do
        local byte=text:byte(i)
        if byte<128 or byte>=192 then
            letters=letters+1
            local at=(byte-32)*2+1
            em=em+(byte>=32 and byte<127 and tonumber(table_:sub(at,at+1)) or byte==194 and 28 or 70)/100
        end
    end
    if mono[font] then em=letters*mono[font] end
    return em*points*96/72*1.03*(font_factor[font] or 1)
end

local function shorten(text,width,measure)
    if measure(text)<=width then return text end
    while #text>0 and measure(text..'…')>width do text=text:gsub('[\128-\191]*$',''):sub(1,-2) end
    return (text:gsub('%s+$',''))..'…'
end

-- Whole pixels for every key, so the gaps between them stay even at small sizes.
local function key_box(row,column,x,y,s,kw,kh,w)
    local gap=math.max(2,math.floor(4*s+0.5))
    local pitch_x,pitch_y=math.floor((kw+4)*s),math.floor((kh+4)*s)
    local left=math.floor(x+(w*s-rows[row]*pitch_x+gap)/2+0.5)
    return left+(column-1)*pitch_x,math.floor(y+grid_top*s+0.5)+(row-1)*pitch_y,pitch_x-gap,pitch_y-gap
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

function View.dock_readout(state,job)
    return ('G13 · %s · %s'):format(state.page or 'M1',job)
end

function View.metrics(look,size,text_scale)
    local small=look=='flat'
    local scale=(size/7)*text_scale
    local key_w,key_h=small and 78 or 84,small and 44 or 48
    return scale,key_w,key_h,7*(key_w+4)+8,grid_top+4*(key_h+4)+footer_h+4
end

function View.same_page(previous,current)
    if not previous or previous.page~=current.page or previous.page_name~=current.page_name then return false end
    for i=1,22 do
        local a,b=previous.labels[i],current.labels[i]
        if a~=b and (not a or not b or a.label~=b.label or a.available~=b.available
            or a.category~=b.category or a.entry~=b.entry) then return false end
    end
    return true
end

-- Draws text by what the eye sees: the letters start at px and their capitals are centered on cy.
local function writer(layer,config,s,outlined)
    local base={font=config.font}
    if outlined then base.width=2; base.stroke_alpha=245 end
    local function points(size) return math.max(1,math.floor(size*s+0.5)) end
    local function width(value,size,bold) return View.text_width(value,points(size),config.font,bold) end
    local function draw(px,cy,value,size,color,bold,room,stroke,extra)
        local style=base
        if extra then
            style={font=base.font,width=base.width,stroke_alpha=base.stroke_alpha}
            for k,v in pairs(extra) do style[k]=v end
        end
        if room then value=shorten(value,room,function(v) return width(v,size,bold) end) end
        local pts=points(size)
        -- The layer scales sizes itself, and Windower leaves blank space left of and above the letters.
        layer:text(math.floor(px-pts*0.2+0.5),math.floor(cy-pts*1.31+0.5),value,pts/s,color,bold,nil,false,stroke,style)
    end
    return draw,width,points
end

function View.draw(layer, config, size, x, y, theme, opacity, job, sub, modes, state, kite, recasts, character)
    local flat=config.look=='flat'
    local boxed=config.box~=false
    local left_marker=config.stripes and config.marker=='left'
    local top_marker=config.stripes and not left_marker
    local light_idx=theme.light and 2 or 1
    local s,kw,kh,w,h=View.metrics(config.look,size,config.scale)
    local text,text_w,points=writer(layer,config,s,(not boxed) or (config.see or 0)>=25)
    local gap=4*s
    layer:begin(theme,s,config.see,opacity)
    if boxed then
        layer:panel(x,y,w*s,h*s)
        layer:header(x+gap,y+gap,(w-8)*s,header_h*s)
    else
        local strip_alpha=math.min(255,math.floor(layer.alpha*0.90))
        layer:rounded(x+gap,y+gap,(w-8)*s,header_h*s,theme.panel,strip_alpha,'panel',8)
        layer:rounded(x+gap,y+gap,(w-8)*s,header_h*s,theme.edge,math.min(255,layer.alpha+20),'edge',8,true)
    end

    -- Header Row 1: Nexus + Character · JOB/SUB on the left, mode badges on the right.
    local left_edge,right_edge=x+11*s,x+(w-10)*s
    local chip_h=math.floor(18*s+0.5)
    local row1_top=math.floor(y+7*s+0.5)
    local row1_mid=row1_top+chip_h/2
    local job_text=clean(job)..'/'..clean(sub or '--')
    local char_text=character and clean(character) or ''
    local id_text=char_text~='' and (char_text..' · '..job_text) or job_text

    local chips={
        {label='Idle '..clean(modes.Idle),border=theme.track,ink=theme.text},
        {label='TP '..clean(modes.Engaged),border=theme.track,ink=theme.text},
    }
    if kite then
        chips[#chips+1]={label='Kite',border=theme.edge,ink=theme.edge}
    end
    if modes.TH and modes.TH~='None' and modes.TH~='Off' then
        chips[#chips+1]={label='TH '..clean(modes.TH),border=colors.ws[light_idx],ink=colors.ws[light_idx]}
    end
    local chip_gap,chip_pad=math.max(2,math.floor(4*s+0.5)),math.max(3,math.floor(6*s+0.5))
    local modes_w=(#chips-1)*chip_gap
    for _,chip in ipairs(chips) do
        chip.w=math.ceil(text_w(chip.label,9.5,true))+2*chip_pad
        modes_w=modes_w+chip.w
    end
    -- Short of room: the brand goes first, then the longest mode names are cut.
    local id_w,nexus_w=text_w(id_text,10.5,true),text_w('Nexus',11,true)+8*s
    local room=right_edge-left_edge-8*s
    local brand=nexus_w+id_w+modes_w<=room
    local modes_room=room-math.min(id_w,150*s)
    if modes_w>modes_room then
        local gaps=(#chips-1)*chip_gap
        local ratio=math.max(0.4,(modes_room-gaps)/math.max(1,modes_w-gaps))
        modes_w=gaps
        for _,chip in ipairs(chips) do
            chip.w=math.floor(chip.w*ratio)
            modes_w=modes_w+chip.w
        end
    end
    local id_x=left_edge
    if brand then
        text(left_edge,row1_mid,'Nexus',11,theme.edge,true)
        id_x=id_x+nexus_w
    end
    text(id_x,row1_mid,id_text,10.5,theme.text,true,right_edge-modes_w-8*s-id_x)

    local mx=math.floor(right_edge-modes_w)
    local chip_alpha=math.min(255,math.floor(layer.alpha*0.85))
    for _,chip in ipairs(chips) do
        layer:pill(mx,row1_top,chip.w,chip_h,theme.panel,chip_alpha)
        layer:rounded(mx,row1_top,chip.w,chip_h,chip.border,195,'edge',4,true)
        text(mx+chip_pad,row1_mid,chip.label,9.5,chip.ink,true,chip.w-2*chip_pad+1)
        mx=mx+chip.w+chip_gap
    end

    -- Header Row 2: auto-sized M1/M2/M3 bank pills + optional 7-color legend.
    local bank_h=math.floor(19*s+0.5)
    local row2_top=math.floor(y+29*s+0.5)
    local row2_mid=row2_top+bank_h/2
    local banks={}
    local banks_w=2*chip_gap
    for i=1,3 do
        local bank='M'..i
        local active=state.page==bank
        local custom=(state.page_names and state.page_names[bank]) or (active and state.page_name)
        local label=custom and custom~='' and (bank..' '..clean(custom)) or bank
        local label_w=text_w(label,10,true)
        banks[i]={active=active,label=label,label_w=label_w,w=math.ceil(math.max(28*s,label_w+2*chip_pad))}
        banks_w=banks_w+banks[i].w
    end
    local bank_room=right_edge-left_edge
    if banks_w>bank_room then
        local ratio=(bank_room-2*chip_gap)/(banks_w-2*chip_gap)
        for i=1,3 do banks[i].w=math.floor(banks[i].w*ratio) end
    end
    local bank_x=math.floor(x+9*s+0.5)
    for i=1,3 do
        local b=banks[i]
        local inside=b.w-2*chip_pad+1
        local label_x=bank_x+math.max(chip_pad,(b.w-b.label_w)/2)
        if b.active then
            layer:pill(bank_x,row2_top,b.w,bank_h,theme.edge)
            text(label_x,row2_mid,b.label,10,theme.panel,true,inside,theme.edge,{stroke_alpha=0})
        else
            layer:pill(bank_x,row2_top,b.w,bank_h,theme.panel,math.min(255,math.floor(layer.alpha*0.90)))
            layer:rounded(bank_x,row2_top,b.w,bank_h,theme.track,190,'edge',4,true)
            text(label_x,row2_mid,b.label,10,theme.muted,true,inside)
        end
        bank_x=bank_x+b.w+chip_gap
    end
    if config.stripes then
        local dot=math.max(3,math.floor(5*s+0.5))
        local dot_gap,item_gap=math.max(2,math.floor(3*s+0.5)),math.max(4,math.floor(7*s+0.5))
        local legend_w=(#legend_items-1)*item_gap
        local item_widths={}
        for i,item in ipairs(legend_items) do
            item_widths[i]=dot+dot_gap+math.ceil(text_w(item[2],8.5))
            legend_w=legend_w+item_widths[i]
        end
        if bank_x+6*s+legend_w<=right_edge then
            local lx=math.floor(right_edge-legend_w)
            for i,item in ipairs(legend_items) do
                layer:image(lx,math.floor(row2_mid-dot/2+0.5),dot,dot,colors[item[1]][light_idx],255)
                text(lx+dot+dot_gap,row2_mid,item[2],8.5,theme.muted,false)
                lx=lx+item_widths[i]+item_gap
            end
        end
    end

    -- Staggered 7/7/5/3 G1-G22 keycap grid.
    local n=0
    local pad_l=math.max(3,math.floor((left_marker and 8 or 6)*s+0.5))
    local wash_alpha=math.floor((theme.light and 22 or 20)*(layer.alpha/255))
    local bar_h=math.max(1,math.floor(2.5*s))
    local badge_h=math.max(points(8.5)+3,math.floor((flat and 12 or 13)*s+0.5))
    for row,count in ipairs(rows) do
        for column=1,count do
            n=n+1
            local cx,cy,cw,ch=key_box(row,column,x,y,s,kw,kh,w)
            local slot=state.labels[n]
            local face=slot and theme.header or theme.panel
            local face_alpha=slot and (boxed and layer.alpha or math.min(255,layer.alpha+10))
                or math.floor(layer.alpha*(boxed and 0.75 or 0.65))
            layer:pill(cx,cy,cw,ch,face,face_alpha)
            if boxed then
                layer:rounded(cx,cy,cw,ch,theme.track,theme.light and 155 or 110,'edge',4,true)
            else
                layer:rounded(cx,cy,cw,ch,theme.outline,math.min(255,layer.alpha+20),'edge',4,true)
            end
            local stripe=top_marker and math.max(2,math.floor(3*s)) or 0
            if slot and config.stripes then
                local accent=(colors[slot.category] or colors.utility)[light_idx]
                layer:image(cx+2,cy+2,cw-4,ch-4,accent,wash_alpha)
                if left_marker then
                    layer:image(cx+1,cy+4*s,math.max(2,3.5*s),ch-8*s,accent,255)
                else
                    layer:image(cx+4*s,cy+1,cw-8*s,stripe,accent,255)
                end
            end
            local seconds=slot and recasts and recasts[slot.entry]
            local bar_top=cy+ch-bar_h-1
            if seconds then
                layer:image(cx+pad_l,bar_top,cw-2*pad_l,bar_h,recast_bar[light_idx],235)
            elseif not flat then
                layer:image(cx+pad_l,bar_top,cw-2*pad_l,bar_h,theme.outline,theme.light and 75 or 185)
            end
            local badge_top=cy+1+stripe+math.floor(s+0.5)
            local badge_mid=badge_top+badge_h/2
            text(cx+pad_l,badge_mid,'G'..n,8.5,theme.muted,true)
            if slot then
                if seconds then
                    local timer=seconds<60 and ('%ds'):format(seconds)
                        or ('%d:%02d'):format(math.floor(seconds/60),seconds%60)
                    local tw=text_w(timer,8.5,true)
                    local pw=math.ceil(math.max(20*s,tw+6*s))
                    local px=cx+cw-math.max(2,math.floor(4*s))-pw
                    layer:pill(px,badge_top,pw,badge_h,recast_bg[light_idx],theme.light and 230 or 225)
                    layer:rounded(px,badge_top,pw,badge_h,recast_amber[light_idx],theme.light and 155 or 175,'edge',3,true)
                    text(px+(pw-tw)/2,badge_mid,timer,8.5,recast_amber[light_idx],
                        true,nil,recast_bg[light_idx],{stroke_alpha=theme.light and 0 or 180})
                end
                -- The largest letters that fit two lines under the key's name; names wrap before they are cut.
                local width=cw-pad_l-math.max(2,math.floor(3*s))
                local top=badge_top+badge_h
                local room=bar_top-top
                local pts=points(flat and 9 or 10)
                local function measure(v) return View.text_width(v,pts,config.font,true) end
                while pts>5 and pts*2.5>room do pts=pts-1 end
                local least=math.max(5,pts-2)
                local first,second=View.wrap(slot.label,width,measure)
                -- Smaller letters come before a break inside a word.
                while second and pts>least and (measure(second)>width or first..second==clean(slot.label)) do
                    pts=pts-1
                    first,second=View.wrap(slot.label,width,measure)
                end
                local line=math.min(room/2,pts*1.45)
                local ink=slot.available and theme.text or theme.muted
                local label_style=(not slot.available) and {alpha=145} or (seconds and {alpha=185} or nil)
                local mid=top+room/2
                text(cx+pad_l,second and mid-line/2 or mid,first,pts/s,ink,true,width,nil,label_style)
                if second then
                    text(cx+pad_l,mid+line/2,second,pts/s,ink,true,width,nil,label_style)
                end
            end
        end
    end

    -- Footer bar: Last action (drawn by View.activity) on left, Alt+F12 hint on right.
    local footer=y+(h-footer_h-4)*s
    if boxed then
        layer:header(x+gap,footer,(w-8)*s,footer_h*s)
    else
        local strip_alpha=math.min(255,math.floor(layer.alpha*0.86))
        layer:rounded(x+gap,footer,(w-8)*s,footer_h*s,theme.panel,strip_alpha,'panel',6)
        layer:rounded(x+gap,footer,(w-8)*s,footer_h*s,theme.edge,math.min(255,layer.alpha),'edge',6,true)
    end
    local hint=View.hint(config)
    text(right_edge-text_w(hint,9.5),footer+footer_h*s/2,hint,9.5,theme.muted,false)
    layer:finish()
    return w*s,h*s
end

function View.hint(config)
    return config.mode=='dock' and 'Alt+F12 to tuck'
        or config.mode=='popup' and 'Alt+F12 to pin' or 'Alt+F12 to hide'
end

function View.activity(layer,config,size,x,y,theme,opacity,state)
    local s,kw,kh,w,h=View.metrics(config.look,size,config.scale)
    layer:begin(theme,s,config.see,opacity)
    local key=state.key
    if key then
        for row,count in ipairs(rows) do
            if key<=count then
                local cx,cy,cw,ch=key_box(row,key,x,y,s,kw,kh,w)
                layer:rounded(cx,cy,cw,ch,theme.edge,255,'edge',4,true)
                break
            end
            key=key-count
        end
    end
    local text,text_w=writer(layer,config,s,config.box==false or (config.see or 0)>=25)
    text(x+11*s,y+(h-footer_h/2-4)*s,'Last: '..clean(state.last or '--'),9.5,theme.muted,false,
        (w-29)*s-text_w(View.hint(config),9.5))
    layer:finish()
end

return View
