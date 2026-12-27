"""只計分已鎖定的作答。從倉庫根目錄執行，--pairs 指定倉庫外匿名工作目錄。"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import random
import re
from score_answers import assess
from check_citations import check, book

D = Path('evals/6/正式驗收')
versions = {'初版':'531ba3d2','候選':'ee0ea2b9','無工具':'無工具'}
def read(path):
    return [json.loads(t) for t in Path(path).read_text().splitlines()]

def table(file, header, rows):
    with (D/file).open('w') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(header.split())
        w.writerows(rows)

def tsv(path):
    with Path(path).open() as f:
        return list(csv.DictReader(f, delimiter='\t'))

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

locks = {r['項目']:r['版本或SHA256'] for r in tsv(D/'鎖定.tsv')}
for path,sha in locks.items():
    if '/' in path:
        assert digest(path)==sha
qs = [q for q in read('evals/questions.jsonl') if q['split']=='validation']
charts = {q['id']:q for q in read('evals/盤面/題面.jsonl')}
for q in read('evals/盤面/評分依據.jsonl'):
    if q['split']=='validation':
        qs.append(dict(id=q['id'],類型='盤面',問題='盤面節錄已確認。'+'。'.join(list(charts[q['id']].values())[1:]),
                       必須引用=[dict(書名=q['書名'],頁碼=q['實頁'])]))
assert len(qs)==len({q['id'] for q in qs})==32

def score(folder):
    rng = random.Random(624913)
    raw,tests,rows,keys = {},{},{},[]
    for label in versions:
        data=read(D/(label+'.jsonl'))
        byid={r['id']:r for r in data}
        assert len(data)==len(byid) and set(byid)<=set(q['id'] for q in qs)
        raw[label]={i:byid.get(q['id'],{}) for i,q in enumerate(qs,1)}
        tests[label]=assess(qs,raw[label])
    table('機械檢查.tsv','組別 序 題號 類型 完成 載入 引用數 題內已給 帳卡查無 未列必引頁 檢查',
          [[label,*t] for label in versions for t in tests[label]])
    for label in ('初版','無工具'):
        pairs=[]
        for n,q in enumerate(qs,1):
            a,b=[raw[k][n].get('answer','') for k in (label,'候選')]
            side=rng.choice('AB')
            if side=='A':
                a,b=b,a
            keys.append([label,n,q['id'],side])
            pairs.append(dict(n=n,q=q['問題'],A=a,B=b))
        rng.shuffle(pairs)
        if folder:
            assert not folder.resolve().is_relative_to(Path.cwd())
            (folder/(label+'.jsonl')).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in pairs))
    table('順序.tsv','對照 序 題號 候選位置',keys)
    return raw,tests

def triggers():
    prompts=tsv('evals/5/觸發請求.tsv')
    trials=json.loads((D/'選擇.json').read_text())
    assert len(trials)==3 and len(prompts)==10
    rows=[]
    for i,trial in enumerate(trials,1):
        for p in prompts:
            choice=trial.get(p['編號'],'缺答')
            rows.append([i,p['編號'],p['類型'],p['目標'],choice,int(choice==p['目標'])])
    table('觸發.tsv','次序 編號 類型 目標 實際 通過',rows)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--pairs',type=Path)
    args=parser.parse_args()
    triggers()
    raw,tests=score(args.pairs)
