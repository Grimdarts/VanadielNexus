-- Event-driven job status panel. Appearance and drawing primitives are shared with Nexus.
local M={}
local first={'Engaged','Idle','WS','Casting'}
local fallback={enabled=false,theme='nexus',scale=1,see=0,box=true,job_lines=true,font='Segoe UI'}
local warning={{251,191,36},{180,83,9}}
local empty={{251,113,133},{185,28,28}}

local function read(path,limit)
    if not path then return end
    local file=io.open(path,'rb')
    if not file then return end
    local bytes=file:read(limit)
    file:close()
    return bytes
end

function M.configuration(line)
    line='|'..(line or ''):gsub('%s+$','')..'|'
    local on,theme,size,see,box,lines=line:match('|panel,([01]),([%w_]+),(%d+),(%d+),([01]),([01])|')
    if not on then return fallback end
    local font=line:match('|panelfont,(%a[%w %-]*)|')
    return {enabled=on=='1',theme=theme,scale=math.max(30,math.min(350,tonumber(size)))/100,
        see=math.max(0,math.min(60,tonumber(see))),box=box=='1',job_lines=lines=='1',
        font=font and #font<=32 and font or fallback.font}
end

function M.mode_rows(modes,order,defaults,saved,kiting)
    local rows,chips,seen,rest={},{},{},{}
    local function add(family,value,off,chip)
        if value==nil or value==off then return end
        local highlight=value~=(saved[family] or defaults[family] or off)
        if chip then
            chips[#chips+1]={label=(family=='TH' and 'TH '..value or family),highlight=highlight}
        else
            rows[#rows+1]={label=family,value=value,highlight=highlight}
        end
    end
    local function family_row(family)
        local choices=order[family] or {}
        if family=='TH' then
            if modes[family]~='Off' then add(family,modes[family],'None',true) end
        elseif choices[1]=='Off' and choices[2]=='On' or choices[1]=='On' and choices[2]=='Off' then
            add(family,modes[family],'Off',modes[family]=='On')
        else add(family,modes[family]) end
    end
    for _,family in ipairs(first) do seen[family]=true; family_row(family) end
    for family in pairs(modes) do if not seen[family] then rest[#rest+1]=family end end
    table.sort(rest)
    for _,family in ipairs(rest) do family_row(family) end
    add('Kiting',kiting and 'On' or 'Off','Off',true)
    return rows,chips
end

local function visible_position(windower,x,y,w,h)
    if not windower.get_windower_settings then return x,y end
    local screen=windower.get_windower_settings()
    return math.max(0,math.min(x,(screen.ui_x_res or 1920)-w)),
        math.max(0,math.min(y,(screen.ui_y_res or 1080)-h))
end

local function draw(layer,cfg,x,y,theme,heading,weapon,rows,chips,lines,windower)
    local scale=cfg.scale
    local width,pad,row_h=228*scale,10*scale,16*scale
    local chip_x,chip_row=pad,0
    for _,chip in ipairs(chips) do
        chip.width=(#chip.label*8+14)*scale   -- bold text; a guess that is too small cuts it off
        if chip_x+chip.width>width-pad then chip_x,chip_row=pad,chip_row+1 end
        chip.x,chip.row=chip_x,chip_row
        chip_x=chip_x+chip.width+4*scale
    end
    local chip_h=#chips>0 and (chip_row+1)*24*scale+11*scale or 0
    local height=34*scale+#rows*row_h+chip_h+(#lines>0 and 7*scale+#lines*row_h or 0)
    x,y=visible_position(windower,x,y,width,height)
    local left,right=x+pad,x+width-pad
    local top=y+27*scale
    local boxed=cfg.box
    layer:begin(theme,scale,cfg.see,1)
    layer.boxed=boxed
    if boxed then
        layer:panel(x,y,width,height)
        layer:header(x+4*scale,y+4*scale,width-8*scale,19*scale)
    else
        layer:image(left,y+23*scale,right-left,scale,theme.edge,230)
    end
    local style={font=cfg.font,width=(not boxed or cfg.see>=25) and 2 or 1}
    layer:rounded(left,y+10*scale,5*scale,5*scale,theme.edge,255,'panel',2)
    layer:text(left+10*scale,y+5*scale,heading,11,theme.text,true,width*.43,false,nil,style)
    if weapon then layer:text(right,y+6*scale,weapon,10,theme.muted,false,width*.47,true,nil,style) end
    local light=theme.light and 2 or 1
    local function row(entry)
        local ink=entry.highlight and theme.edge or entry.tone=='warn' and warning[light]
            or entry.tone=='bad' and empty[light] or theme.text
        if entry.highlight and boxed then
            layer:rounded(left-4*scale,top,right-left+8*scale,row_h-1,theme.edge,36,'panel',3)
            layer:image(left-4*scale,top,scale,row_h-1,theme.edge,220)
        end
        layer:text(left,top,entry.label,10,theme.muted,false,width*.48,false,nil,style)
        layer:text(right,top,tostring(entry.value),10,ink,true,width*.44,true,nil,style)
        top=top+row_h
    end
    for _,entry in ipairs(rows) do row(entry) end
    -- Windower leaves blank space above the letters: the middle of the capitals is 1.31 font sizes down.
    local chip_text=10*scale-math.max(1,math.floor(9*scale+0.5))*1.31
    local chip_style={font=style.font,width=style.width,center_x=true}
    for _,chip in ipairs(chips) do
        local ink=chip.highlight and theme.edge or theme.muted
        local cy=top+9*scale+chip.row*24*scale   -- clear of the letters in the row above
        layer:rounded(x+chip.x,cy,chip.width,20*scale,ink,45,'panel',4)
        layer:rounded(x+chip.x,cy,chip.width,20*scale,ink,220,'edge',4,true)
        layer:text(x+chip.x+chip.width/2,cy+chip_text,chip.label,9,ink,true,chip.width-6*scale,false,nil,chip_style)
    end
    top=top+chip_h
    if #lines>0 then
        layer:image(left,top,right-left,scale,theme.track,200)
        top=top+7*scale
        for _,entry in ipairs(lines) do row(entry) end
    end
    layer:finish()
    layer:catch_clicks(x,y,width,height)
    return width,height,x,y
end

function M.new(env,binding,job,routing,observe,now,notify,folder,root,options)
    local panel,disposers={},{}
    local windower=env.windower
    local schedule=options and options.schedule or coroutine.schedule
    local create=options and options.renderer
    local filename=('-%.0f-%s'):format(binding.server,binding.character:lower())
    local mode_path=folder and folder..'/status-panel'..filename..'.cfg'
    local path=folder and folder..'/status-panel'..filename..'.layout'
    local settings_path=root and root..'../data/small-addons.txt'
    local candidate,identity,config,local_choice,character_choice,awaiting
    local x,y,layer,palette,box,clean,layout,drag
    local active,pending,settling,inventory_pending,inventory_dirty,counts,next_count
    local signature,shown,bounds,fit_passes
    local default_x,default_y=20,520

    local function send(command)
        if windower.send_command then windower.send_command(command) end
    end
    local function save(file_path,bytes)
        local file=file_path and io.open(file_path,'wb')
        if file then
            local written=file:write(bytes)
            if file:close() and written then return true end
        end
        notify('Could not save the Job Status Panel settings.')
    end
    local function publish(value)
        if bounds==value then return end
        bounds=value
        send('nexus_overlay panel_bounds '..(value or 'off'))
    end
    local function hide()
        if shown then layer:hide() end
        shown,signature,drag=nil,nil,nil
    end
    local function dispose()
        hide()
        if layer then
            layer:destroy()
            inventory_dirty=true
        end
        layer,box=nil,nil
        publish(nil)
    end
    local function enabled()
        if awaiting then return false end
        if character_choice~=nil then return character_choice end
        if local_choice~=nil then return local_choice end
        return config.enabled
    end
    local function visible()
        return active and enabled() and not clean and not layout
    end
    local function renderer()
        if create then return create() end
        if not root or not env.texts then return end
        local load=env.gearswap and env.gearswap.require or require
        local pieces=(env.dofile or dofile)(root..'pieces.lua')
        local themes=load('json').parse(read(root..'themes.json',65536) or '')
        for _,theme in pairs(themes) do
            for _,field in ipairs{'panel','header','edge','text','muted','outline','track'} do
                theme[field]=pieces.color(theme[field])
            end
        end
        return pieces.new(root,load('images'),env.texts),themes
    end
    local function later(callback,delay)
        if not schedule then return end
        local session=active
        schedule(function() if active and session==active then callback() end end,delay)
        return true
    end
    local repaint
    local function count(collector)
        local time=now()
        if inventory_dirty and time>=next_count then
            counts=collector(windower.ffxi.get_items)
            inventory_dirty,next_count=false,time+1
        end
        if inventory_dirty and not inventory_pending then
            inventory_pending=later(function()
                inventory_pending=nil
                repaint()
            end,math.max(0.01,next_count-time))
        end
        return counts
    end
    repaint=function(fit)
        if not active then return end
        if not enabled() then dispose(); return end
        if not visible() then hide(); return end
        if not layer then
            local ok,l,p=pcall(renderer)
            if not ok or not l then return end
            layer,palette=l,p
        end
        local heading=binding.job..' / '..(identity.sub or '--')
        local weapon=routing.weapon
        if weapon=='Default' then weapon=nil end
        if weapon then weapon=weapon:gsub('[%c]',' '):gsub('\\','/'):sub(1,24) end
        local rows,chips=M.mode_rows(routing.modes,routing.mode_order or {},routing.mode_defaults or {},
            candidate.settings.default_modes or {},routing.tier.kiting)
        local lines=config.job_lines and job.status_lines and job.status_lines{
            settings=candidate.settings,buffs=env.buffactive or {},count_inventory=count} or {}
        local key={heading,weapon or ''}
        for _,group in ipairs{rows,chips,lines} do
            for _,row in ipairs(group) do
                key[#key+1]=row.label
                key[#key+1]=tostring(row.value)
                key[#key+1]=row.tone or tostring(row.highlight)
            end
        end
        local new_signature=table.concat(key,'\1')
        if not fit and new_signature==signature then return end
        fit_passes=fit and fit_passes+1 or 0
        signature=new_signature
        local w,h,px,py=draw(layer,config,x,y,palette[config.theme] or palette.nexus,
            heading,weapon,rows,chips,lines,windower)
        shown,box=true,{x=px,y=py,w=w,h=h}
        publish(('%d %d %d %d'):format(math.floor(px),math.floor(py),math.floor(w),math.floor(h)))
        if layer.restless and not settling and fit_passes<14 then
            -- Windower text extents become available after drawing. Only settle following a changed draw.
            settling=later(function()
                settling=nil
                if shown then repaint(true) end
            end,0.05)
        end
    end
    local function queue()
        if not visible() or pending then return end
        pending=later(function()
            pending=nil
            repaint()
        end,0.01)
        if not pending then repaint() end
    end
    local function move(px,py)
        if box then px,py=visible_position(windower,px,py,box.w,box.h) end
        x,y=math.floor(px),math.floor(py)
        save(path,('%d %d\n'):format(x,y))
        if box then publish(('%d %d %d %d'):format(x,y,math.floor(box.w),math.floor(box.h))) end
        signature=nil
        repaint()
    end
    local function signal(command,topic,value,px,py)
        if command~='nexus_overlay' then return end
        if topic=='clean_screen' then
            clean=value=='on'
        elseif topic=='layout' then
            layout=value=='on'
        elseif topic=='panel_settings' and value=='changed' then
            local lines=config.job_lines
            config=M.configuration(read(settings_path,2048))
            if lines~=config.job_lines then inventory_dirty=true end
            signature=nil
        elseif topic=='panel_character' and (value=='on' or value=='off' or value=='default') then
            awaiting=nil
            character_choice=nil
            if value~='default' then character_choice=value=='on' end
        elseif topic=='panel_position' and value=='move' then
            px,py=tonumber(px),tonumber(py)
            if px and py and math.abs(px)<=32767 and math.abs(py)<=32767 then move(px,py) end
            return
        else return end
        repaint()
    end
    local function mouse(kind,mx,my,_,blocked)
        if not shown or not box then return end
        if kind==1 and not blocked and mx>=box.x and mx<=box.x+box.w and my>=box.y and my<=box.y+box.h then
            drag={dx=mx-box.x,dy=my-box.y}
            return true
        elseif kind==2 and drag then
            local px,py=mx-drag.dx,my-drag.dy
            drag=nil
            move(px,py)
            return true
        elseif kind==0 and drag then
            local px,py=mx-drag.dx,my-drag.dy
            px,py=visible_position(windower,px,py,box.w,box.h)
            layer:translate(px-box.x,py-box.y)
            box.x,box.y=px,py
            return true
        end
    end
    local function inventory(bag)
        if active and enabled() and config.job_lines and job.status_lines
            and (bag==0 or bag==5 or bag==6 or bag==7) then
            inventory_dirty=true
            queue()
        end
    end

    function panel.start(value,player)
        candidate,identity,active=value,player,{}
        config=M.configuration(read(settings_path,2048))
        local setting=(read(mode_path,32) or ''):match('^panel=(%a+)')
        local_choice=nil
        if setting=='on' or setting=='off' then local_choice=setting=='on' end
        local px,py=(read(path,64) or ''):match('^(-?%d+) (-?%d+)%s*$')
        px,py=tonumber(px),tonumber(py)
        if px and py and math.abs(px)<=32767 and math.abs(py)<=32767 then x,y=px,py
        else x,y=default_x,default_y end
        clean,layout,character_choice,awaiting=false,false,nil,nil
        inventory_dirty,counts,next_count=true,nil,0
        disposers={observe('unhandled command',signal)}
        if env.texts or create then
            disposers[#disposers+1]=observe('mouse',mouse)
            if job.status_lines then
                disposers[#disposers+1]=observe('add item',inventory)
                disposers[#disposers+1]=observe('remove item',inventory)
            end
        end
        if (config~=fallback or local_choice==true) and root and windower.file_exists
            and windower.file_exists(root..'../VanadielNexus.lua') then
            awaiting=later(function() awaiting=nil; repaint() end,0.5)
            send('nexus_overlay clean_screen query')
            send('nexus_overlay panel_character query')
        end
        repaint()
    end
    function panel.change(value,player)
        candidate,identity=value,player
        queue()
    end
    function panel.command(value)
        if value=='reset' then move(default_x,default_y); return end
        if value=='' or value=='toggle' then value=enabled() and 'off' or 'on' end
        if value~='on' and value~='off' then notify('Use gs c ps panel on|off|toggle|reset.'); return end
        if save(mode_path,'panel='..value..'\n') then
            character_choice,local_choice,awaiting=nil,value=='on',nil
            if local_choice then inventory_dirty=true end
            repaint()
        end
    end
    function panel.stop()
        for _,dispose_event in ipairs(disposers) do dispose_event() end
        dispose()
        active,pending,settling,inventory_pending=nil,nil,nil,nil
    end
    return panel
end

return M
