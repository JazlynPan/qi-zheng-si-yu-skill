"""傳入《七政四餘命學》PDF 與第四輪八欄 TSV，核對原段與實頁短語。"""
from pathlib import Path
import hashlib,sys,csv,re,fitz
D=Path(__file__).resolve().parents[1]/'docs'
book='七政四餘命學'
pdf=Path(sys.argv[1])
sha=hashlib.sha256(pdf.read_bytes()).hexdigest()
assert sha==next(l.split('|')[5] for l in (D/'來源清單.md').read_text().splitlines() if l.startswith('|'+book+'|'))
doc=fitz.open(pdf)
assert len(doc)==58
anchors={
'黃道宿度分':{5:'3六十秒为一分，六十分为一度，三十度为一宫'},
'十干化氣':{5:'4十干化气火甲、孛乙、木丙、金丁、土戊、月己、水庚、炁辛、计壬、罗癸'},
'遊弈':{5:'11游弈：在擎天对宫'},'孤虛':{5:'11孤虚在空亡对宫'},
'炁':{5:'1十干之辛 2紫气 3紫气',11:'5五纬探骊',150:'17炁为余奴 18此炁不可去之一证'},
'計羅':{5:'3计主壬、罗主癸',11:'5计罗皆 16计罗不可改之一证 32计罗不可易之一证',33:'16计罗互易，计在命宫',36:'31柳度，合化为甲 32计罗互易，则限行柳度'},
'命宮':{5:'4生时之地平宫为命宫',23:'4冬至太阳丑宫',153:'4生时之地平宫为命宫',172:'4如太阳在亥宫'},
'命度':{5:'4当生之日太阳在某宫',19:'4财帛各宫之主度',53:'4当生之日太阳在某宫'},
'大限':{11:'4一度为四个月',61:'4一度为四个月',85:'4假如命在初度'},
'童限':{5:'4即取几度为童限之总数',15:'4视命度泊命宫之几度 5逆行至初度',58:'4视命度泊命宫之几度 5逆行至初度',67:'4假如命在宫之十一度 5即取十一度至初度'},
'小限':{11:'5交节日太阳宫',80:'5交节日太阳宫'},
'歲殿':{5:'9岁殿：以岁驾宫起甲挨宫顺数遇生年干是',33:'9岁殿：以岁驾宫起甲挨宫顺数遇生年干是'},
'科甲':{5:'9科甲：命宫对冲是'}}
orig=list(csv.reader(open(sys.argv[2]),delimiter='\t'))
assert len(orig)==29 and {(r[0],int(r[1])) for r in orig}=={(n+'.md',i) for n,v in anchors.items() for i in v if (n,i)!=('計羅',36)}
rows=[]
for n,v in sorted(anchors.items()):
    p=D.parent/'qi-zheng-si-yu/knowledge'/(n+'.md')
    lines=p.read_text().splitlines()
    if n=='計羅':
        assert lines[32].endswith('：') and lines[34].startswith('齊召南') and lines[36].startswith('沈文')
    for i,s in v.items():
        pages=[]
        for a in s.split():
            num,t=re.fullmatch(r'(\d+)(.+)',a).groups()
            assert t in ''.join(doc[int(num)-1].get_text().split()),a
            pages.append(num)
        end=next((j for j in range(i,len(lines)) if lines[j].startswith('## ') or lines[j].endswith('首批卡片：')),len(lines))
        if (n,i)==('計羅',33):end=36
        body='\n'.join(lines[i:end])
        hit=re.findall(r'正文第([\d、—]+)頁',body)
        assert len(hit)<=1
        if hit:
            assert [int(x) for a in hit[0].split('、') for x in range(int(a.split('—')[0]),int(a.split('—')[-1])+1)]==list(map(int,pages))
        rows.append([p.name,i,hit[0] if hit else '未載','、'.join(pages),'段尾與實頁相符' if hit else '僅定位短語，待核全文',hashlib.sha256(p.read_bytes()).hexdigest()])
with (D/'階段2全庫/命學實頁.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow('卡名 起行 段尾正文頁 PDF短語頁 查核 卡片SHA256'.split())
    w.writerows(rows)
