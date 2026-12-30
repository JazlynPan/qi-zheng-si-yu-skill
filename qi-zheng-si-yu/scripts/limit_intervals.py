"""洞微度分法交接。月份是按生日錨定的曆月，限度在每段 UTC 內線性走完。"""
from calendar import monthrange
import math

if __package__:
    from . import timeline_calc as t, year_boundaries as y
else:
    import timeline_calc as t
    import year_boundaries as y

SOURCE = 'R92/calendar-month-UTC/v1 · debce5bf7c9d0e70 · 33326f56ac4adf86'


def after_months(birth, months):
    """每次從原始 UTC 出生時刻取錨，月底截到目標月末，不累積截尾。"""
    def anchor(n):
        year, month = divmod(birth.month-1+n, 12)
        year += birth.year
        month += 1
        day = min(birth.day, monthrange(year, month)[1])
        return birth.replace(year=year, month=month, day=day)
    whole = math.floor(months)
    first = anchor(whole)
    return first + (anchor(whole+1)-first)*(months-whole)


def intervals(birth, life, degree, cfg):
    if (cfg['tongxian_base'] not in (9,10,11) or cfg['degree_model']!='uniform_30'
            or cfg['tongxian_method']!='degree_split' or cfg['tongxian_rounding']!='exact'):
        raise ValueError('須指定平分制、童限度分法、精確月數及基數')
    table = t.dongwei_limit_table(life, degree, birth.year, cfg)['算表'][0]
    return [dict(index=i, branch=r['支'], source=SOURCE, degree_model=cfg['degree_model'],
                 tongxian_base=table['基數'], start_utc=y.iso(after_months(birth,12*r['入齡'])),
                 end_utc=y.iso(after_months(birth,12*r['出齡'])), span_deg=r['宮幅'])
            for i,r in enumerate(table['宮表'])]


def crossings(chart, coords, segments):
    """行限沿支序前進，宮內黃經從高到低。邊界落在交接瞬間，保留兩側宮名。"""
    cfg, line = chart['config'], chart['timeline']
    opts = cfg['local_ephemeris']
    results = []
    rows = y.major_rows(line,cfg,chart['命宮'])
    for start, end, row in rows:
        span = row['span_deg']
        if span == 0:
            continue
        for star, angle in coords.items():
            branch, degree = y.sky.project(angle,opts)
            if branch!=row['branch'] or degree>span:
                continue
            point = start + (end-start)*((span-degree)/span)
            for segment in segments:
                if segment['precision']!='instant' or not y.instant(segment['start_utc'])<=point<y.instant(segment['end_utc']):
                    continue
                results.append(dict(年=segment['civil_year'],原星=star,黃經=angle,UTC=y.iso(point),原星支=branch,
                                    交界=point==end,大限=segment['major_limit'],小限=segment['small_limit'],
                                    太歲=segment['tai_sui_branch'],四動=segment['太歲四動'].get(branch),
                                    情境=segment['scenario_id']))
    return sorted(results,key=lambda r:r['UTC'])
