"""固定 R93 合成矩陣的逐星對照與精修反事實試算。不改正式查證序。"""
import csv
import json
from collections import Counter
from pathlib import Path

if __package__:
    from . import r93_matrix as matrix
else:
    import r93_matrix as matrix

yc = matrix.diag.yc
BASE = Path(__file__).resolve().parents[1]/'docs/檢查/R93_第二階段逐組.tsv'


def lone(r):
    return r['精修']=='原流同星同經' and set(r['引動'])=={'原流同支'}


def signatures(trace, keep):
    by_year = {}
    for r in trace:
        items = set(r['引動'])
        if r['精修'] and keep(r):
            items.add(r['精修'])
        by_year.setdefault(r['年'],set()).add(frozenset(items))
    return by_year


def changes(trace):
    base = signatures(trace,lambda r:False)
    full = signatures(trace,lambda r:True)
    a2 = yc.strata(base)[0]
    a3 = yc.strata(full)[0]
    reduced = signatures(trace,lambda r:not lone(r))
    without = yc.strata(reduced)[0]
    anchored = signatures(trace,lambda r:bool({'太歲','大限'}.intersection(r['引動'])))
    added = []
    for n in sorted(set(a3)-set(a2)):
        # 必須在精修前確實被該首層年嚴格涵蓋，精修後雙向皆不涵蓋。
        rivals = [m for m in a2 if m in a3 and yc.dominates(base[m],base[n])
                  and not yc.dominates(base[n],base[m])
                  and not yc.dominates(full[m],full[n]) and not yc.dominates(full[n],full[m])]
        def meet(parts):
            return [m for m in rivals if any(parts <= sig for sig in base[m])]
        added.append(dict(年=n,有孤立同經=any(lone(r) and r['年']==n for r in trace),
                          移除該年孤立同經即退回=n not in yc.strata(full | {n:reduced[n]})[0],
                          全年無限歲=not any(s & {'大限','小限','太歲'} for s in base[n]),
                          舊首層大限兼太歲=meet({'大限','太歲'}),
                          舊首層見大限或太歲=sorted(set(meet({'大限'})+meet({'太歲'})))))
    return dict(A2=a2,A3=a3,去孤立=without,限歲擇一=yc.strata(anchored)[0],
                限歲同見=yc.strata(signatures(trace,lambda r:{'太歲','大限'}<=set(r['引動'])))[0],
                同層精修=yc.strata({n:full[n] for n in a2})[0],新增=added)


def analyze(packets):
    with BASE.open(encoding='utf-8') as f:
        baseline = {(r['編號'],r['題域']):r for r in csv.DictReader(f,delimiter='\t')}
    records = []
    for packet in packets:
        reports = matrix.diag.report(packet)['各宮']
        for row in matrix.diagnose(packet):
            key = row['編號'],row['題域']
            old = baseline.pop(key)
            if row['缺口']:
                raise ValueError(f'{key} 資料不全，停止配對')
            track = reports[key[1]]['年界']['lichun']
            calc = changes(track['見證'])
            for stage in ('A0','A0中年','A1','A2','A3'):
                expected = list(map(int,old[stage].split('、')))
                if expected != row['首層'][stage] or calc.get(stage,expected)!=expected:
                    raise ValueError(f'{key} {stage} 與基準不同')
            if old['分類']!=row['分類']:
                raise ValueError(f'{key} 精修分類改變')
            records.append(dict(編號=key[0],題域=key[1],方向=row['方向'],原方向=old['方向'],
                                原正恩=old['已核正恩'],已核正恩=row['已核正恩'],
                                有候選=bool(row['正恩逐星']),正恩逐星=row['正恩逐星'],
                                保留=row['保留'],分類=row['分類'],
                                正向=row['首層']['A4+'],負向=row['首層']['A4-'],**calc))
    if baseline or len(records)!=256:
        raise ValueError('未取得完整配對')
    return records


def summarize(rows):
    expanded = [r for r in rows if r['分類']=='擴大']
    def count(predicate):
        return sum(any(predicate(item) for item in r['新增']) for r in expanded)
    def effect(k):
        return dict(縮小=sum(len(r[k])<len(r['A2']) for r in rows),
                    擴大=sum(len(r[k])>len(r['A2']) for r in rows),
                    唯一=sum(len(r[k])==1 for r in rows),
                    變更=sum(r[k]!=r['A2'] for r in rows))
    return dict(組數=len(rows),有候選=sum(r['有候選'] for r in rows),
                原已核=sum(bool(r['原正恩']) for r in rows),
                已核=sum(bool(r['已核正恩']) for r in rows),
                原方向=Counter(r['原方向'] for r in rows),方向=Counter(r['方向'] for r in rows),
                A4正向變更=sum(r['正向']!=r['A3'] for r in rows),
                A4負向變更=sum(r['負向']!=r['A3'] for r in rows),
                試算={k:effect(k) for k in ('A2','A3','去孤立','限歲擇一','限歲同見','同層精修')},
                擴大含孤立=count(lambda x:x['有孤立同經']),
                撤去即退=count(lambda x:x['移除該年孤立同經即退回']),
                對限歲同引=count(lambda x:x['移除該年孤立同經即退回'] and x['舊首層大限兼太歲']),
                對限歲擇一=count(lambda x:x['移除該年孤立同經即退回'] and x['舊首層見大限或太歲']),
                全年僅同支對限歲同引=count(lambda x:x['全年無限歲'] and x['移除該年孤立同經即退回']
                                        and x['舊首層大限兼太歲']))


if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(2) as pool:
        rows = analyze(pool.map(matrix.generate,matrix.inputs()))
    print(json.dumps(dict(彙總=summarize(rows),逐組=rows),ensure_ascii=False,indent=2))
