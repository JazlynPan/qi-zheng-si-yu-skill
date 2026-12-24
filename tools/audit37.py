from pathlib import Path
import hashlib,json,csv,re,collections
d=Path('docs/階段3協作')
def rows(p):return list(csv.DictReader((d/p).open(),delimiter='\t'))
for r in rows('manifest_round37.tsv'):
 p=d/r['檔名']
 assert r['基準Commit']=='1e480c91' and hashlib.sha256(p.read_bytes()).hexdigest()==r['SHA256'] and len(rows(p.name))==int(r['實做數'])
for name in ['補查31_百卡.tsv','補查33_其餘十六題.tsv']:
 assert sorted(r['原列號'] for r in rows(name))==sorted(r['原列號'] for r in rows('37_'+name))
cs={c['id']:c for c in map(json.loads,open('qi-zheng-si-yu/index/cards.jsonl'))}
def norm(s):return re.sub(r'\s','',s)
a=rows('37_補查31_百卡.tsv')
assert {(r['原列號'],r['卡片ID'],r['書名']) for r in a}=={(r['原列號'],r['卡片ID'],r['書名']) for r in rows('補查31_百卡.tsv')}
import os
from difflib import SequenceMatcher
with (d/'37核對結果.tsv').open('w') as out:
 w=csv.writer(out,delimiter='\t',lineterminator='\n')
 w.writerow(['列號','題號','書名','卡片ID','起行','判定','共同字數','超出片段尾端'])
 for r in rows('37_補查33_其餘十六題.tsv'):
  q=norm(r['可搜尋連續短句／原頁摘錄'])
  m=[norm(s['文字']) for s in cs.get(r['卡片ID'],{}).get('引文',[]) if s['書名']==r['書名'] and str(s['起行'])==r['起行'] and s['文字'] and s['定位']==r['實頁或定位']]
  t=m[0] if len(m)==1 else ''
  n=len(os.path.commonprefix([q,t]))
  status='缺定位' if not t else '完整比對' if q and q in t else '超出卡段' if q.startswith(t) else '文字需核'
  w.writerow([r[x] for x in ['原列號','題號','書名','卡片ID','起行']]+[status,n,q[n:n+24] if t and status!='完整比對' else ''])
print(collections.Counter(x['判定'] for x in rows('37核對結果.tsv')))
with (d/'38目視.tsv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=a[0],delimiter='\t',lineterminator='\n')
 w.writeheader()
 w.writerows(x for x in a if x['本輪判定'].startswith(('部分','待核')))
