"""輸入第八輪 TSV、天官果老抄本、太黅、七政四餘命學 PDF。"""
import sys,csv,hashlib,fitz,re
from pathlib import Path
D=Path(__file__).resolve().parents[1]/'docs'
O=D/'階段2全庫'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
    with p.open() as f:return list(csv.reader(f,delimiter='\t'))[1:]
src=Path(sys.argv[1])
assert sha(src)=='1eb6d65fb8aba3cdc8d1d7d2f4d6c6ac80605cd925708c1daf44b7f78bb45d44'
docs={}
for book,path in zip(['天官果老抄本','太黅','七政四餘命學'],sys.argv[2:],strict=True):
    assert sha(Path(path))==next(x.split('|')[5] for x in (D/'來源清單.md').read_text().splitlines() if x.startswith('|'+book+'|'))
    docs[book]=fitz.open(path)
expected={tuple(r[:6]) for r in read(O/'圖文分界.tsv') if r[0] in ('天官果老抄本','太黅') and r[2]!='貞元大建歷.md'}
data=read(src)
assert len(data)==25 and {tuple(r[:6]) for r in data}==expected
rows=[]
def add(r,page,status,evidence,box=''):
    b,_,n,i,j,_=r[:6]
    card=D.parent/'qi-zheng-si-yu/knowledge'/n
    assert '原文以圖表呈現' in ''.join(card.read_text().splitlines()[int(i):int(j)])
    rows.append([b,n,i,page,status,evidence,box,sha(card)])
for r in data:
    b,_,n,i,j,field,actual,size,box,words,*_=r
    num=int(re.search(r'\d+',actual)[0])
    p=docs[b][num-1]
    assert size.startswith('1654x2339')
    if num==15:
        x,y,u,v=map(int,re.search(r'(\d+),(\d+),(\d+),(\d+)',box).groups())
        rect=fitz.Rect(x-2,y-2,u+2,v+2)*fitz.Matrix(.36,.36)
        found=''.join(c['c'] for block in p.get_text('rawdict',flags=0)['blocks'] for line in block['lines'] for span in line['spans'] for c in span['chars'] if (fitz.Rect(c['bbox']).tl+fitz.Rect(c['bbox']).br)/2 in rect)
        assert ''.join(found.split())==''.join(words.split()),(n,found,words)
        status='表名待核' if n in ('天貴.md','天權.md') else '圖表待核對'
        reason='同欄上下字位相符，僅表頭'
    else:
        s=''.join(p.get_text().split())
        term=''.join(words.split()).split('；')[-1]
        assert term in s,(n,term)
        if n=='天元.md':assert ''.join(words.split()).split('；')[0] in s
        status='表名待核' if n=='天元.md' else '圖表待核對'
        reason='核對本行及表內注，不擷取格值'
    add(r,num,status,reason,box)
for r in read(O/'圖文分界.tsv'):
    if r[0]!='七政四餘命學' or r[1]!='11—12頁':continue
    num=11 if r[2]=='月廉.md' else 12
    term=r[2][:-3].translate(str.maketrans('殺難','杀难'))
    assert term+'：' in ''.join(docs[r[0]][num-1].get_text().split())
    add(r,num,'圖表待核對','月建吉凶星起例，僅表名')
assert len(rows)==32
with (O/'第八輪表格核對.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow('書名 卡名 起行 PDF頁 狀態 核對依據 外部框位200dpi 卡片SHA256'.split())
    w.writerows(rows)
