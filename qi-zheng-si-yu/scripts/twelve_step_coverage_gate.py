"""檢查交稿附表中的具名事實。每行一項，複合值採 JSON。"""
import argparse
import json
import re
from pathlib import Path


def required(chart, facts):
    out = {}
    def walk(key,value):
        if isinstance(value,dict):
            for k,v in value.items():
                walk(key+'.'+k if key else k,v)
        elif value not in (None,'',[],'unspecified'):
            out[key] = value
    walk('',chart)
    for palace,stars in chart['落星'].items():
        if not stars:
            out['落星.'+palace] = []
    positions = dict(facts['星宮查詢'])
    short = dict(zip('太陽 太陰 金星 木星 水星 火星 土星 羅睺 計都 紫氣 月孛'.split(),'日月金木水火土羅計氣孛'))
    for k in ('命主','身主','命度主','身度主','命宮主','身宮主'):
        host = chart.get(k)
        if host:
            for star,p in positions.items():
                if host.replace('炁','氣')==star or host.replace('炁','氣').endswith(short[star]):
                    out[k+'落點'] = p
    for key in ('命宮結構','身宮結構','同宮分查','餘奴待核','同宿同度待核','穿度待核'):
        walk(key,facts.get(key))
    if '計都' in positions and '羅睺' in positions:
        out['羅計檢核'] = '對宮'
    if facts.get('穿度待核') or facts.get('餘奴待核'):
        out['劃度'] = '須核正度與時點'
    return out


def check(chart,text,facts):
    fields = required(chart,facts)
    rows = {}
    for line in text.splitlines():
        m = re.fullmatch(r'\s*[-*]?\s*([^：:]+?)\s*[:：]\s*(.*?)\s*',line)
        if m:
            rows.setdefault(m[1],[]).append(m[2])
    errors = []
    for k,v in fields.items():
        values = rows.get(k,[])
        if not values:
            errors.append([k,'缺漏'])
            continue
        for raw in values:
            try:
                parsed = json.loads(raw) if not isinstance(v,str) else raw
            except ValueError:
                parsed = None
            if parsed!=v or type(parsed)!=type(v):
                errors.append([k,'未核或不符',raw])
        if re.search(re.escape(k)+r'(?:為|仍|[:：\s])*(?:未提供|未核|不詳)',text):
            errors.append([k,'已知卻稱未核'])
    return {'status':'FAIL' if errors else 'PASS','缺失':errors}


def cli(test):
    if __package__:
        from .chart_lookup import plan,unique_fields
    else:
        from chart_lookup import plan,unique_fields
    p = argparse.ArgumentParser()
    p.add_argument('--chart',required=True,type=Path)
    p.add_argument('--draft',required=True,type=Path)
    args = p.parse_args()
    chart = json.loads(args.chart.read_text('utf8'),object_pairs_hook=unique_fields)
    result = test(chart,args.draft.read_text('utf8'),plan(chart))
    print(json.dumps(result,ensure_ascii=False))
    raise SystemExit(int(result['status']=='FAIL'))


if __name__=='__main__':
    cli(check)
