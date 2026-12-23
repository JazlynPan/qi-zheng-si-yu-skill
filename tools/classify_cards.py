"""階段2全庫分類。目錄：來源定位、段落切分、用途分類、逐卡檢查、候選與報告。"""
from collections import Counter, defaultdict
from pathlib import Path
import csv, hashlib, re, json
from stage2_preflight import FIELDS, CITE, normalized

D=Path(__file__).resolve().parents[1]/'docs'
K=D.parent/'qi-zheng-si-yu/knowledge'
O=D/'階段2全庫'
O.mkdir(exist_ok=True)
pilot={r['卡片檔名']:r['類別'] for r in csv.DictReader((D/'階段2試跑/卡片分類.tsv').open(),delimiter='\t')}
limits={r[1]:int(r[4]) for line in (D/'來源清單.md').read_text().splitlines() if line.startswith('|') and (r:=line.split('|'))[4].isdigit()}
def key(s):
    return re.sub('[：·—]','',s)
limits={key(s):n for s,n in limits.items()}
limits['增訂天官五星集腋']=limits['增訂天官五星']
limits['袁天罡五星三命指南']=limits['五星三命指南大全']
pairs=json.loads((D/'階段2試跑/字形對照證據.json').read_text())['明細']
def norm(s):
    for r in pairs:
        s=s.replace(r['原PDF短語'],r['卡片短語'])
    return normalized(s,{})

verified={(r['卡名'],int(r['起行']),r['卡片SHA256']):r['段尾正文頁']
          for r in csv.DictReader((O/'命學實頁.tsv').open(),delimiter='\t') if r['段尾正文頁']!='未載'}

reviewed={(r['卡名'],int(r['起行']),r['卡片SHA256']):r
          for r in csv.DictReader((O/'命學段落複核.tsv').open(),delimiter='\t')}

jieyao={(r['卡名'],int(r['起行']),r['篇名'],r['卡片SHA256']):r
        for r in csv.DictReader((O/'捷要實頁.tsv').open(),delimiter='\t')}

chart_text={(r['卡名'],int(r['起行']),r['書名'],r['卡片SHA256']):r
            for r in csv.DictReader((O/'圖文可用片段.tsv').open(),delimiter='\t')}
yujing={(r['卡名'],int(r['起行']),r['書名'],r['卡片SHA256']):r['狀態']
        for r in csv.DictReader((O/'玉鏡表名核對.tsv').open(),delimiter='\t')}
tables8={(r['卡名'],int(r['起行']),r['書名'],r['卡片SHA256']):r['狀態']
         for r in csv.DictReader((O/'第八輪表格核對.tsv').open(),delimiter='\t')}
for r in csv.DictReader((O/'第九輪核對.tsv').open(),delimiter='\t'):
    k=(r['卡名'],int(r['起行']),r['書名'],r['卡片SHA256'])
    if r['狀態']=='可搜尋':chart_text[k]=r
    else:tables8[k]=r['狀態']
allowed=[]

def locate(h):
    book=re.match('《([^》]+)》',h)
    book=book[1] if book else ''
    match=CITE.match(h)
    title=re.search('〈(.+?)〉|“(.+?)”|「(.+?)」',h)
    title=title[0][1:-1] if title else ''
    if not match:
        return book,title,'','缺頁待核'
    unit=match['unit']
    loc=match['loc']
    cap=limits.get(key(book))
    if unit=='段':
        cap=253 if title and book=='楊國正七政四餘彙編' else None
    status='可搜尋' if cap else '書名或段號待核'
    for pair in re.split('[、，,]',loc):
        nums=list(map(int,re.findall(r'\d+',pair)))
        if not nums or len(nums)>2 or not 1<=nums[0]<=nums[-1] or cap and nums[-1]>cap:
            status='頁碼待核'
    return book,title,loc+unit,status

def blocks(text):
    field=header=''
    start=0
    body=[]
    for i,l in enumerate(text.splitlines()+['## 結束'],1):
        if l.startswith('## ') or l.startswith('《') and not re.search('》[雲云曰]：$',l) and l.endswith(('：',':')):
            if field and (body or header):
                yield field,header,start,i-1,'\n'.join(body)
            body=[]
            start=i
            if l.startswith('## '):
                field=l[3:].strip()
                header=''
            else:
                header=l
        elif l.strip() and l.strip() not in ('原文未提及','無'):
            if header=='《七政四餘命學》首批卡片：' and body and re.search(r'正文第[、—0-9]+頁.*）$',body[-1]):
                yield field,header,start,i-2,'\n'.join(body)
                start=i-1
                body=[]
            body.append(l.strip())

def category(n,fields,chart):
    if n in pilot:
        return pilot[n]
    if chart:
        return '圖表待核對'
    name=n[:-3]
    core,rule,steps,example=fields
    if re.search('命例|命造|命譜|案例|第[0-9]+頁例|實例|命圖解|四柱附文',name) or example and not (core or rule or steps):
        return '命例'
    if steps:
        return '規則'
    verse=re.sub(r'^[^：\n]{1,12}：','',rule or core)
    lines=re.split('[，。！？、；\n]+',verse.strip('，。！？；\n'))
    if not example and rule and not core and len(lines) in (1,2) and len(set(map(len,lines)))==1 and len(lines[0]) in (5,7) and re.fullmatch('[一-鿿]+',''.join(lines)):
        return '單句詩訣'
    if core and not re.search('取法|起法|推法|安法|如何|算法|查法',name):
        return '術語'
    if rule or core:
        return '規則'
    return '其他'

def write(name,header,rows):
    with name.open('w',newline='') as f:
        w=csv.writer(f,delimiter='\t',lineterminator='\n')
        w.writerow(header.split())
        w.writerows(rows)

cards=[]; segments=[]; groups=defaultdict(list); sums=[]; count=Counter(); excerpts=defaultdict(set)
for p in sorted(K.rglob('*.md')):
    raw=p.read_bytes()
    sums.append([p.name,hashlib.sha256(raw).hexdigest()])
    s=raw.decode()
    assert s.splitlines()[0]=='#七政四餘' and tuple(re.findall('^## (.*)',s,re.M))==FIELDS,p
    books=set(); titles=set(); sources=set(); states=set(); values=defaultdict(list)
    for field,h,start,end,body in blocks(s):
        chart='原文以圖表呈現' in body
        literal=re.sub(r'原文以圖表呈現[。；，]?','',body).strip()
        if literal:
            values[field].append(literal)
        original_literal=literal
        for part in re.split('；(?=《)',h):
            literal=original_literal
            book,title,loc,status=locate(part)
            if status=='缺頁待核' and book=='五星捷要便覽':
                row=jieyao.get((p.name,start,title,sums[-1][1]))
                if row:
                    _,_,loc,status=locate('《'+book+'》第'+row['PDF實頁']+'頁')
                    if status=='可搜尋' and row['查核']!='定位通過':
                        status=row['查核']
                    # 兩卡的末句都沒有明示主語，只保留第 1 頁可定位的摘要。
                    if title=='辰酉二宮' and start==11 and p.name in ('辰宮.md','酉宮.md'):
                        literal,sep,rest=body.partition('遇火羅')
                        assert sep and literal.strip() and rest.strip()=='嫌消爍，逢木克耗，俱無足取。'
                        literal=literal.strip().rstrip('；')
                        _,_,loc,status=locate('《'+book+'》第1頁')
                        assert status=='可搜尋'
                        allowed.append([p.name,start,book,loc,literal])
            if status=='缺頁待核' and book=='七政四餘命學':
                tail=re.search(r'（(?:《七政四餘命學》)?正文第([、—0-9]+)頁(?:“[^”]*”)?）$',body)
                if tail and verified.get((p.name,start,sums[-1][1]))==tail[1]:
                    book,title,loc,status=locate('《'+book+'》第'+tail[1]+'頁')
                elif not tail and (row:=reviewed.get((p.name,start,sums[-1][1]))):
                    book,title,loc,status=locate('《'+book+'》第'+row['實頁']+'頁')
                    if status=='可搜尋' and row['類型']!='摘要':
                        status='例證範圍待核'
            approved=chart_text.get((p.name,start,book,sums[-1][1])) if chart else None
            if approved:
                literal=approved['僅可搜尋文字']
                assert literal in body and '圖表' not in literal
                _,_,loc,status=locate('《'+book+'》第'+approved['依據頁'])
                assert status=='可搜尋'
                allowed.append([p.name,start,book,loc,literal])
            if book:
                books.add(book)
                if title: titles.add(book+'：'+title)
                if loc: sources.add((book,loc))
            if not h: status='無來源'
            if not norm(literal): status='圖表待核對' if chart else '無實文'
            elif chart and not approved and '原文以圖表呈現' not in body.splitlines():
                rowkey=(p.name,start,book,sums[-1][1])
                status=tables8.get(rowkey,yujing.get(rowkey,'圖文混合待核'))
            if status=='可搜尋' and len(norm(literal))>=12:
                excerpts[norm(literal)].add((book,loc,p.name,start))
            states.add(status)
            segments.append([p.name,field,start,end,book,title,loc,status])
    fields=['\n'.join(values[k]) for k in FIELDS]
    pure='圖表待核對' in states and not norm(''.join(fields))
    cat=category(p.name,fields,pure)
    dest='圖表待核對' if pure else '可搜尋' if '可搜尋' in states else '待我決定'
    row=[p.name,'；'.join(sorted(books)) or '未標示','；'.join(sorted(titles)) or '未標示',cat,dest,'']
    cards.append(row)
    if len(sources)==1 and len(books)==1 and dest=='可搜尋' and states<= {'可搜尋','無實文'}:
        groups[(tuple(sources),norm(s))].append(row)
    count.update(books)
assert len(cards)==len(set(r[0] for r in cards)) and set(pilot)<=set(r[0] for r in cards)
dups=[]; spans=[]
for (refs,_),group in groups.items():
    for row in group[1:]:
        if len(set(re.findall(r'\d+',refs[0][1])))!=1 or not refs[0][1].endswith('頁'):
            spans.append([row[0],group[0][0],*refs[0]])
            continue
        row[-1]=group[0][0]
        dups.append([row[0],row[-1],*refs[0]])
write(D/'卡片分類.tsv','卡片檔名 書名 篇名 類別 去向 重複於',cards)
write(O/'圖文搜尋範圍.tsv','卡片 起行 書名 定位 僅可搜尋文字',allowed)
write(O/'逐段定位.tsv','卡片檔名 欄位 起行 迄行 書名 篇名 定位 狀態',segments)
write(O/'卡片雜湊.tsv','卡片檔名 SHA256',sums)
write(O/'完全重複候選.tsv','卡片檔名 暫留卡片 書名 定位',dups)
write(O/'待核對.tsv','卡片檔名 欄位 起行 迄行 書名 篇名 定位 狀態',[r for r in segments if r[-1]!='可搜尋'])
print(len(cards),len(segments),len(dups),Counter(r[3] for r in cards),Counter(r[4] for r in cards),Counter(r[-1] for r in segments),len(count))
write(O/'同範圍同文.tsv','卡片檔名 對照卡片 書名 定位',spans)
cross=[sorted(v) for v in excerpts.values() if len({x[0] for x in v})>1]
write(O/'多書同文候選.tsv','群號 書名 定位 卡片檔名 起行',
      [[i,*item] for i,group in enumerate(cross,1) for item in group])
write(O/'書名統計.tsv','書內題名 涉及卡片數',sorted(count.items()))
assert all(r[4] in ('可搜尋','圖表待核對','待我決定') for r in cards)
assert set(r[0] for r in segments)==set(r[0] for r in cards)
def stats(rows,col):
    return '、'.join(f'{k} {v:,}' for k,v in sorted(Counter(r[col] for r in rows).items()))
(O/'分類報告.md').write_text(f"""# 階段 2 全庫分類草稿

執行 `python -B tools/classify_cards.py` 可重建本表。只讀卡名與四欄判斷用途，另依帳本、逐書總題與講義段號篩選可引用範圍。E0 結構檢查，未逐張人工驗收。

- [六欄分類](../卡片分類.tsv)共 {len(cards):,} 張。{stats(cards,3)}。
- 每張恰有一個去向。{stats(cards,4)}。
- [來源定位](逐段定位.tsv)共 {len(segments):,} 筆，一段並列多個出處時分列。{stats(segments,7)}。
- [書名統計](書名統計.tsv)按卡內書名計算，跨書卡會重複計入。[卡片雜湊](卡片雜湊.tsv)記錄原始位元組。
- [第九輪核對](第九輪核對.tsv)同段多書依各書原頁分開判斷。
- [第八輪表格核對](第八輪表格核對.tsv)區分表頭和獨立文字。表頭不當作獨立取法。
- [玉鏡表名核對](玉鏡表名核對.tsv)僅比對表題及列項，表名待核及圖表待核對均不可引用。
- [圖文搜尋範圍](圖文搜尋範圍.tsv)列出的段落只可搜尋所列字串，表中值未提取。
- [捷要實頁](捷要實頁.tsv)按卡片雜湊、起行與篇名定位，短語核實不代表全文照錄。
- [命學實頁](命學實頁.tsv)逐段核對段尾正文頁與 PDF 短語位置，僅同卡雜湊相符才採用。另見[命學段落複核](命學段落複核.tsv)，由原頁定位無段尾頁碼的摘要，例證範圍待核者不開放。定位不代表逐字相同，摘要不得當原文引用。
- [待核對](待核對.tsv)含正常缺載欄位，並非每筆都須人工處理。整卡可搜尋只代表至少一段合格，引用僅限逐段表可搜尋列。有獨立圖表標記且另有錄文時只取錄文，不推論圖中資訊。
- 保留[單本快照](../階段2試跑/卡片分類.tsv)的 {len(pilot)} 張人工用途。其他先辨純圖表、命例標題或僅例子有實文、步驟，再以規則欄獨立五七言或對句找詩訣，定義優先歸術語。短句、命例與多用途卡仍可能誤分。
- [同書同頁候選](完全重複候選.tsv) {len(dups)} 筆，僅單一來源、相同單頁、全卡正規化相同才填重複於。暫列第一個檔名供比對，不隱藏任何卡。不同標題可能共用命例，不代表可以刪除。
- [同範圍同文](同範圍同文.tsv) {len(spans)} 筆另列，不能斷定在同一頁。[多書同文](多書同文候選.tsv) {len(cross)} 群，僅取正規化後至少 12 字的相同錄文。只用試跑已核三個短語、標點與空白，不解釋為同義。
- 近似文字分群另見[去重報告](../去重報告.md)。未完成同名異義與衝突裁決、其他書異體字原頁驗證。未改卡、未刪卡，未建正式搜尋索引。
""")
