"""公開天文時刻與合成盤，不使用真人資料。"""
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'))
import natal_chart as nc
from natal_chart import birth_time as bt, limit_intervals as limits, sky, t, y

pytest.importorskip('astronomy')
SAMPLE = dict(local='2000-01-01T12:00:00', timezone='UTC', event_timezone='UTC',
              lat=0, lon=0, shen_method='reverse_you', time_basis='apparent',
              day_start='midnight', tongxian_base=10, xiaoxian_handover='birthday')


@pytest.mark.parametrize('stamp,ref',[
    ('2000-01-01T12:00',[280.3689092,223.3237860,271.8892699,241.5657794,327.9632921,25.2530685,40.3956366]),
    ('2025-03-20T09:01',[359.9996543,246.3528602,7.8907563,4.3245342,110.2495370,74.3183762,353.0750101]),
    ('2026-06-21T08:24',[89.9996519,173.2712264,113.6089701,129.1577045,54.6471182,118.1222036,13.7005890])])
def test_natal_jpl(stamp, ref):
    chart = nc.build(dict(SAMPLE,local=stamp))
    coords = chart['timeline']['natal_ect']
    assert len(coords)==len(chart['星曜宿度'])==11
    for name,expected in zip(('太陽','太陰','水星','金星','火星','木星','土星'),ref,strict=True):
        assert abs(sky.delta(coords[name],expected))<.01
    assert (coords['羅睺']-coords['計都'])%360==pytest.approx(180)
    for row in chart['timeline']['natal_stars']:
        assert sky.project(coords[row['星']],chart['config']['local_ephemeris'])==(row['支'],row['宮內度'])
    assert all(0<=v['度']<36 for v in chart['星曜宿度'].values())


@pytest.mark.parametrize('value',['2024-03-10T02:30','2024-11-03T01:30','2024-11-03T01:30+08:00','2024-11-03'])
def test_invalid_local(value):
    with pytest.raises(ValueError):
        bt.resolve(value,'America/New_York')


def test_fold_and_true_time():
    first,second=[bt.resolve('2024-11-03T01:30'+suffix,'America/New_York') for suffix in ('-04:00','-05:00')]
    assert second-first==timedelta(hours=1)
    assert bt.clocks(first,0,30)['mean']==datetime(2024,11,3,7,30)
    instant=bt.resolve(SAMPLE['local'],'UTC')
    clocks=bt.clocks(instant,0,0)
    assert -210<(clocks['apparent']-clocks['mean']).total_seconds()<-180


@pytest.mark.parametrize('month',range(12))
def test_solar_month(month):
    point,_,branch=bt.terms(2024)[month]
    before,after=[bt.pillars(point+timedelta(seconds=i),point,'midnight') for i in (-1,0)]
    assert before['月'][1]==t.BR[month] and after['月'][1]==t.BR[branch]
    assert (before['年']!=after['年'])==(month==1)
    if month==1:
        assert after['年']=='甲辰' and after['月']=='丙寅'


def test_day_rule():
    point=datetime(2000,1,6,23,30,tzinfo=y.UTC)
    assert bt.pillars(point,point,'midnight')['日']=='癸亥'
    assert bt.pillars(point,point,'zi')['時']=='甲子'
    assert bt.pillars(point,point,'zi')['日']=='甲子'


def test_ziqi_consistency():
    chart=nc.build(SAMPLE)
    rows=sky.annual_sample('2000-01-01',chart['config'])['stars']
    assert len(rows)==7
    for star in rows:
        assert star['ECT']==chart['timeline']['natal_ect'][star['name']]
    assert nc.lodge(1,1)=={'宿':'箕','度':0}
    assert nc.lodge(359,1)['宿']=='尾'


def test_motion_requires_source():
    data=nc.build(SAMPLE)['timeline']['排盤紀錄']['行度細節']
    assert data['土星']['行度']=='逆' and data['水星']['伏'] is None
    rule=dict(combust_lon_deg=12,station_deg_day=0.001,slow_deg_day=2)
    with pytest.raises(ValueError):
        nc.build(dict(SAMPLE,motion_rules={'水星':rule}))
    marked=nc.build(dict(SAMPLE,motion_rules={'水星':dict(rule,source='合成測試')}))
    assert '水星伏' in marked['遲留逆伏'] and '水星遲' in marked['遲留逆伏']


@pytest.mark.parametrize('base',[9,10,11])
def test_intervals_and_boundary(base):
    c=nc.build(dict(SAMPLE,tongxian_base=base))
    line=c['timeline']
    rows=y.major_rows(line,c['config'],c['命宮'])
    assert len(rows)==12 and rows[0][0]==y.instant(line['birth_instant'])
    assert all(a[1]==b[0] for a,b in zip(rows,rows[1:]))
    assert rows[0][1]==limits.after_months(rows[0][0],base*12+4*line['life_deg_in_palace'])
    line['major_intervals'][1]['start_utc']=line['birth_instant']
    with pytest.raises(ValueError):
        y.major_rows(line,c['config'],c['命宮'])


def test_last_day_and_leap_year():
    stamp=y.instant('2024-01-31T12:00Z')
    assert limits.after_months(stamp,1).day==29
    assert limits.after_months(stamp,2).day==31
    assert limits.after_months(stamp,1.5)==y.instant('2024-03-16T00:00Z')


def test_birthday_before_spring():
    c=nc.build(SAMPLE)
    assert c['年支']=='卯'
    rows=y.split_year(c,2001)['segments']
    assert rows[0]['small_limit']==c['命宮'][0]
    assert rows[1]['small_limit']==t.shift(c['命宮'][0],-1)
    assert rows[-1]['small_limit']==rows[1]['small_limit']
    other=nc.build(dict(SAMPLE,xiaoxian_handover='lichun'))
    sections=y.split_year(other,2001)['segments']
    assert sections[0]['small_limit']!=sections[-1]['small_limit']


def test_dongwei_target_runs_backwards():
    chart=nc.build(SAMPLE)
    first,second=chart['timeline']['major_intervals'][:2]
    segment=dict(start_utc=second['start_utc'],end_utc=second['end_utc'],precision='instant',
                 major_limit='亥',small_limit='辰',tai_sui_branch='午',太歲四動={},scenario_id='test',civil_year=2019)
    events=limits.crossings(chart,{'火星':335,'木星':355},[segment])
    assert [e['原星'] for e in events]==['木星','火星']


def test_cli():
    root=Path(nc.__file__).parent
    raw=subprocess.check_output([sys.executable,str(root/'natal_chart.py')],input=json.dumps(SAMPLE).encode())
    out=json.loads(subprocess.check_output([sys.executable,str(root/'chart_lookup.py'),
        '--scan-years','2020:2020','--local-ephemeris','--boundary-detail','--structure','all','--compare-years'],input=raw))
    assert all(not s['missing'] for s in out['逐年引動事實表'][0]['segments'])
    contacts=out['應期事實']
    assert len(contacts['可核本命黃經'])==11
    assert contacts['四餘連續求根']=={'啟用':True, '未啟用原因':[]}
    assert any('四餘連續求根已啟用' in s for s in contacts['限制'])
    hits=contacts['同經彙整']['時窗']
    assert hits and any(r['流曜'] in ('羅睺','計都','月孛','紫氣') for r in hits)
    for hit in hits:
        lo,hi=map(y.instant,hit['時窗UTC'])
        assert hi-lo<=timedelta(seconds=1)
        assert hit['來源'][0]['大限']!='unresolved'
    assert set(out['候選年比較']['精修層']['各宮'])=={'官祿','夫妻','財帛','田宅'}


def test_yuding_examples():
    # 《御定五星精義》4–5 頁的兩則寅時起例。
    assert nc.palaces('亥','子',t.idx('寅'),'reverse_you')==('子','巳')
    assert nc.palaces('亥','子',t.idx('寅'),'moon')==('子','子')


def test_short_section_and_cutoff():
    c=nc.build(SAMPLE)
    rows=y.split_year(c,2020,local=True,contact_detail=True)['segments']
    first=rows[0]
    assert first['短段補採UTC']=='2020-01-01T06:00:00Z'
    assert len(first['sampled_stars'])==7
    assert all(y.instant(first['start_utc'])<=y.instant(s)<y.instant(first['end_utc'])
               for s in first['transit_sample_ids'])
    c['timeline']['data_cutoff']='2019-12-31T23:59:59Z'
    assert not any(row['observations'] for row in y.split_year(c,2020,local=True)['segments'])


def test_segment_edge_and_stationary_guards():
    import contact_windows as cw
    c=nc.build(SAMPLE)
    stamp=y.instant('2020-01-01T12:00Z')
    segment=dict(start_utc='2020-01-01T00:00Z',end_utc='2020-01-02T00:00Z')
    rows=[dict(id=y.iso(stamp),positions={'火星':'午','木星':'午'})]
    samples=cw.contact_samples(rows,segment,c['config'],timedelta(days=5))
    assert len(rows)==1 and len(samples)==3
    assert [set(row['positions']) for row in (samples[0],samples[-1])]==[{'木星'}]*2
    assert y.instant(samples[-1]['id'])<y.instant(segment['end_utc'])
    assert cw.contact_samples(rows,segment,c['config'],timedelta(hours=1))==rows


def test_leap_birthday_and_unspecified_event_zone():
    c=nc.build(dict(SAMPLE,local='2000-02-29T08:00',event_timezone=None))
    rows=y.split_year(c,2023)['segments']
    assert all(s['small_limit']=='unresolved' for s in rows)
    assert '閏日生日缺平年規則' in rows[0]['missing']
    assert rows[0]['precision']==rows[-1]['precision']=='uncertain'


def test_no_hidden_profile_overrides():
    with pytest.raises(ValueError):
        nc.build(dict(SAMPLE, node_mode='true'))
    with pytest.raises(ValueError):
        nc.build(dict(SAMPLE,tongxian_base=8))
    with pytest.raises(ValueError):
        nc.build(dict(SAMPLE,lon=181))
    with pytest.raises(ValueError):
        nc.build(dict(SAMPLE,day_start='ambiguous'))


def test_only_natal_moon_placement_changes_body():
    a=nc.build(SAMPLE)
    b=nc.build(dict(SAMPLE,shen_method='moon'))
    assert a['身宮']!=b['身宮']
    assert '太陰' in b['落星'][b['身宮']]
    assert a['timeline']['natal_ect']==b['timeline']['natal_ect']
    assert a['timeline']['major_intervals']==b['timeline']['major_intervals']


def test_jing_end_uses_modern_degrees():
    table = sky.mansion_table()
    rows = table['mansions']
    first = next(i for i,r in enumerate(rows) if r['name']=='箕')
    rows = rows[first:] + rows[:first]
    index = next(i for i,r in enumerate(rows) if r['name']=='井')
    distance = sum(r['ecliptic'] for r in rows[:index+1]) - 0.1
    anchor = 271.0
    result = nc.lodge((anchor + distance*360/365.2575) % 360, anchor)
    assert result['宿']=='井'
    assert result['度']==pytest.approx(30.48479497340917, abs=1e-10)


def test_reprojected_life_and_body():
    chart = nc.build(SAMPLE)
    record = chart['timeline']['排盤紀錄']
    assert record['版本']['口徑']=='R92.2'
    assert '命宮支配太陽宮內度' in record['命身度說明']
    assert '身宮支配太陰宮內度' in record['命身度說明']
    for label,star in [('命','太陽'),('身','太陰')]:
        branch = chart[label+'宮'][0]
        angle = chart['timeline']['natal_ect'][star]
        projected = (30*(10-t.idx(branch)) + angle%30)%360
        assert projected!=pytest.approx(angle)
        item = nc.lodge(projected, record['箕初ECT'])
        assert chart[label+'度']==chart[label+'度主']+format(item['度'],'.9f')+'度'


@pytest.mark.parametrize('key,value',[
    ('node_mode','true'), ('apogee_mode','true'), ('apogee_mode','osculating'),
    ('ji_model','unspecified'), ('data_cutoff','2020-01-01T00:00Z')])
def test_continuous_extras_fallback(key,value):
    import contact_windows as cw
    c = nc.build(SAMPLE)
    target = c['timeline'] if key=='data_cutoff' else c['config']['local_ephemeris']
    target[key] = value
    report = cw.build(c,nc.ps.lookup.plan(c),[])
    status = report['四餘連續求根']
    assert status['啟用'] is False
    assert len(status['未啟用原因'])==1
    assert any('四餘連續求根未啟用' in s and status['未啟用原因'][0] in s for s in report['限制'])


def test_zero_degree_crossing_at_handover_belongs_to_next_interval():
    c = nc.build(SAMPLE)
    first,second = c['timeline']['major_intervals'][:2]
    def segment(row):
        return dict(start_utc=row['start_utc'],end_utc=row['end_utc'],precision='instant',
                    major_limit=row['branch'],small_limit='巳',tai_sui_branch='寅',太歲四動={},
                    scenario_id='test',civil_year=y.instant(row['start_utc']).year)
    coord = {'木星':0.0}
    assert first['branch']=='戌'
    assert not limits.crossings(c,coord,[segment(first)])
    hit, = limits.crossings(c,coord,[segment(first),segment(second)])
    assert hit['交界'] and hit['UTC']==second['start_utc']
    assert hit['大限']==second['branch'] and hit['原星支']==first['branch']
