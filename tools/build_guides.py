"""由 build_index.py 在正式索引產生後呼叫，從倉庫根目錄執行。
目錄：格式與摘要、分類與術語、書目及任務覆蓋。
"""
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote
import csv, json, re, itertools

root=Path('qi-zheng-si-yu')
docs=Path('docs')
idx=root/'index'
refs=root/'references'
def rows(path):
    with path.open() as f:
        yield from list(csv.reader(f,delimiter='\t'))[1:]

def write(path,lines):
    path.write_text('\n'.join(lines)+'\n',encoding='utf-8')

def sectioned(path,title,lines):
    result=['# '+title,'','## 目錄','']
    groups=[lines[n:n+500] for n in range(0,len(lines),500)]
    result.extend(f'- [第{i}組](#第{i}組)（{(i-1)*500+1}–{(i-1)*500+len(g)}）' for i,g in enumerate(groups,1))
    for i,g in enumerate(groups,1):
        result+=['',f'## 第{i}組','',*g]
    write(path,result)

def spans(points):
    ranges=[]
    for _,group in itertools.groupby(enumerate(sorted(points)),lambda x:x[1]-x[0]):
        g=[x[1] for x in group]
        ranges.append(str(g[0]) if len(g)==1 else f'{g[0]}–{g[-1]}')
    return '、'.join(ranges) or '無'

def eligible(c,s):
    return (not c['重複於'] and c['適用範圍']=='七政四餘' and c['狀態']!='待我決定'
            and s['狀態']=='可搜尋' and s['文字'] and '只供定位' not in s.get('引用限制',''))

def body_of(s):
    first,sep,tail=s['文字'].partition('\n')
    return tail if sep and first.startswith('《') and ('頁' in first or '段' in first) else s['文字']

def summary(c):
    if c['重複於']:return '同文請查 '+c['重複於']
    if c['適用範圍']!='七政四餘':return '書中附帶術數，預設不列'
    if c['狀態']=='圖表待核對':return '原文為圖表，內容未提取'
    for s in c['引文']:
        if not eligible(c,s) or '引用限制' in s:continue
        text=body_of(s).strip()
        body=next((l.strip() for l in text.splitlines() if l.strip() and l.strip('。') not in ['原文以圖表呈現','原文未提及','無']),'')
        if body:
            sentence=re.split('(?<=[。！？])',body,1)[0]
            return sentence[:55]+('…' if len(sentence)>55 else '')
    return '查原段限制，不列摘句'

tasks=list(rows(docs/'階段5/使用任務.tsv'))
books=list(rows(docs/'階段5/書目依據.tsv'))
ledger={line.split('|')[1]:line.split('|')[4] for line in (docs/'來源清單.md').read_text().splitlines()
        if line.startswith('|') and any(ext in line.lower() for ext in ('.pdf','.docx'))}
assert set(ledger)=={b if b!='—' else a for a,b,*_ in books}
cs=sorted(map(json.loads,(idx/'cards.jsonl').open()),key=lambda c:c['標題'])
dest={name:state for name,book,h,kind,state,dup in rows(docs/'卡片分類.tsv')}
assert len(cs)==len(dest) and all(dest[c['標題']+'.md'] in ('可搜尋','待我決定','圖表待核對') for c in cs)
assert {b for c in cs for b in c['來源書名']}=={r[0] for r in books}
categories=defaultdict(list)
allcards=[]
terms=[]
bybook=defaultdict(Counter)
positions=defaultdict(set)
active=defaultdict(set)
matches=defaultdict(list)
conditions=[[[x for x in branch.split('+')] for branch in rule.split('|')] for _,_,rule in tasks]
for c in cs:
    title=c['標題']
    cid=c['id']
    # 保留中文字，僅編碼 Markdown 路徑特殊字元
    url=''.join(quote(ch) if ch in ' #?()[]%<>' else ch for ch in c['檔案路徑'])
    label=title.replace('[','［').replace(']','］')
    state=dest[title+'.md']
    allcards.append(f'- {cid} [{label}](../qi-zheng-si-yu/{url}) · {c["類別"]} · {state}')
    categories[c['類別']].append(f'- {cid} [{label}](../{url}) · {summary(c)}')
    for b in c['來源書名']:
        bybook[b][state]+=1
    locations=[]
    for s in c['引文']:
        b=s['書名']
        loc=s['定位']
        nums=set()
        for start,end in re.findall(r'(\d+)(?:[—–至-](\d+))?',loc):
            nums.update(range(int(start),int(end or start)+1))
        if s['狀態']!='無實文':
            positions[b].update(nums)
        if not eligible(c,s):continue
        active[b].update(nums)
        locations.append(b+loc)
        if '引用限制' in s:continue
        text=re.sub(r'\s+','',body_of(s))
        for i,branches in enumerate(conditions):
            if i==24 and c['類別']!='命例':continue
            for branch in branches:
                if all(word in text for word in branch):
                    width=max(text.index(w) for w in branch)-min(text.index(w) for w in branch)
                    matches[i].append((cid,title,b,loc,s['起行'],'+'.join(branch),width,len(text)))
    if locations:
        terms.append(f'- {title} · {cid} · '+ '、'.join(dict.fromkeys(locations)))
sectioned(docs/'卡片清單.md',f'卡片清單（{len(cs):,} 張）',allcards)
sectioned(refs/'glossary.md','術語表（以卡名定位，非定義或引文）',terms)
keywords=['# 檢索入口','','先執行搜尋。分類摘句只供找卡，須讀取開放引文、限制及出處再回答。','']
for kind,lines in sorted(categories.items()):
    sectioned(idx/(kind+'.md'),kind+'（定位用摘句）',lines)
    keywords.append(f'- [{kind}]({kind}.md) · {len(lines):,} 張')
keywords+=['','## 常見議題','']+[f'- {name} → {rule.replace("|"," 或 ").replace("+"," ＋ ")}' for _,name,rule in tasks]
write(idx/'keywords.md',keywords)
overview=['# 書籍總覽','','依現有逐書結構核對整理。作者、年代「書中未載」指已核材料未載，未逐冊重查所有序跋。序年不代表成書年。只供辨別來源，不作術數引文。卡數按同一來源的不同卡片計，跨書卡可重計。','',
          '|書名（帳本異題）|作者或編者|年代|內容|體例|關係或版本|PDF 頁數|卡數|','|---|---|---|---|---|---|---:|---:|']
report=['# 階段 5 覆蓋稽核（草稿）','','## 使用任務清單','','依[使用者問題與書目](階段5/使用任務.tsv)先定任務。只查同一開放引文正文的明文字串，排除重複入口、節述、只供定位、附帶術數及未提取項。不同寫法可能漏查。命中僅是候選，不能證明因果、星曜關係或全部條件。','',
        '|任務|候選卡數|代表 ID（最多三張）|','|---|---:|---|']
with (docs/'階段5/任務對照.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow('任務 卡片ID 卡名 書名 定位 起行 命中詞'.split())
    for i,(tag,name,_) in enumerate(tasks):
        candidates=[row[:6] for row in sorted(matches[i],key=lambda r:r[6:])]
        ids=list(dict.fromkeys(r[0] for r in candidates))
        report.append(f'|{tag} {name}|{len(ids)}|'+('、'.join(ids[:3]) or '無同段命中')+'|')
        for row in candidates:w.writerow([tag,*row])
report+=['','[逐段對照](階段5/任務對照.tsv)。無同段命中僅表示上列詞組沒有直接候選，不能用多條拼出通則。','','## 逐書去向與頁碼','','去向沿用卡片分類，跨書卡按書重計。頁碼依卡片所列範圍展開，排除無實文的空欄。圖表指標有定位但不能當文字。末欄列出有定位卻沒有預設可用文字的頁，包含待核、附帶他術等。跨頁標記不保證每頁已逐字收錄。Word 改計段號。','','|來源|可搜尋|圖表|待定|無卡定位頁／段|僅有定位頁／段|','|---|---:|---:|---:|---|---|']
for b,alias,author,era,about,style,relation in books:
    key=alias if alias!='—' else b
    size=ledger[key]
    count=bybook[b]
    fields=[b+(f'（{alias}）' if alias!='—' else ''),author,era,about,style,relation,size,str(sum(count.values()))]
    overview.append('|'+'|'.join('書中未載' if x=='—' and i in (1,2) else x for i,x in enumerate(fields))+'|')
    total=set(range(1,1+(int(size) if size.isdigit() else 253)))
    assert positions[b]<=total,(b,positions[b]-total)
    report.append(f'|{b}|{count["可搜尋"]}|{count["圖表待核對"]}|{count["待我決定"]}|{spans(total-positions[b])}|{spans(positions[b]-active[b])}|')
report+=['','## 尚未驗收','',f'{len(cs):,} 張卡皆有去向。未定位範圍包括序、目錄、空頁或未取文字的內容，不能把每一頁當作缺卡。未以實盤驗證，未對無同段證據的複合題補義。']
write(refs/'書籍總覽.md',overview)
write(docs/'覆蓋稽核.md',report)
print('索引',len(cs),'術語',len(terms),'任務未命中',[t[0] for i,t in enumerate(tasks) if not matches[i]])
