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
    if __package__:
        from .chart_lookup import FULL, ruler
    else:
        from chart_lookup import FULL, ruler
    for k in ('命主','身主','命度主','身度主','命宮主','身宮主'):
        name = FULL.get(ruler(chart.get(k)))
        if name in positions:
            out[k+'落點'] = positions[name]
    for key in ('命宮結構','身宮結構','同宮分查','餘奴待核','同宿同度待核','穿度待核'):
        walk(key,facts.get(key))
    if '計都' in positions and '羅睺' in positions:
        out['羅計檢核'] = '對宮'
    if facts.get('穿度待核') or facts.get('餘奴待核'):
        out['劃度'] = '須核正度與時點'
    return out


def machine_row(line, fields):
    """僅豁免已知非字串值的完整機讀行，不以標題或圍欄跳過整段。"""
    item = re.fullmatch(r'\s*[-*]?\s*([^：:]+?)\s*[:：]\s*(.+)\s*',line)
    if not item:
        return False
    value = fields.get(item[1].strip('*_` '))
    if value is None or isinstance(value,str):
        return False
    try:
        decoded = json.loads(item[2])
    except ValueError:
        return False
    return json.dumps(decoded,sort_keys=True)==json.dumps(value,sort_keys=True)


def check(chart,text,facts):
    fields = required(chart,facts)
    rows = {}
    for line in text.splitlines():
        m = re.fullmatch(r'\s*[-*]?\s*([^：:]+?)\s*[:：]\s*(.*?)\s*',line)
        if m:
            key = m[1].strip('*_` ')
            rows.setdefault(key,[]).append(m[2])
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
        label = re.escape(k)
        if k in ('月份','節氣'):
            label = '(?:'+label+'|四時)'
        denial = r'(?:未提供|未核|不詳|缺資料|無法確認|尚待核對|\bwithheld\b)'
        if re.search(label+r'[^。；，、！？\n]{0,16}'+denial,text,re.I):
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
