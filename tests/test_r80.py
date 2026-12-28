"""離線合成盤，外部驗算來源見 R80 報告。"""
import json
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'
sys.path.insert(0,str(SCRIPTS))
import local_ephemeris as e
from chart_import import explicit_config


@pytest.fixture
def ae():
    pytest.importorskip('astronomy')
    return e.engine()


@pytest.fixture
def chart():
    opts=dict(zero_branch='戌',branch_step=-1,utc_time='12:00:00',step_days=30,
              node_mode='mean',apogee_mode='mean')
    cfg=dict(coord_system='ECT',degree_model='uniform_30',xiu_system='回歸今宿',
             node_convention='rahu_descending',local_ephemeris=opts)
    return dict(盤別='個人本命',命宮='亥宮',年支='戌',落星={'午宮':['月孛'],'寅宮':['土星','羅睺']},
                timeline=dict(birth_year=1990,life_deg_in_palace=12,birth_month=4),config=cfg)


@pytest.mark.parametrize('name,before,center,after',[
    ('太陽',279.8592049,280.3689092,280.8786379),
    ('太陰',217.2933209,223.3237860,229.3171907),
    ('水星',271.1117994,271.8892699,272.6680612),
    ('金星',240.9614017,241.5657794,242.1704420),
    ('火星',327.5754592,327.9632921,328.3511322),
    ('木星',25.2331086,25.2530685,25.2738722),
    ('土星',40.4058374,40.3956366,40.3858934)])
def test_horizons(ae,name,before,center,after):
    row=e.snapshot('2000-01-01T12:00:00Z')['七政'][name]
    assert abs(row['黃經']-center)<.002
    assert row['日速']*(after-before)>0
    assert abs(row['日速']-(after-before))<.002


@pytest.mark.parametrize('utc,reference',[
    ('2000-01-01T12:00:00Z',[125.0445,123.9521,263.3533,252.9617,288.5302]),
    ('2025-03-20T09:01:00Z',[357.3470,357.3825,209.3653,217.4751,252.7208]),
    ('2026-06-21T08:24:00Z',[333.0956,331.9181,260.3852,248.4569,268.8416])])
def test_report(ae,utc,reference):
    pts=e.snapshot(utc)['四餘參考']
    assert [pts[k] for k in '平升交點 真升交點 平遠地點 瞬時遠地點 紫氣距箕初'.split()]==pytest.approx(reference,abs=.000051)


def test_projection(chart):
    cfg=chart['config']
    assert explicit_config({},cfg)['local_ephemeris']==cfg['local_ephemeris']
    assert e.project(360,cfg['local_ephemeris'])==('戌',0)
    assert e.project(30,cfg['local_ephemeris'])==('酉',0)
    assert e.delta(1,359)==2 and e.delta(359,1)==-2
    assert e.motion(-.01,.01)=='留' and e.motion(-.01,None)=='逆'


def test_gaps():
    def row(i,b):
        return dict(date=str(i),stars=[dict(name='火星',palace=b)] if b else [])
    assert len(e.brackets([row(i,b) for i,b in enumerate(['子','丑','子',None,'丑'])]))==2


@pytest.mark.parametrize('key,value',[('coord_system','EQJ'),('degree_model','ancient_30_4375'),
                                      ('xiu_system','鄭案恆星'),('local_ephemeris',None)])
def test_reject(chart,key,value):
    chart['config'][key]=value
    with pytest.raises(ValueError):
        e.integrate(chart,2025,2025)


def test_external(chart):
    chart['timeline']['transit_planets']=[]
    with pytest.raises(ValueError):
        e.integrate(chart,2025,2025)


def test_points(ae,chart):
    cfg=chart['config']
    opts=cfg['local_ephemeris']
    day='2000-01-01'
    def read():
        return {r['name']:r['ECT'] for r in e.annual_sample(day,cfg)['stars']}
    first=read()
    assert '紫氣' not in first
    cfg['node_convention']='rahu_ascending'
    assert read()['羅睺']==pytest.approx(first['計都'])
    opts.update(node_mode='true',apogee_mode='osculating',ji_ect_by_date={day:100})
    with pytest.raises(ValueError):
        read()
    opts.update(ji_source='合成')
    now=read()
    assert abs(now['月孛']-first['月孛'])>10
    assert now['羅睺']==pytest.approx(123.9521,abs=.0001)
    assert now['紫氣']==pytest.approx(28.5302,abs=.0001)
    opts.update(node_mode='unspecified',apogee_mode='unspecified',ji_ect_by_date={})
    assert set(read())=={'火星','木星','土星'}


def test_cli(ae,chart):
    def run(start,end):
        return json.loads(subprocess.check_output([sys.executable,str(SCRIPTS/'chart_lookup.py'),
            '--scan-years',str(start),str(end),'--local-ephemeris'],input=json.dumps(chart).encode()))
    result=run(2024,2025)
    for i,year in enumerate([2024,2025]):
        rows=result['本地採樣'][i]
        assert rows['各星採樣數']['紫氣']==0 and rows['變化括區']
        assert rows['原始採樣'][-1]['date']==f'{year}-12-31'
        single=run(year,year)
        for k in ['本地採樣','逐年引動事實表']:
            assert result[k][i]==single[k][0]
        assert result['逐年引動事實表'][i]['流曜已接入']


def test_jupiter_boundary(ae,chart):
    days=['2025-05-31','2025-06-30']
    pair=[e.annual_sample(day,chart['config']) for day in days]
    for sample,expected in zip(pair,[87.8875623,94.7022098]):
        assert next(s['ECT'] for s in sample['stars'] if s['name']=='木星')==pytest.approx(expected,abs=.002)
    assert any(r['星']=='木星' and (r['前'],r['後'])==('申','未') for r in e.brackets(pair))


def test_reject_local_clock(ae):
    with pytest.raises(ValueError):
        e.snapshot('2025-01-01T12:00:00')
    with pytest.raises(ValueError):
        e.snapshot('2025-01-01T12:00:00Z',-1)


@pytest.mark.parametrize('utc,expected',[
    ('2025-03-20T09:01:00Z',[359.9996543,246.3528602,7.8907563,4.3245342,110.2495370,74.3183762,353.0750101]),
    ('2026-06-21T08:24:00Z',[89.9996519,173.2712264,113.6089701,129.1577045,54.6471182,118.1222036,13.7005890])])
def test_season_horizons(ae,utc,expected):
    rows=e.snapshot(utc)['七政']
    for name,ref in zip('太陽 太陰 水星 金星 火星 木星 土星'.split(),expected):
        assert abs(e.delta(rows[name]['黃經'],ref))<.01


def test_qi_epoch():
    assert e.qi_days(103*365.2425)==pytest.approx(8194.9623,abs=1e-8)


@pytest.mark.parametrize('mode',['true','mean'])
def test_opposite(ae,chart,mode):
    cfg=chart['config']
    cfg['local_ephemeris']['node_mode']=mode
    def sample(direction):
        return {r['name']:r['ECT'] for r in e.annual_sample(
            '2025-03-20',dict(cfg,node_convention=direction))['stars']}
    china=sample('chinese_desc_rahu')
    india=sample('indian_asc_rahu')
    assert china['羅睺']==pytest.approx(india['計都'])
    assert abs(e.delta(china['羅睺'],india['羅睺']))==pytest.approx(180)
    with pytest.raises(ValueError):
        sample('unspecified')


def test_python_cli_same(ae,chart):
    result=json.loads(subprocess.check_output([sys.executable,str(SCRIPTS/'chart_lookup.py'),
        '--scan-years','2025:2026','--local-ephemeris'],input=json.dumps(chart).encode()))
    assert result['逐年引動事實表']==e.t.scan_years(chart,2025,2026,local_ephemeris=True)
    assert 'transit_planets' not in chart['timeline']


def test_return_notice():
    from chart_import import annual_transits
    notes=[]
    samples=[dict(date='2025-'+day,stars=[dict(name='火星',palace=place)])
             for day,place in [('05-01','午'),('01-01','午'),('03-01','未')]]
    assert not annual_transits(samples,2025,e.t.settings({}),notes=notes)[1]
    assert len(notes)==1 and '非連續同宮' in notes[0]


@pytest.mark.parametrize('text',['今日入京','本月會子弟','日時入命','今日入午門'])
def test_calendar_words(text):
    from evidence_formatter import specificity
    facts=dict(星宮查詢=[('太陽','子宮'),('太陰','亥宮')],宿度原標={})
    assert specificity([text],facts)['專盤數']==0
    assert specificity(['日入午宮'],facts)['專盤數']==1


@pytest.mark.parametrize('step',[31,90,0,True])
def test_coarse_step(chart,step):
    chart['config']['local_ephemeris']['step_days']=step
    with pytest.raises(ValueError,match='step_days'):
        e.integrate(chart,2025,2025)


def test_mars_saturn(ae,chart):
    year=e.t.scan_years(chart,2025,2025,local_ephemeris=True)[0]
    rows=year['已接入流曜']
    mars=[r for r in rows if r['星']=='火星' and r['支']=='未']
    assert len(mars)==1 and mars[0]['採樣次數']==3 and '逆留' in mars[0]['依據']
    saturn=[r for r in rows if r['星']=='土星' and r['支']=='亥']
    assert len(saturn)==1 and saturn[0]['採樣次數']==10
    assert saturn[0]['採樣範圍']==[]
    assert saturn[0]['採樣區段']==[['2025-01-01','2025-05-01'],['2025-09-28','2025-12-31']]


def test_filter_does_not_join_returns():
    from evidence_routes import merge_transits
    rows=[dict(星='土星',支=b,採樣='2025-'+day,會型='內會',層='流',動='沖')
          for day,b in [('12-01','亥'),('01-01','亥'),('06-01','戌')]]
    assert len(next(merge_transits(rows))['採樣區段'])==2
    assert all('段首' not in r for r in rows)
    assert len(list(merge_transits(rows+[
        dict(rows[0],年份=2026,採樣='2026-01-01')])))==3


def test_prebirth(chart):
    with pytest.raises(ValueError,match='早於出生年'):
        e.integrate(chart,1980,1989)


def test_ji_incomplete(chart):
    chart['config']['local_ephemeris'].update(ji_source='合成',ji_ect_by_date={'2025-01-01':0})
    with pytest.raises(ValueError,match='2025-01-31'):
        e.integrate(chart,2025,2025)


def test_complete_ji_and_clock(ae,chart):
    opts=chart['config']['local_ephemeris']
    opts.update(utc_time='9:05')
    _,samples=e.integrate(chart,1989,1990)
    assert '略過' in samples[0]['採樣備註'][0]
    anchors={r['date']:0 for r in samples[0]['原始採樣']}
    opts.update(utc_time='09:05:00',ji_ect_by_date=anchors,ji_source='合成')
    _,full=e.integrate(chart,1990,1990)
    assert full[0]['各星採樣數']['紫氣']==len(anchors)
    assert samples[0]['原始採樣'][0]['stars']==full[0]['原始採樣'][0]['stars'][:-1]
    with pytest.raises(ValueError,match='1991-01-01'):
        e.integrate(chart,1990,1991)


@pytest.mark.parametrize('version,allowed',[('2.1.18',False),('2.1.19',True),('2.2.0',True),('3.0.0',False)])
def test_version(version,allowed):
    if allowed:
        e.check_version(version)
    else:
        with pytest.raises(ValueError):
            e.check_version(version)


def test_public_nutation(ae):
    pts=e.snapshot('2000-01-01T12:00:00Z')['四餘參考']
    assert pts['章動黃經改正']==pytest.approx(-0.0038996712,abs=1e-7)


def test_target_cli(ae,chart):
    chart['timeline']['target_year']=2025
    chart['config']['node_convention']='unspecified'
    def run(*args):
        return json.loads(subprocess.check_output([sys.executable,str(SCRIPTS/'chart_lookup.py'),
            *args,'--local-ephemeris'],input=json.dumps(chart).encode()))
    one=run('--plan')
    many=run('--scan-years','2025:2025')
    assert '180°' in one['羅計方向提醒']==many['羅計方向提醒']
    assert one['本地採樣'][0]['原始採樣']==many['本地採樣'][0]['原始採樣']
    assert {row['星'] for row in one['timeline']['流曜快照']}=={'火星','木星','土星','月孛'}
    assert one['引擎']=='astronomy-engine '+e.version('astronomy-engine')
