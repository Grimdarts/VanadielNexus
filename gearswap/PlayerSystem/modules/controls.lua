-- Opt-in Contract §11 Controls & G13 module: single resolved table, ownership checks with rollback,
-- local & recipient-checked live eligibility, typed allowlisted actions, and Windower Send dispatch.
local M={}

local pages={'M1','M2','M3'}
local chords={
    {'!^~f1','gs c ps page M1'},
    {'!^~f2','gs c ps page M2'},
    {'!^~f3','gs c ps page M3'},
}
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
    if inv.inventory or inv.temporary then
        return scan_bag(inv.inventory) or scan_bag(inv.temporary)
    end
    return scan_bag(inv)
end

local function check_levels(row,player)
    if type(row.levels)~='table' then return true end
    local main_id,main_lvl=player.main_job_id,player.main_job_level or 99
    local sub_id,sub_lvl=player.sub_job_id,player.sub_job_level or 49
    if main_id and row.levels[main_id] and main_lvl>=row.levels[main_id] then return true end
    if sub_id and row.levels[sub_id] and sub_lvl>=row.levels[sub_id] then return true end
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

function M.new(env,routing,services,notify,addon_operation)
    local state={
        page='M1',
        user_enabled=nil,
        active=false,
        owned={},
        table_data=nil,
        candidate=nil,
        identity=nil,
        conflict_warned=false,
    }
    local windower=env.windower
    local get_control=services and services.get_control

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
                return 'gs c ps cycle '..args[1]
            end
            return 'gs c ps mode '..args[1]..' '..args[2]
        elseif cmd=='ps.cycle' or cmd=='ps.toggle' or cmd=='ps.lock' or cmd=='ps.weapon' or cmd=='ps.scholar' then
            return 'gs c ps '..cmd:sub(4)..' '..tostring(args[1] or '')
        elseif cmd=='ps.help' or cmd=='ps.status' then
            return 'gs c ps '..cmd:sub(4)
        elseif cmd=='run.rune.use' or cmd=='run.rune.select' then
            return 'gs c ps rune '..cmd:sub(10)..' '..tostring(args[1] or '')
        elseif cmd=='run.rune.apply' then
            return 'gs c ps rune apply'
        end
    end

    local function format_input_command(action,row)
        local cmd=action.command
        local args=action.args or {}
        if cmd=='follow' then return 'input /follow '..args[1] end
        local target=args[2] or default_target(cmd,row)
        return 'input /'..cmd..' "'..args[1]..'" '..target
    end

    local function lookup_entry(controls_doc,main_job,sub_job,page,key)
        if not controls_doc then return nil end
        local job_block=controls_doc.jobs and controls_doc.jobs[main_job]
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

    local function rebuild_table(candidate,identity)
        state.candidate=candidate
        state.identity=identity
        local player=(windower and windower.ffxi and windower.ffxi.get_player and windower.ffxi.get_player())
            or env.player or {}
        local main_job=(identity and identity.main) or player.main_job
        local sub_job=(identity and identity.sub) or player.sub_job
        local resolved={M1={},M2={},M3={}}
        for _,page in ipairs(pages) do
            for key=1,22 do
                local entry=lookup_entry(candidate and candidate.controls,main_job,sub_job,page,key)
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
                        if target=='@all' then
                            resolved[page][key]={
                                action=action,available=true,local_available=ok,
                                local_reason=(not ok) and detail or nil,
                                label=base..' → @all',
                                row=ok and type(detail)=='table' and detail or nil,
                            }
                        else
                            resolved[page][key]={
                                action=action,available=ok,reason=(not ok) and detail or nil,
                                label=ok and base or (base..' (unavailable)'),
                                row=ok and type(detail)=='table' and detail or nil,
                            }
                        end
                    end
                end
            end
        end
        state.table_data=resolved
    end

    local function rollback(acquired)
        for i=#acquired,1,-1 do
            local rec=acquired[i]
            local current=get_control(rec.kind,rec.key)
            if current==rec.current then
                local cmd=(rec.kind=='bind' and 'unbind ' or 'unalias ')..rec.key
                pcall(windower.send_command,cmd)
            end
        end
    end

    local function acquire()
        if state.active then return true end
        if type(get_control)~='function' or services.can_own==false then
            if not state.conflict_warned then
                state.conflict_warned=true
                notify('Controls stayed off: G13 control ownership could not be established.')
            end
            return false
        end
        local desired={}
        for _,chord in ipairs(chords) do
            desired[#desired+1]={kind='bind',key=chord[1],payload=chord[2]}
        end
        for m=1,3 do
            for k=1,22 do
                desired[#desired+1]={
                    kind='alias',
                    key=string.format('g13_m%dg%d',m,k),
                    payload=string.format('gs c ps key M%d %d',m,k),
                }
            end
        end
        local acquired={}
        for _,item in ipairs(desired) do
            if get_control(item.kind,item.key)~=nil then
                rollback(acquired)
                state.owned={}
                state.active=false
                if not state.conflict_warned then
                    state.conflict_warned=true
                    notify('Controls stayed off: '..item.kind..' '..item.key..' is already owned.')
                end
                return false
            end
            local verb=item.kind=='bind' and 'bind ' or 'alias '
            local ok,err=pcall(windower.send_command,verb..item.key..' '..item.payload)
            if not ok or get_control(item.kind,item.key)~=item.payload then
                rollback(acquired)
                state.owned={}
                state.active=false
                notify('Controls could not verify '..item.kind..' '..item.key..(ok and '.' or (': '..tostring(err))))
                return false
            end
            acquired[#acquired+1]={kind=item.kind,key=item.key,current=item.payload}
        end
        state.owned=acquired
        state.active=true
        return true
    end

    local function should_enable(candidate)
        if state.user_enabled~=nil then return state.user_enabled end
        local setting=candidate and candidate.settings and candidate.settings.controls
        return setting==true or (type(setting)=='table' and setting.enabled==true)
    end

    local controller={}

    function controller.stop()
        if #state.owned>0 then
            rollback(state.owned)
            state.owned={}
        end
        state.active=false
        state.table_data=nil
        state.page='M1'
        state.user_enabled=nil
        state.conflict_warned=false
        state.candidate=nil
        state.identity=nil
    end

    function controller.sync(session,identity)
        local candidate=session and session.candidate
        if should_enable(candidate) then
            if acquire() then rebuild_table(candidate,identity) end
        else
            if #state.owned>0 then
                rollback(state.owned)
                state.owned={}
            end
            state.active=false
            state.table_data=nil
            state.candidate=candidate
            state.identity=identity
        end
    end

    function controller.ready(session,identity)
        state.page='M1'
        state.user_enabled=nil
        state.conflict_warned=false
        controller.sync(session,identity)
    end

    function controller.refresh(session,identity)
        controller.sync(session,identity)
    end

    function controller.set_page(arguments)
        local target=(arguments or ''):match('^(%S+)$')
        target=target and target:upper()
        if target~='M1' and target~='M2' and target~='M3' then
            notify('Unknown controls page "'..tostring(arguments)..'". Choose M1, M2, or M3.')
            return false
        end
        state.page=target
        return true
    end

    function controller.toggle(session,identity,mode)
        if mode=='on' then state.user_enabled=true
        elseif mode=='off' then state.user_enabled=false
        else state.user_enabled=not state.active end
        state.conflict_warned=false
        controller.sync(session,identity)
        notify('Controls '..(state.active and ('on ('..state.page..').') or 'off.'))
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

    function controller.press(session,identity,arguments)
        if not state.active then
            notify('Controls are disabled.')
            return false
        end
        local page,key_str=(arguments or ''):match('^(%S+)%s+(%d+)$')
        page=page and page:upper()
        local key=key_str and tonumber(key_str)
        if not page or (page~='M1' and page~='M2' and page~='M3') or not key or key<1 or key>22 then
            notify('Usage: gs c ps key <M1|M2|M3> <1-22>.')
            return false
        end
        if not state.table_data then rebuild_table(session.candidate,identity) end
        local slot=state.table_data[page] and state.table_data[page][key]
        if not slot then
            notify('No action assigned to '..page..' G'..key..'.')
            return false
        end
        local action=slot.action
        if action.command=='addon' then
            -- Handle this before the Send path, even for an unvalidated entry.
            local literal,reason=resolve_addon(action)
            if not literal then notify(reason); return false end
            windower.send_command(literal)
            return true
        end
        local target=action.target_character
        if not target then
            local ok,detail=check_eligibility(session.candidate,action)
            if not ok then
                notify(tostring(detail))
                return false
            end
            return execute_local(action,type(detail)=='table' and detail or slot.row)
        end

        local remote_target=target=='@all' and '@others' or target
        if not send_available() then
            notify('Send addon is not loaded; cannot dispatch to '..remote_target..'.')
            return false
        end
        if target=='@all' then
            local ok,detail=check_eligibility(session.candidate,action)
            if ok then
                execute_local(action,type(detail)=='table' and detail or slot.row)
            else
                notify(tostring(detail))
            end
        end
        local remote_cmd=format_ps_command(action) or quote_act_tokens(action.command,action.args)
        windower.send_command('send '..remote_target..' '..remote_cmd)
        return true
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
        return {page=state.page,labels=labels}
    end

    controller.parse_act_args=parse_act_args
    return controller
end

return M
