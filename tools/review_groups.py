"""全庫唯讀比對。目錄：保全、同文、近似圖、同名與相反用語、摘要。"""
from collections import Counter,defaultdict
from pathlib import Path
from itertools import combinations
import re,csv,json,hashlib,unicodedata

D=Path(__file__).resolve().parents[1]/'docs'
O=D/'階段2全庫'
K=D.parent/'qi-zheng-si-yu/knowledge'
def read(p):
    with p.open() as f:
        return list(csv.reader(f,delimiter='\t'))[1:]
def write(name,fields,rows):
    with (O/(name+'.tsv')).open('w') as f:
        w=csv.writer(f,delimiter='\t',lineterminator='\n')
        w.writerow(fields.split())
        w.writerows(rows)
pairs=json.loads((D/'階段2試跑/字形對照證據.json').read_text())['明細']
def norm(s):
    for r in pairs:
        s=s.replace(r['原PDF短語'],r['卡片短語'])
    return ''.join(c for c in unicodedata.normalize('NFC',s) if not c.isspace() and not unicodedata.category(c).startswith('P'))
def payload(lines):
    return '\n'.join(l.strip() for l in lines if l.strip() not in ('','原文未提及','無','原文以圖表呈現'))
def near(texts):
    # 依集合大小排序。Jaccard > .85 的配對必在大集合的前綴與小集合共用至少一項。
    index=defaultdict(list)
    sets={n:{s[i:i+5] for i in range(max(1,len(s)-4))} for n,s in texts.items() if s}
    freq=Counter(x for v in sets.values() for x in v)
    for n in sorted(sets,key=lambda n:(len(sets[n]),n)):
        v=sets[n]
        candidates=set()
        for x in sorted(v,key=lambda x:(freq[x],x))[:len(v)-85*len(v)//100]:
            candidates.update(index[x])
        for m in sorted(candidates):
            w=sets[m]
            if len(w)*100<=85*len(v): continue
            shared=len(w&v)
            total=len(w)+len(v)-shared
            if 100*shared>85*total:
                yield m,n,shared,total
        for x in v:index[x].append(n)

cards={r[0]:r for r in read(D/'卡片分類.tsv')}
raw={}
for name,digest in read(O/'卡片雜湊.tsv'):
    b=(K/name).read_bytes()
    assert hashlib.sha256(b).hexdigest()==digest,name
    raw[name]=b.decode()
assert set(cards)==set(raw)=={p.name for p in K.rglob('*.md')}
lines={n:s.splitlines() for n,s in raw.items()}
clips={(n,i,b,loc):s for n,i,b,loc,s in read(O/'圖文搜尋範圍.tsv')}
def segment(n,i,j,b,loc):
    if (n,i,b,loc) in clips:return clips[n,i,b,loc]
    return payload(lines[n][int(i):int(j)])
next_end={(r[0],r[2]):r[3] for r in read(O/"逐段定位.tsv")}
refs=defaultdict(set)
texts=defaultdict(dict)
bybook=defaultdict(list)
aliases=defaultdict(list)
for n,field,i,j,b,t,loc,status in read(O/'逐段定位.tsv'):
    s=segment(n,i,j,b,loc)
    refs[n,i].add((b,loc,norm(s),status))
    if status!='可搜尋': continue
    bybook[b,loc,n].append(s)
    texts[n][int(i)]=norm(s)
    aliases[n.split('（')[0].removesuffix('.md')].append((n,b,loc,i,s[:90]))
review=[]
for file in ['完全重複候選','同範圍同文']:
    for a,b,book,loc in read(O/(file+'.tsv')):
        assert norm(raw[a])==norm(raw[b])
        assert (book,loc,a) in bybook and (book,loc,b) in bybook
        same=raw[a]==raw[b]
        literal=norm(''.join(bybook[book,loc,a]))
        titles=[norm(n[:-3].split('（')[0]) for n in [a,b]]
        evidence='兩題皆見於引文' if all(x in literal for x in titles) else '題名需辨義'
        review.append([file,a,b,book,loc,'位元組相同' if same else '正規化相同',cards[a][3],cards[b][3],evidence])
write('同文逐對複核','範圍 卡甲 卡乙 書名 定位 全文 類甲 類乙 題名線索',review)
groups=defaultdict(list)
for g,b,loc,n,i in read(O/'多書同文候選.tsv'):
    matches=[v for x,y,v,z in refs[n,i] if (x,y,z)==(b,loc,'可搜尋')]
    assert len(matches)==1
    groups[g].append((b,loc,n,i,matches[0]))
stats=[]
for g,v in groups.items():
    assert len({x[0] for x in v})>=2 and len({x[4] for x in v})==1
    stats.append([g,len({x[0] for x in v}),len({x[2] for x in v}),len({x[2:4] for x in v}),len(v[0][4])])
write('跨書逐群複核','群號 書數 卡數 獨立錄文位置數 正規化字數',stats)
parent={n:n for n in cards}
def root(n):
    while parent[n]!=n:
        parent[n]=parent[parent[n]]
        n=parent[n]
    return n
def graph():
    body={n:norm(payload(l for l in lines[n][1:] if not l.startswith(('## ','《')))) for n in cards}
    edges=list(near(body))
    for a,b,_,_ in edges:
        x,y=sorted([root(a),root(b)])
        parent[y]=x
    ids={n:i for i,n in enumerate(sorted({root(a) for a,_,_,_ in edges}),1)}
    write('近似連邊','群號 甲 乙 交集 聯集 Jaccard',
          sorted([ids[root(a)],a,b,s,t,f'{s/t:.6f}'] for a,b,s,t in edges))
    write('近似群組','卡片 群號 狀態',([n,ids.get(root(n),''),'有連邊' if root(n) in ids else '無實文' if not body[n] else '無連邊'] for n in cards))
    return len(edges),len(ids),len({n for e in edges for n in e[:2]})
edges,components,nodes=graph()
# 不同書、不同錄文，完全相同的短句上下文中只變動對立字詞。
signals=defaultdict(set)
parts=defaultdict(set)
for (n,i),rows in refs.items():
    for b,loc,v,status in rows:
        if status!='可搜尋':continue
        if len(v)>=12:parts[v].add((n,i,b,loc))
        for sentence in re.split('[。！？；]',segment(n,i,next_end[n,i],b,loc).replace('\n','')):
            if not 7<=len(sentence)<=90:continue
            for a,z in [('吉','凶'),('吉','兇'),('喜','忌'),('同類為恩','同類為忌'),('強','弱'),('宜','忌'),('入廟','落陷')]:
                for token in (a,z):
                    if sentence.count(token)!=1:continue
                    signals[a,z,sentence.replace(token,'□')].add((token,n,i,b,loc,sentence))
conf=[]
for (a,z,context),rows in sorted(signals.items()):
    if len({v[0] for v in rows})<2:continue
    for l,r in combinations(sorted(rows),2):
        if l[0]!=r[0] and l[3]!=r[3]:
            conf.append([a+'／'+z,*l[1:],*r[1:]])
write('相反用字線索','對照 甲卡 起行 書甲 定位甲 句甲 乙卡 起行 書乙 定位乙 句乙',conf)
names=[]
for title,items in sorted(aliases.items()):
    nameset=sorted(set(x[0] for x in items))
    if len(nameset)<2:continue
    for n in nameset:
        row=next(x for x in items if x[0]==n)
        names.append([title,*row])
write('同名待辨','主標題 卡片 書名 定位 起行 首段節錄',names)
close=[]
for a,b,s,t in near({k:k for k in parts}):
    matches=[(x,y) for x in sorted(parts[a]) for y in sorted(parts[b]) if x[2]!=y[2]]
    if matches:
        l,r=matches[0]
        close.append([*l,*r,f'{s/t:.6f}',len(matches)])
write('跨書近文','甲卡 起行 書甲 定位甲 乙卡 起行 書乙 定位乙 Jaccard 出處配對數',close)
print(len(review),Counter(r[5] for r in review),Counter(r[-1] for r in review),len(stats),sum(x[3]==1 for x in stats),edges,components,nodes,len(conf),len(names),len(close))
from difflib import SequenceMatcher
local=[]
for n,items in sorted(texts.items()):
    for (i,a),(j,b) in combinations(sorted(items.items()),2):
        if a==b or min(len(a),len(b))<12 or max(len(a),len(b))>500:continue
        m=SequenceMatcher(None,a,b,autojunk=False)
        if m.real_quick_ratio()<.90 or m.quick_ratio()<.90 or m.ratio()<.90:continue
        for x in sorted(parts[a]):
            if x[:2]!=(n,str(i)):continue
            for y in sorted(parts[b]):
                if y[:2]==(n,str(j)) and x[2]!=y[2]:
                    local.append([n,*x[1:],*y[1:],f'{m.ratio():.6f}'])
write('同卡跨書近文','卡片 行甲 書甲 定位甲 行乙 書乙 定位乙 字序相似度',local)
print(len(local),len(set(x[0] for x in names)))

def report(name,body):
    p=D/(name+'.md')
    marker='<!-- 保留單本試跑 -->\n'
    history=p.read_text().split(marker)[-1]
    p.write_text('# '+name+'（全庫草稿）\n\n'+body.strip()+'\n\n以下保留單本試跑時的結果。\n\n'+marker+history)
report('去重報告',f"""
先執行 `python -B tools/classify_cards.py`，再執行 `python -B tools/review_groups.py`。以[逐段定位](階段2全庫/逐段定位.tsv)複核，未合併、刪除或停用卡片。

- A 類見[同文逐對複核](階段2全庫/同文逐對複核.tsv)。同書同頁 {sum(x[0]=='完全重複候選' for x in review)} 對，另有同範圍 {sum(x[0]=='同範圍同文' for x in review)} 對不能確定同頁。共 {sum(x[5]=='位元組相同' for x in review)} 對全文位元組一致，{sum(x[-1]=='兩題皆見於引文' for x in review)} 對兩個題名均見於共用錄文。建議保留兩個入口。例如《欽定天星七政造命日課握要》第41頁「日坐雷門」「太陰朝北」及《張果星宗》第389–390頁「朱雀捧銜」「一字連珠」。
- B 類見[多書同文來源](階段2全庫/多書同文候選.tsv)及[逐群複核](階段2全庫/跨書逐群複核.tsv)。{len(stats):,} 群跨書錄文正規化後相同，其中 {sum(x[3]==1 for x in stats)} 群僅一處錄文並列來源，不能當成獨立核實。定位數按卡名與起行去重。
- [整卡連邊](階段2全庫/近似連邊.tsv)去除標頭、來源行與缺載標記，沿用試跑短語對照及標點空白正規化。每連續五字為一項，短於五字取全文。兩集合交集除以聯集嚴格大於 0.85 才連線。{len(cards):,} 張中 {nodes:,} 張有連線，{edges:,} 條邊形成 {components} 個[非孤立群](階段2全庫/近似群組.tsv)。同群不保證兩兩相似。此處包含待核文字，不能據此引用。
- 另比對可搜尋段落。[跨書近文](階段2全庫/跨書近文.tsv)有 {len(close)} 對不同文本（至少12字，同上門檻，每對列第一組出處及配對數）。[同卡跨書近文](階段2全庫/同卡跨書近文.tsv)另以 SequenceMatcher 比對12至500字的不同段落，字序相似度至少90%有 {len(local)} 筆，如〈一七互換〉兩書第69、93頁。兩批可能重疊，不加總。
- C 類見[待核對](階段2全庫/待核對.tsv)。D 類先去除檔名全形括號起的後綴，取可搜尋段落首筆，得 {len(set(x[0] for x in names)):,} 組[同名線索](階段2全庫/同名待辨.tsv)，共 {len(names):,} 張。尚未逐一確認語義。
""")
report('衝突清單',f"""
以下按卡片引文並列，保留試跑的 S2-C01。只列候選，未裁決。

|編號與類型|說法甲|說法乙|
|---|---|---|
|S2-C02 七強五弱，寅申未歸屬|《太黅》第2頁「七強：子午卯酉巳亥未；五弱：辰戌丑申寅。」|《雲淵先生文選》第9頁「四正子午卯酉為正強，四生寅申巳亥為近強，去命殺地為七強；四墓辰戌丑未加命殺宮為五弱。」|
|S2-C03 七強五弱，財帛歸屬，須保留括注|《三辰通載》第27頁「遷移為近強」「疾厄、財帛為次弱，總為五弱宮。（財帛從為近強）」|《增訂天官五星集腋》第218頁「財帛為近強」「疾厄、遊行為次弱」|
|S2-C04 身弱命強、身主弱，強弱用字相反|《袁天罡五星三命指南》第49頁、《五星玉鏡》第46頁「命主居弱實之宮，及坐官貴生旺之地，主貴。」|《增訂天官五星集腋》第337頁、《璇璣抉微》第66頁「命主居強實之宮，及坐官貴生旺之地，主貴。」|
|S2-C05 恩難仇用，同類歸屬|《三臺星平命書正宗》第113頁「同類為恩」|《司臺曆數袖裡璇璣》第150頁「同類為忌」|

[相反用字線索](階段2全庫/相反用字線索.tsv)有 {len(conf)} 對出處。僅檢查可搜尋段落中7至90字、除吉凶、吉兇、喜忌、同類為恩或忌、強弱、宜忌或入廟落陷外完全相同的句子，無法涵蓋所有衝突。C02、C03 由卡片對照，C04 另核[四書 PDF 文字層](階段2全庫/四書原頁核對.json)，頁碼為實際單頁，未更動卡內範圍。

[玉鏡表名對照](階段2全庫/玉鏡核對.md)另列四組詞形差異，未認定同義或衝突。

另留〈三元〉與〈三元（天地人相生）〉兩個入口。《五星玉鏡》第13–14頁「三元：天元、地元、人元。」《袁天罡五星三命指南》第13頁「亥卯未為命宮者，木為天元印，火為地元祿，土為人元綬。」兩段用途不同，不能單憑題名斷定矛盾。
""")
report('待人工核對清單',"""
依[分類報告](階段2全庫/分類報告.md)與[待核對表](階段2全庫/待核對.tsv)分段管理。無實文欄不等於疑字。其他來源即使合格，也不能帶入缺頁或圖表待核的引文。異文見[衝突清單](衝突清單.md)。

以 `python -B tools/check_source_readings.py` 依序傳入增訂、指南、玉鏡、璇璣四份帳本 PDF，核對 SHA256、頁數與[文字層](階段2全庫/四書原頁核對.json)。帳本《五星三命指南大全》第1頁內題《袁天罡五星三命指南》，第13頁定三元星亦相符。限本檔建立對照，未更名或合併異版。

《璇璣抉微》闌干連文在 PDF 第6頁，第5頁的引頁線索有誤。轉繁作「闌干：張十四柳三參四畢七奎一危二女二箕二尾四亢二翼十二」。不推配十二支，不改《綱目》第100頁。
""")
