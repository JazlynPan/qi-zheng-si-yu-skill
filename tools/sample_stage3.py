import json,random,csv
from collections import defaultdict
r=random.Random(62024)
d=defaultdict(dict)
for l in open('qi-zheng-si-yu/index/cards.jsonl'):
 c=json.loads(l)
 for s in c['引文']:
  if s['定位'] and (s['文字'] or s['狀態']=='圖表待核對'):
   d[s['書名']].setdefault(c['id'],[c['檔案路徑'],s['定位'],s['起行'],s['篇名'],s['狀態']])
assert len(d)==30
out=[];used=set()
def pick(b):
 i=r.choice(sorted(set(d[b])-used));used.add(i);out.append([b,i,*d[b][i]])
for b in sorted(d,key=lambda b:len(d[b])):
 for _ in range(3):pick(b)
for b in r.choices(sorted(d),weights=[len(d[b]) for b in sorted(d)],k=10):pick(b)
with open('docs/階段3百卡抽樣.tsv','w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n');w.writerow('書名 卡片ID 路徑 定位 起行 篇名 狀態'.split());w.writerows(sorted(out))
print(len(used),len(d))
