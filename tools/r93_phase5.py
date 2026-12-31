"""重新產生兩套固定合成資料，對照選年 CLI 的首層精修與方向見證。"""
import argparse
import csv
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

if __package__:
    from . import r93_matrix as m
else:
    import r93_matrix as m

yc = m.diag.yc
REF = Path(__file__).resolve().parents[1]/'docs/檢查/R93_第四階段逐組.tsv'
TRACKS = ('A1','A2','精確交會','兼太歲四動','兼太歲填實')
STEPS = ('本命候選','目標原守','該段有採樣','原流同星','限歲流同引','單側','本命同向')


def pilot():
    for n in range(1,4):
        yield f'P{n:02}', dict(local=f'2000-01-0{n}T12:00:00',timezone='UTC',event_timezone='UTC',
                              lat=0,lon=0,shen_method='reverse_you',time_basis='apparent',
                              day_start='midnight',tongxian_base=10,xiaoxian_handover='birthday'), 2020


def channels(group):
    """僅查年度方向的必要條件。非空仍可能被守照、行度或時令擋下。"""
    counts = Counter(r['宮主'] for r in group)
    roles = yc.ps.roles()
    sampled = set(yc.ps.TRANSIT_STARS)
    report = {}
    for master,table in roles.items():
        # check_helpers 不將四餘列為已核正恩，judge 的負向還要求主星衰極。
        aid = sorted(set(table['恩']) & roles.keys() & sampled)
        danger = sorted(set(table['難']) & yc.BIRTH.keys() & sampled)
        weak = any(yc.ps.season_hint(master,month)=='衰極' for month in yc.ps.SEASONS)
        report[master] = dict(組數=counts[master],正向候選=aid,負向候選=danger if weak else [],
                              可判衰極=weak)
    return report


def path(q, direction, mode):
    """同一顆星、同段同支逐步核對，每組只記最遠到達處。未進入不代表不存在。"""
    s = q['結構']
    positive = direction == yc.POS
    roles = s['已核正恩'] if positive else s['守照']['難']
    best = int(bool(roles))
    single = set()
    for w in q['同段證據']:
        if mode not in w['年界'].split('+'):
            continue
        for p in w['逐點']:
            check = p['同向複核']
            resident = set(roles).intersection(p['原守'])
            sampled = resident.intersection(w['有效採樣星'])
            same = sampled.intersection(p['原流同星'])
            other = check['難星原流同星' if positive else '正恩原流同星']
            steps = [roles, resident, sampled, same,
                     p['大限歲流同引'] or p['小限歲流同引'], not other, s['方向']==direction]
            depth = next((i for i,step in enumerate(steps) if not step),len(steps))
            if (depth==len(steps)) != (check['查證方向']==direction):
                raise ValueError('方向複核與逐點路徑不符')
            if depth >= STEPS.index('單側')+1:
                single.add(w['年份'])
            best = max(best,depth)
    return STEPS[:best], sorted(single)


def rows(data):
    code = data['編號']
    comp = data['候選年比較']
    reports = m.diag.report(data)['各宮']
    for name in m.DOMAINS:
        q = comp['宮位層'][name]
        if m.coverage(data,q):
            raise ValueError((code,name,m.coverage(data,q)))
        run = reports[name]['年界']['lichun']
        cli = comp['首層精修研究']['各宮'][name]['lichun']
        if cli['待核']:
            raise ValueError((code,name,cli['待核']))
        front = {k:run['層序'][k][0] for k in ('A1','A2')}
        for key,layers in cli['細分'].items():
            if sorted(n for layer in layers for n in layer) != front['A2']:
                raise ValueError('細分越層、漏列或重複年份')
            front[key] = layers[0]
        hits = [f"{r['年']}/{r['段']}/{r['支']}/{r['原星']}/{r['精修']}/{r['四動'] or '無'}"
                for r in cli['交會見證']]
        pos,aid = path(q,yc.POS,'lichun')
        neg,harm = path(q,yc.NEG,'lichun')
        yield dict(盤=code,域=name,**front,方向=q['結構']['方向'],
                   正向=pos,負向=neg,正恩單側年=aid,難星單側年=harm,
                   決策前保留=reports[name]['決策前保留'],首層交會=hits,宮主=q['結構']['宮主'])


def paired(packets):
    with REF.open(encoding='utf-8') as f:
        ref = {(r['盤'],r['域']):r for r in csv.DictReader(f,delimiter='\t')}
    result = []
    for packet in packets:
        for row in rows(packet):
            if row['盤'].startswith('S'):
                old = ref.pop((row['盤'],row['域']))
                for key,field in [('A2','A2'),('精確交會','首層精修')]:
                    if row[key] != list(map(int,old[field].split('、'))):
                        raise ValueError((row['盤'],row['域'],key,'與第四階段不符'))
                if row['方向'] != old['方向']:
                    raise ValueError('宮位方向改變')
            result.append(row)
    if ref or len(result)!=268:
        raise ValueError('配對不完整')
    return result


def summary(group):
    metrics = {}
    for k in TRACKS:
        base = 'A1' if k=='A2' else 'A2'
        stats = dict(總年數=sum(len(r[k]) for r in group),唯一=sum(len(r[k])==1 for r in group))
        if k!='A1':
            stats.update(縮小=sum(len(r[k])<len(r[base]) for r in group),
                         擴大=sum(len(r[k])>len(r[base]) for r in group))
        metrics[k] = stats
    return dict(組數=len(group),首層=metrics,宮主必要條件=channels(group),方向=Counter(r['方向'] for r in group),
                分段核對={k:{s:sum(s in r[k] for r in group) for s in STEPS} for k in ('正向','負向')},
                首層仍並列且有單側年={k:sum(len(r[k])>1 and bool(
                    set(r[k]).intersection(r['正恩單側年']+r['難星單側年'])) for r in group)
                    for k in TRACKS[1:]},
                保留原因=Counter(x for r in group for x in r['決策前保留']))


def table(result,stream):
    w = csv.writer(stream,delimiter='\t',lineterminator='\n')
    w.writerow(result[0].keys())
    for row in result:
        w.writerow([('、'.join(map(str,v)) or '無') if isinstance(v,(list,tuple)) else v
                    for v in row.values()])


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tsv',action='store_true')
    args = parser.parse_args()
    with ProcessPoolExecutor(2) as pool:
        result = paired(pool.map(partial(m.generate,refine=True),[*pilot(),*m.inputs()]))
    if args.tsv:
        table(result,sys.stdout)
    else:
        print(json.dumps({k:summary([r for r in result if r['盤'].startswith(k)]) for k in ('P','S')},
                         ensure_ascii=False,indent=2))
