"""以帳本同版的洞微歌、三辰通載 PDF 及原交付 ZIP 重建第 42 輪證據。"""
import csv, hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path
from opencc import OpenCC

d=Path('docs/階段3協作/第42輪')
index=Path('qi-zheng-si-yu/index')
def check(path,expected):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==expected, path
dong,three,archive=map(Path,sys.argv[1:])
check(dong,'108c9ee355dbfd1cb25f227549f1eb8312fe97dad674978155cc16e28f4edd0e')
check(three,'95d855298a7a02ebb464f9d18bbd8d455c66e16c9b5c90748a6ee411ac021b23')
check(archive,'58ffebdfb0cd39096a2775152ffb44bf31fcf8d611d12263de5518059675ef26')
source=d/'42_洞微歌6組缺失條件複核.tsv'
check(source,'cca203e28af57c6078f090bcc8cf95c742049df5a45dc8b1924e67ac3b14b0cb')
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None and len(z.namelist())==15
    for p in (3,4,7,8,11,12,13,14,15):
        assert z.read(f'full_pages/dongweige_p{p:02}.png').startswith(b'\x89PNG')
    for path in (d/'crops').glob('*.png'):
        assert path.read_bytes()==z.read('crops/'+path.name)
def page(file,n):
    raw=subprocess.check_output(['pdftotext','-layout','-f',str(n),'-l',str(n),str(file),'-'])
    return re.sub(r'\s+','',raw.decode())
# 每個區間以原頁的連續文字定位。頁尾註記與另一段不拼接。
cuts={
'004':[(12,'何况十一','在奴仆宫'),(13,'则损奴仆','但要生时之正也')],
'020':[(14,'假如限到午与未','用兹可以推余位。')],
'024':[(15,'单星守限不满用','凶曜当之命即抛。')],
'026':[(3,'限星明健命有气','一世孤贫怎过得。'),(4,'三限各居明健方','垣星入限始为精。')],
'045':[(7,'大抵洞微所急者','善星在他宫也③。')],
'182':[(8,'计都失职终须记','计都好夜，在阴宫为灾较可。'),(11,'剥官退职因何事','些小灾殃不能无④。'),(12,'计都要在戌亥宫','其余宫内不堪逢。')]}
cards={c['id']:c for c in map(json.loads,(index/'cards.jsonl').open())}
cc=OpenCC('t2s')
def norm(t):
    return re.sub('[^一-鿿]','',cc.convert(t))
rows=list(csv.DictReader(source.open(),delimiter='\t'))
assert [r['組號'] for r in rows]==['R40-'+x for x in cuts]
repairs={r['組號']:r for r in json.loads(Path('docs/勘校修訂/第42輪/六組修訂.json').read_text())}
next_round=json.loads(Path('docs/勘校修訂/第43輪/三十段.json').read_text())['全文']
evidence=[]
for r in rows:
    cid,start=r['卡片ID@起行'].split('@')
    card=cards[cid]
    p=Path('qi-zheng-si-yu')/card['檔案路徑']
    repair=repairs.pop(r['組號'])
    assert str(p)==r['卡片檔名'] and repair['舊全文'].splitlines()[int(start)+1]==r['現卡原文']
    assert hashlib.sha256(repair['舊全文'].encode()).hexdigest()==repair['舊SHA256']
    if str(p) in next_round:
        later=next_round[str(p)]
        assert later['舊全文']==repair['新全文'] and later['舊SHA256']==repair['新SHA256']
        check(p,later['新SHA256'])
    else:
        check(p,repair['新SHA256'])
    expected=repair['舊全文'].splitlines(True)
    expected[int(start)+1]=repair['核准段落']+'\n'
    assert ''.join(expected)==repair['新全文']
    assert hashlib.sha256(repair['新全文'].encode()).hexdigest()==repair['新SHA256']
    seg,=[s for s in card['引文'] if s['起行']==int(start)]
    assert seg['原頁核對']==r['組號'] and seg['狀態']=='可搜尋' and seg['文字'].endswith(repair['核准段落'])
    img=r['原頁截圖檔名'].split('（另')[0]
    assert (d/'crops'/img).is_file()
    proposed=[]
    for n,left,right in cuts[r['組號'][-3:]]:
        text=page(dong,n)
        assert text.count(left)==1
        a=text.index(left)
        excerpt=text[a:text.index(right,a)+len(right)]
        proposed.append(excerpt)
        evidence.append([r['組號'],p.name,start,n,excerpt,'crops/'+img])
    assert cc.convert(re.sub(r'【第[0-9]+頁】','',repair['核准段落']))==cc.convert(''.join(proposed))
assert not repairs
x=cards['8f59da163df63f04']
short,full=[s for s in x['引文'] if s['起行'] in (38,42)]
assert not short['文字'] and short['狀態']=='同卡另有完整引文'
assert full['文字'].endswith('日短月虧仍有災，用茲可以推餘位。')
assert norm(full['文字'].split('：')[-1]) in norm(page(three,308))
with (d/'原頁逐段定位.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow('題號 卡名 原起行 PDF實頁 底本文字層去空白 原圖'.split())
    w.writerows(evidence)
print(len(rows),'組，',len(evidence),'個連續區間。行年完整段已對回第 308 頁。')

# 短語相同只代表需對照，不能判成兩書同義或缺字。
terms={'004':['看所守何分','但要生時之正','木星忌寶瓶'],
       '020':['假如限到午與未','月遇初生吉無比','日短月虧仍有災'],
       '024':['單星守限不滿用','若臨善曜福無涯','六十七後為亡限'],
       '026':['三限當生俱得力','若能知命學修行','末限微福便安樂','末限微通便安樂'],
       '045':['所惡者善星在他宮','所惡者計孛在他宮','所惡者氣孛羅計'],
       '182':['計都好夜','若遇善星同更照','其餘宮內不堪逢','其餘宮中不堪逢','尾星陰位定災稀']}
pattern=re.compile(r'[^一-鿿]')
found=[]
for card in cards.values():
    lines=(index.parent/card['檔案路徑']).read_text().splitlines()
    for j,seg in enumerate(card['引文']):
        end=card['引文'][j+1]['起行']-1 if j+1<len(card['引文']) else len(lines)
        text=pattern.sub('', ''.join(lines[seg['起行']-1:end]))
        for group,phrases in terms.items():
            hits=[term for term in phrases if term in text]
            if hits:
                found.append(['R40-'+group,card['標題'],seg['起行'],seg['書名'],seg['定位'],seg['狀態'],'、'.join(hits)])
with (d/'關聯引文.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow('組別 卡名 索引起行 書名 定位 狀態 命中短語'.split())
    w.writerows(sorted(found))
print(len(cards),'卡，',len(found),'處，',len({r[1] for r in found}),'張命中')
conv=OpenCC('s2t')
preview=['# 六組修訂預覽','', '尚未改卡。下列每段可分別查閱原圖。以同版 PDF 文字層去除換行空白，保留原句讀和註號，另列繁體。跨頁斷句及夾注見圖，沒有把隔段文字接成一句。逐字底本見[原頁定位](原頁逐段定位.tsv)。','']
for r in rows:
    preview += ['## '+r['組號']+' '+Path(r['卡片檔名']).stem,'','現卡第 '+r['卡片ID@起行'].split('@')[1]+' 行起','', '> '+r['現卡原文'],'']
    for key,_,_,n,body,img in evidence:
        if key!=r['組號']:continue
        traditional=conv.convert(body).translate(str.maketrans('爲兇佔裏','為凶占裡')).replace('谷粟','穀粟')
        assert cc.convert(traditional)==cc.convert(body)
        preview += [f'[第 {n} 頁原圖]({img})','',traditional,'']
(d/'修訂預覽.md').write_text('\n'.join(preview))
