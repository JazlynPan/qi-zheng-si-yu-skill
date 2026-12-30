"""可選的本地地心星曆。只處理 UTC 採樣，不由出生資料推命身。"""
import argparse
import datetime as dt
import json
import math
import re
from functools import lru_cache
from importlib.metadata import version

if __package__:
    from . import timeline_calc as t
else:
    import timeline_calc as t

PLANETS = {'水星':'Mercury','金星':'Venus','火星':'Mars','木星':'Jupiter','土星':'Saturn'}
EPOCH_UT = 2188925.236666667  # 大都地方平時及經度假設，見規格
PERIOD = 10227.1792


def check_version(release):
    match=re.fullmatch(r'(\d+)\.(\d+)\.(\d+)(?:\.post\d+)?(?:\+[\w.-]+)?',release)
    if not match or not (2,1,19)<=tuple(map(int,match.groups()))<(3,0,0):
        raise ValueError('本地星曆須 astronomy-engine >=2.1.19,<3 正式版')


@lru_cache(maxsize=1)
def engine():
    try:
        import astronomy as a
        check_version(version('astronomy-engine'))
        return a
    except ImportError as exc:
        raise ValueError('缺少選配套件，請依 requirements-ephemeris.txt 安裝') from exc


def delta(after,before):
    return (after-before+180)%360-180


def lichun_utc(year):
    """立春為太陽地心視黃經通過 315° 的瞬間。"""
    if type(year) is not int or not 1 <= year < 9999:
        raise ValueError('立春年份超出範圍')
    return _lichun(year, engine(), version('astronomy-engine'))


@lru_cache(maxsize=256)
def _lichun(year, a, release):
    start = a.Time.Make(year, 2, 1, 0, 0, 0)
    # 逐日查核搜尋窗內單調遞增且只跨一次 315°。
    angles = [delta(a.SunPosition(start.AddDays(i)).elon, 315) for i in range(8)]
    if not (angles[0] <= 0 < angles[-1] and all(x < y for x, y in zip(angles, angles[1:]))):
        raise ValueError('立春搜尋窗未找到唯一順向交點')
    point = a.SearchSunLongitude(315.0, start, 7.0)
    if point is None or not 0 <= point.ut - start.ut < 7:
        raise ValueError('立春求解失敗或超出搜尋窗')
    residual = delta(a.SunPosition(point).elon, 315)
    if not math.isfinite(residual) or abs(residual) > 1e-5:
        raise ValueError('立春黃經殘差超限')
    return point.Utc().replace(tzinfo=dt.timezone.utc), residual, release


def utc_clock(value):
    if not isinstance(value, str):
        raise ValueError('UTC 時刻須為字串')
    match = re.fullmatch(r'(\d{1,2}):(\d{1,2})(?::(\d{1,2})(?:\.(\d{1,6}))?)?', value)
    if not match:
        raise ValueError('utc_time 僅填 UTC 鐘面時間')
    h, m, sec, frac = match.groups()
    return dt.time(int(h), int(m), int(sec or 0), int((frac or '').ljust(6, '0')))


def longitude(a, time, name):
    if name=='太陽':
        return a.SunPosition(time).elon
    if name=='太陰':
        return a.EclipticGeoMoon(time).lon
    vector = a.GeoVector(getattr(a.Body,PLANETS[name]),time,True)
    return a.Ecliptic(vector).elon


def cross(r,v):
    x,y,z=r
    a,b,c=v
    return y*c-z*b,z*a-x*c,x*b-y*a


def qi_days(elapsed_days):
    return (1256.5224+elapsed_days)%PERIOD


def lunar_points(a,time):
    """平值為日期平春分點；瞬時軌道在當日真黃道，以地月合計引力參數計算。"""
    T=time.tt/36525
    mean_node=(125.0445479-1934.1362891*T+0.0020754*T**2+T**3/467441-T**4/60616000)%360
    mean_apo=(263.3532465+4069.0137287*T-0.0103200*T**2-T**3/80053+T**4/18999000)%360
    state=a.RotateState(a.Rotation_EQJ_ECT(time),a.GeoMoonState(time))
    r=(state.x,state.y,state.z)
    v=(state.vx,state.vy,state.vz)
    h=cross(r,v)
    node=math.degrees(math.atan2(h[0],-h[1]))%360
    mu=403503.2419*86400**2/a.KM_PER_AU**3
    distance=math.hypot(*r)
    ex,ey,_=[x/mu-y/distance for x,y in zip(cross(v,h),r)]
    apo=math.degrees(math.atan2(-ey,-ex))%360
    # IAU 2006 GMST 與公開 GAST 的春分點差，除以平均黃赤交角餘弦。
    era=360*((0.7790572732640+time.ut%1+0.00273781191135448*time.ut)%1)
    gmst=era+(0.014506+4612.156534*T+1.3915817*T**2-0.00000044*T**3
              -0.000029956*T**4-0.0000000368*T**5)/3600
    eps=(84381.406-46.836769*T-0.0001831*T**2+0.00200340*T**3
         -0.000000576*T**4-0.0000000434*T**5)/3600
    nutation=delta(15*a.SiderealTime(time),gmst)/math.cos(math.radians(eps))
    return dict(平升交點=mean_node,平遠地點=mean_apo,章動黃經改正=nutation,
                真升交點=node,瞬時遠地點=apo,
                紫氣距箕初=qi_days(time.ut+2451545-EPOCH_UT)*360/PERIOD)


def motion(speed,epsilon):
    if epsilon is not None and abs(speed)<=epsilon:
        return '留'
    return '順' if speed>0 else '逆' if speed<0 else '未定'


def snapshot(utc,epsilon=None,annual=False):
    a=engine()
    stamp=dt.datetime.fromisoformat(utc.replace('Z','+00:00'))
    if stamp.utcoffset()!=dt.timedelta(0):
        raise ValueError('必須明示 UTC 時間')
    if epsilon is not None and (type(epsilon) not in (float,int) or not math.isfinite(epsilon) or epsilon<0):
        raise ValueError('留速門檻須為非負有限數')
    time=a.Time.Make(stamp.year,stamp.month,stamp.day,stamp.hour,stamp.minute,
                     stamp.second+stamp.microsecond/1e6)
    rows={}
    for name in (('火星','木星','土星') if annual else ('太陽','太陰',*PLANETS)):
        speed=delta(longitude(a,time.AddDays(.5),name),longitude(a,time.AddDays(-.5),name))
        rows[name]=dict(黃經=longitude(a,time,name),日速=speed,行度=motion(speed,epsilon))
    return dict(UTC=utc,座標='ECT',七政=rows,四餘參考=lunar_points(a,time),留速門檻=epsilon)


def project(angle,config):
    """起點對應宮界，宮內度沿黃經遞增，支序由呼叫端指定。"""
    start=config['zero_branch']
    step=config['branch_step']
    if type(step)!=int or step not in (-1,1):
        raise ValueError('branch_step 須為 1 或 -1')
    part,degree=divmod(angle%360,30)
    return t.shift(start,int(part)*step),degree


JI_SOURCE = 'GoodStar shoushi-mansions 1.1.1 method / 黃道歲差'


@lru_cache(maxsize=1)
def mansion_table():
    data = t.table('shoushi-mansions')
    if len(data['mansions']) != 28 or not math.isclose(
            sum(x['ecliptic'] for x in data['mansions']), data['circle']):
        raise ValueError('黃道宿幅不合周天')
    return data


def ji_angle(stamp):
    """依署名數表 method 的 UT 曆元、古度與歲差，多項式單位為角秒。"""
    def precession(jd):
        x = (jd - 2451545) / 36525
        return (5028.796195*x + 1.1054348*x**2 + 0.00007964*x**3
                - 0.000023857*x**4 - 0.0000000383*x**5) / 3600
    data = mansion_table()
    jd = stamp.timestamp()/86400 + 2440587.5
    return (270 - data['solsticeInJi']*360/data['circle']
            + precession(jd) - precession(data['epochJdUt'])) % 360


def extra_angles(snap, cfg, anchor):
    opts = cfg['local_ephemeris']
    points=snap['四餘參考']
    values={}
    direction=cfg.get('node_convention',t.U)
    direction={'chinese_desc_rahu':'rahu_descending','indian_asc_rahu':'rahu_ascending'}.get(direction,direction)
    mode=opts.get('node_mode',t.U)
    if mode!=t.U:
        if direction not in ('rahu_ascending','rahu_descending') or mode not in ('mean','true'):
            raise ValueError('須指定交點算法與羅計方向')
        node=points['平升交點']+points['章動黃經改正'] if mode=='mean' else points['真升交點']
        values['羅睺']=(node+(180 if direction=='rahu_descending' else 0))%360
        values['計都']=(values['羅睺']+180)%360
    apogee=opts.get('apogee_mode',t.U)
    if apogee=='mean':
        values['月孛']=(points['平遠地點']+points['章動黃經改正'])%360
    elif apogee in ('true','osculating'):
        values['月孛']=points['瞬時遠地點']
    elif apogee!=t.U:
        raise ValueError('未知月孛口徑')

    if anchor is not None:
        if (type(anchor) not in (float,int) or not 0<=anchor<360
                or not isinstance(opts.get('ji_source'),str) or opts['ji_source'].strip() in ('',t.U)):
            raise ValueError('箕初須附來源及當日 ECT 黃經')
        values['紫氣']=(points['紫氣距箕初']+anchor)%360
    return values


def supported_projection(cfg):
    opts = cfg.get('local_ephemeris') or {}
    mansion = cfg.get('xiu_system')
    compatible = mansion == '回歸今宿' or (
        mansion == '授時曆黃道宿幅' and opts.get('ji_model') == 'shoushi_precession'
        and opts.get('ji_source') == JI_SOURCE)
    return compatible and (cfg.get('coord_system'),cfg.get('degree_model')) == ('ECT','uniform_30')


def annual_sample(day,cfg):
    clock = utc_clock(cfg['local_ephemeris']['utc_time'])
    return sample_at(day+'T'+clock.isoformat()+'Z', cfg)


def sample_at(utc, cfg):
    day = utc[:10]
    opts=cfg['local_ephemeris']
    if not supported_projection(cfg):
        raise ValueError('本地落宮僅支援明示 ECT 回歸今宿平分制或附錨點的授時曆黃道宿幅')
    snap=snapshot(utc,opts.get('station_deg_per_day'),annual=True)
    anchor=opts.get('ji_ect_by_date',{}).get(day)
    if opts.get('ji_model') == 'shoushi_precession':
        if opts.get('ji_ect_by_date') or opts.get('ji_source') != JI_SOURCE:
            raise ValueError('箕初模型與外部來源衝突')
        anchor=ji_angle(dt.datetime.fromisoformat(snap['UTC'].replace('Z','+00:00')))
    values={k:v['黃經'] for k,v in snap['七政'].items()}
    values.update(extra_angles(snap,cfg,anchor))
    stars=[]
    for name,angle in values.items():
        b,d=project(angle,opts)
        stars.append(dict(name=name,palace=b,palaceDegree=d,ECT=angle,
                          speed=snap['七政'].get(name,{}).get('日速'),
                          motion=snap['七政'].get(name,{}).get('行度')))
    return dict(date=day,stars=stars)


def brackets(samples):
    """僅比較相鄰採樣。缺測中止，不假定窗內只變動一次。"""
    events=[]
    for left,right in zip(samples,samples[1:]):
        before={star['name']:star for star in left['stars']}
        for star in right['stars']:
            old=before.get(star['name'])
            if old is None:
                continue
            for field,label in [('palace','宮位'),('motion','行度')]:
                if old.get(field)!=star.get(field):
                    events.append(dict(星=star['name'],欄位=label,起=left['date'],迄=right['date'],
                                       前=old[field],後=star[field]))
    return events


def integrate(chart,start,end, *, sample_window=None):
    """每年分開篩選，僅交付已選定算法的流曜。"""
    if __package__:
        from .chart_import import annual_transits
    else:
        from chart_import import annual_transits
    cfg=t.settings(chart.get('config',{}))
    opts=cfg.get('local_ephemeris')
    if not isinstance(opts,dict) or not all(k in opts for k in ('zero_branch','branch_step','utc_time','step_days')):
        raise ValueError('須明示 config.local_ephemeris 的宮界、支序及 UTC 採樣步長')
    step=opts['step_days']
    if type(step)!=int or not 1<=step<=30:
        raise ValueError('step_days 須為 1 至 30 天')
    if type(start)!=int or type(end)!=int or not 1<=start<=end<9999:
        raise ValueError('年度或採樣步長無效')
    if not isinstance(opts['utc_time'],str) or not isinstance(opts.get('ji_ect_by_date',{}),dict):
        raise ValueError('UTC 時刻須為字串，箕初須按日期提供')
    opts=dict(opts,utc_time=utc_clock(opts['utc_time']).isoformat())
    cfg=dict(cfg,local_ephemeris=opts)
    if cfg['node_convention']==t.U and opts.get('node_mode',t.U) in ('mean','true'):
        opts['node_mode']=t.U
    if not isinstance(chart.get('timeline'),dict):
        raise ValueError('本地星曆需要 timeline')
    line=dict(chart['timeline'])
    if any(key in line for key in ('transit_planets','transit_stars')):
        raise ValueError('請分開核對本地及外部流曜，不可混入同一掃描')
    line.pop('target_year',None)
    rows=[]
    coverage=[]
    birth=line.get('birth_year') if sample_window is None else None
    if type(birth)==int and end<birth:
        raise ValueError('掃描區間早於出生年')
    for year in range(max(start,birth) if type(birth)==int else start,end+1):
        first=dt.date(year,1,1)
        days=(dt.date(year+1,1,1)-first).days
        dates=[(first+dt.timedelta(days=i)).isoformat() for i in sorted(set(range(0,days,step))|{days-1})]
        if sample_window is not None:
            dates = [day for day in dates if sample_window[0] <= dt.date.fromisoformat(day) <= sample_window[1]]
        anchors=opts.get('ji_ect_by_date')
        if anchors:
            missing=[day for day in dates if anchors.get(day) is None]
            if missing:
                raise ValueError(f'箕初未涵蓋全部採樣日，缺 {len(missing)} 日，首缺 {missing[0]}')
        samples=[annual_sample(day,cfg) for day in dates]
        notes=[]
        if type(birth)==int and start<birth==year:
            notes.append(f'略過出生前年份 {start}–{birth-1}')
        if cfg['node_convention']==t.U:
            notes.append('羅計方向未指定，未接入流年羅計，請核對本命與流年方向（相差可達 180°）')
        if sample_window is None:
            _,filtered=annual_transits(samples,year,cfg,notes=notes)
            rows.extend(filtered)
        coverage.append(dict(年份=year,採樣備註=notes,採樣數=len(samples),原始採樣=samples,變化括區=brackets(samples),
                             各星採樣數={name:sum(any(r['name']==name for r in s['stars']) for s in samples)
                                       for name in ('火星','木星','土星','羅睺','計都','月孛','紫氣')}))
    return dict(chart,timeline=dict(line,transit_planets=rows)),coverage


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--at',required=True,help='UTC ISO 日期時間')
    parser.add_argument('--station-deg-per-day',type=float)
    args=parser.parse_args()
    try:
        print(json.dumps(snapshot(args.at,args.station_deg_per_day),ensure_ascii=False))
    except ValueError as exc:
        parser.error(str(exc))
