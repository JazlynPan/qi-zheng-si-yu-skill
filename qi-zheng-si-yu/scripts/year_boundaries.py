"""R82 選配分段。立春只切太歲，精確行限另取有據交接點。"""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from itertools import groupby, pairwise
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, TZPATH

if __package__:
    from . import timeline_calc as t, local_ephemeris as sky, evidence_routes as routes
else:
    import timeline_calc as t
    import local_ephemeris as sky
    import evidence_routes as routes

UTC = timezone.utc
MARGIN = timedelta(hours=14)
UNKNOWN = 'unresolved'


def iso(stamp):
    return stamp.astimezone(UTC).isoformat().replace('+00:00', 'Z')


def instant(value):
    if not isinstance(value, str):
        raise ValueError('交接時刻須為帶時區的 ISO 日期時間')
    stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if stamp.utcoffset() is None:
        raise ValueError('交接時刻缺時區')
    return stamp.astimezone(UTC)


def zone(name):
    if name in (None, t.U, ''):
        return None
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, TypeError) as exc:
        raise ValueError('時區須為 IANA 名稱或 UTC') from exc


def zone_version():
    for root in TZPATH:
        source = Path(root) / 'tzdata.zi'
        if source.is_file():
            with source.open() as stream:
                return stream.readline().strip().removeprefix('# version ')
    try:
        return sky.version('tzdata')
    except ImportError:
        return t.U


def wall_clock(local, tz):
    choices = set()
    for fold in (0, 1):
        stamp = local.replace(tzinfo=tz, fold=fold).astimezone(UTC)
        if stamp.astimezone(tz).replace(tzinfo=None) == local:
            choices.add(stamp)
    if len(choices) != 1:
        raise ValueError('當地時刻不存在或有兩種解讀')
    return choices.pop()


def year_start(year, tz):
    return wall_clock(datetime(year, 1, 1), tz or UTC)


def small_clock(chart, cfg, start, end, term, birth):
    """回傳 (交接瞬間, 交接後年標)。小限起點仍由原引擎決定。"""
    line = chart['timeline']
    method = cfg['xiaoxian_handover']
    needed=[label for label,missing in [('命宮',not chart.get('命宮')),('年支',not chart.get('年支')),
                                         ('起點',cfg['xiaoxian_start']==t.U)] if missing]
    if needed:
        return [], '小限缺'+'、'.join(needed)
    source = line.get('xiaoxian_source')
    if not isinstance(source, str) or source.strip() in ('', t.U):
        return [], '缺小限交接依據'
    if method == 'lichun':
        return [(term, term.year)], None
    if method != 'birthday':
        return [], '小限交接未指定或未支援'
    tz = zone(cfg.get('birth_timezone'))
    if not birth or not tz:
        return [], '生日小限缺出生時刻或出生地時區'
    birth = birth.astimezone(tz)
    changes = []
    for y in range(start.astimezone(tz).year, end.astimezone(tz).year + 1):
        if y < birth.year:
            continue
        try:
            local = birth.replace(year=y, tzinfo=None)
        except ValueError:
            if datetime(y, 3, 1, tzinfo=tz) <= end and datetime(y, 2, 28, tzinfo=tz) >= start:
                return [], '閏日生日缺平年規則'
            continue
        if not start.astimezone(tz).date() <= local.date() <= end.astimezone(tz).date():
            continue
        try:
            point = wall_clock(local, tz)
        except ValueError:
            return [], '生日小限遇時區跳時或重複時刻，須另核'
        if start <= point < end:
            changes.append((point, y))
    return changes, None


def parse_birth(line, cfg):
    value = line.get('birth_instant')
    if not value:
        return None
    if not isinstance(value, str):
        raise ValueError('出生時刻須為 ISO 日期時間')
    stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if stamp.utcoffset() is None:
        return None
    tz = zone(cfg.get('birth_timezone'))
    if tz:
        local = stamp.astimezone(tz)
        if stamp.utcoffset() and stamp.utcoffset() != local.utcoffset():
            raise ValueError('出生時刻偏移與出生地不符')
        if line.get('birth_year', local.year) != local.year:
            raise ValueError('出生地年份與 birth_year 不符')
    return stamp.astimezone(UTC)


def small_at(chart, cfg, point, changes, birth):
    if changes:
        year = changes[0][1] - 1
        for at, label in changes:
            if at <= point:
                year = label
    else:
        # 出生地與事件地的新年不同，事件窗可能不含任何生日。
        tz = zone(cfg['birth_timezone'])
        local = point.astimezone(tz).replace(tzinfo=None)
        birthday = birth.astimezone(tz).replace(tzinfo=None)
        year = local.year - int((local.month, local.day, local.time()) <
                                (birthday.month, birthday.day, birthday.time()))
    if cfg.get('xiaoxian_handover')=='birthday' and cfg.get('xiaoxian_count')=='completed_birthdays':
        return t.shift(chart['命宮'][0], chart['timeline']['birth_year']-year)
    return t._small_limit(chart['命宮'][0], chart['年支'], t.BR[(year-4)%12], cfg)[0]


def major_rows(line, cfg, life):
    rows = []
    records = line.get('major_intervals', [])
    if not isinstance(records, list):
        raise ValueError('交限表須為陣列')
    if cfg['limit_year_boundary']=='calendar_month_utc':
        if __package__:
            from . import limit_intervals
        else:
            import limit_intervals
        birth = parse_birth(line, cfg)
        if not birth or not life or line.get('life_deg_in_palace') is None or type(line.get('birth_year'))!=int:
            raise ValueError('曆月交限缺出生瞬間、命宮或命宮內度')
        if records != limit_intervals.intervals(birth,life[0],line['life_deg_in_palace'],cfg):
            raise ValueError('曆月交限表與本命不合')
    for record in records:
        if not isinstance(record, dict) or not life:
            raise ValueError('交限表須有命宮及分段物件')
        branch = record.get('branch')
        number = record.get('index')
        if type(number) is not int or not 0 <= number < 12 or t.shift(life[0], number) != branch:
            raise ValueError('大限宮序與命宮不符')
        if (cfg['limit_year_boundary'] not in ('external','calendar_month_utc') or cfg['limit_system'] != 'dongwei_100_5'
                or cfg['tongxian_method'] != 'degree_split'
                or cfg['degree_model'] not in t.SPANS or cfg['tongxian_base'] not in (9, 10, 11)
                or any(record.get(k) != cfg[k] for k in ('degree_model', 'tongxian_base'))
                or not isinstance(record.get('source'), str) or record['source'].strip() in ('', t.U)):
            raise ValueError('交限表缺明確來源或與限法、基數、度制不符')
        a, b = instant(record.get('start_utc')), instant(record.get('end_utc'))
        if a >= b or (rows and (rows[-1][1] != a or rows[-1][2]['index'] + 1 != number)):
            raise ValueError('交限表須依序連續且無重疊')
        rows.append((a, b, record))
    return rows


def qualify_mars(samples, max_step=30):
    """輸入為包含預定空點的時間序列，每一點僅有一筆火星。"""
    if type(max_step) is not int or not 1 <= max_step <= 30:
        raise ValueError('火星採樣上限須為 1–30 日')

    def runs():
        previous = None
        for stamp, stars in samples:
            if previous is not None:
                if stamp <= previous:
                    raise ValueError('火星時間序列須嚴格遞增')
                if stamp - previous > timedelta(days=max_step):
                    yield None, {}
            yield stamp, stars
            previous = stamp

    result = {}
    for branch, group in groupby(runs(), key=lambda row: row[1].get('火星', {}).get('palace')):
        run = list(group)
        if not branch:
            continue
        first, last = run[0][0], run[-1][0]
        for stamp, stars in run:
            if stars['火星'].get('motion') in ('逆', '留'):
                result[stamp] = '逆留'
            elif last - first >= timedelta(days=60):
                result[stamp] = '跨採樣同宮'
    return result


def buffered(chart, start, end):
    opts = chart.get('config', {}).get('local_ephemeris', {})
    step = opts.get('step_days') if isinstance(opts, dict) else None
    if type(step) is not int or not 1 <= step <= 30:
        raise ValueError('請指定本地星曆與 1–30 日步長')
    clock = sky.utc_clock(opts.get('utc_time'))
    padding = timedelta(days=60 + step)
    a, b = (start - padding).date(), (end + padding).date()
    _, years = sky.integrate(chart, a.year, b.year, sample_window=(a, b))
    cutoff = chart['timeline'].get('data_cutoff')
    limit = instant(cutoff) if cutoff is not None else None
    chain = []
    for year in years:
        for sample in year['原始採樣']:
            stamp = datetime.combine(date.fromisoformat(sample['date']), clock, UTC)
            if limit is None or stamp <= limit:
                chain.append((stamp, {s['name']: s for s in sample['stars']}))
    return chain, qualify_mars(chain, max_step=step)


def segment_samples(chain, mars, a, b, moves, *, contact_detail=False):
    ids, events, observations = [], [], []
    runs = {}
    counts = dict.fromkeys(('火星', '木星', '土星', '羅睺', '計都', '月孛', '紫氣'), 0)
    for stamp, stars in chain:
        if not a <= stamp < b:
            continue
        ids.append(iso(stamp))
        observations.append(dict(id=iso(stamp), positions={k:v['palace'] for k,v in stars.items()},
                                 mars_basis=mars.get(stamp)))
        if contact_detail:
            observations[-1]['sky']={name:{key:v.get(key) for key in ('ECT','motion','speed')}
                                     for name,v in stars.items()}
        for missing in runs.keys()-stars.keys():
            del runs[missing]
        for name, star in stars.items():
            counts[name] += 1
            branch = star['palace']
            if name == '火星' and stamp not in mars:
                runs.pop(name,None)
                continue
            if name not in runs or runs[name][0] != branch:
                runs[name] = (branch, iso(stamp))
            events.append(dict(星=name, 支=branch, 動=moves.get(branch), 採樣=iso(stamp), 段首=runs[name][1],
                               層='流', 會型=t.U, 年度依據=mars[stamp] if name=='火星' else '慢星或四餘'))
    return dict(transit_sample_ids=ids, observations=observations, coverage={'各星採樣數': counts},
                sampled_stars=[k for k,v in counts.items() if v],
                transits=list(routes.merge_transits(events)))


def split_year(chart, year, local=False, *, contact_detail=False):
    cfg = t.settings(chart.get('config', {}))
    line = chart['timeline']
    mode = cfg.get('tai_sui_boundary') or t.U
    if mode not in ('civil', 'lichun', t.U) or type(year) is not int or not 2 <= year <= 9997:
        raise ValueError('請指定有效年份與太歲年界')
    tz = zone(cfg.get('event_timezone'))
    start, end = year_start(year, tz), year_start(year+1, tz)
    term, residual, version = sky.lichun_utc(year)
    birth = parse_birth(line, cfg)
    changes, small_gap = small_clock(chart, cfg, start, end, term, birth)
    major = major_rows(line, cfg, chart.get('命宮'))
    cuts = defaultdict(list)
    cuts[start].append('年初')
    cuts[end].append('年末')
    cuts[term].append('立春')
    if not tz:
        cuts[start+MARGIN+timedelta(microseconds=1)].append('年初時區緩衝')
        cuts[end-MARGIN].append('年末時區緩衝')
    if birth and start <= birth < end:
        cuts[birth].append('出生')
    for point, _ in changes:
        cuts[point].append('小限')
    for point in sorted({x for a,b,_ in major for x in (a,b)}):
        if start <= point < end:
            cuts[point].append('大限')
    chain, mars = buffered(chart, start-MARGIN, end+MARGIN) if local else ([], {})
    as_of = instant(line['as_of']) if line.get('as_of') else None
    segments = []
    for a, b in pairwise(sorted(cuts)):
        methods = ['civil', 'lichun'] if mode == t.U else [mode]
        variants = defaultdict(list)
        for method in methods:
            variants[year - int(method == 'lichun' and a < term)].append(method)
        for tai_year, labels in variants.items():
            tai = t.BR[(tai_year-4) % 12]
            moves = t.year_moves(tai)
            missing = []
            born = line.get('birth_year')
            before = a < birth if birth else type(born) is int and year < born
            uncertain = not tz and (a <= start + MARGIN or b > end - MARGIN)
            if uncertain:
                missing.append('事件時區未定，公曆歸年 uncertain')
            if before:
                missing.append('出生前')
            if small_gap:
                missing.append(small_gap)
            small = UNKNOWN if small_gap or before else small_at(chart, cfg, a, changes, birth)
            active = next((row for lo, hi, row in major if lo <= a < hi), None)
            if not active:
                missing.append('缺精確大限交接表或該段未覆蓋')
            if any(key in line for key in ('transit_planets','transit_stars')):
                missing.append('外部年度彙總未作瞬時取證')
            flags = []
            if as_of is not None and a <= as_of < b:
                if line.get('tai_sui_branch') and line['tai_sui_branch'] != tai:
                    flags.append('原標太歲支與指定時點不符')
            row = dict(civil_year=year, start_utc=iso(a), end_utc=iso(b), boundary_reasons=cuts[a],
                       scenario_id='+'.join(labels), tai_sui_year=tai_year, tai_sui_branch=tai,
                       major_limit=active['branch'] if active and not before else UNKNOWN,
                       small_limit=small if not before else UNKNOWN, missing=missing, conflict=flags,
                       precision='uncertain' if uncertain or before or flags else 'instant',
                       source=dict(major=active['source'] if active else None, small=line.get('xiaoxian_source')),
                       太歲四動=moves, 流年化曜=t.huayao_lookup(t.ST[(tai_year-4)%10], config=cfg))
            if as_of and a <= as_of < b:
                row['as_of'] = True
            if not tz and uncertain:
                row['possible_civil_years'] = [year-1,year] if a<=start+MARGIN else [year,year+1]
            if active and not before and not flags and not uncertain:
                row['限主'] = routes.LORDS[t.idx(active['branch'])]
                row['限主四動'] = [
                    dict(層='原', 星=row['限主'], 支=place[0], 動=moves[place[0]])
                    for place, stars in chart['落星'].items()
                    if row['限主'] in stars and place[0] in moves]
            row.update(segment_samples([] if before else chain, mars, a, b, moves, contact_detail=contact_detail))
            # 兩道年限切點可能夾出比採樣步長短的有效段。只在 R92 本地模式實算。
            if (local and cfg['limit_year_boundary']=='calendar_month_utc'
                    and row['precision']=='instant' and not row['observations']
                    and not line.get('data_cutoff') and cfg['local_ephemeris'].get('ji_model')=='shoushi_precession'):
                mid = a+(b-a)//2
                sample = sky.sample_at(iso(mid),cfg)
                stars = {s['name']:s for s in sample['stars']}
                extra_mars = {mid:'逆留'} if stars['火星']['motion'] in ('逆','留') else {}
                row.update(segment_samples([(mid,stars)],extra_mars,a,b,moves,contact_detail=contact_detail))
                row['短段補採UTC'] = iso(mid)
            if '限主' in row:
                row['限主四動'].extend(e for e in row['transits'] if e['星']==row['限主'] and e['動'])
            if small != UNKNOWN and not flags and not uncertain:
                hint = routes.career_reminder(chart,dict(小限=small,起例=cfg['xiaoxian_start']),moves)
                if hint:
                    row['轉譯提醒'] = hint
            segments.append(row)
    margins = []
    if not tz:
        for stamp, _ in chain:
            if (start-MARGIN <= stamp < start or end <= stamp <= end+MARGIN):
                margins.append(dict(id=iso(stamp), precision='uncertain', reason='窗外鄰年候選，未計入本年'))
    return dict(segments=segments, adjacent_candidates=margins, lichun=dict(utc=iso(term), residual_deg=residual, frame='ECT',
                engine='astronomy-engine '+version), event_timezone=cfg.get('event_timezone',t.U),
                tzdb=zone_version(), year_basis='僅 segments 分時計算，原年表保留作公曆對照')
