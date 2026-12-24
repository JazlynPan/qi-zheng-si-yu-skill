"""依開放片段界線重核第37、38輪。"""
from pathlib import Path
import csv,json,hashlib,re,collections
d=Path('docs/階段3協作')
def read(name):
    with (d/name).open() as f:
        return list(csv.DictReader(f,delimiter='\t'))
for r in read('manifest_round38.tsv'):
    p=d/r['檔名']
    if not p.exists() and p.suffix=='.png':
        print('缺圖',p.name)
        continue
    assert p.stat().st_size==int(r['位元組']) and hashlib.sha256(p.read_bytes()).hexdigest()==r['SHA256']
rows=read('38_目視與重定位.tsv')
todo=read('38目視.tsv')
expected={(r['原列號'],r['書名'],r['卡片ID']) for r in todo}
old=read('37_補查33_其餘十六題.tsv')
patch={r['原列號'].split('L')[-1]:r for r in rows if r['原列號'].startswith('補查')}
expected.update(('補查33.L'+r['原列號'],r['書名'],r['卡片ID']) for r in old if r['原列號'] in ['34','40','42'])
assert len(rows)==len(expected)==23 and expected=={(r['原列號'],r['書名'],r['卡片ID']) for r in rows}
cards={c['id']:c for c in map(json.loads,open('qi-zheng-si-yu/index/cards.jsonl'))}
def norm(t):return re.sub(r'\s','',t)
with (d/'38卡段界線.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow(['原列號','題號','卡片ID','書名','起行','定位','核對','開放範圍（未判語義）'])
    for r in old:
        n=r['原列號']
        line=11 if n in patch else int(r['起行'] or 0)
        q=norm(patch[n]['原刻字（目視／重定位正文）'] if n in patch else r['可搜尋連續短句／原頁摘錄'])
        seg=[s for s in cards.get(r['卡片ID'],{}).get('引文',[]) if s['起行']==line and s['定位']==r['實頁或定位'] and s['書名']==r['書名'] and s['文字']]
        t=seg[0]['文字'] if len(seg)==1 else ''
        status='缺定位'
        if t:
            status='重定位' if n in patch else '原段'
            if q and q in norm(t):status+='吻合'
            elif q.startswith(norm(t)):status+='截至段末'
            else:status='待核'
        w.writerow([n,r['題號'],r['卡片ID'],r['書名'],line,r['實頁或定位'],status,t.replace('\n','\\n') if status!='待核' else ''])
print(collections.Counter(r['核對'] for r in read('38卡段界線.tsv')))
print(collections.Counter(s['狀態'] for c in cards.values() for s in c['引文'] if s['狀態'].startswith(('整理者','引文待'))))
