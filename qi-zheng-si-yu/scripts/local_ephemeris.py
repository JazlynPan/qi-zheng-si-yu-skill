"""可選的本地地心星曆。只處理 UTC 採樣，不由出生資料推命身。"""
import argparse
import datetime as dt
import json
import math
from functools import lru_cache
from importlib.metadata import version

if __package__:
    from . import timeline_calc as t
else:
    import timeline_calc as t

PLANETS = {'水星':'Mercury','金星':'Venus','火星':'Mars','木星':'Jupiter','土星':'Saturn'}
EPOCH_UT = 2188925.236666667  # 大都地方平時及經度假設，見規格
PERIOD = 10227.1792


@lru_cache(maxsize=1)
def engine():
    try:
        import astronomy as a
        if version('astronomy-engine')!='2.1.19':
            raise ValueError('本地星曆僅驗證 astronomy-engine 2.1.19')
        return a
    except ImportError as exc:
        raise ValueError('缺少選配套件，請依 requirements-ephemeris.txt 安裝') from exc


def delta(after,before):
    return (after-before+180)%360-180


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
    # 版本鎖定的內部介面，dpsi 單位為角秒。原始平值也保留供對照。
    nutation=time._etilt().dpsi/3600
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


def annual_sample(day,cfg):
    opts=cfg['local_ephemeris']
    if (cfg.get('coord_system'),cfg.get('degree_model'),cfg.get('xiu_system'))!=('ECT','uniform_30','回歸今宿'):
        raise ValueError('本地落宮僅支援明示 ECT 回歸今宿平分制')
    snap=snapshot(day+'T'+opts['utc_time']+'Z',opts.get('station_deg_per_day'),annual=True)
    points=snap['四餘參考']
    values={k:v['黃經'] for k,v in snap['七政'].items()}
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
    anchor=opts.get('ji_ect_by_date',{}).get(day)
    if anchor is not None:
        if (type(anchor) not in (float,int) or not 0<=anchor<360
                or not isinstance(opts.get('ji_source'),str) or opts['ji_source'].strip() in ('',t.U)):
            raise ValueError('箕初須附來源及當日 ECT 黃經')
        values['紫氣']=(points['紫氣距箕初']+anchor)%360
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


def integrate(chart,start,end):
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
    if type(step)!=int or not 1<=step<=365 or not 1<=start<=end<9999:
        raise ValueError('年度或採樣步長無效')
    if not isinstance(opts['utc_time'],str) or not isinstance(opts.get('ji_ect_by_date',{}),dict):
        raise ValueError('UTC 時刻須為字串，箕初須按日期提供')
    if dt.time.fromisoformat(opts['utc_time']).tzinfo is not None:
        raise ValueError('utc_time 僅填 UTC 鐘面時間')
    line=dict(chart['timeline'])
    if any(key in line for key in ('transit_planets','transit_stars')):
        raise ValueError('請分開核對本地及外部流曜，不可混入同一掃描')
    line.pop('target_year',None)
    rows=[]
    coverage=[]
    birth=line.get('birth_year')
    for year in range(max(start,birth) if type(birth)==int else start,end+1):
        first=dt.date(year,1,1)
        days=(dt.date(year+1,1,1)-first).days
        samples=[annual_sample((first+dt.timedelta(days=i)).isoformat(),cfg) for i in sorted(set(range(0,days,step))|{days-1})]
        notes=[]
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
