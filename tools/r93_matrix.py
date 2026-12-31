"""R93 合成盤。只生成固定案例，不接收外部盤面或答案。"""
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

if __package__:
    from . import r93_compare as diag
else:
    import r93_compare as diag

SCRIPTS = Path(diag.yc.__file__).parent
DOMAINS = ('官祿','夫妻','財帛','田宅')


def inputs():
    # 每季十六個例子。兩性、四個時刻與兩種小限交接交錯配置。
    for i in range(64):
        group, season = divmod(i, 4)
        year = 1932 + 2*i if i < 32 else 1933 + 4*(i-32)
        month = (3,6,9,12)[season] if i < 32 else (4,7,10,1)[season]
        hour = (2,8,14,20)[(group+season)%4]
        # 補齊孟月與其餘命宮，時刻在四季錯開。
        if i >= 48:
            year = 1951 + 4*(i-48)
            month = (2,5,8,11)[season]
            hour = (2+(group-12)*6+season*2)%24
        birth = dict(local=f'{year}-{month:02d}-{10+i%12:02d}T{hour:02d}:30:00',
                     timezone='UTC',event_timezone='UTC',lat=(-25,0,25,45)[group%4],lon=0,
                     time_basis='apparent',day_start='midnight',shen_method='reverse_you',
                     tongxian_base=10,gender=('女','男')[(group+season)%2],
                     xiaoxian_handover=('birthday','lichun')[(group//2+season)%2])
        yield f'S{i+1:02d}', birth, year + 21 + (7*i)%23


def generate(spec, *, refine=False):
    code,birth,start = spec
    def call(script, payload, *args):
        return subprocess.check_output([sys.executable, str(SCRIPTS/script), *args], input=payload)
    raw = call('natal_chart.py', json.dumps(birth).encode())
    natal = json.loads(raw)
    data = json.loads(call('chart_lookup.py',raw,'--scan-years',f'{start}:{start+4}',
                           '--local-ephemeris','--boundary-detail','--structure','all','--compare-years',
                           *(['--refine-years'] if refine else [])))
    # 僅保留比較所需欄位
    facts = data['應期事實']
    return dict(編號=code,出生=birth,命宮=natal['命宮'],月支=natal['config']['solar_month_branch'],
                起年=start,候選年比較=data['候選年比較'],
                應期事實={k:facts[k] for k in ('同經彙整','大限頂度','可核本命黃經','四餘連續求根','口徑待核')})


def coverage(data, q):
    """判斷五年窗能否用來歸因。火星按原有停駐條件選入，非每段必備。"""
    gaps = set()
    facts = data['應期事實']
    if q.get('未列入段') or q.get('不排序原因'):
        gaps.add('未列入段或禁排')
    if '大限頂度' not in facts or '時窗' not in facts.get('同經彙整', {}):
        gaps.add('缺精修表')
    if facts.get('口徑待核') or not facts.get('四餘連續求根', {}).get('啟用'):
        gaps.add('口徑或四餘求根未核')
    if len(facts.get('可核本命黃經', {})) != 11:
        gaps.add('缺本命黃經')
    years = set(range(data['起年'],data['起年']+5))
    if set(q['各年界查證順序']) != {'lichun'} or {
            n for layer in q['各年界查證順序'].get('lichun',[]) for n in layer['年份']} != years:
        gaps.add('非完整立春五年窗')
    for w in q['同段證據']:
        if w['缺項'] or not all(w[k] for k in ('大限','小限','太歲','小限主落支')):
            gaps.add('交接缺項')
        if w['採樣核對'] != '已核' or w['剔除星'] or not {
                '木星','土星','紫氣','月孛','計都','羅睺'}.issubset(w['有效採樣星']):
            gaps.add('採樣缺項')
    return sorted(gaps)


def classify(track):
    """比較 A3 首層，不把偏序等價、首層變大或原已唯一算成縮小。"""
    old, new = (set(track['層序'][key][0]) for key in ('A2','A3'))
    rows = track['見證']
    if not any(r['精修'] for r in rows):
        return '無合格交會', False
    family = {n:set() for n in new}
    for r in rows:
        if r['年'] in new:
            family[r['年']].add(frozenset(r['引動']+([r['精修']] if r['精修'] else [])))
    incomparable = any(not diag.yc.dominates(a,b) and not diag.yc.dominates(b,a)
                       for a in family.values() for b in family.values())
    if len(new) < len(old):
        return '縮小', incomparable
    if len(new) > len(old):
        return '擴大', incomparable
    if old != new:
        return '等大換員', incomparable
    if len(new) == 1:
        return '原已唯一', False
    return ('仍不可比' if incomparable else '首層等價'), incomparable


def diagnose(data):
    reports = [diag.report(data,dict.fromkeys(DOMAINS,d))['各宮']
               for d in (diag.yc.POS,diag.yc.NEG)]
    for name in DOMAINS:
        q = data['候選年比較']['宮位層'][name]
        s = q.get('結構',{})
        obs, counter = (r[name] for r in reports)
        gaps = coverage(data,q)
        row = dict(編號=data['編號'],命宮=data['命宮'],月支=data['月支'],起年=data['起年'],題域=name,
                   行度=s.get('行度'),方向=obs['宮位方向'],保留=obs['決策前保留'],
                   守照=s.get('守照',{}),正恩逐星=s.get('正恩逐星',[]),
                   已核正恩=s.get('已核正恩',[]),缺口=gaps)
        if gaps:
            yield dict(row,分類='缺資料',首層={})
            continue
        plus, minus = (r['年界']['lichun'] for r in (obs,counter))
        label, incomparable = classify(plus)
        fronts = {'A0':list(range(data['起年'],data['起年']+5))}
        fronts['A0中年'] = [plus['A0']['固定中年']]
        fronts.update({k:v[0] for k,v in plus['層序'].items() if k!='A4'})
        fronts.update({'A4+':plus['層序']['A4'][0],'A4-':minus['層序']['A4'][0]})
        yield dict(row,分類=label,首層=fronts,含不可比=incomparable,
                   精修=[r for r in plus['見證'] if r['精修']])


def summary(rows):
    good = [r for r in rows if r['首層']]
    reasons = Counter(reason for r in rows for reason in set(r['保留']))
    counts = {}
    for key, prior in [('A0',None),('A0中年',None),('A1','A0'),('A2','A1'),('A3','A2'),('A4+','A3'),('A4-','A3')]:
        fronts = [r['首層'] for r in good]
        counts[key] = dict(大小總和=sum(len(f[key]) for f in fronts),
                           唯一=sum(len(f[key])==1 for f in fronts))
        if prior:
            counts[key].update(成員變動=sum(f[key]!=f[prior] for f in fronts),
                               縮小=sum(len(f[key])<len(f[prior]) for f in fronts),
                               擴大=sum(len(f[key])>len(f[prior]) for f in fronts))
    counts['A1']['相對固定中年變動'] = sum(r['首層']['A1']!=r['首層']['A0中年'] for r in good)
    helpers = [h for r in rows for h in r.get('正恩逐星',[])]
    return dict(總數=len(rows),完整=len(good),有正恩候選=sum(bool(r.get('正恩逐星')) for r in rows),
                已核正恩組數=sum(bool(r.get('已核正恩')) for r in rows),
                候選星次=len(helpers),援星限制=Counter(k for h in helpers for k in h['限制']),
                分類=Counter(r['分類'] for r in rows),
                含交會且有不可比=sum(r.get('含不可比',False) for r in good),
                方向=Counter(r['方向'] for r in rows),決策前保留=sorted(reasons.items(),key=lambda x:(-x[1],x[0])),
                各層=counts)


def results(packets):
    rows = [r for packet in packets for r in diagnose(packet)]
    return dict(彙總=summary(rows),分域={name:summary([r for r in rows if r['題域']==name])
                                     for name in DOMAINS},逐組=rows)



def write_tsv(rows, stream):
    import csv
    fields = ['編號','命宮','月支','起年','題域','行度','方向','分類','含不可比','已核正恩','保留','缺口']
    layers = ['A0','A0中年','A1','A2','A3','A4+','A4-']
    writer = csv.writer(stream,delimiter='\t',lineterminator='\n')
    writer.writerow(fields+layers+['精修年段支星'])
    def cell(v):
        return '、'.join(map(str,v)) if isinstance(v,list) else v
    for r in rows:
        events = [f"{x['年']}/{x['段']}/{x['支']}/{x['原星']}/{x['精修']}" for x in r.get('精修',[])]
        writer.writerow([cell(r.get(k)) for k in fields]+
                        [cell(r['首層'].get(k)) for k in layers]+[cell(events) or ('待核' if r.get('缺口') else '無')])


if __name__=='__main__':
    import argparse
    from concurrent.futures import ProcessPoolExecutor
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tsv', action='store_true', help='輸出每組的首層年份與保留理由')
    args = parser.parse_args()
    with ProcessPoolExecutor(2) as pool:
        result = results(pool.map(generate,inputs()))
    if args.tsv:
        write_tsv(result['逐組'],sys.stdout)
    else:
        print(json.dumps(result,ensure_ascii=False,indent=2))
