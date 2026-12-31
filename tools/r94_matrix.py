"""固定 R93 合成盤。重排星曆，核對舊首層，逐年列出內會和移動限度消融。"""
import csv
import sys
from pathlib import Path

if __package__:
    from . import r93_matrix as m
else:
    import r93_matrix as m
import annual_balance as ab
import chart_lookup as cl
import timeline_calc as tc
import year_refinement as yr


def generate(spec):
    _,birth,start = spec
    chart = ab.natal.build(birth)
    facts = cl.plan(dict(chart,timeline={}))
    years = tc.scan_years(chart,start,start+4,local_ephemeris=True,coverage=[],
                          boundary_detail=True,contact_detail=True)
    contacts = ab.cw.build(chart,facts,years)
    q = ab.yc.build(chart,facts,years,'all',contacts)
    q['首層精修研究'] = yr.build(q,contacts)
    return chart,facts,years,q,contacts


def matrix(code,packet,ref):
    chart,facts,years,q,contacts = packet
    result = ab.build(*packet)
    for name in m.DOMAINS:
        baseline = ref[code,name]
        layer = q['首層精修研究']['各宮'][name]['lichun']
        rows = result['各宮'][name]['年度']['lichun']
        if layer['待核'] or len(rows)!=5 or result['限度缺口']:
            raise ValueError((code,name,result['限度缺口']))
        first = layer['細分']['精確交會'][0]
        for k,v in [('A2',layer['A2']),('精確交會',first)]:
            if sorted(v)!=sorted(map(int,baseline[k].split('、'))):
                raise ValueError((code,name,k))
        old = q['宮位層'][name]
        for r in rows:
            events = r['引動']
            subset = [e for e in events if e['路徑']!='流曜入限度']
            old_signs = {p['同向複核']['查證方向'] for w in old['同段證據']
                         if w['年份']==r['年份'] for p in w['逐點']}
            before = ab.summarize({'吉' if k==ab.yc.POS else '兇'
                                   for k in old_signs if k!=ab.yc.OPEN})
            yield dict(盤=code,域=name,年=r['年份'],A2=int(r['年份'] in layer['A2']),
                       精修=int(r['年份'] in first),舊年度=before,
                       僅原星錨=ab.annual(subset,r['缺項']),加入限度=r['年度方向'],
                       原流組合='、'.join(sorted({e['原流組合'] for e in events if not e['保留']})),
                       限度到位=sum(e['路徑']=='流曜入限度' for e in events),
                       空宮填吊=sum(e['空支獨立引動候選'] for e in events))


def main():
    with (Path(__file__).resolve().parents[1]/'docs/檢查/R93_第五階段逐組.tsv').open() as stream:
        ref = {(r['盤'],r['域']):r for r in csv.DictReader(stream,delimiter='\t')}
    writer = None
    for spec in m.inputs():
        packet = generate(spec)
        for row in matrix(spec[0],packet,ref):
            if not writer:
                writer = csv.DictWriter(sys.stdout,fieldnames=list(row),delimiter='\t',lineterminator='\n')
                writer.writeheader()
            writer.writerow(row)


if __name__=='__main__':
    main()
