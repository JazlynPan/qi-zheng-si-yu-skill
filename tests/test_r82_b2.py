"""R82 正常盤、正反例及缺欄分開驗。"""
import sys
from pathlib import Path
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import r82_b2 as b
from r82_b2 import pilot, rules, lookup
from natal_facts import y, solar_day


def test_havana_midnight_jump_and_fold():
    zone=y.zone('America/Havana')
    for day in ('2025-03-09','2025-11-02'):
        result=solar_day(y.instant(day+'T15:00Z'),zone,23,-82)
        assert result['晝夜']=='晝' and result['日出']<result['日落']


def test_thresholds_and_original_names():
    c,_=pilot.fixture(0)
    opts=dict(precision='instant',coordinate='ECT',station_epsilon={'木星':20,'水星':0})
    c.update(config=dict(natal_physics=opts),timeline=dict(birth_instant='2025-03-09T15:00Z'))
    def ctx():
        return rules.context(c,lookup.plan(c))
    m=ctx()['motion']
    assert m['木星']=={'留'} and m['水星'] in ({'順'},{'逆'}) and '土星' not in m
    opts['station_epsilon']=0.001
    c['遲留逆伏']='日不詳、月未標'
    assert ctx()['physical']['未解析原標']==['太陽','太陰']
    for bad in ({'土星':-1},{'水星':float('nan')},{'月孛':0.1},{'火星':True}):
        opts['station_epsilon']=bad
        with pytest.raises(ValueError):
            ctx()


def test_admission():
    rows=rules.catalog()
    assert len(rows)==120
    old,new=({r['source']['source_card_id'] for r in rs} for rs in (rows[:24],rows[24:]))
    assert not old & new and len(new)==52
    assert all(r['plain_zh_template']['status']=='draft' for r in rows[24:])
    report=b.report()
    assert not report['正反例失敗']
    pairs=report['限定條件對照']
    assert len({row['條號'] for row in pairs})==len(pairs)==11
    for row in pairs:
        assert row['成立']=='specific_matches',row
        assert row['不符']=='excluded',row
        assert row['缺欄']=='withheld',row
    assert report['新增']['正常組合']==576
    assert report['新增']['未決']==6
    assert report['新增']['未決條號']==['B2-32','B2-64','B2-65','B2-96']
    assert report['新增']['查法命中']==5
    assert all(b.outcome(rows[23+81],b.normal(i))['pool']=='excluded' for i in range(6))
    assert not report['累計深度']['停擴']
    assert report['分域']['婚姻']['建模深度']['停擴']
    assert 'natal_gender' in pilot.dependencies(rows[3])
    assert {'solar_month_branch','年干','年支'} <= pilot.dependencies(rows[15])
    assert 'tai_sui_branch' in pilot.dependencies(rows[-2])
    assert 'coverage' in pilot.dependencies(rows[-1])


@pytest.mark.parametrize('n',range(1,97))
def test_rule(n):
    r=rules.catalog()[23+n]
    chart,seg=b.probe(n)
    assert b.outcome(r,(chart,seg))['pool'] in ('specific_matches','method_references')
    assert b.outcome(r,b.probe(n,True))['pool']=='excluded'
    # 破壞必要欄不應誤判成不符合
    if n>=91:
        seg.pop('major_limit')
    elif n in (81,82):
        chart.pop('遲留逆伏')
    elif n in b.LODGES:
        chart.pop('星曜宿度')
    else:
        chart['落星']={'子宮':['紫氣']}
        if n==75:
            chart['落星']={'午宮':['紫氣']}
    assert b.outcome(r,(chart,seg))['pool']=='withheld'


@pytest.mark.parametrize('n',[15,23,26,72,73,74,77,84])
def test_counter(n):
    rule=rules.catalog()[23+n]
    chart,seg=b.probe(n)
    if n in (23,72,84):
        target={23:'亥宮',72:'子宮',84:'午宮'}[n]
        stars={23:['水星'],72:['土星','月孛'],84:['水星','月孛']}[n]
        for group in list(chart['落星']):
            chart['落星'][group]=[s for s in chart['落星'][group] if s not in stars]
            if not chart['落星'][group]:
                del chart['落星'][group]
        chart['落星'][target].extend(stars)
    else:
        chart['晝夜']='晝' if n==26 else '夜'
    values=[c['result'] for c in b.outcome(rule,(chart,seg))['counters']]
    if n in (15,26,73):
        assert values==[True,False]
        assert [c['result'] for c in b.outcome(rule,b.probe(n))['counters']]==[False,True]
    else:
        assert values and all(v is True for v in values)
    if n in (23,72,84):
        for star in stars:
            chart['落星'][target].remove(star)
    else:
        chart.pop('晝夜')
    assert b.outcome(rule,(chart,seg))['pool']=='withheld'


def test_segment_signal_not_inherited():
    chart,seg=b.probe(96)
    seg.update(coverage={'各星採樣數':{'土星':1}},sampled_stars=['土星'],
               transit_sample_ids=['a'],observations=[dict(id='a',positions={'土星':'巳'})])
    def signal():
        return b.outcome(rules.catalog()[-1],(chart,seg))['review_signals'][0]['result']
    assert signal() is True
    seg['transit_sample_ids']=['b']
    assert signal()=='Unknown'


def test_context_and_sample():
    import json
    import r82_sample
    for n in (21,30):
        chart,seg=b.probe(n)
        chart['命宮']='子宮'
        chart['落星']={'亥宮' if n==21 else '酉宮':['金星']}
        assert b.outcome(rules.catalog()[23+n],(chart,seg))['pool']=='excluded'
    data=json.loads(json.dumps(r82_sample.sample()))
    report=r82_sample.render(data)
    assert '排除「夜富」' in report and '限元強弱' in report and '沒有足夠的同段' in report
    assert 'plain_zh_template' not in str(data)
