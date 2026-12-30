"""離線讀取單層快照。stdout 只交付 chart_lookup 的輸入，來源疑點另寫 stderr。"""
import argparse
import datetime
from itertools import groupby
import re
import json
import sys

if __package__:
    from . import chart_lookup as c, timeline_calc as t, evidence_routes
else:
    import evidence_routes
    import chart_lookup as c
    import timeline_calc as t

IDS = dict(zip('Sun Moon Mercury Venus Mars Jupiter Saturn LuoHou JiDu YuePo ZiQi'.split(),
               '日月水金火木土羅計孛氣'))
ALIASES = {**IDS, **c.STARS, '太阳':'日','太阴':'月', '月亮':'月', '罗':'羅', '计':'計', '罗睺':'羅',
           '计都':'計', '紫气':'氣', '气':'氣'}
OUTER = set('Uranus Neptune Pluto 天王星 海王星 冥王星 天王 海王 冥王'.split())


def branch(value):
    b = value.removesuffix('宮').removesuffix('宫') if isinstance(value,str) else value
    t.idx(b)
    return b


def shoushi_offset(p):
    """僅在呼叫端選取授時赤道試算時，把命宿度換成距該宮界的古度。"""
    table = t.table('shoushi-mansions')
    start = {}
    total = 0
    for m in table['mansions']:
        start[m['name'].translate(c.TRAD)] = total
        total += m['equatorial']
    edge = next(r for r in table['palaces'] if r['branch']==p['lifePalace'])
    origin = start[edge['mansion'].translate(c.TRAD)] + edge['degree']
    offset = (start[p['lifeMansion'].translate(c.TRAD)]+p['lifeDegree']-origin)%total
    if offset>t.SPANS['ancient_30_4375']:
        raise ValueError('授時試算落在另一宮，須另核宿制')
    return round(offset,8)


def _xiu(value):
    return value.translate(str.maketrans('郑恒归','鄭恆歸')) if isinstance(value,str) else value


# 可從明示的 config 轉交的解讀選項。不得把外部身分欄位自動當作古籍分支。
READING_KEYS = ('solar_month_branch','solar_month_candidates','season_rule','natal_gender',
                'natal_physics','natal_ect','natal_sha_stars','natal_benefics')


def _settings(*sources, reading=False):
    values = {}
    for source in sources:
        if not isinstance(source,dict):
            raise ValueError('流派設定須為物件')
        keys = [*t.KEYS, 'after_zhongqi', 'local_ephemeris', 'event_timezone', 'birth_timezone', 'tai_sui_boundary']
        if reading:
            keys.extend(READING_KEYS)
        for key in keys:
            first,*more = key.split('_')
            for label in (key,first+''.join(w.title() for w in more)):
                value = source.get(label)
                if value in (None,'',t.U):
                    continue
                if key=='xiu_system':
                    value = _xiu(value)
                if key in values and values[key]!=value:
                    raise ValueError('流派參數衝突 '+key)
                values[key] = value
    return values


def explicit_config(raw, override, notes=None, *, envelope=None):
    """先核來源自洽，才套用呼叫端明示口徑。"""
    layers = [raw] if envelope is None else [envelope,raw]
    parts = []
    for layer in layers:
        parts.extend((_settings(layer,layer.get('settings') or {}),layer.get('config') or {}))
    values = _settings(*parts,reading=True)
    preset = _xiu(raw.get('preset'))
    if preset in ('鄭案恆星','回歸今宿'):
        if values.get('xiu_system',preset)!=preset:
            raise ValueError('宿制與 preset 衝突')
        values['xiu_system'] = preset
    for key,value in _settings(override or {},reading=True).items():
        if notes is not None and key in values and values[key]!=value:
            if key in READING_KEYS:
                notes.append(f'--config 覆寫 {key}')
            else:
                notes.append(f'--config 覆寫 {key} {values.get(key,t.U)} → {value}')
        values[key] = value
    if 'solar_month_branch' in values:
        t.idx(values['solar_month_branch'])
        if 'solar_month_candidates' in values:
            raise ValueError('節月候選不可與已定節月並填')
    if values.get('natal_gender') not in (None,'男','女'):
        raise ValueError('古籍分支限明選男或女，未定請留空')
    return t.settings(values)


def boundary_warnings(raw, chart):
    warnings = []
    layers = [raw]+[raw[key] for key in ('q','qizheng','meta') if isinstance(raw.get(key),dict)]
    times = set()
    for layer in layers:
        clock = layer.get('trueSolarTime')
        if not clock:
            continue
        if not isinstance(clock,str):
            raise ValueError('真太陽時須為時間字串')
        # 僅補本地鐘面，保留 ISO 日期、秒小數與時區供標準庫驗證。
        clock = re.sub(r'^(?P<date>\d{4}-\d{2}-\d{2}[T ]|)(?P<time>\d{1,2}:\d{1,2}(?::\d{1,2})?)',
                       lambda m: m['date']+':'.join(v.zfill(2) for v in m['time'].split(':')),
                       clock.strip())
        if re.match(r'^\d{4}-\d{2}-\d{2}[T ]',clock):
            time = datetime.datetime.fromisoformat(clock).time()
        else:
            time = datetime.time.fromisoformat(clock)
        times.add(time.replace(tzinfo=None))
    if len(times)>1:
        raise ValueError('真太陽時標記矛盾')
    if times:
        time = times.pop()
        seconds = time.hour*3600 + time.minute*60 + time.second + time.microsecond/1e6
        distance = abs(seconds % 7200 - 3600)
        if distance <= 900:
            warnings.append(dict(項目='真太陽時',距時辰界分鐘=distance/60))
    degree = next((layer['life']['palaceDegree'] for layer in layers
                   if (layer.get('life') or {}).get('palaceDegree') is not None),None)
    if degree is None:
        degree = chart.get('timeline',{}).get('life_deg_in_palace')
    if degree is not None:
        model = chart['config']['degree_model']
        spans = list(t.SPANS.values()) if model == t.U else [t.SPANS.get(model)]
        if type(degree) not in (int,float) or not 0<=degree<=max(t.SPANS.values()):
            raise ValueError('命宮宮內度無效')
        if spans[0] and degree>max(spans):
            raise ValueError('命宮宮內度超出指定度制')
        if model==t.U and degree<=1.5:
            warnings.append(dict(項目='命宮',試算宮幅=spans,距宮界度=degree))
            return warnings
        for span in spans:
            if span and 0 <= degree <= span and min(degree,span-degree) <= 1.5:
                warnings.append(dict(項目='命宮',試算宮幅=span,距宮界度=min(degree,span-degree)))
    return warnings


def annual_transits(samples, target, cfg, *, notes=None):
    """每個採樣點獨立驗證。未標日期者不能佐證火星跨日同宮。"""
    rows, dates = [], set()
    systems = dict(cfg)
    for number, data in enumerate(samples,1):
        q = data.get('q',data.get('qizheng',data))
        meta = data.get('input') or {}
        if any(not isinstance(obj.get('date'),str) for obj in (data,meta,q) if 'date' in obj):
            raise ValueError('採樣日期須為 ISO 日期')
        days = {obj['date'] for obj in (data,meta,q) if obj.get('date')}
        years = {str(obj['year']) for obj in (data,meta,q) if obj.get('year') is not None}
        if len(days)>1 or len(years)>1:
            raise ValueError('流曜日期矛盾')
        day = next(iter(days),None)
        year = next(iter(years),None)
        if len(samples)>1 and not day:
            raise ValueError('多檔流曜每份均須標示採樣日期')
        if day:
            day = datetime.date.fromisoformat(day)
            if day in dates or (year is not None and int(year)!=day.year):
                raise ValueError('採樣日重複或年份矛盾')
            dates.add(day)
            year = day.year
        if year is not None and not re.fullmatch(r'[0-9]{4}',str(year)):
            raise ValueError('流曜年份格式錯誤')
        if target is None and number==1 and year is not None:
            target = int(year)
        if type(target)!=int or (year is not None and int(year)!=target):
            raise ValueError('須指定一致的流曜目標年份')
        system = _settings(explicit_config(data,None),explicit_config(q,None),
                           dict(xiu_system=(data.get('settings') or {}).get('qizhengPreset')))
        for key in ('xiu_system','coord_system','degree_model'):
            if key not in system:
                continue
            if systems[key] not in (t.U,system[key]):
                raise ValueError('流曜口徑不符 '+key)
            systems[key] = system[key]
        sample = []
        stars = q.get('stars') or q.get('bodies')
        if not isinstance(stars,list) or not stars:
            raise ValueError('缺流曜星表')
        for star in stars:
            label = star.get('name') or star.get('star') or star.get('id')
            if label in OUTER:
                continue
            name = c.FULL[ALIASES[label]]
            if name in ('太陽','太陰','水星','金星'):
                continue
            row = dict(星=name,支=branch(star.get('palace') or star.get('palaceBranch')),
                       年份=target,採樣=day.isoformat() if day else f'未標日期#{number}')
            if star.get('palaceDegree') is not None:
                row['宮內度'] = star['palaceDegree']
            if name=='火星':
                motion = star.get('motion') or ''
                if star.get('retrograde') is True or re.fullmatch(
                        r'伏逆|留逆|逆留|逆行?|留|停留|retrograde|stationary',motion,re.I):
                    row['年度依據'] = '逆留'
            sample.append(row)
        t.transit_snapshot(dict(transit_planets=sample,target_year=target),cfg['degree_model'])
        rows.extend(sample)
    if not samples:
        raise ValueError('流曜採樣不可空白')
    evidence_routes.mark_returns(rows)
    mars = [r for r in rows if r['星']=='火星' and not r['採樣'].startswith('未標')]
    # 同宮期間若有明確離宮採樣，歸返後重新起算。
    mars.sort(key=lambda row:row['採樣'])
    seen=set()
    for place,segment in groupby(mars,key=lambda row:row['支']):
        group = list(segment)
        if notes is not None and place in seen:
            notes.append(f"{group[0]['採樣']} 火星回到{place}宮，非連續同宮，重新起算")
        seen.add(place)
        start = datetime.date.fromisoformat(group[0]['採樣'])
        end = datetime.date.fromisoformat(group[-1]['採樣'])
        if (end-start).days>=60:
            for row in group:
                row.setdefault('年度依據','跨採樣同宮')
    return target,[r for r in rows if r['星']!='火星' or '年度依據' in r]


def normalize(raw, source='generic', *, config=None, notes=None, use_inferred_year=False, transits=None):
    """接受 get_qizheng_positions、通用快照或單筆鄭案，不根據姓名、時間或經度排盤。"""
    if not isinstance(raw,dict) or raw.get('盤別','個人本命')!='個人本命':
        raise ValueError('須提供單層本命物件')
    if notes is None:
        notes = []
    envelope = None
    if source=='qizheng-mcp' and 'structuredContent' in raw:
        envelope,raw = raw,raw['structuredContent']
        if not isinstance(raw,dict) or raw.get('盤別','個人本命')!='個人本命':
            raise ValueError('須提供單層本命物件')
    cfg = explicit_config(raw, config, notes, envelope=envelope)
    chart = {'盤別':'個人本命','落星':{},'config':cfg}
    motions = []
    labels = []
    if source=='zheng':
        p = raw['printed']
        life,stars = p['lifePalace'],p['stars']
        if p.get('sex') in ('男','女'):
            chart['性別原標'] = p['sex']
            if cfg.get('natal_gender') not in (None,p['sex']):
                raise ValueError('明選古籍分支與印本性別不合')
        chart.update(四柱=' '.join(p['pillars']),年干=p['pillars'][0][0],年支=p['pillars'][0][1],
                     月份=p['pillars'][1]+'月',時辰=p['pillars'][3][1]+'時',
                     命度=p['lifeMansion'].translate(c.TRAD)+str(p['lifeDegree'])+'度')
        if use_inferred_year:
            if (cfg['xiu_system'],cfg['coord_system'],cfg['degree_model'])!=('shoushi','equatorial','ancient_30_4375'):
                raise ValueError('推定年試算須顯性選定授時赤道古度')
            chart['timeline'] = dict(birth_year=int(raw['inferred']['date'].split('-')[0]),
                                     life_deg_in_palace=shoushi_offset(p))
            notes.append('年標採 GoodStar 推定年，宮內度依授時赤道試算，非原圖明載')
    elif source in ('generic','qizheng-mcp'):
        life_data = raw.get('life') or {}
        body = raw.get('self') or {}
        if not isinstance(life_data,dict) or not isinstance(body,dict):
            raise ValueError('外部命身欄位須為物件')
        if life_data or body:
            for item,field in [(life_data,'命度'),(body,'身度')]:
                if item.get('mansion') and item.get('mansionDegree') is not None:
                    chart[field] = item['mansion'].translate(c.TRAD)+str(item['mansionDegree'])+'度'
            if body.get('palace'):
                chart['身宮'] = branch(body['palace'])+'宮'
            if raw.get('lifeLord') in ALIASES:
                chart['命主'] = c.FULL[ALIASES[raw['lifeLord']]]
        life = raw.get('命宮') or raw.get('lifePalace') or (raw.get('mingGong') or {}).get('branch') or life_data.get('palace')
        if life_data.get('palace') and branch(life_data['palace'])!=branch(life):
            raise ValueError('命宮標記矛盾')
        stars = raw.get('bodies',raw.get('stars',[]))
        if '落星' in raw:
            if stars:
                raise ValueError('不可混用兩組星位')
            stars = []
            for b,names in raw['落星'].items():
                if not isinstance(names,list):
                    raise ValueError('落星須為陣列')
                if not names:
                    chart['落星'][branch(b)+'宮'] = []
                for name in names:
                    record = (raw.get('星曜宿度') or {}).get(name,{})
                    stars.append(dict(star=name,palace=b,mansion=record.get('宿'),degree=record.get('度')))
        for k in [*c.FIELDS,'命主','身主','命宮主','身宮主','四柱','timeline','性別原標']:
            if k not in ('命宮','星曜宿度') and raw.get(k) is not None:
                if k in chart and chart[k]!=raw[k]:
                    raise ValueError(k+'標記矛盾')
                chart[k] = raw[k]
        day = (raw.get('sun') or {}).get('isDaytime',raw.get('dayBirth'))
        if 'dayBirth' in raw and day!=raw['dayBirth']:
            raise ValueError('晝夜標記矛盾')
        if 'transit_planets' in raw:
            timeline = dict(chart.get('timeline',{}))
            if 'transit_planets' in timeline:
                raise ValueError('流曜重複輸入')
            chart['timeline'] = dict(timeline,transit_planets=raw['transit_planets'])
        if day is not None and type(day) is not bool:
            raise ValueError('晝夜布林值不明')
        if type(day) is bool:
            value = '晝' if day else '夜'
            if chart.get('晝夜',value).translate(c.TRAD)!=value:
                raise ValueError('晝夜標記矛盾')
            chart['晝夜'] = value
        hour = (raw.get('birthShichen') or {}).get('branch')
        if hour:
            chart['時辰'] = branch(hour)+'時'
        if raw.get('bodyPalace'):
            body_branch = branch(raw['bodyPalace'])+'宮'
            if chart.get('身宮',body_branch)!=body_branch:
                raise ValueError('身宮標記矛盾')
            chart['身宮'] = body_branch
    else:
        raise ValueError('不支援的資料格式')
    if life:
        chart['命宮'] = branch(life)+'宮'
    positions = {}
    for star in stars:
        label = star.get('id') or star.get('star') or star.get('name') or star.get('zh')
        if label in OUTER:
            notes.append('排除外行星 '+label)
            continue
        if label not in ALIASES:
            raise ValueError('未識別星名 '+str(label))
        name = c.FULL[ALIASES[label]]
        b = star.get('palaceBranch') or star.get('palace')
        if not b:
            notes.append(name+'缺宮，未填')
            continue
        if name in positions:
            raise ValueError('星位重複 '+name)
        positions[name] = branch(b)
        chart['落星'].setdefault(positions[name]+'宮',[]).append(name)
        if star.get('doubtful'):
            notes.append(name+'底本存疑，僅錄原標')
        mansion = star.get('mansionZh') or star.get('mansion')
        if mansion:
            degree = star.get('mansionDegree',star.get('degree'))
            chart.setdefault('星曜宿度',{})[name] = dict(宿=mansion.removesuffix('宿').translate(c.TRAD),度=degree)
        if star.get('huayao') is not None:
            tags = star['huayao']
            if not isinstance(tags,list) or not all(isinstance(x,str) for x in tags):
                raise ValueError('huayao 須為字串陣列')
            labels.append((name,positions[name],tags))
        motion=star.get('motion')
        if isinstance(motion,str):
            motion=motion.strip().translate(str.maketrans('迟顺','遲順'))
        if motion in ('遲','逆','伏','留','順','速','順行','逆行','伏逆','留逆'):
            retro=star.get('retrograde')
            if type(retro) is bool and (
                    (retro and motion.startswith('順')) or (not retro and '逆' in motion)):
                raise ValueError(name+'行度原標與逆行標記矛盾')
            motions.append(name+motion)
        elif type(star.get('retrograde')) is bool:
            motions.append(name+('逆行' if star['retrograde'] else '未標逆行'))
    # 十一星完整，才可從未占用的宮位確認空宮。
    if len(positions)<11:
        chart['missing_stars'] = [name for name in c.FULL.values() if name not in positions]
    if len(positions)==11 and source!='zheng':
        for b in t.BR:
            chart['落星'].setdefault(b+'宮',[])
    for b,slots in (raw.get('落星') or {}).items():
        if slots==[]:
            key = branch(b)+'宮'
            if chart['落星'].get(key):
                raise ValueError('空宮與落星衝突')
            chart['落星'][key]=[]
    if positions and (source!='zheng' or 'timeline' in chart or transits is not None):
        timeline = dict(chart.get('timeline',{}))
        records = {}
        for r in timeline.get('natal_stars',[]):
            name = r['星']
            if name in records or positions.get(name)!=r['支']:
                raise ValueError('本命附註重複或星位不符')
            records[name] = dict(r)
        for name,b in positions.items():
            records.setdefault(name,dict(星=name,支=b)).setdefault('化曜原標',[])
        for name,b,tags in labels:
            if tags:
                records[name]['化曜原標'] = tags
        chart['timeline'] = dict(timeline,natal_stars=list(records.values()))
    if transits is not None:
        timeline = chart.setdefault('timeline',{})
        if 'transit_planets' in timeline or 'transit_stars' in timeline:
            raise ValueError('流曜重複輸入')
        year,rows = annual_transits(transits,timeline.get('target_year'),cfg,notes=notes)
        timeline.update(target_year=year,transit_planets=rows)
    warnings = boundary_warnings(raw,chart)
    prior=raw.get('boundary_warning') or []
    if not isinstance(prior,list):
        raise ValueError('交界提醒須為陣列')
    if prior or warnings:
        chart['boundary_warning'] = [*prior,*(row for row in warnings if row not in prior)]
    if motions:
        chart['遲留逆伏'] = '、'.join(filter(None,[chart.get('遲留逆伏'),*motions]))
    t.palace_geometry(branch(life) if life else None,None,positions,cfg)
    if not {'羅睺','計都'}<=positions.keys():
        notes.append('羅計不全，不能確認對宮')
    if notes:
        chart['轉接備註'] = list(notes)
    c.plan(chart)
    return chart


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',choices=('generic','qizheng-mcp','zheng'),required=True)
    parser.add_argument('--config',type=json.loads)
    parser.add_argument('--use-inferred-year',action='store_true')
    parser.add_argument('--transit-json',help='同年流曜快照，以逗號分隔路徑')
    args = parser.parse_args()
    notes = []
    try:
        samples = None
        if args.transit_json is not None:
            samples = []
            for path in args.transit_json.split(','):
                with open(path.strip(),encoding='utf-8-sig') as f:
                    samples.append(json.load(f,object_pairs_hook=c.unique_fields))
        chart = normalize(json.load(sys.stdin,object_pairs_hook=c.unique_fields),args.source,
                          transits=samples,config=args.config,notes=notes,use_inferred_year=args.use_inferred_year)
    except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError) as exc:
        parser.error(str(exc))
    print(json.dumps(notes,ensure_ascii=False),file=sys.stderr)
    print(json.dumps(chart,ensure_ascii=False))


if __name__=='__main__':
    main()
