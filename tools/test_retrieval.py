import csv,json,sys,re,time,statistics
from pathlib import Path
sys.path.insert(0,'qi-zheng-si-yu/scripts')
from search import search
D=Path('docs/階段3協作')
def matches(s,a):
    b,p=s.rsplit(' ',1)
    return b==a['書名'] and '頁' in p and any(int(x)<=a['頁碼']<=int(y or x) for x,y in re.findall(r'(\d+)(?:[—–至-](\d+))?',p))
tests=[]
for line in Path('evals/questions.jsonl').read_text().splitlines():
    if '"split": "train"' not in line:continue
    q=json.loads(line)
    if q['類型']=='查詢':tests.append((q['id'],q['問題'],q['必須引用'],None))
for r in csv.DictReader((D/'36_公開搜尋測試_補齊欄位.tsv').open(),delimiter='\t'):
    tests.append((r['題號'],r['原始查詢'],[],re.search('[a-f0-9]{16}',r['預期ID命中判定'])))
times=[]
with (D/'倒排查詢.tsv').open('w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n')
 w.writerow(['題號','問句','名次','首十ID'])
 for key,q,refs,target in tests:
    start=time.perf_counter()
    a=search(q)
    times.append(time.perf_counter()-start)
    rank=next((i for i,r in enumerate(a,1) if (target and r['id']==target[0]) or any(matches(s,ref) for ref in refs for s in r['出處'])),0) if target or refs else '未指定'
    w.writerow([key,q,rank,','.join(r['id'] for r in a)])
    if rank!='未指定':print(key,rank)
print('秒',statistics.median(times),max(times))
