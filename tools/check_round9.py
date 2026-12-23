"""傳入分享頁 TSV、三臺、司臺、命學、地理正義、御定 PDF。只使用本庫 PDF 證據。"""
from pathlib import Path
import hashlib,csv,sys,fitz
D=Path(__file__).resolve().parents[1]/'docs'
O=D/'階段2全庫'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
    with p.open() as f:return list(csv.reader(f,delimiter='\t'))[1:]
books=['三臺星平命書正宗','司臺曆數袖裡璇璣','七政四餘命學','地理正義天星選擇','御定五星精義']
pages={}
for book,path,nums in zip(books,sys.argv[2:],[(103,104,113),(109,110,150),(5,6,12),(43,56,57,59),(7,119)],strict=True):
    assert sha(Path(path))==next(x.split('|')[5] for x in (D/'來源清單.md').read_text().splitlines() if x.startswith('|'+book+'|'))
    with fitz.open(path) as d:
        for i in nums:pages[i]=''.join(d[i-1].get_text().split())
a=read(Path(sys.argv[1]))
queue=read(O/'第六輪分流.tsv')
assert len(a)==12 and {tuple(r[:6]) for r in a}=={tuple(r[:6]) for r in queue if r[2] in ('太陰退神.md','恩難仇用.md')}
assert sha(Path(sys.argv[1]))=='319df8fecb045defa81c0c6c0090c30202c621da21c4213af79514f57770c40c'
for r in a:
    assert len(r)==13 and r[-2]=='1654x2339'
    x,y,u,v=map(int,r[-1].split(','))
    assert 0<=x<u<=1654 and 0<=y<v<=2339
print('原始雜湊相符，12 個框均在頁內')
assert '上半月从朔至望顺行九宫' in pages[103] and '凡人生命，岂有离于太阴乎' in pages[104]
assert '太阴退神图' in pages[109] and '上半月从朔' not in pages[109] and '一太阴下半月，从望至晦逆' in pages[110]
assert '卦禄：昼生看日所泊宫，夜生看月所泊宫，对年干取' in pages[12] and '此系卦禄宫' in pages[12]
assert '天元' not in pages[5]+pages[6]
assert '本年建辰之月逢壬者三，惟此日最吉' in pages[43]
assert '亥山己向兼壬丙' in pages[56] and '立命巳宫泊翼火六度' in pages[57] and '太阳到申方十一度十五分' in pages[59]
assert '上截列二十八宿宫次，下截所列十二格为起限行限年岁' in pages[7]
assert '天擎，防有刑克' in pages[119]
rows=[]
for b,loc,n,i,j,*_ in queue:
    p=D.parent/'qi-zheng-si-yu/knowledge'/n
    k=(n,int(i));text='';state='可搜尋'
    if k==('太陰退神.md',9) and b==books[1]:state='圖表待核對'
    elif k==('太陰退神.md',9) and b==books[0]:pass
    elif k in [('恩難仇用.md',21),('恩難仇用.md',33)]:
        last='恩' if i=='21' else '忌'
        assert '生我为恩，克我为难，我克为仇，我生为用，同类为'+last in pages[113 if i=='21' else 150]
    elif b==books[2] and k==('卦祿.md',28):loc='12頁'
    elif b==books[2] and k==('天元.md',39):state='表名待核'
    elif b==books[3] and k==('三德叢集.md',23):state='例證範圍待核'
    elif b==books[3] and k==('立命泊度.md',25):
        if '亥山己向兼壬丙' in p.read_text().splitlines()[26]:loc='56頁'
        else:state='原字待核'
    elif b==books[4] and k==('量天尺.md',11):loc='7頁'
    elif b==books[4] and k==('擎天地遊圖.md',11):state='圖表待核對'
    else:continue
    if state=='可搜尋':
        body=''.join(p.read_text().splitlines()[int(i):int(j)])
        text=body.replace('原文以圖表呈現。','').split('；具體對應')[0]
        if n=='立命泊度.md':text='亥山己向兼壬丙'
        if n=='卦祿.md':text=text.split('2. ')[0].strip()
        assert text and text in body and '圖表' not in text
        if n=='恩難仇用.md':assert text.endswith('同類為'+last+'。')
    rows.append([n,i,b,loc,state,text,sha(p)])
assert len(rows)==10
with (O/'第九輪核對.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow('卡名 起行 書名 依據頁 狀態 僅可搜尋文字 卡片SHA256'.split())
    w.writerows(rows)
