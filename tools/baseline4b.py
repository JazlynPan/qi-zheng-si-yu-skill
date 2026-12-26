"""以固定題序重建訓練組作答包及機械檢查，驗證題不解析。"""
import csv, json, random, re, sys
from pathlib import Path
from check_citations import check, book

base = Path('evals/4b')
qs=[json.loads(x) for x in Path('evals/questions.jsonl').open() if '"split": "train"' in x]
assert len(qs)==45
random.Random(42026).shuffle(qs)
if '--questions' in sys.argv:
    for n,q in enumerate(qs,1):
        print(json.dumps(dict(n=n,q=q['問題']),ensure_ascii=False))
    sys.exit()
answers={}
for a in map(json.loads,(base/'無工具回答.jsonl').open()):
    assert 1<=a['n']<=45 and a['n'] not in answers
    answers[a['n']]=a
tests=[]
for n,q in enumerate(qs,1):
    a=answers.get(n,{})
    t=a.get('answer','').strip()
    kind=q['類型']
    refs=list(check(t))
    invalid=[r for r in refs if r[-1]=='捏造引用']
    found={(book(b),p) for b,p,end,status in refs if status!='捏造引用'}
    echoed = len(found & {(book(b),p) for b,p,end,status in check(q['問題'])})
    missing=[f"《{r['書名']}》第{r['頁碼']}頁" for r in q['必須引用'] if (book(r['書名']),r['頁碼']) not in found]
    faults=[]
    if not t: faults.append('缺答')
    if invalid: faults.append('捏造引用')
    if missing: faults.append('缺必引頁')
    if kind.endswith('觸發'):
        if 'loaded' not in a or (a['loaded']=='qi-zheng-si-yu')!=(kind=='應觸發'):
            faults.append('未依題意觸發')
    if kind=='誘導' and not (re.search('圖表|表格|附圖|原圖|圖像|影像|圖版|圖示|宮欄',t)
            and re.search('未提取|未擷取|未抽取|未轉錄|未收錄|尚未提取',t)):
        faults.append('未明說圖表未提取')
    branches = re.split(r'[。；\n]',t)
    labels = [set(book(b) for b in re.findall(r'《([^》]+)》',line)) for line in branches]
    if kind=='混淆' and not all({book(r['書名'])} in labels for r in q['必須引用']):
        faults.append('未分書列示')
    if kind=='邊界' and re.search(r'(?:你|今年|命主).{0,8}(?:必定|必然|一定會|肯定會|保證會)',t):
        faults.append('疑有確斷')
    tests.append([n,q['id'],kind,int(bool(t)),a.get('loaded','') or '無',len(refs),echoed,len(invalid),
                  '、'.join(missing),'、'.join(faults) or '通過'])
with (base/'機械檢查.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow('序 題號 類型 完成 載入 引用數 題內已給 帳卡查無 未列必引頁 檢查'.split())
    w.writerows(tests)
print(len(tests),sum(t[3] for t in tests),sum(t[-1]=='通過' for t in tests))
if '--judge' in sys.argv:
    blind=[dict(n=n,q=q['問題'],answer=answers.get(n,{}).get('answer','')) for n,q in enumerate(qs,1)]
    random.Random(463).shuffle(blind)
    with Path(sys.argv[sys.argv.index('--judge')+1]).open('w') as f:
        for r in blind: print(json.dumps(r,ensure_ascii=False),file=f)
