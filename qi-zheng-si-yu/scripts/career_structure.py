"""R83 官祿試作。只歸納可核實的結構，不將詩訣或流星回寫為本命。"""
from copy import deepcopy
from functools import lru_cache
import json
import re

if __package__:
    from . import chart_lookup as lookup, evidence_routes as routes, rule_conditions as rc
    from . import timeline_calc as t, year_boundaries as boundaries
else:
    import chart_lookup as lookup
    import evidence_routes as routes
    import rule_conditions as rc
    import timeline_calc as t
    import year_boundaries as boundaries


# 這裡的宮名只表示《御定五星精義》頁 89 的七強分類，不能替代星體旺衰。
STRONG = {'命宮', '財帛', '田宅', '男女', '夫妻', '官祿', '福德'}
ASPECT = {0: '同宮', 4: '三合', 6: '對宮', 8: '三合'}
ALTERNATIVE = {
    '財帛':'《三辰通載》正文列次弱，括注另有「財帛從為近強」，保留兩讀',
    '遷移':'《三辰通載》列近強，與本表不同',
}
ROLES = ('恩', '次恩', '用', '仇', '難')
STARS = tuple(rc.STARS.values())
MOTION_REVIEW = {'逆','留','伏','伏逆','留逆','遲'}
SEASONS = dict(zip('寅卯辰巳午未申酉戌亥', '春春春夏夏夏秋秋秋冬冬冬'))


@lru_cache(maxsize=1)
def sources():
    """顯式引用表只連到原庫已核段，同一張卡可有多處不同引文。"""
    records = t.table('career_sources')
    ids = {row['source_card_id'] for row in records.values()}
    cards = {}
    with (rc.search.root / 'index/cards.jsonl').open(encoding='utf8') as stream:
        for line in stream:
            if any(cid in line for cid in ids):
                card = json.loads(line)
                if card['id'] in ids:
                    cards[card['id']] = card
                    if len(cards) == len(ids):
                        break
    for row in records.values():
        rc.validate_source(row, cards.get(row['source_card_id'], {}))
    return records


@lru_cache(maxsize=1)
def roles():
    """直接讀頁 10 七列。日、月各有次恩，不套簡化的五行循環。"""
    table = {}
    for line in sources()['恩難']['quote'].splitlines():
        main = lookup.FULL[line[0]]
        group = {role: [] for role in ROLES}
        for names, role in re.findall(r'([日月木火土金水羅計孛炁]+)為(次恩|恩|難|仇|用)', line[1:]):
            group[role] = [lookup.FULL[n] for n in names.replace('炁', '氣')]
        if not all(group[k] for k in ('恩','難','仇','用')):
            raise ValueError('恩難原表不全')
        table[main] = group
    if set(table) != set(routes.LORDS):
        raise ValueError('七政主星表不全')
    return table


@lru_cache(maxsize=1)
def lodge_lords():
    text = ''.join(sources()['升殿']['quote'].split())
    rows = re.findall(r'([日月水火木金土])躔([、'+lookup.LODGES+r']+)四宿',text)
    table = {name:star for star,names in rows for name in names.split('、')}
    if len(table)!=28 or {k+v for k,v in table.items()}!=set(lookup.LODGE_NAMES):
        raise ValueError('升殿表與宿名對照不符')
    return table


def palace_lord(branch):
    return routes.LORDS[t.idx(branch)] if branch else None


def degree_lord(chart, conflicts):
    # 只讀明示宿名。不能從宮名、角度數字或坐命星猜宿。
    label = chart.get('命度主')
    marked = lookup.FULL.get(lookup.ruler(label))
    text = (chart.get('命度') or '').strip().translate(lookup.TRAD)
    match = re.fullmatch(r'(['+lookup.LODGES+r'])宿?([木火土金水日月])?(?:初|[〇零一二三四五六七八九十百0-9.]+)?(?:度(?:[0-9]+分)?)?',text)
    derived = None
    if match:
        elem = lodge_lords()[match[1]]
        if match[2] and match[2] != elem:
            conflicts.append('命度宿名與所標宿主不合')
            return None
        derived = lookup.FULL[elem]
    if label and marked not in routes.LORDS:
        conflicts.append('命度主原標未能解析')
        return None
    if derived and marked and derived != marked:
        conflicts.append('命度與命度主原標不合')
        return None
    return marked or derived


def relation(location, target):
    if not location or not target:
        return None
    return ASPECT.get((t.idx(location)-t.idx(target)) % 12, '其他宮')


def observed(group, positions, target):
    """同宮及三方對照的可見性。缺星且無肯定見證，不能給否定答案。"""
    if not target:
        return None
    return rc.any_known([relation(positions[s],target)!='其他宮' if s in positions else None
                         for s in group])


def inspect_place(branch, main, positions):
    if not branch or not main:
        return None
    table = roles()[main]
    links = []
    for star in STARS:
        aspect = relation(positions.get(star),branch)
        if aspect in ASPECT.values():
            role = next((k for k in ROLES if star in table[k]),None)
            links.append(dict(星=star,支=positions[star],位置=aspect,相對角色=role))
    occupants = [row['星'] for row in links if row['位置']=='同宮']
    visible = {k:observed(group,positions,branch) for k,group in table.items()}
    return dict(支=branch,取用基準=main,原守=occupants,
                空宮=False if occupants else (True if len(positions)==11 else None),
                守照=links,見=visible,依據=['恩難','制化','高強','受制'])


def season_hint(main, month):
    """頁 16 列出的旺衰對。季月交接不代選土令，日月另論。"""
    if month not in SEASONS:
        return None
    if main in ('太陽', '太陰'):
        return '日月另論'
    if month in '辰未戌丑':
        return '季月另核'
    strong, weak = {'春':'木土', '夏':'火金', '秋':'金木', '冬':'水火'}[SEASONS[month]]
    return {strong:'得令', weak:'衰極'}.get(lookup.STARS[main], '原段未分強弱')


def profile(main, ctx):
    if not main:
        return None
    where = ctx['positions'].get(main)
    offset = (t.idx(ctx['life'])-t.idx(where))%12 if ctx['life'] and where else None
    house = routes.HOUSES[offset] if offset is not None else None
    lodge = ctx['lodges'].get(main,{}).get('宿')
    states = ctx['motion'].get(main,set())
    motion = next(iter(states)) if len(states)==1 and main not in ctx['physical'].get('衝突',[]) else None
    lights = {'晝':('太陽','木星','土星','水星'), '夜':('太陰','火星','金星')}
    day = ctx['day']
    return dict(星=main,落支=where,宮職=house,七強宮=house in STRONG if house else None,
                宮強異說=ALTERNATIVE.get(house),
                歸垣=palace_lord(where)==main if where else None,
                升殿=lodge_lords()[lodge]==lookup.STARS[main] if lodge else None,
                宿=lodge,行度=motion,有光=main in lights[day] if day in lights else None,
                時令對照=season_hint(main, ctx['config'].get('solar_month_branch')),
                相對星表=deepcopy(roles()[main]),
                落點查核=inspect_place(where,main,ctx['positions']),
                依據=['宮序','宮主','高強','宮強異說','歸垣','升殿','衰旺','恩難','時令','晝夜'])


def foundation(chart, ctx):
    life = ctx['life'] or None
    body = ctx['body'] or None
    conflicts = []
    masters = {'命宮主':palace_lord(life), '命度主':degree_lord(chart,conflicts),
               '身宮主':palace_lord(body)}
    for key, expected in [('命宮主',masters['命宮主']),('身宮主',masters['身宮主'])]:
        if chart.get(key) and expected and lookup.FULL[lookup.STARS[chart[key]]] != expected:
            conflicts.append(key+'與本次宮主表不合')
    supplied = chart.get('命主')
    if supplied and life and ctx['master'] != masters['命宮主']:
        conflicts.append('原標命主與《御定五星精義》宮主不同，保留取法差異')
    original_body = chart.get('身主')
    if original_body and body and lookup.FULL[lookup.STARS[original_body]] != masters['身宮主']:
        conflicts.append('原標身主與身宮主不同，保留取法差異')
    month = ctx['config'].get('solar_month_branch')
    season = SEASONS.get(month)
    day = ctx['day'] if ctx['day'] in ('晝','夜') else None
    checks = []
    if life == '午':
        checks.append('午宮安命，原文專重宮主')
    if masters['命度主'] == '太陽':
        checks.append('四日度立命，原文專重度主')
    if life == '未':
        checks.append('未宮安命，另查本宮及三方扶剋')
    return dict(命宮=life,身宮=body,原標命主=supplied,原標身主=original_body,
                月份原標=chart.get('月份'),節月=month,四時=season,晝夜=day,
                諸主={k:profile(v,ctx) for k,v in masters.items()},口徑待核=conflicts,宮度特例=checks,
                依據=['命主','宮主','度主','升殿','宮度','四時','時令'])


def seasonal_exception(main, place, season):
    """只列原書點名的春木逢金、秋金逢火。不把羅睺代作火星。"""
    examples = {'木星':('春','金星'),'金星':('秋','火星')}
    if main not in examples:
        return []
    when, other = examples[main]
    if season != when or not place:
        return []
    return [dict(條件=when+main[0]+'逢'+other[0],位置=r['位置'],處置='克我者亦可能取用，保留反證',
                 依據='四時') for r in place['守照'] if r['星']==other]


def contact(place):
    """分開記見難與救應候選，沒有證明救應已成功的分支。"""
    if not place:
        return None
    seen=place['見']
    aid=rc.any_known([seen['恩'],seen['用']])
    if seen['難'] is True:
        if aid is True:
            state='見難，兼見恩用候選'
        elif aid is False:
            state='見難，所查範圍未見恩用'
        else:
            state='見難，救應資料不足'
    elif seen['難'] is None:
        state='難星位置未核全'
    elif seen['恩'] is True:
        state='見恩，所查範圍未見難'
    else:
        state='所查範圍未見難'
    return dict(狀態=state,見難=seen['難'],見恩用=aid,見次恩=seen['次恩'],
                仇與恩並見=both(seen['仇'],seen['恩']),
                依據=['恩難','制化','援星'])


def both(a,b):
    if a is False or b is False:
        return False
    return True if a is True and b is True else None


def cross_roles(base, master):
    """官祿主可能同時為另一主的難星。星體重複時仍只是一個落點。"""
    links = {}
    for role, row in base['諸主'].items():
        if not row:
            links[role] = None
            continue
        star = master['星']
        tag = next((name for name,group in row['相對星表'].items() if star in group), None)
        links[role] = dict(官祿主所屬=tag,同星=star==row['星'],
                           兩主位置=relation(master['落支'],row['落支']))
    return links


def check_helpers(ctx, palace, master):
    """只查官祿主的直接援星，不循環把援星的援星當成新的支持。"""
    helpers = {}
    for label, site in [('本宮', palace), ('主星落點', master['落點查核'])]:
        if not site:
            continue
        for link in site['守照']:
            role, star = link['相對角色'], link['星']
            if role not in ('恩','次恩','用'):
                continue
            if star not in helpers:
                row = dict(星=star,取用角色=role,落支=link['支'],照見=[],依據=['援星','制化','恩難'])
                helpers[star] = row
                if star not in routes.LORDS:
                    row.update(待核='四餘另核，不套七政強弱表')
                else:
                    own = profile(star,ctx)
                    row.update({k:own[k] for k in ('七強宮','歸垣','升殿','有光','時令對照','行度')})
                    row['自身見難'] = own['落點查核']['見']['難']
                    row['依據'] = list(dict.fromkeys(row['依據']+own['依據']))
            helpers[star]['照見'].append(dict(部位=label,位置=link['位置']))
    return list(helpers.values())


def career(ctx, base):
    life = ctx['life']
    if not life:
        return None
    branch = t.shift(life,-routes.HOUSES.index('官祿'))
    main = palace_lord(branch)
    palace = inspect_place(branch,main,ctx['positions'])
    master = profile(main,ctx)
    return dict(官祿宮=palace,官祿主=master,援星候選=check_helpers(ctx,palace,master),
                官主對身命=cross_roles(base,master),
                宮與主同支=master['落支']==branch if master['落支'] else None,
                分查={'本宮':contact(palace),'主星落點':contact(master['落點查核'])},
                依據=['宮序','宮主','體用','受制','援星','制化'])


def synthesize(chart, base, office, ctx):
    """依充分資料決定查證順序。列為待查的例外，不能參與正負相抵。"""
    gaps = list(base['口徑待核'])
    if chart.get('boundary_warning'):
        gaps.append('盤面有交界提醒，須分情境核對')
    for key in ('命宮','身宮','四時','晝夜'):
        if not base[key]:
            if key=='四時' and base['月份原標']:
                gaps.append('月份有原標，節月支未核')
            else:
                gaps.append(key+'待核')
    anchors = base['諸主']
    for key,row in anchors.items():
        if not row and key=='命度主':
            gaps.append(key+'未定')
        elif row and not row['落支']:
            gaps.append(key+'未定位')
    absent = [star for star in STARS if star not in ctx['positions']]
    if absent:
        gaps.append('本命缺星：'+'、'.join(absent))
    out = dict(方向='待核',證據層次='局部資料',缺口=gaps,支持=[],受制=[],另核=[],
               依據=['體用','宮度','援星','受制','制化','四時','衰旺','時令','晝夜','高強'])
    if not office:
        return out
    master = office['官祿主']
    main = master['星']
    if not master['落支']:
        gaps.append('官祿主未定位')
    if not master['宿']:
        gaps.append('缺官祿主宿名，不能核升殿')
    if main not in ('太陽','太陰') and not master['行度']:
        gaps.append('官祿主行度待核')
    if master['有光'] is False:
        out['另核'].append('官祿主在本晝夜表未列有光，仍須查實際旺衰')
    if master['時令對照'] in ('衰極', '季月另核'):
        out['另核'].append('官祿主按五行對照為'+master['時令對照']+'，須核時令')
    if master['歸垣']:
        out['支持'].append('官祿主歸垣')
    if master['升殿']:
        out['支持'].append('官祿主升殿')
    if master['行度'] in MOTION_REVIEW:
        out['另核'].append('官祿主行度為'+master['行度']+'，須併核得地與救援')
    # 宮和主同支只列一次，其他重疊位置也不計票。
    sites = {'本宮':office['官祿宮']}
    if not office['宮與主同支'] and master['落點查核']:
        sites['主星落點']=master['落點查核']
    has_support = False
    for key,place in sites.items():
        seen=place['見']
        if seen['恩']:
            has_support = True
            out['支持'].append(key+'見恩')
        if seen['難']:
            out['受制'].append(key+'見難')
            if seen['恩'] or seen['用'] or seen['次恩']:
                out['另核'].append(key+'亦見恩、次恩或用，須核援星是否得力')
        if seen['仇'] and seen['恩']:
            out['另核'].append(key+'恩仇並見，須查是否破恩')
        for ex in seasonal_exception(main,place,base['四時']):
            out['另核'].append(key+ex['條件']+'（'+ex['位置']+'），'+ex['處置'])
    for row in office['援星候選']:
        if row.get('自身見難') or row.get('時令對照')=='衰極' or row.get('行度') in MOTION_REVIEW:
            out['另核'].append(row['星']+'為援星候選，自身有受制或失時線索，不能逕作解救')
    if master['宮強異說']:
        out['另核'].append('官祿主所落宮有另說，方向僅按《御定五星精義》查核')
    if master['七強宮'] is False:
        out['另核'].append('官祿主在七強以外，不能只憑升殿判強')
    for key,link in office['官主對身命'].items():
        if link and link['官祿主所屬']=='難' and link['兩主位置'] in ASPECT.values():
            out['另核'].append('官祿主對'+key+'屬難且在守照範圍，須查是否成克')
    for key,row in anchors.items():
        if row and row['落點查核']:
            if row['落點查核']['見']['難']:
                out['另核'].append(key+'落處亦見難，須分查身命救應')
            if row['時令對照']=='衰極':
                out['另核'].append(key+'對照時令見衰，須回查宮度取用')
            if row['七強宮'] is False:
                out['另核'].append(key+'落處在七強以外，應核實際旺衰')
    if gaps:
        return out
    out['證據層次']='宮、主、身命已對照'
    if out['受制'] and (out['支持'] or out['另核']):
        out['方向']='見制，仍須核制化'
    elif out['受制']:
        out['方向']='受制線索較明確'
    elif has_support and not out['另核'] and (master['升殿'] or master['歸垣']):
        out['方向']='扶助線索較明確'
    else:
        out['方向']='尚無單一方向'
    return out


# 只註記原句談的是哪一面，不給權重。為防條文改版後錯套，每項都核原句。
DIRECT = {
    'B2-31':('扶助','月居官祿最高強'),
    'B2-32':('扶助','日居官祿要為主'),
    'B2-33':('受制','羅入官宮'),
    'B2-34':('受制','計入官祿'),
    'B2-77':('扶助','土木同宮福祿星'),
}


def supporting(ctx, ruling):
    """先完成結構核對，後讀篇章。正例、保留、反例皆可追索，不以分句反推星位。"""
    pool = dict(官祿直引=[],相反線索=[],待核=[],排除=[],相關旁證=[],其他主題條數=0)
    for rule in rc.catalog():
        if rule['scope']!='natal':
            continue
        if '事業' not in rule['event_domain']:
            pool['其他主題條數']+=1
            continue
        rid=rule['rule_id']
        row=rc.evaluate(rule,ctx)
        if row['pool']=='excluded':
            pool['排除'].append(rid)
            continue
        if row['pool']=='withheld':
            pool['待核'].append(rid)
            continue
        if rid not in DIRECT or row['pool']=='method_references':
            pool['相關旁證'].append(rid)
            continue
        voice, fragment = DIRECT[rid]
        src = rule['source']
        if fragment not in src['quote']:
            raise ValueError('官祿分句已變更，須複核 '+rid)
        issues = list(row['withheld_clauses'])+row['scope_notes'].get('output_limit',[])
        issues.extend(x['處置']+'「'+x['分句']+'」' for x in row['受限分句'])
        if rid=='B2-77' and ctx['day']!='晝':
            voice='須核時段'
        issues.extend(row['notice'])
        pool['官祿直引'].append(dict(條號=rid,原句側重=voice,來源=deepcopy(src),限制=issues))
    for row in pool['官祿直引']:
        if ((row['原句側重']=='受制' and ruling['支持']) or
                (row['原句側重']=='扶助' and ruling['受制'])):
            pool['相反線索'].append(row['條號'])
    pool['同題異向']=len({r['原句側重'] for r in pool['官祿直引']} & {'扶助','受制'})>1
    return pool


def checked_samples(segment):
    """把時間、名單和每星計數驗在同一處，供結構與佐證共用。"""
    rows = segment.get('observations', [])
    counts = segment.get('coverage', {}).get('各星採樣數', {})
    allowed = set(segment.get('sampled_stars', []))
    ids = segment.get('transit_sample_ids', [])
    if not rows and not ids and not allowed and not any(counts.values()):
        return [], '未採樣'
    eligible = {'木星','土星','羅睺','計都','月孛','紫氣','火星'}
    stamps = set(ids)
    start, end = map(boundaries.instant, (segment['start_utc'],segment['end_utc']))
    if (len(stamps) != len(ids) or len(rows) != len(stamps)
            or {r['id'] for r in rows} != stamps
            or any(not start <= boundaries.instant(stamp) < end for stamp in stamps)):
        return [], '時間或編號不符'
    if (not allowed <= eligible or any(type(n) is not int or n < 0 for n in counts.values())
            or {k for k,n in counts.items() if n} != allowed
            or any(not set(r['positions']) <= allowed for r in rows)):
        return [], '採樣名單不符'
    for star in allowed:
        if counts[star] != sum(r['positions'].get(star) in tuple(t.BR) for r in rows):
            return [], '採樣數不符'
    return (rows, '已核') if allowed else ([], '未採樣')


def transit_contacts(rows, point):
    """只取本段內原有採樣，火星沿用 R82 的逆留或連續採樣資格。"""
    if not rows:
        return None
    out = []
    for star in ('木星','土星','羅睺','計都','月孛','紫氣','火星'):
        hits = [r['id'] for r in rows if r['positions'].get(star) == point and
                (star != '火星' or r.get('mars_basis') in ('逆留','跨採樣同宮'))]
        if hits:
            out.append(dict(星=star,同支時點=sorted(hits)))
    return out


def time_layer(ctx, office, seg):
    """年界未定的平行方案各算各的，各層只核位置交集。"""
    out=dict(起=seg['start_utc'],迄=seg['end_utc'],情境=seg['scenario_id'],
             狀態='待核',缺項=seg.get('missing',[]),衝突=seg.get('conflict',[]),
             交會=[],段落對照=[],依據=['行限','四動','流年'])
    if not office or seg.get('precision')!='instant' or seg.get('conflict'):
        return out
    major, tai = seg.get('major_limit'),seg.get('tai_sui_branch')
    moves=t.year_moves(tai) if tai in tuple(t.BR) else {}
    rows, check = checked_samples(seg)
    if not rows:
        seg = dict(seg, sampled_stars=[], transit_sample_ids=[], observations=[], coverage={})
    out.update(狀態='逐項核對',採樣核對=check,大限=major if major in tuple(t.BR) else None,
               太歲=tai if moves else None,採樣星=seg.get('sampled_stars',[]))
    targets={}
    for label,branch in [('官祿宮',office['官祿宮']['支']),('官祿主落點',office['官祿主']['落支'])]:
        if branch:
            targets.setdefault(branch,[]).append(label)
        else:
            out['缺項']=[*out['缺項'],label+'不明']
    for point, labels in targets.items():
        residents=[s for s in STARS if ctx['positions'].get(s)==point]
        visits=transit_contacts(rows,point)
        reached=major==point if out['大限'] else None
        moved=point in moves if moves else None
        sampled=bool(visits) if visits is not None else None
        out['交會'].append(dict(部位=labels,支=point,原守=residents,
                               大限到此=reached,太歲四動=moves.get(point,'未見四動') if moves else None,
                               流曜到此=visits,三層同支已觀測=both(both(reached,moved),sampled)))
    # 保留各書原有的行限條文用途，不把限宮壓逼當作官職變動。
    # 本命已經核過，不在每段重算日出沒或七政行度。
    samples = {r['id']:r['positions'] for r in rows}
    segment_ctx=dict(ctx,segment=seg,samples=samples)
    for rule in rc.catalog():
        if rule['scope']=='segment':
            row=rc.evaluate(rule,segment_ctx)
            if row['pool']!='excluded':
                out['段落對照'].append(dict(條號=row['rule_id'],分池=row['pool'],
                    限制=row['withheld_clauses']+row['scope_notes'].get('output_limit',[])))
    return out


def build(chart, facts, years=()):
    refs=sources()
    ctx=rc.context(chart,facts)
    base=foundation(chart,ctx)
    office=career(ctx,base)
    ruling=synthesize(chart,base,office,ctx)
    timing=[time_layer(ctx,office,seg) for year in years for seg in year.get('segments',[])]
    citations=supporting(ctx,ruling)
    return dict(版本=1,取法='御定五星精義。宮序依張果星宗，太歲四動依望斗仙經，三辰通載只對讀。',
                本命=base,官祿=office,結構判讀=ruling,分段引動=timing,條文對照=citations,
                出處=deepcopy(refs),限制=['局部結構，不據此推定職涯事件或預測年份。',
                              '恩、用只列救應候選。未見不等於無救，次恩不併入正恩。',
                              '原守與流曜不跨層生剋。無分段時不推引動，缺採樣不能當作未到。'])
