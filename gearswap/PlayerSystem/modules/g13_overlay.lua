-- Keep the original per-character mode and drag position. Nexus supplies the look.
local M={}
local popup_seconds,fade_seconds=4,0.35

local function read(path,limit)
    if not path then return nil,2 end
    local file,_,code=io.open(path,'rb')
    if not file then return nil,code end
    local bytes=file:read(limit or 128)
    file:close()
    return bytes
end

local function load_mode(path)
    local bytes=read(path)
    local mode=bytes and bytes:match('^overlay=([a-z]+)\r?\n$')
    if mode=='popup' or mode=='always' then return mode end
end

local function load_layout(path)
    local x,y,size=(read(path) or ''):match('^(-?%d+) (-?%d+) (%d+)\r?\n$')
    x,y,size=tonumber(x),tonumber(y),tonumber(size)
    if x and math.abs(x)<=32767 and math.abs(y)<=32767 and size>=7 and size<=14 then return x,y,size end
    return 20,220,7
end

local function configuration(path)
    local line=read(path,2048) or ''
    local on,look,theme,stripes,scale,see=line:match(
        '|g13,([01]),(%a+),([%w_]+),([01]),(%d+),(%d+)%s*$')
    if on~='1' then return end
    local font=line:match('|g13font,(%a[%w %-]*)|g13,')
    if not font or #font>32 then font='Segoe UI' end
    return {look=look=='flat' and 'flat' or 'keycaps',theme=theme,stripes=stripes=='1',
        scale=math.max(70,math.min(150,tonumber(scale)))/100,
        see=math.max(0,math.min(60,tonumber(see))),font=font}
end

function M.new(env,binding,controls,routing,observe,now,notify,folder,owns_toggle,root,view)
    local overlay={}
    local layer,activity_layer,probe,probe_font,themes
    local x,y,size,mode,mode_path,layout_path,shared_path,settings_path
    local hidden,pinned,deadline,last_activity,alpha,frame,drag,modifiers,held,next_read,enabled,box
    local sub,idle,engaged,th,kiting,config,key,layout_key,clean_screen,layout_active
    local character_off,query_deadline,hide_pending
    local disposers={}
    local windower=env.windower

    local function save(path,bytes)
        if not path then notify('Could not save G13 overlay.'); return end
        local file,problem=io.open(path,'wb')
        if not file then notify('Could not save G13 overlay: '..tostring(problem)); return end
        local written,write_problem=file:write(bytes)
        local closed,close_problem=file:close()
        if not written or not closed then
            notify('Could not save G13 overlay: '..tostring(write_problem or close_problem))
            return
        end
        return true
    end

    local function save_layout()
        save(layout_path,('%d %d %d\n'):format(x,y,size))
    end

    local function set_mode(value)
        mode=value
        hidden,pinned,deadline=false,false,nil
        frame=nil
    end

    local function renderer()
        if layer then return true end
        if not root or not view or not env.texts or not env.texts.new then return end
        local load=env.gearswap and env.gearswap.require or require
        local ok, pieces, palette, images=pcall(function()
            return (env.dofile or dofile)(root..'pieces.lua'),
                load('json').parse(read(root..'themes.json',65536) or ''),load('images')
        end)
        if not ok or type(palette)~='table' or not palette.nexus then return end
        themes=palette
        for _, theme in pairs(themes) do
            for _, field in ipairs{'panel','header','edge','text','muted','outline','track'} do
                theme[field]=pieces.color(theme[field])
            end
        end
        layer=pieces.new(root,images,env.texts)
        activity_layer=pieces.new(root,images,env.texts)
        probe_font=config.font
        probe=env.texts.new('',{text={font=probe_font},bg={visible=false}})
        probe:bold(true)
        return true
    end

    local function measure(text,pixels)
        probe:size(math.floor(pixels+0.5))
        probe:text(text)
        return probe:extents() or 0
    end

    local function settle_drag(finish)
        if not drag then return end
        if drag.x and (x~=drag.x or y~=drag.y) then
            x,y=math.floor(drag.x),math.floor(drag.y)
            drag.moved=true
            frame=nil
        end
        if finish or drag.released then
            if drag.moved then
                save_layout()
                -- Nexus keeps the spot with this job's layout.
                windower.send_command(('vn moved g13 %d %d'):format(x,y))
            end
            drag=nil
        end
    end

    local function poll_settings(time)
        local saved_mode=load_mode(mode_path)
        if saved_mode and saved_mode~=mode then set_mode(saved_mode) end
        local new=configuration(settings_path)
        local new_key=new and table.concat({new.look,new.theme,tostring(new.stripes),new.scale,new.see,new.font},'|')
        if new_key~=key then frame,key=nil,new_key end
        config=new
        if config then
            local line=read(shared_path)
            if line~=layout_key then
                local px,py=(line or ''):match('x%s*=%s*(-?%d+)%s*,%s*y%s*=%s*(-?%d+)')
                if px then x,y=tonumber(px),tonumber(py); frame=nil end
                layout_key=line
            end
        end
        next_read=time+0.5
    end

    local function keyboard(dik,pressed,_,blocked)
        if dik==56 or dik==184 or dik==29 or dik==157 or dik==42 or dik==54 then
            modifiers[dik]=pressed
            return
        end
        if dik~=88 then return end
        if not pressed then held=false; return end
        if character_off or not enabled or owns_toggle() or held or blocked or not (modifiers[56] or modifiers[184])
            or modifiers[29] or modifiers[157] or modifiers[42] or modifiers[54] then return end
        held=true
        local info=windower.ffxi.get_info()
        if info and info.chat_open then return end
        overlay.toggle()
    end

    -- The window thread records drag coordinates only. Windower drawing and writes run in tick.
    local function mouse(kind,mx,my,_,blocked)
        if character_off or not enabled or clean_screen or layout_active then return end
        if kind==2 and drag then
            drag.released=true
            return true
        elseif kind==1 and not blocked and box and mx>=box.x and mx<=box.x+box.w
            and my>=box.y and my<=box.y+box.h then
            drag={dx=mx-box.x,dy=my-box.y}
            return true
        elseif kind==0 and drag and not drag.released then
            drag.x,drag.y=mx-drag.dx,my-drag.dy
            return true
        end
    end

    local function signal(command,topic,value)
        if command~='nexus_overlay' then return end
        if topic=='clean_screen' then clean_screen=value=='on'
        elseif topic=='layout' then layout_active=value=='on'
        elseif topic=='g13_overlay' and (value=='on' or value=='off') then
            query_deadline=nil
            local off=value=='off'
            if character_off~=off then
                character_off=off
                if off then
                    -- Stop accepting input now. Prerender settles and hides the overlay.
                    enabled,box,hide_pending=false,nil,true
                else
                    next_read=0
                end
            end
            return true
        end
    end

    function overlay.tick(identity)
        if not modifiers then return end
        if hide_pending then
            hide_pending=false
            settle_drag(true)
            if alpha and alpha>0 then layer:hide(); activity_layer:hide() end
            frame,alpha,last_activity,deadline=nil,nil,nil,nil
            hidden,pinned,held=false,false,false
        end
        if character_off then return end
        local time=now()
        if query_deadline then
            if time<query_deadline then return end
            query_deadline=nil
        end
        local poll=time>=next_read
        if poll then poll_settings(time) end
        if not config then
            enabled,box=false,nil
            if layer then
                settle_drag(true)
                layer:destroy()
                activity_layer:destroy()
                probe:destroy()
                layer,activity_layer,probe,frame,alpha=nil,nil,nil,nil,nil
            end
            return
        end
        if not layer and (not poll or not renderer()) then return end
        local state=controls.overlay_state(poll)
        enabled=state.enabled
        settle_drag(not enabled or clean_screen or layout_active)
        if not enabled then deadline,pinned=nil,false end
        if last_activity~=state.activity then
            if last_activity~=nil and enabled then deadline=time+popup_seconds end
            last_activity=state.activity
        end
        local opacity=0
        if enabled and not hidden and not clean_screen and not layout_active then
            if mode=='always' or pinned or drag then opacity=255
            elseif deadline then opacity=math.floor(8*math.max(0,math.min(1,(deadline-time)/fade_seconds)))*32
            end
        end
        local kite=routing.tier.kiting
        if opacity<=0 then
            if alpha and alpha>0 then layer:hide(); activity_layer:hide() end
            box=nil
        else
            local redraw=opacity~=alpha or not frame or sub~=identity.sub or idle~=routing.modes.Idle
                or engaged~=routing.modes.Engaged or th~=routing.modes.TH or kiting~=kite
            if redraw or frame~=state then
                local theme=themes[config.theme] or themes.nexus
                local fade=math.min(opacity,255)/255
                config.mode=mode
                if redraw or not view.same_page(frame,state) then
                    if probe_font~=config.font then
                        probe:font(config.font)
                        probe_font=config.font
                    end
                    local width,height=view.draw(layer,config,size,x,y,theme,fade,binding.job,identity.sub,
                        routing.modes,state,kite,measure)
                    box={x=x,y=y,w=width,h=height}
                end
                view.activity(activity_layer,config,size,x,y,theme,fade,state)
                frame,sub=state,identity.sub
                idle,engaged,th,kiting=routing.modes.Idle,routing.modes.Engaged,routing.modes.TH,kite
            end
            if (poll or redraw) and box and layer.catch_clicks then layer:catch_clicks(box.x,box.y,box.w,box.h) end
        end
        alpha=opacity
    end

    function overlay.stop()
        for _,dispose in ipairs(disposers) do pcall(dispose) end
        disposers={}
        settle_drag(true)
        if layer then layer:destroy(); activity_layer:destroy(); probe:destroy() end
        layer,activity_layer,probe,drag,box,modifiers=nil,nil,nil,nil,nil,nil
    end

    function overlay.start(identity)
        if folder then
            local base=folder..('/g13-overlay-%.0f-%s'):format(binding.server,binding.character:lower())
            mode_path,layout_path=base..'.cfg',base..'.layout'
        end
        if root then
            settings_path=root..'../data/small-addons.txt'
            shared_path=root..'../data/g13-position-'..binding.character..'.lua'
        end
        x,y,size=load_layout(layout_path)
        set_mode(load_mode(mode_path) or 'always')
        alpha,frame,modifiers,held,next_read,last_activity=nil,nil,{},false,0,nil
        disposers[#disposers+1]=observe('keyboard',keyboard)
        disposers[#disposers+1]=observe('mouse',mouse)
        character_off,query_deadline,hide_pending=false,nil,false
        disposers[#disposers+1]=observe('unhandled command',signal)
        if root and windower.file_exists and windower.file_exists(root..'../VanadielNexus.lua') then
            -- Let the local reply arrive before drawing. An older or unloaded bridge
            -- has no override to apply, so the saved mode takes over after the wait.
            query_deadline=now()+2
            windower.send_command('nexus_overlay g13_overlay query')
        end
        overlay.tick(identity)
    end

    function overlay.toggle(identity)
        if character_off or not enabled then return end
        if mode=='always' then hidden=not hidden
        else pinned=not pinned; deadline=nil end
        if identity then overlay.tick(identity) end
    end

    function overlay.command(verb,arguments,identity)
        local value=tonumber(arguments)
        if verb=='overlay' and (arguments=='always' or arguments=='popup') then
            if save(mode_path,'overlay='..arguments..'\n') then set_mode(arguments) end
        elseif verb=='size' and value and value%1==0 and value>=7 and value<=14 then
            size=value
            save_layout()
            frame=nil
        else
            notify('Use gs c nova overlay always|popup or gs c nova size 7-14.')
        end
        overlay.tick(identity)
    end

    return overlay
end

return M
