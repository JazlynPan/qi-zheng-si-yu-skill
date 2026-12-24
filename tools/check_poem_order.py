"""核對詩訣鏈與既有段落，輸出待檢查項。"""
import csv,json,collections
from pathlib import Path
p=Path('docs/階段3詩訣第26輪.tsv')
a=list(csv.DictReader(p.open(),delimiter='\t'))
cards={x['檔案路徑'].split('/')[-1]:x for x in map(json.loads,open('qi-zheng-si-yu/index/cards.jsonl'))}
issues=[]
groups=collections.defaultdict(dict)
for x in a:groups[x['書名'],x['篇名']][x['卡名']]=x
for x in a:
 n,b,h=x['卡名'],x['書名'],x['篇名']; c=cards.get(n)
 if not c:issues.append((n,b,h,'卡片不存在'));continue
 if c['類別']!='單句詩訣':issues.append((n,b,h,'卡片類別為'+c['類別']))
 ss=[s for s in c['引文'] if s['書名']==b and s['狀態']=='可搜尋' and s['文字']]
 if not ss:issues.append((n,b,h,'無該書可搜尋文字'))
 if ss and not any(s['篇名'] and (h in s['篇名'] or s['篇名'] in h) for s in ss):issues.append((n,b,h,'篇名未與既有定位對上'))
 for field,rev in [('同篇前卡名','同篇後卡名'),('同篇後卡名','同篇前卡名')]:
  v=x[field]
  if v not in ('篇首','篇尾') and (v not in groups[b,h] or groups[b,h][v][rev]!=n):issues.append((n,b,h,'前後未互指'))
with open('docs/階段3詩訣機械核對.tsv','w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n');w.writerow(['卡名','書名','篇名','問題']);w.writerows(issues)
print('總筆數',len(a),'待核項目',len(issues),'分布',collections.Counter(i[-1] for i in issues))
