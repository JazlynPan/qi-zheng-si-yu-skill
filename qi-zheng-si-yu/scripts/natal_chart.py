"""R92 本命輸入。直接讀取 JSON，輸出可供 chart_lookup 使用的正規化盤。"""
import json
import math
import sys

if __package__:
    from . import birth_time, limit_intervals, local_ephemeris as sky, natal_facts
    from . import palace_structure as ps, timeline_calc as t, year_boundaries as y
else:
    import birth_time, limit_intervals, local_ephemeris as sky, natal_facts
    import palace_structure as ps, timeline_calc as t, year_boundaries as y


def lodge(angle, anchor):
    """依表列古度定位宿名，對外統一輸出周天 360° 的宿內距離。"""
    table = sky.mansion_table()
    rows = table['mansions']
    first = next(i for i,r in enumerate(rows) if r['name']=='箕')
    distance = (angle-anchor)%360*table['circle']/360
    for row in rows[first:]+rows[:first]:
        if distance < row['ecliptic']:
            return {'宿':row['name'].translate(ps.lookup.TRAD),'度':distance*360/table['circle']}
        distance -= row['ecliptic']
    return {'宿':'箕','度':0.0}


def configuration(data):
    options = dict(zero_branch='戌',branch_step=-1,utc_time='12:00:00',step_days=5,
                   node_mode='mean',apogee_mode='mean',ji_model='shoushi_precession',
                   ji_source=sky.JI_SOURCE)
    cfg = dict(coord_system='ECT',degree_model='uniform_30',xiu_system='授時曆黃道宿幅',
               birth_timezone=data['timezone'],event_timezone=data.get('event_timezone',t.U),
               local_ephemeris=options,node_convention='rahu_descending',
               day_night_method='sunrise_inclusive_sunset_exclusive',
               ming_gong_method='sun_to_mao',shen_gong_method=data['shen_method'],
               tai_sui_boundary='lichun',limit_year_boundary='calendar_month_utc',
               tongxian_base=data['tongxian_base'],tongxian_method='degree_split',
               limit_system='dongwei_100_5',tongxian_rounding='exact',use_flying_limit=False,
               xiaoxian_start='ming',xiaoxian_handover=data['xiaoxian_handover'],
               xiaoxian_count='completed_birthdays' if data['xiaoxian_handover']=='birthday' else 'tai_sui',
               time_basis=data['time_basis'],day_start=data['day_start'])
    if cfg['time_basis'] not in ('apparent','mean') or cfg['shen_gong_method'] not in ('moon','reverse_you'):
        raise ValueError('地方時或身宮取法無效')
    if cfg['xiaoxian_handover'] not in ('birthday','lichun'):
        raise ValueError('小限交接須明選 birthday 或 lichun')
    y.zone(cfg['event_timezone'])
    return t.settings(cfg)


def movement(snapshot, rules):
    if not isinstance(rules,dict) or set(rules)-set(sky.PLANETS):
        raise ValueError('行度標準須逐星指定')
    labels = []
    details = {}
    for star in sky.PLANETS:
        row = snapshot['七政'][star]
        rule = rules.get(star,{})
        keys = ('station_deg_day','slow_deg_day','combust_lon_deg')
        if not isinstance(rule,dict) or set(rule)-{'source',*keys}:
            raise ValueError('未知行度參數')
        if rule and (not isinstance(rule.get('source'),str) or rule['source'].strip() in ('',t.U)):
            raise ValueError('分星遲留伏門檻須附來源')
        for k in keys:
            if k in rule and (type(rule[k]) not in (int,float) or not math.isfinite(rule[k]) or rule[k]<0):
                raise ValueError('行度門檻無效')
        station, slow, combust = (rule.get(k) for k in keys)
        if (slow is not None and slow <= (station or 0)) or (combust is not None and combust>180):
            raise ValueError('遲留伏門檻矛盾')
        speed = row['日速']
        separation = abs(sky.delta(row['黃經'],snapshot['七政']['太陽']['黃經']))
        state = sky.motion(speed,station)
        if state=='順' and slow is not None and speed<=slow:
            state='遲'
        hidden = separation<=combust if combust is not None else None
        details[star]=dict(日速=speed,日距黃經差=separation,行度=state,伏=hidden,門檻=rule,
                           待核=[k for k in keys if k not in rule])
        labels.append(star+state)
        if hidden:
            labels.append(star+'伏')
    return '、'.join(labels),details


def palaces(sun, moon, hour, method):
    life = t.shift(sun, t.idx('卯')-hour)
    body = moon if method=='moon' else t.shift(moon, hour-t.idx('酉'))
    return life, body


def build(data):
    fields = {'local','timezone','event_timezone','lat','lon','time_basis','day_start',
              'tongxian_base','xiaoxian_handover','shen_method','gender','motion_rules'}
    if not isinstance(data,dict) or set(data)-fields:
        raise ValueError('請依 R92 出生資料欄位輸入，勿混用外部盤設定')
    cfg = configuration(data)
    stamp = birth_time.resolve(data['local'],data['timezone'])
    zone = y.zone(data['timezone'])
    birth = stamp.astimezone(zone)
    if not 2 <= stamp.year <= 9890:
        raise ValueError('超出交節或交限日期可表示範圍')
    clocks = birth_time.clocks(stamp,data['lat'],data['lon'])
    pillar = birth_time.pillars(stamp,clocks[cfg['time_basis']],cfg['day_start'])
    cfg['solar_month_branch'] = pillar['月'][1]
    solar = natal_facts.solar_day(stamp,zone,data['lat'],data['lon'])
    snap = sky.snapshot(y.iso(stamp))
    anchor = sky.ji_angle(stamp)
    coords = {s:r['黃經'] for s,r in snap['七政'].items()}
    coords.update(sky.extra_angles(snap,cfg,anchor))
    options = cfg['local_ephemeris']
    stars = []
    placements = {}
    for star,angle in coords.items():
        branch,degree = sky.project(angle,options)
        placements.setdefault(branch+'宮',[]).append(star)
        stars.append(dict(星=star,支=branch,宮內度=degree))
    sun,degree = sky.project(coords['太陽'],options)
    moon,moon_degree = sky.project(coords['太陰'],options)
    hour = t.idx(pillar['時'][1])
    life, body = palaces(sun, moon, hour, cfg['shen_gong_method'])
    labels,details = movement(snap,data.get('motion_rules',{}))
    major = limit_intervals.intervals(stamp,life,degree,cfg)
    small_source = ('三辰通載 307–308頁 8f59da163df63f04，按出生地公曆週年'
                    if cfg['xiaoxian_handover']=='birthday' else '張果星宗 9頁 847070db1310bfc2，太歲採立春')
    line = dict(birth_year=birth.year,birth_instant=y.iso(stamp),natal_ect=coords,
                natal_stars=stars,life_deg_in_palace=degree,major_intervals=major,
                xiaoxian_source=small_source, xiaoxian=dict(起宮=life,切換=cfg['xiaoxian_handover'],來源=small_source))
    chart = dict(盤別='個人本命',命宮=life+'宮',身宮=body+'宮',晝夜=solar.get('晝夜'),日出沒=solar,
                 四柱={k:pillar[k] for k in '年月日時'},時辰=pillar['時'][1]+'時',
                 年干=pillar['年'][0],年支=pillar['年'][1],月份=pillar['月'][1]+'月',節氣=pillar['節'],
                 交節UTC=pillar['交節UTC'],地方時={k:v.isoformat() for k,v in clocks.items()},
                 落星=placements,星曜宿度={s:lodge(v,anchor) for s,v in coords.items()},
                 遲留逆伏=labels,行度細節=details,箕初ECT=anchor,config=cfg,timeline=line,
                 版本=dict(星曆=sky.version('astronomy-engine'),時區=y.zone_version(),口徑='R92.2'),
                 來源=dict(安命='9a654d65aceec026',命度='1b09cfb59ad2b747',
                         安身='1b09cfb59ad2b747' if cfg['shen_gong_method']=='moon' else '6a2c544fe198f46b'))
    chart['命宮主']=ps.palace_lord(life)
    chart['身宮主']=ps.palace_lord(body)
    line['排盤紀錄']={k:chart.pop(k) for k in ('日出沒','交節UTC','地方時','行度細節','箕初ECT','版本','來源')}
    line['排盤紀錄']['出生地UTC偏移秒']=int(birth.utcoffset().total_seconds())
    line['排盤紀錄']['夏令調整秒']=int(birth.dst().total_seconds())
    line['排盤紀錄']['宿內單位']='現代度，授時曆黃道宿幅已換算'
    line['排盤紀錄']['命身度說明'] = (
        '命宮支配太陽宮內度，身宮支配太陰宮內度，各依戌起逆排還原黃經後查宿。'
        '日月本星黃經另見 timeline.natal_ect。')
    line['排盤紀錄']['原始日速']={s:r['日速'] for s,r in snap['七政'].items()}
    if 'gender' in data:
        if data['gender'] not in ('男','女'):
            raise ValueError('請明示男、女，未知時省略 gender')
        chart['性別原標']=cfg['natal_gender']=data['gender']
    for which,branch,offset in [('命',life,degree),('身',body,moon_degree)]:
        angle = (30*(t.idx('戌')-t.idx(branch))+offset)%360
        item = lodge(angle,anchor)
        label = item['宿']+ps.lodge_lords()[item['宿']]
        chart[which+'度主']=label
        chart[which+'度']=label+format(item['度'],'.9f')+'度'
    return chart


if __name__=='__main__':
    try:
        print(json.dumps(build(json.load(sys.stdin)),ensure_ascii=False,allow_nan=False,indent=2))
    except (ValueError,KeyError,TypeError,OverflowError) as exc:
        sys.exit('排盤輸入或口徑需核對 '+str(exc))
