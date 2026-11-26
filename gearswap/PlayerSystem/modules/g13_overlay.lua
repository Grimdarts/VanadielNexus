-- Display-only G13 overlay. Controls supplies the resolved keys and press results.
local M={}
local row_sizes={7,7,5,3}
local gold,teal,dim='208,180,119','106,180,191','104,117,135'
local cell_width=14
local popup_seconds,fade_seconds=4,0.35

-- The bridge plan currently specifies this one spelling. Keep both displays in sync.
local short_names={['Elemental Siphon']='E.Siphon'}

local function clean(text)
    -- Windower interprets backslash sequences in text primitives.
    return (text:gsub('[%c]', ' '):gsub('\\','/'))
end

local function length(text)
    local _,continuations=text:gsub('[\128-\191]','')
    return #text-continuations
end

local function wrap(text,width)
    text=text:gsub('^%s+',''):gsub('%s+$','')
    local lines={}
    while length(text)>width do
        local pos,space,count=1,nil,0
        while count<width do
            if text:sub(pos,pos)==' ' then space=pos end
            pos=pos+1
            while text:sub(pos,pos):match('[\128-\191]') do pos=pos+1 end
            count=count+1
        end
        if text:sub(pos,pos)==' ' then space=pos end
        -- Prefer a word boundary when the remainder fits on the second line.
        local cut=space and space>1 and length(text:sub(space+1))<=width and space or pos
        lines[#lines+1]=text:sub(1,cut-1):gsub('%s+$','')
        text=text:sub(cut):gsub('^%s+','')
    end
    lines[#lines+1]=text
    return lines
end

local function tint(color,text)
    return '\\cs('..color..')'..text..'\\cr'
end

local function pad(text,width)
    return text..string.rep(' ',width-length(text))
end

local function render(job,sub,modes,controls,kiting)
    local header=tint(gold,'NOVA')..'  '..job..'/'..(sub or '--')..'  '..tint(teal,controls.page)
        ..'    Idle:'..modes.Idle..'  Engaged:'..modes.Engaged
    if kiting then header=header..'  Kite' end
    if modes.TH and modes.TH~='None' and modes.TH~='Off' then header=header..'  TH:'..modes.TH end
    local lines={header}
    local keys,widths={},{}
    local key=0
    for _,count in ipairs(row_sizes) do
        for column=1,count do
            key=key+1
            local slot=controls.labels[key]
            local label=slot and clean(slot.label) or ''
            local parts=wrap(label,cell_width)
            if #parts>2 then
                local name,target=label:match('^(.-)( %-> .+)$')
                local short=short_names[name or label]
                if short then parts=wrap(short..(target or ''),cell_width) end
            end
            local width=cell_width
            if #parts>2 then
                -- A player label with no known short name still gets displayed in full.
                width=math.ceil(length(label)/2)
                parts=wrap(label,width)
            end
            widths[column]=math.max(widths[column] or cell_width,width)
            keys[key]={parts=parts,color=slot and slot.available and teal or dim,
                label_color=slot and not slot.available and dim or nil}
        end
    end

    local function border(count)
        local cells={}
        for i=1,count do cells[i]=string.rep('-',widths[i]+2) end
        return tint(dim,'+'..table.concat(cells,'+')..'+')
    end
    key=0
    for row,count in ipairs(row_sizes) do
        if row==1 or row_sizes[row-1]~=count then lines[#lines+1]=border(count) end
        for line=0,2 do
            local cells={}
            for column=1,count do
                local number=key+column
                local cell=keys[number]
                local text=line==0 and ('G'..number) or (cell.parts[line] or '')
                local color=line==0 and cell.color or cell.label_color
                text=pad(text,widths[column])
                if color then text=tint(color,text) end
                cells[column]=' '..text..' '
            end
            local edge=tint(dim,'|')
            lines[#lines+1]=edge..table.concat(cells,edge)..edge
        end
        key=key+count
        lines[#lines+1]=border(count)
    end
    local footer='Last: '..clean(controls.last or '--')
    local panel_width=1
    for _,width in ipairs(widths) do panel_width=panel_width+width+3 end
    for _,line in ipairs(wrap(footer,panel_width)) do lines[#lines+1]=line end
    return table.concat(lines,'\n')
end

local function read(path)
    if not path then return nil,2 end
    local file,_,code=io.open(path,'rb')
    if not file then return nil,code end
    local bytes=file:read(128)
    file:close()
    return bytes
end

local function write(path,bytes)
    if not path then return false,'app data directory unavailable' end
    local file,problem=io.open(path,'wb')
    if not file then return false,problem end
    local written,write_problem=file:write(bytes)
    local closed,close_problem=file:close()
    return written and closed,write_problem or close_problem
end

local function load_mode(path)
    local bytes,code=read(path)
    if code==2 then return 'always' end
    local mode=bytes and bytes:match('^overlay=([a-z]+)\r?\n$')
    if mode=='popup' or mode=='always' then return mode end
end

local function load_layout(path)
    local x,y,size=(read(path) or ''):match('^(-?%d+) (-?%d+) (%d+)\r?\n$')
    x,y,size=tonumber(x),tonumber(y),tonumber(size)
    if x and math.abs(x)<=32767 and math.abs(y)<=32767 and size>=7 and size<=14 then return x,y,size end
    return 20,220,9
end

function M.new(env,binding,controls,routing,observe,now,notify,folder)
    local overlay={}
    local text,mode,mode_path,layout_path,size,sub,idle,engaged,th,kiting
    local hidden,pinned,deadline,last_activity,alpha,frame,drag,modifiers,held,next_read,enabled
    local disposers={}
    local windower=env.windower

    local function paths()
        if not folder then
            local appdata=os.getenv('APPDATA')
            if appdata and appdata~='' then folder=appdata..'/VanadielNexus' end
        end
        if not folder then return end
        local base=folder..('/g13-overlay-%.0f-%s'):format(binding.server,binding.character:lower())
        mode_path,layout_path=base..'.cfg',base..'.layout'
    end

    local function save(path,bytes)
        if folder and windower.dir_exists and windower.create_dir and not windower.dir_exists(folder) then
            windower.create_dir(folder)
        end
        local ok,problem=write(path,bytes)
        if not ok then notify('Could not save G13 overlay: '..tostring(problem)) end
        return ok
    end

    local function save_layout()
        local x,y=text:pos()
        save(layout_path,('%d %d %d\n'):format(x,y,size))
    end

    local function set_mode(value)
        mode=value
        hidden,pinned,deadline=false,false,nil
    end

    local function keyboard(dik,pressed,_,blocked)
        -- DirectInput left Alt, right Alt and F12. Observe without owning the chord.
        if dik==56 or dik==184 or dik==29 or dik==157 or dik==42 or dik==54 then
            modifiers[dik]=pressed
            return
        end
        if dik~=88 then return end
        if not pressed then held=false; return end
        if not enabled or held or blocked or not (modifiers[56] or modifiers[184])
            or modifiers[29] or modifiers[157] or modifiers[42] or modifiers[54] then return end
        held=true
        local info=windower.ffxi.get_info()
        if info and info.chat_open then return end
        if mode=='always' then hidden=not hidden
        else pinned=not pinned; deadline=nil end
    end

    local function mouse(kind,x,y,_,blocked)
        if not enabled then return end
        if kind==2 and drag then
            local moved=drag.moved
            drag=nil
            if moved then save_layout() end
            return true
        elseif kind==1 and not blocked and text:hover(x,y) then
            local px,py=text:pos()
            drag={x=x-px,y=y-py}
            return true
        elseif kind==0 and drag then
            text:pos(x-drag.x,y-drag.y)
            drag.moved=true
            return true
        end
    end

    function overlay.tick(identity)
        if not text then return end
        local time=now()
        local poll=time>=next_read
        if poll then
            local saved_mode=load_mode(mode_path)
            if saved_mode and saved_mode~=mode then set_mode(saved_mode) end
            next_read=time+0.5
        end
        local state=controls.overlay_state(poll)
        enabled=state.enabled
        if not enabled then
            if drag and drag.moved then save_layout() end
            drag,deadline,pinned=nil,nil,false
        end
        if last_activity~=state.activity then
            last_activity=state.activity
            if enabled then deadline=time+popup_seconds end
        end
        local opacity=0
        if enabled and not hidden then
            if mode=='always' or pinned or drag then opacity=255
            elseif deadline then opacity=math.floor(255*math.max(0,math.min(1,(deadline-time)/fade_seconds))) end
        end
        if opacity>0 then
            local kite=routing.tier.kiting
            if frame~=state or sub~=identity.sub or idle~=routing.modes.Idle or engaged~=routing.modes.Engaged
                or th~=routing.modes.TH or kiting~=kite then
                text:text(render(binding.job,identity.sub,routing.modes,state,kite))
                frame,sub=state,identity.sub
                idle,engaged,th,kiting=routing.modes.Idle,routing.modes.Engaged,routing.modes.TH,kite
            end
        end
        if opacity~=alpha then
            text:alpha(opacity)
            text:bg_alpha(math.floor(195*opacity/255))
            text:visible(opacity>0)
            alpha=opacity
        end
    end

    function overlay.stop()
        for _,dispose in ipairs(disposers) do pcall(dispose) end
        disposers={}
        if not text then return end
        if drag and drag.moved then save_layout() end
        text:destroy()
        text,drag=nil,nil
    end

    function overlay.start(identity)
        if not env.texts or not env.texts.new then return end
        paths()
        local x,y
        x,y,size=load_layout(layout_path)
        set_mode(load_mode(mode_path) or 'always')
        alpha,frame,modifiers,held,next_read=nil,nil,{},false,now()+0.5
        last_activity=controls.overlay_state().activity
        text=env.texts.new({pos={x=x,y=y},padding=6,bg={alpha=195,red=14,green=22,blue=35},
            text={font='Consolas',size=math.max(9,size),red=223,green=228,blue=235,
                alpha=255,stroke={width=0}},flags={draggable=false}})
        disposers[#disposers+1]=observe('keyboard',keyboard)
        disposers[#disposers+1]=observe('mouse',mouse)
        overlay.tick(identity)
    end

    function overlay.command(verb,arguments,identity)
        if not text then notify('G13 overlay is unavailable in this GearSwap host.'); return end
        local value=tonumber(arguments)
        if verb=='overlay' and (arguments=='always' or arguments=='popup') then
            if save(mode_path,'overlay='..arguments..'\n') then set_mode(arguments) end
        elseif verb=='size' and value and value%1==0 and value>=7 and value<=14 then
            size=value
            text:size(math.max(9,size))
            save_layout()
        else
            notify('Use gs c nova overlay always|popup or gs c nova size 7-14.')
        end
        overlay.tick(identity)
    end

    return overlay
end

return M
