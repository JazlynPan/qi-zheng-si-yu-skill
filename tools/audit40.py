"""核對第40輪定位、套用記錄及百卡分母。從倉庫根目錄執行。"""
from collections import Counter
import csv, hashlib, json
from pathlib import Path

D = Path('docs/階段3協作')
K = Path('qi-zheng-si-yu/knowledge')
H = Path('docs/勘校修訂/1227')
def read(p):
    with p.open() as f:
        return list(csv.DictReader(f, delimiter='\t'))
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,header,rows):
    with p.open('w') as f:
        w=csv.writer(f,delimiter='\t',lineterminator='\n')
        w.writerow(header)
        w.writerows(rows)

src = D/'40_原頁查核183組.tsv'
assert digest(src)=='b62a56f6e93bb2256dc1671c2a856c92e927f98fd86102d245430db4df7612e0'
assert digest(D/'r40_183_璇璣抉微p9_四元原圖.png')=='1d28d5442b1a7ec5528b02542a39ef0fa383d7df1d43b50fcebacfbb96d69329'
orig=read(D/'40原頁查核清單.tsv')
rows=read(src)
assert [r['組號'] for r in rows]==[f'R40-{i:03}' for i in range(1,184)]
assert len(orig)==181
for r,s in zip(rows,orig):
    assert r['組號']==s['組號'] and r['書名']==s['書名']
    assert set(r['卡片ID@起行'].split('、'))==set(s['卡片ID@起行'].split('、'))
lookup={(r['書名'],key):r for r in rows for key in r['卡片ID@起行'].split('、')}
updated={(x['組號'],x['定位']):x for x in json.loads((H.parent/'第43輪/三十段.json').read_text())['修訂']}
report=[]
for card in map(json.loads,(K.parent/'index/cards.jsonl').open()):
    for s in card['引文']:
        key=card['id']+'@'+str(s['起行'])
        r=lookup.pop((s['書名'],key),None)
        if not r:
            assert '原頁核對' not in s
            continue
        assert r['組號']==s['原頁核對']
        fix=updated.pop((r['組號'],key),None)
        if fix:
            assert r['判定']=='節述' and s['核對結果']=='原頁已修復'
            assert s['文字']==fix['新段'] and s['定位']==fix['頁碼'] and '引用限制' not in s
        elif r['組號']=='R40-183':
            rev=json.loads((H/'四元.json').read_text())
            assert digest(K/rev['卡片'])==rev['新SHA256']
            assert hashlib.sha256(rev['舊全文'].encode()).hexdigest()==rev['舊SHA256']
            assert s['狀態']=='可搜尋' and s['核對結果']=='原頁已修復' and '引用限制' not in s
            assert s['文字'].splitlines()[2:]==['仁元年干取','祿元祿宮取','貴元驛馬取','壽元納音取']
        elif r['判定']=='條件缺失':
            assert s['文字'] and s['狀態']=='可搜尋' and s['核對結果']=='原頁已修復'
        else:
            assert s['核對結果']==r['判定']
        if s['核對結果'] in ('字義有別','節述') and s['文字']:
            assert s['引用限制']
        report.append([r['組號'],key,card['標題'],r['書名'],s['定位'] if fix else r['實頁'],s['核對結果'],s['狀態'],s.get('引用限制','—')])
assert not updated and not lookup and len(report)==215
write(D/'40逐段處置.tsv','組號 卡片ID@起行 標題 書名 實頁 判定 狀態 限制'.split(),sorted(report))
print(Counter(r['判定'] for r in rows),Counter(r[6] for r in report))
sample=read(Path('docs/階段3百卡抽樣.tsv'))
initial=read(D/'31_百卡.tsv')
assert len({r['卡片ID'] for r in sample})==len(initial)==100
counts=Counter(r['書名'] for r in sample)
assert len(counts)==30 and min(counts.values())>=3
issues={'3':'節述','25':'條件缺失','40':'節述','41':'整理者附文','92':'用字差異'}
stats=Counter()
for r,x in zip(sample,initial):
    assert (r['書名'],r['卡片ID'])==(x['書名'],x['卡片ID'])
    val=issues.get(x['原列號'],'圖表' if x['判定'].startswith('圖表') else '核符')
    stats[r['書名'],val]+=1
fields=['核符','圖表',*dict.fromkeys(issues.values())]
write(D/'40百卡分書.tsv',['書名','抽查',*fields,'差異數'],([b,n,*[stats[b,f] for f in fields],n-stats[b,'核符']-stats[b,'圖表']] for b,n in sorted(counts.items())))
for file,field,n in [('既有卡前後.json','新SHA256',36),('補卡原圖與全文.json','SHA256',78)]:
    data=json.loads((H/file).read_text())
    assert len({r['卡片'] for r in data})==n
    for r in data:
        assert digest(K/r['卡片'])==r[field]
        if '舊全文' in r:
            assert hashlib.sha256(r['舊全文'].encode()).hexdigest()==r['舊SHA256']
print('已核對兩批卡片雜湊及百卡抽樣',len(sample))
