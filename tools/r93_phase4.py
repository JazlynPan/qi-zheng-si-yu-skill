"""以固定的合成盤比較第三階段、首層內精修與兩種事前指定方向。"""
import csv
import json
from collections import Counter
from pathlib import Path

if __package__:
    from . import r93_matrix as m
else:
    import r93_matrix as m

BASE = Path(__file__).resolve().parents[1]/'docs/檢查/R93_第三階段逐組.tsv'
STAGES = ('A2','首層精修','全窗正','全窗負','層內正','層內負')


def compare(packet):
    reports = [m.diag.report(packet,dict.fromkeys(m.DOMAINS,d))['各宮']
               for d in (m.diag.yc.POS,m.diag.yc.NEG)]
    for name in m.DOMAINS:
        q=packet['候選年比較']['宮位層'][name]
        gaps=m.coverage(packet,q)
        if gaps:
            raise ValueError((packet['編號'],name,gaps))
        pos,neg=(r[name]['年界']['lichun']['平行研究'] for r in reports)
        s=q['結構']
        if pos['首層精修']!=neg['首層精修']:
            raise ValueError('方向回寫了精修層')
        yield dict(盤=packet['編號'],域=name,方向=s['方向'],核援星='、'.join(s['已核正恩']) or '無',
                   正恩逐星=s['正恩逐星'],保留=s['保留'],A2=pos['A2'],首層精修=pos['首層精修'],
                   全窗正=pos['A4全窗'],全窗負=neg['A4全窗'],
                   層內正=pos['首層精修後方向'],層內負=neg['首層精修後方向'],
                   正觸發年=pos['方向觸發年'],負觸發年=neg['方向觸發年'])


def paired(packets):
    with BASE.open(encoding='utf-8') as f:
        ref={(r['盤'],r['域']):r for r in csv.DictReader(f,delimiter='\t')}
    rows=[]
    for packet in packets:
        for r in compare(packet):
            old=ref.pop((r['盤'],r['域']))
            for key,label in [('A2','A2'),('首層精修','同層精修')]:
                if r[key]!=list(map(int,old[label].split('、'))):
                    raise ValueError((r['盤'],r['域'],key,'與第三階段不符'))
            r.update(前方向=old['新方向'],前核援星=old['新核援星'])
            rows.append(r)
    if ref or len(rows)!=256:
        raise ValueError('合成盤配對不全')
    return rows


def summary(rows):
    helpers=[h for r in rows for h in r['正恩逐星']]
    stages={}
    for key in STAGES:
        front=[r[key] for r in rows]
        stats=dict(大小總和=sum(map(len,front)),唯一=sum(len(f)==1 for f in front),
                   變更自A2=sum(r[key]!=r['A2'] for r in rows))
        if key[-1] in ('正','負'):
            years=key[-1]+'觸發年'
            if key.startswith('層內'):
                stats['方向觸發組數']=sum(bool(set(r[years]).intersection(r['首層精修'])) for r in rows)
            else:
                stats['方向觸發組數']=sum(bool(r[years]) for r in rows)
        stages[key]=stats
    return dict(組數=len(rows),有候選=sum(bool(r['正恩逐星']) for r in rows),
                前已核=sum(r['前核援星']!='無' for r in rows),
                已核=sum(r['核援星']!='無' for r in rows),方向=Counter(r['方向'] for r in rows),
                救應分句=Counter(h['救應分句']['狀態'] for h in helpers),
                自動判傷=Counter(h['自動判傷']['狀態'] for h in helpers),
                限制=Counter(x for h in helpers for x in h['限制']),
                附註=Counter(x for h in helpers for x in h['減勢與附註']),比較=stages)


def table(rows,stream):
    fields=['盤','域','前核援星','核援星','前方向','方向',*STAGES,'正觸發年','負觸發年']
    writer=csv.writer(stream,delimiter='\t',lineterminator='\n')
    writer.writerow(fields+['援星與判傷'])
    for r in rows:
        notes=[h['星']+'／'+h['自動判傷']['狀態']+'／'+('、'.join(h['減勢與附註']) or '無附註')
               for h in r['正恩逐星']]
        writer.writerow([('、'.join(map(str,r[k])) or '無') if isinstance(r[k],list)
                         else r[k] for k in fields]+['；'.join(notes) or '無'])


if __name__=='__main__':
    import argparse
    import sys
    from concurrent.futures import ProcessPoolExecutor
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tsv',action='store_true')
    args=parser.parse_args()
    with ProcessPoolExecutor(2) as pool:
        rows=paired(pool.map(m.generate,m.inputs()))
    if args.tsv:
        table(rows,sys.stdout)
    else:
        print(json.dumps(dict(彙總=summary(rows),逐組=rows),ensure_ascii=False,indent=2))
