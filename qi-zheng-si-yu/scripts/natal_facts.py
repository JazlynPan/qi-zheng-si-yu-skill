"""R82 選配本命物理量。只接受已確認的出生瞬間，不反推立命。"""
from datetime import datetime, time, timedelta
from math import isfinite

if __package__:
    from . import year_boundaries as y, local_ephemeris as sky
else:
    import year_boundaries as y
    import local_ephemeris as sky


def day_edge(date, zone):
    # 跳過午夜時取當日首個有效瞬間，重複午夜取第一次。
    midnight = datetime.combine(date,time())
    candidates = sorted(midnight.replace(tzinfo=zone,fold=f).astimezone(y.UTC) for f in (0,1))
    low, high = candidates
    if low.astimezone(zone).date() >= date:
        return low
    while high-low > timedelta(microseconds=1):
        mid = low+(high-low)//2
        if mid.astimezone(zone).date() < date:
            low = mid
        else:
            high = mid
    return high


def solar_day(stamp, zone, latitude, longitude):
    if zone is None or latitude is None or longitude is None:
        return {}
    for n, bound in ((latitude,90),(longitude,180)):
        if type(n) not in (int,float) or not isfinite(n) or abs(n)>bound:
            raise ValueError('出生地經緯度無效')
    a = sky.engine()
    observer = a.Observer(latitude, longitude, 0)
    date = stamp.astimezone(zone).date()
    start, end = [day_edge(date+timedelta(days=i),zone)
                  for i in (0,1)]
    origin = a.Time.Make(start.year,start.month,start.day,start.hour,start.minute,start.second)
    result = dict(方法='SearchRiseSet 太陽上緣、標準折射、海平面',時區=str(zone))
    for key, direction in [('日出',a.Direction.Rise),('日落',a.Direction.Set)]:
        event = a.SearchRiseSet(a.Body.Sun,observer,direction,origin,(end-start).total_seconds()/86400)
        if not event:
            return result
        point = event.Utc().replace(tzinfo=y.UTC)
        if not start <= point < end:
            return result
        result[key]=y.iso(point)
    rise, setting = y.instant(result['日出']), y.instant(result['日落'])
    if rise < setting:
        result['晝夜']='晝' if rise <= stamp < setting else '夜'
    return result


def supplement(chart, day, motions):
    cfg = chart.get('config') or {}
    opts = cfg.get('natal_physics')
    if not opts:
        return {}
    if not isinstance(opts,dict):
        raise ValueError('natal_physics 須為物件')
    stamp = y.parse_birth(chart.get('timeline') or {},cfg)
    if not stamp or opts.get('precision')!='instant':
        return {'未核':'缺帶時區的精確出生瞬間'}
    result = dict(出生UTC=y.iso(stamp),衝突=[],原晝夜=day,
                  原行度={k:sorted(v) for k,v in motions.items()})
    if opts.get('coordinate')=='ECT':
        eps = opts.get('station_epsilon')
        by_star = isinstance(eps,dict)
        data = sky.snapshot(y.iso(stamp),None if by_star else eps)
        if by_star:
            for star, threshold in eps.items():
                if (star not in data['七政'] or type(threshold) not in (int,float)
                        or not isfinite(threshold) or threshold<0):
                    raise ValueError('分星留速須為七政全名及非負有限數')
        result.update(七政=data['七政'],留速門檻=eps,座標='ECT')
        for star, record in data['七政'].items():
            threshold = eps.get(star) if by_star else eps
            state = record['行度'] = sky.motion(record['日速'],threshold)
            record['留速門檻'] = threshold
            if threshold is None or state=='未定':
                continue
            original = motions.get(star,set())
            if not original:
                raw = chart.get('遲留逆伏') or ''
                if star in raw or {'太陽':'日','太陰':'月'}.get(star,star[0]) in raw:
                    result.setdefault('未解析原標',[]).append(star)
                    continue
                motions[star]={state}
            elif original != {state}:
                result['衝突'].append(star)
    if cfg.get('day_night_method')=='sunrise_inclusive_sunset_exclusive':
        data = solar_day(stamp,y.zone(cfg.get('birth_timezone')),
                         opts.get('birth_lat'),opts.get('birth_lon'))
        result['日出沒']=data
        if data.get('晝夜') and day in ('晝','夜') and day!=data['晝夜']:
            result['衝突'].append('晝夜')
    if '七政' in result or result.get('日出沒'):
        result['來源']='astronomy-engine '+sky.version('astronomy-engine')
    return result
