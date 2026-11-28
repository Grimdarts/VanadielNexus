"""Bounded release input and isolated startup evidence."""
import importlib.util,json,os,subprocess,sys
from pathlib import Path
from tests.guide_bundle_fixtures import ROOT,public_resources

def test_release_navigation_includes_world_map_and_skillchains_and_packages_them():
    # 2.3.0 ships the World Map (hidden in 2.2.0) and the Skillchain Calculator.
    from vanadiel_nexus.ui.main_window import NAV
    names={cls.__name__ for _,cls in NAV}
    assert {'WorldMapPage','SkillchainsPage'} <= names
    spec=(ROOT/'VanadielNexus.spec').read_text(encoding='utf-8')
    assert 'world_map_data.json' not in spec
    assert "'vanadiel_nexus.ui.pages.world_map'" not in spec
    assert "'vanadiel_nexus.core.world_map'" not in spec

def test_startup_check_validates_real_production_bundle_with_fictional_resources(tmp_path):
    # startup_check deliberately uses this temporary tree, never a player's data.
    resources=public_resources(tmp_path)
    res=tmp_path/'test-windower'/'res'
    res.mkdir(parents=True)
    (res/'items.lua').write_bytes((resources/'res/items.lua').read_bytes())
    result=tmp_path/'result.json'
    env=dict(os.environ,VN_DATA_DIR=str(tmp_path/'data'),QT_QPA_PLATFORM='offscreen')
    run=subprocess.run([sys.executable,'-m','vanadiel_nexus','--startup-check',str(result)],cwd=ROOT,env=env,capture_output=True,text=True,timeout=30)
    assert run.returncode==0,run.stderr
    payload=json.loads(result.read_text())
    from vanadiel_nexus import __version__   # release.ps1 bumps it, so never pin a number here
    assert payload['version']==__version__ and payload['spawn']['ok']
    assert 'map' in payload['pages']
    assert payload['guide_catalog']=={'ok':True,'error':None,'schema':2,'sets':522,'revisions':549,'retired':27}
