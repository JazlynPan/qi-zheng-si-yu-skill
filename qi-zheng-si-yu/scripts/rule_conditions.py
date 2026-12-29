"""B1 先導。只回查已核分句的必要條件，不推算人事結果。"""
from functools import lru_cache
import hashlib
import json
import re

if __package__:
    from . import natal_facts
    from . import search, timeline_calc as t
else:
    import natal_facts
    import search
    import timeline_calc as t

UNKNOWN = 'Unknown'
WARNING = '局部條件成立、未經全盤制化核驗'
STARS = dict(zip('日月金木水火土羅計氣孛','太陽 太陰 金星 木星 水星 火星 土星 羅睺 計都 紫氣 月孛'.split()))
ASPECTS = {'same_palace', 'opposite', 'flank_life'}
OPS = ASPECTS | {'at_life','motion_is','day_night','lodge_is','major_is','tai_is',
                 'life_is','empty_house','transit_at','at_house','gender_is','season_at_house','season_is_nayin'}
KEYS = ('stars','aspects','motions','palace_roles','day_night')


def leaves(expr):
    if not isinstance(expr,dict):
        raise ValueError('條件須為物件')
    if set(expr) == {'not'}:
        yield from leaves(expr['not'])
    elif set(expr) in ({'all'}, {'any'}):
        children = next(iter(expr.values()))
        if not isinstance(children,list) or not children:
            raise ValueError('條件分支不可為空')
        for child in children:
            yield from leaves(child)
    elif expr.get('op') in OPS and not {'not','all','any'}.intersection(expr):
        yield expr
    else:
        raise ValueError('未知條件或邏輯結構')


def index_keys(expr):
    out = {k:set() for k in KEYS}
    for atom in leaves(expr):
        op = atom['op']
        if op in ASPECTS:
            out['aspects'].add(op)
            out['stars'].update(atom['stars'])
        if 'star' in atom:
            out['stars'].add(atom['star'])
        if op=='motion_is':
            out['motions'].add(atom['star']+':'+atom['value'])
        if op in ('at_life','flank_life','life_is'):
            out['palace_roles'].add('命宮')
        if op in ('empty_house','at_house','season_at_house'):
            if type(atom.get('offset')) is not int or not 0 <= atom['offset'] < 12:
                raise ValueError('宮序須為 0 至 11')
            if op=='at_house' and atom.get('star') not in STARS.values():
                raise ValueError('未知星名')
            out['palace_roles'].add('命宮偏移'+str(atom['offset']))
        if op=='day_night':
            out['day_night'].add(atom['value'])
    return {k:sorted(values) for k,values in out.items()}


def validate_source(source, card):
    if (card.get('重複於') or card.get('狀態')=='待我決定' or card.get('適用範圍')!='七政四餘'
            or card.get('id')!=source['source_card_id']):
        raise ValueError('條件來源失效')
    for part in card['引文']:
        if (part.get('狀態')!='可搜尋' or part.get('引用限制')
                or (part['書名'],part['篇名'],part['起行'],part['定位']) !=
                   (source['book'],source['section'],source['line'],source['pages'])):
            continue
        if (source['quote'] and source['quote'] in part['文字']
                and hashlib.sha256(part['文字'].encode()).hexdigest()==source['segment_sha256']):
            return
    raise ValueError('條件底本、書頁、原句或段落雜湊異動 '+source['source_card_id'])


@lru_cache(maxsize=1)
def catalog():
    rows = t.table('conditions_b1') + t.table('conditions_b2')
    ids = {r['source']['source_card_id'] for r in rows}
    cards = {}
    # 逐行只解碼先導表所指的卡片，沿用正式索引。來源版本有變即停止。
    with (search.root/'index/cards.jsonl').open(encoding='utf8') as stream:
        for line in stream:
            if any(key in line for key in ids):
                card=json.loads(line)
                if card['id'] in ids:
                    cards[card['id']]=card
                    if len(cards)==len(ids):
                        break
    if len({r['rule_id'] for r in rows}) != len(rows):
        raise ValueError('條件編號重複')
    for rule in rows:
        source = rule['source']
        validate_source(source, cards.get(source['source_card_id'],{}))
        if rule['claim_strength'] != 'local_trait' or rule['pool'] not in ('specific','method'):
            raise ValueError('先導表僅支援局部條件與查法')
        if rule['counter_review'] not in ('pending','local_reviewed','book_reviewed'):
            raise ValueError('反證核驗狀態無效')
        rule['index_keys'] = index_keys(rule['requires'])
        for signal in rule.get('review_signals',[]):
            signal['index_keys']=index_keys(signal['when'])
        for counter in rule['counter_condition']:
            if any(not counter[k] or counter[k] not in source['quote'] for k in ('target_clause','source')):
                raise ValueError('反證與來源不符')
            counter['index_keys'] = index_keys(counter['when'])
    return rows


# 《張果星宗》卷首六甲納音屬，7abf164309a50eed 起行 11。每兩干支同屬。
NAYIN = {t.ST[i%10]+t.BR[i%12]:element+'星'
         for i,element in enumerate(''.join(x*2 for x in '金火木土金火水土金木水土火木水'*2))}
# 《張果星宗》217 頁，6ada427bf7543e15 起行 37。只接受明選季月土口徑的節月支。
SEASON = dict(zip('寅卯辰巳午未申酉戌亥子丑',[s+'星' for s in '木木土火火土金金土水水土']))


def context(chart, facts, segment=None):
    positions = {name:p[0] for name,p in facts['星宮查詢']}
    motion = {}
    for part in re.split(r'[、，,；;\s]+',chart.get('遲留逆伏') or ''):
        match = re.fullmatch(r'(太陽|太陰|[木火金水土]星|[日月木火金水土])(順行?|逆行?|留|遲|伏|伏逆|留逆)',part)
        if match:
            name = STARS.get(match[1],match[1])
            motion.setdefault(name,set()).add(match[2].removesuffix('行'))
    segment = segment or {}
    samples = {}
    for row in segment.get('observations', []):
        stamp = row['id']
        if stamp in samples:
            raise ValueError('同段採樣時間重複')
        samples[stamp] = row['positions']
    day = facts.get('晝夜處理')
    physical = natal_facts.supplement(chart,day,motion)
    if '晝夜' in physical.get('衝突',[]):
        day = None
    elif day not in ('晝','夜') and not chart.get('晝夜'):
        day = physical.get('日出沒',{}).get('晝夜')
    cfg = chart.get('config') or {}
    season = SEASON.get(cfg.get('solar_month_branch')) if cfg.get('season_rule')=='zhang_quarter_earth' else None
    year = (chart.get('年干') or '')+(chart.get('年支') or '')
    return dict(physical=physical,gender=cfg.get('natal_gender'),season=season,nayin=NAYIN.get(year),
                positions=positions,samples=samples,life=(chart.get('命宮') or '')[:1],
                day=day,lodges=facts.get('宿度原標',{}),
                motion=motion,segment=segment)


def evaluate_atom(atom, ctx):
    op, star = atom['op'], atom.get('star')
    positions, life = ctx['positions'], ctx['life']
    value = atom.get('value')
    segment = ctx['segment']
    if op in ('major_is','tai_is'):
        field = 'major_limit' if op=='major_is' else 'tai_sui_branch'
        actual = segment.get(field)
        if segment.get('conflict') or segment.get('precision')!='instant' or actual not in tuple(t.BR):
            return None
        return actual==atom['branch']
    if op=='day_night':
        return ctx['day']==value if ctx['day'] in ('晝','夜') else None
    if op=='motion_is':
        if star in ctx.get('physical',{}).get('衝突',[]):
            return None
        states = ctx['motion'].get(star,set())
        return value in states if len(states)==1 and star in positions else None
    if op=='lodge_is':
        lodge=ctx['lodges'].get(star,{}).get('宿')
        return lodge==value if lodge else None
    if op=='gender_is':
        if value not in ('男','女'):
            raise ValueError('須指定原標男或女')
        return ctx['gender']==value if ctx.get('gender') in ('男','女') else None
    if op=='season_is_nayin':
        return ctx['season']==ctx['nayin'] if ctx.get('season') and ctx.get('nayin') else None
    if op in ('at_house','season_at_house'):
        target = star if op=='at_house' else ctx.get('season')
        return positions[target]==t.shift(life,-atom['offset']) if life and target in positions else None
    if op=='life_is':
        return life==atom['branch'] if life else None
    if op=='at_life':
        return positions[star]==life if life and star in positions else None
    if op=='empty_house':
        if not life:
            return None
        if t.shift(life,-atom['offset']) in positions.values():
            return False
        return True if set(positions)==set(STARS.values()) else None
    if op in ASPECTS:
        a,b=atom['stars']
        if not positions.keys() >= {a,b}:
            return None
        if op=='flank_life':
            if not life:
                return None
            return {positions[a],positions[b]}=={t.shift(life,-1),t.shift(life,1)}
        return t.shift(positions[a],6 if op=='opposite' else 0)==positions[b]
    if op=='transit_at':
        # 此運算子只表示同一時點。年內曾經到訪不能證明同時性。
        name, point = atom['star'], atom['sample_id']
        count = segment.get('coverage',{}).get('各星採樣數',{}).get(name)
        samples=ctx.get('samples',{})
        ids=set(segment.get('transit_sample_ids',[]))
        valid={stamp for stamp in ids if samples.get(stamp,{}).get(name) in tuple(t.BR)}
        if (name not in segment.get('sampled_stars',[]) or type(count)!=int or count<=0 or
                len(valid)!=count or point not in valid or segment.get('precision')!='instant'
                or segment.get('conflict')):
            return None
        return samples[point][name]==atom['branch']
    raise ValueError('不支援的條件')


def check_tree(expr, ctx):
    list(leaves(expr))  # 先驗證完整結構，再逐葉求值並保留缺樣軌跡
    trace = []

    def visit(node):
        if 'not' in node:
            value=visit(node['not'])
            return None if value is None else not value
        if 'all' in node or 'any' in node:
            values=[visit(c) for c in next(iter(node.values()))]
            decisive='any' in node
            if decisive in values:
                return decisive
            return None if None in values else not decisive
        value=evaluate_atom(node,ctx)
        trace.append(dict(condition=node,result=UNKNOWN if value is None else value))
        if value is None and node['op']=='transit_at':
            trace[-1]['reason']=node['star']+'缺該段同時點採樣或覆蓋不一致'
        return value

    return visit(expr), trace


def evaluate(rule, ctx):
    state, trace = check_tree(rule['requires'],ctx)
    counters = []
    if state is True:
        for counter in rule['counter_condition']:
            result, checks=check_tree(counter['when'],ctx)
            counters.append(dict(effect=counter['effect'],target=counter['target_clause'],
                                 source=counter['source'],result=UNKNOWN if result is None else result,
                                 trace=checks))
    unknown=any(c['result']==UNKNOWN for c in counters)
    restrictions = [dict(分句=c['target'],處置=c['effect'] if c['result'] is True else '保留',
                         依據=c['source']) for c in counters if c['result'] is not False]
    if state is False:
        pool='excluded'
    elif state is None or rule['counter_review']=='pending' or unknown:
        pool='withheld'
    elif rule['pool']=='method':
        pool='method_references'
    else:
        pool='specific_matches'
    signals = []
    if state is True:
        for signal in rule.get('review_signals',[]):
            value, checks = check_tree(signal['when'],ctx)
            signals.append(dict(label=signal['label'], result=UNKNOWN if value is None else value,
                                trace=checks))
        if rule.get('transit_review'):
            signal = rule['transit_review']
            seg = ctx['segment']
            checks = []
            for point in seg.get('transit_sample_ids',[]):
                atom = dict(op='transit_at',sample_id=point,star=signal['star'],branch=seg.get('major_limit'))
                checks.extend(check_tree(atom,ctx)[1])
            # 採樣點相合可提示回查，沒有看到不能證明整段未到。
            result = True if any(x['result'] is True for x in checks) else UNKNOWN
            signals.append(dict(label=signal['label'],result=result,trace=checks))
    held = list(rule['unmodeled_qualifiers']) if state is True else []
    if unknown:
        held.append('關鍵反證資料不足')
    # B1 尚無同書全局清單。即便誤填 book_reviewed，也不能將局部條件升為人事判詞。
    return dict(rule_id=rule['rule_id'],pool=pool,state=UNKNOWN if state is None else state,
                counter_unknown=unknown,trace=trace,counters=counters,受限分句=restrictions,
                claim_strength='local_trait' if state is True else None,
                withheld_clauses=held,review_signals=signals,
                scope_notes=rule.get('scope_notes',{}) if state is True else {},
                unmodeled_qualifiers=rule['unmodeled_qualifiers'],counter_review=rule['counter_review'],
                notice=[WARNING,'未涵蓋同書全局破格／制化檢查'] if state is True else [])


def assess(chart, facts, segment=None, verified=None, *, scope=None):
    ctx=context(chart,facts,segment)
    pools={k:[] for k in ('specific_matches','method_references','withheld','excluded')}
    if ctx['physical']:
        pools['本命補算']=ctx['physical']
    if ctx['season'] or ctx['nayin']:
        pools['本命查表']=dict(令星=ctx['season'],納音星=ctx['nayin'],
                              令星來源='6ada427bf7543e15@37',納音來源='7abf164309a50eed@11')
    def compact(s):
        return ''.join(c for c in s if c.isalnum())
    matched = set()
    for rule in catalog():
        if scope and rule['scope'] != scope:
            continue
        source=rule['source']
        if verified is not None:
            key = (source['source_card_id'], source['book'], source['pages'], source['line'])
            hits = {body for body,location in verified if location == key and compact(source['quote']) in body}
            if not hits:
                continue
            matched.update((body,key[0]) for body in hits)
        row=evaluate(rule,ctx)
        row.update(source=source,event_domain=rule['event_domain'],scope=rule['scope'],
                   source_group=source['source_card_id']+'@'+str(source['line']))
        pools[row['pool']].append(row)
    if verified is not None:
        pool_keys = {(body,key[0]) for body,key in verified}
        pools['去重直引數'] = len(pool_keys)
        pools['可對應條件的直引數'] = len(matched)
        pools['未建模直引數'] = len(pool_keys - matched)
        pools['未對應先導條件'] = [dict(卡號=cid,查核文字=body) for body,cid in sorted(pool_keys - matched)]
    pools['局部命中來源數'] = len({(r['source']['source_card_id'],r['source']['line'])
                                  for r in pools['specific_matches']})
    if verified is not None:
        review = pools['需核對引用用途'] = []
        for group in ('excluded','withheld','specific_matches','method_references'):
            for row in pools[group]:
                limits = row['scope_notes'].get('output_limit', [])
                signals = [v for v in row['review_signals'] if v['result'] is True]
                if group in ('excluded','withheld') or limits or signals or row['受限分句'] or row['withheld_clauses']:
                    review.append(dict(規則=row['rule_id'],卡號=row['source']['source_card_id'],
                                       狀態=group,受限分句=row['受限分句'],保留分句=row['withheld_clauses'],
                                       輸出限制=limits,命中線索=signals))
    return dict(**pools,限制='只核先導表與所列前提。局部成立不證人事，未收條文仍須全文回查。')


def attach_segments(chart, facts, rows):
    # 同一盤的本命條件只列一次，跨年只附時間敏感的規則。
    for year in rows:
        for segment in year.get('segments', []):
            segment['條件核對'] = assess(chart,facts,segment,scope='segment')
    return assess(chart,facts,scope='natal')
