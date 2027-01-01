"""R95 單一合併候選。只在研究端排序，逐筆核對待核交會的影響。"""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean

if __package__:
    from . import r95_ablate as ab
else:
    import r95_ablate as ab

JOINT = '合併候選'
BASE = 'A2取消主副替代'
REF = '新路早篩'
MASK = '去待核同經'
CONTROL = ('均勻隨機', '固定第三年')
METHODS = ('A2', REF, BASE, MASK, JOINT)


def classify(hit, lord):
    """只分類宮位同經。這條路的流年分句看題宮主，不需要限度主。各原因可重疊。"""
    flags = []
    if {hit['原守分句'], hit['流年分句']} == {'吉', '兇'}:
        flags.append('原流相抵')
    if hit['局部方向'] != '待核':
        return flags
    issues = hit['保留']
    if '命宮、題宮或限度喜忌相反' in issues:
        flags.append('跨主喜忌衝突')
    if '原守恩難並見' in issues:
        flags.append('原守並見')
    if '原星無力，不據此升格' in issues:
        flags.append('原星受制')
    if '非直接恩難或度主未核' in issues:
        star = hit['交會'].get('流曜')
        role = hit['角色'].get('題宮主')
        if not lord or not star:
            flags.append('工程缺欄')
        elif role in ('次恩', '用', '仇'):
            flags.append('非直接恩難')
        elif lord == star and role is None:
            flags.append('本主無自身角色')
        elif (role is None and lord in ab.matrix.ab.ps.roles()
              and star in ab.matrix.ab.ps.STARS and ab.matrix.ab.role(lord, star) is None):
            flags.append('原表未列關係')
        else:
            flags.append('角色映射待查')
    return flags or ['未歸類']


def candidate(orders, rows):
    """從獨立大小限的 A2 重取範圍，精修亦不得藉主副替代重新排除小限。"""
    base = orders[BASE]
    groups = {n: ab.masked(rows[n], MASK) for n in base[0]}
    if not all(groups.values()):
        raise ValueError('缺少首層見證')
    first = ab.independent_limits(groups)
    return ab.lock.partition(first + base[1:], sorted(rows))


def toggle(orders, rows, year, point, event, restore):
    """舊 A2 首層內，只撤去或放回單一同經。按序號區分內容相同的多次交會。"""
    base = orders['A2']
    mode = MASK if restore else '保留'
    groups = {n: ab.masked(rows[n], mode) for n in base[0]}
    if restore:
        p = rows[year]['逐點'][point]
        groups[year].add(frozenset(p['引動']).union(p['同經'][event]['精修項']))
    else:
        points = list(rows[year]['逐點'])
        hits = list(points[point]['同經'])
        hits.pop(event)
        points[point] = dict(points[point], 同經=hits)
        groups[year] = ab.masked({'逐點':points}, mode)
    return ab.strata(groups) + base[1:]


def inspect_case(orders, years, house):
    rows = {y['年份']: y for y in years}
    joint = candidate(orders, rows)
    first = orders[BASE][0]
    old = orders['A2'][0]
    lord = house['宮主']['星']
    audit = []
    for n in sorted(set(first) | set(old)):
        for i, point in enumerate(rows[n]['逐點']):
            for j, hit in enumerate(point['同經']):
                if '同經' not in hit['精修項']:
                    continue  # 原本就不參與的夫妻單孛、交界待核不可算成撤證。
                direction = hit['局部方向']
                tags = classify(hit, lord)
                if direction != '待核' and '原流相抵' not in tags:
                    continue
                entry = dict(窗位=sorted(rows).index(n), 分段=point['分段'], 部位=point['部位'],
                             同經序號=j+1, 舊首層=n in old, 合併前首層=n in first,
                             方向=direction, 標記=tags, 宮主=lord, 原星=hit['交會']['原星'],
                             流曜=hit['交會']['流曜'], 角色=hit['角色']['題宮主'],
                             命主角色=hit['角色']['命主'], 缺星=house['星位缺項'],
                             分段缺項=rows[n]['缺項'], 原守分句=hit['原守分句'],
                             流年分句=hit['流年分句'], 原因=hit['保留'])
                if n in old and direction == '待核':
                    for restore, label in ((False,'單撤'), (True,'單復')):
                        layers = toggle(orders, rows, n, i, j, restore)
                        entry[label] = [[sorted(rows).index(t) for t in g] for g in layers]
                audit.append(entry)
    return joint, audit


def distribution(traces, field):
    """計數單位同時列題域組數及交會筆數，不把一案多次交會當獨立樣本。"""
    cases, hits = Counter(), Counter()
    for trace in traces:
        counts = Counter()
        for event in trace:
            if event[field]:
                if event['方向'] == '待核':
                    counts['待核合計'] += 1
                    counts.update(event['標記'])
                elif '原流相抵' in event['標記']:
                    counts['相持仍參與'] += 1
        cases.update(counts.keys())
        hits.update(counts)
    return {key: dict(組數=cases[key], 筆數=hits[key])
            for key in sorted(set(hits) | {'原流相抵','工程缺欄','相持仍參與'})}


def collect():
    data = {}
    def observe(code, domain, orders, years, house):
        joint, trace = inspect_case(orders, years, house)
        data[code,domain] = ({**orders, JOINT:joint}, trace)
    return data, observe


def structural(data):
    """無成事標籤。均勻單抽與固定第三年僅量首層結構，另列選中該層的機會。"""
    summary = {}
    for name in (*CONTROL, *METHODS):
        counts = []
        for orders, _ in data.values():
            years = sorted(n for layer in orders['A2'] for n in layer)
            top = {CONTROL[0]:years, CONTROL[1]:[years[2]]}.get(name)
            if top is None:
                top = orders[name][0]
            counts.append(dict(寬=len(top), 唯一=int(len(top)==1), 固定第三年在內=int(years[2] in top),
                               與A2異=int(top!=orders['A2'][0]), 與新路異=int(top!=orders[REF][0]),
                               與去待核異=int(top!=orders[MASK][0]), 均勻單抽落入=len(top)/5))
        summary[name] = dict(組數=len(counts), 首層均寬=mean(c['寬'] for c in counts),
                             **{key:sum(c[key] for c in counts) for key in ('唯一','固定第三年在內','與A2異','與新路異','與去待核異')},
                             均勻單抽落入=mean(c['均勻單抽落入'] for c in counts))
    traces = [row[1] for row in data.values()]
    return dict(結構=summary, 舊A2分布=distribution(traces, '舊首層'),
                獨立大小限分布=distribution(traces, '合併前首層'))


def synthetic():
    ab.lock.frozen()
    data, observe = collect()
    for spec in ab.matrix.m.inputs():
        ab.run_chart(spec, ab.matrix.m.DOMAINS, observe=observe)
    ab.lock.frozen()
    if len(data) != 256:
        raise ValueError('合成矩陣不全')
    return structural(data)


def assess(data, records):
    comparisons, details = [], []
    if list(data) != [(c['匿名編號'], c['題域']) for c in records]:
        raise ValueError('核分順序不符')
    for (code, _), (orders, trace) in data.items():
        item = records[len(comparisons)]
        years, target = item['候選窗'], item['真年']
        if any(ab.lock.ranks(orders[k], years) != item['完整並列名次'][k] for k in ab.FROZEN):
            raise ValueError('核分表與原始名次不符')
        scores = ab.controls(orders, years, target)
        comparisons.append(scores)
        # 逐案只記相對變化，不輸出實際年份或出生資料。
        details.append(dict(匿名編號=code, 首層窗位={k:[years.index(n) for n in orders[k][0]]
                                               for k in METHODS},
                            去待核相對新路=scores[MASK]['top1']-scores[REF]['top1'],
                            合併相對新路=scores[JOINT]['top1']-scores[REF]['top1'],
                            合併相對A2=scores[JOINT]['top1']-scores['A2']['top1'],
                            稽核=trace))
    result = structural(data)
    result['指標'] = {k:ab.average([row[k] for row in comparisons]) for k in (*CONTROL,*METHODS)}
    result['合併與各組比較'] = {
        k: dict(首層成員改變=sum(row['首層窗位'][k] != row['首層窗位'][JOINT] for row in details),
                首選升=sum(s[JOINT]['top1'] > s[k]['top1'] for s in comparisons),
                首選降=sum(s[JOINT]['top1'] < s[k]['top1'] for s in comparisons))
        for k in METHODS if k != JOINT}
    result['個案'] = details
    return result


def opened(inputs, archive, scores):
    data, observe = collect()
    ab.replay(inputs.read_bytes(), archive.read_bytes(), observe=observe)
    return assess(data, ab.checked(scores.read_bytes(), ab.SCORE_HASH)['案例'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--opened', nargs=3, type=Path, metavar=('A', 'LOCK', 'SCORES'))
    group.add_argument('--synthetic', action='store_true')
    args = parser.parse_args()
    output = synthetic() if args.synthetic else opened(*args.opened)
    print(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False))
