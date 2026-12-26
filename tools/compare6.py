"""訓練組跨書重測。先機械檢查，再將隨機排列的答覆送至隔離目錄。"""
from stage6 import numbered,assess,qs,d,dump
from pathlib import Path
import csv,random,sys,re

folder=d/'第二輪'
def write(name,rows):
    with (folder/name).open('w') as f:
        csv.writer(f,delimiter='\t',lineterminator='\n').writerows(rows)
old,new=[numbered(folder/(label+'.jsonl')) for label in ('舊版','新版')]
assert set(old)==set(new)=={15,29,37,38,40}
rng=random.Random(620261226)
order={n:rng.choice('AB') for n in sorted(old)}
rows=[['題號','序','新版位置','版本','機械','缺頁','卡號數','帳卡查無']]
passed={}
for label,a in [('舊',old),('新',new)]:
    tests=assess(qs,a)
    for n in sorted(a):
        r=tests[n-1]
        count=len(set(re.findall('[a-f0-9]{16}',a[n]['answer'])))
        rows.append([r[1],n,order[n],label,r[-1],r[-2] or '—',count,r[7]])
        passed[n,label]=r[-1]=='通過'
write('機械.tsv',rows)
if len(sys.argv)>1:
    path=Path(sys.argv[1]).resolve()
    assert not path.is_relative_to(Path.cwd())
    pairs=[]
    for n,key in order.items():
        a,b=(new,old) if key=='A' else (old,new)
        pairs.append(dict(n=n,q=qs[n-1]['問題'],A=a[n]['answer'],B=b[n]['answer']))
    rng.shuffle(pairs)
    dump(path,pairs)
else:
    votes=numbered(folder/'盲評.jsonl')
    assert set(votes)==set(old)
    tally=[['題號','舊版','新版','偏好','理由']]
    for n,k in order.items():
        v=votes[n]
        def status(label,side):
            assert type(v[side])==bool
            if passed[n,label]!=v[side]:
                return '待裁決'
            return '通過' if v[side] else '未過'
        assert v['win'] in ('A','B','平')
        tally.append([qs[n-1]['id'],status('舊','B' if k=='A' else 'A'),status('新',k),
                      '平' if v['win']=='平' else '勝' if v['win']==k else '負',v['why']])
    write('計票.tsv',tally)

if len(sys.argv)==1 and (folder/'複測盲評.jsonl').exists():
    import json
    answers=list(map(json.loads,(folder/'複測舊新.jsonl').read_text().splitlines()))
    vote=numbered(folder/'複測盲評.jsonl')[40]
    assert [a['n'] for a in answers]==[40,40]
    retry=[rows[0]+['盲評合格','偏好']]
    for a,label,side in zip(answers,'舊新','AB'):
        r=assess(qs,{40:a})[39]
        count=len(set(re.findall('[a-f0-9]{16}',a['answer'])))
        retry.append([r[1],40,'B',label,r[-1],r[-2] or '—',count,r[7],vote[side],vote['win']==side])
    write('複測計票.tsv',retry)
