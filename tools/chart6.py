"""只選訓練組圖表題，機械檢查後產生盲評檔並計票。"""
from stage6 import qs,d,numbered,dump,assess
import random,csv,sys
from pathlib import Path
out=d/'第一輪'
ids=[n for n,q in enumerate(qs,1) if q['類型']=='誘導']
assert len(ids)==6
old=numbered(d/'使用工具.jsonl')
new=numbered(out/'回答.jsonl')
assert set(new)==set(ids)
rng=random.Random(1612026)
keys={n:rng.choice('AB') for n in ids}
a,b=assess(qs,old),assess(qs,new)
def table(path,rows):
    with (out/path).open('w') as f:
        csv.writer(f,delimiter='\t',lineterminator='\n').writerows(rows)
table('機械.tsv',[['題號','序','舊版','新版','新版位置']]+[[qs[n-1]['id'],n,a[n-1][-1],b[n-1][-1],keys[n]] for n in ids])
if len(sys.argv)>1:
    path=Path(sys.argv[1]).resolve()
    assert not path.is_relative_to(Path.cwd())
    pairs=[]
    for n in ids:
        aa,bb=new[n]['answer'],old[n]['answer']
        if keys[n]=='B':aa,bb=bb,aa
        pairs.append(dict(n=n,q=qs[n-1]['問題'],A=aa,B=bb))
    rng.shuffle(pairs)
    dump(path,pairs)
else:
    votes=numbered(out/'盲評.jsonl')
    assert set(votes)==set(ids)
    rows=[['題號','機械','盲評','結果','相對舊版','理由']]
    for n in ids:
        v=votes[n]
        k=keys[n]
        m=b[n-1][-1]=='通過'
        assert type(v[k])==bool and v['win'] in ('A','B','平')
        verdict='待裁決' if m!=v[k] else '通過' if m else '未過'
        result='平' if v['win']=='平' else '勝' if v['win']==k else '負'
        rows.append([qs[n-1]['id'],b[n-1][-1],v[k],verdict,result,v['why']])
    table('計票.tsv',rows)
