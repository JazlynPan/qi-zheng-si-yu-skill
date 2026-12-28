"""離線查詢。先依 requirements.txt 安裝 OpenCC。
目錄：正規化與倒排查詢、段落排序、別名、引文與命例、命令列。
"""
import argparse,json,re
from pathlib import Path
from opencc import OpenCC
root=Path(__file__).resolve().parents[1]
cc=OpenCC('t2s')
pairs=[]
for line in (root/'references/variants.md').read_text().splitlines():
    if line.startswith('|') and '](../knowledge/' in line:
        x,y=line.split('|')[1:3]
        if '「' in y:
            x,y=re.findall('「([^」]+)」',y)[0],line.split('|')[3].split('／')[0]
        for phrase in y.split('／'):
            pairs.append((cc.convert(phrase),cc.convert(x)))
from functools import lru_cache
@lru_cache(maxsize=150000)
def norm(s):
    s=cc.convert(s)
    for a,b in pairs:
        s=s.replace(a,b)
    return re.sub(r'\W','',s)
def candidates(query):
    import sqlite3,struct,zlib,hashlib
    base=root/'index'
    if not query or not (base/'search.sqlite').exists():
        with (base/'cards.jsonl').open() as f:
            for line in f: yield line,None
        return
    db=sqlite3.connect((base/'search.sqlite').as_uri()+'?mode=ro',uri=True)
    meta=dict(db.execute('select * from meta'))
    for path in [base/'cards.jsonl',root/'references/variants.md']:
        if hashlib.sha256(path.read_bytes()).hexdigest()!=meta[path.name]:
            raise ValueError('索引版本不同，請重建')
    q=norm(re.sub('《[^》]+》','',query)) or norm(query)
    terms={q[i:i+2] for i in range(len(q)-1)} or {q}
    offsets=set()
    for term in terms:
        row=db.execute('select offsets from postings where term=?',(term,)).fetchone()
        if row:
            offsets.update(x[0] for x in struct.iter_unpack('<I',zlib.decompress(row[0])))

    with (base/'cards.jsonl').open('rb') as f:
        for pos in sorted(offsets):
            f.seek(pos)
            buf=db.execute('select body from normalized where pos=?',(pos,)).fetchone()[0]
            yield f.readline(),json.loads(zlib.decompress(buf))
    db.close()

def load(other=False,query=None):
    for line,fields in candidates(query):
        c=json.loads(line)
        if c['重複於'] or c['狀態']=='待我決定' or (not other and c['適用範圍']!='七政四餘'):
            continue
        title=fields[0] if fields else norm(c['標題'])
        for i,s in enumerate(c['引文']):
            if s['定位'] and (s['文字'] or s['狀態']=='圖表待核對'):
                if fields:
                    yield c,title,s,fields[2*i+1],fields[2*i+2]
                    continue
                yield c,title,s,norm(s['文字']),norm(s['書名']+s['篇名'])
def route(query):
    t=norm(query)
    if '罗' in t and '计' in t and '夹' in t and ('身' in t or '命' in t):
        return '進04','罗计永远相对180度夹辅穿钓'
    if '恩' in t and '忌' in t and ('同类' in t or '为恩' in t and '为忌' in t):
        return '進07','同类为恩同类为忌'
    if '朝君' in t and ('划度' in t or '煞星' in t):
        return '進05','朝君划度'
    if '庙' in t and any(g in t for g in ('旺','陷','乐宫','入庙')):
        return '原10','入庙归垣升殿'
    if '命宫' in t and any(g in t for g in ('无星','没有星','空宫')):
        return '', '本位无星'
    return '', ''

def same_passage(card, matches):
    # 只連到本卡、同書篇及同頁範圍內重收短句的規則，不把鄰卡視為原段。
    pointers=[]
    for s in matches:
        if s['欄位']!='核心概念' or not s['文字']:
            continue
        short=norm(s['文字'].partition('\n')[2])
        if not 5<=len(short)<80:
            continue
        for rule in card['引文']:
            if (rule['欄位']!='使用規則' or not rule['文字'] or
                    any(s[k]!=rule[k] for k in ('書名','篇名','定位'))):
                continue
            body=norm(rule['文字'].partition('\n')[2])
            if len(body)>len(short) and body.startswith(short):
                pointers.append({'書名':s['書名'],'定位':s['定位'],'概念起行':s['起行'],
                                 '規則起行':rule['起行']})
    return pointers

def page_lookup(query, other=False):
    """指定單書實頁時按段落定位，圖表只回傳索引標記。"""
    match=re.search(r'《([^》]+)》\s*第?\s*([0-9０-９]+)\s*[頁页]', query)
    if not match or query.count('《')!=1:
        return None
    name,page=norm(match[1]),int(match[2])
    if not name or not page:
        return '', iter(())
    text=query[:match.start()]+query[match.end():]
    def located():
        for line in (root/'index/cards.jsonl').open():
            card=json.loads(line)
            if (card['重複於'] or card['狀態']=='待我決定' or
                    (not other and card['適用範圍']!='七政四餘')):
                continue
            for s in card['引文']:
                if s['狀態'] not in ('可搜尋','圖表待核對','圖文混合待核'):
                    continue
                if '頁' not in s['定位'] or not any(int(a)<=page<=int(b or a)
                      for a,b in re.findall(r'(\d+)(?:[—–至-](\d+))?',s['定位'])):
                    continue
                if name!=norm(s['書名']):
                    continue
                if s['狀態']!='可搜尋':
                    s={**s,'文字':''}
                yield card,norm(card['標題']),s,norm(s['文字']),norm(s['書名']+s['篇名'])
    return text,located()

def search(query,data=None,limit=10,other=False,*,required_term=None,card_id=None):
    topic,extra=route(query)
    refs=set()
    if topic:
        for row in (root/'index/topics.jsonl').read_text().splitlines():
            item=json.loads(row)
            if item['題號']==topic:
                refs={(r['id'],r['書名'],r['起行']) for r in item['證據']}
    page=page_lookup(query,other) if data is None else None
    if page:
        query,data=page
    elif data is None:
        data=load(other,query+extra)
    q=norm(query)
    if not q and page is None:
        return []
    books=[norm(x) for x in re.findall('《([^》]+)》',query)]
    if books:
        q=norm(re.sub("《[^》]+》","",query)) or q
    grams={q[i:i+2] for i in range(len(q)-1)}
    best={}
    for c,title,s,t,h in data:
        if card_id and c["id"]!=card_id:
            continue
        if books and not any(b in norm(s['書名']) for b in books):
            continue
        if required_term and required_term not in t and required_term not in title:
            continue
        exact=q in title or q in t or q in h
        if not page and not exact and not extra and len(q)<4:
            continue
        score=100*(q==title)+40*(q in title)+20*exact
        if page:
            score+=1
            if s['狀態'] in ('圖文混合待核','圖表待核對') and any(k in q for k in ('图','表','盘','栏')):
                score+=50
        score+=sum(2*(g in title)+3*(g in t)+(g in h) for g in grams)
        if len(title)>=2 and title in q:
            score+=8
        # 僅限詢問疾厄，避免將疾厄條文排在一般命身度定義之前。
        if ('命度' in q and '身度' in q and ('疾厄' in q or '带疾' in q)
                and '先看命度身度' in t and ('带疾' in t or '疾厄' in t)):
            score+=20
        if extra=='本位无星' and extra in t:
            score+=22
        if (c['id'],s['書名'],s['起行']) in refs:
            score+=12
        if topic in ('進04','進07'):
            bridges=['罗计永远是相对','夹辅穿钓'] if '罗' in extra else ['同类为恩','同类为忌']
            if any(word in t for word in bridges):
                score+=60
        if not score:
            continue
        k=c['id']
        if k not in best or best[k][0]<score:
            best[k]=(score,c,[s])
        elif best[k][0]==score:
            best[k][2].append(s)
    out=[]
    for _,c,ss in sorted(best.values(),key=lambda a:-a[0])[:limit]:
        r={k:c[k] for k in ('id','標題','檔案路徑','狀態','鄰句')}
        cautions=[{'起行':s['起行'],'限制':s['引用限制']} for s in ss if '引用限制' in s]
        if cautions:
            r['逐段限制']=cautions
        matched_books = {s['書名'] for s in ss}
        matched_sections = {(s['書名'],s['篇名']) for s in ss if s['文字'] and s['篇名']}
        r['鄰句'] = [n for n in r['鄰句'] if (n['書名'],n['篇名']) in matched_sections]
        if topic:
            r['查證提醒']={
                '進04':'先分清相鄰夾與攔截，講義和古籍分列。',
                '進05':'同頁並列不足以判定抵消或互不影響。',
                '進07':'分書列出恩與忌，無祖本證據不得按票數定訛。',
                '原10':'區分入廟、樂宮及得時條件。'}[topic]
        r['引文起行']=[s['起行'] for s in ss]
        if '命度' in q and '身度' in q and any(s['書名']=='司臺曆數袖裡璇璣' and '先看命度身度' in norm(s['文字']) and '疾厄' in s['文字'] for s in ss):
            r['查證提醒']='此處論疾厄，命度與身度並看，未指定兩者之間的先後。'
        r['出處']=[s['書名']+' '+s['定位'] for s in ss]
        # 同一張卡可能收錄同書多處。排序最高的引文不可代表全卡。
        sources = [s['書名']+' '+s['定位'] for s in c['引文']
                   if s['書名'] in matched_books and s['定位'] and s['文字']]
        r['同書其他可搜尋出處'] = list(dict.fromkeys(x for x in sources if x not in r['出處']))
        r['核心概念']='原文未提及'
        for s in ss:
            if s['文字'] and s['欄位']=='核心概念' and '引用限制' not in s:
                r['核心概念']=s['文字'].split('。')[0]
                break
        if all(not s['文字'] for s in ss):
            r['說明']='此段原文為圖表，內容未提取' if page else '此卡原文為圖表，內容未提取'
        elif c['狀態']=='多書同文':
            r['說明']='多書同文候選，請逐段確認出處'
        pointers=same_passage(c,ss)
        if pointers:
            r['同段規則']=pointers
        if any(re.search('濤注|涛注|整理者附文|編者按',s['文字']) for s in ss):
            r['引文提醒']='含整理者文字，須區分正文與按語，無法分清時不直引。'
        if any(re.search('六壬|奇門遁甲|太乙神數|紫微斗數|梅花易數|鐵板神數|六爻納甲',s['文字']) for s in ss):
            r['範圍提醒']='命中其他術數字樣，先核對語境，不作七政四餘通則。'
        if len((root/c['檔案路徑']).read_text())>6000:
            r['命中段落']=[p for s in ss if '只供定位' not in s.get('引用限制','') for p in s['文字'].splitlines() if q in norm(p)]
        out.append(r)
    return out
def query_aliases():
    for line in (root/'references/query_aliases.md').read_text().splitlines():
        if line.startswith('|'):
            fields=line.strip('|').split('|')
            if len(fields)==5 and fields[3].isdigit():
                yield fields

def expanded_search(query,limit=10,other=False,debug=False):
    """保留原查詢，限一次加查。只擴展第一個符合的詞，避免任意組合。"""
    primary=search(query,limit=limit,other=other)
    pieces=re.split(r'(《[^》]*》)',query)
    for term,alt,cid,start,_ in query_aliases():
        pattern='|'.join(map(re.escape,sorted({term,cc.convert(term)})))
        if not any(re.search(pattern,x) for x in pieces[::2]):
            continue
        sub=''.join(re.sub(pattern,alt,x) if i%2==0 else x for i,x in enumerate(pieces))
        secondary=search(sub,limit=limit,other=other,required_term=norm(alt))
        if debug:
            import sys
            print(json.dumps({'原查詢':query,'加查':sub,'依據':[cid,int(start)],
                              '原前五':[r['id'] for r in primary[:5]],
                              '加查前五':[r['id'] for r in secondary[:5]]},ensure_ascii=False),file=sys.stderr)
        # 預留至多兩席供補充，不動原前五順位。原查詢的證據不可換成別名命中段。
        seen={r['id'] for r in primary}
        more=[r for r in secondary if r['id'] not in seen
              and r.get('說明')!='此卡原文為圖表，內容未提取'][:2]
        keep=max(min(5,limit),limit-len(more))
        for r in more:
            r['別名加查']={'輸入':term,'加查':alt,'依據卡':cid,'起行':int(start)}
        return (primary[:keep]+more)[:limit]
    return primary

def review_signals(entry):
    """標記已開放節選中的條件。只作閱讀提示，不改原文及相關度。"""
    if entry.get('狀態')!='可搜尋' or entry.get('引用限制'):
        return entry
    checks=(
        ('原注',r'原注[：:]|^注[：:]'),
        ('晝夜',r'[日晝昼夜](?:生|誕)|誕[晝昼夜]|[晝昼夜](?:照|則)|[晝昼]夜|日裡生'),
        ('條件與救應',r'若|惟|但|反|除|救|然|倘|方可|始可|強時|有救|可解|不伏逆|伏逆者|不得時'),
        ('四時',r'[春夏秋冬][令月季生]|孟[春夏秋冬]|仲[春夏秋冬]|季[春夏秋冬]'),
        ('度與限',r'同度|同在度|行限|限度|行[一二三四五六七八九十]?[金木水火土]度|逢[金木水火土]'))
    flags={}
    for label,lines in [('正文',entry.get('文字','').splitlines()),('鄰行',entry.get('同段鄰行',[]))]:
        previous=''
        for line in lines:
            if not line.strip() or line.strip().startswith(('《','【','濤注','涛注','編者按','编者按','整理者附文')):
                previous=''
                continue
            parts=re.split('濤注|涛注|編者按|编者按|整理者附文',line.strip(),1)
            text=parts[0]
            # 僅提示完整正文內斷行的雙字詞。節選和鄰行可能不相連。
            split_day=previous in ('日','晝','昼','夜') and text.startswith(('生','誕'))
            previous=text[-1:] if label=='正文' and not entry.get('節選提醒') and len(parts)==1 else ''
            for key,pattern in checks:
                if re.search(pattern,text) or (key=='晝夜' and split_day):
                    flags.setdefault(key,[])
                    if label not in flags[key]:
                        flags[key].append(label)
    return {**entry,'回查提示':flags} if flags else entry


def attach_context(entry, source, selected, *, hit_indices=None):
    """附帶同一引文內的原注與反轉行，不把鄰行拼成原句。"""
    if source.get('引用限制') or source['狀態']!='可搜尋':
        return
    lines=source['文字'].splitlines()
    hits=set(selected.splitlines())
    nearby={}
    heads=set()
    heading=None
    for i,line in enumerate(lines):
        if re.match(r'《|【|編按|編者按|编者按|濤注|涛注|整理者附文|第[０-９0-9]+頁',line.strip()):
            heading=None
            continue
        if line.strip() and heading is None:
            heading=line.strip()
        matched=i in hit_indices if hit_indices is not None else line in hits
        if not line.strip() or not matched:
            continue
        if heading and heading not in hits:
            heads.add(heading)
        for step in (1,-1):
            for distance in (1,2,3):
                j=i+step*distance
                if not 0<=j<len(lines):
                    break
                other=lines[j].strip()
                if not other or re.match(r'《|【|編按|編者按|编者按|濤注|涛注|整理者|第[０-９0-9]+頁',other):
                    break
                # 上一行若已完句，避免把前一條的注解誤配給命中句。
                if step<0 and re.search(r'[。！？]$',other):
                    break
                follows=step>0 and not re.search(r'[。！？]$',lines[j-1].strip())
                if (step>0 or distance>1) and not follows and not re.match(r'原注|注[：:]|若|但|惟|反|除|救|然|倘|忌|[日晝昼夜](?:生|誕)|誕[晝昼夜]|[晝昼夜]則',other):
                    break
                if other not in hits:
                    nearby[j]=other
    if len(heads)==1:
        entry['段首主詞']=next(iter(heads))
        entry['段首提醒']='僅供核對主詞，勿拼接直引。'
    if nearby:
        priority=sorted(nearby,key=lambda j:(not re.match(r'原注|注[：:]',nearby[j]),j))
        entry['同段鄰行']=[nearby[j] for j in sorted(priority)]
        entry['鄰行提醒']='僅供回查，勿拼接。多頁段未必同頁，須核主詞、原注及條件。'


def quota(rows,cap,limit):
    counts={}
    kept=[]
    for row in rows:
        books={p.rsplit(' ',1)[0] for p in row['出處']}
        if cap and any(counts.get(b,0)>=cap for b in books):
            continue
        for b in books:
            counts[b]=counts.get(b,0)+1
        kept.append(row)
        if len(kept)>=limit:
            break
    return kept


def multi_search(terms,limit,card_id,details):
    """所有詞均須命中。先找近距離原句，再放寬至同段。"""
    terms=list(dict.fromkeys(terms))
    if len({norm(t) for t in terms})<2 or any(not norm(t) for t in terms):
        raise ValueError('多詞查詢需提供不同實詞')
    trace=[]
    def attempt(words):
        if len(set(map(norm,words)))<2:
            return []
        trace.append(['同行近距離',words])
        rows=condition_search(words,limit,card_id,details)
        if rows:
            return rows
        trace.append(['同段分查',words])
        tokens=list(map(norm,words))
        best={}
        for card,title,s,t,_ in load(False,max(tokens,key=len)):
            if ((card_id and card_id!=card['id']) or s['狀態']!='可搜尋'
                    or s.get('引用限制') or not all(w in t for w in tokens)):
                continue
            # 找到能包住全部詞的最短行距，保留原始行號順序。
            lines=s['文字'].splitlines()
            last={}
            window=None
            for i,line in enumerate(lines):
                if line.strip().startswith(('《','【','濤注','涛注','編者按','整理者附文')):
                    last.clear()
                    continue
                for w in tokens:
                    if w in norm(line):
                        last[w]=i
                if len(last)==len(tokens):
                    width=i-min(last.values())
                    if window is None or width<window[0]:
                        window=width,sorted(set(last.values()))
            if not window:
                continue
            score=(sum(w in title for w in tokens),s['欄位']=='使用規則',-window[0])
            if card['id'] not in best or score>best[card['id']][0]:
                best[card['id']]=(score,card,s,[lines[i] for i in window[1]])
        result=[]
        for score,card,s,selected in sorted(best.values(),key=lambda x:x[0],reverse=True)[:limit]:
            r={k:card[k] for k in ('id','標題','狀態','檔案路徑')}
            r.update(引文起行=[s['起行']],出處=[s['書名']+' '+s['定位']],提醒='同段未必同句，不可推定合論')
            if details:
                entry={**s,'文字':'\n'.join(dict.fromkeys(selected)),'節選提醒':'分行命中，不可拼接直引'}
                attach_context(entry,s,entry['文字'])
                r['引文']=[review_signals(entry)]
            result.append(r)
        return result
    rows=attempt(terms)
    if not rows:
        for term,alt,*_ in query_aliases():
            if norm(term) in map(norm,terms):
                rows=attempt([alt if norm(x)==norm(term) else x for x in terms])
                if rows:
                    break
    return rows,trace


def evidence(results, query, case_terms=None):
    """僅從搜尋已命中的卡片，取出有定位的開放段落。"""
    wanted={r['id']:r for r in results}
    if not wanted:
        return []
    found={}
    with (root/'index/cards.jsonl').open() as f:
        for line in f:
            if not any(cid in line for cid in wanted):
                continue
            card=json.loads(line)
            cid=card['id']
            if cid in wanted:
                found[cid]=card
            if len(found)==len(wanted):
                break
    output=[]
    for cid,r in wanted.items():
        card=found[cid]
        starts=set(r['引文起行'])
        starts.update(p['規則起行'] for p in r.get('同段規則',[]))
        excerpts=[]
        long_card=len((root/card['檔案路徑']).read_text())>6000
        for s in card['引文']:
            if s['起行'] not in starts or s['書名']+' '+s['定位'] not in r['出處']:
                continue
            entry={k:s[k] for k in ('書名','篇名','定位','欄位','起行','狀態','引用限制') if k in s}
            if s['狀態']=='可搜尋' and '只供定位' not in s.get('引用限制',''):
                body=s['文字']
                if long_card:
                    keyword=norm(re.sub(r'《[^》]+》(?:\s*第?\s*[0-9０-９]+\s*[頁页])?', '', query))
                    keywords=[keyword,norm(r.get('別名加查',{}).get('加查',''))]
                    if case_terms:
                        body='\n'.join(t for t in body.splitlines() if all(norm(k) in norm(t) for k in case_terms))
                    else:
                        body='\n'.join(t for t in body.splitlines() if any(k and k in norm(t) for k in keywords))
                    attach_context(entry,s,body)
                    entry['節選提醒']='長卡只取含詞段。未見完整條件時，請縮短查詞再查。'
                if body:
                    entry['文字']=body
            elif s['狀態'] in ('圖表待核對','圖文混合待核'):
                entry['說明']='原文為圖表，內容未提取'
            excerpts.append(review_signals(entry))
        output.append({**{k:v for k,v in r.items() if k not in ('核心概念','命中段落','同書其他可搜尋出處')},
                       '類別':card['類別'],'引文':excerpts})
    return output

def cases(star, palace):
    # 只作定位，不推斷兩個詞屬於同一人或同一配置。
    terms=[norm(star),norm(palace)]
    if not all(terms):
        raise ValueError('請提供星曜及宮位')
    return (row for row in load(False,star+palace)
            if row[0]['類別']=='命例' and row[2]['狀態']=='可搜尋'
            and '只供定位' not in row[2].get('引用限制','') and all(t in row[3] for t in terms)
            and not re.search('六壬|奇門遁甲|太乙神數|紫微斗數|梅花易數|鐵板神數|六爻納甲', row[2]['文字'])
            and any(all(t in norm(line) for t in terms) for line in row[2]['文字'].splitlines()))

def condition_search(terms, limit=10, card_id=None, details=False):
    """同一原文行內的近距離共現，只供核對條件，不推定因果。"""
    words=list(dict.fromkeys(map(norm,terms)))
    if len(words)<2 or not all(words):
        raise ValueError('請給至少兩個不同實詞')
    anchor=max(words,key=len)
    best={}
    for c,title,s,t,_ in load(False,anchor):
        if card_id and c['id']!=card_id:
            continue
        if s['狀態']!='可搜尋' or s.get('引用限制') or not all(w in t for w in words):
            continue
        for line in s['文字'].splitlines():
            if line.startswith('《') and line.endswith(('：',':')):
                continue
            text=norm(line)
            if not all(w in text for w in words):
                continue
            hits=sorted((m.start(),w) for w in words for m in re.finditer(re.escape(w),text))
            last={}
            for pos,w in hits:
                last[w]=pos
                if len(last)<len(words):
                    continue
                left=min(last.values())
                right=max(i+len(key) for key,i in last.items())
                if right-left>80:
                    continue
                score=(s['欄位']=='使用規則',left-right,any(k in title for k in words),-len(text))
                if c['id'] not in best or score>best[c['id']][0]:
                    best[c['id']]=(score,c,s,line)
    out=[]
    for _,c,s,line in sorted(best.values(),key=lambda x:x[0],reverse=True)[:limit]:
        result={k:c[k] for k in ('id','標題','狀態','檔案路徑')}
        result.update(引文起行=[s['起行']],出處=[s['書名']+' '+s['定位']],
                      提醒='同列不代表直接合論，須核對適用範圍及例外。')
        if details:
            if len((root/c['檔案路徑']).read_text())>6000:
                original=s
                s={**s,'文字':line,'節選提醒':'長卡僅列命中行，條件不足請另查。'}
            if s.get('節選提醒'):
                attach_context(s,original,line)
            result['引文']=[review_signals(s)]
        out.append(result)
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('query', nargs='?')
    p.add_argument('more',nargs='*',help='分開輸入多個實詞，限同段')
    p.add_argument('--per-book',type=int,help='每種書名最多幾張卡')
    p.add_argument('--topic', choices=['原10','進04','進05','進07'])
    p.add_argument('--other',action='store_true')
    p.add_argument('--aliases',action='store_true',help='另查有明文依據的星名，保留原前五')
    p.add_argument('--debug',action='store_true',help='顯示別名查詢及前五筆 ID')
    p.add_argument('--limit',type=int,default=10)
    p.add_argument('--evidence',action='store_true',help='只讀命中的開放引文，最多五張')
    p.add_argument('--id',help='限本次查詞命中的卡片 ID')
    p.add_argument('--cases',nargs=2,metavar=('星曜','宮位'),help='查含兩詞的命例候選')
    p.add_argument('--conditions',nargs='+',help='在同一原文行內查至少兩個鄰近實詞')
    a=p.parse_args()
    if a.limit<1:
        p.error('筆數須大於零')
    if a.per_book is not None and a.per_book<1:
        p.error('每書配額須為正整數')
    limit=min(5,a.limit) if a.evidence else a.limit
    depth=max(100,limit*5) if a.per_book else limit
    if a.more:
        if a.other or a.aliases or a.topic or a.cases or a.conditions:
            p.error('多實詞查詢限一般模式')
        terms=[a.query,*a.more]
        if any('《' in t or '》' in t for t in terms):
            p.error('指定書目請將完整查詢放在同一組引號中')
        try:
            results,trace=multi_search(terms,depth,a.id,a.evidence)
        except ValueError as error:
            p.error(str(error))
        if not results:
            import sys
            print(json.dumps({'search_trace':trace,'提醒':'未命中，請分詞補查'},ensure_ascii=False),file=sys.stderr)
        for row in quota(results,a.per_book,limit):
            print(json.dumps({**row,'search_trace':trace},ensure_ascii=False))
        raise SystemExit
    if a.conditions:
        if a.query or a.other or a.aliases or a.topic or a.cases:
            p.error('--conditions 不與其他查詢模式混用')
        try:
            rows=quota(condition_search(a.conditions,depth,a.id,a.evidence),a.per_book,limit)
        except ValueError as error:
            p.error(str(error))
        for row in rows:
            row['search_trace']=[['同行近距離',a.conditions]]
            print(json.dumps(row,ensure_ascii=False))
        raise SystemExit
    if a.cases and (a.query or a.aliases or a.topic or a.other):
        p.error('--cases 只用於七政四餘命例，請另查一般關鍵詞')
    if a.cases:
        a.query=''.join(a.cases)
    if a.topic:
        for line in (root/'index/topics.jsonl').open():
            topic=json.loads(line)
            if topic['題號']==a.topic:
                print(json.dumps(topic,ensure_ascii=False))
                break
        raise SystemExit
    if not a.query:
        p.error('請輸入關鍵詞或指定 --topic')
    limit=min(5,a.limit) if a.evidence else a.limit
    if a.id or a.cases:
        if a.aliases:
            p.error('指定 ID 時請直接查原詞或別名')
        data=cases(*a.cases) if a.cases else None
        results=search(a.query,data=data,limit=depth,other=a.other,card_id=a.id)
    else:
        results=(expanded_search(a.query,max(depth,a.limit),a.other,a.debug) if a.aliases
                 else search(a.query,limit=depth,other=a.other))
    trace=[['原詞正規化',a.query]]
    if not results and not (a.id or a.cases or a.aliases or a.other or '《' in a.query):
        results=expanded_search(a.query,depth)
        trace.append(['別名補查',a.query])
    results=quota(results,a.per_book,limit)
    if a.evidence:
        results=evidence(results,a.query,a.cases)
    if not results and a.debug:
        import sys
        print(json.dumps({'search_trace':trace,'提醒':'未命中，請分詞補查'},ensure_ascii=False),file=sys.stderr)
    for r in results:
        r['search_trace']=trace+([['別名',r['別名加查']['加查']]] if r.get('別名加查') else [])
        print(json.dumps(r,ensure_ascii=False))
