"""離線檢查卡檔、開放引文及查詢邊界。訓練查詢另用 test_retrieval.py。"""
import re,sys,json
from pathlib import Path
s=Path('qi-zheng-si-yu')
sys.path.insert(0,str(s/'scripts'))
from search import search,query_aliases
import csv
ids=set()
errors=[]
by_id={}
warnings=[]
blocked=set()
for line in (s/'index/cards.jsonl').open():
    c=json.loads(line)
    path=s/c['檔案路徑']
    text=path.read_text()
    if (c['id'] in ids or path.stem!=c['標題'] or text.splitlines()[0]!='#七政四餘'
        or re.findall('^## (.+)$',text,re.M)!=['核心概念','使用規則','操作步驟','原文例子']
        or not c['引文'] or not all(i['書名'] and i['定位'] for i in c['引文'] if i['文字'])):
        errors.append(path.name)
    ids.add(c['id'])
    by_id[c['id']]=c
    if c['標題'] in {'赤黃合度','似黃經','似黃緯'}:
        blocked.add(c['id'])
        if any(x['文字'] for x in c['引文']):
            errors.append(path.name+'：已核整理者附文開放')
    if c['適用範圍']=='其他術數':
        continue
    if re.search('六壬課式|（六壬）|附帶六壬）|附帶術數）',c['標題']):
        errors.append(path.name+'：附帶術數範圍不明')
    for x in c['引文']:
        body=x['文字']
        if not body:
            continue
        if x['狀態']!='可搜尋' or re.search(r'讓\s*AI|让\s*AI|AI寫|AI写|AI概括',body):
            errors.append(f"{path.name} 第{x['起行']}行：不可引用段")
        for label,rx in [('整理者註','濤注|涛注|整理者按|編者按'),
                         ('兼論線索','六壬|奇門遁甲|太乙神數|紫微斗數|梅花易數|鐵板神數|六爻納甲')]:
            if re.search(rx,body):
                warnings.append([label,c['id'],path.name,x['書名'],x['定位'],x['起行']])
names={Path(by_id[i]['檔案路徑']).name for i in blocked}
for c in by_id.values():
    if c['重複於'] in names or c['重複於'] in blocked:
        errors.append(c['標題']+'：重複於隔離卡')
    for n in c['鄰句']:
        dest=by_id.get(n['id'])
        if (not dest or dest['id'] in blocked or dest['適用範圍']!=c['適用範圍']
            or not all(any(x['文字'] and x['書名']==n['書名'] and x['篇名']==n['篇名']
                       for x in card['引文']) for card in (c,dest))):
            errors.append(c['標題']+'：鄰句來源不符')
for topic in map(json.loads,(s/'index/topics.jsonl').read_text().splitlines()):
    for ref in topic['證據']:
        c=by_id.get(ref['id'])
        if (not c or c['適用範圍']!='七政四餘' or not any(x['文字'] and
                x['書名']==ref['書名'] and x['起行']==ref['起行'] for x in c['引文'])):
            errors.append(ref['id']+'：主題引文不可用')
for term,alt,cid,line,phrase in query_aliases():
    if not (term in phrase and alt in phrase and cid in by_id and
            by_id[cid]['適用範圍']=='七政四餘' and any(
            x['起行']==int(line) and phrase in x['文字'] for x in by_id[cid]['引文'])):
        errors.append(term+'：別名缺證')
if '--warnings' in sys.argv:
    with Path(sys.argv[sys.argv.index('--warnings')+1]).open('w') as f:
        w=csv.writer(f,delimiter='\t',lineterminator='\n')
        w.writerow(['提醒','卡片ID','檔名','書名','定位','起行'])
        w.writerows(warnings)
print('卡片',len(ids),'錯誤',len(errors),'段落提醒',len(warnings),errors[:5])
if errors:
    raise SystemExit(1)
assert search('太阴退神')==search('太陰退神')
