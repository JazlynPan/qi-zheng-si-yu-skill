"""R93 平行研究。只在既有首層內比較精確事件，不改宮位層或制化方向。"""
if __package__:
    from . import year_comparison as yc
    from .year_boundaries import instant
else:
    import year_comparison as yc
    from year_boundaries import instant


def exact(facts, w, p, mode):
    """同年界、同段、同支核對每一事件。兩種交會不合成同時發生。"""
    start, end = instant(w['起']), instant(w['迄'])

    def aligned(ref):
        return (ref.get('年') == w['年份'] and mode in ref.get('情境', '').split('+')
                and all(k in ref and ref[k] == w[k] for k in ('大限','小限','太歲'))
                and ('四動' not in ref or ref['四動'] == p['四動']))

    for x in facts.get('大限頂度', []):
        if (x['原星支'] == p['支'] == w['大限'] and x['原星'] in p['原守']
                and x.get('交界') is False and aligned(x) and start <= instant(x['UTC']) < end):
            yield '大限頂度', x['原星'], [x['UTC']]
    for x in facts.get('同經彙整', {}).get('時窗', []):
        if x['支'] != p['支'] or x['原星'] != x['流曜'] or x['原星'] not in p['原守']:
            continue
        lo, hi = map(instant, x['時窗UTC'])
        if start <= lo <= hi < end and any(map(aligned, x['來源'])):
            yield '原流同星同經', x['原星'], x['時窗UTC']


def witnesses(q, facts, mode):
    for w in q['同段證據']:
        if mode not in w['年界'].split('+'):
            continue
        for p in w['逐點']:
            events = list(exact(facts, w, p, mode))
            for kind, star, times in events or [(None, None, [])]:
                yield dict(年=w['年份'], 段=w['分段'], 支=p['支'], 四動=p['四動'],
                           引動=sorted(p['引動']), 精修=kind, 原星=star, UTC=times,
                           同段方向=p['同向複核']['查證方向'], 待核=p['待核'])


def refine(first, trace, moves=None):
    """保留每個原見證。無符合的精修時不移除該年或該段。"""
    groups = {n:set() for n in first}
    for row in trace:
        if row['年'] not in groups:
            continue
        signature = frozenset(row['引動'])
        if row['精修'] and (moves is None or ('太歲' in signature and row['四動'] in moves)):
            signature |= {row['精修']}
        groups[row['年']].add(signature)
    if not all(groups.values()):
        raise ValueError('首層年份缺少原見證')
    return yc.strata(groups)


def gaps(q, facts, mode):
    """資料不齊時只回報原序。缺樣不能為另一年破平手。"""
    missing = set()
    if q.get('未列入段'):
        missing.add('有未列入段')
    if '大限頂度' not in facts or '時窗' not in facts.get('同經彙整', {}):
        missing.add('缺頂度或同經表')
    if facts.get('口徑待核') or not facts.get('四餘連續求根', {}).get('啟用'):
        missing.add('口徑或四餘求根未核')
    if not set(yc.ps.STARS).issubset(facts.get('可核本命黃經', {})):
        missing.add('本命黃經未齊')
    for w in q['同段證據']:
        if mode not in w['年界'].split('+'):
            continue
        if w['缺項'] or not all(w[k] for k in ('大限','小限','小限主落支','太歲')):
            missing.add('交接缺項')
        if (w['採樣核對'] != '已核' or w['剔除星']
                or not (set(yc.ps.TRANSIT_STARS)-{'火星'}).issubset(w['有效採樣星'])):
            missing.add('採樣缺項')
    return sorted(missing)


def study(q, facts, mode, layers):
    first = layers[0]['年份']
    missing = gaps(q, facts, mode)
    if missing:
        return dict(A2=first, 待核=missing, 細分=None, 交會見證=[])
    trace = list(witnesses(q, facts, mode))
    return dict(A2=first, 待核=[], 細分={
        '精確交會':refine(first, trace),
        '兼太歲四動':refine(first, trace, {'填','沖','吊','迎'}),
        '兼太歲填實':refine(first, trace, {'填'}),
    }, 交會見證=[r for r in trace if r['年'] in first and r['精修']])


def build(comparison, facts):
    return dict(各宮={name:{mode:study(q, facts or {}, mode, layers)
                          for mode,layers in q['各年界查證順序'].items() if layers}
                    for name,q in comparison['宮位層'].items()},
                依據=['太歲另查','四動','原流相應','大小限'],
                限制=['各方案獨立從 A2 首層出發，不重排後層，不改宮位方向。',
                     '太歲填實限同支，四動另含沖吊迎。僅作平行核對，未見太歲仍可有交會。',
                     '同段不等於同時。缺項時不細分，原序及不排序原因見宮位層。'])
