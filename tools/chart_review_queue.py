"""僅產生圖文混合複核清單，保留原字、頁碼和卡片。"""
from pathlib import Path
import csv,re
D=Path(__file__).resolve().parents[1]/'docs'
O=D/'階段2全庫'
def read(path):
    with path.open() as f:return list(csv.reader(f,delimiter='\t'))[1:]
pending={r[0] for r in read(D/'卡片分類.tsv') if r[4]=='待我決定'}
labels={}
for label,names in [
    ('取法與表格分開核','五行長生 反吟 果老馬 果老驛 梟神 馬前'),
    ('僅列所屬表名','大害 文昌貴人 祿動'),
    ('僅指向另圖','擎天地遊圖'),
    ('另有文字可核','地盤通關圖定局 天盤通加圖定局 管庫星 貞元大建歷')]:
    labels.update({n+'.md':label for n in names.split()})
rows=[]
for n,field,i,j,b,t,p,status in read(O/'逐段定位.tsv'):
    if status!='圖文混合待核':continue
    body='\n'.join((D.parent/'qi-zheng-si-yu/knowledge'/n).read_text().splitlines()[int(i):int(j)])
    assert '原文以圖表呈現' in body
    if not p and b=='七政四餘命學' and n in ('卦祿.md','斗標.md'):
        p='12頁（題名及取法，非表格值）'
    rows.append([b,p,n,i,j,field,labels.get(n,'同卡另有可查段落'),'是' if n in pending else '否'])
rows.sort(key=lambda r:(r[0],int(re.search(r"\d+",r[1] or "0")[0]),r[2],int(r[3])))
with (O/'圖文尚待核對.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow('書名 實頁範圍 卡名 起行 迄行 欄位 初查 整卡待決'.split())
    w.writerows(rows)
print(len(rows),len(set(r[2] for r in rows)),len(set(r[0] for r in rows)),len(pending&{r[2] for r in rows}))
