import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / 'qi-zheng-si-yu'
sys.path.insert(0, str(ROOT / 'scripts'))
import chart_lookup as c
import twelve_step_coverage_gate as coverage
import chart_fact_faithfulness_gate as faith
import timeline_calc as t

CHART = dict(盤別='個人本命', 命宮='寅宮', 月份='五月', 命主='木星',
             落星={'丑宮':['木星']}, timeline=dict(life_deg_in_palace=15, birth_year=2000))
HEAD = """## 原局根基
四時、宮主、度主均須查證。
## 格局成敗與救應
正證、反證與救應分列。
## 單宮詩訣與神煞
僅供輔助。
"""


def audit(line, **overrides):
    chart = dict(CHART, **overrides)
    return faith.check(chart, HEAD + line, c.plan(chart))


def ledger(facts):
    return '\n'.join(f'{key}：{val if isinstance(val,str) else json.dumps(val,ensure_ascii=False)}'
                     for key,val in facts['must_cover_fields'].items())


@pytest.mark.parametrize('day,hour,expected', [(10,'子',18),(20,'亥',11)])
def test_bug01(day,hour,expected):
    assert t.body_palace('酉',15,day,hour,{})['晨昏度']==expected


@pytest.mark.parametrize('d,base,months', [(11,10,164),(30,11,252)])
def test_bug02(d,base,months):
    chart = dict(CHART, config=dict(tongxian_method='feigong',tongxian_base=base),
                 timeline=dict(life_deg_in_palace=d,birth_year=2000,elapsed_years=16))
    for s in t.chart_timeline(chart)['算表']:
        assert s['宮表'][0]['出齡'] == months/12
        assert s['現行']['宮名']==('命' if months>192 else '相')


@pytest.mark.parametrize('line,expected', [('可推翻原局','FAIL'),('能覆蓋原局','FAIL'),
    ('可單憑','FAIL'),('切勿單憑','PASS'),('不可推翻原局','PASS')])
def test_bug03(line,expected):
    assert audit(line)['status']==expected


def test_bug04():
    assert audit('本盤結論為「木星落午宮，命主為火星」。')['status']=='FAIL'
    assert audit('《某書》第12頁：「木星落午宮」。')['status']=='PASS'


@pytest.mark.parametrize('line', ['木星坐子宮','2099至2110年辰宮大限'])
def test_bug05(line):
    assert audit(line)['status']=='FAIL'
    assert audit('並非木星坐子宮')['status']=='PASS'


@pytest.mark.parametrize('line', ['四時未提供','月份目前無法確認','月份缺資料','命主落點尚待核對','月份 withheld'])
def test_bug06(line):
    chart = dict(CHART,命度主='角木蛟')
    facts = c.plan(chart)
    assert facts['must_cover_fields'].get('命度主落點')=='丑宮'
    assert coverage.check(chart, ledger(facts)+'\n'+line, facts)['status']=='FAIL'


def test_bug07():
    for year in (2024,2025,2026):
        assert audit(f'辰宮大限{year}至{year+11}')['status']=='PASS'
    assert audit('辰宮大限2025至2036（以B10計）')['status']=='PASS'
    assert audit('辰宮大限2023至2038')['status']=='FAIL'


def test_bug08():
    assert audit('命度主為木星',命度主='角木蛟')['status']=='PASS'
    assert audit('金星為命度主',命度主='角木蛟')['status']=='FAIL'


def test_bug09():
    f = c.plan(CHART)
    assert coverage.check(CHART,ledger(f).replace('月份：','- **月份**：'),f)['status']=='PASS'


@pytest.mark.parametrize('degree', [0,30.2,30.4375])
def test_bug10(degree):
    cfg = dict(degree_model='ancient_30_4375',tongxian_base=10)
    assert t.tongxian_calc(degree,cfg)['月數']==120+degree*4
    with pytest.raises(ValueError):
        t.tongxian_calc(30.01,dict(cfg,degree_model='uniform_30'))


def test_bug11():
    def moving(natal):
        return t.tai_sui_trigger_analyzer('申','申',natal,[{'支':'寅','星':'流火'}],{'limit_year':3})['引動'][-1]
    x = moving([])
    assert not x['力分'] and not x['應期'] and x['會型'].startswith('外會')
    assert moving([{'支':'申'}])['會型']=='內會'


import chart_import as ci

ZHENG = t.table('zheng-charts')['charts']
MODEL = dict(xiu_system='shoushi',coord_system='equatorial',degree_model='ancient_30_4375',
             tongxian_method='degree_split',limit_system='dongwei_100_5')


@pytest.mark.parametrize('case', ZHENG, ids=lambda x:'zheng-'+str(x['number']))
def test_zheng(case):
    notes = []
    chart = ci.normalize(case,'zheng',config=MODEL,notes=notes,use_inferred_year=True)
    p = case['printed']
    assert chart['命宮']==p['lifePalace']+'宮'
    assert chart['四柱'].split()==p['pillars']
    assert chart['config']['tongxian_base']=='unspecified'
    assert '推定年' in notes[0]
    # 以印本星位獨立生成事實句，不從 gate 輸出複製支持判定。
    statements = ['命宮在'+p['lifePalace']+'宮']
    for star in p['stars']:
        if star['palace']:
            s = star['star'].translate(str.maketrans('罗计','羅計'))
            statements.append(s+'坐'+star['palace']+'宮')
            if star['mansion']:
                statements.append(s+'躔'+star['mansion']+'宿')
                name = c.FULL[c.STARS[s]]
                assert chart['星曜宿度'][name]['度']==star['degree']
    chart['timeline']['elapsed_years'] = 25
    facts = c.plan(chart)
    tables = facts['timeline']['算表']
    assert {x['基數'] for x in tables}=={9,10,11}
    for tab in tables:
        rows = tab['宮表']
        assert len(rows)==12 and tab['試算']
        assert rows[0]['出齡']==pytest.approx(tab['基數']+chart['timeline']['life_deg_in_palace']/3)
        assert all(a['出齡']==b['入齡'] for a,b in zip(rows,rows[1:]))
        active, = [r for r in rows if r['入齡']<=25<r['出齡']]
        assert tab['現行']['限宮']==active['支']
        assert 0<=tab['現行']['限度']<=30.4375
    report = HEAD+'。'.join(statements)+'。\n'+ledger(facts)
    assert coverage.check(chart,report,facts)['status']=='PASS'
    result = faith.check(chart,report,facts)
    assert result['status']=='PASS', result['缺失']
    assert len(result['事實'])>=len(statements)


@pytest.mark.parametrize('bad', ['漏月份','未知聲明','偽星位','越級','非對宮'])
def test_negative(bad):
    data = dict(lifePalace='申',月份='五月',stars=[dict(star='羅',palace='子'),dict(star='計',palace='午')])
    if bad=='非對宮':
        data['stars'][1]['palace']='申'
        with pytest.raises(ValueError,match='羅計非對宮'):
            ci.normalize(data)
        return
    chart = ci.normalize(data)
    facts = c.plan(chart)
    report = HEAD+ledger(facts)+'\n'
    if bad=='漏月份':
        report=report.replace('月份：五月','')
    else:
        report+={'未知聲明':'本盤四時仍無法確認','偽星位':'「羅睺坐巳宮」','越級':'可單憑詩訣判定'}[bad]
    gate = coverage if bad in ('漏月份','未知聲明') else faith
    assert gate.check(chart,report,facts)['status']=='FAIL'


def test_mcp():
    raw = dict(birthShichen={'branch':'辰'},sun={'isDaytime':False},mingGong={'branch':'子'},
               bodies=[dict(id='Moon',palaceBranch='巳',mansionZh='翼',mansionDegree=0),
                       dict(id='Pluto',palaceBranch='子'),dict(id='Neptune'),dict(id='Uranus')])
    x = ci.normalize(raw,'qizheng-mcp')
    assert x['落星']=={'巳宮':['太陰']} and x['命宮']=='子宮' and x['晝夜']=='夜'
    assert x['星曜宿度']['太陰']['度']==0 and set(x['config'].values())=={'unspecified'}


def test_all_rulers():
    for name in '角木蛟 亢金龍 氐土貉 房日兔 心月狐 尾火虎 箕水豹 斗木獬 牛金牛 女土蝠 虛日鼠 危月燕 室火豬 壁水貐 奎木狼 婁金狗 胃土雉 昴日雞 畢月烏 觜火猴 參水猿 井木犴 鬼金羊 柳土獐 星日馬 張月鹿 翼火蛇 軫水蚓'.split():
        assert c.ruler(name)==name[1]


def test_all_settings_and_no_inference():
    chart = ci.normalize(ZHENG[0],'zheng')
    assert 'timeline' not in chart
    for key in ('xiu_system coord_system ming_gong_method shen_gong_method life_master_rule '
                'huayao_mode tongxian_base tongxian_rounding limit_year_boundary day_night_method '
                'node_convention dingxing_tolerance_deg combust_mode').split():
        assert chart['config'][key]=='unspecified'
    assert len(ZHENG)==len({x['number'] for x in ZHENG})==40


def test_signed_boundary():
    x=t.body_palace('酉',30.2,10,'戌',MODEL)
    assert x['跨界待核'] and x['晨昏度']==pytest.approx(31.2)
    x=t.tongxian_calc(30.4375,dict(MODEL,tongxian_base=11))
    assert len(x['實行'])==22 and x['實行'][-1]=='命'


def test_cutover():
    cfg=dict(tongxian_base=10,tongxian_method='feigong')
    x=t.chart_timeline(dict(CHART,config=cfg,timeline=dict(birth_year=2000,
        life_deg_in_palace=11,elapsed_years=164/12)))
    assert all(s['現行']['宮名']=='相' for s in x['算表'])


def test_mcp_motion():
    chart=ci.normalize({'bodies':[dict(id='Mars',palaceBranch='申',retrograde=True)]},'qizheng-mcp')
    assert chart['遲留逆伏']=='火星逆行'
