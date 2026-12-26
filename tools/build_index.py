"""從倉庫根目錄執行。只索引階段 2 核准的段落。"""
import csv, json, hashlib, re
from collections import defaultdict
from pathlib import Path
S=Path('qi-zheng-si-yu')
D=Path('docs/階段2全庫')
def rows(p):
    with p.open(encoding='utf-8-sig') as f:
        yield from list(csv.reader(f,delimiter='\t'))[1:]
def uid(n):
    return hashlib.sha256(n.encode()).hexdigest()[:16]
limits={(n,i,b,p):t for n,i,b,p,t in rows(D/'圖文搜尋範圍.tsv')}
multi={r[3] for r in rows(D/'多書同文候選.tsv')}
parts=defaultdict(list)
for n,f,i,j,b,h,p,a in rows(D/'逐段定位.tsv'):
    parts[n].append((f,i,j,b,h,p,a))
# 第39輪：同一待勘校段落分見多張卡，只比對同書同頁的完整段落。
pending_poem='\n'.join((S/'knowledge/六合（源髓歌三命部）.md').read_text().splitlines()[10:14]).strip()
def scope(name):
    # 限於標題明標附帶術數的專卡。合參或正文只提及六壬的卡片另查。
    if '六壬課式' in name or name.endswith(('（六壬）.md', '（霍氏正編附帶六壬）.md',
                                    '（霍氏正編選擇附帶術數）.md')):
        return '其他術數'
    return '七政四餘'

# 每筆只作用於特定書及引文起行。勘校後須重新比對，不沿用舊判讀。
review40={}
repairs43={(r['組號'], r['定位']):r for r in json.loads(Path('docs/勘校修訂/第43輪/三十段.json').read_text())['修訂']}
repairs42={r['組號']:r for r in json.loads(Path('docs/勘校修訂/第42輪/六組修訂.json').read_text())}
for group,book,_,keys,_,_,_,finding,_ in rows(Path('docs/階段3協作/40_原頁查核183組.tsv')):
    for key in keys.split('、'):
        assert (book,key) not in review40
        review40[book,key]=(group,finding)
cards={}
poems=defaultdict(list)
for n,_,_,kind,state,dup in rows(Path('docs/卡片分類.tsv')):
    lines=(S/'knowledge'/n).read_text().splitlines()
    seg=[]
    for f,i,j,b,h,p,a in parts[n]:
        t=''
        if state=='可搜尋' and a=='可搜尋':
            t=limits.pop((n,i,b,p),None)
            if t is None:
                t='\n'.join(lines[int(i)-1:int(j)]).strip()
            if kind=='單句詩訣':
                poems[b,h].append((int(re.search(r'\d+',p)[0]),n))
        if b=='源髓歌' and p=='2—2頁' and t==pending_poem and '源髓歌雲：滾滾桃花遂水飄' in t:
            a,t='引文待勘校',''
        # 第13頁題下明註為整理者用 AI 概括的文字，原表並未轉錄。
        if t and b=='太黅' and p=='13頁' and h in ('赤黃合度·整理者附文','赤黃合度'):
            a,t='整理者附文（不作古籍引文）',''
        if t and (uid(n),b,int(i)) in {
            ('bc579d4eab525d9f','七政四餘命學',17),
            (uid('天花關.md'),'太黅',11),
        }:
            a,t='引文待勘校',''
        mark=review40.pop((b,uid(n)+'@'+i),None)
        if mark and mark[1]=='節述':
            fix=repairs43.pop((mark[0], uid(n)+'@'+i), None)
            if fix:
                if t!=fix['新段'] or p!=fix['頁碼'] or str(S/'knowledge'/n)!=fix['卡片']:
                    raise ValueError(f"{n} 第{i}行與第43輪核定引文或頁碼不符")
                mark=(mark[0],'原頁已修復')
        if mark and mark[0]=='R40-183':
            if hashlib.sha256((S/'knowledge'/n).read_bytes()).hexdigest() != "a4aa5b8278a6a3ae89110343e16f5fb46f8165fd16dd2b0cc7a6538e965d8b33":
                raise ValueError('四元與已核版本不同，請重核原頁')
            mark=(mark[0],'原頁已修復')
        if mark and mark[1]=='條件缺失':
            repair=repairs42.pop(mark[0],None)
            if repair and repair['定位']==uid(n)+'@'+i and t.partition('：\n\n')[2]==repair['核准段落']:
                mark=(mark[0],'原頁已修復')
            else:
                a,t='引文待勘校',''
        entry=dict(書名=b,篇名=h,定位=p,欄位=f,起行=int(i),狀態=a,文字=t)
        if mark:
            entry['原頁核對'],entry['核對結果']=mark
            if mark[1]=='節述':
                entry['引用限制']='節述，不得冒充原句'
            if mark[1]=='字義有別':
                entry['引用限制']='字義待校，只供定位，不可據以回答'
        seg.append(entry)
    # 第42輪核對《三辰通載》308頁。只在完整引文仍開放時隱去同卡的短引。
    if n=='行年.md':
        examples=[s for s in seg if s['書名']=='三辰通載' and s['欄位']=='原文例子'
                  and s['篇名']=='論洞微行年小限' and s['文字']]
        ending='日短月虧仍有災，用茲可以推餘位。'
        for short in examples:
            if short['文字'].endswith('月遇初生吉無比。') and any(
                    full['定位']==short['定位'] and full['文字']==short['文字']+ending
                    for full in examples):
                short.update(狀態='同卡另有完整引文',文字='')
    if state=='可搜尋' and not any(s['文字'] for s in seg):
        state='待我決定'
    raw=n+''.join(s['文字'] for s in seg)
    cards[n]=dict(id=uid(n),標題=n[:-3],類別=kind,來源書名=sorted({s['書名'] for s in seg}),
        涉及星曜=re.findall('太陽|太陰|羅睺|計都|月孛|紫炁|[金木水火土]星',raw),
        涉及宮位=sorted(set(re.findall('(?:命|身|財帛|兄弟|田宅|子女|奴僕|夫妻|疾厄|遷移|官祿|福德|相貌|[子丑寅卯辰巳午未申酉戌亥])宮',raw))),
        流派='未標示',檔案路徑='knowledge/'+n,狀態=state if state!='可搜尋' else ('多書同文' if n in multi else '正常'),
        適用範圍=scope(n),重複於=dup,引文=seg,鄰句=[])
assert not repairs43 and not repairs42 and not review40 and not limits and set(cards)=={p.name for p in (S/'knowledge').glob('*.md')}
review = {(r[1], r[0]): r[10] for r in rows(Path('docs/階段3詩訣第27輪.tsv'))}
# 僅在同書唯一開放段且原篇名空白時採用第 27 輪已核篇題。
for row in rows(Path('docs/階段3詩訣第27輪.tsv')):
    name, book, _, section = row[:4]
    if row[10] != '已核' or not section:
        continue
    matches=[s for s in cards[name]['引文'] if s['書名']==book and s['文字']]
    if len(matches)==1 and not matches[0]['篇名']:
        matches[0]['篇名']=section
for task, name, book, page, section, before, after, quote, status, reason, version in rows(Path('docs/階段3第28輪原頁抽查.tsv')):
    if task.startswith('任務一') or task.startswith('任務二'):
        if status in ('待核', '不可作詩訣鄰句'):
            review[(book, name)] = status
poem_rows = list(rows(Path('docs/階段3詩訣第26輪.tsv')))
by_source = {(r[0], r[1], r[3]): r for r in poem_rows}
for b, h, page, name, prev, nxt, evidence, status in poem_rows:
    if status != '已核' or review.get((b, name), '已核') != '已核':
        continue
    for direction, other, reciprocal in [('前', prev, 5), ('後', nxt, 4)]:
        target = by_source.get((b, h, other))
        if not target or target[reciprocal] != name:
            continue
        if review.get((b, other), '已核') != '已核':
            continue
        if name not in cards or other not in cards:
            continue
        if cards[name]['適用範圍'] != cards[other]['適用範圍']:
            continue
        if not all(any(s['書名'] == b and s['篇名'] == h and s['文字'] for s in cards[n]['引文']) for n in (name, other)):
            continue
        cards[name]['鄰句'].append({'書名': b, '篇名': h, '方向': direction,
                                'id': uid(other), '標題': other[:-3],
                                '路徑': 'knowledge/' + other})
with Path("docs/階段3詩訣定位.tsv").open("w") as f:
    print("書名\t篇名\t起頁\t卡名",file=f)
    for (b,h),group in sorted(poems.items()):
        for p,n in sorted(set(group)):
            print(b,h,p,n,sep="\t",file=f)
with (S/'index/cards.jsonl').open('w',encoding='utf8',newline='\n') as out:
    for c in cards.values():
        print(json.dumps(c,ensure_ascii=False,separators=(',',':')),file=out)
import runpy
for script in ('build_topics','prepare_search','build_guides'):
    runpy.run_path('tools/'+script+'.py')
