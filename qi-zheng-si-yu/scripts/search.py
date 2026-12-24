"""離線查詢。先依 requirements.txt 安裝 OpenCC。"""
import argparse,json,re
from pathlib import Path
from opencc import OpenCC
root=Path(__file__).resolve().parents[1]
cc=OpenCC('t2s')
pairs=[]
for line in (root/'references/variants.md').read_text().splitlines():
    if line.startswith('|') and '](../knowledge/' in line:
        x,y=line.split('|')[1:3]
        if '「' in y:
            x,y=re.findall('「([^」]+)」',y)[0],line.split('|')[3].split('／')[0]
        for phrase in y.split('／'):
            pairs.append((cc.convert(phrase),cc.convert(x)))
from functools import lru_cache
@lru_cache(maxsize=150000)
def norm(s):
    s=cc.convert(s)
    for a,b in pairs:
        s=s.replace(a,b)
    return re.sub(r'\W','',s)
def load(other=False):
    for line in (root/'index/cards.jsonl').open():
        c=json.loads(line)
        if c['重複於'] or c['狀態']=='待我決定' or (not other and c['適用範圍']!='七政四餘'):
            continue
        title=norm(c['標題'])
        for s in c['引文']:
            if s['定位'] and (s['文字'] or s['狀態']=='圖表待核對'):
                yield c,title,s,norm(s['文字']),norm(s['書名']+s['篇名'])
def search(query,data,limit=10):
    q=norm(query)
    if not q:
        return []
    books=[norm(x) for x in re.findall('《([^》]+)》',query)]
    if books:
        q=norm(re.sub("《[^》]+》","",query)) or q
    grams={q[i:i+2] for i in range(len(q)-1)}
    best={}
    for c,title,s,t,h in data:
        if books and not any(b in norm(s['書名']) for b in books):
            continue
        exact=q in title or q in t or q in h
        if not exact and len(q)<4:
            continue
        score=100*(q==title)+40*(q in title)+20*exact
        score+=sum(2*(g in title)+3*(g in t)+(g in h) for g in grams)
        if not score:
            continue
        k=c['id']
        if k not in best or best[k][0]<score:
            best[k]=(score,c,[s])
        elif best[k][0]==score:
            best[k][2].append(s)
    out=[]
    for _,c,ss in sorted(best.values(),key=lambda a:-a[0])[:limit]:
        r={k:c[k] for k in ('id','標題','檔案路徑','狀態','鄰句')}
        matched_books = {s['書名'] for s in ss}
        r['鄰句'] = [n for n in r['鄰句'] if n['書名'] in matched_books]
        r['出處']=[s['書名']+' '+s['定位'] for s in ss]
        # 同一張卡可能收錄同書多處。排序最高的引文不可代表全卡。
        sources = [s['書名']+' '+s['定位'] for s in c['引文']
                   if s['書名'] in matched_books and s['定位'] and s['文字']]
        r['同書其他可搜尋出處'] = list(dict.fromkeys(x for x in sources if x not in r['出處']))
        r['核心概念']='原文未提及'
        for s in ss:
            if s['文字'] and s['欄位']=='核心概念':
                r['核心概念']=s['文字'].split('。')[0]
                break
        if all(not s['文字'] for s in ss):
            r['說明']='此卡原文為圖表，內容未提取'
        elif c['狀態']=='多書同文':
            r['說明']='各書皆載，須對照各段出處'
        if (root/c['檔案路徑']).stat().st_size>6000:
            r['命中段落']=[p for s in ss for p in s['文字'].splitlines() if q in norm(p)]
        out.append(r)
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('query', nargs='?')
    p.add_argument('--topic', choices=['原10','進04','進05','進07'])
    p.add_argument('--other',action='store_true')
    p.add_argument('--limit',type=int,default=10)
    a=p.parse_args()
    if a.topic:
        for line in (root/'index/topics.jsonl').open():
            topic=json.loads(line)
            if topic['題號']==a.topic:
                print(json.dumps(topic,ensure_ascii=False))
                break
        raise SystemExit
    if not a.query:
        p.error('請輸入關鍵詞或指定 --topic')
    for r in search(a.query,load(a.other),a.limit):
        print(json.dumps(r,ensure_ascii=False))
