"""傳入帳本 PDF 與第五輪 TSV。以實頁、去空白字位和雜湊保存定位證據。"""
import csv,sys,hashlib,re,fitz
from pathlib import Path
D=Path(__file__).resolve().parents[1]/'docs'
O=D/'階段2全庫'
book='五星捷要便覽'
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):
    with p.open() as f:return list(csv.reader(f,delimiter='\t'))
pdf=Path(sys.argv[1])
assert sha(pdf.read_bytes())==next(s.split('|')[5] for s in (D/'來源清單.md').read_text().splitlines() if s.startswith('|'+book+'|'))
with fitz.open(pdf) as doc:
    pages=[''.join(p.get_text().split()) for p in doc]
assert len(pages)==15
expected={(r[0],r[2],r[5]) for r in read(O/'逐段定位.tsv') if r[4]==book and r[7]!='無實文'}
expected={k for k in expected if not (D.parent/"qi-zheng-si-yu/knowledge"/k[0]).read_text().splitlines()[int(k[1])-1].startswith("《五星捷要便覽》第")}
hold={('巳宮.md','11'):'原字待核',('酉宮.md','11'):'適用範圍待核'}
rows=[]
if "奔馳道路" not in (D.parent/"qi-zheng-si-yu/knowledge/奴僕宮.md").read_text().splitlines()[18] or "奔驰道路" not in pages[4]:
    hold["奴僕宮.md","17"]="轉字待核"
for r in read(Path(sys.argv[2])):
    if not r or r[0]=='卡片檔名':continue
    n,i,title,loc,_,phrase,kind,_,source=r
    assert source=='PDF文字層' and kind in ('轉繁','摘要')
    bounds=list(map(int,loc.split('-')))
    evidence=[]
    for part in phrase.split('｜'):
        m=re.match(r'p(\d+):',part)
        num=int(m[1]) if m else bounds[0]
        for frag in (part[m.end():] if m else part).split('；'):
            word=''.join(frag.split())
            assert word and [j for j,s in enumerate(pages,1) if word in s]==[num],r[:4]
            evidence.append((num,pages[num-1].index(word),len(word),sha(word.encode())))
    assert sorted(set(e[0] for e in evidence))==list(range(bounds[0],bounds[-1]+1))
    digest=sha((D.parent/'qi-zheng-si-yu/knowledge'/n).read_bytes())
    rows.append([n,i,title,loc.replace('-','—'),kind,hold.get((n,i),'定位通過'),digest,'|'.join(':'.join(map(str,e)) for e in evidence)])
assert len(rows)==len(expected)==87 and {tuple(r[:3]) for r in rows}==expected
with (O/'捷要實頁.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow('卡名 起行 篇名 PDF實頁 交付類別 查核 卡片SHA256 短語位置及SHA256'.split())
    w.writerows(sorted(rows))
