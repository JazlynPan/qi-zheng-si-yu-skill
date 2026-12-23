"""核對玉鏡圖表指標。依序提供五星玉鏡、太黅 PDF。"""
import csv,hashlib,sys,fitz
from pathlib import Path
D=Path(__file__).resolve().parents[1]/'docs'
O=D/'階段2全庫'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pages(p,book,nums):
    assert sha(p)==next(s.split('|')[5] for s in (D/'來源清單.md').read_text().splitlines() if s.startswith('|'+book+'|'))
    with fitz.open(p) as doc:
        return {i:''.join(doc[i-1].get_text().split()).replace('\u200b','') for i in nums}
src=pages(Path(sys.argv[1]),'五星玉鏡—',range(5,13))
other=pages(Path(sys.argv[2]),'太黅',[18])[18]
assert '羊从本字，非阳之说' in other and '阳刃取之四败' in other
assert '干支神煞起例' in src[6]
src[6]=src[6].split('干支神煞起例',1)[1]
names='催官 唐符 喜神 國印 壽元 天嗣 天廚 官印 文昌 文魁 歲殿 流霞 玉堂 登籍 祿元 祿勳 祿神 科甲 空亡 貴元'.split()
terms=dict(zip(names,'催官 唐符 喜神 国印 寿元 天嗣 天厨 官印 文昌 文魁 岁殿 流霞 玉堂 登籍 禄元 禄勋 禄神 科甲 空亡 贵元'.split(),strict=True))
different={'卦祿':('卦禄','卦气','卦氣'),'天元':('天元','仁元','仁元'),'擎天':('擎天','擎游','擎遊'),'陽刃':('阳刃','羊刃','羊刃')}
rows=[]
for b,loc,n,i,j,field,_,_,status,_ in list(csv.reader((O/'第六輪分流.tsv').open(),delimiter='\t'))[1:]:
    if b!='五星玉鏡' or status=='摘要超出原文':continue
    p=D.parent/'qi-zheng-si-yu/knowledge'/n
    body=''.join(p.read_text().splitlines()[int(i):int(j)])
    title=n[:-3]
    if loc=='5—6頁':
        assert body=='原文以圖表呈現；整理者附有本宮應注意星體組合的文字列項。'
        assert title[0]+'宫：' in src[5]
        label=title;hit=[5];state='圖表待核對'
    else:
        assert body=='原文以圖表呈現；第6—12頁“干支神煞起例”為逐干支查表列項，未以文字展開統一定義。'
        state='圖表待核對';label=title
        if title in different:
            absent,word,label=different[title]
            assert not any(absent in src[k] for k in range(6,13))
            state='表名待核'
        else:word=terms[title]
        hit=[k for k in range(6,13) if word in src[k]]
        assert hit
    rows.append([n,i,b,loc,label,'、'.join(map(str,hit)),state,sha(p)])
assert len(rows)==36
with (O/'玉鏡表名核對.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow('卡名 起行 書名 原頁 觀察詞 文字層命中頁 狀態 卡片SHA256'.split())
    w.writerows(rows)
