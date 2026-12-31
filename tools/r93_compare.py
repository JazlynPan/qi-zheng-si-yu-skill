"""讀取 R92 --compare-years JSON。研究用證據分層，不改正式排序。"""
import argparse
import json
import sys
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'))
import year_comparison as yc
from year_boundaries import instant


def threshold(n):
    """獨立均勻五選一，預先指定單側 alpha=0.05，整數精確比較。"""
    total = 0
    for k in range(n, -1, -1):
        total += comb(n, k)*4**(n-k)
        if total*20 >= 5**n:
            return k+1 if k < n else None


def exact(facts, w, p, mode):
    """每個精確事件獨立成行。不以同年或同段推出同時。"""
    start, end = instant(w['起']), instant(w['迄'])
    def aligned(ref):
        return (ref['年'] == w['年份'] and mode in ref['情境'].split('+')
                and all(ref[k] == w[k] for k in ('大限','小限','太歲')))
    for x in facts.get('大限頂度', []):
        if (x['原星支'] == p['支'] == w['大限'] and x['原星'] in p['原守']
                and not x['交界'] and aligned(x) and start <= instant(x['UTC']) < end):
            yield '大限頂度', x['原星'], [x['UTC']]
    for x in facts.get('同經彙整', {}).get('時窗', []):
        if x['支'] != p['支'] or x['原星'] != x['流曜'] or x['原星'] not in p['原守']:
            continue
        lo, hi = map(instant, x['時窗UTC'])
        if start <= lo <= hi < end and any(map(aligned, x['來源'])):
            yield '原流同星同經', x['原星'], x['時窗UTC']


def experiment(q, facts, mode, layers, wanted):
    years = [n for layer in layers for n in layer['年份']]
    groups = {k:{n:set() for n in years} for k in ('A1','A2','A3','A4')}
    trace = []
    for w in q['同段證據']:
        if mode not in w['年界'].split('+'):
            continue
        n = w['年份']
        for p in w['逐點']:
            base = frozenset(p['引動'])
            groups['A1'][n].add(base-{'大限','小限'})
            groups['A2'][n].add(base)
            direction = p['同向複核']['查證方向']
            events = list(exact(facts,w,p,mode))
            for kind, star, times in events or [(None,None,[])]:
                signature = base | {kind} if kind else base
                groups['A3'][n].add(signature)
                if wanted and direction == wanted:
                    signature = signature | {'同段方向符合'}
                groups['A4'][n].add(signature)
                trace.append(dict(年=n,段=w['分段'],支=p['支'],四動=p['四動'],引動=sorted(base),
                                  精修=kind,原星=star,UTC=times,同段方向=direction,待核=p['待核']))
    ranks = {k:yc.strata(v) for k,v in groups.items()}
    if ranks['A2'] != [layer['年份'] for layer in layers]:
        raise ValueError('A2 與原始查證序不符，停止比較')
    # 平行輸出沿用 A2 首層，不重排其餘候選。A4 也保留全窗研究線供前後對照。
    first = ranks['A2'][0]
    narrowed = yc.strata({n:groups['A3'][n] for n in first})[0]
    parallel = dict(A2=first,首層精修=narrowed,
                    首層精修後方向=yc.strata({n:groups['A4'][n] for n in narrowed})[0],
                    A4全窗=ranks['A4'][0],
                    方向觸發年=sorted({r['年'] for r in trace
                                    if wanted and r['同段方向']==wanted}))
    ordered = sorted(years)
    return dict(A0=dict(均勻首選期望=1/len(years),固定中年=ordered[len(years)//2] if len(years)%2 else None),
                平行研究=parallel,層序=ranks,首層數={k:len(v[0]) for k,v in ranks.items()},
                方向相符見證=None if wanted is None else any(wanted == r['同段方向'] for r in trace),
                見證=trace)


def report(data, expected=None):
    facts = data.get('應期事實') or {}
    comp = data['候選年比較']
    out = {}
    for name,q in comp['宮位層'].items():
        wanted = (expected or {}).get(name)
        if wanted is not None and wanted not in (yc.POS,yc.NEG):
            raise ValueError('方向須事前指定')
        s = q.get('結構',{})
        # R92 judge() 在作出方向決定後才附加這三種說明。
        notes = [line for line in s.get('保留',[]) if line.startswith('星位未核（相對宮主）')
                 or line.endswith('未據此判受挫') or '本欄七強僅採' in line]
        reasons = [line for line in s.get('保留',[]) if line not in notes]
        out[name] = dict(決策前保留=reasons,事後附註=notes,
                         已核正恩=s.get('已核正恩'),守照=s.get('守照'),救應=s.get('救應'),
                         預先指定=wanted,宮位方向=s.get('方向'),保留=s.get('保留',[]),
                         不排序原因=q.get('不排序原因',q.get('狀態')),未列入段=q.get('未列入段',[]),
                         年界={m:experiment(q,facts,m,ls,wanted)
                               for m,ls in q['各年界查證順序'].items() if ls})
    return dict(各宮=out,精修資料=dict(頂度表='大限頂度' in facts,同經表='時窗' in facts.get('同經彙整',{})),
                四餘連續求根=facts.get('四餘連續求根'),限制=facts.get('限制',[])+[
        'A0 僅計可比較年。缺樣、未列入段及交界不證明無交會。未指定方向時 A4 沿用 A3。',
        '同段不代表同時。精修只增加查證條件，不推吉凶，不跨年界或宮位合票。'],
        依據=['ce290717b31e5bf6','8538e6cbcd12be3c'],單側五選一門檻={n:threshold(n) for n in (5,20,30)})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--topic', choices=sum(yc.TOPICS.values(), ()))
    parser.add_argument('--direction', choices=[yc.POS,yc.NEG])
    args = parser.parse_args()
    if bool(args.topic) != bool(args.direction):
        parser.error('題域與方向須同時提供或同時省略')
    data = json.load(sys.stdin)
    if args.topic and args.topic not in data['候選年比較']['宮位層']:
        parser.error('題域未列入輸入')
    print(json.dumps(report(data, {args.topic:args.direction}), ensure_ascii=False, indent=2))
