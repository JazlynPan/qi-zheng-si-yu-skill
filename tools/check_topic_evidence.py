"""四題候選逐句核對現有可搜尋片段，結果供後續建立索引。"""
import csv,json,re
from pathlib import Path
from opencc import OpenCC
cc=OpenCC('t2s')
def norm(t):return re.sub(r'[^\w]', '', cc.convert(t))
cards={x['id']:x for x in map(json.loads,Path('qi-zheng-si-yu/index/cards.jsonl').open())}
with Path('docs/階段3四題取證回覆.tsv').open() as f, Path('docs/階段3四題引用核對.tsv').open('w') as o:
 w=csv.writer(o,delimiter='\t',lineterminator='\n');w.writerow(['題號','分支','卡片ID','書名','實頁或段號','檢查結果'])
 for r in csv.DictReader(f,delimiter='\t'):
  c=cards.get(r['卡片ID']); q=norm(r['最短原句']); seg=[] if not c else [s for s in c['引文'] if s['書名']==r['書名'] and s['文字'] and s['定位']]
  match=[s for s in seg if q and q in norm(s['文字'])]
  result='完整原句見可搜尋片段' if match else ('有卡段但原句未完整對上' if seg else ('無可搜尋卡段' if c else '無卡片ID'))
  w.writerow([r[k] for k in ['題號','分支','卡片ID','書名','實頁或段號']]+[result])
