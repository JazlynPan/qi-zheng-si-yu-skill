"""公開觸發測試。prepare 產生隔離題檔，score 按凍結的題序與答覆計票。"""
import argparse, csv, hashlib, json, random
from pathlib import Path

p=argparse.ArgumentParser()
p.add_argument('action',choices=['prepare','score'])
p.add_argument('directory',type=Path)
p.add_argument('--phase6',action='store_true',help='另存階段六觸發測試')
a=p.parse_args()
root=Path(__file__).resolve().parents[1]
folder=root/'evals/5'
output=root/'evals/6/觸發' if a.phase6 else folder
if a.directory.resolve().is_relative_to(root):
    p.error('題檔必須在倉庫之外')
with (folder/'觸發請求.tsv').open() as f:
    items=list(csv.DictReader(f,delimiter='\t'))
meta=(root/'qi-zheng-si-yu/SKILL.md').read_text().split('---')[1]
info=dict(line.split(': ',1) for line in meta.strip().splitlines())
choices=json.loads((folder/'相鄰占位.json').read_text())['候選']
choices[info['name']]=info['description']
if len(items)!=10 or len({item['編號'] for item in items})!=10:
    raise ValueError('題號或題數異常')
out=[]
for n in range(1,4):
    rnd=random.Random(20261226+n)
    order=rnd.sample(items,len(items))
    data={'候選':dict(rnd.sample(list(choices.items()),len(choices))),
          '請求':[row['請求'] for row in order]}
    b=(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode()
    path=a.directory/str(n)
    if a.action=='prepare':
        path.mkdir(parents=True,exist_ok=True)
        (path/'q.json').write_bytes(b)
        continue
    if (path/'q.json').read_bytes()!=b:
        raise ValueError('實跑題檔與指定版本不同')
    result=json.loads((output/'原答'/f'{n}.json').read_text())
    if result['sha256']!=hashlib.sha256(b).hexdigest():
        raise ValueError('題檔版本不符')
    ans=result['answers']
    if len(ans)>len(items):
        raise ValueError('回答溢出')
    for i,row in enumerate(order):
        predicted=ans[i] if i<len(ans) else ''
        target=row['目標']
        out.append([n,row['編號'],row['類型'],target,predicted,int(predicted==target)])
if out:
    with (output/'計票.tsv').open('w') as f:
        w=csv.writer(f,delimiter='\t',lineterminator='\n')
        w.writerow(['次序','題號','類型','目標','實際','通過'])
        w.writerows(sorted(out))
    for n in range(1,4):
        rows=[r for r in out if r[0]==n]
        print(n,len(rows),sum(bool(r[4]) for r in rows),sum(r[-1] for r in rows))
