"""合成盤限定。逐筆檢查 R94.3 水金短窗能否補核 R95 同經，維持採樣白名單。"""
from collections import Counter
from copy import deepcopy
import json

if __package__:
    from . import r95_roles as r
else:
    import r95_roles as r
import short_windows as sw


def coverage(event, year, segment, star, visits):
    """不能跨段、跨原星、跨支或拼接不同次過經。兩端都須在同一星性窗內。"""
    left, right = map(sw.utc, event['時窗UTC'])
    flags = set()
    for h in visits:
        if (h['星'], h['年份'], h['分段'], h['支'], h['原星']) != (
                star, year, segment, event['支'], event['原星']):
            continue
        flags.add('同段同錨')
        start, end = h['星性窗']
        if not start or not end or not sw.utc(start) <= left <= right <= sw.utc(end):
            continue
        flags.add('完整覆蓋')
        if h['條件']['嚴交集']:
            flags.add('嚴交集覆蓋')
    return flags


def audit(packet, observe):
    chart, facts, years, comparison, contacts = packet
    if (not contacts['四餘連續求根']['啟用'] or contacts.get('口徑待核')
            or chart['timeline'].get('data_cutoff')
            or set(contacts['可核本命黃經']) != set(r.ps.STARS)):
        raise ValueError('不符 R94.3 輸入條件')
    life = r.ps.palace_lord(r.ps.rc.context(chart, facts)['life'])
    cache = {}
    segments = {(y['年份'], i):s for y in years for i,s in enumerate(y['segments'],1)}

    def inspect(code, domain, orders, raw, house):
        windows = [w for w in comparison['宮位層'][domain]['同段證據']
                   if 'lichun' in w['年界'].split('+')]
        master = house['宮主']['星']
        visits = sw.observed(chart, contacts, windows, life, master, cache)
        events = {(y['年份'],i):[h['交會'] for h in p['同經'] if '同經' in h['精修項']]
                  for y in raw for i,p in enumerate(y['逐點'])}

        def sample(stamp):
            return {s['name']:s['palace'] for s in
                    r.ab.sky.sample_at(stamp,chart['config'])['stars']}

        def compare(_, __, orders, rows, lord):
            base = orders['A2']
            counts = Counter()
            before = r.refine(base, {y['年份']:y for y in rows}, r.ROLE)
            after = deepcopy(rows)
            for orig,y in zip(raw,after,strict=True):
                n = y['年份']
                if n not in base[0]:
                    continue
                for i,p in enumerate(y['逐點']):
                    segment = orig['逐點'][i]['分段']
                    for hit, event in zip(p['同經'], events[n,i], strict=True):
                        if r.decision(hit)[1] != '守照未全':
                            continue
                        counts['守照未全'] += 1
                        missing = set(hit['見']['未觀測'])
                        needed = missing.intersection(sw.FAST)
                        if not needed:
                            continue
                        counts['涉及水金'] += 1
                        sets = [coverage(event,n,segment,s,visits) for s in needed]
                        for key in set.intersection(*sets):
                            counts[key] += 1
                        if not all('嚴交集覆蓋' in f for f in sets):
                            continue
                        seg = segments[n,segment]
                        scoped = dict(seg, sampled_stars=set(seg['sampled_stars']) | needed)
                        hit['見'] = r.scene(event,scoped,lord,sample)
                        if r.decision(hit)[1] != '守照未全':
                            counts['補全'] += 1
                        if r.allow(hit,r.ROLE):
                            counts['恢復資格'] += 1
            result = r.refine(base,{y['年份']:y for y in after},r.ROLE)
            counts.update(組數=1,原唯一=int(len(before[0])==1),補核唯一=int(len(result[0])==1),
                          首層改變=int(before[0]!=result[0]),全序改變=int(before!=result))
            observe(counts)
        r.prepare(packet,compare)(code,domain,orders,raw,house)
    return inspect


def main():
    # 即使沒有任何一筆通過，也明列各階段的零值。
    counts = Counter(dict.fromkeys(('組數','守照未全','涉及水金','同段同錨','完整覆蓋',
                                    '嚴交集覆蓋','補全','恢復資格','原唯一','補核唯一',
                                    '首層改變','全序改變'),0))
    r.a.lock.frozen()
    for spec in r.a.matrix.m.inputs():
        r.a.run_chart(spec,r.a.matrix.m.DOMAINS,prepare=audit,observe=counts.update)
    r.a.lock.frozen()
    if (counts['組數'],counts['守照未全'],counts['原唯一']) != (256,368,175):
        raise ValueError('R95 基準不符')
    print(json.dumps(counts,ensure_ascii=False))


if __name__ == '__main__':
    main()
