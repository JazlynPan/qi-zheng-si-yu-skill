"""產生四題試用索引，只收原句、書名與頁碼同時吻合的開放片段。"""
import csv,json,re
from pathlib import Path
from opencc import OpenCC
cc=OpenCC('t2s')
def norm(x):return re.sub(r'[^\w]','',cc.convert(x))
def bounds(s):
 m=re.search(r'(\d+)(?:[—–-](\d+))?',s)
 return (int(m[1]),int(m[2] or m[1])) if m else None
cards={c['id']:c for c in map(json.loads,Path('qi-zheng-si-yu/index/cards.jsonl').open())}
groups={k:[] for k in ('原10','進04','進05','進07')}
for r in csv.DictReader(Path('docs/階段3四題取證回覆.tsv').open(),delimiter='\t'):
 c=cards.get(r['卡片ID']);q=norm(r['最短原句']);want=bounds(r['實頁或段號'])
 if not c or not q or not want:continue
 for s in c['引文']:
  p=bounds(s['定位'])
  if s['書名']==r['書名'] and p and p[0]<=want[0]<=want[1]<=p[1] and q in norm(s['文字']):
   groups[r['題號']].append({'id':c['id'],'書名':s['書名'],'定位':s['定位'],'起行':s['起行'],'分支':r['分支'],'原句':r['最短原句']});break
for r in csv.DictReader(Path('docs/階段3第29輪引用複核.tsv').open(),delimiter='\t'):
 if r['判定'] != '已核': continue
 q=norm(r['可直接引用的原句']); want=bounds(r['PDF實頁'])
 if not q or not want: continue
 for card_id in re.findall(r'[a-f0-9]{16}',r['卡片ID']):
  c=cards.get(card_id)
  if not c: continue
  for s in c['引文']:
   p=bounds(s['定位'])
   if s['書名']==r['書名'] and p and p[0]<=want[0]<=want[1]<=p[1] and q in norm(s['文字']):
    item={'id':card_id,'書名':s['書名'],'定位':s['定位'],'起行':s['起行'],'分支':r['分支'],'原句':r['可直接引用的原句']}
    if item not in groups[r['題號']]: groups[r['題號']].append(item)
    break
for r in csv.DictReader(Path('docs/階段3第30輪引用複核.tsv').open(),delimiter='\t'):
 if r['狀態'] != '可直引': continue
 c=cards.get(r['卡片ID']);q=norm(r['原文逐字短句']);want=bounds(r['實際原頁'])
 if not c or not q or not want: continue
 for s in c['引文']:
  p=bounds(s['定位'])
  if (s['書名']==r['卡片中書名']==r['文件書名'] and p and p[0]<=want[0]<=want[1]<=p[1]
      and str(s['起行'])==r['卡片引文起行'] and q in norm(s['文字'])):
   item={'id':c['id'],'書名':s['書名'],'定位':s['定位'],'起行':s['起行'],'分支':r['分支'],'原句':r['原文逐字短句']}
   if item not in groups[r['題號']]: groups[r['題號']].append(item)
   break
with Path('qi-zheng-si-yu/index/topics.jsonl').open('w') as f:
 for k,v in groups.items():print(json.dumps({'題號':k,'證據':v,'狀態':'試用，證據不完整'},ensure_ascii=False,separators=(',',':')),file=f)
