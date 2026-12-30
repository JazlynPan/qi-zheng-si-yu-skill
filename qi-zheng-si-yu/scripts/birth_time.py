"""出生地民用時間、地方時與交節四柱。節月依瞬間，日柱依所選地方日。"""
from datetime import date, datetime, timedelta
from functools import lru_cache
from math import isfinite

if __package__:
    from . import local_ephemeris as sky, timeline_calc as t, year_boundaries as y
else:
    import local_ephemeris as sky
    import timeline_calc as t
    import year_boundaries as y

TERMS = '小寒 立春 驚蟄 清明 立夏 芒種 小暑 立秋 白露 寒露 立冬 大雪'.split()


def resolve(value, timezone):
    zone = y.zone(timezone)
    if not zone or not isinstance(value, str) or not any(c in value for c in ('T', ' ')):
        raise ValueError('請填出生地 IANA 時區及含時間的當地出生時刻')
    local = datetime.fromisoformat(value)
    if local.tzinfo is None:
        return y.wall_clock(local, zone)
    utc = local.astimezone(y.UTC)
    if utc.astimezone(zone).utcoffset() != local.utcoffset():
        raise ValueError('出生時刻的 UTC 偏移與出生地時區不合')
    return utc


def clocks(stamp, lat, lon):
    for value, bound in ((lat, 90), (lon, 180)):
        if type(value) not in (int, float) or not isfinite(value) or abs(value) > bound:
            raise ValueError('緯度或經度超界')
    a = sky.engine()
    mean = stamp.replace(tzinfo=None) + timedelta(minutes=4*lon)
    instant = a.Time.Make(stamp.year, stamp.month, stamp.day, stamp.hour,
                          stamp.minute, stamp.second + stamp.microsecond/1e6)
    angle = a.HourAngle(a.Body.Sun, instant, a.Observer(lat, lon, 0))
    seconds = (mean - datetime.combine(mean.date(), datetime.min.time())).total_seconds()
    correction = ((angle+12)*3600 - seconds + 43200) % 86400 - 43200
    return dict(mean=mean, apparent=mean+timedelta(seconds=correction))


@lru_cache(maxsize=256)
def terms(year):
    a = sky.engine()
    result = []
    for month, name in enumerate(TERMS, 1):
        angle = (255+30*month) % 360
        at = a.SearchSunLongitude(angle, a.Time.Make(year, month, 1, 0, 0, 0), 12)
        if at is None or abs(sky.delta(a.SunPosition(at).elon, angle)) > 1e-5:
            raise ValueError(name+'交節未解')
        result.append((at.Utc().replace(tzinfo=y.UTC), name, month % 12))
    return result


def cycle(n):
    return t.ST[n % 10]+t.BR[n % 12]


def pillars(stamp, local, day_start):
    if day_start not in ('midnight', 'zi'):
        raise ValueError('換日須指定 midnight 或 zi')
    year = stamp.year
    current = terms(year)
    point, name, month = max(row for row in [terms(year-1)[-1], *current] if row[0] <= stamp)
    spring_year = year - int(stamp < current[1][0])
    hour = ((local.hour+1)//2) % 12
    day = local.date() + timedelta(days=int(day_start=='zi' and local.hour==23))
    # 公曆 2000-01-07 為甲子日，等價於 (JDN + 49) mod 60。
    number = (day-date(2000, 1, 7)).days
    year_index = spring_year - 4
    return dict(年=cycle(year_index), 月=t.ST[(year_index*2+2+(month-2)%12)%10]+t.BR[month],
                日=cycle(number), 時=t.ST[(number*2+hour)%10]+t.BR[hour],
                節=name, 交節UTC=y.iso(point), 節令年=spring_year)
