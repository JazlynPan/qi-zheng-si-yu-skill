"""階段3初檢與訓練查詢。"""
import re,sys,json
from pathlib import Path
s=Path('qi-zheng-si-yu')
sys.path.insert(0,str(s/'scripts'))
from search import load,search
ids=set()
errors=[]
for line in (s/'index/cards.jsonl').open():
    c=json.loads(line)
    path=s/c['檔案路徑']
    text=path.read_text()
    if (c['id'] in ids or path.stem!=c['標題'] or text.splitlines()[0]!='#七政四餘'
        or re.findall('^## (.+)$',text,re.M)!=['核心概念','使用規則','操作步驟','原文例子']
        or not c['引文'] or not all(i['書名'] and i['定位'] for i in c['引文'] if i['文字'])):
        errors.append(path.name)
    ids.add(c['id'])
print(len(ids),len(errors),errors[:5],flush=True)
data=list(load())
assert search('太阴退神',data)==search('太陰退神',data)
def match(ref,source):
    b,p=source.rsplit(' ',1)
    if b!=ref['書名'] or '頁' not in p:
        return False
    for a,z in re.findall(r'(\d+)(?:[—–至-](\d+))?',p):
        if int(a)<=int(ref['頁碼'])<=int(z or a):
            return True
    return False
for line in Path('evals/questions.jsonl').read_text().splitlines():
    if '"split": "train"' not in line:
        continue
    q=json.loads(line)
    if q['類型']=='查詢':
        result=search(q['問題'],data)
        print(q['id'],next((j for j,r in enumerate(result,1) if any(match(a,b) for a in q['必須引用'] for b in r['出處'])),0))
