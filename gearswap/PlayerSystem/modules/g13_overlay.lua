-- Display-only G13 overlay. Controls supplies the resolved keys and press results.
local M={}
local row_sizes={7,7,5,3}
local gold,teal,dim='208,180,119','106,180,191','104,117,135'
local cell_width=10
local panel_width=row_sizes[1]*(cell_width+1)-1
local popup_seconds,fade_seconds=4,0.35

local short_names={['Elemental Siphon']='Siphon',['Holy Water']='Holy Wtr'}

local function clean(text)
    -- Windower interprets backslash sequences in text primitives.
    return (text:gsub('[%c]', ' '):gsub('\\','/'))
end

local function length(text)
    local _,continuations=text:gsub('[\128-\191]','')
    return #text-continuations
end

local function fit(text,width)
    text=text:gsub('^%s+',''):gsub('%s+$','')
    if length(text)<=width then return text end
    local pos=1
    for _=1,width-1 do
        pos=pos+1
        while text:sub(pos,pos):match('[\128-\191]') do pos=pos+1 end
    end
    return text:sub(1,pos-1):gsub('%s+$','')..'.'
end

local function tint(color,text)
    return '\\cs('..color..')'..text..'\\cr'
end

local function pad(text,width)
    return text..string.rep(' ',width-length(text))
end

local function render(job,sub,modes,controls,kiting)
    local mode_text='Idle:'..modes.Idle..'  Engaged:'..modes.Engaged
    if kiting then mode_text=mode_text..'  Kite' end
    if modes.TH and modes.TH~='None' and modes.TH~='Off' then mode_text=mode_text..'  TH:'..modes.TH end
    local job_text='  '..job..'/'..(sub or '--')..'  '
    local page_text=controls.page..(controls.page_name and (' '..controls.page_name) or '')
    local prefix=tint(gold,'NEXUS')..job_text..tint(teal,page_text)..'  '
    local lines={prefix..fit(mode_text,panel_width-#job_text-length(page_text)-6)}
    local key=0
    for _,count in ipairs(row_sizes) do
        local cells={}
        for column=1,count do
            key=key+1
            local slot=controls.labels[key]
            local label=slot and clean(slot.label) or ''
            label=short_names[label] or label
            local number='G'..key
            local text=number
            if label~='' then text=text..' '..fit(label,cell_width-#number-1) end
            cells[column]=tint(slot and slot.available and teal or dim,pad(text,cell_width))
        end
        local indent=(row_sizes[1]-count)/2*(cell_width+1)
        lines[#lines+1]=string.rep(' ',indent)..table.concat(cells,' ')
    end
    lines[#lines+1]=fit('Last: '..clean(controls.last or '--'),panel_width)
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
    return 20,220,7
end

function M.new(env,binding,controls,routing,observe,now,notify,folder,owns_toggle)
    local overlay={}
    local text,mode,mode_path,layout_path,size,sub,idle,engaged,th,kiting
    local hidden,pinned,deadline,last_activity,alpha,frame,drag,modifiers,held,next_read,enabled,box
    local disposers={}
    local windower=env.windower

    local function paths()
        if not folder then return end
        local base=folder..('/g13-overlay-%.0f-%s'):format(binding.server,binding.character:lower())
        mode_path,layout_path=base..'.cfg',base..'.layout'
    end

    -- No windower.create_dir here: creating %APPDATA%/VanadielNexus from the game froze pol.exe when the
    -- overlay was dropped (F4, 2026-12-06). The folder is the profile's .live folder, which already exists.
    local function save(path,bytes)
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
        if owns_toggle() or not enabled or held or blocked or not (modifiers[56] or modifiers[184])
            or modifiers[29] or modifiers[157] or modifiers[42] or modifiers[54] then return end
        held=true
        local info=windower.ffxi.get_info()
        if info and info.chat_open then return end
        overlay.toggle()
    end

    -- Mouse events run on the game's window thread. Calling Windower text or file functions there froze
    -- pol.exe ("stopped interacting with Windows") while the overlay was dragged, so this handler only
    -- records numbers; settle_drag applies them on the next frame.
    local function mouse(kind,x,y,_,blocked)
        if not enabled then return end
        if kind==2 and drag then
            drag.released=true
            return true
        elseif kind==1 and not blocked and box and x>=box.x and x<=box.x+box.w and y>=box.y and y<=box.y+box.h then
            drag={dx=x-box.x,dy=y-box.y}
            return true
        elseif kind==0 and drag and not drag.released then
            drag.x,drag.y=x-drag.dx,y-drag.dy
            return true
        end
    end

    local function settle_drag(finish)
        if not drag then return end
        if drag.x then
            local px,py=text:pos()
            if drag.x~=px or drag.y~=py then
                text:pos(drag.x,drag.y)
                drag.moved=true
            end
        end
        if finish or drag.released then
            if drag.moved then save_layout() end
            drag=nil
        end
    end

    local function measure()
        if not text or alpha==0 or alpha==nil then box=nil; return end
        local x,y=text:pos()
        local w,h=200,100
        if text.extents then
            local ew,eh=text:extents()
            if ew and eh and ew>0 and eh>0 then w,h=ew,eh end
        end
        box={x=x,y=y,w=w,h=h}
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
        settle_drag(not enabled)
        if not enabled then deadline,pinned=nil,false end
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
        measure()
    end

    function overlay.stop()
        for _,dispose in ipairs(disposers) do pcall(dispose) end
        disposers={}
        if not text then return end
        settle_drag(true)
        text:destroy()
        text,drag,box=nil,nil,nil
    end

    function overlay.start(identity)
        if not env.texts or not env.texts.new then return end
        paths()
        local x,y
        x,y,size=load_layout(layout_path)
        set_mode(load_mode(mode_path) or 'always')
        alpha,frame,modifiers,held,next_read=nil,nil,{},false,now()+0.5
        last_activity=controls.overlay_state().activity
        text=env.texts.new({pos={x=x,y=y},padding=4,bg={alpha=195,red=14,green=22,blue=35},
            text={font='Consolas',size=size,red=223,green=228,blue=235,
                alpha=255,stroke={width=0}},flags={draggable=false}})
        disposers[#disposers+1]=observe('keyboard',keyboard)
        disposers[#disposers+1]=observe('mouse',mouse)
        overlay.tick(identity)
    end

    function overlay.toggle(identity)
        if not enabled then return end
        if mode=='always' then hidden=not hidden
        else pinned=not pinned; deadline=nil end
        if identity then overlay.tick(identity) end
    end

    function overlay.command(verb,arguments,identity)
        if not text then notify('G13 overlay is unavailable in this GearSwap host.'); return end
        local value=tonumber(arguments)
        if verb=='overlay' and (arguments=='always' or arguments=='popup') then
            if save(mode_path,'overlay='..arguments..'\n') then set_mode(arguments) end
        elseif verb=='size' and value and value%1==0 and value>=7 and value<=14 then
            size=value
            text:size(size)
            save_layout()
            box=nil
        else
            notify('Use gs c nova overlay always|popup or gs c nova size 7-14.')
        end
        overlay.tick(identity)
    end

    return overlay
end

return M
