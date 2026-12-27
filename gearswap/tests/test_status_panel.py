from conftest import PAYLOAD


def test_status_panel_is_event_driven_and_inventory_is_throttled(lua, tmp_path):
    lua.globals().module = lua.execute((PAYLOAD / 'modules/status_panel.lua').read_bytes())
    lua.globals().job = lua.execute((PAYLOAD / 'jobs/NIN.lua').read_bytes())
    lua.globals().folder = tmp_path.as_posix().encode()
    lua.execute(b"""
        now,created,drawn,reads=0,0,0,0
        pending,events,buffs,logged={},{},{},{}
        bags={[0]={{id=1179,count=11},{id=2972,count=10},{id=2971,count=3}},
            [5]={{id=5314,count=2},{id=5867,count=1}}, [6]={{id=5868,count=4}},
            [7]={{id=5869,count=2}}, [8]={{id=5869,count=99}}}
        layer={}
        for _,method in ipairs{'panel','header','image','rounded','finish','catch_clicks','hide','destroy'} do
            layer[method]=function() end
        end
        function layer:begin() drawn=drawn+1; logged={} end
        function layer:text(x,y,label,...) logged[#logged+1]=label end
        theme={track={},text={},muted={},edge={}}
        env={windower={ffxi={get_items=function(bag) reads=reads+1; return bags[bag] end}},
            buffactive=buffs}
        route={modes={Engaged='StoreTP',Idle='Normal',TH='Tag',CP='Off',Proc='Off'},
            mode_order={Engaged={'Normal','StoreTP'},Idle={'Normal'},CP={'Off','On'},Proc={'Off','On'}},
            mode_defaults={Engaged='Normal',Idle='Normal',TH='None',CP='Off',Proc='Off'},tier={}}
        candidate={settings={default_modes={Engaged='StoreTP'},features={nin={tool_warning=10}}}}
        local function observe(event,callback)
            events[event]=callback
            return function() events[event]=nil end
        end
        local function schedule(callback,delay)
            pending[#pending+1]={callback,now+delay}
        end
        function advance(time)
            now=time
            local old=pending; pending={}
            for _,p in ipairs(old) do
                if p[2]<=now then p[1]() else pending[#pending+1]=p end
            end
        end
        local function contains(value)
            for _,label in ipairs(logged) do if label==value then return true end end
        end
        player={sub='WAR'}
        panel=module.new(env,{job='NIN',server=123,character='Fictional'},job,route,observe,
            function() return now end,error,folder,nil,
            {schedule=schedule,renderer=function() created=created+1; return layer,{nexus=theme} end})
        panel.start(candidate,player)
        events['add item'](0)
        advance(5)
        assert(created==0 and drawn==0 and reads==0 and #pending==0)
        panel.command('on')
        assert(created==1 and drawn==1 and reads==4)
        assert(contains('TH Tag') and not contains('CP') and not contains('Proc'))
        assert(contains('Inoshishinofuda') and contains('Spare toolbags') and contains('9'))
        local rows,chips=module.mode_rows(route.modes,route.mode_order,route.mode_defaults,
            candidate.settings.default_modes,false)
        assert(rows[1].value=='StoreTP' and not rows[1].highlight and chips[1].highlight)
        advance(10)
        assert(drawn==1 and reads==4 and #pending==0)
        panel.change(candidate,player)
        advance(10.1)
        assert(drawn==1 and reads==4)
        route.modes.Engaged='Normal'
        panel.change(candidate,player)
        advance(10.2)
        assert(drawn==2 and reads==4)
        route.weapon='Example Weapon'
        player={sub='DNC'}
        panel.change(candidate,player)
        advance(10.3)
        assert(drawn==3 and contains('NIN / DNC') and contains('Example Weapon'))
        buffs[445]=true
        panel.change(candidate,player)
        advance(10.4)
        assert(drawn==4 and reads==4)
        bags[0][1].count=12
        events['add item'](0)
        advance(10.5)
        assert(drawn==5 and reads==8)
        bags[0][1].count=13
        events['remove item'](0)
        events['add item'](0)
        advance(10.75)
        assert(drawn==5 and reads==8)
        advance(11.6)
        assert(drawn==6 and reads==12 and contains('13'))
        events['unhandled command']('nexus_overlay','clean_screen','on')
        panel.change(candidate,player)
        advance(12)
        assert(drawn==6 and reads==12)
        events['unhandled command']('nexus_overlay','clean_screen','off')
        assert(drawn==7)
        panel.command('off')
        events['add item'](0)
        advance(15)
        assert(drawn==7 and reads==12)
        panel.stop()
        panel.start(candidate,player)
        assert(created==1 and reads==12)
    """)


def test_nin_tool_rows_tones_and_shadow_count(lua):
    job = lua.execute((PAYLOAD / 'jobs/NIN.lua').read_bytes())
    ctx = lua.eval(b"""{
        settings={features={nin={tool_warning=10}}},buffs={[446]=true},
        count_inventory=function(count)
            return count(function(bag)
                if bag==0 then return {{id=1179,count=11},{id=2972,count=10},{id=2971,count=1}} end
                return {}
            end)
        end}""")
    lines = job[b'status_lines'](ctx)
    assert [(r[b'label'], r[b'value'], r[b'tone']) for r in lines.values()] == [
        (b'Shihei', 11, b'normal'), (b'Shikanofuda', 10, b'warn'), (b'Chonofuda', 0, b'bad'),
        (b'Inoshishinofuda', 1, b'warn'), (b'Spare toolbags', 0, b'normal'), (b'Shadows', b'4+', b'normal'),
    ]


def test_chip_words_sit_in_the_middle_of_boxes_that_clear_the_row_above(lua):
    lua.globals().module = lua.execute((PAYLOAD / 'modules/status_panel.lua').read_bytes())
    draw = lua.execute(b"""
        return function(size)
            local boxes,words,last={},{},nil
            local layer={}
            for _,method in ipairs{'begin','panel','header','image','finish','catch_clicks','hide','destroy'} do
                layer[method]=function() end
            end
            function layer:rounded(x,y,w,h,rgb,alpha,mask,radius,edge)
                if edge then boxes[#boxes+1]={x=x,y=y,w=w,h=h} end
            end
            function layer:text(x,y,label,points,rgb,bold,room,right,stroke,style)
                if label=='SleepMode' then last=y end
                if label=='TH Fulltime' or label=='Kiting' then
                    words[#words+1]={x=x,y=y,center=style.center_x}
                end
            end
            local theme={track={},text={},muted={},edge={}}
            local file='panel,1,nexus,'..size..',0,0,1|panelfont,Segoe UI'
            local open=io.open
            io.open=function(path,mode)
                if path:find('small%-addons') then
                    return {read=function() return file end,close=function() return true end}
                end
            end
            local route={modes={SleepMode='Normal',TH='Fulltime'},mode_order={},mode_defaults={},tier={kiting=true}}
            local panel=module.new({windower={}},{job='RDM',server=1,character='Fictional'},{},route,
                function() return function() end end,function() return 0 end,error,nil,'root/',
                {schedule=function() end,renderer=function() return layer,{nexus=theme} end})
            panel.start({settings={}},{sub='NIN'})
            io.open=open
            return boxes,words,last
        end
    """)
    for size in (54, 77, 100, 150, 200):
        boxes, words, last = draw(size)
        assert len(boxes) == len(words) == 2
        scale = size / 100
        points = int(9 * scale + .5)
        for i in (1, 2):
            box, word = boxes[i], words[i]
            assert word[b'center'] and abs(word[b'x'] - (box[b'x'] + box[b'w'] / 2)) < .01
            assert abs(word[b'y'] + points * 1.31 - (box[b'y'] + box[b'h'] / 2)) < .01
            # The tail of a "p" ends about 2.1 font sizes below where its text is placed.
            assert box[b'y'] >= last + int(10 * scale + .5) * 2.1
