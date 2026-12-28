"""合成盤，不載入真人資料。"""
import sys
from copy import deepcopy
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'))
import chart_import as ci
import chart_lookup as c
import evidence_formatter as fmt
import evidence_routes as routes
import timeline_calc as t


def natal():
    return dict(命宮='亥宮',年支='戌',落星={'子宮':[], '午宮':['月孛'], '寅宮':['土星','羅睺']},
                timeline=dict(birth_month=4,birth_year=2000,life_deg_in_palace=12,
                              target_year=2014,tai_sui_branch='午'))


def current(raw, samples=None):
    chart=ci.normalize(raw,transits=samples)
    return c.plan(chart)['timeline']['算表'][0]['現行']


def sample(day, palace='午', motion='順'):
    return dict(date=day,q=dict(stars=[dict(name='木星',palace=palace),
                                      dict(name='火星',palace='午',motion=motion)]))


def test_one_vote():
    samples=[sample('2014-'+d) for d in ('11-04','08-04','02-04','05-04')]
    for s in samples:
        s['q']['stars'].pop()
    def brief(group):
        return current(natal(),group)['太歲']['證據簡報']
    before,after=brief(samples[:1]),brief(samples)
    assert before['次要孤證']==after['次要孤證']
    row,=after['流曜複核']
    assert row['採樣範圍']==['2014-02-04','2014-11-04'] and row['採樣次數']==4
    samples[0]['q']['stars'][0]['palace']='寅'
    assert len(brief(samples)['流曜複核'])==2


@pytest.mark.parametrize('field',['q','qizheng','meta',None])
@pytest.mark.parametrize('clock,minutes',[('9:05',5),('1995-01-03 08:58:00',2),
                                          ('1995-01-03T08:58:00+08:00',2)])
def test_time(field,clock,minutes):
    raw=natal()
    data=dict(trueSolarTime=clock)
    raw.update({field:data} if field else data)
    row,=ci.normalize(raw)['boundary_warning']
    assert row['距時辰界分鐘']==minutes


def test_both_spans():
    raw=natal()
    raw['life']=dict(palace='亥',palaceDegree=1.5)
    warning,=ci.normalize(raw)['boundary_warning']
    assert warning['試算宮幅']==[30,30.4375]
    raw['life']['palaceDegree']=29
    assert len(ci.normalize(raw)['boundary_warning'])==2


@pytest.mark.parametrize('day,n',[('2014-01-02',0),('2014-03-01',0),('2014-03-02',2)])
def test_mars_cutoff(day,n):
    series=[sample(day),sample('2014-01-01')]
    for group in (series,series[::-1]):
        rows=ci.normalize(natal(),transits=group)['timeline']['transit_planets']
        assert sum(r['星']=='火星' for r in rows)==n


@pytest.mark.parametrize('day',[None,'','2014-02-30','2015-04-01'])
@pytest.mark.parametrize('target',[None,2014])
def test_year_isolation(day,target):
    raw=natal()
    raw['timeline']['target_year']=target
    series=[sample('2014-01-01'),sample(day)]
    for group in (series,series[::-1]):
        with pytest.raises(ValueError):
            ci.normalize(raw,transits=group)


@pytest.mark.parametrize('branch,move',[('午','填'),('子','沖'),('寅','吊'),('未','迎')])
def test_lord_moves(branch,move):
    # 沖限的原局子宮必空，沖的例子只可能是流土。
    raw=natal()
    raw['落星']['寅宮']=[]
    transit=None
    if branch=='子':
        transit=[dict(date='2014-05-01',stars=[dict(name='土星',palace='子')])]
    else:
        raw['落星'].setdefault(branch+'宮',[]).append('土星')
    alert=current(raw,transit)['優先警示']
    assert move in alert['限主引動'][0] and alert['凶餘']==['月孛']


def test_purple_rescue():
    raw=natal()
    raw['落星']['午宮']=['紫氣']
    now=current(raw)
    assert now['優先警示']['吉餘']==['紫氣'] and not now['優先警示']['凶餘']
    assert not now['太歲']['證據簡報']['未解衝突']


def test_flow_only_fill():
    raw=natal()
    raw['落星']['午宮']=[]
    now=current(raw,[sample('2014-01-01')])
    assert now['優先警示']['填實來源']==['流木星']


def test_scan():
    d=ci.normalize(natal(),transits=[sample('2014-01-01'),sample('2014-02-01')])
    d['timeline']['elapsed_years']=50
    original=deepcopy(d)
    rows=t.scan_years(d,2013,2015)
    assert d==original
    assert [r['太歲'] for r in rows]==list('巳午未')
    assert [r['小限'] for r in rows]==list('辰卯寅')
    assert [r['流曜已接入'] for r in rows]==[False,True,False]
    assert all(len(r['情境'])==6 for r in rows)
    prev,now,later=(r['情境'][0] for r in rows)
    assert prev['大限']=='亥' and now['大限']=='子' and now['跨宮']
    assert now['距入界度']==0 and now['距出界度']==30
    assert now['限主四動'][0]['動']=='吊' and now['太歲四動']['午']=='填'
    assert not later['流曜'] and now['流曜'][0]['採樣次數']==2
    assert now['交界事實']['凶餘']==['月孛']
    with pytest.raises(ValueError):
        t.scan_years(d,2015,2013)


@pytest.mark.parametrize('tai,birth,other,expected',[
    ('寅','午','卯',True), ('午','戌','戌',True), ('午','戌','卯',False), ('寅','戌','卯',False)])
def test_empty_career(tai,birth,other,expected):
    raw=natal()
    raw['年支']=birth
    raw['timeline']['tai_sui_branch']=tai
    raw['落星']['寅宮']=[]
    raw['落星'][other+'宮']=['木星']
    assert ('轉譯提醒' in current(raw)['太歲']['證據簡報'])==expected


def test_missing():
    raw=dict(命宮='午宮',stars=[dict(name=s,palace='子' if s=='計都' else '午')
                              for s in c.FULL.values() if s!='月孛'])
    d=ci.normalize(raw)
    assert d['missing_stars']==c.plan(d)['missing_stars']==['月孛']
    assert len(d['timeline']['natal_stars'])==10


def test_measurement():
    facts=dict(星宮查詢=[(name,'午宮') for name in c.FULL.values()],宿度原標={})
    phrases='日居午 月入申 木入寅 火躔井 土守命 金臨巳 水照命 羅犯月 計會土 孛羅夾 氣克土 炁照命'.split()
    general=('木星若在午宮',routes.SOURCES['宮位'][0])
    result=fmt.specificity(phrases+[general,general,'月初計日','十二宮之論皆以宮主度主而論'],facts)
    assert result['通則數']==1 and result['專盤數']==len(phrases) and result['其他引文數']==2


def test_inactive_transits_remain_in_inventory():
    chart=ci.normalize(natal(),transits=[sample('2014-02-01','卯')])
    row,=t.scan_years(chart,2014,2014)
    assert row['已接入流曜'][0]['動'] is None
    assert not row['情境'][0]['流曜']


def test_distinct_years_in_fact_table():
    chart=ci.normalize(natal())
    del chart['timeline']['target_year']
    chart['timeline']['transit_planets']=[dict(星='土星',支='寅',年份=y,採樣=f'{y}-01-01')
                                       for y in (2014,2015)]
    rows=t.scan_years(chart,2014,2015)
    assert [r['已接入流曜'][0]['採樣次數'] for r in rows]==[1,1]
