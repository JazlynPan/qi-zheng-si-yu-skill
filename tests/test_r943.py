"""固定合成盤、人工交節與幾何；不需要外部資料。"""
from datetime import timedelta
import json
import subprocess
import sys

import pytest

from test_r91_year_comparison import SCRIPTS, cli
from tools import r94_matrix as matrix
import short_windows as sw


def season(instant,month):
    return sw.season(dict(config=dict(solar_month_branch=month),
                          timeline=dict(birth_instant=sw.iso(instant))))


@pytest.mark.parametrize('month,i,expected', [('辰',4,'木星'),('未',7,'火星'),('戌',10,'金星'),('丑',1,'水星')])
def test_exact_cut(month,i,expected):
    pytest.importorskip('astronomy')
    term=sw.birth_time.terms(2026)[i][0]
    cut=term-18*sw.DAY
    a=season(cut-timedelta(microseconds=1),month)
    assert a['season_ruler_consensus']=='split'
    assert (a['十八日說'],a['整月說'])==(expected,'土星')
    for instant in (cut,term-timedelta(microseconds=1)):
        b=season(instant,month)
        assert b['season_ruler_consensus']=='shared'
        assert b['十八日說']==b['整月說']=='土星'
    assert season(term,month)['season_ruler_consensus']=='unknown'
    assert season(term,sw.ps.t.shift(month,1))['十八日說']!='土星'


def test_mismatch_does_not_backfill():
    assert sw.season(dict(config={},timeline={}))['season_ruler_consensus']=='unknown'
    assert sw.states('土星')['水星']=='衰極'
    assert sw.states('水星')['水星']=='得令'
    assert sw.ps.season_hint('水星','丑')=='季月另核'


@pytest.mark.parametrize('d,side,hidden',[(-10,'君前',True),(10,'君後',True),(10.001,'君後',False),(0,'同經',True)])
def test_visibility(d,side,hidden):
    r=sw.visibility('金星',d,-.02,dict(combust_lon_deg=10,station_deg_day=.02,source='合成'))
    assert (r['日側'],r['伏'],r['行度'])==(side,hidden,'留')


def test_different_visibility_and_no_implicit_station():
    r,v=[sw.visibility(s,12,-.01,{}) for s in sw.FAST]
    assert r['伏'] and not v['伏'] and r['行度']=='逆'
    assert r['伏界依據']!=v['伏界依據']


def test_zero_crossing_and_no_opposite_false_root(monkeypatch):
    x=sw.utc('2024-01-01T00:00:00Z')
    monkeypatch.setattr(sw,'lon',lambda s,t:(359+(t-x)/sw.DAY)%360)
    track=sw.track('金星',x,x+3*sw.DAY)
    assert list(sw.crossings('金星',track,0))==[x+sw.DAY]
    assert not list(sw.crossings('金星',track,180))
    assert not list(sw.crossings('金星',track,2))


def test_station_inside_day_splits_double_pass(monkeypatch):
    start=sw.utc('2024-01-01T00:00:00Z')
    monkeypatch.setattr(sw,'lon',lambda s,t:120+((t-start)/sw.DAY-1.25)**2)
    points=sw.track('水星',start,start+3*sw.DAY)
    assert len(list(sw.crossings('水星',points,120.01)))==2


def test_windows_connected_component(monkeypatch):
    start=sw.utc('2024-01-01T00:00:00Z')
    monkeypatch.setattr(sw,'lon',lambda s,t:100+(t-start)/sw.DAY)
    for star in sw.FAST:
        visits=list(sw.visits(star,sw.track(star,start,start+20*sw.DAY),110,{},start,start+20*sw.DAY))
        assert len(visits)==1
        a,b=map(sw.utc,visits[0]['星性窗'])
        assert (a-start,b-start)==((10*sw.DAY,40*sw.DAY) if star=='水星' else (5*sw.DAY,15*sw.DAY))


def test_repeat_does_not_promote_first_or_two_forward():
    rows=[dict(行度=x) for x in '順逆順']
    sw.mark_returns(rows)
    assert [r['逆行重訪'] for r in rows]==[False,True,True]
    rows=[dict(行度=x) for x in '順順']
    sw.mark_returns(rows)
    assert not any(r['逆行重訪'] for r in rows)


def test_coactivation_and_blockers():
    x=sw.utc('2024-01-01T00:00:00Z')
    hit=dict(UTC=sw.iso(x),星性窗=[sw.iso(x),sw.iso(x+sw.WINDOW)],行度='逆',逆行重訪=True,伏=False,星='水星')
    events=[(x-sw.WINDOW,'大限頂度','木星')]
    f,_=sw.flags(hit,events)
    assert f['嚴交集'] and not f['星性嚴交集']
    assert not sw.flags(dict(hit,伏=True),events)[0]['嚴交集']
    assert not sw.flags(hit,[(x,'大限頂度','水星')])[0]['共振']
    assert not sw.flags(hit,[(x+sw.WINDOW+timedelta(seconds=1),'換歲填',None)])[0]['共振']
    assert not sw.flags(dict(hit,逆行重訪=False),events)[0]['嚴交集']


def test_year_boundary_is_an_instant_not_every_day():
    w=dict(缺項=[],採樣核對='已核',起='2025-01-01T00:00:00Z',迄='2025-01-15T00:00:00Z',太歲='辰')
    cut='2025-02-03T14:00:00Z'
    second=dict(w,起=w['迄'],迄=cut)
    third=dict(w,起=cut,迄='2026-01-01T00:00:00Z',太歲='巳')
    assert sw.anchors([w,second,third],{},'巳')==[(sw.utc(cut),'換歲填',None)]
    assert not sw.anchors([w,third],{},'巳')


def test_blockers_are_not_causal_claims():
    row=dict(年度方向='待核',缺項=[],引動=[dict(路徑='同星相併候選')])
    b=sw.blockers(row,'木星',True)
    assert b['分桶']=='未見合格內會' and b['僅同支'] and b['季月另核']
    assert b['未採樣直接恩難']==['水星','金星']
    row['引動'].append(dict(路徑='入主星度',保留=['甲','乙']))
    assert sw.blockers(row,'木星',False)['分桶']=='多重保留'


def test_cli_study_only():
    pytest.importorskip('astronomy')
    _,birth,start=list(matrix.m.inputs())[32]
    chart=sw.ab.natal.build(birth)
    args=['--scan-years',f'{start}:{start}','--structure','career','--boundary-detail',
          '--compare-years','--local-ephemeris','--refine-years','--annual-balance']
    result=cli(chart,*args,'--short-windows')
    study=result.pop('短窗研究')
    assert result==cli(chart,*args)
    assert study['季土']['節月']=='辰'
    assert study['各宮']['官祿']['年界']['lichun'][0]['年份']==start
    del chart['timeline']['natal_ect']
    assert cli(chart,*args,'--short-windows')['短窗研究']['待核']


def test_opt_in():
    r=subprocess.run([sys.executable,str(SCRIPTS/'chart_lookup.py'),'--short-windows'],
                     input=json.dumps({}),capture_output=True,text=True)
    assert r.returncode==2 and '--annual-balance' in r.stderr


@pytest.mark.parametrize('rule',[{'station_deg_day':0.1},{'source':'x','station_deg_day':-1},
                                 {'source':'x','combust_lon_deg':float('nan')},
                                 {'source':'x','combust_lon_deg':181}])
def test_no_implicit_or_invalid_threshold(rule):
    with pytest.raises(ValueError):
        sw.visibility('水星',10,.2,rule)


def test_no_splicing_across_visits():
    base=dict(宮主=dict(星='木星'),受制證據=[],缺星={})
    p=dict(支='亥',原守=['木星'],四動='填',流孛旁證=None)
    windows=[dict(分段=1,逐點=[p])]
    row=dict(引動=[],缺項=[])
    x=sw.utc('2026-01-15T00:00:00Z')
    def hit(repeat,near):
        h=dict(UTC=sw.iso(x),星性窗=[sw.iso(x),sw.iso(x+sw.WINDOW)],行度='順',
               逆行重訪=repeat,伏=False,星='水星',分段=1,支='亥',原星='木星')
        h['條件']=sw.flags(h,[(x,'換歲填',None)] if near else [])[0]
        return h
    a=sw.evaluate(row,[hit(True,False),hit(False,True)],windows,base,'木星')
    assert a['消融']['去伏重訪']==a['消融']['去伏共振']=='吉'
    assert a['合併短窗']=='待核'
    assert sw.evaluate(row,[hit(True,True)],windows,base,'木星')['合併短窗']=='吉'


def test_moon_sun_outside_season_table():
    assert not {'太陽','太陰'}.intersection(sw.states('土星'))
