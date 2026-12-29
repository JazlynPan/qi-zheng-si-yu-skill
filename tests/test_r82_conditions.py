"""每個分支各驗證命中、單條件反例、缺值、反證或無關變動。"""
from pathlib import Path
import json
import subprocess
import sys
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import r82_matrix as pilot
from r82_matrix import lookup, rules


def check(i,chart,segment):
    ctx=rules.context(chart,lookup.plan(chart),segment)
    return rules.evaluate(rules.catalog()[i],ctx)


@pytest.mark.parametrize('i',range(24))
def test_local(i):
    chart,seg=pilot.fixture(i)
    row=check(i,chart,seg)
    assert row['state'] is True
    assert row['pool'] in ('specific_matches','method_references')
    assert row['claim_strength']=='local_trait'
    assert rules.WARNING in row['notice']


@pytest.mark.parametrize('i',range(24))
def test_one_difference(i):
    chart,seg=pilot.fixture(i)
    if i in (0,1,2,9,12,13,15):
        chart['命宮']='丑宮'
    elif i==3:
        chart['晝夜']='晝'
    elif i in range(4,8):
        seg['major_limit']='午'
    elif i==8:
        chart['遲留逆伏']='木星順行、金星逆行'
    elif i in range(16,20):
        seg['tai_sui_branch']='午'
    elif i==23:
        chart['星曜宿度']['木星']['宿']='井'
    else:
        palace=next(iter(chart['落星']))
        chart['落星']['丑宮']=[chart['落星'][palace].pop()]
    row=check(i,chart,seg)
    assert row['state'] is False
    assert row['pool']=='excluded' and not row['notice']


@pytest.mark.parametrize('i',range(24))
def test_unknown(i):
    chart,seg=pilot.fixture(i)
    if i in (0,1,2,3,9,12,13,15):
        chart.pop('命宮')
    elif i in range(4,8) or i in range(16,20):
        seg['major_limit']='unresolved'
    elif i==8:
        chart['遲留逆伏']='木星順行、金星未標逆行'
    elif i==23:
        chart.pop('星曜宿度')
    else:
        chart['落星'][next(iter(chart['落星']))].pop()
    row=check(i,chart,seg)
    assert row['state']=='Unknown' and row['pool']=='withheld'


@pytest.mark.parametrize('i',range(24))
def test_counter_or_invariance(i):
    chart,seg=pilot.fixture(i)
    original=check(i,chart,seg)
    if i in (9,10,11):
        chart['晝夜']='晝'
        row=check(i,chart,seg)
        assert row['counters'][0]['result'] is True
        assert row['counters'][0]['effect'] in ('排除','限縮')
        assert row['受限分句'][0]['分句']==row['counters'][0]['target']
        assert not original['受限分句']
        del chart['晝夜']
        assert check(i,chart,seg)['pool']=='withheld'
    else:
        chart['月份']='四月'
        assert check(i,chart,seg)==original


def test_stop_threshold():
    rows=[dict(未知=i<4,保留=i<4) for i in range(10)]
    assert not pilot.stop(rows)
    assert pilot.stop([]) and pilot.stop(rows[:-1])
    rows[6]['保留']=True
    assert pilot.stop(rows)
    data=pilot.report()
    assert len(data['明細'])==96
    assert data['彙總']['全部']['未知']==14
    assert data['彙總']['全部']['保留']==14
    assert not data['停擴'] and len(data['彙總'])==7
    assert data['彙總']['全部']['含分句限制']>14
    assert [(r['保留'],r['分母']) for r in data['分池'].values()]==[(6,56),(8,40)]


def test_unknown_transit_even_under_not_or_in_counter():
    chart,seg=pilot.fixture(0)
    seg.update(coverage={'各星採樣數':{'木星':1}},sampled_stars=['木星'],
               transit_sample_ids=['a'],observations=[dict(id='a',positions={'木星':'午'})])
    ctx=rules.context(chart,lookup.plan(chart),seg)
    atom=dict(op='transit_at',star='木星',branch='午',sample_id='a')
    assert rules.check_tree(atom,ctx)[0] is True
    assert rules.check_tree(dict(atom,branch='子'),ctx)[0] is False
    assert rules.check_tree(dict(atom,sample_id='b'),ctx)[0] is None
    for star in ['金星','水星','太陰','太陽','紫氣']:
        guard={'not':dict(atom,star=star)}
        expr={'any':[atom,guard]}
        assert rules.check_tree(guard,ctx)[0] is None
        result,trace=rules.check_tree(expr,ctx)
        assert result is True and trace[1]['result']=='Unknown' and star in trace[1]['reason']
        assert rules.check_tree({'all':[guard,dict(atom,branch='子')]},ctx)[0] is False
        assert rules.check_tree({'any':[guard,dict(atom,branch='子')]},ctx)[0] is None
        assert rules.check_tree({'all':[guard,atom]},ctx)[0] is None
        assert rules.index_keys(expr)['stars']==sorted({'木星',star})
        rule=dict(rules.catalog()[0],counter_condition=[
            dict(when=guard,effect='排除',source='合成',target_clause='合成')])
        assert rules.evaluate(rule,ctx)['pool']=='withheld'


def test_unknown_not_false_and_uncovered_empty():
    chart,seg=pilot.fixture(12)
    chart['落星']['子宮']=[]
    chart['落星'].pop('辰宮')
    assert check(12,chart,seg)['state']=='Unknown'
    ctx=rules.context(chart,lookup.plan(chart),seg)
    atom={'not':dict(op='motion_is',star='金星',value='順')}
    assert rules.check_tree(atom,ctx)[0] is None
    assert rules.check_tree({'any':[atom,dict(op='major_is',branch='卯')]},ctx)[0] is None
    with pytest.raises(ValueError):
        rules.check_tree({'op':'eval'},ctx)


def test_sources_and_audit_cli(tmp_path):
    rule=rules.catalog()[8]
    source=rule['source']
    chart,seg=pilot.fixture(8)
    chart['落星']={'寅宮':['木星'],'申宮':['金星']}
    path=tmp_path/'chart.json'
    path.write_text(json.dumps(chart))
    draft=tmp_path/'draft.md'
    cid=source['source_card_id']
    draft.write_text('本盤：木星在寅宮，金星在申宮。\n《三辰通載》「'+source['quote']+'」'+cid)
    entries={k:'未核：合成測試' for k,_ in lookup.CHECKS}
    entries['格局']=[cid]
    result=subprocess.run([sys.executable,lookup.__file__,'--audit','--chart',str(path),
        '--draft',str(draft),'--rule-check'],text=True,input=json.dumps(entries),capture_output=True,check=True)
    review=json.loads(result.stdout)['條件核對']
    assert not review['specific_matches'] and review['excluded'][0]['rule_id']=='B1-09'
    assert review['可對應條件的直引數']==1
    cards={}
    lookup.audit(entries,cards)
    with pytest.raises(ValueError):
        rules.validate_source(dict(source,quote='合成錯句'),cards[cid])
    with pytest.raises(ValueError):
        rules.validate_source(dict(source,line=99),cards[cid])
    with pytest.raises(ValueError):
        rules.validate_source(dict(source,segment_sha256='0'*64),cards[cid])


def test_quote_without_limitation_never_qualifies():
    chart,seg=pilot.fixture(8)
    source=rules.catalog()[8]['source']
    location=(source['source_card_id'],source['book'],source['pages'],source['line'])
    result=rules.assess(chart,lookup.plan(chart),verified=[('木金同宮',location)])
    assert result['未建模直引數']==1 and not result['specific_matches']


def test_night_clause_marked_for_daylight():
    chart,segment=pilot.fixture(9)
    chart['晝夜']='晝'
    source=rules.catalog()[9]['source']
    location=(source['source_card_id'],source['book'],source['pages'],source['line'])
    proof=lookup.compact(source['quote'])
    result=rules.assess(chart,lookup.plan(chart),verified=[(proof,location)])
    assert result['需核對引用用途'][0]['受限分句'][0]['處置']=='限縮'
    assert result['需核對引用用途'][0]['受限分句'][0]['分句']=='金星入命喜夜生'


def test_unrelated_time_evidence_is_separate():
    chart,segment=pilot.fixture(16)
    result=rules.assess(chart,lookup.plan(chart),segment)
    assert any(r['rule_id']=='B1-17' for r in result['method_references'])
    assert not any(r['source']['source_card_id']=='42c3b5e4d35cd3f7' for r in result['specific_matches'])
    segment['conflict']=['太歲不一致']
    result=rules.assess(chart,lookup.plan(chart),segment)
    assert not any(r['scope']=='segment' for r in result['method_references'])


@pytest.mark.parametrize('i',[10,11,20,21,23])
def test_scope_note_is_not_missing_data(i):
    row=check(i,*pilot.fixture(i))
    assert row['scope_notes'] and not row['withheld_clauses']
    assert row['notice'] and row['claim_strength']=='local_trait'


def test_eclipse_candidates_are_not_conclusions():
    chart,seg=pilot.fixture(14)
    def signals():
        row=check(14,chart,seg)
        assert row['withheld_clauses'] and row['notice']
        return [signal['result'] for signal in row['review_signals']]
    assert signals()==['Unknown','Unknown']
    chart['落星'].update(卯宮=['羅睺'],酉宮=['計都'])
    assert signals()==[False,False]
    chart['落星']={'子宮':['羅睺','太陽'],'午宮':['計都','太陰']}
    assert signals()==[True,True]
    chart['命宮']='丑宮'
    assert signals()==[True,False]
