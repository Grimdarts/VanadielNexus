-- Opt-in Contract §11 Controls & G13 module: player-owned mappings, a single resolved table,
-- local & recipient-checked live eligibility, typed allowlisted actions, and Windower Send dispatch.
local M={}

local pages={'M1','M2','M3'}
local action_arity={
    ma={1,2},ja={1,2},ws={1,2},item={1,2},pet={1,2},follow={1,1},
}
local action_targets={
    ['<me>']=true,['<t>']=true,['<bt>']=true,['<st>']=true,
    ['<stpc>']=true,['<stnpc>']=true,['<stpt>']=true,['<stal>']=true,
}

local function character_name(name)
    return type(name)=='string' and #name>=3 and #name<=15 and name:match('^[A-Za-z]+$')~=nil
end

local function lookup_resource(tbl,name)
    if type(tbl)~='table' or type(name)~='string' then return nil end
    local lower=name:lower()
    for id,row in pairs(tbl) do
        if type(row)=='table' then
            local en=row.en or row.english or row.name
            if type(en)=='string' and en:lower()==lower then return row.id or id,row end
        end
    end
end

local function has_id(tbl,id)
    if type(tbl)~='table' or id==nil then return false end
    if tbl[id]==true then return true end
    for _,value in pairs(tbl) do
        if value==id then return true end
    end
    return false
end

local function has_inventory_item(inv,item_ids)
    if type(inv)~='table' then return false end
    local function scan_bag(bag)
        if type(bag)~='table' then return false end
        for _,entry in pairs(bag) do
            if type(entry)=='table' and item_ids[entry.id] and (entry.count or 1)>0 then
                return true
            end
        end
        return false
    end
    if inv.inventory or inv.temporary or inv.satchel or inv.sack or inv.case then
        return scan_bag(inv.inventory) or scan_bag(inv.temporary)
            or scan_bag(inv.satchel) or scan_bag(inv.sack) or scan_bag(inv.case)
    end
    return scan_bag(inv)
end

local function check_levels(row,player)
    if type(row.levels)~='table' then return true end
    local main_id,main_lvl=player.main_job_id,player.main_job_level or 99
    local sub_id,sub_lvl=player.sub_job_id,player.sub_job_level or 49
    local main_req=main_id and row.levels[main_id]
    if main_req and (main_req>99 and main_lvl>=99 or main_lvl>=main_req) then return true end
    local sub_req=sub_id and row.levels[sub_id]
    if sub_req and sub_req<=99 and sub_lvl>=sub_req then return true end
    return false
end

local function default_target(command,row)
    if command=='item' then return '<me>' end
    if row and type(row.targets)=='table' and row.targets.Self
        and not (row.targets.Party or row.targets.Enemy or row.targets.Ally or row.targets.NPC) then
        return '<me>'
    end
    if command=='ja' then return '<me>' end
    return '<t>'
end

local function default_label(action)
    local cmd=action.command
    local args=action.args or {}
    if #args>0 and not cmd:find('.',1,true) and cmd~='follow' then return args[1] end
    if cmd=='follow' then return 'Follow '..tostring(args[1] or '') end
    if #args>0 then return cmd..' '..table.concat(args,' ') end
    return cmd
end

local function quote_act_tokens(command,args)
    local parts={command}
    for _,arg in ipairs(args or {}) do
        parts[#parts+1]='"'..arg..'"'
    end
    return 'gs c ps act '..table.concat(parts,' ')
end

local function parse_act_args(text)
    if type(text)~='string' or text=='' then return nil,'missing action command' end
    if text:find('[;%c]') then return nil,'unsafe action argument' end
    local tokens={}
    local i,len=1,#text
    while i<=len do
        while i<=len and text:sub(i,i):match('%s') do i=i+1 end
        if i>len then break end
        if text:sub(i,i)=='"' then
            local close=text:find('"',i+1,true)
            if not close then return nil,'unterminated quoted argument' end
            if close<len and text:sub(close+1,close+1)~=' ' then return nil,'unsafe action argument' end
            tokens[#tokens+1]=text:sub(i+1,close-1)
            i=close+1
        else
            local s,e=text:find('%S+',i)
            local chunk=text:sub(s,e)
            if chunk:find('"',1,true) then return nil,'unsafe action argument' end
            tokens[#tokens+1]=chunk
            i=e+1
        end
    end
    if #tokens==0 then return nil,'missing action command' end
    local command=table.remove(tokens,1)
    local arity=action_arity[command]
    if not arity then return nil,'unsupported action '..tostring(command) end
    if #tokens<arity[1] or #tokens>arity[2] then return nil,'wrong number of action arguments' end
    for _,arg in ipairs(tokens) do
        if arg:find('[;"%c]') then return nil,'unsafe action argument' end
    end
    if command=='follow' and not character_name(tokens[1]) then return nil,'invalid follow character' end
    if command~='follow' and #tokens==2 and not action_targets[tokens[2]] and not character_name(tokens[2]) then
        return nil,'invalid action target'
    end
    return {command=command,args=tokens}
end

function M.new(env,routing,services,notify,addon_operation,inform,tier2,execute_ready)
    inform=inform or function(message) notify(message,207) end
    local state={
        page='M1',
        user_enabled=nil,
        active=false,
        table_data=nil,
        candidate=nil,
        identity=nil,
        pet_name=nil,
        activity=0,
    }
    local windower=env.windower
    local overlay_snapshot

    local function named_pet(pet)
        if pet and pet.isvalid~=false and type(pet.name)=='string' and pet.name~='' then return pet.name end
    end

    local function active_pet_name()
        local ffxi=windower and windower.ffxi
        -- GearSwap's globals reflect its last event. The live target also works between events.
        if ffxi and ffxi.get_mob_by_target then return named_pet(ffxi.get_mob_by_target('pet')) end
        return named_pet(env.pet)
    end

    local function overlay_label(action)
        local command,args=action.command,action.args
        local label
        if command=='addon' then
            local _,name=addon_operation(args)
            label=action.label or (name or 'Addon')..(args[2] and (': '..args[2]) or '')
        elseif action_arity[command] then
            label=default_label(action)
        else
            label=action.label or default_label(action)
        end
        return label..(action.target_character and (' -> '..action.target_character) or '')
    end

    local function slot_label(slot)
        if not slot.resolved_label then return overlay_label(slot.action) end
        local target=slot.action.target_character
        return slot.resolved_label..(target and (' -> '..target) or '')
    end

    local function activity()
        state.activity=state.activity+1
        overlay_snapshot=nil
    end

    local function addon_available(name)
        if windower and type(windower.addon_loaded)=='function' then
            return windower.addon_loaded(name)==true
        end
        if windower and type(windower.get_addons)=='function' then
            local addons=windower.get_addons()
            if type(addons)=='table' then return addons[name]==true end
        end
        -- Some Windower hosts cannot report addon state. Let Windower handle the command.
        return true
    end

    local function send_available()
        if services and services.send_loaded~=nil then
            if type(services.send_loaded)=='function' then return services.send_loaded()==true end
            return services.send_loaded==true
        end
        return addon_available('send')
    end

    local function resolve_addon(action)
        if action.target_character~=nil then return nil,'Addon actions are local only.' end
        local literal,label,name=addon_operation(action.args)
        if not literal then return nil,'Unknown or malformed addon operation.' end
        if not addon_available(name) then return nil,name..' addon is not loaded.',label end
        return literal,nil,label
    end

    local function addon_label(action)
        local literal,_,label=resolve_addon(action)
        local base=action.label or label or 'Addon'
        return literal and base or (base..' (unavailable)')
    end

    local function check_eligibility(candidate,action)
        local command=action.command
        local args=action.args or {}
        if command:find('.',1,true) then
            local player=(windower and windower.ffxi and windower.ffxi.get_player and windower.ffxi.get_player())
                or env.player or {}
            return routing.supports_command(candidate,command,args,player.main_job,player.sub_job)
        end
        if command=='follow' then
            if not character_name(args[1]) then return false,'Invalid follow target.' end
            return true
        end
        local ffxi=windower and windower.ffxi or {}
        local player=(ffxi.get_player and ffxi.get_player()) or env.player or {}
        local res=env.gearswap and env.gearswap.res or {}
        local target_name=args[1]

        if command=='ma' then
            local id,row
            if type(res.spells)=='table' and next(res.spells)~=nil then
                id,row=lookup_resource(res.spells,target_name)
                if not row then return false,target_name..' is not a known spell.' end
                if not check_levels(row,player) then
                    return false,target_name..' is unavailable for '..tostring(player.main_job or '')
                        ..(player.sub_job and ('/'..player.sub_job) or '')..'.'
                end
            end
            if type(ffxi.get_spells)=='function' then
                local learned=ffxi.get_spells()
                if type(learned)=='table' and id~=nil and not learned[id] then
                    return false,target_name..' is not learned.'
                end
            end
            return true,row
        elseif command=='ja' or command=='pet' then
            local id,row
            if type(res.job_abilities)=='table' and next(res.job_abilities)~=nil then
                id,row=lookup_resource(res.job_abilities,target_name)
                if not row then return false,target_name..' is not a known ability.' end
                if not check_levels(row,player) then
                    return false,target_name..' is unavailable for current jobs/level.'
                end
            end
            if type(ffxi.get_abilities)=='function' then
                local abilities=ffxi.get_abilities()
                if type(abilities)=='table' and type(abilities.job_abilities)=='table'
                    and id~=nil and not has_id(abilities.job_abilities,id) then
                    return false,target_name..' is not available.'
                end
            end
            return true,row
        elseif command=='ws' then
            local id,row
            if type(res.weapon_skills)=='table' and next(res.weapon_skills)~=nil then
                id,row=lookup_resource(res.weapon_skills,target_name)
                if not row then return false,target_name..' is not a known weapon skill.' end
            end
            if type(ffxi.get_abilities)=='function' then
                local abilities=ffxi.get_abilities()
                if type(abilities)=='table' and type(abilities.weapon_skills)=='table'
                    and id~=nil and not has_id(abilities.weapon_skills,id) then
                    return false,target_name..' is not unlocked.'
                end
            end
            return true,row
        elseif command=='item' then
            local matching_ids={}
            local found=false
            if type(res.items)=='table' and next(res.items)~=nil then
                local lower=target_name:lower()
                for id,row in pairs(res.items) do
                    if type(row)=='table' then
                        local en=row.en or row.english or row.name
                        if type(en)=='string' and en:lower()==lower then
                            matching_ids[row.id or id]=true
                            found=true
                        end
                    end
                end
                if not found then return false,target_name..' is not a known item.' end
            end
            if type(ffxi.get_items)=='function' and found then
                local inv=ffxi.get_items()
                if not has_inventory_item(inv,matching_ids) then
                    return false,target_name..' is out of stock.'
                end
            end
            return true
        end
        return false,'Unsupported action '..tostring(command)..'.'
    end

    local function format_ps_command(action)
        local cmd=action.command
        local args=action.args or {}
        if cmd=='ps.mode' then
            if #args==1 then
                if args[1]:lower()=='defense' then return 'gs c ps lock defense' end
                if args[1]:lower()=='weapon' then return 'gs c ps cycle weaponstyle' end
                return 'gs c ps cycle '..args[1]
            end
            return 'gs c ps mode '..args[1]..' '..args[2]
        elseif cmd=='ps.cycle' or cmd=='ps.toggle' or cmd=='ps.lock' or cmd=='ps.weapon' or cmd=='ps.scholar'
            or cmd=='ps.enchant' or cmd=='ps.step' or cmd=='ps.rune' or cmd=='ps.qd'
            or cmd=='ps.ready' or cmd=='ps.pact' or cmd=='ps.ninjutsu' or cmd=='ps.ring' or cmd=='ps.unpack' then
            return 'gs c ps '..cmd:sub(4)..' '..tostring(args[1] or '')
        elseif cmd=='ps.overlay' or cmd=='ps.help' or cmd=='ps.status' or cmd=='ps.siphon' or cmd=='ps.maneuver' then
            return 'gs c ps '..cmd:sub(4)
        elseif cmd=='run.rune.use' or cmd=='run.rune.select' then
            return 'gs c ps rune '..cmd:sub(10)..' '..tostring(args[1] or '')
        elseif cmd=='run.rune.apply' then
            return 'gs c ps rune apply'
        elseif cmd=='run.rune.cycle' then
            return 'gs c ps rune cycle'
        end
    end

    local function format_input_command(action,row)
        local cmd=action.command
        local args=action.args or {}
        if cmd=='follow' then return 'input /follow '..args[1] end
        local target=args[2] or default_target(cmd,row)
        return 'input /'..cmd..' "'..args[1]..'" '..target
    end

    local function lookup_entry(controls_doc,job_block,sub_job,pet_scope,page,key)
        if not controls_doc then return nil end
        local pet_page=pet_scope and pet_scope.pages[page]
        local pet_key=pet_page and pet_page.keys[key]
        if pet_key then return pet_key end
        local sub_pages=job_block and job_block.subjobs and sub_job
            and job_block.subjobs[sub_job] and job_block.subjobs[sub_job].pages
        local sub_key=sub_pages and sub_pages[page] and sub_pages[page].keys and sub_pages[page].keys[key]
        if sub_key then return sub_key end
        local all_pages=job_block and job_block.all and job_block.all.pages
        local all_key=all_pages and all_pages[page] and all_pages[page].keys and all_pages[page].keys[key]
        if all_key then return all_key end
        local shared_pages=controls_doc.shared and controls_doc.shared.pages
        return shared_pages and shared_pages[page] and shared_pages[page].keys and shared_pages[page].keys[key]
    end

    local function rebuild_table(candidate,identity,observed,pet_name,menu)
        state.candidate=candidate
        state.identity=identity
        local player=(windower and windower.ffxi and windower.ffxi.get_player and windower.ffxi.get_player())
            or env.player or {}
        local main_job=(identity and identity.main) or player.main_job
        local sub_job=(identity and identity.sub) or player.sub_job
        local doc=candidate and candidate.controls
        local job_block=doc and doc.jobs and doc.jobs[main_job]
        local pets=job_block and job_block.pets
        local has_pets=pets and next(pets)~=nil
        local has_ready=false
        local pet_scope
        if has_pets then
            if not observed then pet_name=active_pet_name(); observed=true end
            if pet_name then
                local lower_name=pet_name:lower()
                for name,scope in pairs(pets) do
                    if name:lower()==lower_name then pet_scope=scope; break end
                end
            end
        end
        local resolved={M1={},M2={},M3={}}
        for _,page in ipairs(pages) do
            for key=1,22 do
                local entry=lookup_entry(doc,job_block,sub_job,pet_scope,page,key)
                if entry and entry.action and not entry.action.remove then
                    local action=entry.action
                    local base=action.label or (action.command~='addon' and default_label(action))
                    local target=action.target_character
                    if action.command=='addon' then
                        resolved[page][key]={action=action}
                    elseif target and target~='@all' then
                        resolved[page][key]={
                            action=action,available=true,label=base..' → '..target,
                        }
                    else
                        local ok,detail=check_eligibility(candidate,action)
                        local live_label,live_row
                        local local_ready=action.command=='ps.ready'
                        if ok and local_ready then
                            has_ready=true
                            if not observed then pet_name=active_pet_name(); observed=true end
                            if pet_name then
                                menu=menu or tier2.ready_menu()
                                live_row=tier2.resolve_ready(action.args[1],menu)
                                live_label=live_row and live_row.en
                            end
                            if not live_row then
                                ok=false
                                detail=pet_name and ('No matching Ready move for '..pet_name..'.') or 'An active pet is required.'
                            end
                        end
                        if target=='@all' then
                            resolved[page][key]={
                                action=action,available=true,local_available=ok,
                                local_reason=(not ok) and detail or nil,
                                label=(live_label or base)..' → @all',resolved_label=live_label,local_ready=local_ready,
                                row=live_row or (ok and type(detail)=='table' and detail or nil),
                            }
                        else
                            local display=live_label or base
                            resolved[page][key]={
                                action=action,available=ok,reason=(not ok) and detail or nil,
                                label=ok and display or (display..' (unavailable)'),
                                resolved_label=live_label,local_ready=local_ready,
                                row=live_row or (ok and type(detail)=='table' and detail or nil),
                            }
                        end
                    end
                end
            end
        end
        state.table_data=resolved
        state.watch_pet,state.watch_menu=has_pets or has_ready,has_ready
        state.pet_name=pet_name
        state.menu=nil
        if menu then
            state.menu={}
            for index,id in ipairs(menu) do state.menu[index]=id end
        end
        overlay_snapshot=nil
    end

    local function refresh_pet(keep_menu)
        if not state.active or not state.watch_pet then return end
        local pet_name=active_pet_name()
        if pet_name~=state.pet_name then
            rebuild_table(state.candidate,state.identity,true,pet_name)
            return
        end
        if keep_menu or not (pet_name and state.watch_menu) then return end
        local menu=tier2.ready_menu()
        local changed=not state.menu or #state.menu~=#menu
        if not changed then
            for index,id in ipairs(menu) do
                if state.menu[index]~=id then changed=true; break end
            end
        end
        if changed then rebuild_table(state.candidate,state.identity,true,pet_name,menu) end
    end

    local function should_enable(candidate)
        if state.user_enabled~=nil then return state.user_enabled end
        local setting=candidate and candidate.settings and candidate.settings.controls
        return setting==true or (type(setting)=='table' and setting.enabled==true)
    end

    local function page_name(scope,page)
        local entry=scope and scope.page_names and scope.page_names[page]
        return entry and entry.name
    end

    local function active_page_name()
        local doc=state.candidate and state.candidate.controls
        if not doc then return nil end
        local job=state.identity and doc.jobs[state.identity.main]
        return page_name(job and job.all,state.page) or page_name(doc.shared,state.page)
    end

    local controller={}

    function controller.stop()
        state.active=false
        state.table_data=nil
        state.page='M1'
        state.user_enabled=nil
        state.candidate=nil
        state.identity=nil
        state.activity,state.last=0,nil
        overlay_snapshot=nil
    end

    function controller.sync(session,identity)
        local candidate=session and session.candidate
        overlay_snapshot=nil
        state.active=should_enable(candidate)
        if state.active then
            rebuild_table(candidate,identity)
        else
            state.table_data=nil
            state.candidate=candidate
            state.identity=identity
        end
    end

    function controller.ready(session,identity)
        state.page='M1'
        state.user_enabled=nil
        controller.sync(session,identity)
    end

    function controller.refresh(session,identity)
        controller.sync(session,identity)
    end

    function controller.pet_change(session,identity,pet,gain)
        if not state.active or not state.watch_pet then return false end
        local name
        if gain~=false then name=named_pet(pet) or active_pet_name() end
        rebuild_table(session.candidate,identity,true,name)
        return true
    end

    function controller.set_page(arguments)
        local target=(arguments or ''):match('^(%S+)$')
        target=target and target:upper()
        if target~='M1' and target~='M2' and target~='M3' then
            notify('Unknown controls page "'..tostring(arguments)..'". Choose M1, M2, or M3.')
            return false
        end
        if target~=state.page then
            state.page=target
            activity()
            local name=active_page_name()
            inform('Controls page \30\2'..target..(name and (' '..name) or '')..'\30\1.')
        end
        return true
    end

    function controller.toggle(session,identity,mode)
        if mode=='on' then state.user_enabled=true
        elseif mode=='off' then state.user_enabled=false
        else state.user_enabled=not state.active end
        controller.sync(session,identity)
        inform('Controls '..(state.active and ('\30\2on\30\1 (\30\2'..state.page..'\30\1).') or '\30\2off\30\1.'))
        return state.active
    end

    local function execute_local(action,row)
        local ps=format_ps_command(action)
        if ps then
            local body=ps:match('^gs c%s+(.+)$')
            if body and env.self_command then env.self_command(body) end
            return true
        end
        windower.send_command(format_input_command(action,row))
        return true
    end

    local function dispatch(session,slot)
        local action=slot.action
        if action.command=='addon' then
            -- Handle this before the Send path, even for an unvalidated entry.
            local literal,reason=resolve_addon(action)
            if not literal then return false,reason end
            windower.send_command(literal)
            return true
        end
        local target=action.target_character
        local function run_local()
            local ok,detail=check_eligibility(session.candidate,action)
            if not ok then return false,tostring(detail) end
            if slot.local_ready then
                if not slot.row then return false,slot.reason or slot.local_reason end
                -- Keep the displayed selection if the menu has reordered since the last poll.
                local row=tier2.resolve_ready(slot.row.en,tier2.ready_menu())
                if not row then return false,slot.row.en..' is no longer in the Ready menu.' end
                return execute_ready(session,row)
            end
            return execute_local(action,type(detail)=='table' and detail or slot.row)
        end
        if not target then return run_local() end

        local remote_target=target=='@all' and '@others' or target
        if not send_available() then
            return false,'Send addon is not loaded; cannot dispatch to '..remote_target..'.'
        end
        local local_problem
        if target=='@all' then
            local ok,detail=run_local()
            if not ok then
                local_problem='local action unavailable'
                notify(tostring(detail))
            end
        end
        local remote_cmd=format_ps_command(action) or quote_act_tokens(action.command,action.args)
        windower.send_command('send '..remote_target..' '..remote_cmd)
        return true,local_problem
    end

    function controller.supports_hotkey(candidate,action)
        if action.command=='addon' then
            if action.target_character~=nil then return false,'Addon actions are local only.' end
            -- Check load state at keypress so loading an addon later needs no rebind.
            if not addon_operation(action.args) then return false,'Unknown or malformed addon operation.' end
            return true
        end
        if not action.command:find('.',1,true) then return true end
        local player=windower.ffxi.get_player() or {}
        local ok,reason=routing.supports_command(candidate,action.command,action.args,player.main_job,player.sub_job)
        return ok,reason or 'Unavailable for this job.'
    end

    function controller.dispatch_hotkey(session,action)
        return dispatch(session,{action=action})
    end

    function controller.press(session,identity,arguments)
        local page,key_str=(arguments or ''):match('^(%S+)%s+(%d+)$')
        page=page and page:upper()
        local key=key_str and tonumber(key_str)
        local valid=(page=='M1' or page=='M2' or page=='M3') and key and key>=1 and key<=22
        local function record(label,detail)
            if not valid then return end
            local prefix=(page~=state.page and (page..' ') or '')..'G'..key..' '
            state.last=prefix..label..(detail and (' ('..detail..')') or '')
            activity()
        end
        if not state.active then
            record('Controls off')
            notify('Controls are disabled.')
            return false
        end
        if not valid then
            notify('Usage: gs c ps key <M1|M2|M3> <1-22>.')
            return false
        end
        if not state.table_data then rebuild_table(session.candidate,identity) end
        refresh_pet(true)
        local slot=state.table_data[page][key]
        if slot and slot.local_ready and not slot.row then
            -- The menu can populate after the pet-change event, including with the overlay hidden.
            refresh_pet()
            slot=state.table_data[page][key]
        end
        if not slot then
            record('Unassigned')
            notify('No action assigned to '..page..' G'..key..'.')
            return false
        end
        local ok,detail=dispatch(session,slot)
        record(slot_label(slot),detail)
        if not ok then notify(detail) end
        return ok
    end

    function controller.receive_act(session,identity,arguments)
        local action,problem=parse_act_args(arguments)
        if not action then
            notify('Rejected action command: '..tostring(problem)..'.')
            return false
        end
        local ok,detail=check_eligibility(session and session.candidate,action)
        if not ok then
            notify(tostring(detail))
            return false
        end
        return execute_local(action,type(detail)=='table' and detail or nil)
    end

    function controller.live_state()
        if not state.active then return nil end
        local labels={}
        local page_entries=state.table_data and state.table_data[state.page] or {}
        for key,slot in pairs(page_entries) do
            labels[tostring(key)]=slot.action.command=='addon' and addon_label(slot.action) or slot.label
        end
        return {page=state.page,page_name=active_page_name(),labels=labels}
    end

    local function overlay_category(slot)
        local command=slot.action.command
        if command=='ws' then return 'ws' end
        if command=='ma' then return 'spell' end
        if command=='ja' then return 'ja' end
        if command=='pet' or command=='ps.ready' or command=='ps.pact' then return 'pet' end
        if command=='item' then return 'item' end
        if command=='addon' or command=='follow' then return 'addon' end
        if type(command)=='string' and command:find('.',1,true) then return 'mode' end
        return 'utility'
    end

    function controller.overlay_state(poll, compact)
        if compact then return {enabled=state.active,page=state.page,activity=state.activity} end
        if poll then refresh_pet() end
        if overlay_snapshot and not poll then return overlay_snapshot end
        local entries=state.table_data and state.table_data[state.page] or {}
        if overlay_snapshot then
            for key,slot in pairs(entries) do
                if slot.action.command=='addon' and (resolve_addon(slot.action)~=nil)
                    ~=overlay_snapshot.labels[key].available then
                    overlay_snapshot=nil
                    break
                end
            end
            if overlay_snapshot then return overlay_snapshot end
        end
        local snapshot={enabled=state.active,page=state.page,page_name=active_page_name(),
            activity=state.activity,last=state.last,labels={},
            key=state.last and tonumber(state.last:match('^G(%d+)'))}
        for key,slot in pairs(entries) do
            local available=slot.available
            if slot.action.command=='addon' then available=resolve_addon(slot.action)~=nil end
            snapshot.labels[key]={label=slot_label(slot),available=available,
                category=overlay_category(slot),entry=slot}
        end
        overlay_snapshot=snapshot
        return snapshot
    end

    function controller.overlay_recasts(labels)
        local ffxi=windower.ffxi
        local spells,abilities,pet_rows
        local countdowns={}
        for _,label in pairs(labels) do
            local slot=label.entry
            local action=slot.action
            if not action.target_character or action.target_character=='@all' then
                local command,row=action.command,slot.row
                if command=='pet' then
                    if not pet_rows then
                        pet_rows={}
                        local available=ffxi.get_abilities and ffxi.get_abilities()
                        local res=env.gearswap and env.gearswap.res
                        for _,id in ipairs(available and available.pet_commands or {}) do
                            local pet=res and res.job_abilities and res.job_abilities[id]
                            local name=pet and (pet.en or pet.english or pet.name)
                            if name then pet_rows[name:lower()]=pet end
                        end
                    end
                    row=pet_rows[action.args[1]:lower()] or row
                end
                local remaining
                if row and command=='ma' then
                    if not spells then spells=ffxi.get_spell_recasts and ffxi.get_spell_recasts() or {} end
                    local value=spells[row.recast_id or row.id]
                    -- Windower reports spell recasts in sixtieths of a second.
                    if type(value)=='number' then remaining=value/60 end
                elseif row and (command=='ja' or command=='pet' or command=='ps.ready') and row.recast_id then
                    if not abilities then abilities=ffxi.get_ability_recasts and ffxi.get_ability_recasts() or {} end
                    remaining=abilities[row.recast_id]
                end
                if type(remaining)=='number' and remaining>0 then
                    countdowns[slot]=math.ceil(remaining)
                end
            end
        end
        return next(countdowns) and countdowns or nil
    end

    controller.parse_act_args=parse_act_args
    return controller
end

return M
