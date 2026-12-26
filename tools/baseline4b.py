"""以固定題序重建訓練組作答包及機械檢查，驗證題不解析。"""
import csv, json, random, re, sys
from pathlib import Path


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
from score_answers import assess
tests=assess(qs,answers)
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
