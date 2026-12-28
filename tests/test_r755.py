"""只用合成輸入驗證 75.5 修正。"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'))
import chart_import as ci
import chart_lookup as lookup
import evidence_formatter as fmt
import evidence_routes as routes
import timeline_calc as t

CORE, CHANGE, CONFLICT, _ = routes.COLUMNS


def example(motion='逆', roles=(), marks=(), config=None):
    chart=dict(盤別='個人本命',命宮='午宮',年干='甲',遲留逆伏='木星'+motion,
               落星={'寅宮':[], '午宮':['火星'], '申宮':['木星'], '戌宮':['金星']},
               config=config or {}, timeline=dict(birth_year=2000,life_deg_in_palace=8,
               elapsed_years=25,tai_sui_branch='午',natal_stars=[
                   dict(星='火星',支='午',化曜原標=list(marks),核定角色=list(roles)),
                   dict(星='木星',支='申',核定角色=['難星']),
                   dict(星='金星',支='戌',核定角色=['忌星'])]))
    facts=lookup.plan(chart)
    row,=facts['空宮救應']
    return row,facts['timeline']['算表'][0]['現行']['太歲']['證據簡報'],facts['化曜分流']


@pytest.mark.parametrize('mark',['天祿','天禄'])
def test_unresolved_lu(mark):
    row,annual,review=example(marks=[mark])
    assert review[0]['用途']=='未定化曜口徑，僅對照'
    assert not row[CORE] and not annual[CORE] and not row[CHANGE]


@pytest.mark.parametrize('motion',['逆','伏逆','留逆','遲行'])
def test_only_harm(motion):
    row,_,_=example(motion,['難星'])
    assert not row[CHANGE] and '承壓' in str(row[CONFLICT])


def test_real_support():
    row,annual,_=example('伏逆',marks=['天祿'],config={'huayao_mode':'xingzong_A'})
    assert 'SUPPRESS' in str(row[CHANGE]) and '天祿' in str(annual[CORE])


@pytest.mark.parametrize('risk',['難星','忌星','無救傷命度主'])
def test_opposed_roles(risk):
    row,annual,_=example(roles=['恩星',risk])
    assert not row[CORE] and not row[CHANGE]
    assert risk in str(annual[CONFLICT]) and 'DOWNGRADE' in str(annual[CHANGE])


@pytest.mark.parametrize('phrase',['先升後降','先吉後凶','喜憂參半','難言定論','勝負難料','上升或下降','偏順或偏逆'])
def test_hedge(phrase):
    assert fmt.check('### Q1\n主斷：'+phrase+'\n信心：低\n反證／保留條件：待核')


def test_mandatory_title():
    body='主斷：跨國發展或學術研究\n信心：中\n反證／保留條件：路線未定'
    assert fmt.check(body) and fmt.check('')
    assert not fmt.check('### 第一題\n'+body)
    assert fmt.check('### Q1\n'+body+'\n### Q2')


@pytest.mark.parametrize('age',[0,3,9])
def test_zero(age):
    def at(y):
        return t.chart_timeline(dict(命宮='子宮',落星={'子宮':[]},config=dict(tongxian_base=10),
            timeline=dict(birth_year=2000,life_deg_in_palace=0,elapsed_years=y)))['算表'][0]['現行']
    row=at(age)
    assert row['限度']==row['剩餘度']==t.U and '零度' in str(row)
    assert at(10)['限度']==0 and at(10)['宮名']=='相'


def test_transit():
    def run(d,**kw):
        return t.transit_snapshot(dict(target_year=2025,transit_planets=[dict(星='木星',支='辰',宮內度=d,**kw)]),
                                  degree_model='ancient_30_4375')
    assert run(30.4,年份=2025)
    with pytest.raises(ValueError):
        run(30.4375,年份=2025)
    with pytest.raises(ValueError):
        run(1)
    with pytest.raises(ValueError):
        run(1,年份=2024)


def test_override():
    raw=dict(preset='郑案恒星',settings={'xiuSystem':'鄭案恆星'},落星={'子宮':['月']})
    assert ci.normalize(raw)['config']['xiu_system']=='鄭案恆星'
    result=ci.normalize(raw,config={'xiu_system':'回归今宿'})
    assert result['config']['xiu_system']=='回歸今宿'
    assert '覆寫' in str(result['轉接備註'])
    with pytest.raises(ValueError,match='衝突'):
        ci.normalize(dict(raw,xiu_system='other'),config={'xiu_system':'other'})


def test_cli_override():
    import subprocess
    import json
    data=dict(settings={'coordSystem':'equatorial'},落星={'子宮':['月']})
    run=subprocess.run([sys.executable,ci.__file__,'--source','generic','--config',
                        '{"coord_system":"ecliptic"}'],input=json.dumps(data),
                       capture_output=True,text=True,check=True)
    out=json.loads(run.stdout)
    assert out['config']['coord_system']=='ecliptic'
    assert 'equatorial → ecliptic' in str(out['轉接備註'])


def test_ancient_chart_flow():
    inputs=dict(birth_year=2000,life_deg_in_palace=1,target_year=2026,tai_sui_branch='午',
                transit_planets=[dict(星='水星',支='午',宮內度=30.4,年份=2026)])
    chart=dict(命宮='子宮',落星={'子宮':['太陰']},timeline=inputs)
    assert t.chart_timeline(dict(chart,config=dict(degree_model='ancient_30_4375')))['流曜快照']
    with pytest.raises(ValueError):
        t.chart_timeline(chart)
