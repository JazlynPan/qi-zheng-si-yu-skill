"""R95 已開封開發集。重建凍結見證，先完成全部反事實排序，再接匿名核分。"""
import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
from statistics import correlation, mean

if __package__:
    from . import r945_lock as lock, r94_matrix as matrix
else:
    import r945_lock as lock, r94_matrix as matrix
import palace_routes as route

A_HASH = 'f48c22016156b6ad58e7e3316c9a99d4765cb3fb6b91b4e853231ef6016df3eb'
LOCK_HASH = '7488b2c46eda19126951491026d65e0434780858a4db474b11f0f7c45b7dbee9'
SCORE_HASH = '8ed2413de1e1be9d48a7e22b1b9a0243b47e7f1a74f14ce768d60b84d29ee350'
FROZEN = ('A2', '原路早篩', '新路早篩', '新路全窗')
FACTORS = ('大限', '小限', '太歲', '原流同支')
GATES = ('關會兼四動', '空限恩難')
MASKS = ('去頂度', '去同經', '去同經歲動聯合', '去輕同經', '去待核同經', '去精修')
strata = matrix.ab.yc.strata


def admit(year, annual):
    """研究用複查入口。兩種證據均取單一交會，不替代原流程，不給事件定性。"""
    found = set()
    if year['缺項'] or annual['缺項']:
        return found
    for point in year['逐點']:
        for hit in point['同經']:
            if (point['四動'] and hit['關會兼四動'] and '同經' in hit['精修項']
                    and '關會四主之一' in hit['精修項']):
                found.add('關會兼四動')
    for hit in annual['引動']:
        if (hit['路徑'] == '流曜入限度' and hit['空支獨立引動候選']
                and hit['四動'] in ('填', '吊') and not hit['保留']
                and hit['局部方向'] in ('吉', '兇')):
            found.add('空限恩難')
    return found


def extend(layers, extra):
    """只補入並列首層，落選年份仍照 A2 原序。"""
    first = set(layers[0]) | set(extra)
    tail = [sorted(set(group) - first) for group in layers[1:]]
    return [sorted(first)] + [group for group in tail if group]


def masked(row, mode):
    """每次撤掉一種見證或一次聯合使用，保持不同分段與部位分離。"""
    result = set()
    for point in row['逐點']:
        base = frozenset(point['引動'])
        result.add(base)
        if mode == '去精修':
            continue
        if point['大限頂度'] and mode != '去頂度':
            result.add(base | {'大限頂度'})
        for hit in point['同經']:
            if (mode == '去同經'
                    or mode == '去輕同經' and hit['輕重'] == '輕'
                    or mode == '去待核同經' and hit['局部方向'] == '待核'):
                continue
            sig = base.union(hit['精修項'])
            # 保留獨立的歲動見證。只拿掉其與同經合用的機會。
            if mode == '去同經歲動聯合':
                sig = sig - {'太歲'}
            result.add(sig)
    return result


def independent_limits(original):
    # 使用不觸發 covers 主副替代的標籤，保留大小限的獨立見證與既有偏序。
    groups = {n: {frozenset('大限獨立' if k == '大限' else k for k in s)
                  for s in points} for n, points in original.items()}
    return strata(groups)


def experiments(q, trial, annual):
    """不接受真值。A2 只查本宮與宮主落點，精修沿用 R94.4 擴大路由。"""
    if q['未列入段'] or trial['待核'] or not trial['分層']:
        raise ValueError('未完整分層，不得以缺項充當沒有證據')
    a2 = [layer['年份'] for layer in q['各年界查證順序']['lichun']]
    years = sorted(n for group in a2 for n in group)
    original = {n: set() for n in years}
    for w in q['同段證據']:
        if 'lichun' in w['年界'].split('+'):
            original[w['年份']].update(frozenset(p['引動']) for p in w['逐點'])
    rows = {row['年份']: row for row in trial['逐年']}
    old = {row['年份']: row for row in annual}
    if (len(set(years)) != 5 or sorted(rows) != years or sorted(old) != years
            or not all(original.values()) or strata(original) != a2 or trial['A2'] != a2[0]):
        raise ValueError('A2 重建或年度對齊失敗')
    layers = trial['分層']
    out = dict(A2=a2, 原路早篩=layers['原路早篩'] + a2[1:],
               新路早篩=layers['新路早篩'] + a2[1:], 新路全窗=layers['新路全窗'])
    out['A2取消主副替代'] = independent_limits(original)
    for key in FACTORS:
        out['A2去' + key] = strata({n: {s - {key} for s in group}
                                      for n, group in original.items()})
    for key in GATES:
        extra = {n for n in years if key in admit(rows[n], old[n])}
        out['補' + key] = extend(a2, extra)
    for mode in ('保留', *MASKS):
        first = strata({n: masked(rows[n], mode) for n in a2[0]})
        if mode == '保留':
            if first != layers['新路早篩']:
                raise ValueError('精修重建不符')
        else:
            out[mode] = first + a2[1:]
    return {key: lock.partition(value, years) for key, value in out.items()}


def run_chart(spec, domains, *, observe=None, prepare=None):
    packet = matrix.generate(spec)
    annual = matrix.ab.build(*packet)
    routed = route.build(*packet, annual)
    if annual['限度缺口']:
        raise ValueError('缺移動限度')
    if prepare is not None:
        observe = prepare(packet, observe)
    result = {}
    for d in domains:
        trial = routed['各宮'][d]['各年界']['lichun']
        result[d] = experiments(packet[3]['宮位層'][d], trial, annual['各宮'][d]['年度']['lichun'])
        if observe is not None:
            observe(spec[0], d, result[d], trial['逐年'], annual['各宮'][d]['本命'])
    return result


def replay(inputs, archive, *, observe=None, prepare=None):
    version = lock.frozen()
    cases, hashes = lock.parse(inputs, A_HASH)
    sealed = checked(archive, LOCK_HASH)
    if (sealed['版本'] != version or any(sealed[k] != v for k, v in hashes.items())
            or len(sealed['案例']) != len(cases)):
        raise ValueError('版本或來源不符')
    rankings = {}
    for c, item in zip(cases, sealed['案例']):
        code, domain = c['id'], lock.DOMAINS[c['domain']]
        if (code, domain, c['years']) != (item['匿名編號'], item['題域'], item['候選窗']):
            raise ValueError('匿名對齊失敗')
        rows = run_chart((code, c['birth'], c['years'][0]), [domain], observe=observe, prepare=prepare)[domain]
        for name in FROZEN:
            expected = item['稽核'][name] if name in item['稽核'] else item[name]
            actual = rows[name] if name == 'A2' else lock.ranks(rows[name], c['years'])
            if actual != expected:
                raise ValueError('凍結版排名不符')
        rankings[code] = (domain, rows)
    if lock.frozen() != version:
        raise ValueError('重跑中引擎異動')
    return rankings


def checked(data, digest):
    if lock.sha(data) != digest:
        raise ValueError('檔案雜湊不符')
    return json.loads(data, object_pairs_hook=lock.unique)


def metrics(layers, target):
    """並列內均勻選，名次倒數先逐名次求值再取平均。"""
    top = layers[0]
    ahead = 0
    for group in layers:
        if target in group:
            ranks = range(ahead+1, ahead+len(group)+1)
            return dict(首層寬=len(top), 唯一=int(len(top) == 1), 含真=int(target in top),
                        top1=mean(int(i == 1) for i in ranks),
                        top2=mean(int(i <= 2) for i in ranks), MRR=mean(1/i for i in ranks),
                        鄰年=mean(int(abs(n-target) <= 1) for n in top),
                        MAE=mean(abs(n-target) for n in top))
        ahead += len(group)
    raise ValueError('目標未在窗內')


def average(rows):
    return {k: mean(row[k] for row in rows) for k in rows[0]}


def controls(orders, years, target):
    # 固定第三年不假設有其餘年份的預測能力，其餘四年均列第二層。
    out = {'均勻隨機': metrics([years], target),
           '固定第三年': metrics([[years[2]], years[:2]+years[3:]], target)}
    out.update({k: metrics(v, target) for k, v in orders.items()})
    for key in GATES:
        a2 = orders['A2']
        width = len(orders['補'+key][0]) - len(a2[0])
        choices = combinations(sorted(set(years)-set(a2[0])), width)
        out['等寬'+key] = average([metrics(extend(a2, group), target) for group in choices])
    return out


def sensitivity(panel, key, metric):
    """固定舊批，後批只在同題域內交換真年窗位。假設可交換，非隨機分派證明。"""
    def units(layers, pos):
        # 五選一並列 MRR 的分母可整除 3600。
        return round(3600 * metrics(layers, pos)[metric])

    distribution = Counter({0: 1})
    observed = 0
    for domain in sorted({d for d, _, _ in panel}):
        group = [(r[key], i) for d, r, i in panel if d == domain]
        observed += sum(units(layers, i) for layers, i in group)
        start = tuple(sum(i == j for _, i in group) for j in range(5))
        state = {start: distribution}
        for layers, _ in group:
            scores = [units(layers, i) for i in range(5)]
            nxt = {}
            for counts, dist in state.items():
                for i, count in enumerate(counts):
                    if not count:
                        continue
                    left = counts[:i] + (count-1,) + counts[i+1:]
                    dst = nxt.setdefault(left, Counter())
                    for value, times in dist.items():
                        dst[value+scores[i]] += times
            state = nxt
        distribution = state[(0,)*5]
    total = sum(distribution.values())
    return dict(指派數=total, 單尾=sum(v for k, v in distribution.items() if k >= observed)/total)


def month_check(panel, records):
    # 保持原分段。只檢查月份對有號年差及真年位置的秩相關。
    samples = [(r['真月'], i, orders) for (_, orders, i), r in zip(panel, records)
               if r.get('真月') is not None]
    months = [m for m, _, _ in samples]
    def rho(values):
        if len(set(months)) < 2 or len(set(values)) < 2:
            return None
        return correlation(months, values, method='ranked')
    return dict(案數=len(samples), 真年窗位=rho([i for _, i, _ in samples]),
                固定第三年=rho([2-i for _, i, _ in samples]),
                **{k: rho([mean(o[k][0])-i for _, i, o in samples]) for k in ('A2','新路早篩')})


def summarize(rankings, records):
    if len(rankings) != len(records) or list(rankings) != [r['匿名編號'] for r in records]:
        raise ValueError('核分清單未對齊')
    panel, scores, audit = [], [], []
    for record in records:
        code = record['匿名編號']
        domain, orders = rankings[code]
        years, target = record['候選窗'], record['真年']
        if (record['題域'] != domain or years.index(target) != record['真年窗位索引_0起']
                or any(lock.ranks(orders[k], years) != record['完整並列名次'][k] for k in FROZEN)):
            raise ValueError('匿名核分表與重建排名不符')
        panel.append((domain, {k: [[years.index(n) for n in g] for g in v]
                               for k, v in orders.items()}, years.index(target)))
        data = controls(orders, years, target)
        scores.append(data)
        audit.append(dict(匿名編號=code, A2含真=data['A2']['含真'],
                          首層成員改變=[k for k, v in orders.items() if v[0] != orders['A2'][0]],
                          相對A2回收或漏失={k: data[k]['含真']-data['A2']['含真'] for k in orders
                                    if data[k]['含真'] != data['A2']['含真']}))
    results = {}
    for key in scores[0]:
        base = '新路早篩' if key in MASKS else 'A2'
        change = [s[key]['含真'] - s[base]['含真'] for s in scores]
        delta = [s[key]['top1'] - s[base]['top1'] for s in scores]
        results[key] = dict(**average([s[key] for s in scores]), 對照=base,
                            回收=sum(x for x in change if x > 0), 漏失=sum(-x for x in change if x < 0),
                            首選得分升=sum(x > 0 for x in delta), 首選得分降=sum(x < 0 for x in delta))
    checks = {k: {m: sensitivity(panel[5:], k, m) for m in ('top1', 'MRR', '鄰年')}
              for k in ('A2', '新路早篩')}
    return dict(限制='R94.5 已開封樣本內診斷，非獨立驗證。鄰年含當年。',
                案數=len(records), 指標=results, 固定舊批依題域配額敏感度=checks,
                月份檢查=month_check(panel, records), 逐案變化=audit)


def synthetic():
    trials = [rows for spec in matrix.m.inputs()
              for rows in run_chart(spec, matrix.m.DOMAINS).values()]
    return {key: dict(組數=len(trials), 首層均寬=mean(len(t[key][0]) for t in trials),
                      唯一=sum(len(t[key][0]) == 1 for t in trials),
                      首層異於A2=sum(t[key][0] != t['A2'][0] for t in trials))
            for key in trials[0]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--synthetic', action='store_true')
    group.add_argument('--opened', type=Path, nargs=3, metavar=('A', 'LOCK', 'SCORES'))
    args = parser.parse_args()
    if args.synthetic:
        output = synthetic()
    else:
        inputs, archive, scores = args.opened
        rankings = replay(inputs.read_bytes(), archive.read_bytes())
        output = summarize(rankings, checked(scores.read_bytes(), SCORE_HASH)['案例'])
    print(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
