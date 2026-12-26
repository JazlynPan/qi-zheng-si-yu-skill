"""比較 30716923 已公開的查詢結果，不讀取原題庫。"""
from pathlib import Path
import csv, json, subprocess, sys
from collections import Counter

sys.path.insert(0,'qi-zheng-si-yu/scripts')
from search import search, expanded_search, query_aliases, root

d=Path('docs/檢查/1227')
def read(p):
    with p.open() as f:
        return list(csv.DictReader(f,delimiter='\t'))

old = subprocess.check_output(['git','show','30716923:qi-zheng-si-yu/index/cards.jsonl'])
def cards(lines):
    return {c['id']:c for c in map(json.loads,lines)}
before=cards(old.splitlines())
# 兩次歷史快照間的分類與篇名差異固定，新增及勘校卡另由 audit40.py 驗證。
after=cards(subprocess.check_output(['git','show','83fdedca:qi-zheng-si-yu/index/cards.jsonl']).splitlines())
assert before.keys()==after.keys()
changes=Counter()
for key,c in after.items():
    orig=before[key]
    if orig['適用範圍']!=c['適用範圍']:
        assert c['適用範圍']=='其他術數'
        changes['其他術數']+=1
    for s,t in zip(orig['引文'],c['引文'],strict=True):
        assert s['文字']==t['文字']
        if s['篇名']!=t['篇名']:
            assert not s['篇名']
            changes['補篇名']+=1
assert changes=={'其他術數':11,'補篇名':74},changes
print(changes)
live=cards((root/'index/cards.jsonl').open())
assert after.keys() <= live.keys()
assert all(c['適用範圍']==live[key]['適用範圍'] for key,c in after.items())
after=live
ids=lambda rs:[r['id'] for r in rs]
key='da839470ac8ff180'
assert key not in ids(search('四課三傳（六壬）'))
assert key in ids(search('四課三傳（六壬）',other=True))
assert search('《三辰通載》土躔翼宿號天然')[0]['同段規則'][0]['規則起行']==11
assert not any(r['id'] in {'795afac74334743a','6c04db8af54ca45e','5d516e703da91142'}
               for q in ('似黃經','似黃緯','赤黃合度') for r in search(q))
for condition in ('前','後'):
    rows=read(d/f'外部25題_變更{condition}.tsv')
    assert len(rows)==25
    print(condition,'以新版分類統一檢查前五專卡',
          [row['編號'] for row in rows if any(after[key]['適用範圍']=='其他術數'
           for key in row['前五卡'].split(',') if key and key!='—')])
out=[]
for term,alt,*_ in query_aliases():
    query=term+'入命宮'
    initial=search(query)
    new=expanded_search(query)
    assert ids(initial[:5])==ids(new[:5]) and len(ids(new))==len(set(ids(new)))
    out.append([term,alt,','.join(ids(initial[:5])),','.join(ids([x for x in new if '別名加查' in x]))])
with (d/'別名試查.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow(['輸入星名','加查星名','原前五保留','補充卡'])
    w.writerows(out)
public=list(csv.DictReader(subprocess.check_output(['git','show','83fdedca:docs/階段3協作/倒排查詢.tsv']).decode().splitlines(),delimiter='\t'))
results=[]
for i,row in enumerate(public,1):
    prev=row['首十ID'].split(',')
    hits=search(row['問句'])
    current=ids(hits)
    assert all(after[key]['適用範圍']=='七政四餘' for key in current)
    results.append([i,row['題號'],prev[:5]==current[:5],prev==current,','.join(current)])
print('前五與前十順序相同',sum(r[2] for r in results),sum(r[3] for r in results),len(results))
with (Path('docs/階段3協作/第41輪/四元修復後查詢回放.tsv')).open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow(['序號','題號','前五同序','前十同序','本次前十ID'])
    w.writerows(results)
