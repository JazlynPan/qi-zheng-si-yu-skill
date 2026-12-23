"""依序傳入第六輪 TSV、命學、袖裡璇璣、御定五星精義及天星選擇秘旨 PDF。"""
import csv,sys,hashlib,fitz
from pathlib import Path
D=Path(__file__).resolve().parents[1]/'docs'
O=D/'階段2全庫'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
    with p.open() as f:return list(csv.reader(f,delimiter='\t'))[1:]
src=Path(sys.argv[1])
assert digest(src)=='b6a12ea80ef04f9a4dfab38b7779b34150d31b1cde430a1943fdc9e4b4ae32fb'
ledger={r[1]:r[5] for s in (D/'來源清單.md').read_text().splitlines() if s.startswith('|') and len(r:=s.split('|'))>=6}
docs={}
for book,path in zip(['七政四餘命學','司臺曆數袖裡璇璣','御定五星精義','天星選擇秘旨'],sys.argv[2:],strict=True):
    assert digest(Path(path))==ledger[book]
    docs[book]=fitz.open(path)
checks={
'果老馬.md':(10,'果老马(官禄)','條名限官祿，命宮未證'),
'果老驛.md':(10,'果老驿(官禄)','條名限官祿，命宮未證'),
'天盤通加圖定局.md':(14,'遇吉星多逢凶化吉，遇凶星多一世磨难','圖後短句可獨立取用'),
'地盤通關圖定局.md':(15,'遇吉星者一生吉利，遇凶星者一世迍邅','圖後短句可獨立取用'),
'量天尺.md':(7,'上表旧名量天尺','第7頁有注'),
'擎天地遊圖.md':(119,'天擎，防有刑克，喜神可解','另有明文，未裁決圖題')}
rows=[]
for a,b in zip(read(O/'圖文分界.tsv'),read(src),strict=True):
    assert a[:6]==b[:6] and len(b)==11
    note='待獨立核對'
    if a[2] in checks and a[0] in docs:
        page,t,note=checks[a[2]]
        assert t in ''.join(docs[a[0]][page-1].get_text().split())
    if a[0]=='天星選擇秘旨':
        assert all('光绪' not in docs[a[0]][i].get_text() for i in range(46,51))
        note='正文為圖像，年號待查'
    rows.append(a[:6]+[a[7],b[6],b[8],note])
assert len(rows)==211
with (O/'第六輪分流.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow('書名 引頁 卡名 起行 迄行 欄位 整卡待決 外部定位 外部判定 本庫查核'.split())
    w.writerows(rows)
