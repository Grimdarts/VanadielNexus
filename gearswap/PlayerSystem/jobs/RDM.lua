-- Slice 1 uses Windower's stable magic spell IDs, scoped to magic actions.
local M={id=5}
local light_element=6
local cures={[1]=true,[2]=true,[3]=true,[4]=true,[5]=true,[6]=true}

local fast_cast={{'precast','FC'}}
local cure={{'midcast','Cure'}}
local cure_light={{'midcast','Cure'},{'midcast','Cure','LightDayWeather'}}
local idle={{'idle'}}
local engaged={{'engaged'}}

M.options={
    settings_schema={type='map',fields={}},
    defaults={},
    commands={['ps.help']={},['ps.status']={}},
    layered_actions={{action='cure_light_day_weather',paths=cure_light}},
}

function M.action_paths(phase,spell,day_element,weather_element)
    if not spell or spell.action_type~='Magic' then return end
    if phase=='precast' then return fast_cast end
    if cures[spell.id] then
        if day_element==light_element or weather_element==light_element then return cure_light end
        return cure
    end
end

function M.status_paths(status)
    if status==0 or status=='Idle' then return idle end
    if status==1 or status=='Engaged' then return engaged end
end

return M
