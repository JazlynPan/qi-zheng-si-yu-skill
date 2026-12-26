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
def candidates(query):
    import sqlite3,struct,zlib,hashlib
    base=root/'index'
    if not query or not (base/'search.sqlite').exists():
        with (base/'cards.jsonl').open() as f:
            for line in f: yield line,None
        return
    db=sqlite3.connect((base/'search.sqlite').as_uri()+'?mode=ro',uri=True)
    meta=dict(db.execute('select * from meta'))
    for path in [base/'cards.jsonl',root/'references/variants.md']:
        if hashlib.sha256(path.read_bytes()).hexdigest()!=meta[path.name]:
            raise ValueError('索引版本不同，請重建')
    q=norm(re.sub('《[^》]+》','',query)) or norm(query)
    terms={q[i:i+2] for i in range(len(q)-1)} or {q}
    offsets=set()
    for term in terms:
        row=db.execute('select offsets from postings where term=?',(term,)).fetchone()
        if row:
            offsets.update(x[0] for x in struct.iter_unpack('<I',zlib.decompress(row[0])))

    with (base/'cards.jsonl').open('rb') as f:
        for pos in sorted(offsets):
            f.seek(pos)
            buf=db.execute('select body from normalized where pos=?',(pos,)).fetchone()[0]
            yield f.readline(),json.loads(zlib.decompress(buf))
    db.close()

def load(other=False,query=None):
    for line,fields in candidates(query):
        c=json.loads(line)
        if c['重複於'] or c['狀態']=='待我決定' or (not other and c['適用範圍']!='七政四餘'):
            continue
        title=fields[0] if fields else norm(c['標題'])
        for i,s in enumerate(c['引文']):
            if s['定位'] and (s['文字'] or s['狀態']=='圖表待核對'):
                if fields:
                    yield c,title,s,fields[2*i+1],fields[2*i+2]
                    continue
                yield c,title,s,norm(s['文字']),norm(s['書名']+s['篇名'])
def route(query):
    t=norm(query)
    if '罗' in t and '计' in t and '夹' in t and ('身' in t or '命' in t):
        return '進04','罗计永远相对180度夹辅穿钓'
    if '恩' in t and '忌' in t and ('同类' in t or '为恩' in t and '为忌' in t):
        return '進07','同类为恩同类为忌'
    if '朝君' in t and ('划度' in t or '煞星' in t):
        return '進05','朝君划度'
    if '庙' in t and any(g in t for g in ('旺','陷','乐宫','入庙')):
        return '原10','入庙归垣升殿'
    if '命宫' in t and any(g in t for g in ('无星','没有星','空宫')):
        return '', '本位无星'
    return '', ''

def search(query,data=None,limit=10,other=False):
    topic,extra=route(query)
    refs=set()
    if topic:
        for row in (root/'index/topics.jsonl').read_text().splitlines():
            item=json.loads(row)
            if item['題號']==topic:
                refs={(r['id'],r['書名'],r['起行']) for r in item['證據']}
    if data is None:
        data=load(other,query+extra)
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
        if not exact and not extra and len(q)<4:
            continue
        score=100*(q==title)+40*(q in title)+20*exact
        score+=sum(2*(g in title)+3*(g in t)+(g in h) for g in grams)
        if len(title)>=2 and title in q:
            score+=8
        # 僅限詢問疾厄，避免將疾厄條文排在一般命身度定義之前。
        if ('命度' in q and '身度' in q and ('疾厄' in q or '带疾' in q)
                and '先看命度身度' in t and ('带疾' in t or '疾厄' in t)):
            score+=20
        if extra=='本位无星' and extra in t:
            score+=22
        if (c['id'],s['書名'],s['起行']) in refs:
            score+=12
        if topic in ('進04','進07'):
            bridges=['罗计永远是相对','夹辅穿钓'] if '罗' in extra else ['同类为恩','同类为忌']
            if any(word in t for word in bridges):
                score+=60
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
        if topic:
            r['查證提醒']={
                '進04':'先分清相鄰夾與攔截，講義和古籍分列。',
                '進05':'同頁並列不足以判定抵消或互不影響。',
                '進07':'分書列出恩與忌，無祖本證據不得按票數定訛。',
                '原10':'區分入廟、樂宮及得時條件。'}[topic]
        r['引文起行']=[s['起行'] for s in ss]
        if '命度' in q and '身度' in q and any(s['書名']=='司臺曆數袖裡璇璣' and '先看命度身度' in norm(s['文字']) and '疾厄' in s['文字'] for s in ss):
            r['查證提醒']='此處論疾厄，命度與身度並看，未指定兩者之間的先後。'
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
            r['說明']='多書同文候選，請逐段確認出處'
        if len((root/c['檔案路徑']).read_text())>6000:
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
    for r in search(a.query,limit=a.limit,other=a.other):
        print(json.dumps(r,ensure_ascii=False))
