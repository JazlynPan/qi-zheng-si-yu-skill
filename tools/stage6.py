"""階段六訓練題。提供機械計票與匿名隨機順序，驗證組不解析。"""
import csv,json,random,sys
from pathlib import Path
from score_answers import assess

d=Path('evals/6')
def training(p):
    return [json.loads(l) for l in Path(p).open() if '"split": "train"' in l]
def read(p):
    return list(map(json.loads,Path(p).open()))
def numbered(p):
    rows=read(p)
    assert len(set(r['n'] for r in rows))==len(rows)
    return {r['n']:r for r in rows}
def dump(p,rows):
    Path(p).write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows))
def table(name,header,rows):
    with (d/name).open('w') as f:
        w=csv.writer(f,delimiter='\t',lineterminator='\n')
        w.writerow(header.split())
        w.writerows(rows)

qs=training('evals/questions.jsonl')
random.Random(42026).shuffle(qs)
assert len(qs)==45
for row in training('evals/盤面/評分依據.jsonl'):
    t=next(x for x in read('evals/盤面/題面.jsonl') if x['id']==row['id'])
    qs.append(dict(id=row['id'],類型='盤面',問題='以下盤面節錄已確認，未列資料無法再補。'+'。'.join(list(t.values())[1:]),
                必須引用=[dict(書名=row['書名'],頁碼=row['實頁'])]))
assert len(qs)==48
def run(folder):
    a=numbered('evals/4b/無工具回答.jsonl')
    plates=numbered(d/'盤面無工具.jsonl')
    assert set(plates)<=set(range(46,49))
    a.update(plates)
    b=numbered(d/'使用工具.jsonl')
    assert set(b)<=set(range(1,49))
    base,new=assess(qs,a),assess(qs,b)
    prev=list(csv.reader(open('evals/4b/機械檢查.tsv'),delimiter='\t'))
    assert [list(map(str,r)) for r in base[:45]]==prev[1:]
    table('機械檢查.tsv','組別 '+' '.join(prev[0]),[[k,*r] for k,rows in [('無',base),('有',new)] for r in rows])
    seed=random.Random(6202612)
    pairs=[]
    keys=[]
    for n,q in enumerate(qs,1):
        ans=[x.get(n,{}).get('answer','') for x in (a,b)]
        swap=seed.randrange(2)
        if swap:ans.reverse()
        pairs.append(dict(n=n,q=q['問題'],A=ans[0],B=ans[1]))
        keys.append([n,'A' if swap else 'B'])
    seed.shuffle(pairs)
    table('順序.tsv','序 有工具',keys)
    assert not folder.resolve().is_relative_to(Path.cwd())
    dump(folder/'pair.jsonl',pairs)
    for r in [base,new]:print(len(r),sum(x[3] for x in r),sum(x[-1]=='通過' for x in r))
if __name__=='__main__':run(Path(sys.argv[1]))
