"""只用固定 R93 合成盤。對齊 R94.2 每年原序後分列短窗，不讀外部答案。"""
import csv
import sys
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

if __package__:
    from . import r94_matrix as m
else:
    import r94_matrix as m
import short_windows as sw

ROOT=Path(__file__).resolve().parents[1]/'docs/檢查'
MASKS=('重訪或留','非伏','共振','星性','去伏共振','去伏重訪','嚴交集','星性嚴交集')


def trial(spec):
    c,f,y,q,h=m.generate(spec)
    a=m.ab.build(c,f,y,q,h)
    study=sw.build(c,f,q,h,a)
    timing=study['季土']
    out=[]
    for name in m.m.DOMAINS:
        t=study['各宮'][name]
        old=q['宮位層'][name]['結構']
        for r in t['年界']['lichun']:
            before=next(s for s in a['各宮'][name]['年度']['lichun'] if s['年份']==r['年份'])
            b=r['待核拆帳']
            hits=r['水金']
            v=r['方向對照']
            if v['原口徑']['季令單獨']!=before['年度方向']:
                raise ValueError('基準重算不符')
            line=dict(盤=spec[0],域=name,年=r['年份'],基準=before['年度方向'],
                      主因=b.get('分桶',''),保留='；'.join(b.get('保留',[])),
                      僅同支=int(b.get('僅同支',False)),水金缺樣角色='、'.join(b.get('未採樣直接恩難',[])),
                      季月待核=int(old['時令']=='季月另核'),季土=timing['season_ruler_consensus'],
                      節月=timing['節月'],原時令=old['時令'],
                      水=sum(e['星']=='水星' for e in hits),金=sum(e['星']=='金星' for e in hits),
                      伏=sum(e['伏'] for e in hits),君前=sum(e['日側']=='君前' for e in hits),
                      重訪次序='、'.join(str(e['序次']) for e in hits if e['逆行重訪']),
                      時窗不全=sum(None in e['星性窗'] for e in hits),
                      僅短窗=v['原口徑']['合併短窗'])
            for label,base in t['季令對照'].items():
                line[label]=timing[label]
                line[label+'主星']=base['宮主']['時令對照']
                line[label+'司令援星']='、'.join(x['星'] for x in base['正恩逐星'] if x['司令'])
                line[label+'單獨']=v[label]['季令單獨']
                line[label+'合併']=v[label]['合併短窗']
            for k in MASKS:
                line[k]=sum(e['條件'][k] for e in hits)
            for k,sign in v['原口徑']['消融'].items():
                line[k+'方向']=sign
            layer=q['首層精修研究']['各宮'][name]['lichun']
            line.update(A2=int(r['年份'] in layer['A2']),精修=int(r['年份'] in layer['細分']['精確交會'][0]))
            for star in sw.FAST:
                line[star+'嚴交集']=sum(e['條件']['嚴交集'] and e['星']==star for e in hits)
            out.append(line)
    return out


def summary(rows):
    groups=defaultdict(list)
    for r in rows:
        groups[r['盤'],r['域']].append(r)
    if len(groups)!=256 or any(len(g)!=5 for g in groups.values()):
        raise ValueError('非完整矩陣')
    print('待核',Counter(r['主因'] for r in rows))
    print('原因',Counter(v for r in rows for v in r['保留'].split('；') if v))
    print('缺樣',sum(bool(r['水金缺樣角色']) for r in rows),'僅同支',sum(int(r['僅同支']) for r in rows))
    print('季月',Counter(g[0]['季土'] for g in groups.values() if int(g[0]['季月待核'])))
    print('季月待核年',sum(int(r['季月待核']) for r in rows if r['主因']))
    print('時令差',sum(g[0]['十八日說主星']!=g[0]['整月說主星'] for g in groups.values()),
          '援星差',sum(g[0]['十八日說司令援星']!=g[0]['整月說司令援星'] for g in groups.values()))
    for key in ('基準','十八日說單獨','整月說單獨','僅短窗','十八日說合併','整月說合併'):
        print(key,Counter(r[key] for r in rows),sum(r[key]!=r['基準'] for r in rows))
    for key in MASKS:
        if key+'方向' in rows[0]:
            print(key,Counter((r['基準'],r[key+'方向']) for r in rows if r['基準']!=r[key+'方向']))
    for key in ('水','金','伏','君前','時窗不全',*MASKS,'水星嚴交集','金星嚴交集'):
        count=Counter(sum(int(r[key])>0 for r in g) for g in groups.values())
        # 僅為首層內壓力測試，不改正式順序。無觸發時保持並列。
        ties=Counter()
        for g in groups.values():
            front=[r for r in g if int(r['精修'])]
            sub=[r for r in front if int(r[key])]
            ties[len(sub or front)]+=1
        print(key,sum(int(r[key]) for r in rows),sum(int(r[key])>0 for r in rows),count[5],
              256-count[0]-count[5],ties[1],dict(ties))


def main():
    if sys.argv[1:]==['--summary']:
        with (ROOT/'R94_3逐年.tsv').open() as f:
            summary(list(csv.DictReader(f,delimiter='\t')))
        return
    with (ROOT/'R94_逐年.tsv').open() as f:
        ref={(r['盤'],r['域'],int(r['年'])):r for r in csv.DictReader(f,delimiter='\t')}
    writer=None
    with ProcessPoolExecutor(2) as pool:
        for result in pool.map(trial,m.m.inputs()):
            for row in result:
                old=ref.pop((row['盤'],row['域'],row['年']))
                if row['基準']!=old['加入限度']:
                    raise ValueError('R94.2 不符')
                if any(str(row[k])!=old[k] for k in ('A2','精修')):
                    raise ValueError('首層成員變動')
                if writer is None:
                    writer=csv.DictWriter(sys.stdout,fieldnames=list(row),delimiter='\t',lineterminator='\n')
                    writer.writeheader()
                writer.writerow(row)
    if ref:
        raise ValueError('缺少基準年列')


if __name__=='__main__':
    main()
