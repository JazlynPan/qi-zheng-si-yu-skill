"""R94.4 宮位路由與選年順序平行實驗。沿用 R93 偏序與 R94.2 逐交會制化。"""
if __package__:
    from . import annual_balance as ab, year_refinement as yr
else:
    import annual_balance as ab, year_refinement as yr

ps, yc = ab.ps, ab.yc
CARDS = dict(輕重='f99083c2f53881c5', 限度另核='caba695f0ccb70b9',
             守照='debeecaf7416f137', 宮主交會='ced544da817123ef', 飛宮='7116b707b7eec3c1')


def routes(house):
    """一支一列。空宮不刪本宮，仍須查流入，守照查證另列先後。"""
    home = house['本宮']
    sites = yc.targets(house)
    for step, label in ((6, '對照'), (4, '三合'), (8, '三合')):
        sites.setdefault(ps.t.shift(home['支'], step), []).append(label)
    order = {False: ['本宮', '對照', '三合'], True: ['對照', '三合'], None: []}
    return dict(各支=sites, 本宮空宮=home['空宮'], 守照查序=order[home['空宮']],
                宮主=house['宮主']['星'], 飛宮=house['宮主']['落支'])


def grade(masters, original, move):
    """以同經所及的原星核對四主。流星恰巧同名，不算碰到本命主星。"""
    links = [k for k, v in masters.items() if v == original]
    missing = [k for k, v in masters.items() if not v]
    strength = '強' if links else '待核' if missing else '輕'
    return dict(關會=links, 未定主=missing, 輕重=strength,
                關會兼四動=bool(links and move))


def index_hits(years, contacts):
    """同一交會可能有數個來源。用全窗段號回對逐年段號，不借另一口徑的交會。"""
    segments = {(y['年份'], i): s for y in years for i, s in enumerate(y.get('segments', []), 1)}
    indexed = dict(enumerate(segments, 1))
    events = {}
    for hit in contacts.get('同經彙整', {}).get('時窗', []):
        lo, hi = map(yr.instant, hit['時窗UTC'])
        for ref in hit['來源']:
            key = indexed.get(ref['分段序號'])
            if not key or ref.get('年') != key[0]:
                continue
            seg = segments[key]
            if (ref['情境'] != seg['scenario_id'] or
                    not yr.instant(seg['start_utc']) <= lo <= hi < yr.instant(seg['end_utc'])):
                continue
            events.setdefault(key, []).append((hit, ref))
    return segments, events


def at_point(w, p, events):
    seen = set()
    for hit, ref in events:
        if (hit['支'] != p['支'] or hit['原星'] not in p['原守']
                or hit['流曜'] not in w['有效採樣星'] or ref['情境'] != w['年界']
                or any(ref.get(k) != w[k] for k in ('大限', '小限', '太歲'))
                or ref.get('四動') != p['四動']):
            continue
        key = hit['原星'], hit['流曜'], tuple(hit['時窗UTC'])
        if key not in seen:
            seen.add(key)
            yield hit


def contact(base, masters, p, hit, flow):
    """關會決定輕重。原流分查、夫妻單孛與衝突保留仍沿用年度層。"""
    star = hit['原星']
    direct = star == base['宮主']['星']
    same = star == hit['流曜']
    tag = grade(masters, star, p['四動'])
    kind = '宮主直接交會' if direct else '同星同經' if same else '入原星度'
    check = ab.assess(base, masters['命主'], p, kind, hit)
    if flow and flow['狀態'] == '交界待核':
        check['保留'].append('流曜交界待核')
        check['局部方向'] = '待核'
    secondary = bool(p['流孛旁證'] and hit['流曜'] == '月孛')
    eligible = not secondary and not (flow and flow['狀態'] == '交界待核')
    flags = []
    if eligible:
        flags.append('同經')
        if same:
            flags.append('原流同星同經')
        if tag['輕重'] == '強':
            flags.append('關會四主之一')
    return dict(**check, **tag, 流盤制化=flow, 直接交會=direct, 旁證=secondary, 精修項=flags)


def scan_year(ctx, house, route, mode, windows, old, segments, events, contacts, cfg, cache):
    year = old['年份']
    prior = {(e['分段'], e['交會']['原星'], e['交會']['流曜'], tuple(e['交會']['時窗UTC']))
             for e in old['引動'] if e['路徑'] in ('同星同經', '入主星度')}
    # 移動限度與僅同支的候選照舊。原星同經一律重核來源，不能從舊清單繞過去。
    evidence = [e for e in old['引動'] if e['路徑'] not in ('同星同經', '入主星度')]
    points = []
    for w in windows:
        key = year, w['分段']
        seg = segments[key]
        rows = ps.checked_samples(seg)[0]
        masters = dict(命主=ps.palace_lord(ctx['life']), 身主=ps.palace_lord(ctx['body']),
                       大限主=ps.palace_lord(w['大限']), 小限主=w['小限主'])
        for branch, labels in route['各支'].items():
            p = yc.evidence(ctx, house, branch, labels, w, rows)
            tops = [dict(原星=s, UTC=t, **grade(masters, s, p['四動'])) for _, s, t in yr.exact(
                {'大限頂度': contacts.get('大限頂度', [])}, w, p, mode)]
            details = []
            for hit in at_point(w, p, events.get(key, [])):
                flow = (ab.flow_context(hit, seg, cfg, cache)
                        if contacts.get('四餘連續求根', {}).get('啟用') else None)
                e = contact(house, masters, p, hit, flow)
                e['新增'] = (w['分段'], hit['原星'], hit['流曜'], tuple(hit['時窗UTC'])) not in prior
                details.append(e)
            evidence.extend(details)
            moves = {s: grade(masters, s, p['四動']) for s in p['原守']} if p['四動'] else {}
            points.append(dict(分段=w['分段'], 支=branch, 部位=labels, 原守=p['原守'],
                               引動=p['引動'], 四動=p['四動'], 四動所及=moves,
                               大限頂度=tops, 同經=details))
    return dict(年份=year, 原年度=old['年度方向'], 年度方向=ab.annual(evidence, old['缺項']),
                缺項=old['缺項'], 逐點=points)


def signatures(row):
    """一個見證只取一支、一段、一次精修。不同時點的頂度與同經不能合票。"""
    result = set()
    for point in row['逐點']:
        base = frozenset(point['引動'])
        result.add(base)
        if point['大限頂度']:
            result.add(base | {'大限頂度'})
        for hit in point['同經']:
            result.add(base.union(hit['精修項']))
    return result


def compare(q, contacts, mode, layers, years):
    """兩條早篩線用完全相同的舊 A2 首層，分離改路由與改候選集的效果。"""
    first = layers[0]['年份']
    gaps = yr.gaps(q, contacts, mode)
    all_years = {n for layer in layers for n in layer['年份']}
    if len(all_years) != len(years) or {r['年份'] for r in years if r['逐點']} != all_years:
        gaps.append('年界未涵蓋全窗')
    if gaps:
        return dict(A2=first, 待核=gaps, 分層=None)
    trace = list(yr.witnesses(q, contacts, mode))
    groups = {r['年份']: signatures(r) for r in years}
    return dict(A2=first, 待核=[], 分層=dict(
        原路早篩=yr.refine(first, trace), 原路全窗=yr.refine(all_years, trace),
        新路早篩=yc.strata({n: groups[n] for n in first}), 新路全窗=yc.strata(groups)))


def build(chart, facts, years, comparison, contacts, annual):
    ctx = ps.rc.context(chart, facts)
    segments, events = index_hits(years, contacts)
    topics, cache = {}, {}
    for name, q in comparison['宮位層'].items():
        topic = annual['各宮'][name]
        house = topic['本命']
        if not house:
            topics[name] = dict(不排序原因=['命宮待核'], 各年界={})
            continue
        route = routes(house)
        results = {}
        for mode, layers in q['各年界查證順序'].items():
            if not layers:
                continue
            output = []
            for old in topic['年度'][mode]:
                windows = [w for w in q['同段證據']
                           if w['年份'] == old['年份'] and mode in w['年界'].split('+')]
                row = scan_year(ctx, dict(house, 宮名=name), route, mode, windows, old, segments,
                                events, contacts, chart['config'], cache)
                output.append(row)
            study = compare(q, contacts, mode, layers, output)
            for row in output:
                row['原先早篩外'] = row['年份'] not in study['A2']
            results[mode] = dict(**study, 逐年=output)
        topics[name] = dict(路由=route, 各年界=results, 不排序原因=q.get('不排序原因', []))
    return dict(版本='R94.4', 各宮=topics, 依據={**ab.CARDS, **CARDS},
                限制=['題域守照類推行限查序，飛宮另查。命身及大小限取宮主，強輕不決吉凶。',
                     '流盤分查。方向為局部恩難分句，不介入排序。天體只用原採樣範圍。',
                     '早篩僅列 A2 首層內細分。全窗逐年取證後才比較。各口徑分查，不跨段拼合。'])
