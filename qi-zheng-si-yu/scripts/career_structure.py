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
SEASONS = {branch: season for season, months in (
    ('春', '寅卯辰'), ('夏', '巳午未'), ('秋', '申酉戌'), ('冬', '亥子丑')
) for branch in months}
QUARTER_END = '辰未戌丑'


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
    if month in QUARTER_END:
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
    return dict(勢=('有光' if main in lights[day] else '失光') if day in lights else None,
                星=main,落支=where,宮職=house,七強宮=house in STRONG if house else None,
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
    priority = []
    if life == '午':
        priority.append('命宮主')
        checks.append('午宮安命，原文專重宮主')
    if masters['命度主'] == '太陽':
        priority.append('命度主')
        checks.append('四日度立命，原文專重度主')
    if life == '未':
        checks.append('未宮安命，另查本宮及三方扶剋')
    elif not priority and masters['命宮主'] and masters['命度主'] and masters['命宮主']!=masters['命度主']:
        # 只在時令表明列得令的一方取重。不由另一方衰極反推旺相。
        priority = [k for k in ('命宮主','命度主') if season_hint(masters[k],month)=='得令']
        if priority:
            checks.append(priority[0]+'得令，另一主仍參看')
    return dict(命宮=life,身宮=body,原標命主=supplied,原標身主=original_body,
                月份原標=chart.get('月份'),節月=month,四時=season,晝夜=day,
                諸主={k:profile(v,ctx) for k,v in masters.items()},口徑待核=conflicts,宮度特例=checks,主查=priority or ['命宮主','命度主'],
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


def motion_note(row):
    if row['行度'] not in MOTION_REVIEW:
        return None
    ground = '見垣殿' if row['歸垣'] or row['升殿'] else '未證垣殿'
    return '行度為'+row['行度']+'，'+ground+'，君前、受生與剋戰等條件仍須另核'


def impaired(row):
    return (row.get('自身見難') is True or row.get('七強宮') is False
            or row.get('時令對照') in ('衰極','季月另核') or row.get('行度') in MOTION_REVIEW)


def helper_limits(row):
    """只允許已核的援星支持方向，未知與失勢各留理由。"""
    if row.get('待核'):
        return [row['待核']]
    reasons = []
    for key, disallowed, reason in (
            ('自身見難', True, '自身見難'),
            ('七強宮', False, '落七強以外')):
        if row[key] is None:
            reasons.append(key+'待核')
        elif row[key] is disallowed:
            reasons.append(reason)
    if row['有光'] is None:
        reasons.append('有光待核')
    if row['時令對照'] in (None, '衰極', '季月另核'):
        reasons.append(row['時令對照'] or '時令待核')
    if row['行度'] is None:
        reasons.append('行度待核')
    elif row['行度'] in MOTION_REVIEW:
        reasons.append(motion_note(row))
    return reasons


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
                    row.update({k:own[k] for k in ('七強宮','歸垣','升殿','有光','勢','時令對照','行度')})
                    row['自身見難'] = own['落點查核']['見']['難']
                    row['依據'] = list(dict.fromkeys(row['依據']+own['依據']+['考伏逆','恩星無力']))
                row['限制'] = helper_limits(row)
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


def coverage_gaps(chart, base, office, ctx):
    """缺少恩難星落點時，不能假設該星在守照範圍外。"""
    core = list(base['口徑待核'])
    fine = []
    if chart.get('boundary_warning'):
        core.append('盤面有交界提醒，須分情境核對')
    if not base['命宮']:
        core.append('命宮待核')
    for key in ('身宮','四時','晝夜'):
        if not base[key]:
            fine.append('月份有原標，節月支未核' if key=='四時' and base['月份原標'] else key+'待核')
    anchors = base['諸主']
    for key, row in anchors.items():
        if not row and key=='命度主':
            fine.append(key+'未定')
        elif row and not row['落支']:
            fine.append(key+'未定位')

    main = office['官祿主']['星'] if office else None
    essential = set()
    if main:
        table = roles()[main]
        essential.update([main, *table['恩'], *table['難']])
    for star in STARS:
        if star not in ctx['positions']:
            target = core if star in essential else fine
            target.append('官祿主未定位' if star == main else '本命缺星：'+star)
    if office:
        master = office['官祿主']
        if not master['宿']:
            fine.append('缺官祿主宿名，不能核升殿')
        if main not in ('太陽','太陰') and not master['行度']:
            fine.append('官祿主行度待核')
    return core, fine


def synthesize(chart, base, office, ctx):
    """先確認體用，精修條件不足時只陳述恩難星守照。"""
    core, fine = coverage_gaps(chart, base, office, ctx)
    out = dict(方向='待核',證據層次='骨架不足',骨架缺口=core,未核精修項=fine,
               缺口=core+fine,支持=[],受制=[],另核=[],參看附註=[],
               已核正恩=[],行度分查=[],初判限制=[],
               依據=['仇難遲行','考伏逆','恩星無力','體用','宮度','援星','受制','制化','四時','衰旺','時令','晝夜','高強'])
    if not office:
        return out
    master = office['官祿主']
    main = master['星']
    if master['有光'] is False:
        out['參看附註'].append('官祿主失光，勢受限，力另查')
    if master['時令對照'] in ('衰極', '季月另核'):
        out['另核'].append('官祿主按五行對照為'+master['時令對照']+'，須核時令')
    if master['歸垣']:
        out['支持'].append('官祿主歸垣')
    if master['升殿']:
        out['支持'].append('官祿主升殿')
    if master['行度'] in MOTION_REVIEW:
        out['另核'].append('官祿主'+motion_note(master))
    # 宮和主同支只列一次，其他重疊位置也不計票。
    sites = {'本宮':office['官祿宮']}
    if not office['宮與主同支'] and master['落點查核']:
        sites['主星落點']=master['落點查核']
    has_support = False
    for key,place in sites.items():
        seen=place['見']
        for link in place['守照']:
            star, role = link['星'], link['相對角色']
            if role not in ('仇','難') or star not in routes.LORDS:
                continue
            movement=profile(star,ctx)['行度']
            if movement in MOTION_REVIEW:
                delayed=movement=='遲'
                hint='遲行有減輕之說，未判解救' if delayed else '退留伏逆另核，不能逕套遲行'
                out['行度分查'].append(dict(部位=key,星=star,角色=role,行度=movement,
                                            提醒=hint,依據='仇難遲行' if delayed else '考伏逆'))
                out['另核'].append(key+role+'星'+star+'，'+hint)
        if seen['恩']:
            has_support = True
            out['支持'].append(key+'見恩')
        if seen['難']:
            out['受制'].append(key+'見難')
            if seen['恩'] or seen['用'] or seen['次恩']:
                out['另核'].append(key+'亦見恩、次恩或用，須核援星是否得力')
        if seen['仇'] and seen['恩']:
            out['另核'].append(key+'恩仇並見，須查是否破恩')
        # 四時仍記曆季，季月的令星待定，不能當作春木、秋金已得令。
        if master['時令對照'] != '得令':
            continue
        for ex in seasonal_exception(main,place,base['四時']):
            out['另核'].append(key+ex['條件']+'（'+ex['位置']+'），'+ex['處置'])
    pending=[]
    out['已核正恩']=[r['星'] for r in office['援星候選'] if r['取用角色']=='恩' and not r['限制']]
    for row in office['援星候選']:
        if row.get('有光') is False:
            out['參看附註'].append(row['星']+'失光，勢受限，力另查')
        if row['限制']:
            # 另有合格正恩時，四餘未知不構成反證。實見仇、難仍由上方獨立檢查。
            block = row['取用角色']=='恩' and not out['已核正恩']
            notes = out['另核'] if block else out['參看附註']
            detail=row['星']+'（'+row['取用角色']+'）'+ '、'.join(row['限制'])+'，不能逕作解救'
            notes.append(detail)
            if not impaired(row):
                pending.append(detail)
    if master['宮強異說']:
        out['另核'].append('官祿主所落宮有另說，方向僅按《御定五星精義》查核')
    if master['七強宮'] is False:
        out['另核'].append('官祿主在七強以外，不能只憑升殿判強')
    for key, row in base['諸主'].items():
        if not row or not row['落點查核']:
            continue
        notes = out['另核'] if key in base['主查'] else out['參看附註']
        link = office['官主對身命'][key]
        if link['官祿主所屬']=='難' and link['兩主位置'] in ASPECT.values():
            notes.append('官祿主對'+key+'屬難且在守照範圍，須查是否成克')
        if row['落點查核']['見']['難']:
            notes.append(key+'落處亦見難，須分查身命救應')
        if row['時令對照']=='衰極':
            notes.append(key+'對照時令見衰，須回查宮度取用')
        if row['七強宮'] is False:
            notes.append(key+'落處在七強以外，應核實際旺衰')
    if core:
        return out
    if fine:
        out['證據層次']='體用骨架初判（缺精修項）'
        if out['受制'] and has_support:
            out['方向']='體用見恩難並存'
        elif out['受制']:
            out['方向']='體用見難'
        elif has_support:
            out['方向']='體用見恩'
        else:
            out['方向']='體用未見恩難'
        out['初判限制']=out['受制']+[r for r in out['另核'] if r not in pending]
        if out['初判限制']:
            out['方向']+='（另有限制）'
        return out
    out['證據層次']='宮、主、身命已對照'
    if out['受制'] and (out['支持'] or out['另核']):
        out['方向']='見制，仍須核制化'
    elif out['受制']:
        out['方向']='受制線索較明確'
    elif out['已核正恩'] and not out['另核'] and (master['升殿'] or master['歸垣']):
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
        timing = None
        if rid=='B2-77' and ctx['day']!='晝':
            timing = '夜半範圍待核' if ctx['day']=='夜' else '晝夜待核'
        issues.extend(row['notice'])
        pool['官祿直引'].append(dict(條號=rid,原句側重=voice,時段限制=timing,
                                   來源=deepcopy(src),限制=issues))
    opposite = {'扶助線索較明確':'受制', '受制線索較明確':'扶助'}.get(ruling['方向'])
    for row in pool['官祿直引']:
        if row['原句側重']==opposite and not row['時段限制']:
            pool['相反線索'].append(row['條號'])
    pool['同題異向']=len({r['原句側重'] for r in pool['官祿直引']} & {'扶助','受制'})>1
    return pool


TRANSIT_STARS = ('木星','土星','羅睺','計都','月孛','紫氣','火星')


def checked_samples(segment):
    """時軸異常停整段，每顆星的名單、宮支與計數則獨立核驗。"""
    rows = segment.get('observations', [])
    counts = segment.get('coverage', {}).get('各星採樣數', {})
    allowed = set(segment.get('sampled_stars', []))
    ids = segment.get('transit_sample_ids', [])
    stamps = set(ids)
    start, end = map(boundaries.instant, (segment['start_utc'],segment['end_utc']))
    if (len(stamps) != len(ids) or len(rows) != len(stamps)
            or {r['id'] for r in rows} != stamps
            or any(not start <= boundaries.instant(stamp) < end for stamp in stamps)):
        return [], '時間或編號不符', {}
    names = allowed | set(counts)
    for row in rows:
        names.update(row['positions'])
    rejected = {}
    for star in sorted(names):
        total = counts.get(star)
        places = [r['positions'][star] for r in rows if star in r['positions']]
        if type(total) is not int or total < 0 or total != len(places):
            rejected[star] = '採樣數不符'
        elif (star in allowed) != bool(total) or star not in TRANSIT_STARS:
            rejected[star] = '採樣名單不符'
        elif any(branch not in tuple(t.BR) for branch in places):
            rejected[star] = '宮支無效'
    valid = allowed - rejected.keys()
    if not valid:
        return [], '採樣異常' if rejected else '未採樣', rejected
    clean = [dict(r, positions={k:v for k,v in r['positions'].items() if k in valid}) for r in rows]
    return clean, '部分已核' if rejected else '已核', rejected


def transit_contacts(rows, point, main):
    """角色僅對照官祿主的原表，不跨原流判生剋。"""
    out = []
    sampled = False
    for star in TRANSIT_STARS:
        usable = [r for r in rows if star in r['positions'] and
                  (star != '火星' or r.get('mars_basis') in ('逆留','跨採樣同宮'))]
        if not usable:
            continue
        sampled = True
        hits = [r['id'] for r in usable if r['positions'][star] == point]
        if hits:
            role = '本主' if star==main else next((k for k, names in roles()[main].items() if star in names), None)
            out.append(dict(星=star,相對角色=role,同支時點=sorted(hits)))
    return out if sampled else None


def time_layer(ctx, office, seg):
    """年界未定的平行方案各算各的，各層只核位置交集。"""
    out=dict(起=seg['start_utc'],迄=seg['end_utc'],情境=seg['scenario_id'],
             狀態='待核',缺項=seg.get('missing',[]),衝突=seg.get('conflict',[]),
             交會=[],段落對照=[],依據=['行限','四動','流年','恩難'])
    if not office or seg.get('precision')!='instant' or seg.get('conflict'):
        return out
    major, tai = seg.get('major_limit'),seg.get('tai_sui_branch')
    moves=t.year_moves(tai) if tai in tuple(t.BR) else {}
    rows, check, rejected = checked_samples(seg)
    valid = [star for star in TRANSIT_STARS if any(star in r['positions'] for r in rows)]
    counts = seg.get('coverage', {}).get('各星採樣數', {})
    seg = dict(seg, sampled_stars=valid, transit_sample_ids=[r['id'] for r in rows],
               observations=rows, coverage={'各星採樣數':{k:counts[k] for k in valid}})
    out.update(狀態='逐項核對',採樣核對=check,剔除星=rejected,大限=major if major in tuple(t.BR) else None,
               太歲=tai if moves else None,採樣星=valid)
    targets={}
    for label,branch in [('官祿宮',office['官祿宮']['支']),('官祿主落點',office['官祿主']['落支'])]:
        if branch:
            targets.setdefault(branch,[]).append(label)
        else:
            out['缺項']=[*out['缺項'],label+'不明']
    for point, labels in targets.items():
        residents=[s for s in STARS if ctx['positions'].get(s)==point]
        visits=transit_contacts(rows,point,office['官祿主']['星'])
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


def compare_months(chart, ctx):
    """只比較來源明列的候選，保留本案的節月缺項。"""
    cfg = ctx['config']
    candidates = cfg.get('solar_month_candidates')
    if candidates is None:
        return None
    if (not isinstance(candidates, list) or len(candidates) < 2
            or any(not isinstance(m, str) or m not in SEASONS for m in candidates)
            or len(set(candidates)) != len(candidates)
            or cfg.get('solar_month_branch') not in (None, '', t.U)):
        raise ValueError('節月並查須提供至少兩個不同的候選月支，不可與已定節月並填')
    options = []
    for month in candidates:
        choice = dict(ctx, config=dict(cfg, solar_month_branch=month))
        base = foundation(chart, choice)
        office = career(choice, base)
        result = synthesize(chart, base, office, choice)
        options.append(dict(節月=month, 四時=base['四時'],
                            官祿主時令=office['官祿主']['時令對照'] if office else None,
                            主查=base['主查'],已核正恩=result['已核正恩'],
                            諸主時令={k:r['時令對照'] if r else None for k,r in base['諸主'].items()},
                            方向=result['方向'], 另核=result['另核'], 缺口=result['缺口']))
    common = {k:options[0][k] for k in ('四時','官祿主時令')
              if options[0][k] and all(item[k]==options[0][k] for item in options)}
    # 方向相同仍要逐項核對月令與取用依據，不能讓同一個缺欄標籤冒充共識。
    first = options[0]
    if first['方向']!='待核' and all(
            all(item[k]==v for k,v in first.items() if k!='節月') for item in options[1:]):
        common['方向']=first['方向']
    return dict(分案=options, 候選一致項=common, 限制='僅供比較，不回填節月或改判原案')


def build(chart, facts, years=()):
    refs=sources()
    ctx=rc.context(chart,facts)
    base=foundation(chart,ctx)
    office=career(ctx,base)
    ruling=synthesize(chart,base,office,ctx)
    timing=[time_layer(ctx,office,seg) for year in years for seg in year.get('segments',[])]
    citations=supporting(ctx,ruling)
    return dict(版本=3,取法='御定五星精義。宮序依張果星宗，太歲四動依望斗仙經，三辰通載只對讀。',
                本命=base,官祿=office,結構判讀=ruling,節月並查=compare_months(chart,ctx),
                分段引動=timing,條文對照=citations,
                出處=deepcopy(refs),限制=['局部結構，不據此推定職涯事件或預測年份。',
                              '恩、用只列救應候選。未見不等於無救，次恩不併入正恩。',
                              '原守與流曜不跨層生剋。無分段時不推引動，缺採樣不能當作未到。'])
