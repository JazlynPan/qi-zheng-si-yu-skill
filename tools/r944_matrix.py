"""只重算 R93 固定 64 盤，逐年核對 R94.3 基準與原路早篩。"""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

if __package__:
    from . import r94_matrix as m
else:
    import r94_matrix as m
import palace_routes as pr


def matrix(spec):
    code = spec[0]
    packet = m.generate(spec)
    balance = m.ab.build(*packet)
    routed = pr.build(*packet, balance)
    if balance['限度缺口']:
        raise ValueError((code, balance['限度缺口']))
    rows = []
    for name in m.m.DOMAINS:
        topic = routed['各宮'][name]
        trial = topic['各年界']['lichun']
        order = trial['分層']
        old = packet[3]['首層精修研究']['各宮'][name]['lichun']
        if trial['待核'] or order['原路早篩'] != old['細分']['精確交會']:
            raise ValueError((code, name, trial['待核']))
        for row in trial['逐年']:
            year = row['年份']
            points = row['逐點']
            contacts = [e for p in points for e in p['同經']]
            usable = [e for e in contacts if e['精修項']]
            ranks = {k:next((i for i, layer in enumerate(v, 1) if year in layer), 0)
                     for k, v in order.items()}
            locations = {s for p in points if p['同經'] for s in p['部位']}
            outside = [x for x in packet[4]['同經彙整']['時窗']
                       if any(ref['年'] == year for ref in x['來源'])]
            scope = ('原支有交會' if {'本宮', '宮主落點'} & locations else
                     '僅對照三合' if locations else '題域外或未核' if outside else '無同經')
            rows.append(dict(盤=code, 域=name, 年=year, A2=int(not row['原先早篩外']), **ranks,
                             原方向=row['原年度'], 新方向=row['年度方向'], 同經範圍=scope,
                             途徑='、'.join(sorted(locations)), 頂度=sum(len(p['大限頂度']) for p in points),
                             同經=len(contacts), 新增=sum(e['新增'] for e in contacts),
                             輕=sum(e['輕重']=='輕' for e in contacts),
                             強=sum(e['輕重']=='強' for e in contacts),
                             旁證=sum(e['旁證'] for e in contacts),
                             可比較=len(usable), 直接=sum(e['直接交會'] for e in usable),
                             強兼四動=sum(e['關會兼四動'] for e in usable),
                             直接兼四動=sum(bool(e['直接交會'] and e['四動']) for e in usable),
                             新增方向=sum(e['新增'] and e['局部方向']!='待核' for e in usable)))
    return rows


def main():
    path = Path(__file__).resolve().parents[1]/'docs/檢查/R94_3逐年.tsv'
    with path.open(encoding='utf-8') as stream:
        ref = {(r['盤'], r['域'], int(r['年'])):r for r in csv.DictReader(stream, delimiter='\t')}
    writer = None
    with ProcessPoolExecutor(2) as pool:
        for result in pool.map(matrix, m.m.inputs()):
            for row in result:
                key = row['盤'], row['域'], row['年']
                old = ref.pop(key)
                if (int(old['A2']), int(old['精修']), old['基準']) != (
                        row['A2'], int(row['原路早篩']==1), row['原方向']):
                    raise ValueError(('基準不符', key))
                row['原主因'] = old['主因'] or '已有方向'
                if not writer:
                    writer = csv.DictWriter(sys.stdout, fieldnames=list(row), delimiter='\t', lineterminator='\n')
                    writer.writeheader()
                writer.writerow(row)
    if ref:
        raise ValueError('未覆蓋參考矩陣')


if __name__ == '__main__':
    main()
