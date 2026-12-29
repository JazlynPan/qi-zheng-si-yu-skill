"""公開年曆及合成盤，無需網路或私人盤面。"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'tools'), str(ROOT/'qi-zheng-si-yu/scripts')]
import r82_controls as controls
import year_boundaries as y
import timeline_calc as t
import local_ephemeris as sky


def test_blind_controls():
    windows = {str(i): 2000 for i in range(5)}
    choices = {k: 2002 for k in windows}
    truth = {k: 2000 + int(k) for k in windows}
    out = controls.summarize(windows, choices, choices, truth)
    assert out['固定第三年'] == dict(精確命中=1, 一年內=3, MAE=1.2)
    assert out['均勻隨機期望命中數與年差'] == dict(精確命中=1, 一年內=2.6, MAE=1.6)
    assert out['星曆組'] == out['固定第三年']
    assert '2000' not in json.dumps(out)
    with pytest.raises(ValueError):
        controls.summarize(windows, choices, choices, {})
    with pytest.raises(ValueError):
        controls.summarize(*[dict(a=2000)]*4)


# 日本國立天文台「暦要項」立春，中央標準時 UTC+09，原表至分鐘。
# https://eco.mtk.nao.ac.jp/koyomi/yoko/YYYY/rekiyouYY2.html
@pytest.mark.parametrize('year,day,clock', [
    (2004,4,'20:56'), (2006,4,'08:27'), (2008,4,'20:00'), (2010,4,'07:48'),
    (2012,4,'19:22'), (2014,4,'07:03'), (2016,4,'18:46'), (2018,4,'06:28'),
    (2020,4,'18:03'), (2022,4,'05:51'), (2025,3,'23:10'), (2026,4,'05:02')])
def test_naoj(year, day, clock):
    pytest.importorskip('astronomy')
    ref = y.instant(f'{year}-02-{day:02}T{clock}:00+09:00')
    stamp, residual, _ = sky.lichun_utc(year)
    assert abs((stamp-ref).total_seconds()) <= 120
    assert abs(residual) <= 1e-5
    for sec in (-1,0,1):
        point = stamp+timedelta(seconds=sec)
        line = dict(target_year=year, as_of=y.iso(point))
        rows = y.split_year(dict(timeline=line, config={'tai_sui_boundary':'lichun'}),year)['segments']
        assert [s['tai_sui_year'] for s in rows if s.get('as_of')] == [year-int(sec<0)]


@pytest.fixture
def chart():
    pytest.importorskip('astronomy')
    return dict(盤別='個人本命', 命宮='子宮', 年支='午', 落星={'寅宮':['木星']},
        timeline=dict(birth_year=1990, birth_instant='1990-06-15T08:30:00+08:00',
                      xiaoxian_source='合成測試', target_year=2025, life_deg_in_palace=12),
        config=dict(event_timezone='Pacific/Honolulu', birth_timezone='Asia/Taipei',
                    xiaoxian_start='ming', xiaoxian_handover='birthday',
                    coord_system='ECT', degree_model='uniform_30', xiu_system='回歸今宿',
                    local_ephemeris=dict(zero_branch='戌', branch_step=-1, utc_time='9:5', step_days=15)))


def test_independent_clocks(chart):
    first, other, common, after = y.split_year(chart,2025)['segments']
    assert first['start_utc']==other['start_utc']=='2025-01-01T10:00:00Z'
    assert first['end_utc']==other['end_utc']==common['start_utc']
    assert first['tai_sui_year']==2025 and other['tai_sui_year']==2024
    assert first['small_limit']==other['small_limit']==common['small_limit']!=after['small_limit']
    assert common['end_utc']==after['start_utc']=='2025-06-15T00:30:00Z'
    chart['config']['event_timezone']='Asia/Taipei'
    assert y.split_year(chart,2025)['segments'][-1]['start_utc']==after['start_utc']
    del chart['config']['birth_timezone']
    assert all(s['small_limit']==y.UNKNOWN for s in y.split_year(chart,2025)['segments'])


def test_external_major(chart):
    chart['config'].update(limit_year_boundary='external', tongxian_base=10,
                           limit_system='dongwei_100_5',tongxian_method='degree_split')
    stamp = y.iso(sky.lichun_utc(2025)[0])
    cfg = dict(degree_model='uniform_30', tongxian_base=10, source='合成測試')
    rows = [dict(cfg,index=2,branch='寅',start_utc='2014-02-03T00:00:00Z',end_utc=stamp),
            dict(cfg,index=3,branch='卯',start_utc=stamp,end_utc='2035-02-03T00:00:00Z')]
    chart['timeline']['major_intervals']=rows
    a, b, c, d = y.split_year(chart,2025)['segments']
    assert a['major_limit']==b['major_limit']=='寅' and c['major_limit']==d['major_limit']=='卯'
    assert set(c['boundary_reasons'])=={'立春','大限'}
    rows[1]['start_utc']='2025-03-01T00:00Z'
    with pytest.raises(ValueError,match='連續'):
        y.split_year(chart,2025)


def test_missing_zone(chart):
    del chart['config']['event_timezone']
    chart['config']['tai_sui_boundary']='civil'
    rows=y.split_year(chart,2025)['segments']
    assert rows[0]['precision']==rows[-1]['precision']=='uncertain'
    assert rows[0]['end_utc']=='2025-01-01T14:00:00.000001Z'
    assert rows[-1]['start_utc']=='2025-12-31T10:00:00Z'
    assert all(a['end_utc']==b['start_utc'] for a,b in zip(rows,rows[1:]))


@pytest.mark.parametrize('day',[datetime(2024,3,10,2,30),datetime(2024,11,3,1,30)])
def test_wall_clock(day):
    with pytest.raises(ValueError):
        y.wall_clock(day,y.zone('America/New_York'))


def test_across_december():
    origin=datetime(2024,11,15,tzinfo=timezone.utc)
    star={'火星':dict(palace='未',motion='順')}
    chain=[(origin+timedelta(days=i),star) for i in (0,21,42,59,60,71)]
    assert not y.qualify_mars(chain[:4])
    assert len(y.qualify_mars(chain[:5]))==5
    got=y.segment_samples(chain,y.qualify_mars(chain),y.year_start(2025,None),y.year_start(2026,None),{})
    assert got['coverage']['各星採樣數']['火星']==3
    assert got['transits'][0]['採樣次數']==3
    for change in ({}, {'火星':dict(palace='申',motion='順')}):
        chain[2]=(chain[2][0],change)
        assert not y.qualify_mars(chain)
    chain[2]=(chain[2][0],{'火星':dict(palace='申',motion='留')})
    assert list(y.qualify_mars(chain))==[chain[2][0]]


def test_cli_consistency(chart):
    def run(*args):
        p=subprocess.run([sys.executable,str(ROOT/'qi-zheng-si-yu/scripts/chart_lookup.py'),
                          '--boundary-detail','--local-ephemeris',*args],input=json.dumps(chart),
                         text=True,capture_output=True,check=True)
        return json.loads(p.stdout)
    single=run('--plan')['segments']
    many=run('--scan-years','2024:2025')['逐年引動事實表'][1]['segments']
    assert single==many
    assert any(row['transits'] for row in many)
    assert all('太陽' not in row['sampled_stars'] for row in many)
    assert 'segments' not in t.scan_years(chart,2025,2025)[0]


@pytest.mark.parametrize('value',['1990-06-15','1990-06-15T08:30:00',None])
def test_no_inferred_birthday(chart,value):
    chart['timeline']['birth_instant']=value
    assert all(row['small_limit']==y.UNKNOWN for row in y.split_year(chart,2025)['segments'])


def test_conflicting_birth_offset(chart):
    chart['timeline']['birth_instant']='1990-06-15T08:30:00+05:00'
    with pytest.raises(ValueError,match='偏移'):
        y.split_year(chart,2025)


def test_leap_day_and_convention(chart):
    chart['timeline'].update(birth_year=1992,birth_instant='1992-02-29T00:30Z')
    assert all(r['small_limit']==y.UNKNOWN for r in y.split_year(chart,2025)['segments'])
    chart['config'].update(xiaoxian_handover='lichun',tai_sui_boundary='civil')
    a,b=y.split_year(chart,2025)['segments']
    assert a['small_limit']!=b['small_limit'] and a['tai_sui_branch']==b['tai_sui_branch']


@pytest.mark.parametrize('offset,uncertain',[(14,True),(15,False),(-14,True),(-15,False)])
def test_zone_limit(chart,offset,uncertain):
    del chart['config']['event_timezone']
    edge=y.year_start(2025 if offset>0 else 2026,None)
    chart['timeline']['as_of']=y.iso(edge+timedelta(hours=offset))
    active=[s for s in y.split_year(chart,2025)['segments'] if s.get('as_of')]
    assert active and all((s['precision']=='uncertain')==uncertain for s in active)


def test_filtered_mars_still_leaves(chart):
    a=y.year_start(2025,None)
    stamps=[a+timedelta(days=i) for i in (0,15,30)]
    chain=[(stamp,{'火星':dict(palace=p,motion=m)}) for stamp,p,m in
           zip(stamps,'午未午','逆順逆')]
    result=y.segment_samples(chain,y.qualify_mars(chain),a,a+timedelta(days=60),{})
    assert len(result['transits'][0]['採樣區段'])==2


def test_legacy_and_cutoff(chart):
    chart['timeline'].update(data_cutoff='2025-02-01T00:00Z')
    rows=y.split_year(chart,2025,True)['segments']
    assert all(not r['sampled_stars'] for r in rows if r['start_utc']>'2025-02-01')
    assert sky.annual_sample('2025-01-01',chart['config'])['stars']


def test_cli_time_rules(chart):
    conf=chart['config']
    conf.update(limit_year_boundary='external',limit_system='dongwei_100_5',
                tongxian_method='degree_split',tongxian_base=10)
    chart['timeline']['major_intervals']=[dict(index=3,branch='卯',source='合成',
        start_utc='2024-01-01T00:00Z',end_utc='2027-01-01T00:00Z',
        degree_model='uniform_30',tongxian_base=10)]
    chart['timeline'].update(tai_sui_branch='子',as_of='2025-05-10T12:00Z')
    p=subprocess.run([sys.executable,str(ROOT/'qi-zheng-si-yu/scripts/chart_lookup.py'),
        '--rule-check','--boundary-detail','--scan-years','2025:2025'],text=True,
        input=json.dumps(chart),capture_output=True,check=True)
    out=json.loads(p.stdout)
    # 木星在寅而命宮在子，不能引用「木星守命」。
    assert any(r['rule_id']=='B1-01' for r in out['條件核對']['excluded'])
    row=next(s for s in out['逐年引動事實表'][0]['segments'] if s.get('as_of'))
    assert row['conflict']
    held=[v['rule_id'] for v in row['條件核對']['withheld']]
    assert held==[f'B1-{n:02}' for n in (5,6,7,8,17,18,19,20)]+[f'B2-{n}' for n in range(91,97)]


def test_mars_no_implicit_gap_bridge():
    start=y.instant('2024-11-15T00:00Z')
    def point(day, motion='順'):
        return start+timedelta(days=day),{'火星':dict(palace='卯',motion=motion)}
    assert not y.qualify_mars([point(0),point(66)])
    assert not y.qualify_mars([point(i) for i in (0,20,41,60)],max_step=20)
    assert len(y.qualify_mars([point(i) for i in (0,20,40,60)],max_step=20))==4
    assert len(y.qualify_mars([point(0),point(66,'逆'),point(96),point(126)]))==3
    with pytest.raises(ValueError):
        y.qualify_mars([point(1),point(0)])
    with pytest.raises(ValueError):
        y.qualify_mars([],max_step=31)
