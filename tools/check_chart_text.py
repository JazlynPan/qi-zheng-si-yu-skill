"""輸入命學、袖裡璇璣、三辰通載及太黅 PDF，只核對不含表值的文字。"""
from pathlib import Path
import sys,csv,hashlib,re,fitz
D=Path(__file__).resolve().parents[1]/'docs'
O=D/'階段2全庫'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
books=['七政四餘命學','司臺曆數袖裡璇璣']
pages={}
for b,p in zip(books,sys.argv[1:3],strict=True):
    assert digest(Path(p))==next(x.split('|')[5] for x in (D/'來源清單.md').read_text().splitlines() if x.startswith('|'+b+'|'))
    with fitz.open(p) as d:
        for i in (range(5,13) if b==books[0] else (14,15)):
            pages[i]=''.join(d[i-1].get_text().split())
# 僅比對本批表題的簡繁字形，不作全庫替換。
conv=str.maketrans('鋒門駕鸞華貫殺財傷祿國廚權蔭貴梟勳陽飛臺屍劍喪蝟驛馬陰將弔頭捲敗歲災產紅絞蓋鉤闌驀黃','锋门驾鸾华贯杀财伤禄国厨权荫贵枭勋阳飞台尸剑丧猬驿马阴将吊头卷败岁灾产红绞盖钩阑蓦黄')
special={
'五行長生.md':(11,'五行长生起例（以生年纳音取）','以生年納音取'),
'斗標.md':(12,'斗标以生时生月纵横取','以出生時辰、出生月份縱橫取。'),
'卦祿.md':(12,'卦禄：昼生看日所泊宫，夜生看月所泊宫，对年干取','晝生看日所泊宮，夜生看月所泊宮，對年干取。'),
'天盤通加圖定局.md':(14,'遇吉星多逢凶化吉，遇凶星多一世磨难','遇吉星多逢凶化吉，遇兇星多一世磨難'),
'地盤通關圖定局.md':(15,'遇吉星者一生吉利，遇凶星者一世迍邅','遇吉星者一生吉利，遇兇星者一世迍邅。')}
assert '天干诸星起例以年干横取' in pages[5] and '地支诸星起例以年支横取' in pages[6]
rows=[]
for b,loc,n,i,j,field,_,_,decision,_ in list(csv.reader((O/'第六輪分流.tsv').open(),delimiter='\t'))[1:]:
    if decision!='獨立文字' or b not in books or field!='使用規則':continue
    p=D.parent/'qi-zheng-si-yu/knowledge'/n
    body='\n'.join(p.read_text().splitlines()[int(i):int(j)]).strip()
    if n in special:
        page,needle,text=special[n]
        assert needle in pages[page] and text in body
        ref=str(page)
    elif body in ('以出生年地支橫取；具體對應原文以圖表呈現。','以出生年天干橫取；具體對應原文以圖表呈現。'):
        text=body.split('；')[0]
        stem='天干' in text
        name=n[:-3].split('（')[0].translate(conv)
        section=({5:pages[5].split('天干诸星起例')[1],6:pages[6].split('地支诸星起例')[0]} if stem else
                 {6:pages[6].split('地支诸星起例')[1],7:pages[7],8:pages[8],9:pages[9].split('岁殿：')[0]})
        found=[page for page,s in section.items() if name+'：' in s]
        if len(found)!=1:
            print('保留待核',n);continue
        ref='、'.join(map(str,sorted({min(section),found[0]})))
    else:continue
    rows.append([n,i,b,ref+'頁',text,digest(p)])
# 只取有獨立文字依據的句子，勿連同圖表說明擷取。
for book,path in zip(['三辰通載','太黅'],sys.argv[3:],strict=True):
    assert digest(Path(path))==next(x.split('|')[5] for x in (D/'來源清單.md').read_text().splitlines() if x.startswith('|'+book+'|'))
    with fitz.open(path) as d:
        for b,loc,n,i,j,*_ in list(csv.reader((O/'第六輪分流.tsv').open(),delimiter='\t'))[1:]:
            if b!=book or n not in ('四刑.md','管庫星.md','貞元大建歷.md'):continue
            p=D.parent/'qi-zheng-si-yu/knowledge'/n
            body=''.join(p.read_text().splitlines()[int(i):int(j)])
            def verify(page,*phrases):
                src=''.join(d[page-1].get_text().split())
                assert all(t in src for t in phrases)
            if n=='管庫星.md':
                verify(47,'人命推排十二宫','此宿从来为管库','夫人命中推排十二宫者')
                verify(48,'但推详其管库星何在','分为强弱，庶乎论定。')
                text=body.split('原文以圖表呈現')[0]
                assert text.endswith('庶乎論定。')
                ref='47—48頁'
            elif n=='四刑.md':
                verify(28,'四正宫中取四刑，命低限弱怕刑星。','伏尸卷舌为脓血，命限临之依此说。')
                text='四正宮中取四刑，命低限弱怕刑星。子年起子尋戌亥，破家兇惡出其星。伏屍捲舌為膿血，命限臨之依此說。'
                ref='28頁'
            else:
                verify(16,'岁差易建，以冬至日次为准','正反迭观，以取月建','皆从所指而返观之')
                text=body.split('十二局對應')[0]
                assert text.endswith('返觀。')
                ref='16頁'
            assert text in body and '圖表' not in text
            rows.append([n,i,b,ref,text,digest(p)])
with (O/'圖文可用片段.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow('卡名 起行 書名 依據頁 僅可搜尋文字 卡片SHA256'.split())
    w.writerows(sorted(rows))
print(len(rows))
