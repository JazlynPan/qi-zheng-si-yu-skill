import csv,json,hashlib,subprocess
from pathlib import Path
from collections import Counter
d=Path('docs/階段3協作')
src=d/'39_同批追查與34列補查.tsv'
assert hashlib.sha256(src.read_bytes()).hexdigest()=='3f338173e23461bf7a4898736bde6f5c93812cc8a64f67b63209d557f58666b7'
rows=list(csv.reader(src.open(),delimiter='\t'))[1:]
assert len(rows)==210 and all(len(r)==13 for r in rows)
cs=list(map(json.loads,subprocess.check_output(['git','show','0cabca45:qi-zheng-si-yu/index/cards.jsonl']).splitlines()))
cards={k:c for c in cs for k in [c['id'],Path(c['檔案路徑']).name]}
import concurrent.futures
names={cards[r[3]]['檔案路徑'] for r in list(csv.reader(open('docs/階段3協作/39_同批追查與34列補查.tsv'),delimiter='\t'))[1:] if r[3]}
def trace(n):
 b=subprocess.check_output(['git','blame','--line-porcelain','0cabca45','--','qi-zheng-si-yu/'+n]).decode()
 return n,re.findall('^([a-f0-9]{40}) [0-9]+ [0-9]+',b,re.M)
with concurrent.futures.ThreadPoolExecutor(4) as pool:
 data=dict(pool.map(trace,sorted(names)))
texts={n:subprocess.check_output(['git','show','0cabca45:qi-zheng-si-yu/'+n]).decode().splitlines() for n in names}
counts=Counter()
source={}
with (d/'39本機核對.tsv').open('w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n')
 w.writerow(['資料序號','類別','卡片ID','檔名','行','正文行提交','比對原項','摘要'])
 for j,r in enumerate(rows,1):
  if '34列' in r[0]:continue
  c=cards[r[3]]
  n=c['檔案路徑']
  assert len(data[n])==len(texts[n])
  i=int(r[4])+(0 if r[3].endswith('.md') else 2)
  line=texts[n][i-1]
  sha=data[n][i-1]
  key=r[1].removeprefix('同')
  if j<=5:source[key]=sha
  state='原項' if j<=5 else '無正文' if not line or line.startswith(('##','原文未提及')) or line in ['無','原文以圖表呈現'] else '同提交' if sha==source[key] else '不同提交'
  counts[state]+=1
  w.writerow([j,r[1],c['id'],Path(n).name,i,sha[:8],state,line[:45]])
print(counts)
with (d/'39司臺命身度.tsv').open('w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n')
 w.writerow(['卡片ID','標題','書名','篇名','定位','起行','原段'])
 for c in cs:
  for s in c['引文']:
   if s['書名']=='司臺曆數袖裡璇璣' and all(t in s['文字'] for t in ['命度','身度']):
    w.writerow([c['id'],c['標題'],s['書名'],s['篇名'],s['定位'],s['起行'],s['文字'].replace('\n','\\n')])
