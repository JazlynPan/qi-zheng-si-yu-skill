"""R82 准入回歸，只用合成盤。"""
from pathlib import Path
import json
import subprocess
import sys
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import r82_matrix as pilot
from r82_matrix import lookup,rules


@pytest.mark.parametrize('i,limit',[(20,'勿外推考試'),(21,'壽夭不輸出'),(14,None)])
def test_audit_real_cli(tmp_path,i,limit):
    chart,_=pilot.fixture(i)
    if i==14:
        chart['落星']={'子宮':['太陽','羅睺'],'午宮':['太陰','計都']}
    source=rules.catalog()[i]['source']
    cid=source['source_card_id']
    path=tmp_path/'chart.json'
    path.write_text(json.dumps(chart))
    draft=tmp_path/'draft.md'
    body=chart['落星']['子宮'][0]
    draft.write_text(f'本盤：{body}在子宮。\n《'+source['book']+'》「'+source['quote']+'」'+cid)
    entries={k:'未核：合成測試' for k,_ in lookup.CHECKS}
    entries['格局']=[cid]
    result=subprocess.run([sys.executable,lookup.__file__,'--audit','--chart',str(path),
        '--draft',str(draft),'--rule-check'],text=True,input=json.dumps(entries),capture_output=True)
    assert result.returncode==0,result.stdout+result.stderr
    review,=json.loads(result.stdout)['條件核對']['需核對引用用途']
    assert review['卡號']==cid
    if limit:
        assert limit in ''.join(review['輸出限制'])
    else:
        assert len(review['命中線索'])==2


def test_signal_without_other_restrictions(monkeypatch):
    rule=dict(rules.catalog()[14],unmodeled_qualifiers=[])
    monkeypatch.setattr(rules,'catalog',lambda:[rule])
    chart,_=pilot.fixture(14)
    src=rule['source']
    verified=[(''.join(c for c in src['quote'] if c.isalnum()),
               tuple(src[k] for k in ('source_card_id','book','pages','line')))]
    def check():
        return rules.assess(chart,lookup.plan(chart),verified=verified)['需核對引用用途']
    assert not check()
    chart['落星']['子宮'].append('羅睺')
    assert check()[0]['命中線索']


def test_modeling_depth():
    def make(i):
        return dict(rule_id=str(i),pool='specific',unmodeled_qualifiers=['未定'] if i<4 else [])
    rows=list(map(make,range(10)))
    assert not pilot.modeling_depth(rows)['停擴']
    assert pilot.modeling_depth(rows[:-1]+[dict(make(10),pool='method')])['停擴']
    assert pilot.modeling_depth([])['停擴']
    with pytest.raises(ValueError):
        pilot.modeling_depth(rows+rows)
    report=pilot.report()
    assert set(report['建模深度']['明細'])=={'B1-04','B1-09','B1-15','B1-16','B1-23'}
    assert report['依賴去重']['全部']['分母']==38
    assert report['依賴去重']['全部']['未知']==14
    assert set(report['去重超線類別'])=={'恩星','行度晝夜','太歲與限宮'}
    assert len(report['反例另測'])==24 and not report['停擴']


def test_table_and_house():
    chart,seg=pilot.fixture(15)
    chart.update(年干='戊',年支='辰')
    chart['落星']['酉宮']=['木星']
    def ctx():
        return rules.context(chart,lookup.plan(chart),seg)
    gender=dict(op='gender_is',value='女')
    assert rules.check_tree(gender,ctx())[0] is None
    assert ctx()['season'] is None
    chart['config']=dict(natal_gender='女',solar_month_branch='寅',season_rule='zhang_quarter_earth')
    assert rules.check_tree(gender,ctx())[0]
    assert rules.check_tree(dict(op='at_house',star='木星',offset=3),ctx())[0]
    assert not rules.check_tree(dict(op='empty_house',offset=3),ctx())[0]
    assert len(rules.NAYIN)==60 and rules.NAYIN['癸亥']=='水星'
    assert [x['result'] for x in rules.evaluate(rules.catalog()[15],ctx())['review_signals']]==[True,True]
    chart['年干']='甲'
    assert not rules.check_tree(dict(op='season_is_nayin'),ctx())[0]
    chart['config']['solar_month_branch']='辰'
    assert ctx()['season']=='土星'


def test_physics_no_invention_or_overwrite():
    chart,_=pilot.fixture(0)
    opts=dict(precision='instant',coordinate='ECT')
    chart.update(config=dict(natal_physics=opts,birth_timezone='Asia/Taipei',
                             day_night_method='sunrise_inclusive_sunset_exclusive'),
                 timeline=dict(birth_instant='2025-03-01T12:00:00+08:00'))
    def ctx():
        return rules.context(chart,lookup.plan(chart))
    assert not ctx()['motion'] and ctx()['day']=='夜'
    opts.update(birth_lat=25,birth_lon=121,station_epsilon=0.001)
    original=json.dumps(chart)
    info=ctx()
    assert info['day'] is None and info['physical']['衝突']==['晝夜']
    assert info['physical']['日出沒']['日出'].startswith('2025-02-28')
    assert len(info['motion'])==7 and original==json.dumps(chart)
    chart.pop('晝夜')
    assert ctx()['day']=='晝'
    opposite='逆' if ctx()['motion']['木星']=={'順'} else '順'
    chart['遲留逆伏']='木星'+opposite
    assert rules.check_tree(dict(op='motion_is',star='木星',value=opposite),ctx())[0] is None
    chart['遲留逆伏']='木星未標逆行'
    assert '木星' not in ctx()['motion']
    chart['遲留逆伏']='木星'+opposite
    opts['precision']='approximate'
    assert ctx()['day'] is None
    assert ctx()['motion']=={'木星':{opposite}}


def test_transit_cannot_borrow_other_segment():
    chart,seg=pilot.fixture(0)
    atom=dict(op='transit_at',star='木星',branch='午',sample_id='a')
    def check():
        return rules.check_tree(atom,rules.context(chart,lookup.plan(chart),seg))[0]
    for stamp,expected in [('a',True),('b',None)]:
        seg.update(coverage={'各星採樣數':{'木星':1}},sampled_stars=['木星'],
                   transit_sample_ids=[stamp],observations=[dict(id=stamp,positions={'木星':'午'})])
        assert check() is expected
