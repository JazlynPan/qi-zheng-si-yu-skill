"""分段採樣、位置缺口與實算同經窗。只有工程合成資料。"""
import json
from datetime import timedelta
from pathlib import Path
import pytest
from test_r83_career import chart, segment, y, cli, lookup, move
import contact_windows as cw


def fake(days, star='木星', step=10):
    seg=segment()
    a=y.instant(seg['start_utc'])
    chain=[(a+timedelta(days=i),{} if not loc else
            {star:dict(palace=loc,motion=motion,ECT=lon)}) for i,loc,motion,lon in days]
    seg.update(y.segment_samples(chain,y.qualify_mars(chain,max_step=step),
               a,y.instant(seg['end_utc']),{},contact_detail=True))
    return seg


def read(chart,seg,step=10):
    ctx=cw.ps.rc.context(chart,lookup.plan(chart))
    return cw.visits(ctx,seg,{},timedelta(days=step))


def test_left_and_returned(chart):
    r=read(chart,fake([(0,'寅','順',10),(5,'寅','留',11),(10,'丑','逆',9),(20,'寅','順',10)]))
    first,middle,last=r['過宮']
    assert [p['離宮後重訪'] for p in r['過宮']]==[False,False,True]
    assert first['離開窗']==middle['進入窗'] and middle['離開窗']==last['進入窗']
    assert first['進入窗'] is last['離開窗'] is None
    assert first['次數']==2 and [p['行度'] for p in first['行度變化']]==['順','留']
    assert first['原流同星'] and '命宮主' in first['本主']
    assert not first['精確同經'] and first['缺本命黃經']


@pytest.mark.parametrize('gap', [[],[(6,None,None,None)]])
def test_no_connection_across_gap_or_missing_row(chart,gap):
    seg=fake([(0,'寅','順',1),*gap,(12,'寅','逆',359)])
    a,b=read(chart,seg)['過宮']
    assert a['離開窗'] is b['進入窗'] is None and not b['離宮後重訪']
    seg['precision']='uncertain'
    assert not read(chart,seg)['過宮']


def test_bad_counts_and_mars_qualification(chart):
    seg=fake([(0,'子','順',1),(8,'子','逆',2)],'火星')
    event,=read(chart,seg)['過宮']
    assert event['次數']==1 and event['採樣首尾'][0].startswith('2025-03-09')
    seg['coverage']['各星採樣數']['火星']=99
    assert not read(chart,seg)['過宮']


@pytest.mark.parametrize('a,b,p,expected',[(359,1,0,1),(179,181,0,0),(1,2,0,0)])
def test_node_brackets_not_exact(a,b,p,expected):
    seg=fake([(0,'巳',None,a),(5,'巳',None,b)],'計都')
    run,=cw.track(seg['observations'],'計都',timedelta(days=7))
    result=cw.describe(run,{'太陰':p},None)
    assert len(result['跨越候選窗'])==expected and not result['精確同經']


def example():
    chart=json.loads((Path(__file__).parents[1]/'docs/檢查/R83_事業合成盤.json').read_text())
    move(chart,'水星','巳')
    chart['timeline']['natal_ect']={'水星':177.4}
    return chart


def test_local_two_exact_crossings_and_shared_segment():
    pytest.importorskip('astronomy')
    c=example()
    opts=['--boundary-detail','--local-ephemeris','--contact-windows']
    a=cli(c,'--plan',*opts)['應期事實']
    b=cli(c,'--scan-years','2028:2028',*opts)['應期事實']
    assert a==b
    civil,lichun,*_=a['分段']
    visit=civil['過宮'][0]
    assert visit['太歲四動']=='未見四動'
    checks=visit['精確同經']
    assert len(checks)==2 and checks==lichun['過宮'][0]['精確同經']
    for hit,day in zip(checks,['2028-01-03','2028-01-20']):
        left,right=hit['時窗']
        assert left.startswith(day) and hit['原星']=='水星'
        assert timedelta(0)<cw.instant(right)-cw.instant(left)<=timedelta(seconds=1)
        sides=[cw.sky.snapshot(t,annual=True)['七政']['木星']['黃經']-177.4 for t in (left,right)]
        assert sides[0]*sides[1]<=0


def test_no_ephemeris_keeps_unknown_and_default_output():
    pytest.importorskip('astronomy')
    c=example()
    a=cli(c,'--plan','--boundary-detail')
    b=cli(c,'--plan','--boundary-detail','--contact-windows')
    events=b.pop('應期事實')
    assert a==b
    assert all(s['狀態']=='未採樣' and not s['過宮'] for s in events['分段'])


def test_missing_model_and_wrong_palace():
    c=example()
    ctx=cw.ps.rc.context(c,lookup.plan(c))
    c['timeline']['natal_ect']['水星']=200
    with pytest.raises(ValueError,match='矛盾'):
        cw.targets(c,ctx)
    ctx['config']['degree_model']='unspecified'
    valid,pending=cw.targets(c,ctx)
    assert not valid and '水星' in pending


@pytest.mark.parametrize('value',[-1,360,True,float('nan'),'177.4'])
def test_invalid_ect(value):
    c=example()
    c['timeline']['natal_ect']['水星']=value
    with pytest.raises(ValueError,match='無效'):
        cw.targets(c,cw.ps.rc.context(c,lookup.plan(c)))


@pytest.mark.parametrize('star',['羅睺','計都','月孛','紫氣'])
def test_missing_point_convention(star):
    c=example()
    c['timeline']['natal_ect']={star:170}
    valid,pending=cw.targets(c,cw.ps.rc.context(c,lookup.plan(c)))
    assert not valid and star in pending


def test_preexisting_warning_prevents_precision():
    c=example()
    c['boundary_warning']=['宮界未定']
    valid,pending=cw.targets(c,cw.ps.rc.context(c,lookup.plan(c)))
    assert not valid and pending['水星']=='原盤標示交界待核'
