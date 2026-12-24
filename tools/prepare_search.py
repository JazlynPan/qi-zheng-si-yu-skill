"""離線建立字與雙字倒排表，指向 cards.jsonl 的位元組位置。"""
import sys,sqlite3,json,zlib,struct,hashlib
from collections import defaultdict
from pathlib import Path
sys.path.insert(0,'qi-zheng-si-yu/scripts')
from search import root,norm
base=root/'index'
tmp=base/'search.tmp'
tmp.unlink(missing_ok=True)
db=sqlite3.connect(tmp)
db.executescript('create table postings(term text primary key, offsets blob) without rowid; create table meta(key text primary key, value text);')
db.execute('create table normalized(pos integer primary key, body blob)')
post=defaultdict(list)
with (base/'cards.jsonl').open('rb') as f:
    while True:
        offset=f.tell()
        line=f.readline()
        if not line:break
        c=json.loads(line)
        if c['重複於'] or c['狀態']=='待我決定':continue
        words=set()
        for s in c['引文']:
            if not s['定位'] or not (s['文字'] or s['狀態']=='圖表待核對'):continue
            for a in [c['標題'],s['文字'],s['書名']+s['篇名']]:
                t=norm(a)
                words.update(t)
                words.update(t[i:i+2] for i in range(len(t)-1))
        fields=[c['標題']]
        for s in c['引文']:
            fields.extend([s['文字'],s['書名']+s['篇名']])
        db.execute('insert into normalized values (?,?)',(offset,zlib.compress(json.dumps(list(map(norm,fields)),ensure_ascii=False).encode())))
        for w in words:post[w].append(offset)
for w in sorted(post):
    v=post[w]
    db.execute('insert into postings values (?,?)',(w,zlib.compress(struct.pack('<%dI'%len(v),*v))))
for p in [base/'cards.jsonl',root/'references/variants.md']:
    db.execute('insert into meta values (?,?)',(p.name,hashlib.sha256(p.read_bytes()).hexdigest()))
db.commit()
db.close()
tmp.replace(base/'search.sqlite')
