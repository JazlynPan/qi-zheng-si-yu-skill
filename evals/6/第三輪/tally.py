"""依已保存的盲評重算偏好，不修改封存答卷。"""
from pathlib import Path
import csv,json,collections
d=Path(__file__).resolve().parent
v={r[0]:r[1:] for r in csv.reader((d/'盲評.tsv').open(),delimiter='\t')}
answers=list(map(json.loads,(d/'實測.jsonl').open()))
assert len(v)==len(answers)==16
with (d/'計票.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow(['題號','新舊偏好','理由','使用張數','卡號無對應','具名書頁無對應'])
    for a in answers:
        k=a['id']
        choice,why=v[k]
        assert choice in ('A','B','平')
        w.writerow([k,'平' if choice=='平' else '勝' if choice==a['候選'] else '負',why,a['用卡數'],len(a['查無卡號']),len(a['未對回'])])
print(collections.Counter(x[1] for x in list(csv.reader((d/'計票.tsv').open(),delimiter='\t'))[1:]))
