-- Managed player data v1. Pure Lua 5.1: no file I/O, include, or evaluation.
-- Hosts supply source bytes, maintained schemas/commands and the real empty sentinel.
-- Spans are 1-based byte offsets [start, finish); columns count UTF-8 characters.
local M = {}
local limits = {bytes=2097152, depth=64, values=100000, records=4096, references=64, materialized_values=100000}
local function copy(v,seen,charge)
    if charge then charge() end
    if type(v) ~= 'table' then return v end
    seen=seen or {}
    if seen[v] then return seen[v] end
    local out = {}
    seen[v]=out
    for k, x in pairs(v) do out[k] = copy(x,seen,charge) end
    return out
end
M.copy = copy

local function utf8(s)
    local i = 1
    while i <= #s do
        local b = s:byte(i)
        local n = b < 128 and 1 or b >= 194 and b <= 223 and 2
            or b >= 224 and b <= 239 and 3 or b >= 240 and b <= 244 and 4
        if not n or i+n-1 > #s then return i end
        for j=i+1,i+n-1 do
            local c = s:byte(j)
            if c < 128 or c > 191 then return j end
        end
        local c = s:byte(i+1)
        if (b == 224 and c < 160) or (b == 237 and c > 159)
            or (b == 240 and c < 144) or (b == 244 and c > 143) then return i end
        i = i+n
    end
end

function M.parse(source, file, overrides)
    file = file or '<data>'
    local cap = copy(limits)
    for k,v in pairs(overrides or {}) do
        assert(cap[k] and type(v)=='number' and v>=1 and v==math.floor(v), 'invalid limit '..k)
        cap[k] = math.min(cap[k], v) -- callers may tighten, never disable bounds
    end
    if #source>cap.bytes then error(file..':1:1: exceeded bytes limit '..cap.bytes,0) end
    local p, count, starts, continuation = 1, 0, {1}, {}
    -- Build line index once, including CR and CRLF, for cheap repeated locations.
    local i=1
    while i<=#source do
        local c=source:sub(i,i)
        local byte=source:byte(i)
        if byte>=128 and byte<=191 then continuation[#continuation+1]=i end
        if c=='\r' or c=='\n' then
            if c=='\r' and source:sub(i+1,i+1)=='\n' then i=i+1 end
            starts[#starts+1]=i+1
        end
        i=i+1
    end
    local function before(list,at)
        local lo,hi=0,#list
        while lo<hi do
            local mid=math.floor((lo+hi+1)/2)
            if list[mid]<at then lo=mid else hi=mid-1 end
        end
        return lo
    end
    local function span(a,b)
        local line=before(starts,a+1)
        local multibyte=before(continuation,a)-before(continuation,starts[line])
        return {file=file, start=a, finish=b, line=line, column=a-starts[line]-multibyte+1}
    end
    local function fail(message, at)
        local s=span(at or p,at or p)
        error(file..':'..s.line..':'..s.column..': '..message,0)
    end
    local bad=utf8(source)
    if bad then fail('invalid UTF-8',bad) end
    if source:sub(1,3)=='\239\187\191' then p=4 end
    local function skip()
        while p<=#source do
            local c=source:sub(p,p)
            if c:match('%s') then p=p+1
            elseif source:sub(p,p+1)=='--' then
                p=p+2
                local eq=source:match('^%[(=*)%[',p)
                if eq then
                    local close=']'..eq..']'
                    local last=source:find(close,p+#eq+2,true)
                    if not last then fail('unterminated long comment') end
                    p=last+#close
                else
                    while p<=#source and not source:sub(p,p):match('[\r\n]') do p=p+1 end
                end
            else break end
        end
    end
    local function expect(c)
        skip()
        if source:sub(p,p)~=c then fail('expected '..c) end
        p=p+1
    end
    local escapes={a='\7',b='\8',f='\12',n='\n',r='\r',t='\t',v='\11', ['\\']='\\', ['"']='"', ["'"]="'"}
    local function quoted()
        local q=source:sub(p,p)
        p=p+1
        local parts={}
        while p<=#source do
            local c=source:sub(p,p)
            p=p+1
            if c==q then
                local s=table.concat(parts)
                if utf8(s) then fail('string escapes produce invalid UTF-8') end
                return s
            elseif c=='\r' or c=='\n' then fail('unescaped newline in string',p-1)
            elseif c=='\\' then
                c=source:sub(p,p)
                if c:match('%d') then
                    local digits=source:match('^%d%d?%d?',p)
                    local n=tonumber(digits)
                    if n>255 then fail('decimal escape exceeds 255') end
                    parts[#parts+1]=string.char(n); p=p+#digits
                elseif c=='\r' or c=='\n' then
                    if c=='\r' and source:sub(p+1,p+1)=='\n' then p=p+1 end
                    parts[#parts+1]='\n'; p=p+1
                elseif escapes[c] then parts[#parts+1]=escapes[c]; p=p+1
                else fail('unsupported string escape') end
            else parts[#parts+1]=c end
        end
        fail('unterminated string')
    end
    local reserved={['and']=true,['break']=true,['do']=true,['else']=true,['elseif']=true,
        ['end']=true,['false']=true,['for']=true,['function']=true,['if']=true,['in']=true,
        ['local']=true,['nil']=true,['not']=true,['or']=true,['repeat']=true,['return']=true,
        ['then']=true,['true']=true,['until']=true,['while']=true}
    local value
    value=function(depth)
        skip(); local a=p
        count=count+1
        if count>cap.values then fail('exceeded values limit '..cap.values) end
        local c=source:sub(p,p)
        local v, shape, keys, tail, entries
        if c=='{' then
            if depth>cap.depth then fail('exceeded depth limit '..cap.depth) end
            p=p+1; v={}; keys={}; entries={}
            local implicit=1
            skip()
            while source:sub(p,p)~='}' do
                local key, keyspan
                local ka=p
                if source:sub(p,p)=='[' then
                    p=p+1; skip()
                    local kn=value(depth+1)
                    key=kn.value
                    if type(key)~='string' and not (type(key)=='number' and key==math.floor(key)) then
                        fail('key must be literal string or integer',ka)
                    end
                    if type(key)=='number' and math.abs(key)>9007199254740991 then fail('integer key is not exact',ka) end
                    expect(']'); expect('='); keyspan=kn.span
                else
                    local name=source:match('^([A-Za-z_][A-Za-z0-9_]*)',p)
                    local saved=p
                    if name then p=p+#name; skip() end
                    if name and source:sub(p,p)=='=' then
                        if reserved[name] then fail('reserved word cannot be an identifier key',saved) end
                        key=name; keyspan=span(saved,saved+#name); p=p+1
                    else p=saved; key=implicit; implicit=implicit+1; keyspan=span(p,p) end
                end
                if v[key]~=nil then fail('duplicate key '..tostring(key),ka) end
                v[key]=value(depth+1); keys[key]=keyspan
                local kind=type(key)=='number' and 'array' or 'map'
                if shape and kind~=shape then fail('mixed list/map table',ka) end
                shape=kind
                skip(); c=source:sub(p,p)
                tail={after=v[key].span.finish, separator=tail and tail.separator}
                if c==',' or c==';' then
                    tail={after=p+1, separator=c, trailing=true}
                    p=p+1; skip()
                elseif c~='}' then fail('expected separator or }; unsupported expressions use custom-Lua copy workflow') end
                entries[key]=span(ka,tail.after)
            end
            p=p+1
        elseif c=='"' or c=="'" then v=quoted()
        elseif source:match('^[A-Za-z_]',p) then
            local word=source:match('^[A-Za-z_][A-Za-z0-9_]*',p); p=p+#word
            if word=='true' then v=true elseif word=='false' then v=false
            else fail('unsupported value '..word..'; use custom-Lua copy workflow',a) end
        else
            local token=source:match('^[+-]?%d+%.?%d*[eE][+-]?%d+',p)
                or source:match('^[+-]?%.%d+[eE][+-]?%d+',p)
                or source:match('^[+-]?%d+%.?%d*',p) or source:match('^[+-]?%.%d+',p)
            if not token then fail('expected literal; use custom-Lua copy workflow') end
            v=tonumber(token); p=p+#token
            if not v or v~=v or v==math.huge or v==-math.huge then fail('number must be finite',a) end
        end
        return {value=v, span=span(a,p), shape=shape, keys=keys, tail=tail, entries=entries}
    end
    skip()
    if source:sub(p,p+5)~='return' or source:sub(p+6,p+6):match('[A-Za-z0-9_]') then fail('expected return') end
    p=p+6; skip()
    if source:sub(p,p)~='{' then fail('root must be a literal table') end
    local root=value(1)
    skip(); if p<=#source then fail('unexpected trailing input; use custom-Lua copy workflow') end
    return {root=root, source=source, file=file, limits=cap}
end

local function fail(n,context,message)
    local s=n.span
    error(s.file..':'..s.line..':'..s.column..': '..context..': '..message,0)
end
local function map(n,context)
    if not n or type(n.value)~='table' or n.shape=='array' then fail(n,context,'expected named map') end
    return n.value
end
local function fields(n,allowed,context)
    local t=map(n,context)
    for k,v in pairs(t) do if not allowed[k] then fail(v,context..'.'..k,'unknown field') end end
    return t
end
local function required(t,k,n,context)
    if not t[k] then fail(n,context,'missing '..k) end
    return t[k]
end
local function scalar(n,kind,context,nonempty)
    if type(n.value)~=kind or (nonempty and n.value=='') then fail(n,context,'expected '..kind..(nonempty and ' (nonempty)' or '')) end
    return n.value
end
local function integer(n,context)
    local v=scalar(n,'number',context)
    if v~=math.floor(v) or math.abs(v)>9007199254740991 then fail(n,context,'expected exact integer') end
    return v
end
local function array(n,context)
    if type(n.value)~='table' or n.shape=='map' then fail(n,context,'expected ordered array') end
    local count=0
    for k in pairs(n.value) do
        count=count+1
        if k<1 or k~=math.floor(k) then fail(n,context,'array positions must be positive integers') end
    end
    for i=1,count do if not n.value[i] then fail(n,context,'array has a hole at '..i) end end
    return n.value,count
end
local function root(doc,kind,allowed)
    local t=fields(doc.root,allowed,kind)
    if scalar(required(t,'schema',doc.root,kind),'number',kind..'.schema')~=1 then fail(t.schema,kind,'unsupported schema; expected 1') end
    if scalar(required(t,'kind',doc.root,kind),'string',kind..'.kind')~=kind then fail(t.kind,kind,'wrong kind; expected '..kind) end
    return t
end
local function id(n,context)
    local s=scalar(n,'string',context,true)
    if not s:match('^[A-Za-z][A-Za-z0-9_]*$') then fail(n,context,'invalid stable ID '..s) end
    return s
end
local function bounded_map(n,context,cap)
    local t=map(n,context); local count=0
    for k in pairs(t) do
        count=count+1
        if count>cap then fail(n,context,'exceeded records limit '..cap) end
        if not k:match('^[A-Za-z][A-Za-z0-9_]*$') then fail(n,context,'invalid stable ID '..k) end
    end
    return t
end
local function constraints(t,context,out)
    if t.bag then out.bag=scalar(t.bag,'string',context..'.bag',true) end
    if t.priority then out.priority=integer(t.priority,context..'.priority') end
end
function M.catalog(doc)
    local t=root(doc,'equipment',{schema=true,kind=true,items=true})
    local items=bounded_map(required(t,'items',doc.root,'equipment'),'equipment.items',doc.limits.records)
    local out={}
    for k,n in pairs(items) do
        local c='equipment.items.'..k
        local r=fields(n,{name=true,label=true,augments=true,bag=true,priority=true},c)
        local item={name=scalar(required(r,'name',n,c),'string',c..'.name',true)}
        scalar(required(r,'label',n,c),'string',c..'.label',true)
        constraints(r,c,item)
        if r.augments then
            item.augments={}
            for i,a in ipairs(array(r.augments,c..'.augments')) do item.augments[i]=scalar(a,'string',c..'.augments['..i..']') end
        end
        out[k]={item=item, label=r.label.value, span=copy(n.span)}
    end
    return out
end

-- Aliases verified against GearSwap/statics.lua slot_map (2026-11-02).
local slots={}
for _,s in ipairs({'main','sub','range','ammo','head','neck','ear1','ear2','body','hands','ring1','ring2','back','waist','legs','feet'}) do slots[s]=s end
for a,s in pairs({ranged='range',left_ear='ear1',right_ear='ear2',learring='ear1',rearring='ear2',lear='ear1',rear='ear2',left_ring='ring1',right_ring='ring2',lring='ring1',rring='ring2'}) do slots[a]=s end
local function path(n,context)
    local a,count=array(n,context)
    if count==0 then fail(n,context,'path must not be empty') end
    local out={}
    for i,v in ipairs(a) do
        if type(v.value)=='string' then
            out[i]=scalar(v,'string',context)
        else out[i]=integer(v,context); if out[i]<0 then fail(v,context,'negative path component') end end
    end
    return out
end
local function pathkey(p)
    local out={}
    for _,v in ipairs(p) do out[#out+1]=type(v)..':'..#tostring(v)..':'..tostring(v) end
    return table.concat(out,'/')
end
function M.resolve(doc,catalog,options)
    options=options or {}
    local t=root(doc,'sets',{schema=true,kind=true,job=true,definitions=true})
    local job=scalar(required(t,'job',doc.root,'sets'),'string','sets.job',true)
    local materialized=0
    local function materialize(value,node,context)
        return copy(value,nil,function()
            materialized=materialized+1
            if materialized>doc.limits.materialized_values then
                fail(node,context,'exceeded materialized_values limit '..doc.limits.materialized_values)
            end
        end)
    end
    if not job:match('^[A-Z][A-Z][A-Z]?$') or (options.job and options.job~=job) then fail(t.job,'sets.job','unexpected job '..job) end
    local defs=bounded_map(required(t,'definitions',doc.root,job),'sets.definitions',doc.limits.records)
    local parsed, destinations, aliases={},{},{}
    for k,n in pairs(defs) do
        local c=job..' set '..k
        local r=fields(n,{path=true,bases=true,slots=true,aliases=true,subjobs=true},c)
        local p=path(required(r,'path',n,c),c..'.path'); local key=pathkey(p)
        if destinations[key] then fail(r.path,c,'duplicate canonical path') end
        destinations[key]=k
        local d={node=n,path=p,bases={},slots={}}; parsed[k]=d
        if r.subjobs then
            -- Optional on a Weapon Set: the subjobs it is offered on (owner, 2026-12-06).
            if not (#p==2 and p[1]=='weapons') then fail(r.subjobs,c..'.subjobs','subjobs is only allowed on a Weapon Set') end
            d.subjobs={}
            for _,j in ipairs(array(r.subjobs,c..'.subjobs')) do
                local code=scalar(j,'string',c..'.subjobs',true)
                if not code:match('^[A-Z][A-Z][A-Z]$') then fail(j,c..'.subjobs','expected a job code like NIN, not '..code) end
                d.subjobs[#d.subjobs+1]=code
            end
        end
        if r.bases then
            for _,b in ipairs(array(r.bases,c..'.bases')) do d.bases[#d.bases+1]={id=id(b,c..'.bases'),node=b} end
        end
        if r.slots then
            for raw,v in pairs(map(r.slots,c..'.slots')) do
                local s=slots[raw:lower()]
                if not s then fail(v,c..' slot '..raw,'unknown slot') end
                if d.slots[s] then fail(v,c..' slot '..s,'duplicate slot alias') end
                d.slots[s]=v
            end
        end
        if r.aliases then
            for _,a in ipairs(array(r.aliases,c..'.aliases')) do aliases[#aliases+1]={path=path(a,c..'.aliases'),id=k,node=a} end
        end
    end
    local memo, visiting, chain={},{},{}
    local resolve
    resolve=function(k,at)
        if visiting[k] then fail(at,job..' set '..k,'inheritance cycle: '..table.concat(chain,' -> ')..' -> '..k) end
        if #chain>=doc.limits.references then fail(at,job..' set '..k,'exceeded references limit '..doc.limits.references) end
        if memo[k] then
            if #chain+memo[k].depth>doc.limits.references then fail(at,job..' set '..k,'exceeded references limit '..doc.limits.references) end
            return memo[k]
        end
        local d=parsed[k]
        if not d then fail(at,job..' set '..chain[#chain],'missing base '..k) end
        visiting[k]=true; chain[#chain+1]=k
        local out={equipment={},provenance={},depth=1}
        for _,b in ipairs(d.bases) do
            local base=resolve(b.id,b.node)
            out.depth=math.max(out.depth,base.depth+1)
            for s,v in pairs(base.equipment) do out.equipment[s]=base.provenance[s].empty and options.empty or materialize(v,d.node,job..' set '..k..' slot '..s) end
            for s,v in pairs(base.provenance) do
                if v.omitted then out.equipment[s]=nil end
                out.provenance[s]=materialize(v,d.node,job..' set '..k..' slot '..s)
                table.insert(out.provenance[s].chain,1,k)
                out.provenance[s].override=false
            end
        end
        for s,n in pairs(d.slots) do
            local c=job..' set '..k..' slot '..s
            local item,ref,omitted,isempty
            if type(n.value)=='string' then item=scalar(n,'string',c,true)
            else
                local r=fields(n,{ref=true,bag=true,priority=true,empty=true,omit=true},c)
                local modes=(r.ref and 1 or 0)+(r.empty and 1 or 0)+(r.omit and 1 or 0)
                if modes~=1 then fail(n,c,'expected exactly one of ref, empty, omit') end
                if r.ref then
                    ref=id(r.ref,c)
                    if not catalog[ref] then fail(r.ref,c,'missing catalog reference '..ref) end
                    item=materialize(catalog[ref].item,n,c); constraints(r,c,item)
                else
                    if r.bag or r.priority then fail(n,c,'constraints require ref') end
                    local marker=r.empty or r.omit
                    if marker.value~=true then fail(marker,c,'marker must be true') end
                    omitted=r.omit~=nil; isempty=not omitted
                    if isempty then
                        if options.empty==nil then fail(n,c,'host must supply GearSwap empty sentinel') end
                        item=options.empty
                    end
                end
            end
            if item and not isempty and options.validate_item then
                local accepted,reason=options.validate_item(item,s)
                if not accepted then fail(n,c,reason or 'item is not eligible for slot') end
            end
            out.equipment[s]=item
            out.provenance[s]={defining_set=k,chain={k},record_id=ref,span=materialize(n.span,n,c),
                catalog_span=ref and materialize(catalog[ref].span,n,c) or nil,override=true,omitted=omitted or false,
                empty=isempty or false,bag=type(item)=='table' and item.bag or nil,
                priority=type(item)=='table' and item.priority or nil}
        end
        if d.subjobs then out.subjobs={}; for i,code in ipairs(d.subjobs) do out.subjobs[i]=code end end
        chain[#chain]=nil; visiting[k]=nil; memo[k]=out
        return out
    end
    for k,d in pairs(parsed) do resolve(k,d.node) end
    -- Materialize distinct canonical tables first. Never follow an existing alias while mounting.
    local runtime, nodes, owners, canonical_tables={},{},{},{}
    local ordered={}
    for k,d in pairs(parsed) do ordered[#ordered+1]={id=k,path=d.path,node=d.node} end
    table.sort(ordered,function(a,b) return #a.path<#b.path end)
    local function mount(entry,alias)
        local current=runtime; local prefix={}
        for i,key in ipairs(entry.path) do
            prefix[i]=key; local pk=pathkey(prefix)
            local slot=type(key)=='string' and slots[key:lower()]
            -- Tier 2 mounts this exact case-sensitive namespace alongside the lowercase ammo slot.
            local ammo_namespace=key=='Ammo' and ((i==3 and
                (prefix[1]=='midcast' and prefix[2]=='RA' or prefix[1]=='precast' and prefix[2]=='WS'))
                or (i==4 and prefix[1]=='precast' and prefix[2]=='JA' and prefix[3]=='Quick Draw'))
            if canonical_tables[current] and slot and not ammo_namespace then
                fail(entry.node,job..' set '..entry.id,'path collides with equipment slot '..key)
            end
            if i==#entry.path then
                local target=nodes[entry.id]
                if owners[pk] then fail(entry.node,job..' set '..entry.id,'conflicting path destination') end
                if current[key]~=nil then fail(entry.node,job..' set '..entry.id,'path overwrites namespace') end
                current[key]=target; owners[pk]=entry.id
            else
                if current[key]==nil then current[key]={} end
                if type(current[key])~='table' then fail(entry.node,job,'path is not a table') end
                current=current[key]
            end
        end
    end
    for k,r in pairs(memo) do
        nodes[k]={}
        canonical_tables[nodes[k]]=k
        for s,v in pairs(r.equipment) do
            nodes[k][s]=r.provenance[s] and r.provenance[s].empty and options.empty or materialize(v,parsed[k].node,job..' set '..k..' slot '..s)
        end
    end
    for _,e in ipairs(ordered) do mount(e,false) end
    table.sort(aliases,function(a,b) return #a.path<#b.path end)
    for _,e in ipairs(aliases) do mount(e,true) end
    return {job=job,sets=runtime,definitions=memo,paths=parsed,aliases=aliases,definitions_node=t.definitions}
end

-- Schemas are maintained code: {type='map',fields={...}}, {type='array',item=...},
-- or scalar {type='boolean'|'string'|'number'|'integer', enum={...}, required=true}.
-- Empty table shape is determined by schema, never by Lua's length operator.
local function merge(n,schema,base,context)
    if type(n.value)=='table' and n.value.remove then
        fields(n,{remove=true},context)
        if n.value.remove.value~=true then fail(n,context,'remove marker must be true') end
        if schema.required then fail(n,context,'required entry cannot be removed') end
        return nil
    end
    local kind=schema.type
    if kind=='boolean_or_map' then
        if type(n.value)=='boolean' then return n.value end
        return merge(n,schema.map,type(base)=='table' and base or nil,context)
    end
    if kind=='map' then
        local out=copy(base or {})
        for k,v in pairs(map(n,context)) do
            local child=(schema.fields or {})[k] or schema.values
            if not child then fail(v,context..'.'..k,'unknown setting') end
            out[k]=merge(v,child,out[k],context..'.'..k)
        end
        return out
    elseif kind=='array' then
        local out={}
        for i,v in ipairs(array(n,context)) do
            out[i]=merge(v,schema.item,nil,context..'['..i..']')
            if out[i]==nil then fail(v,context,'cannot remove array element') end
        end
        return out
    end
    local v=kind=='integer' and integer(n,context) or scalar(n,kind,context)
    if schema.positive and v<=0 then fail(n,context,'expected a positive number') end
    if (schema.min and v<schema.min) or (schema.max and v>schema.max) then
        local bounds=schema.max and (schema.min..'–'..schema.max) or ('at least '..schema.min)
        fail(n,context,'expected value '..bounds)
    end
    if schema.enum then
        local found=false; for _,allowed in ipairs(schema.enum) do if v==allowed then found=true end end
        if not found then fail(n,context,'unsupported value '..tostring(v)) end
    end
    return v
end
local function complete(value,schema,n,context)
    if value==nil then if schema.required then fail(n,context,'missing required entry') end; return end
    if schema.type=='boolean_or_map' then
        if type(value)~='boolean' then complete(value,schema.map,n,context) end
        return
    end
    if schema.type=='map' then
        if type(value)~='table' then fail(n,context,'expected map') end
        for k,v in pairs(value) do
            if not (schema.fields or {})[k] then
                if not schema.values then fail(n,context..'.'..k,'unknown setting') end
                complete(v,schema.values,n,context..'.'..k)
            end
        end
        for k,child in pairs(schema.fields or {}) do complete(value[k],child,n,context..'.'..k) end
    elseif schema.type=='array' then
        if type(value)~='table' then fail(n,context,'expected array') end
        for i,v in ipairs(value) do complete(v,schema.item,n,context..'['..i..']') end
    else
        local expected=schema.type=='integer' and 'number' or schema.type
        if type(value)~=expected then fail(n,context,'expected '..expected) end
        if schema.type=='integer' and (value~=math.floor(value) or math.abs(value)>9007199254740991) then fail(n,context,'expected exact integer') end
        if schema.enum then
            local found=false; for _,allowed in ipairs(schema.enum) do if value==allowed then found=true end end
            if not found then fail(n,context,'unsupported value '..tostring(value)) end
        end
    end
end
local function groups(doc,kind,job)
    local t=root(doc,kind,{schema=true,kind=true,shared=true,jobs=true})
    local shared=required(t,'shared',doc.root,kind)
    map(shared,kind..'.shared')
    local jobs=t.jobs and map(t.jobs,kind..'.jobs') or {}
    if kind~='settings' then required(t,'jobs',doc.root,kind) end
    for k,n in pairs(jobs) do
        if not k:match('^[A-Z][A-Z][A-Z]?$') then fail(n,kind..'.jobs','invalid job '..k) end
        map(n,kind..'.jobs.'..k)
    end
    return shared,jobs[job],jobs
end
function M.settings(doc,job,schema,defaults)
    local shared,localjob=groups(doc,'settings',job)
    local result=merge(shared,schema,defaults,'settings.shared')
    if localjob then result=merge(localjob,schema,result,'settings.jobs.'..job) end
    complete(result,schema,doc.root,'settings')
    return result
end

local job_names={}
for job in ('WAR MNK WHM BLM RDM THF PLD DRK BST BRD RNG SAM NIN DRG SMN BLU COR PUP DNC SCH GEO RUN'):gmatch('%S+') do
    job_names[job]=true
end

local protection_defaults={crisis_defense=true,doom_hold=true,buff_cancel=true,ammo_guard=true}
local ammo_defaults={'Hauksbok Arrow','Hauksbok Bullet','Animikii Bullet'}

local feature_defaults={
    town_idle=true,
    kiting={movement_detect=false,engaged=false},
    sleep_wakeup={enabled=false,hp_floor=300,cancel_stoneskin=true},
    received={enabled=true,timeout=6},
    elemental_belt=true,
    moonshade={enabled=true,threshold=2750,tp_bonus={}},
    lugra={enabled=true,engaged=false},
    th={enabled=true,tag_ttl=180},
    weakness={enabled=true},
    cp={enabled=false},
    aftermath={enabled=true},
    dw_receiver={source='Off',timeout=5},
    utsu_guard={enabled=false,min_shadows=3},
    ammo_tp_guard={enabled=true},
    skillchain_observer={enabled=false},
    required_gear={enabled=true,allow_weapon_swap=true},
    enchantment={enabled=false,timeout=45,allowed_items={}},
    ammo_warning={enabled=false,threshold=15},
    no_swap_gear={enabled=true,items={'Warp Ring','Dim. Ring (Holla)','Dim. Ring (Dem)',
        'Dim. Ring (Mea)','Capacity Ring','Trizek Ring','Echad Ring','Facility Ring',
        'Caliber Ring',"Emporox's Ring",'Nexus Cape','Mecistopins Mantle'}},
    transport_lock={enabled=false,window=180},
    lockstyle={enabled=false,delay=4},
    macros={enabled=false},
    unpack={enabled=false},
    warp_spells={delay=3},
}

local boolean={type='boolean'}
local function int(min,max,required)
    return {type='integer',min=min,max=max,required=required}
end
local function number(min)
    return {type='number',min=min}
end
local function record(fields)
    return {type='map',fields=fields}
end
local runtime_features={'weakness','cp','aftermath','dw_receiver','utsu_guard','ammo_tp_guard',
    'skillchain_observer','required_gear','enchantment','ammo_warning'}
local feature_schema=record({
    town_idle=boolean,
    kiting=record({movement_detect=boolean,engaged=boolean}),
    sleep_wakeup=record({enabled=boolean,hp_floor={type='integer',min=1},cancel_stoneskin=boolean}),
    received=record({enabled=boolean,timeout={type='number',positive=true}}),
    elemental_belt=boolean,
    moonshade=record({enabled=boolean,threshold=int(0,3000),tp_bonus={type='map',values=int(0,3000)}}),
    lugra=record({enabled=boolean,engaged=boolean}),
    th=record({enabled=boolean,tag_ttl=int(1,3600)}),
    weakness=record({enabled=boolean}),
    cp=record({enabled=boolean}),
    aftermath=record({enabled=boolean}),
    dw_receiver=record({source={type='string',enum={'Off','GearInfo','HasteInfo'}},timeout=int(1,60)}),
    utsu_guard=record({enabled=boolean,min_shadows=int(1,4)}),
    ammo_tp_guard=record({enabled=boolean}),
    skillchain_observer=record({enabled=boolean}),
    required_gear=record({enabled=boolean,allow_weapon_swap=boolean}),
    enchantment=record({enabled=boolean,timeout=int(1,120),allowed_items={type='array',item=int(1,65535)}}),
    ammo_warning=record({enabled=boolean,threshold=int(1,9999)}),
    no_swap_gear=record({enabled=boolean,items={type='array',item={type='string'}}}),
    transport_lock=record({enabled=boolean,window={type='number',positive=true}}),
    lockstyle=record({enabled=boolean,delay=number(0)}),
    macros=record({enabled=boolean}),
    unpack=record({enabled=boolean}),
    warp_spells=record({delay=int(0,10)}),
})
local book_set=record({book=int(1,40,true),set=int(1,10,true)})
local subjob_options={}
for code in pairs(job_names) do subjob_options[code]=book_set end
local macro_schema=record({book=book_set.fields.book,set=book_set.fields.set,subjobs=record(subjob_options)})
local lockstyle_schema=int(1,200)

local job_feature_defaults={
    pld={max_hp_floor=0,latch_seconds=8,rampart_sird_merits=false,duban_fallback_hp=0},
    run={ignore_sird={'Phalanx','Temper','Refresh','Regen'},embolden_hold=false,ward_cancel=false,
        rune_hud=false,rayke_gambit_timers=false},
    war={stance_cancel=false,mighty_strikes_timer=false},
    drk={spikes_hold=false,drain_aspir_downgrade=false},
    sam={meikyo_hold=true,meikyo_cancel_low_tp=false,proc_weapon_ids={}},
    drg={dismiss_guard=false,high_tp=2000,spirit_bond_cancel=false,
        breath_hpp={mage=50,hybrid=33,mage_armet=65,hybrid_armet=45}},
    mnk={impetus_hits=6,impetus_accuracy_hits=9,boost_grace=3,boost_warcry_guard=false},
    thf={sata_feint=false},
    dnc={stance_cancel=false,waltz_full_hp_guard=false,closed_position=false},
    nin={migawari_notice=false,ni_cancel=false,nagi_swap=false,day_movement=false,tool_warning=10},
    rng={camouflage_hold=false,true_shot=false,true_shot_min=0,true_shot_max=0,shadowbind_timer=false,snapshot_merits=0},
    cor={roll_tp_ceiling=300,roll_restore_timeout=3,light_shot_timer=false,roll_hud=false,true_shot=false,true_shot_min=0,true_shot_max=0},
    rdm={instant_precise_gear=true,quick_magic=true,self_phalanx_upgrade=false,latent_refresh_mpp=50,
        enspell_tp_ceiling=0,buff_weapon_tp_ceiling=0,enfeeble_timers=false},
    blm={spaekona_auto=false,spaekona_mpp=40,seidr_mpp=0,quick_magic=true,latent_dt_hpp=25,
        latent_refresh_mpp=50,mana_wall_hold=false},
    whm={paralyna_no_swap=false,latent_refresh_mpp=50,devotion_min_hpp=0},
    sch={seidr_mpp=0,latent_refresh_mpp=50,klimaform_weather_only=true},
    blu={unbridled_notice=true,replace_stoneskin=false,latent_refresh_mpp=50,crowd_control_timers=false,
        spellset_macros={}},
    brd={nightingale_instant=true,troubadour_duration=false,miracle_cheer=false,auto_pianissimo=false,song_timers=false,party_song_hud=false},
    geo={pet_hpp_floor=73,pet_max_distance=50,blaze_hold=false,seidr_mpp=0,entrust_self_guard=true,
        active_luopan_notice=true,cardinal_hud=false},
    smn={enticer_merit_tp=749,enticer_rage_tp=2350,pet_gear_timeout=3,lag_retry=false,siphon_zodiac=false,
        avatar_macros={},siphon_command=false,pact_hud=false},
    bst={jug_item_id=0,jug_prefer_hq=false,ready_tp_bonus_below=1900,always_swap_moves={},
        ready_charge_hud=false,single_fallback_shield=false,loyalty_call_beast_fallback=false},
    pup={pet_ws_tp=1000,strobe_seconds=23,flashbulb_seconds=38,overdrive_hold=false,oil_item_id=0,maneuver_hud=false,
        maneuver_command=false},
}
local string_list={type='array',item={type='string'}}
local id_list={type='array',item=int(1,65535)}
-- The six qualifying main/support jobs plus other mains with a level 99 Sword cap of at least 300.
local sanguine_jobs={WAR=true,RDM=true,PLD=true,DRK=true,BLU=true,RUN=true,
    THF=true,BST=true,BRD=true,RNG=true,SAM=true,NIN=true,DRG=true,COR=true,DNC=true}
local job_feature_fields={
    ignore_sird=string_list,always_swap_moves=string_list,proc_weapon_ids=id_list,
    avatar_macros={type='map',values=book_set},spellset_macros={type='map',values=book_set},
    breath_hpp=record({mage=int(0,100),hybrid=int(0,100),mage_armet=int(0,100),hybrid_armet=int(0,100)}),
    roll_tp_ceiling=int(0,3000),roll_restore_timeout=int(1,30),tool_warning=int(0,99),
    snapshot_merits=int(0,5),enticer_merit_tp=int(0,3000),enticer_rage_tp=int(0,3000),
    ready_tp_bonus_below=int(0,3000),buff_weapon_tp_ceiling=int(0,3000),enspell_tp_ceiling=int(0,3000),
    duban_fallback_hp=int(0,100),impetus_hits=int(0,50),impetus_accuracy_hits=int(0,50),
    true_shot_min={type='number',min=0,max=30},true_shot_max={type='number',min=0,max=30},
    pet_ws_tp=int(0,3000),strobe_seconds=int(1,60),flashbulb_seconds=int(1,60),
}
local ammo_options={ranged_id=0,accuracy_id=0,ws_id=0,magic_id=0,qd_id=0,melee_ws_id=0,reserve=0}

local function job_features(job)
    local schema,defaults={},{}
    if sanguine_jobs[job] then
        schema.emergency_hp_ws=record({enabled=boolean,hpp=int(1,100)})
        defaults.emergency_hp_ws={enabled=false,hpp=40}
    end
    local key=job:lower()
    local values=job_feature_defaults[key]
    if not values then return schema,defaults end
    local fields={}
    for field,value in pairs(values) do
        fields[field]=job_feature_fields[field] or (type(value)=='boolean' and boolean)
            or int(0,field:match('_id$') and 65535 or (field:match('_[hm]pp$') and 100 or 99999))
    end
    schema[key],defaults[key]=record(fields),values
    schema.aftermath=record({enabled=boolean,weapon_ids=id_list})
    defaults.aftermath={enabled=feature_defaults.aftermath.enabled,weapon_ids={}}
    if job=='COR' or job=='NIN' or job=='RNG' then
        local ammo_fields={}
        for name in pairs(ammo_options) do ammo_fields[name]=int(0,65535) end
        schema.ammo,defaults.ammo=record(ammo_fields),ammo_options
    end
    return schema,defaults
end

local base_modes={
    Idle={'Normal','Defensive','Recovery'}, Engaged={'Normal','Accuracy','Defensive'},
    Casting={'Normal','MagicAccuracy'}, WS={'Normal','Accuracy'}, CP={'Off','On'},
}
local dw_jobs={WAR=true,THF=true,NIN=true,DNC=true,RNG=true,COR=true,RDM=true,WHM=true,BLU=true,
    BRD=true,GEO=true,BST=true}
local melee={WAR=true,MNK=true,RDM=true,THF=true,PLD=true,DRK=true,BST=true,BRD=true,SAM=true,
    NIN=true,DRG=true,BLU=true,COR=true,PUP=true,DNC=true,RUN=true,RNG=true,WHM=true,SMN=true}
local evasive={THF=true,NIN=true,DNC=true,MNK=true,PUP=true,PLD=true,RUN=true}
local subtle={MNK=true,NIN=true,DNC=true,THF=true,PUP=true,SAM=true,DRG=true,BST=true}
local mp_jobs={WHM=true,BLM=true,RDM=true,PLD=true,DRK=true,SMN=true,BLU=true,SCH=true,GEO=true,RUN=true}
local nukers={BLM=true,RDM=true,BLU=true,SCH=true,GEO=true,NIN=true}
local tanks={PLD=true,RUN=true,NIN=true}
local additions={}
local function extra_modes(job)
    if additions[job] then return additions[job] end
    local values={Engaged={},Idle={'Regen','Regain','MagicEvasion'},WS={'PDL','DT'},Casting={}}
    if melee[job] then values.Engaged={'StoreTP','Hybrid','Crit'} end
    if subtle[job] then values.Engaged[#values.Engaged+1]='SubtleBlow' end
    if evasive[job] then values.Engaged[#values.Engaged+1]='Evasion' end
    if mp_jobs[job] then values.Idle[#values.Idle+1]='Refresh' end
    if nukers[job] then values.Casting[#values.Casting+1]='MagicBurst' end
    if mp_jobs[job] then values.Casting[#values.Casting+1]='ConserveMP' end
    if tanks[job] then values.Casting[#values.Casting+1]='SIRD' end
    additions[job]=values
    return values
end

local function append_modes(order,extras)
    for family,values in pairs(extras or {}) do
        local seen={}
        for _,value in ipairs(order[family]) do seen[value:lower()]=true end
        for _,value in ipairs(values) do
            if not seen[value:lower()] then
                order[family][#order[family]+1]=value
                seen[value:lower()]=true
            end
        end
    end
end

local mode_paths={Engaged={'engaged'},Idle={'idle'},WS={'precast','WS'},Casting={'midcast'}}
function M.mode_destination(family,value)
    local path=copy(mode_paths[family] or {'utility',family})
    path[#path+1]=value
    return path
end

function M.extra_mode(job,family,value,settings,options)
    for _,v in ipairs(settings and settings.custom_modes and settings.custom_modes[family] or {}) do
        if value==v then return true end
    end
    for _,v in ipairs(options and options.mode_order and options.mode_order[family] or {}) do
        if v==value then return false end
    end
    for _,v in ipairs(extra_modes(job)[family] or {}) do
        if value==v then return true end
    end
end

function M.modes(job,options,custom)
    local order,defaults=copy(base_modes),{}
    order.TH=job=='THF' and {'None','Tag','Fulltime','SATA'} or {'None','Tag','Fulltime'}
    if dw_jobs[job] then order.DWTier={'Manual','Auto','DW0','DW15','DW30','DW35','DWCap'} end
    for family,values in pairs(options.mode_order or {}) do order[family]=copy(values) end
    for family,values in pairs(order) do defaults[family]=values[1] end
    for family,value in pairs(options.mode_defaults or {}) do
        if family~='TH' then defaults[family]=value end
    end
    append_modes(order,extra_modes(job))
    append_modes(order,custom or options.custom_modes)
    return order,defaults
end

local protection_schema=record({crisis_defense=boolean,doom_hold=boolean,ammo_guard=boolean,
    buff_cancel={type='boolean_or_map',map=record({monomi=boolean})}})
-- Keep accepting existing draft settings, but expose only job fields with a runtime consumer.
local live_job_settings={
    pld='latch_seconds rampart_sird_merits duban_fallback_hp',
    run='ignore_sird embolden_hold ward_cancel rayke_gambit_timers',
    sam='meikyo_hold meikyo_cancel_low_tp',
    war='stance_cancel',
    drk='spikes_hold drain_aspir_downgrade',
    drg='dismiss_guard high_tp spirit_bond_cancel',
    mnk='impetus_hits impetus_accuracy_hits boost_grace boost_warcry_guard',
    thf='sata_feint',
    dnc='stance_cancel waltz_full_hp_guard closed_position',
    nin='migawari_notice ni_cancel nagi_swap day_movement tool_warning',
    rng='camouflage_hold true_shot true_shot_min true_shot_max shadowbind_timer',
    cor='roll_tp_ceiling roll_restore_timeout light_shot_timer true_shot true_shot_min true_shot_max',
    rdm='instant_precise_gear quick_magic self_phalanx_upgrade latent_refresh_mpp enspell_tp_ceiling buff_weapon_tp_ceiling enfeeble_timers',
    blm='spaekona_auto spaekona_mpp seidr_mpp quick_magic latent_dt_hpp latent_refresh_mpp mana_wall_hold',
    whm='paralyna_no_swap latent_refresh_mpp devotion_min_hpp',
    sch='seidr_mpp latent_refresh_mpp klimaform_weather_only',
    blu='unbridled_notice replace_stoneskin latent_refresh_mpp crowd_control_timers spellset_macros',
    brd='nightingale_instant troubadour_duration miracle_cheer auto_pianissimo song_timers',
    geo='pet_hpp_floor pet_max_distance blaze_hold seidr_mpp entrust_self_guard active_luopan_notice',
    smn='enticer_merit_tp enticer_rage_tp pet_gear_timeout lag_retry siphon_zodiac avatar_macros siphon_command',
    bst='jug_item_id jug_prefer_hq ready_tp_bonus_below always_swap_moves single_fallback_shield loyalty_call_beast_fallback',
    pup='pet_ws_tp strobe_seconds flashbulb_seconds overdrive_hold oil_item_id maneuver_command',
}
for job,fields in pairs(live_job_settings) do
    local live={}
    for field in fields:gmatch('%S+') do live[field]=true end
    live_job_settings[job]=live
end

local function describe(schema,defaults,prefix,job)
    local rows={}
    local kinds={boolean='bool',integer='int',number='num',string='enum',map='map',boolean_or_map='bool'}
    local function visit(field,value,path,key)
        if job and path[2]==job:lower() and path[3] then
            local live=live_job_settings[job:lower()]
            if not (live and live[path[3]]) then return end
        end
        if job=='NIN' and path[2]=='ammo' and path[3]=='accuracy_id' then return end
        if field.type=='map' and not field.values then
            for name,child in pairs(field.fields) do
                local next_path=copy(path)
                next_path[#next_path+1]=name
                visit(child,(value or {})[name],next_path,key or name)
            end
            return
        end
        local kind=kinds[field.type]
        if field.type=='array' then kind=field.item.type=='string' and 'string_list' or 'id_list' end
        local feature=job and ((key=='aftermath' or key=='emergency_hp_ws') and key or job:lower())
            or prefix=='features' and key or nil
        rows[#rows+1]={path=path,kind=kind,min=field.min or (field.positive and 0 or nil),max=field.max,
            values=field.enum,default=value,feature=feature}
    end
    visit(schema,defaults,{prefix})
    table.sort(rows,function(a,b) return pathkey(a.path)<pathkey(b.path) end)
    return rows
end


local function validate_job_settings(doc,profile)
    local _,_,jobs=groups(doc,'settings')
    local profile_jobs,stale={},{}
    for _,job in ipairs(profile and profile.jobs or {}) do profile_jobs[job]=true end
    for job,node in pairs(jobs) do
        if not job_names[job] then fail(node,'settings.jobs','invalid job '..job) end
        if profile and not profile_jobs[job] then stale[#stale+1]=job end
    end
    table.sort(stale)
    return stale
end

local function framework_settings(doc,job,options)
    local schema=copy(options.settings_schema)
    schema.fields=schema.fields or {}
    schema.fields.features=feature_schema
    schema.fields.protections=protection_schema
    schema.fields.protected_ammo={type='array',item={type='string'}}
    schema.fields.controls={type='boolean_or_map',map={type='map',fields={enabled=boolean}}}
    local defaults=copy(options.defaults)
    defaults.protections=copy(protection_defaults)
    defaults.protected_ammo=copy(ammo_defaults)
    defaults.controls=false
    defaults.features=copy(feature_defaults)
    local shared,localjob=groups(doc,'settings',job)
    local result=merge(shared,schema,defaults,'settings.shared')
    local local_schema=copy(schema)
    local local_features,local_defaults=job_features(job)
    for key,value in pairs(local_features) do local_schema.fields.features.fields[key]=value end
    result.features=result.features or {}
    for key,value in pairs(local_defaults) do
        local record_value=result.features[key] or {}
        result.features[key]=record_value
        for field,default in pairs(value) do
            if record_value[field]==nil then record_value[field]=copy(default) end
        end
    end
    local_schema.fields.lockstyle=lockstyle_schema
    local_schema.fields.macros=macro_schema
    local order=M.modes(job,options)
    local custom_fields={}
    for family in pairs(order) do custom_fields[family]={type='array',item={type='string'}} end
    local_schema.fields.custom_modes=record(custom_fields)
    local_schema.fields.removed_custom_modes=record(custom_fields)
    local context='settings.jobs.'..job
    local own=localjob and map(localjob,context) or {}
    local function check_modes(node,limited)
        if not node then return end
        local custom=merge(node,record(custom_fields),{},context)
        for family,values in pairs(custom or {}) do
            local path=context..'.'..family
            local seen={}
            for _,value in ipairs(order[family]) do seen[value:lower()]=true end
            if limited and #values>8 then fail(node,path,'at most 8 custom values') end
            for _,value in ipairs(values) do
                if #value>16 or not value:match('^[A-Za-z][A-Za-z0-9]*$') then
                    fail(node,path,'custom mode names must be 1-16 letters or digits and start with a letter')
                end
                if seen[value:lower()] then fail(node,path,'mode name already in use: '..value) end
                seen[value:lower()]=true
            end
        end
        return custom
    end
    append_modes(order,check_modes(own.custom_modes,true))
    check_modes(own.removed_custom_modes,false)
    local mode_fields={}
    for mode,values in pairs(order) do mode_fields[mode]={type='string',enum=values} end
    local_schema.fields.default_modes=record(mode_fields)
    if localjob then result=merge(localjob,local_schema,result,'settings.jobs.'..job) end
    -- A removed Tier 2 override inherits the maintained default. Existing Tier 1 removal semantics remain intact.
    result.features=result.features or {}
    for _,key in ipairs(runtime_features) do
        result.features[key]=result.features[key] or {}
        for field,value in pairs(feature_defaults[key]) do
            if result.features[key][field]==nil then result.features[key][field]=copy(value) end
        end
    end
    for key,values in pairs(local_defaults) do
        result.features[key]=result.features[key] or {}
        for field,value in pairs(values) do
            if result.features[key][field]==nil then result.features[key][field]=copy(value) end
        end
    end
    complete(result,local_schema,localjob or shared,localjob and 'settings.jobs.'..job or 'settings.shared')
    local effective=copy(protection_defaults)
    for key,value in pairs(result.protections or {}) do effective[key]=value end
    effective.protected_ammo=result.protected_ammo or copy(ammo_defaults)
    result.protections=effective
    return result
end

local function character_name(name)
    return #name>=3 and #name<=15 and name:match('^[A-Za-z]+$')~=nil
end

local action_arity={ma={1,2},ja={1,2},ws={1,2},item={1,2},pet={1,2},follow={1,1},
    ['ps.mode']={1,2},['ps.cycle']={1,1},['ps.toggle']={1,1},['ps.lock']={1,1},['ps.weapon']={1,1},
    ['ps.scholar']={1,1},['run.rune.use']={1,1},['run.rune.select']={1,1},['run.rune.apply']={0,0},['run.rune.cycle']={0,0},
    ['ps.enchant']={1,1},['ps.ring']={1,1},['ps.unpack']={1,1},['ps.siphon']={0,0},['ps.maneuver']={0,0},['ps.overlay']={0,0},['ps.step']={1,1},['ps.rune']={1,1},['ps.qd']={1,1},
    ['ps.ready']={1,1},['ps.pact']={1,1},['ps.ninjutsu']={1,1},['ps.help']={0,0},['ps.status']={0,0},
    ['ps.panel']={0,1}}
local teleport_rings={['Warp Ring']=true,['Dim. Ring (Holla)']=true,
    ['Dim. Ring (Dem)']=true,['Dim. Ring (Mea)']=true}

function M.teleport_ring(name)
    return teleport_rings[name]==true
end

local action_targets={['<me>']=true,['<t>']=true,['<bt>']=true,['<st>']=true,
    ['<stpc>']=true,['<stnpc>']=true,['<stpt>']=true,['<stal>']=true}

-- Keep the registry with the trusted, self-contained reader so the app's
-- Lua worker and GearSwap validate the same IDs without any file I/O.
local addon_operations={
    ['azuresets.load']={label='Load BLU Set',command='lua c azuresets set',
        value_pattern="^[A-Za-z0-9#'_-]+$"},
    ['homepoint.warp']={label='Warp to Home Point',command='lua c homepoints warp',addon='homepoints',
        value_pattern="^[A-Za-z0-9 #'%[%]_-]+$"},
    ['checkparam.self']={label='Check Gear Stats',command='lua c checkparam'},
    ['gearswap.validate']={label='Check Sets vs Inventory',command='lua c gearswap validate'},
    ['hudtoggle.hide']={label='Hide HUD',command='lua c hudtoggle hide'},
    ['hudtoggle.show']={label='Show HUD',command='lua c hudtoggle show'},
    ['enemyhud.hide']={label='Hide Enemy HUD',command='lua c enemyhud hide'},
    ['enemyhud.show']={label='Show Enemy HUD',command='lua c enemyhud show'},
    ['xivpetbar.hide']={label='Hide Pet Bar',command='lua c xivpetbar hide'},
    ['xivpetbar.show']={label='Show Pet Bar',command='lua c xivpetbar show'},
    ['scoreboard.reset']={label='Reset Scoreboard',command='lua c scoreboard reset'},
    ['parse.pause']={label='Pause Parse',command='lua c parse pause'},
    ['parse.reset']={label='Reset Parse',command='lua c parse reset'},
    ['spellbook.current']={label='Missing Spells (current jobs)',command='lua c spellbook current'},
    ['rolltracker.luckyinfo']={label='Lucky Roll Numbers',command='lua c rolltracker luckyinfo'},
    ['vanadielnexus.scan']={label='Refresh Nexus Inventory',command='lua c vanadielnexus scan'},
    ['scoreboard.report.party']={label='Report DPS to Party (Scoreboard)',command='lua c scoreboard report p'},
    ['parse.report.party']={label='Report Parse to Party',command='lua c parse report p'},
    ['announcetarget.announce']={label='Announce Target',command='lua c announcetarget announce'},
    ['treasury.lotall']={label='Lot All',command='lua c treasury lotall'},
    ['treasury.passall']={label='Pass All',command='lua c treasury passall'},
    ['autojoin.anyone']={label='Accept Invites: Anyone',command='lua c autojoin mode blacklist'},
    ['autojoin.listonly']={label='Accept Invites: My List',command='lua c autojoin mode whitelist'},
    ['temps.buy']={label='Buy Temp Items',command='lua c temps buy'},
    ['react.facemob']={label='Face Mob',command='lua c react facemob'},
    ['react.turnaround']={label='Turn Around',command='lua c react turnaround'},
    ['react.stoprun']={label='Stop Running',command='lua c react stoprun'},
}

function M.addon_operation(args)
    if type(args)~='table' or type(args[1])~='string' then return nil end
    local operation=addon_operations[args[1]]
    if not operation then return nil end
    local value=args[2]
    for key in pairs(args) do
        if key~=1 and (key~=2 or not operation.value_pattern) then return nil end
    end
    local command=operation.command
    if operation.value_pattern then
        if type(value)~='string' or #value>40 or value:find('[;"%c]')
            or not value:match(operation.value_pattern) then return nil end
        command=command..' '..value
    end
    return command,operation.label,operation.addon or operation.command:match('^lua c (%S+)')
end

local function validate_target_character(node,context)
    if not node then return nil end
    local target=scalar(node,'string',context..'.target_character',true)
    if target~='@all' and target~='@others' and not character_name(target) then
        fail(node,context,'invalid target character')
    end
    return target
end

local function validate_typed_args(node,args_node,command,context,arity)
    arity=arity or action_arity[command]
    local args={}
    for i,value in ipairs(args_node and array(args_node,context..'.args') or {}) do
        local arg=scalar(value,'string',context..'.args',true)
        if arg:find('[;"%c]') then fail(value,context,'unsafe action argument') end
        args[i]=arg
    end
    if #args<arity[1] or #args>arity[2] then fail(args_node or node,context,'wrong number of action arguments') end
    if command=='ps.ring' and not M.teleport_ring(args[1]) then fail(args_node,context,'unsupported teleport ring') end
    if command=='follow' and not character_name(args[1]) then fail(args_node,context,'invalid follow character') end
    if not command:find('.',1,true) and command~='follow' and command~='addon' and #args==2
        and not action_targets[args[2]] and not character_name(args[2]) then
        fail(args_node,context,'invalid action target')
    end
    return args
end

local function validate_addon_args(node,body,context)
    if body.target_character then fail(body.target_character,context,'addon actions are local only') end
    local args=validate_typed_args(node,body.args,'addon',context,{1,2})
    if not M.addon_operation(args) then fail(body.args,context,'unknown or malformed addon operation '..args[1]) end
    return args
end

local function chord(key)
    -- Windower: ! Alt, ^ Ctrl, @ Win, # Apps, ~ Shift, % suppresses in chat.
    -- Deliberately bounded keys. Broaden through maintained validation when needed.
    local modifiers,name=key:match('^([!%^@#~%%]*)([a-z0-9.+*/=`-]+)$')
    if not modifiers then return false end
    local seen={}; for c in modifiers:gmatch('.') do if seen[c] then return false end; seen[c]=true end
    local normalized=''
    for _,c in ipairs({'!','^','@','#','~','%'}) do if seen[c] then normalized=normalized..c end end
    normalized=normalized..name
    if name:match('^[a-z0-9]$') then return normalized end
    if name=='-' or name=='=' or name=='`' or name:match('^numpad[0-9]$')
        or name=='numpadenter' or name=='numpad.' or name=='numpad+'
        or name=='numpad-' or name=='numpad*' or name=='numpad/' then return normalized end
    local f=tonumber(name:match('^f(%d+)$'))
    if f and f>=1 and f<=12 and name=='f'..f then return normalized end
    return ({escape=true,tab=true,enter=true,space=true,backspace=true,insert=true,delete=true,
        home=true,['end']=true,pageup=true,pagedown=true,up=true,down=true,left=true,right=true})[name] and normalized or false
end
M.normalize_chord=chord
function M.hotkeys(doc,job,commands,defaults,on_problem)
    local shared,localjob=groups(doc,'hotkeys',job)
    local out=copy(defaults or {})
    local function apply(n,context)
        local seen={}
        for key,v in pairs(map(n,context)) do
            local c=context..'.'..key
            local normalized=chord(key)
            local function resolve()
                if not normalized then fail(v,c,'unsupported key chord') end
                if seen[normalized] then fail(v,c,'duplicate equivalent key chord') end
                seen[normalized]=true; key=normalized
                local r=fields(v,{command=true,args=true,remove=true,target_character=true},c)
                if r.remove then
                    fields(v,{remove=true},c)
                    if r.remove.value~=true then fail(v,c,'remove marker must be true') end
                    out[key]=nil
                else
                    local command=scalar(required(r,'command',v,c),'string',c..'.command',true)
                    local spec=commands and commands[command]
                    local args={}
                    if command=='addon' then
                        args=validate_addon_args(v,r,c)
                    elseif action_arity[command] then
                        args=validate_typed_args(v,r.args,command,c)
                    elseif spec then
                        if spec.jobs and not spec.jobs[job] then fail(r.command,c,'unknown or inapplicable command '..command) end
                        if r.args then
                            if not spec.args then fail(r.args,c,'command takes no arguments') end
                            args=merge(r.args,spec.args,nil,c..'.args'); complete(args,spec.args,r.args,c..'.args')
                            for _,val in pairs(type(args)=='table' and args or {}) do
                                if type(val)=='string' and val:find('[;"%c]') then fail(r.args,c,'unsafe action argument') end
                            end
                        elseif spec.args then complete(nil,spec.args,v,c..'.args') end
                    else
                        fail(r.command,c,'unknown or inapplicable command '..command)
                    end
                    out[key]={command=command,args=args,target_character=validate_target_character(r.target_character,c)}
                end
            end
            if on_problem then
                local ok,problem=pcall(resolve)
                if not ok then
                    -- An invalid job override must not silently run a different shared action.
                    if normalized then out[normalized]=nil end
                    on_problem(tostring(problem))
                end
            else
                resolve()
            end
        end
    end
    apply(shared,'hotkeys.shared'); if localjob then apply(localjob,'hotkeys.jobs.'..job) end
    return out
end

function M.check_binding(binding)
    if type(binding)~='table' then return 'missing explicit profile binding' end
    if type(binding.profile_id)~='string' or not binding.profile_id:match('^[A-Za-z0-9_-]+$') then
        return 'invalid profile folder ID'
    end
    if type(binding.character)~='string' or not binding.character:match('^[A-Za-z]+$') then
        return 'invalid character name'
    end
    local server=binding.server
    if type(server)~='number' or server<1 or server>9007199254740991 or server~=math.floor(server) then
        return 'expected positive numeric server ID'
    end
    if binding.job~=nil and not job_names[binding.job] then return 'invalid job' end
end

local function version(n,context)
    local value=scalar(n,'string',context,true)
    local core,suffix=value:match('^(%d+%.%d+%.%d+)(.*)$')
    local function identifiers(part,numeric_strict)
        if part=='' or part:sub(1,1)=='.' or part:sub(-1)=='.' or part:find('..',1,true) then return false end
        for word in part:gmatch('[^.]+') do
            if not word:match('^[A-Za-z0-9-]+$')
                or (numeric_strict and word:match('^0%d+$')) then return false end
        end
        return true
    end
    local valid=core and identifiers(core,true)
    if valid and suffix~='' then
        local pre,build=suffix:match('^%-([^+]+)%+(.+)$')
        if pre then valid=identifiers(pre,true) and identifiers(build,false)
        elseif suffix:sub(1,1)=='-' then valid=identifiers(suffix:sub(2),true)
        elseif suffix:sub(1,1)=='+' then valid=identifiers(suffix:sub(2),false)
        else valid=false end
    end
    if not valid then fail(n,context,'expected semantic version') end
    return value
end

function M.profile(doc,expected)
    local t=root(doc,'profile',{schema=true,kind=true,profile_id=true,character=true,server=true,
        created_by=true,framework_version=true,jobs=true})
    local function field(key,kind)
        return scalar(required(t,key,doc.root,'profile'),kind,'profile.'..key,true)
    end
    local profile={schema=1,kind='profile',profile_id=field('profile_id','string'),
        character=field('character','string'),server=field('server','number'),created_by=field('created_by','string'),
        framework_version=version(required(t,'framework_version',doc.root,'profile'),'profile.framework_version'),jobs={}}
    local problem=M.check_binding(profile)
    if problem then fail(doc.root,'profile',problem) end
    if profile.created_by~='nexus' then fail(t.created_by,'profile.created_by','expected nexus') end
    local jobs=required(t,'jobs',doc.root,'profile')
    local values,count=array(jobs,'profile.jobs')
    if count==0 then fail(jobs,'profile.jobs','at least one job required') end
    local seen={}
    for i,n in ipairs(values) do
        local job=scalar(n,'string','profile.jobs',true)
        if not job_names[job] or seen[job] then fail(n,'profile.jobs','invalid or duplicate job '..job) end
        profile.jobs[i]=job
        seen[job]=true
    end
    if expected then
        problem=M.check_binding(expected)
        if problem then fail(doc.root,'binding',problem) end
        for _,key in ipairs({'profile_id','character','server'}) do
            if profile[key]~=expected[key] then fail(t[key],'profile.'..key,'binding mismatch') end
        end
        if expected.job and not seen[expected.job] then fail(jobs,'profile.jobs','missing bound job '..expected.job) end
    end
    return profile
end

function M.manifest(doc)
    local t=root(doc,'framework_manifest',{schema=true,kind=true,framework_version=true,reads_schema=true,
        files=true,addon_operations=true,features=true})
    local context='framework_manifest'
    local result={schema=1,kind=context,files={},reads_schema={}}
    result.framework_version=version(required(t,'framework_version',doc.root,context),context..'.framework_version')
    local schema=required(t,'reads_schema',doc.root,context)
    local values,count=array(schema,context..'.reads_schema')
    local seen={}
    if count==0 then fail(schema,context..'.reads_schema','at least one schema required') end
    for i,n in ipairs(values) do
        local value=integer(n,context..'.reads_schema')
        if value<1 or seen[value] then fail(n,context..'.reads_schema','invalid or duplicate schema') end
        seen[value]=true
        result.reads_schema[i]=value
    end
    if t.addon_operations then
        local operations_context=context..'.addon_operations'
        result.addon_operations={}
        local operations,operation_count=array(t.addon_operations,operations_context)
        local declared={}
        for i=1,operation_count do
            local operation=scalar(operations[i],'string',operations_context,true)
            if not operation:match('^[a-z][a-z0-9_.]*$') or declared[operation] then
                fail(operations[i],operations_context,'invalid or duplicate addon operation')
            end
            declared[operation]=true
            result.addon_operations[i]=operation
        end
    end
    if t.features then
        result.features={}
        local names=array(t.features,context..'.features')
        local declared={}
        for i,n in ipairs(names) do
            local name=scalar(n,'string',context..'.features',true)
            if not name:match('^[a-z][a-z0-9_]*$') or declared[name] then
                fail(n,context..'.features','invalid or duplicate feature')
            end
            declared[name]=true
            result.features[i]=name
        end
    end
    local files=required(t,'files',doc.root,context)
    local file_map=map(files,context..'.files')
    if not next(file_map) then fail(files,context..'.files','at least one payload required') end
    seen={}
    for name,n in pairs(file_map) do
        local lower=name:lower()
        if not name:match('^[A-Za-z0-9_./-]+$') or name:sub(1,1)=='/' or name:sub(-1)=='/'
            or name:find('//',1,true) or lower=='manifest.lua' or seen[lower] then
            fail(n,context..'.files','invalid or duplicate payload path '..name)
        end
        for component in name:gmatch('[^/]+') do
            local stem=component:lower():match('^[^.]*')
            if component:sub(-1)=='.' or stem=='con' or stem=='prn' or stem=='aux' or stem=='nul'
                or stem:match('^com[0-9]$') or stem:match('^lpt[0-9]$') then
                fail(n,context..'.files','invalid payload path '..name)
            end
        end
        local hash=scalar(n,'string',context..'.files.'..name,true)
        if #hash~=64 or not hash:match('^[a-fA-F0-9]+$') then fail(n,context..'.files.'..name,'expected SHA-256') end
        result.files[name]=hash:lower()
        seen[lower]=true
    end
    return result
end

function M.profile_document(sources,expected)
    if type(sources['Profile.lua'])~='string' then error('Profile.lua: missing required profile file',0) end
    return M.profile(M.parse(sources['Profile.lua'],'Profile.lua'),expected)
end

local function document(sources,name,overrides)
    if type(sources[name])~='string' then error(name..': missing required profile file',0) end
    return M.parse(sources[name],name,overrides)
end

function M.prepare_job(sources,job,options,catalog,shared)
    local settings=shared and shared.settings or document(sources,'Settings.lua',options.limits)
    local hotkeys=shared and shared.hotkeys or document(sources,'Hotkeys.lua',options.limits)
    local stale=not shared and validate_job_settings(settings,options.profile) or nil
    if not shared and options.profile and options.job_options then
        local _,_,entries=groups(settings,'settings')
        for _,code in ipairs(options.profile.jobs) do
            if code~=job and entries[code] then framework_settings(settings,code,options.job_options(code)) end
        end
    end
    catalog=catalog or M.catalog(document(sources,'Equipment.lua',options.limits))
    local sets=document(sources,'Sets/'..job..'.lua',options.limits)
    local resolved=M.resolve(sets,catalog,{job=job,empty=options.empty,validate_item=options.validate_item})
    return {resolved=resolved,settings=framework_settings(settings,job,options),stale_settings_jobs=stale,
        hotkeys=M.hotkeys(hotkeys,job,options.commands,options.hotkeys,options.hotkey_problem)}
end

-- Look up only declared definitions and aliases. Namespace tables carry no gear.
function M.path_index(resolved)
    local index={}
    for id,definition in pairs(resolved.paths) do index[pathkey(definition.path)]=id end
    for _,alias in ipairs(resolved.aliases) do index[pathkey(alias.path)]=alias.id end
    return function(path) return index[pathkey(path)] end
end

local function insertion(node)
    if not node then return nil end
    local tail=node.tail or {}
    return {table_span=node.span,after=tail.after or node.span.start+1,
        separator=tail.separator,trailing_separator=tail.trailing or false,empty=not node.tail}
end

local function setting_targets(doc,profile)
    local body=doc.root.value
    local function scalars(node)
        local out={}
        for key,value in pairs(node and node.value or {}) do
            if type(value.value)~='table' or value.shape=='array' or key=='items' then
                out[key]=value.span
            else
                out[key]=scalars(value)
            end
        end
        return out
    end
    local function group(node)
        local values=node and node.value or {}
        local result={table=insertion(node),features=scalars(values.features),protections=scalars(values.protections),
            features_table=insertion(values.features),feature_tables={},feature_list_tables={},feature_map_tables={}}
        local controls=values.controls
        if controls then
            result.controls_span=controls.span
            result.controls_entry_span=node.entries.controls
            if type(controls.value)=='table' then
                result.controls_table=insertion(controls)
                result.enabled_span=controls.value.enabled and controls.value.enabled.span
            end
        end
        local macro_maps={blu='spellset_macros',smn='avatar_macros'}
        for key,feature in pairs(type(values.features and values.features.value)=='table' and values.features.value or {}) do
            if type(feature.value)=='table' then
                result.feature_tables[key]=insertion(feature)
                local lists={no_swap_gear='items',enchantment='allowed_items',aftermath='weapon_ids',
                    sam='proc_weapon_ids',run='ignore_sird',bst='always_swap_moves'}
                local name=lists[key]
                local list=name and feature.value[name]
                if list then
                    result.features[key][name]=list.span
                    result.feature_list_tables[key]={[name]=insertion(list)}
                    if key=='no_swap_gear' then result.no_swap_items_table=insertion(list) end
                end
                local map_name=macro_maps[key]
                local map_node=map_name and feature.value[map_name]
                if map_node and type(map_node.value)=='table' then
                    local entries={}
                    for entry_key,entry_value in pairs(map_node.value) do
                        entries[entry_key]={value_span=entry_value.span,entry_span=map_node.entries[entry_key]}
                    end
                    result.feature_map_tables[key]={[map_name]={table=insertion(map_node),
                        entry_span=feature.entries[map_name],entries=entries}}
                end
            end
        end
        return result
    end
    local shared=group(body.shared)
    local out={shared=shared,jobs={},jobs_table=insertion(body.jobs),root_table=insertion(doc.root)}
    for _,job in ipairs(profile.jobs) do
        local node=body.jobs and body.jobs.value[job]
        local dto=group(node)
        if node then
            local values=node.value
            local modes=values.default_modes
            dto.default_modes_table=insertion(modes)
            dto.default_modes={}
            for mode,value in pairs(modes and modes.value or {}) do
                dto.default_modes[mode]={value_span=value.span,entry_span=modes.entries[mode]}
            end
            for _,field in ipairs{'custom_modes','removed_custom_modes'} do
                local map_node=values[field]
                dto[field..'_table']=insertion(map_node)
                dto[field]={}
                for family,list in pairs(map_node and map_node.value or {}) do
                    dto[field][family]={value_span=list.span}
                end
            end
            local macros=values.macros
            dto.lockstyle_span=values.lockstyle and values.lockstyle.span
            dto.lockstyle_entry_span=node.entries.lockstyle
            dto.macros_span=macros and macros.span
            dto.macros_entry_span=node.entries.macros
            dto.macros_table=insertion(macros)
            if macros and macros.value.subjobs then
                local subjobs=macros.value.subjobs
                dto.subjobs_table=insertion(subjobs)
                dto.subjobs={}
                for sub,entry in pairs(subjobs.value) do
                    dto.subjobs[sub]={value_span=entry.span,entry_span=subjobs.entries[sub]}
                end
            end
        end
        out.jobs[job]=dto
    end
    return out
end

local universal_destinations={
    {path={'idle','Town'},family='status',variant='Town'},
    {path={'utility','Kiting'},family='utility'},
    {path={'utility','SleepWakeUp'},family='utility'},
    {path={'utility','PhalanxReceived'},family='utility'},
    {path={'utility','RefreshReceived'},family='utility'},
    {path={'utility','CursnaReceived'},family='utility'},
    {path={'utility','CureReceived'},family='utility'},
    {path={'utility','Sheltered'},family='utility'},
    {path={'utility','TH'},family='utility',sparse=true},
    {path={'utility','Weakness'},family='utility',sparse=true},
    {path={'utility','CP'},family='utility',sparse=true},
    {path={'overlay','Hachirin'},family='overlay'},
    {path={'overlay','Orpheus'},family='overlay'},
    {path={'overlay','MaxTP'},family='overlay'},
    {path={'overlay','Lugra'},family='overlay'},
    {path={'overlay','Fotia'},family='overlay'},
}

local function project_job(candidate,config,job)
    local custom=candidate.settings.custom_modes or {}
    local removed=candidate.settings.removed_custom_modes or {}
    local builtins,defaults=M.modes(job,config)
    local order=M.modes(job,config,custom)
    local schema,settings=job_features(job)
    local resolved=candidate.resolved
    local out={definitions={},aliases={},edit_targets={},layers={},destinations={},
        sets_table=insertion(resolved.definitions_node),mode_order=order,mode_defaults=defaults,
        custom_modes=custom,removed_custom_modes=removed,custom_mode_destinations={},
        default_modes=candidate.settings.default_modes or {},settings_schema=describe(record(schema),settings,'features',job)}
    local layered_actions=config.layered_actions
    local lookup=M.path_index(resolved)
    local declared={}
    local function add_destination(route)
        local key=pathkey(route.path)
        assert(not declared[key],'duplicate maintained destination '..key)
        declared[key]=true
        local id=lookup(route.path)
        out.destinations[#out.destinations+1]={path=route.path,family=route.family,variant=route.variant,
            definition_id=id,canonical_path=id and resolved.paths[id].path,
            sparse=(route.sparse or route.family=='overlay' or route.family=='utility' or route.path[1]=='buff') or nil}
    end
    for _,route in ipairs(config.destinations or {}) do add_destination(route) end
    for _,route in ipairs(universal_destinations) do
        if not declared[pathkey(route.path)] then add_destination(route) end
    end
    local families={}
    for family in pairs(order) do families[#families+1]=family end
    table.sort(families)
    local function mode_destination(family,value,state)
        local path=M.mode_destination(family,value)
        if not declared[pathkey(path)] then
            local kind=family=='WS' and 'ws' or family=='Casting' and 'action'
                or mode_paths[family] and 'status' or 'utility'
            add_destination({path=path,family=kind,variant=value})
        end
        if state then
            out.custom_mode_destinations[#out.custom_mode_destinations+1]={
                family=family,value=value,state=state,path=path,definition_id=lookup(path)}
        end
    end
    local extras=extra_modes(job)
    for _,family in ipairs(families) do
        for _,value in ipairs(extras[family] or {}) do
            if M.extra_mode(job,family,value,nil,config) then mode_destination(family,value) end
        end
        for _,value in ipairs(custom[family] or {}) do mode_destination(family,value,'custom') end
        for _,value in ipairs(removed[family] or {}) do mode_destination(family,value,'removed') end
    end
    local function variant(path,family)
        if not declared[pathkey(path)] then add_destination({path=path,family=family,sparse=true}) end
    end
    for _,phase in ipairs({'engaged','idle'}) do
        for _,level in ipairs({'AM1','AM2','AM3'}) do
            variant({phase,'Aftermath',level},'status')
        end
    end
    if job=='RNG' or job=='COR' then
        for _,level in ipairs({'AM1','AM2','AM3'}) do variant({'midcast','RA','Aftermath',level},'action') end
    end
    if dw_jobs[job] then
        for _,tier in ipairs({'DW0','DW15','DW30','DW35','DWCap'}) do variant({'engaged','DW',tier},'status') end
    end
    local weapons={}
    local function weapon(path)
        if #path==2 and path[1]=='weapons' and type(path[2])=='string' and not declared[pathkey(path)] then
            weapons[#weapons+1]=path
        end
    end
    for _,definition in pairs(resolved.paths) do weapon(definition.path) end
    for _,alias in ipairs(resolved.aliases) do weapon(alias.path) end
    table.sort(weapons,function(a,b) return a[2]<b[2] end)
    for _,path in ipairs(weapons) do add_destination({path=path,family='weapon_set'}) end
    if layered_actions then
        for i,action in ipairs(layered_actions) do
            local ids={}
            for _,path in ipairs(action.paths) do
                local id=lookup(path)
                if id then ids[#ids+1]=id end
            end
            out.layers[i]={action=action.action,definition_ids=ids}
        end
    end
    for _,alias in ipairs(resolved.aliases) do
        out.aliases[#out.aliases+1]={path=alias.path,definition_id=alias.id,span=alias.node.span}
    end
    table.sort(out.aliases,function(a,b) return pathkey(a.path)<pathkey(b.path) end)
    for id,definition in pairs(resolved.paths) do
        local result=resolved.definitions[id]
        local display={path=definition.path,bases={},slots={},subjobs=result.subjobs}
        out.definitions[id]=display
        for i,base in ipairs(definition.bases) do display.bases[i]=base.id end
        local edits={slots={},slots_table=insertion(definition.node.value.slots)}
        if definition.node.value.bases then
            edits.bases_span=definition.node.entries.bases
            if not edits.slots_table then edits.slots_table_create=insertion(definition.node) end
        end
        out.edit_targets[id]=edits
        for slot,node in pairs(definition.slots) do
            edits.slots[slot]={value_span=node.span,
                record_id=type(node.value)=='table' and node.value.ref and node.value.ref.value or nil}
        end
        for slot in pairs(slots) do
            if slots[slot]==slot then
                local source=result.provenance[slot]
                local item=result.equipment[slot]
                local entry={state='not_specified'}
                if source then
                    entry.origin=source.defining_set==id and 'local' or 'inherited'
                    entry.state=source.omitted and 'omitted' or source.empty and 'unequip'
                        or (entry.origin=='local' and 'set_here' or 'inherited')
                    entry.provenance=source
                    if not source.omitted and not source.empty then
                        entry.item=type(item)=='string' and {name=item} or item
                    end
                end
                display.slots[slot]=entry
            end
        end
    end
    return out
end

local function project_catalog(doc,catalog)
    local items=doc.root.value.items
    local out={items_table=insertion(items),records={}}
    for id,record in pairs(catalog) do
        local node=items.value[id]
        local result={label=record.label,item=record.item,span=record.span,fields={}}
        for _,key in ipairs({'name','augments','bag','priority'}) do
            if node.value[key] then result.fields[key]=node.value[key].span end
        end
        out.records[id]=result
    end
    return out
end

-- SHA-256 (FIPS 180-4) uses LuaJIT/LuaCore's 32-bit bit operations, no native modules.
local sha_constants={
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2,
}

local function sha256(bytes)
    local band,bxor,rshift,ror,tobit=bit.band,bit.bxor,bit.rshift,bit.ror,bit.tobit
    local length=#bytes*8 -- profile reads are bounded well below 2^32 bits
    bytes=bytes..'\128'..string.rep('\0',(55-#bytes)%64)..'\0\0\0\0'
        ..string.char(rshift(length,24),band(rshift(length,16),255),band(rshift(length,8),255),band(length,255))
    local hash={0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19}
    local words={}
    for offset=1,#bytes,64 do
        for i=1,16 do
            local start=offset+(i-1)*4
            local a,b,c,d=bytes:byte(start,start+3)
            words[i]=tobit(((a*256+b)*256+c)*256+d)
        end
        for i=17,64 do
            local x,y=words[i-15],words[i-2]
            local s0=bxor(ror(x,7),ror(x,18),rshift(x,3))
            local s1=bxor(ror(y,17),ror(y,19),rshift(y,10))
            words[i]=tobit(words[i-16]+s0+words[i-7]+s1)
        end
        local a,b,c,d,e,f,g,h=unpack(hash)
        for i=1,64 do
            local choice=bxor(g,band(e,bxor(f,g)))
            local majority=bxor(band(a,b),band(c,bxor(a,b)))
            local t1=h+bxor(ror(e,6),ror(e,11),ror(e,25))+choice+sha_constants[i]+words[i]
            local t2=bxor(ror(a,2),ror(a,13),ror(a,22))+majority
            a,b,c,d,e,f,g,h=tobit(t1+t2),a,b,c,tobit(d+t1),e,f,g
        end
        local block={a,b,c,d,e,f,g,h}
        for i=1,8 do hash[i]=tobit(hash[i]+block[i]) end
    end
    local hex={}
    for i=1,8 do hex[i]=string.format('%08x',hash[i]%4294967296) end
    return table.concat(hex)
end

function M.revision_inputs(job)
    assert(job_names[job],'unsupported revision job')
    return {'Controls.lua','Equipment.lua','Hotkeys.lua','Profile.lua','Sets/'..job..'.lua','Settings.lua'}
end

function M.revision(sources,job)
    local lines={}
    for i,name in ipairs(M.revision_inputs(job)) do
        local bytes=sources[name]
        lines[i]=name..'\t'..(bytes and 'present\t'..sha256(bytes) or 'absent\t-')..'\n'
    end
    return 'ps-rev-1:'..sha256(table.concat(lines))
end

local function control_action(node,context)
    local body=fields(node,{command=true,args=true,label=true,remove=true,target_character=true},context)
    if body.remove then
        fields(node,{remove=true},context)
        if body.remove.value~=true then fail(body.remove,context,'remove marker must be true') end
        return {remove=true}
    end
    local command=scalar(required(body,'command',node,context),'string',context..'.command',true)
    local arity=action_arity[command]
    if command~='addon' and not arity then fail(body.command,context,'unsupported action '..command) end
    local args=command=='addon' and validate_addon_args(node,body,context)
        or validate_typed_args(node,body.args,command,context,arity)
    local target=validate_target_character(body.target_character,context)
    return {command=command,args=args,target_character=target,
        label=body.label and scalar(body.label,'string',context..'.label',true)}
end

local control_page_fields={M1=true,M2=true,M3=true}
local named_control_page_fields={M1=true,M2=true,M3=true,pages=true}

local function control_page_names(node,context)
    local names={}
    for page,value in pairs(fields(node,control_page_fields,context)) do
        local path=context..'.'..page
        local name=scalar(value,'string',path,true)
        if #name>12 or name:find('[^ -~]') or name:find('[;"\\]') then
            fail(value,path,'expected 1-12 printable ASCII characters without semicolon, double quote or backslash')
        end
        names[page]={name=name,value_span=value.span,entry_span=node.entries[page]}
    end
    return names
end

local function control_pages(node,context,allow_names)
    local out={pages={},table=insertion(node)}
    if not node then return out end
    local body=fields(node,allow_names and named_control_page_fields or control_page_fields,context)
    if body.pages then
        out.page_names=control_page_names(body.pages,context..'.pages')
        out.page_names_table=insertion(body.pages)
        out.page_names_entry_span=node.entries.pages
    end
    for _,page in ipairs({'M1','M2','M3'}) do
        local value=body[page]
        if value then
            local page_context=context..'.'..page
            if type(value.value)~='table' then fail(value,page_context,'expected key table') end
            local keys={}
            for index,key in pairs(value.value) do
                if type(index)~='number' or index<1 or index>22 then fail(key,page_context,'key must be 1–22') end
                keys[index]={action=control_action(key,page_context..'['..index..']'),
                    value_span=key.span,entry_span=value.entries[index]}
            end
            out.pages[page]={keys=keys,table=insertion(value)}
        end
    end
    return out
end

function M.controls(doc)
    local body=root(doc,'controls',{kind=true,schema=true,shared=true,jobs=true})
    local out={shared=control_pages(body.shared,'controls.shared',true),jobs={},jobs_table=insertion(body.jobs),
        root_table=insertion(doc.root)}
    for job,node in pairs(body.jobs and map(body.jobs,'controls.jobs') or {}) do
        local context='controls.jobs.'..job
        if not job_names[job] then fail(node,context,'invalid main job') end
        local group=fields(node,{all=true,subjobs=true,pets=true},context)
        local result={all=control_pages(group.all,context..'.all',true),subjobs={},table=insertion(node),
            subjobs_table=insertion(group.subjobs)}
        for sub,subnode in pairs(group.subjobs and map(group.subjobs,context..'.subjobs') or {}) do
            if not job_names[sub] then fail(subnode,context,'invalid subjob '..sub) end
            result.subjobs[sub]=control_pages(subnode,context..'.subjobs.'..sub)
        end
        if group.pets then
            result.pets={}
            local seen={}
            for pet,petnode in pairs(map(group.pets,context..'.pets')) do
                if type(pet)~='string' or #pet==0 or #pet>32 or pet:find('[^ -~]')
                    or pet:match('^ ') or pet:match(' $') then
                    fail(petnode,context..'.pets','invalid pet name '..tostring(pet))
                end
                local name=pet:lower()
                if seen[name] then fail(petnode,context..'.pets','duplicate pet name '..pet) end
                seen[name]=true
                result.pets[pet]=control_pages(petnode,context..'.pets.'..pet)
            end
        end
        out.jobs[job]=result
    end
    return out
end

-- The worker supplies maintained options per job. Player source is always data.
-- Collection types are determined by response v2, including empty Lua tables.
local function controls_enabled(setting)
    return setting==true or (type(setting)=='table' and setting.enabled==true)
end

-- One hotkey this reader doesn't accept (often a command from a newer framework) is skipped with a warning,
-- as the game runtime does, instead of refusing the whole profile. Shared hotkeys are checked once per job,
-- so the same problem is reported once.
local function hotkey_warning_collector()
    local warnings,seen={},{}
    local function add(problem)
        if seen[problem] then return end
        seen[problem]=true
        local file,line,column,detail=problem:match('^([^:]+):(%d+):(%d+): (.*)$')
        warnings[#warnings+1]={severity='warning',file=file or 'Hotkeys.lua',line=tonumber(line),
            column=tonumber(column),message=detail or problem}
    end
    return add,warnings
end

function M.read_profile(sources,job_options,expected)
    local hotkey_problem,hotkey_warnings=hotkey_warning_collector()
    local ok,result=pcall(function()
        local profile=M.profile_document(sources,expected)
        local equipment=document(sources,'Equipment.lua')
        local catalog=M.catalog(equipment)
        local shared={settings=document(sources,'Settings.lua'),hotkeys=document(sources,'Hotkeys.lua')}
        local stale=validate_job_settings(shared.settings,profile)
        local jobs={}
        local controls=sources['Controls.lua'] and M.controls(document(sources,'Controls.lua'))
        for _,job in ipairs(profile.jobs) do
            local config=job_options[job]
            if not config then error('Profile.lua: unsupported profile job '..job,0) end
            local options={settings_schema=config.settings_schema,defaults=config.defaults,commands=config.commands,
                hotkeys=config.hotkeys,validate_item=config.validate_item,empty={},mode_order=config.mode_order,
                hotkey_problem=hotkey_problem}
            local candidate=M.prepare_job(sources,job,options,catalog,shared)
            jobs[job]=project_job(candidate,config,job)
            jobs[job].revision=M.revision(sources,job)
            jobs[job].protections=candidate.settings.protections
            jobs[job].features=candidate.settings.features
            jobs[job].lockstyle=candidate.settings.lockstyle
            jobs[job].macros=candidate.settings.macros
            jobs[job].controls_enabled=controls_enabled(candidate.settings.controls)
        end
        local catalog_projection=project_catalog(equipment,catalog)
        local shared_options=job_options[profile.jobs[1]]
        local fallback=framework_settings(shared.settings,'',shared_options)
        local schema=describe(feature_schema,feature_defaults,'features')
        for _,entry in ipairs(describe(protection_schema,protection_defaults,'protections')) do schema[#schema+1]=entry end
        schema[#schema+1]={path={'protections','buff_cancel','monomi'},kind='bool',default=false}
        return {profile=profile,jobs=jobs,catalog=catalog_projection,equipment={items_table=catalog_projection.items_table},
            protections=fallback.protections,features=fallback.features,settings_schema=schema,
            controls_enabled=controls_enabled(fallback.controls),
            stale_settings_jobs=#stale>0 and stale or nil,
            settings_edit_targets=setting_targets(shared.settings,profile),controls=controls}
    end)
    if not ok then
        local message=tostring(result)
        local file,line,column,detail=message:match('^([^:]+):(%d+):(%d+): (.*)$')
        if not file then file,detail=message:match('^([^:]+%.lua): (.*)$') end
        return {response_version=2,ok=false,diagnostics={{file=file,line=tonumber(line),
            column=tonumber(column),message=detail or message}}}
    end
    result.response_version=2
    result.ok=true
    result.diagnostics=hotkey_warnings
    return result
end

return M
