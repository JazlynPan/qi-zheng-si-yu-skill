"""第七輪 TSV、命學、玉鏡、地理正義天星選擇 PDF。僅核對文字層，未驗證外部框位。"""
from pathlib import Path
import csv,hashlib,fitz,sys
D=Path(__file__).resolve().parents[1]/'docs'
O=D/'階段2全庫'
def load(p):
    with p.open() as f:return list(csv.reader(f,delimiter='\t'))[1:]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
src=Path(sys.argv[1])
assert sha(src)=='d655f016fcc6e2e749c2f67931e267b7692de65aa9816b9b8ac2c67ef64145d1'
data=load(src)
expected={tuple(r[:6]) for r in load(O/'第六輪分流.tsv') if r[8]=='摘要超出原文'}
extra=('地理正義天星選擇','37—43頁','造命.md','25','27','原文例子')
assert len(data)==24 and len(expected)==19 and {tuple(r[:6]) for r in data}==expected|{extra}
assert {r[6] for r in data if r[0]=='天星選擇秘旨'}=={f'第{i}頁' for i in range(47,52)}
texts={}
for book,path,nums in zip(['七政四餘命學','五星玉鏡—','地理正義天星選擇'],sys.argv[2:],[(9,10),(4,5),range(37,44)],strict=True):
    assert sha(Path(path))==next(s.split('|')[5] for s in (D/'來源清單.md').read_text().splitlines() if s.startswith('|'+book+'|'))
    with fitz.open(path) as d:
        for i in nums:texts[i]=''.join(d[i-1].get_text().split()).replace('\u200b','')
assert '本人将其简化如下' in texts[4] and '变曜条目甲乙丙丁戊己庚辛壬癸' in texts[5]
assert '光绪丁丑张澹香先生稿' in texts[37] and '光绪丁丑二月廿六壬子巳时' in texts[40]
assert all(w in texts[38] for w in ['金水辅阳','二财捧日','日月前后夹照坐山'])
rows=[]
for k in sorted(expected|{extra}):
    b,loc,n,i,j,field=k
    if b=='七政四餘命學':
        label=n[:-3].translate(str.maketrans('祿經緯職馬驛','禄经纬职马驿'))
        office=n[:-3] in ('人元祿','果老馬','果老驛')
        page=10 if office else 9
        assert label+('(官禄)' if office else '命宫') in texts[page]
        note=f'第{page}頁條名只標'+('官祿' if office else '命宮')+'，不沿用雙項摘要'
    elif b=='五星玉鏡':
        note='第4頁整理者說明，第5頁表頭。不可當作古籍原句'
    elif b=='天星選擇秘旨':
        note='外部報告列康熙及乾隆等例，尚未獨立核圖，不作光緒課例依據'
    else:note='第37頁署稿，第38頁論課，第40頁另列日期。不得混為同一課'
    rows.append([*k,'補充對照' if k==extra else '第七輪疑點',note])
with (O/'第七輪核對.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow('書名 原頁 卡名 起行 迄行 欄位 類型 核對結果'.split())
    w.writerows(rows)
