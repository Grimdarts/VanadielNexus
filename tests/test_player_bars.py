from pathlib import Path
import xml.etree.ElementTree as ET

import pytest


ROOT = Path(__file__).resolve().parents[1] / "vanadiel_nexus/resources/nexus_overlay"


@pytest.fixture
def lua():
    lua = pytest.importorskip("lupa.lua51").LuaRuntime()
    lua.globals().root = ROOT.as_posix() + "/"
    lua.execute("""
        Settings = assert(loadfile(root .. 'player_settings.lua'))()
        View = assert(loadfile(root .. 'player_view.lua'))()
        State = assert(loadfile(root .. 'player_state.lua'))()
    """)
    return lua


@pytest.mark.parametrize("case", ["global", "character", "broken", "missing"])
def test_first_use_keeps_legacy_choices(lua, tmp_path, case):
    player = tmp_path / "addons/xivbar/data/settings.xml"
    pet = tmp_path / "addons/XIVPetBar/data/settings.xml"
    nexus = tmp_path / "nexus"
    nexus.mkdir()
    default = """<global><Bars><OffsetX>22</OffsetX><OffsetY>-15</OffsetY></Bars>
        <Theme><Name>ffxi</Name><Compact>true</Compact><DimTpBar>false</DimTpBar>
        <Bar><Compact><Width>105</Width></Compact></Bar></Theme>
        <Texts><Size>18</Size><Color><Red>77</Red></Color></Texts></global>"""
    override = """<dawn><Theme><Name>ffxiv-legacy</Name></Theme>
        <Bars><OffsetY>-30</OffsetY></Bars></dawn>"""
    if case != "missing":
        for file in (player, pet):
            file.parent.mkdir(parents=True)
        player.write_text({"global": f"<settings>{default}</settings>",
                           "character": f"<settings>{default}{override}</settings>",
                           "broken": f"<settings>{default}"}[case])
        pet.write_text("<settings><global><Theme>ffxiv</Theme><Compact>false</Compact>"
                       "<Scale>1.25</Scale><OffsetX>9</OffsetX></global></settings>")
    original = {p: p.read_bytes() for p in (player, pet) if p.exists()}

    def parse_xml(text):
        def element(node):
            children = ([{"type": "text", "value": node.text.strip()}]
                        if node.text and node.text.strip() else [])
            children.extend(element(child) for child in node)
            return {"name": node.tag, "type": "tag", "children": children}

        try:
            return lua.table_from(element(ET.fromstring(text)), recursive=True)
        except ET.ParseError:
            return None

    args = (nexus.as_posix()+"/", (tmp_path/"addons").as_posix()+"/", "Dawn",
            lua.table_from({"parse": parse_xml}), lambda p: Path(p).is_dir(), lambda _: None)
    settings = lua.globals().Settings.load(*args)
    assert settings.look == {"global": "ffxi", "character": "ffxiv-legacy",
                             "broken": "ffxiv", "missing": "framed"}[case]
    if case in ("global", "character"):
        assert settings.compact and settings.x == 22 and not settings.dim
        assert settings.y == (-30 if case == "character" else -15)
        assert settings.size == 18 and settings.color[1] == 77
        assert settings.pet_look == "ffxiv" and not settings.pet_compact
        assert settings.pet_size == 1.25 and settings.pet_x == 9
        assert lua.globals().Settings.geometry(settings, True, False)[1] == 105
    assert {p: p.read_bytes() for p in original} == original
    assert lua.globals().Settings.load(*args).look == settings.look


@pytest.mark.parametrize("look", ["framed", "open", "wide", "ffxiv", "ffxi", "ffxiv-legacy"])
@pytest.mark.parametrize("compact", [False, True])
def test_player_and_geo_drawn_in_every_size(lua, look, compact):
    lua.globals().look, lua.globals().compact = look, compact
    lua.execute("""
        local values, paths = {}, {}
        local pieces = setmetatable({art='art/',alpha=238},{__index=function() return function() end end})
        function pieces:text(_,_,value) values[#values+1]=value end
        function pieces:image(_,_,_,_,_,_,path) if path then paths[#paths+1]=path end end
        local theme = {text={},muted={},outline={},edge={},panel={},header={}}
        local legacy = {full={}, compact_bar={}, font='Segoe UI', text_alpha=255, stroke_width=1,
            stroke_alpha=220,color={},stroke={},full_tp={},size=14,pet_name_size=11,text_offset=0,dim=true}
        View.draw(pieces,{hp=1800,hpp=21,mp=150,mpp=14,tp=1200}, 0,0,theme,1.3,0,look,compact,
            legacy,Settings.geometry,false)
        assert(table.concat(values,' ') :find('1200',1,true))
        if Settings.classic[look] then
            assert(paths[1] == 'art/classic/'..look..'/'..(compact and 'bar_compact.png' or 'bar_bg.png'))
        end
        values={}
        View.draw(pieces,{name='Luopan',job='GEO',hpp=76,mpp=30,tp=2100},0,0,theme,1.3,0,look,compact,
            legacy,Settings.geometry,true)
        local result=table.concat(values,' ')
        assert(result:find('76%',1,true) and not result:find('2100',1,true) and not result:find('30%',1,true))
    """)


@pytest.mark.parametrize(("job", "expected"), [("BST", "Reward"), ("SMN", "Ward"), ("PUP", "Repair"),
                                                ("DRG", "Steady Wing"), ("GEO", None)])
def test_pet_reports_values_only_when_received(lua, job, expected):
    lua.globals().job = job
    value = lua.execute("""
        local mob={id=5,index=87,name='DemoPet',hpp=75}
        local player={main_job=job,id=3,index=16,buffs={299,300,300}}
        local state=State.new({get_mob_by_target=function() return mob end,
            get_ability_recasts=function() return {} end})
        local pet=state:read_pet(player)
        assert(pet.tp == nil and pet.mpp == nil)
        local packets={parse=function() return {['Owner ID']=3,['Pet Index']=87,
            ['Current MP%']=0,['Pet TP']=1020} end}
        state:incoming(0x068,'',player,packets)
        assert(job=='GEO' or (pet.tp == 1020 and pet.mpp == 0))
        local text=state:job_line(pet,player,30)
        mob={id=6,index=88,name='NewPet',hpp=60}
        assert(state:read_pet(player).tp == nil)
        return text
    """)
    if expected:
        assert expected in value and "-" in value
    else:
        assert value is None


def test_player_enabled_and_older_app_keep_preferences(lua, tmp_path):
    (tmp_path / "data").mkdir()
    lua.globals().home = tmp_path.as_posix() + "/"
    lua.execute("""
        local Tools=assert(loadfile(root..'small_addons.lua'))()
        windower={dir_exists=function() return true end}
        local tools=Tools.new(home,function() return 0 end)
        assert(not tools.settings.player.enabled)
        tools:configure('0|0|0|0|0|0|0|global|-|strip|player,1,framed,full,ffxi,compact,crystal,0,saved')
        assert(tools.settings.player.enabled and tools.settings.player.pet_look=='ffxi')
        tools:configure('0|0|0|0|0|0|0|global|-')
        tools=Tools.new(home,function() return 0 end)
        assert(tools.settings.player.enabled and tools.settings.look=='strip')
        tools:configure('0|0|0|0|0|0|0|global|-|boxes|player,0,open,compact,same,same,crystal,0,hide')
        assert(not tools.settings.player.enabled)
        assert(View.resolve(tools.settings.player, {}).theme=='global')
    """)
