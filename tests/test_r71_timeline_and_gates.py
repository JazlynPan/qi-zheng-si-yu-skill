"""R71 公開規格驗算與合成反例。"""
import sys
import json
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'))
import timeline_calc as t
import chart_lookup as c
import chart_fact_faithfulness_gate as faith
import twelve_step_coverage_gate as coverage


def test_modes():
    assert t.huayao_lookup('甲','xingzong_A',config={})['天貴']=='月'
    other=t.huayao_lookup('甲',config={'huayao_mode':'yuding_shishen'})
    assert other['天權']=='月' and other['天貴']=='炁'
    assert t.kuixing_lookup('丙',config={})=='羅'
    assert t.huayao_lookup('甲',config={})=={'mode':t.U}


def test_month():
    x=t.small_limit_and_month_limit('寅','子','辰',5,{'month_limit_start':'birth_month'})
    assert x['小限']=='戌'
    assert ''.join(x['月限'].values())=='戌酉申未午巳辰卯寅丑子亥'
    assert x['月限'][4]=='亥' and x['月限分列']['zhengyue'][1]=='戌'
    assert x['優先序']==['原守星','行年星','宮主']


def test_child():
    x=t.tongxian_calc(11,{'tongxian_base':10})
    assert (x['年'],x['餘月'],x['速率'])==(13,8,.8049)
    assert len(x['飛宮'])==15 and len(x['實行'])==14
    assert t.tongxian_calc(30,{'tongxian_base':11})['實行'][-1]=='命'


def test_durations():
    a,b=[t.degree_age(25,11,12,{'degree_model':m}) for m in t.SPANS]
    assert a['年月日']==[29,4,24] and b['年月日']==[29,4,1]
    assert round((a['實齡']-b['實齡'])*365.25,1)==23.1
    x=t.dongwei_limit_table('子',15,2000,{'tongxian_base':10})
    assert x['名義年數']==100.5 and x['生亡分界']==67
    rows=x['算表'][0]['宮表']
    assert rows[2]['入齡']==25 and ''.join(rows[2]['飛限'])=='本本對對三三本本對對三'
    assert rows[7]['末年長']==.5


def test_triggers():
    x=t.tai_sui_trigger_analyzer('申','申',[{'支':'寅','星':'忌星'},{'支':'辰','星':'福星','伏段':True}],[],{'limit_year':3})
    a,b=x['引動']
    assert x['四動']==dict(申='填',寅='沖',子='吊',辰='吊',酉='迎')
    assert a['力分']==[.7] and a['應期']==[3,4]
    assert b['伏段力分']==[[.12,.16],[.09,.12]] and not x['雙刃']
    assert t.tai_sui_trigger_analyzer('申','申',[{'支':'申','刃':True}],[{'支':'申','刃':True}],{})['雙刃']


def test_body():
    x=t.body_palace('酉',15,10,'午',{})
    assert (x['果老'],x['晨昏度'],x['琴堂'])==('酉',12,'午')


def test_geometry():
    assert t.palace_geometry('子','午',{}, {})['命']['夾宮']==['亥','丑']
    with pytest.raises(ValueError):
        t.palace_geometry('子','午',{'羅睺':'亥','計都':'辰'},{})


CHART=dict(盤別='個人本命',命宮='寅宮',月份='五月',命主='木星',落星={'丑宮':['木星']},
           星曜宿度={'木星':{'宿':'井'}})
BODY="""## 原局根基
四時與命主、度主
## 格局成敗與救應
正證與反證均須查救應
## 單宮詩訣與神煞
僅供輔助
"""


def test_coverage():
    plan=c.plan(CHART)
    report='\n'.join(k+'：'+(v if isinstance(v,str) else json.dumps(v,ensure_ascii=False))
                     for k,v in plan['must_cover_fields'].items())
    assert coverage.check(CHART,report,plan)['status']=='PASS'
    for value in ('','月份：未核','月份：未提供','月份：七月'):
        assert coverage.check(CHART,report.replace('月份：五月',value),plan)['status']=='FAIL'


@pytest.mark.parametrize('line,status',[('木星在丑宮','supported'),('木星落子宮','contradicted'),
                                      ('月孛躔井宿','invented'),('命主金星','contradicted'),
                                      ('木星躔亢金宿','contradicted'),('大限2001至2011','invented')])
def test_facts(line,status):
    r=faith.check(CHART,BODY+line,c.plan(CHART))
    assert r['事實'][0]['status']==status
    assert (r['status']=='PASS')==(status=='supported')


def test_order():
    assert faith.check(CHART,BODY.replace('反證',''),c.plan(CHART))['status']=='FAIL'


def test_sensitivity():
    d=c.plan(dict(CHART,timeline=dict(life_deg_in_palace=11,birth_year=1980,target_year=2008,
                                     tai_sui_branch='丑')))['timeline']
    assert all(v==t.U for v in d['config'].values())
    assert len(d['算表'])==6 and all(x['試算'] for x in d['算表'])
    assert d['算表'][0]['現行']['太歲']['引動'][0]['星']=='木星'


@pytest.mark.parametrize('marker',list('若但惟反除救然倘'))
def test_condition(marker):
    entry={'文字':'前文。','狀態':'可搜尋'}
    c.engine.attach_context(entry,dict(文字='前文。\n'+marker+'後文。\n【別篇】\n若另論',狀態='可搜尋'),'前文。')
    assert entry['同段鄰行']==[marker+'後文。']
    assert '條件與救應' in c.engine.review_signals(entry)['回查提示']


def test_year_assertion():
    chart=dict(CHART,timeline=dict(life_deg_in_palace=15,birth_year=2000),
               config=dict(tongxian_base=10,degree_model='uniform_30'))
    facts=c.plan(chart)
    assert faith.check(chart,BODY+'辰宮大限2025至2036',facts)['status']=='PASS'
    assert faith.check(chart,BODY+'大限辰宮2026至2037',facts)['status']=='FAIL'


def test_flying_child():
    chart=dict(CHART,timeline=dict(life_deg_in_palace=11,birth_year=2000,elapsed_years=2),
               config=dict(tongxian_method='feigong'))
    assert c.plan(chart)['timeline']['算表'][0]['現行']['限宮']=='未'


def test_no_mixed_natal():
    chart=dict(CHART,timeline=dict(life_deg_in_palace=15,birth_year=2000,
                                   natal_stars=[dict(星='木星',支='子')]))
    with pytest.raises(ValueError):
        c.plan(chart)


def test_cli(tmp_path):
    import subprocess
    chart=tmp_path/'chart.json'
    draft=tmp_path/'draft.md'
    chart.write_text(json.dumps(CHART))
    draft.write_text(BODY+'木星在午宮')
    for mod in (faith,coverage):
        proc=subprocess.run([sys.executable,mod.__file__,'--chart',str(chart),'--draft',str(draft)],
                            capture_output=True,text=True)
        assert proc.returncode==1 and json.loads(proc.stdout)['status']=='FAIL'


def test_plan_with_moon():
    d=c.plan(dict(CHART,timeline=dict(moon_branch='酉',moon_degree=15,lunar_day=10,hour='午')))
    assert d['timeline']['身宮分列']['晨昏度']==12


def test_plan_search(tmp_path):
    import subprocess
    chart=dict(CHART,timeline=dict(life_deg_in_palace=11,birth_year=1980,target_year=2008,tai_sui_branch='丑'))
    proc=subprocess.run([sys.executable,c.__file__,'--plan'],input=json.dumps(chart),
                        capture_output=True,text=True,check=True)
    result=json.loads(proc.stdout)
    assert result['must_cover_fields']['命主落點']=='丑宮'
    assert all(result['行限候選'][term] for term in ('辰宮行限','木星行限'))


def test_mixed_facts():
    result=faith.check(CHART,BODY+'木星居丑，土星為命主。',c.plan(CHART))
    assert sorted(r['status'] for r in result['事實'])==['contradicted','supported']
