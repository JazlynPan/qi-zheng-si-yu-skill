"""離線讀取單層快照。stdout 只交付 chart_lookup 的輸入，來源疑點另寫 stderr。"""
import argparse
import json
import sys

if __package__:
    from . import chart_lookup as c, timeline_calc as t
else:
    import chart_lookup as c
    import timeline_calc as t

IDS = dict(zip('Sun Moon Mercury Venus Mars Jupiter Saturn LuoHou JiDu YuePo ZiQi'.split(),
               '日月水金火木土羅計孛氣'))
ALIASES = {**IDS, **c.STARS, '太阳':'日', '月亮':'月', '罗':'羅', '计':'計', '罗睺':'羅',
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


def _settings(*sources):
    values = {}
    for source in sources:
        if not isinstance(source,dict):
            raise ValueError('流派設定須為物件')
        for key in t.KEYS:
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


def explicit_config(raw, override, notes=None):
    """先核來源自洽，才套用呼叫端明示口徑。"""
    values = _settings(raw,raw.get('settings') or {},raw.get('config') or {})
    preset = _xiu(raw.get('preset'))
    if preset in ('鄭案恆星','回歸今宿'):
        if values.get('xiu_system',preset)!=preset:
            raise ValueError('宿制與 preset 衝突')
        values['xiu_system'] = preset
    for key,value in _settings(override or {}).items():
        if notes is not None and key in values and values[key]!=value:
            notes.append(f'--config 覆寫 {key} {values.get(key,t.U)} → {value}')
        values[key] = value
    return t.settings(values)


def normalize(raw, source='generic', *, config=None, notes=None, use_inferred_year=False):
    """接受 get_qizheng_positions、通用快照或單筆鄭案，不根據姓名、時間或經度排盤。"""
    if not isinstance(raw,dict) or raw.get('盤別','個人本命')!='個人本命':
        raise ValueError('須提供單層本命物件')
    if notes is None:
        notes = []
    if source=='qizheng-mcp':
        raw = raw.get('structuredContent',raw)
    cfg = explicit_config(raw, config, notes)
    chart = {'盤別':'個人本命','落星':{},'config':cfg}
    motions = []
    labels = []
    if source=='zheng':
        p = raw['printed']
        life,stars = p['lifePalace'],p['stars']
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
        for k in [*c.FIELDS,'命主','身主','命宮主','身宮主','四柱','timeline']:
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
        if star.get('huayao'):
            tags = star['huayao']
            if not isinstance(tags,list) or not all(isinstance(x,str) for x in tags):
                raise ValueError('huayao 須為字串陣列')
            labels.append((name,positions[name],tags))
        if star.get('motion') in ('遲','迟','逆','伏','留','順','顺','速'):
            motions.append(name+star['motion'].translate(str.maketrans('迟顺','遲順')))
        elif type(star.get('retrograde')) is bool:
            motions.append(name+('逆行' if star['retrograde'] else '未標逆行'))
    # 十一星完整，才可從未占用的宮位確認空宮。
    if len(positions)==11 and source!='zheng':
        for b in t.BR:
            chart['落星'].setdefault(b+'宮',[])
    for b,slots in (raw.get('落星') or {}).items():
        if slots==[]:
            key = branch(b)+'宮'
            if chart['落星'].get(key):
                raise ValueError('空宮與落星衝突')
            chart['落星'][key]=[]
    if labels:
        chart['timeline'] = dict(chart.get('timeline',{}))
        records = [dict(r) for r in chart['timeline'].get('natal_stars',[])]
        chart['timeline']['natal_stars'] = records
        for star,b,tags in labels:
            entry = next((r for r in records if r['星']==star and r['支']==b),None)
            if entry is None:
                entry = dict(星=star,支=b)
                records.append(entry)
            entry['化曜原標'] = tags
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
    args = parser.parse_args()
    notes = []
    try:
        chart = normalize(json.load(sys.stdin,object_pairs_hook=c.unique_fields),args.source,
                          config=args.config,notes=notes,use_inferred_year=args.use_inferred_year)
    except (ValueError,KeyError,TypeError,AttributeError,IndexError) as exc:
        parser.error(str(exc))
    print(json.dumps(notes,ensure_ascii=False),file=sys.stderr)
    print(json.dumps(chart,ensure_ascii=False))


if __name__=='__main__':
    main()
