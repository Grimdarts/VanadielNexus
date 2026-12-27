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
    local font=line:match('|g13font,(%a[%w %-]*)|')
    if not font or #font>32 then font='Segoe UI' end
    local marker=line:match('|g13marker,(%a+)|')
    local box_flag=line:match('|g13box,([01])|')
    return {look=look=='flat' and 'flat' or 'keycaps',theme=theme,stripes=stripes=='1',
        scale=math.max(30,math.min(350,tonumber(scale)))/100,
        see=math.max(0,math.min(60,tonumber(see))),font=font,
        recasts=line:find('|g13recasts,1|',1,true)~=nil,
        marker=marker=='left' and 'left' or 'top',
        box=box_flag~='0'}
end

local function recasts_changed(previous,current)
    if previous then
        for slot,seconds in pairs(previous) do
            if not current or current[slot]~=seconds then return true end
        end
    end
    if current then
        for slot in pairs(current) do
            if not previous or not previous[slot] then return true end
        end
    end
    return false
end

function M.new(env,binding,controls,routing,observe,now,notify,folder,owns_toggle,root,view)
    local overlay={}
    local layer,activity_layer,themes
    local x,y,size,mode,mode_path,layout_path,shared_path,settings_path,dock_path
    local hidden,pinned,deadline,last_activity,alpha,frame,drag,modifiers,held,next_read,enabled,box
    local sub,idle,engaged,th,kiting,config,key,layout_key,clean_screen,layout_active
    local character_off,query_deadline,hide_pending
    local recasts,next_recast
    local dock, dock_module, dock_intent, dock_query, rail_wire
    local disposers={}
    local windower=env.windower

    local function publish_rail(rail)
        local wire=rail and ('%s %d %d'):format(rail.edge,rail.offset,rail.span) or 'off'
        if wire~=rail_wire or dock_query then
            windower.send_command('nexus_overlay g13_rail '..wire)
            rail_wire,dock_query=wire,nil
        end
    end

    local function conceal_dock()
        if dock then dock:conceal() end
        if rail_wire or dock_query then publish_rail() end
    end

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
        local dock_ok, module=pcall(env.dofile or dofile,root..'dock.lua')
        if dock_ok then dock_module=module end
        return true
    end

    local function visible_position(px,py)
        if not config or not windower.get_windower_settings then return px,py end
        local s,_,_,w,h=view.metrics(config.look,size,config.scale)
        local screen=windower.get_windower_settings()
        return math.max(0,math.min(px,(screen.ui_x_res or 1920)-w*s)),
            math.max(0,math.min(py,(screen.ui_y_res or 1080)-h*s))
    end

    local function settle_drag(finish)
        if not drag then return end
        if drag.x then
            local px,py=visible_position(drag.x,drag.y)
            px,py=math.floor(px),math.floor(py)
            if x~=px or y~=py then
                x,y=px,py
                drag.moved=true
                frame=nil
            end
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
        if new then new.dock_line=(read(dock_path) or ''):match('^([^\r\n]+)') end
        local new_key=new and table.concat({new.look,new.theme,tostring(new.stripes),new.scale,new.see,new.font,
            tostring(new.recasts),new.marker,tostring(new.box),new.dock_line or ''},'|')
        if new_key~=key then frame,key=nil,new_key end
        config=new
        if not config or not config.recasts then recasts=nil end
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
        if dock then return dock:mouse(kind,mx,my,blocked) end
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
        elseif topic=='g13_dock' then
            if value=='query' then dock_query=true
            elseif value=='open' or value=='close' or value=='toggle' then dock_intent=value end
            return true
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

    local function configure_dock()
        local cfg=dock_module and dock_module.decode(config.dock_line)
        if cfg and cfg.enabled then
            if not dock then
                local dir=root..'../data/'
                dock=dock_module.new({windower=windower,clock=now,label='G13',dir=dir,
                    path=dir..'g13-dock-'..binding.character..'.txt',
                    layer=getmetatable(layer).new(root,layer.libraries.image,env.texts)})
                layer:hide()
                activity_layer:hide()
                frame,box,hidden=nil,nil,false
            elseif dock.config.edge~=cfg.edge then
                dock:conceal()
                frame=nil
            end
            dock.config=cfg
        elseif dock then
            conceal_dock()
            dock.layer:destroy()
            dock,frame=nil,nil
        end
    end

    local function position_dock()
        local scale, _, _, width, height=view.metrics(config.look,size,config.scale)
        dock.scale=math.min(3.5,scale)
        local px,py=dock:geometry(math.floor(width*scale),math.floor(height*scale))
        if box then
            layer:translate(px-box.x,py-box.y)
            activity_layer:translate(px-box.x,py-box.y)
            box.x,box.y=px,py
        end
        dock:draw()
        publish_rail(dock.rail)
        return px,py
    end

    function overlay.tick(identity)
        if not modifiers then return end
        if hide_pending then
            hide_pending=false
            settle_drag(true)
            if alpha and alpha>0 then layer:hide(); activity_layer:hide() end
            frame,alpha,last_activity,deadline=nil,nil,nil,nil
            recasts,next_recast=nil,0
            conceal_dock()
            hidden,pinned,held=false,false,false
        end
        if character_off then
            if dock_query then publish_rail() end
            dock_intent=nil
            return
        end
        local time=now()
        if query_deadline then
            if time<query_deadline then return end
            query_deadline=nil
        end
        local poll=time>=next_read
        if poll then poll_settings(time) end
        if not config then
            enabled,box=false,nil
            conceal_dock()
            if dock then dock.layer:destroy(); dock=nil end
            if layer then
                settle_drag(true)
                layer:destroy()
                activity_layer:destroy()
                layer,activity_layer,frame,alpha=nil,nil,nil,nil
            end
            return
        end
        if not layer and (not poll or not renderer()) then return end
        if poll then configure_dock() end
        local suppress=clean_screen or layout_active
        if dock and not poll and not dock_intent and not dock_query and not dock.drag and not suppress then
            if dock.animation and box then
                dock:step()
                position_dock()
                if dock.animation or not dock.docked then return end
            elseif dock.docked and not dock.animation and not box and dock.hit then return end
        end
        local click=dock and dock.drag and dock.drag.released and not dock.drag.moved
        local compact=dock and dock.docked and not dock.animation and not dock_intent and not click
        local state=controls.overlay_state(poll,compact)
        enabled=state.enabled
        settle_drag(not enabled or clean_screen or layout_active)
        if not enabled then deadline,pinned=nil,false end
        if last_activity~=state.activity then
            if last_activity~=nil and enabled then deadline=time+popup_seconds end
            last_activity=state.activity
        end
        local px,py=x,y
        if dock and enabled and not suppress then
            if poll or dock_intent or dock_query or dock.drag or dock.animation or not dock.hit then
                local _,clicked=dock:input()
                if dock_intent or clicked then dock:toggle(dock_intent) end
                if dock.animation then dock:step() end
                dock.theme,dock.font=themes[config.theme] or themes.nexus,config.font
                dock.see,dock.box=config.see,config.box
                if dock.docked and dock.config.tab=='live' and (not dock.readout_at or time-dock.readout_at>=1) then
                    dock.readout,dock.readout_at=view.dock_readout(state,binding.job),time
                end
                px,py=position_dock()
            elseif box then
                px,py=box.x,box.y
            end
        elseif dock or dock_query then
            conceal_dock()
        elseif box then
            px,py=box.x,box.y
        end
        dock_intent=nil
        local opacity=0
        if enabled and not hidden and not clean_screen and not layout_active then
            if dock then
                if not dock.docked or dock.animation then opacity=255 end
            elseif mode=='always' or pinned or drag then opacity=255
            elseif deadline then opacity=math.floor(8*math.max(0,math.min(1,(deadline-time)/fade_seconds)))*32
            end
        end
        local kite=routing.tier.kiting
        if opacity<=0 then
            if alpha and alpha>0 then layer:hide(); activity_layer:hide() end
            box,recasts,next_recast=nil,nil,0
        else
            local changed
            if config.recasts and not (dock and dock.animation and box)
                and (time>=next_recast or (frame and frame.page~=state.page)) then
                next_recast=time+1
                local current=controls.overlay_recasts(state.labels)
                changed=recasts_changed(recasts,current)
                recasts=current
            end
            local redraw=opacity~=alpha or not frame or sub~=identity.sub or idle~=routing.modes.Idle
                or engaged~=routing.modes.Engaged or th~=routing.modes.TH or kiting~=kite
            if redraw or changed or frame~=state then
                local theme=themes[config.theme] or themes.nexus
                local fade=math.min(opacity,255)/255
                config.mode=dock and 'dock' or mode
                if redraw or changed or not view.same_page(frame,state) then
                    if not dock then px,py=visible_position(x,y) end
                    local width,height=view.draw(layer,config,size,px,py,theme,fade,binding.job,identity.sub,
                        routing.modes,state,kite,recasts,binding.character)
                    box={x=px,y=py,w=width,h=height}
                end
                view.activity(activity_layer,config,size,px,py,theme,fade,state)
                frame,sub=state,identity.sub
                idle,engaged,th,kiting=routing.modes.Idle,routing.modes.Engaged,routing.modes.TH,kite
            end
            if not dock and (poll or redraw) and box and layer.catch_clicks then
                layer:catch_clicks(box.x,box.y,box.w,box.h)
            end
        end
        alpha=opacity
    end

    function overlay.stop()
        for _,dispose in ipairs(disposers) do pcall(dispose) end
        disposers={}
        settle_drag(true)
        conceal_dock()
        if dock then dock.layer:destroy(); dock=nil end
        if layer then layer:destroy(); activity_layer:destroy() end
        layer,activity_layer,drag,box,modifiers=nil,nil,nil,nil,nil
    end

    function overlay.start(identity)
        if folder then
            local base=folder..('/g13-overlay-%.0f-%s'):format(binding.server,binding.character:lower())
            mode_path,layout_path=base..'.cfg',base..'.layout'
        end
        if root then
            settings_path=root..'../data/small-addons.txt'
            dock_path=root..'../data/g13-dock-settings.txt'
            shared_path=root..'../data/g13-position-'..binding.character..'.lua'
        end
        x,y,size=load_layout(layout_path)
        set_mode(load_mode(mode_path) or 'always')
        alpha,frame,modifiers,held,next_read,last_activity=nil,nil,{},false,0,nil
        recasts,next_recast=nil,0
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
        if dock then dock_intent='toggle'
        elseif mode=='always' then hidden=not hidden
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
            if dock then dock:conceal() end
        else
            notify('Use gs c nova overlay always|popup or gs c nova size 7-14.')
        end
        overlay.tick(identity)
    end

    return overlay
end

return M
