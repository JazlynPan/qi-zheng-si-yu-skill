"""R95 用仇分查。只讀已凍結見證，在現行 A2 首層測試同經的參與資格。"""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean

if __package__:
    from . import r95_joint as j
else:
    import r95_joint as j

a = j.ab
ab = a.matrix.ab
ps = ab.ps


def scene(hit, segment, lord, sample):
    """流盤兩端同支、限原採樣星。重取題宮主相對角色，不能照抄流曜本身的恩難。"""
    seen = set(segment['sampled_stars'])
    if not any(ps.usable_sample(row, '火星') for row in segment['observations']):
        seen.discard('火星')
    left, right = map(sample, hit['時窗UTC'])
    places = {s: b for s, b in left.items() if s in seen and right.get(s) == b}
    if not lord or places.get(hit['流曜']) != hit['支']:
        return {}
    visible = ps.inspect_place(hit['支'], lord, places)['見']
    gaps = {s:('未入採樣' if s not in seen else '端點未定')
            for k in ('恩', '難') if visible[k] is None
            for s in ps.roles()[lord][k] if s not in places}
    return dict(visible, 未觀測=gaps)


def prepare(packet, observe):
    """在同一盤共用流曜快照。僅複製首層與稽核需要的欄位，不修改原本各年輸出。"""
    chart, _, years, _, contacts = packet
    by_year = {y['年份']: y['segments'] for y in years}
    enabled = contacts['四餘連續求根']['啟用']
    cache = {}

    def sample(stamp):
        if stamp not in cache:
            raw = ab.sky.sample_at(stamp, chart['config'])['stars']
            cache[stamp] = {r['name']: r['palace'] for r in raw}
        return cache[stamp]

    def capture(code, domain, orders, rows, house):
        lord = house['宮主']['星']
        subset = set(orders['A2'][0]) | set(orders[j.BASE][0])
        projected = []
        for row in rows:
            n = row['年份']
            points = []
            if n in subset:
                for p in row['逐點']:
                    seg = by_year[n][p['分段']-1]
                    hits = []
                    for h in p['同經']:
                        if '同經' not in h['精修項']:
                            continue
                        event = h['交會']
                        relation = scene(event, seg, lord, sample) if enabled else {}
                        detail = {k:h[k] for k in ('角色','精修項','原守分句','流年分句','局部方向','保留')}
                        hits.append(dict(**detail, 見=relation, 交會={'流曜':event['流曜']}))
                    points.append(dict(引動=p['引動'], 大限頂度=bool(p['大限頂度']), 同經=hits))
            projected.append(dict(年份=n, 逐點=points))
        observe(code, domain, orders, projected, lord)
    return capture


NO_MIX = '單撤相持'
STRICT = '撤待核與相持'
ROLE = '條件用仇'
PREV = '舊合併再撤相持'
STUDY = ('A2', j.REF, NO_MIX, j.MASK, STRICT, ROLE, j.JOINT, PREV)
SLAVES = {'水星':'月孛', '土星':'計都', '木星':'紫氣', '火星':'羅睺'}


def decision(hit):
    """局部方向的研究代理。守照不能證實相戰，互有反證、採樣不全都不解鎖。"""
    state = hit['局部方向']
    if state != '待核':
        return state, '沿用'
    if hit['保留'] != ['非直接恩難或度主未核']:
        return state, '另有保留'
    role = hit['角色']['題宮主']
    if role not in ('用', '仇'):
        return state, '其他角色'
    seen = hit['見']
    hazard, help_ = seen.get('難'), seen.get('恩')
    if hazard is None or help_ is None:
        return state, '守照未全'
    if role == '用':
        if not hazard:
            return state, '無難不推'
        if help_:
            return state, '恩用同見待辨'
        sign, note = '吉', '用制難候選'
    else:
        if hazard == help_:
            return state, '恩難並見' if hazard else '仇單見'
        if hazard and seen.get('用') is not False:
            return state, '制難未排除'
        sign, note = '兇', '仇助難候選' if hazard else '仇破恩候選'
    opposing = '兇' if sign == '吉' else '吉'
    if hit['原守分句'] in (opposing, '相持'):
        return state, '原守異向'
    if any(ab.SIGNS.get(r) == opposing for r in hit['角色'].values()):
        return state, '跨主異向'
    return sign, note


def allow(hit, mode):
    if mode == NO_MIX:
        return hit['局部方向'] != '相持'
    if mode == STRICT:
        return hit['局部方向'] in ('吉', '兇')
    if mode == ROLE:
        return decision(hit)[0] in ('吉', '兇')
    raise ValueError(mode)


def refine(base, rows, mode, *, previous=False):
    """只篩同經，保留獨立頂度、原支見證及非首層年次。"""
    groups = {}
    for n in base[0]:
        points = [dict(p, 同經=[h for h in p['同經'] if allow(h, mode)]) for p in rows[n]['逐點']]
        groups[n] = a.masked({'逐點': points}, '保留')
    if not all(groups.values()):
        raise ValueError('首層缺見證')
    layers = a.independent_limits(groups) if previous else a.strata(groups)
    return a.lock.partition(layers + base[1:], sorted(rows))


def audit(hit, lord):
    role = hit['角色']['題宮主']
    star = hit['交會']['流曜']
    if role is None:
        if star == lord:
            role = '本主'
        elif SLAVES.get(lord) == star:
            role = lord + star
        else:
            role = '關係未列'
    new, reason = decision(hit)
    seen = hit['見']
    mark = {True:'有', False:'無', None:'未定'}
    return dict(原判=hit['局部方向'], 研究判=new, 分類=role, 依據=reason,
                未觀測=seen.get('未觀測',{}), 難=mark[seen.get('難')], 恩=mark[seen.get('恩')], 用=mark[seen.get('用')])


def analyse(orders, years, lord):
    rows = {y['年份']:y for y in years}
    base = orders['A2']
    result = dict(orders)
    result[j.JOINT] = j.candidate(orders, rows)
    result[PREV] = refine(orders[j.BASE], rows, STRICT, previous=True)
    for name in (NO_MIX, STRICT, ROLE):
        result[name] = refine(base, rows, name)
    trace = {}
    for source in ('A2', j.BASE):
        trace[source] = [audit(h, lord) for n in orders[source][0]
                         for p in rows[n]['逐點'] for h in p['同經']]
    return result, trace


def distribution(traces):
    hits = [hit for group in traces for hit in group]
    pending = [hit for hit in hits if hit['原判'] == '待核']
    indirect = [hit for hit in pending if hit['分類'] in ('用', '仇', '次恩')]
    cells = Counter((h['分類'],h['難'],h['恩']) for h in indirect)
    gaps = Counter('、'.join(sorted(f'{s}{cause}' for s,cause in h['未觀測'].items())) or '時窗未定'
                   for h in indirect if h['依據']=='守照未全')
    return dict(未觀測組合=gaps, 總筆數=len(hits), 原判=Counter(h['原判'] for h in hits),
                研究判=Counter(h['研究判'] for h in hits),
                仍待核組數=sum(any(h['研究判']=='待核' for h in group) for group in traces),
                原待核組數=sum(any(h['原判']=='待核' for h in group) for group in traces),
                相持組數=sum(any(h['原判']=='相持' for h in group) for group in traces),
                待核角色=Counter(h['分類'] for h in pending),
                非直接恩難=len(indirect),
                三態拆表=[dict(角色=r,難=d,恩=e,筆數=k) for (r,d,e),k in sorted(cells.items())],
                非直接處置=Counter(h['依據'] for h in indirect))


def summary(data, records=None):
    order_list = [o for o,_ in data.values()]
    profiles = {}
    for name in (*j.CONTROL, *STUDY):
        widths = []
        for o in order_list:
            widths.append({j.CONTROL[0]:5,j.CONTROL[1]:1}[name] if name in j.CONTROL else len(o[name][0]))
        profiles[name] = dict(唯一=widths.count(1), 均寬=mean(widths))
    diffs = {}
    for ref, case in ((j.REF,NO_MIX),(j.MASK,STRICT),(STRICT,ROLE),(j.JOINT,PREV),(j.REF,ROLE)):
        diffs[ref+'→'+case] = dict(
            首層變動=sum(set(o[ref][0]) != set(o[case][0]) for o in order_list),
            全序變動=sum(o[ref] != o[case] for o in order_list),
            變寬=sum(len(o[ref][0]) < len(o[case][0]) for o in order_list),
            變窄=sum(len(o[ref][0]) > len(o[case][0]) for o in order_list))
    output = dict(組數=len(data), 結構=profiles, 變動=diffs,
                  拆表={k:distribution([t[k] for _,t in data.values()]) for k in ('A2',j.BASE)})
    admitted = [sum(h['原判']=='待核' and h['研究判'] in ('吉','兇') for h in trace['A2'])
                for _,trace in data.values()]
    output['現行首層解鎖'] = dict(筆數=sum(admitted), 組數=sum(n>0 for n in admitted),
                                首層並列時筆數=sum(n for o,n in zip(order_list, admitted)
                                                 if len(o['A2'][0])>1))
    if records is not None:
        if list(data) != [(c['匿名編號'],c['題域']) for c in records]:
            raise ValueError('樣本順序不符')
        scores = []
        for o, c in zip(order_list,records):
            years = c['候選窗']
            if any(a.lock.ranks(o[k],years) != c['完整並列名次'][k] for k in a.FROZEN):
                raise ValueError('核分對照不符')
            scores.append(a.controls(o,years,c['真年']))
        output['樣本內'] = {k:a.average([s[k] for s in scores]) for k in profiles}
    return output


def run(opened=None):
    data = {}

    def observe(code, domain, orders, years, lord):
        data[code,domain] = analyse(orders, years, lord)

    if opened:
        inputs, archive, scores = opened
        a.replay(inputs.read_bytes(), archive.read_bytes(), observe=observe, prepare=prepare)
        if len(data) != 20:
            raise ValueError('開發集不全')
        return summary(data, a.checked(scores.read_bytes(),a.SCORE_HASH)['案例'])
    a.lock.frozen()
    for spec in a.matrix.m.inputs():
        a.run_chart(spec, a.matrix.m.DOMAINS, observe=observe, prepare=prepare)
    a.lock.frozen()
    if len(data) != 256:
        raise ValueError('合成矩陣不全')
    return summary(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--synthetic', action='store_true')
    group.add_argument('--opened', type=Path, nargs=3, metavar=('A','LOCK','SCORES'))
    print(json.dumps(run(parser.parse_args().opened), ensure_ascii=False, indent=2, allow_nan=False))
