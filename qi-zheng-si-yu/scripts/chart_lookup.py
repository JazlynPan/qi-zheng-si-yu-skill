"""個人本命盤查詢。保留正式搜尋，另列可回查的卡號和段落位置。"""
import hashlib
import math
import argparse
import json
from itertools import combinations, islice
import re
import sys

if __package__:
    from . import search as engine, timeline_calc, evidence_routes, evidence_formatter, twelve_step_coverage_gate, chart_fact_faithfulness_gate
else:
    import search as engine, timeline_calc, evidence_routes, evidence_formatter, twelve_step_coverage_gate, chart_fact_faithfulness_gate

STARS = dict(zip('太陽 太陰 金星 木星 水星 火星 土星 羅睺 計都 紫氣 月孛'.split(), '日月金木水火土羅計氣孛'))
FULL={v:k for k,v in STARS.items()}
STARS.update({v:v for v in list(STARS.values())})
STARS['炁']=STARS['紫炁']='氣'
SIGNS='子丑寅卯辰巳午未申酉戌亥'
LODGES='角亢氐房心尾箕斗牛女虛危室壁奎婁胃昴畢觜參井鬼柳星張翼軫'
LODGE_NAMES={x+y for x,y in zip(LODGES,'木金土日月火水'*4)}
TRAD=str.maketrans('虚娄毕参张轸昼','虛婁畢參張軫晝')
def ruler(label):
    raw = (label or '').strip().translate(TRAD)
    if raw in STARS:
        return STARS[raw]
    m = re.fullmatch(rf'([{LODGES}])宿?([木金土日月火水])(?:[一-龥])?',raw)
    if m and ''.join(m.groups()) in LODGE_NAMES:
        return m[2]
    return None


HOUSES='命宮 兄弟 夫妻 男女 子女 田宅 財帛 奴僕 疾厄 遷移 官祿 福德 相貌'.split()


def variants(terms):
    if not terms or terms[0] not in STARS:
        return []
    a=STARS[terms[0]]
    if len(terms)==3 and terms[2]=='同宮' and terms[1] in STARS:
        b=STARS[terms[1]]
        return [a+b+'同宮',b+a+'同宮'] if a!=b else []
    if len(terms)!=2:
        return []
    tail=terms[1]
    # 只認完整宿名，不把任意第二字截掉。
    if tail in LODGE_NAMES:
        tail=tail[0]
    if re.fullmatch(f'[{LODGES}]宿?',tail):
        return [a+'躔'+tail[0]+'宿']
    if re.fullmatch(f'[{SIGNS}]宮',tail):
        return [{'羅':'羅星','氣':'紫炁'}.get(a,FULL[a])+tail+'變曜']
    if tail.endswith('宮') and tail!='命宮':
        tail=tail[:-1]
    tail={'子女':'男女','僕役':'奴僕'}.get(tail,tail)
    if tail in ('夫妻','妻妾'):
        return [FULL[a]+'守照妻妾']
    if tail in HOUSES:
        return [FULL[a]+'守照'+tail]
    return []


def open_text(s):
    return s['狀態']=='可搜尋' and s.get('文字') and not s.get('引用限制')


def related_sources(card, starts):
    # 只傳回可另查的行號，不拼接兩段為一條規則。
    keys={(s['書名'],s['篇名'],s['定位']) for s in card['引文']
          if s['起行'] in starts and s['欄位']=='核心概念' and open_text(s) and s['篇名']
          and re.fullmatch(r'(\d+)(?:[—–-]\1)?頁',s['定位'])}
    return [{k:s[k] for k in ('起行','書名','篇名','定位')} for s in card['引文'] if open_text(s) and s['欄位']=='使用規則'
            and (s['書名'],s['篇名'],s['定位']) in keys and s['起行'] not in starts]


def same_location(card, starts):
    return [s['起行'] for s in related_sources(card, starts)]


def natal(star, palace, *, evidence_id=None):
    if star not in STARS or not re.fullmatch(f'[{SIGNS}]宮',palace):
        raise ValueError('請提供星曜及地支宮名')
    short=STARS[star]
    names=[k for k,v in STARS.items() if v==short]
    # 刻意限於明寫星名和宮位的連續句式，仍須核對同一張本命盤。
    seen=set()
    subject='(?:'+'|'.join(names)+')'
    other='(?:'+'|'.join(k for k,v in STARS.items() if v!=short)+')'
    together=f'(?:{subject}與{other}|{other}與{subject}|以{subject}為命主，與{other}|以{other}為命主，與{subject})'
    # 「立命某宮」本身不足以定位。共宮須有兩顆星及明寫的共同落點。
    pattern=re.compile(r'(?:^|[，。、：；\n])'
                       f'(?:{subject}(?:在|居|入|守|躔|坐)|以{subject}為命主，躔在?|'
                       f'{together}(?:俱|同)(?:在|躔)){palace}')
    for name in names:
        for row in engine.cases(name, palace):
            c,_,s,_,_=row
            if not open_text(s) or re.search('擇日|入夥|選擇|日課|吉課|造命|流年|行限',c['標題']+s['篇名']):
                continue
            body=s['文字'].partition('\n')[2]
            match=pattern.search(body)
            if not match:
                continue
            if c['id'] not in seen:
                seen.add(c['id'])
                if evidence_id is None:
                    yield [c['id'],c['標題'],s['書名'],s['定位'],s['起行']]
                elif c['id']==evidence_id:
                    yield from excerpt(c, s, match.group().lstrip('，。、：；\n'))
                    return


def matches_title(title, query):
    # 僅用於另查專題，未命中時不要用另一顆星的專卡補位。
    title=title.split('（')[0].replace('炁','氣')
    query=query.replace('炁','氣')
    if query.endswith('同宮'):
        a,b=query[:2]
        return (title=='同宮交會·'+a+b or
                any(title.startswith(x+y+'同宮') for x in (a,FULL[a]) for y in (b,FULL[b])))
    if query.endswith('宿'):
        return title.startswith((query, FULL[query[0]]+'躔'+query[2]))
    if '守照' in query and title==query.replace('守照','照'):
        return True
    return title.startswith(query)


def probes(query):
    # 查詢字形可以不同，結果仍用原來的星曜及關係篩選。
    yield query
    if query.endswith('同宮'):
        a,b=query[:2]
        yield '同宮交會·'+a+b
        if '氣' in (a,b):
            yield FULL[a]+b.replace('氣','炁')+'同宮'
            yield (FULL[a]+FULL[b]).replace('氣','炁')
    elif '守照' in query:
        yield query.replace('守照','照').replace('氣','炁')
    elif query.startswith('氣躔'):
        yield '炁'+query[1:]


def excerpt(card, segment, query):
    """只回傳已命中的單一來源，不以共用起行連帶讀出別書。"""
    row={'id':card['id'],'標題':card['標題'],'引文起行':[segment['起行']],
         '出處':[segment['書名']+' '+segment['定位']]}
    for entry in engine.evidence([row],query):
        entry['引文']=[s for s in entry['引文'] if open_text(s) and
                     all(s[key]==segment[key] for key in ('書名','定位','篇名','起行','欄位'))]
        if entry['引文']:
            yield entry


def palace_sources(positions):
    """以專卡題名找入宮條文。地支宮不推人事宮，變曜另走原有查詢。"""
    titles={}
    for star,palace in positions:
        names=[star] if star!='月孛' else [star,'孛星']
        for name in names:
            titles[name+'入'+palace]=(star,palace)
    if not titles:
        return
    # 倒排候選為二字片段聯集。用入＋地支批次取回後再比對完整題名。
    query=''.join(dict.fromkeys('入'+palace[0] for _,palace in titles.values()))
    for card,_,segment,_,_ in engine.load(query=query):
        title=card['標題'].partition('（')[0].replace('炁','氣')
        if title not in titles or not open_text(segment) or segment['欄位'] not in ('使用規則','核心概念'):
            continue
        if segment['欄位']=='核心概念' and any(
                s['欄位']=='使用規則' and open_text(s) and
                all(s[k]==segment[k] for k in ('書名','篇名','定位')) for s in card['引文']):
            continue
        yield titles[title],card,segment


def palace_pointers(positions):
    """先列出處與條件種類，留給每步挑選。沒有詞面提示也保留專卡。"""
    out={star:[] for star,_ in positions}
    for (star,palace),card,segment in palace_sources(positions):
        flags=engine.review_signals(segment).get('回查提示',{})
        out[star].append(dict(宮位=palace,卡號=card['id'],書名=segment['書名'],
                              定位=segment['定位'],起行=segment['起行'],欄位=segment['欄位'],
                              條件線索=list(flags)))
    return out


def lookup(terms, *, evidence_id=None):

    seen=set()
    queries=variants(terms)
    for query,probe in ((q,p) for q in queries for p in probes(q)):
        rows=list(engine.load(query=probe))
        cards={c['id']:c for c,_,_,_,_ in rows}
        for r in engine.search(probe,data=rows,limit=3):
            c=cards[r['id']]
            if c['id'] in seen or (evidence_id and c['id']!=evidence_id):
                continue
            hits=set(zip(r['引文起行'], r['出處']))
            matched=[s for s in c['引文'] if open_text(s) and
                     (s['起行'],s['書名']+' '+s['定位']) in hits]
            starts=[s['起行'] for s in matched]
            title=c['標題'].split('（')[0].replace('炁','氣')
            if query.endswith('同宮') and title.startswith(FULL[query[0]]+FULL[query[1]]+'喜相逢'):
                starts=[s['起行'] for s in matched if s['起行'] in starts and '同宮歌' in s['篇名']]
            elif not matches_title(c['標題'],query):
                # 有些守照歌以詩句命名。篇題須同宮，且同段正文明寫星名。
                star,sep,house=query.partition('守照')
                if not sep or not c['標題'].split('（')[0].endswith('守照'+house):
                    continue
                if any(c['標題'].startswith(name+'守照') for name in FULL.values()):
                    continue
                starts=[s['起行'] for s in matched if s['起行'] in starts
                        and s['篇名'].endswith('守照'+house)
                        and star in s['文字'].partition('\n')[2].replace('炁','氣')]
            if starts:
                seen.add(c['id'])
                if evidence_id:
                    for segment in matched:
                        if segment['起行'] in starts:
                            yield from excerpt(c,segment,probe)
                    return
                source_card={**c,'引文':[s for s in c['引文'] if s['欄位']!='核心概念' or s in matched]}
                related=related_sources(source_card,starts)
                yield dict(加查=probe,卡號=r['id'],標題=r['標題'],起行=starts,
                           同頁另查=[s['起行'] for s in related],另查出處=related)

    if len(terms)==2 and terms[0] in STARS and re.fullmatch(f'[{SIGNS}]宮',terms[1]):
        target=(FULL[STARS[terms[0]]],terms[1])
        for _,card,segment in palace_sources([target]):
            cid=card['id']
            if evidence_id:
                if cid==evidence_id:
                    yield from excerpt(card,segment,card['標題'].partition('（')[0])
            elif cid not in seen:
                seen.add(cid)
                sources=[s for s in card['引文'] if open_text(s) and s['欄位'] in ('使用規則','核心概念')]
                yield dict(加查=card['標題'].partition('（')[0],卡號=cid,標題=card['標題'],
                           起行=[segment['起行']],同頁另查=[],
                           另查出處=[{k:s[k] for k in ('書名','篇名','定位','起行')} for s in sources
                                     if s['書名']!=segment['書名'] or s['定位']!=segment['定位']])


FIELDS = '命宮 命度 命度主 身宮 身度 身度主 晝夜 時辰 節氣 月份 年干 年支 星曜宿度 遲留逆伏 行限'.split()


CHECKS=[
        ('命宮','命宮'),('命度與度主','命度'),('身宮與身度','身宮 身度'),
        ('命主落點','命宮'),('恩難仇用','命度'),('晝夜','晝夜'),('四時','節氣 月份'),
        ('廟旺與伏段','星曜宿度 遲留逆伏'),('格局','星曜宿度'),('救應',''),
        ('神煞起例','年干 年支'),('行限','行限 遲留逆伏')]


def source_matches(prefix, segment):
    """檢查引號前最近的書名和明示頁段。範圍相容仍不代表精確逐頁定位。"""
    titles=list(re.finditer(r'《([^》]+)》',prefix))
    if titles:
        title=titles[-1]
        if title[1]!=segment.get('書名'):
            return False
        prefix=prefix[title.end():]
    pages=r'(\d+)\s*(?:[—–－~～至-]\s*(\d+))?\s*頁'
    claims=list(re.finditer(pages,prefix))
    if not claims:
        return True
    start,end=claims[-1].groups()
    for left,right in re.findall(pages,segment['定位']):
        if int(left)<=int(start)<=int(end or start)<=int(right or left):
            return True
    return False


def passages(segment):
    # 同一段落內的整理者附文可能另起一行，也可能緊跟正文。
    for block in re.split(r'\n\s*\n|【(?!(?:濤注|涛注|編者按|编者按|整理者附文))[^】]+】',segment['文字']):
        body=[]
        for raw in block.splitlines():
            row=raw.strip()
            if row.startswith('《'):
                if body:
                    yield body
                body=[]
                continue
            parts=re.split(r'[（(【]?\s*(?:濤注|涛注|編者按|编者按|整理者附文)',row,1)
            if parts[0].strip():
                body.append(parts[0].strip())
            if len(parts)>1:
                break
        yield body


def compact(s):
    return ''.join(ch for ch in s if ch.isalnum())


def quote_checks(body, segment, lines):
    """只從引文命中的行及可相連的鄰行找條件，不跨書頁標、篇題或空行。"""
    normalized=[compact(line) for line in lines]
    joined=''.join(normalized)
    start=joined.find(body)
    if start<0:
        return
    ends=[]
    offset=0
    for part in normalized:
        offset+=len(part)
        ends.append(offset)
    while start>=0:
        first=next(i for i,end in enumerate(ends) if end>start)
        last=next(i for i,end in enumerate(ends) if end>=start+len(body))
        selected='\n'.join(lines[first:last+1])
        entry=dict(文字=selected,狀態='可搜尋')
        engine.attach_context(entry,{**segment,'文字':'\n'.join(lines)},selected,
                              hit_indices=range(first,last+1))
        flags=engine.review_signals(entry).get('回查提示',{})
        if flags:
            yield {k:segment.get(k) for k in ('書名','定位','起行')} | {
                '命中行':selected,'鄰行':entry.get('同段鄰行',[]),'須核':list(flags)}
        start=joined.find(body,start+len(body))


def review_keys(tasks, draft, facts):
    """綁定草稿、盤面及條件出處，避免改盤或改稿後誤用舊紀錄。"""
    def digest(value):
        return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    version=digest([draft,facts])
    for task in tasks:
        task['核對碼']=digest([version,task])[:24]


def check_review(tasks, decisions):
    """核對回查是否逐項記錄，無法自動判斷人事推論。"""
    if not isinstance(decisions,dict) or len(tasks)!=len(decisions):
        return [[0,'條件複核筆數不符',len(tasks)]]
    errors=[]
    for task in tasks:
        row=decisions.get(task['核對碼'])
        if not isinstance(row,dict):
            errors.append([task['稿行'],'回查依據變動，請重新核對',task['卡號']])
            continue
        if (row.get('處置') not in ('採用','排除','分列','保留')
                or not isinstance(row.get('理由'),str) or not row['理由'].strip()):
            errors.append([task['稿行'],'須記錄處置及理由',task['卡號']])
        if '晝夜' in task['須核'] and task['盤面晝夜'] not in ('晝','夜') and row.get('處置')=='採用':
            errors.append([task['稿行'],'晝夜未定，須分列、排除或保留',task['卡號']])
    return errors


def check_draft(text, facts, cards, *, review=None, verified_sources=None):
    """只核對明標本盤的落點及就近標號的直接引文，避免把反例當成本盤。"""
    positions=dict(facts['星宮查詢'])
    lodges=facts['宿度原標']
    errors=[]
    checked=quotes=0
    verified=[]
    quote_re=re.compile(r'「([^」]+)」|『([^』]+)』|"([^"]+)"')
    id_re=re.compile(r'(?<![a-zA-Z0-9])[0-9a-f]{16}(?![a-zA-Z0-9])')
    names='(?:'+'|'.join(sorted(STARS,key=len,reverse=True))+')'
    claim=re.compile(rf'({names}(?:\s*[、與及和]\s*{names})*)\s*(?:同|俱|皆)?'
                     rf'(?:落在|落入|位於|在|居|入|落|坐|守|躔)\s*'
                     rf'([{SIGNS}]宮|[{LODGES}][木金土日月火水]?宿)')
    palace=re.compile(rf'([命身]宮)\s*(?:落在|在|位於|立於|為|落|坐|：)?\s*([{SIGNS}]宮)')
    # 只核對完整的本盤事實分句，避免把書中假設或否定句視作本盤斷言。
    joint=re.compile(rf'({names})\s*(?:[、與及和]\s*)?({names})\s*(同宮|分宮|同宿|同度)')
    day=re.compile(r'(?:本盤|本命盤)?(?:為|屬|晝夜[：:])?([晝夜])生?')
    for no,line in enumerate(text.splitlines(),1):
        if twelve_step_coverage_gate.machine_row(line, facts.get('must_cover_fields',{})):
            continue
        matches=list(quote_re.finditer(line))
        if re.search('[「」『』"]',quote_re.sub('',line)):
            errors.append([no,'引號未配對或巢狀，請分行核對'])
        ids=set(id_re.findall(line))
        for idx,m in enumerate(matches):
            end=matches[idx+1].start() if idx+1<len(matches) else len(line)
            local=id_re.search(line,m.end(),end)
            cid=local.group() if local else next(iter(ids)) if len(ids)==1 else None
            if not cid:
                errors.append([no,'引文缺明確卡號'])
                continue
            body=compact(m.group()[1:-1])
            card=cards.get(cid,{})
            allowed=[s for s in card.get('引文',[]) if s['狀態']=='可搜尋' and not s.get('引用限制') and s['定位']]
            if len(body)<4:
                errors.append([no,'引文至少四字',cid])
                continue
            found=False
            for segment in allowed:
                if not source_matches(line[:m.start()],segment):
                    continue
                for lines in passages(segment):
                    if body not in compact(''.join(lines)):
                        continue
                    found=True
                    if verified_sources is not None:
                        verified_sources.add((body, (cid,segment['書名'],segment['定位'],segment['起行'])))
                    if review is not None:
                        for item in quote_checks(body,segment,lines):
                            task={'稿行':no,'卡號':cid,'引句':m.group()[1:-1],
                                  '盤面晝夜':facts.get('晝夜處理'),**item}
                            if task not in review:
                                review.append(task)
            if found:
                quotes+=1
                verified.append((body,cid))
            else:
                errors.append([no,'引文與所標書頁未在該卡同一可直引段命中',cid])
        plain=quote_re.sub(' ',line)
        prefix=re.match(r'^\s*(?:[-*] )?(?:本盤事實|本命盤|本盤)[：: ]?',plain)
        if not prefix:
            continue
        plain=plain.translate(TRAD)
        clauses=plain[prefix.end():]
        for part in re.split(r'[，。；,;]',clauses):
            part=part.strip()
            if match:=day.fullmatch(part):
                if match[1]!=facts.get('晝夜處理'):
                    errors.append([no,part,'晝夜不符或未定'])
            if match:=joint.fullmatch(part):
                left,right,relation=match.groups()
                a,b=FULL[STARS[left]],FULL[STARS[right]]
                x,y=lodges.get(a,{}),lodges.get(b,{})
                if relation in ('同宮','分宮'):
                    valid=a in positions and b in positions and (positions[a]==positions[b])==(relation=='同宮')
                else:
                    valid=x and y and x['宿']==y['宿']
                    if relation=='同度':
                        valid=valid and x.get('度') is not None and x.get('度')==y.get('度')
                if a==b or not valid:
                    errors.append([no,part,'兩星關係不符或缺少落點、宿度'])
                else:
                    checked+=1
        for key,place in palace.findall(plain):
            center=facts.get(key+'結構',{}).get('本宮',{}).get('宮位')
            if center!=place:
                errors.append([no,key,place,'命身宮不符或未提供'])
            else:
                checked+=1
        for stars,place in claim.findall(plain):
            for star in re.split(r'\s*[、與及和]\s*',stars):
                name=FULL[STARS[star]]
                actual=positions.get(name) if place.endswith('宮') else lodges.get(name,{}).get('宿','')+'宿'
                if len(place)==3 and place[:2] not in LODGE_NAMES:
                    errors.append([no,name,place,'宿名與宿主不符'])
                elif actual!=place[0]+place[-1]:
                    errors.append([no,name,place,'落點不符或未提供'])
                else:
                    checked+=1
    if not checked:
        errors.append([0,'未核到本盤星宮或宿名，請用本盤：木星在戌宮等明示格式'])
    if cards and not quotes:
        errors.append([0,'未核到直接引文'])
    return {'核對星宮宿數':checked,'核對原句數':quotes,'舉證':evidence_formatter.specificity(verified,facts),'差異':errors}


def audit(entries, cards=None):
    """每步限制不同卡數，輸出按首次使用順序去重的引用清單。"""
    if not isinstance(entries,dict) or set(entries)!={k for k,_ in CHECKS}:
        raise ValueError('請依分項檢查的十二個名稱逐步列出引用或未核原因')
    ids={}
    missing={}
    counts={}
    for topic,_ in CHECKS:
        value=entries[topic]
        if isinstance(value,str) and value.startswith('未核：') and value[3:].strip():
            missing[topic]=value
            counts[topic]=0
            continue
        if not isinstance(value,list) or not all(isinstance(x,str) and re.fullmatch('[0-9a-f]{16}',x) for x in value):
            raise ValueError(topic+'須填卡號陣列或「未核：原因」')
        counts[topic]=len(set(value))
        if not 1<=counts[topic]<=3:
            raise ValueError(topic+'限 1–3 張，缺證請寫未核原因')
        ids.update(dict.fromkeys(value))
    unknown=set(ids)
    if unknown:
        with (engine.root/'index/cards.jsonl').open() as stream:
            for line in stream:
                card=json.loads(line)
                if card['id'] in unknown and cards is not None:
                    cards[card['id']]=card
                unknown.discard(card['id'])
                if not unknown:
                    break
    if unknown:
        raise ValueError('找不到卡號：'+'、'.join(sorted(unknown)))
    return {'各步張數':counts,'未核':missing,'實際引用總張數':len(ids),'完整卡片ID':list(ids)}


def structure(chart, singles):
    """僅比對同層原標記與地支相對位置，不推算星度或吉凶。"""
    positions=dict(singles)
    def offset(p,n):
        return SIGNS[(SIGNS.index(p[0])+n)%12]+'宮'
    if '羅睺' in positions and '計都' in positions and offset(positions['羅睺'],6)!=positions['計都']:
        raise ValueError('羅計非對宮，請先核對盤層、宮界及原圖')
    out={}
    if chart.get('晝夜') not in ('晝','夜') and re.search('[卯酉]',chart.get('時辰') or ''):
        out['晝夜警語']='卯酉交界須核日出日落及取法，分列晝夜'
    for key in ('命宮','身宮'):
        center=chart.get(key)
        if center:
            group={}
            for label,n in [('本宮',0),('對宮',6),('三合一',4),('三合二',8),('前鄰',-1),('後鄰',1)]:
                p=offset(center,n)
                group[label]={'宮位':p,'星曜':chart['落星'].get(p)}
            out[key+'結構']=group
    lodges={}
    raw=chart.get('星曜宿度')
    if isinstance(raw,dict):
        for star,record in raw.items():
            name=FULL.get(STARS.get(star))
            if name not in positions or name in lodges or not isinstance(record,dict) or set(record)-{'宿','度'}:
                raise ValueError('星曜宿度須對應唯一已落宮星曜，僅填宿、度')
            lodge,degree=record.get('宿'),record.get('度')
            if isinstance(lodge,str):
                lodge=lodge.translate(TRAD)
            if not isinstance(lodge,str) or not re.fullmatch(f'[{LODGES}]',lodge):
                raise ValueError('宿須採單字宿名')
            if degree is not None and (type(degree) not in (int,float) or not 0<=degree<36 or not math.isfinite(degree)):
                raise ValueError('宿內度數須在 0 至未滿 36 之間，請勿填黃經或赤經，未提供請用 null')
            lodges[name]={**record,'宿':lodge}
    if lodges:
        out['宿制提醒']='僅核對輸入，未驗算各宿與宮界。請依原軟體宿制核查宿宮配對。'
    out['宿度原標']=lodges
    out['同宿同度待核']=[]
    out['穿度待核']=[]
    for a,b in combinations(positions,2):
        x,y=lodges.get(a,{}),lodges.get(b,{})
        dx,dy=x.get('度'),y.get('度')
        diff=None if None in (dx,dy) else round(abs(dx-dy),10)
        if x and y and x['宿']==y['宿']:
            out['同宿同度待核'].append([a,b,x['宿'],diff,'缺度' if diff is None else
                                      '標值相同' if dx==dy else '標值不同'])
        if any(offset(positions[a],n)==positions[b] for n in (4,6,8)):
            relation='對宮' if offset(positions[a],6)==positions[b] else '三合'
            out['穿度待核'].append([a,b,relation,diff])
    hosts={}
    for k in ('命','身'):
        labels=[(chart.get(k+field) or '').strip().translate(TRAD) for field in ('度','度主')]
        found={m[1] for label in labels if (m:=re.match(rf'^([{LODGES}])(?=宿|[木金土日月火水]|\s|[0-9一二三四五六七八九十初]|$)',label))}
        if len(found)>1:
            raise ValueError(k+'度與度主宿名不一致')
        hosts[k]=next(iter(found),None)
    out['餘奴待核']=[]
    for master,slave in [('木星','紫氣'),('火星','羅睺'),('土星','計都'),('水星','月孛')]:
        if slave not in positions:
            continue
        reasons=[]
        if positions.get(master)==positions[slave]:
            reasons.append('同宮')
        for k in ('命','身'):
            host=(chart.get(k+'度主') or '').strip().translate(TRAD)
            if ruler(host)!=STARS[master]:
                continue
            if positions[slave]==chart.get(k+'宮'):
                reasons.append(k+'宮見餘星')
            if slave in lodges and hosts[k]==lodges[slave]['宿']:
                reasons.append(k+'度同宿')
        if reasons:
            out['餘奴待核'].append([master,slave,reasons])
    out['結構提醒']='只列候選。穿度須核化曜及混雜，劃度須核正度與時點。同宿、同宮或顯示值相同均不自動判格。'
    return out


def plan(chart):
    """從已確認的一層盤面列出查詢，不計算宮位、度數、吉凶或缺少的星位。"""
    if not isinstance(chart,dict) or chart.get('盤別')!='個人本命':
        raise ValueError('僅接受已確認的個人本命盤，事件、擇日與流年請分開。')
    extra=set(chart)-set(FIELDS)-{'盤別','落星','四柱','命主','身主','命宮主','身宮主','config','timeline','轉接備註','boundary_warning','missing_stars','性別原標'}
    if extra:
        raise ValueError('未識別的欄位：'+'、'.join(sorted(extra)))
    for field in ('命主','身主','命宮主','身宮主'):
        if chart.get(field) and chart[field] not in STARS:
            raise ValueError(field+'須為盤面星名')
    groups=chart.get('落星')
    if not isinstance(groups,dict) or not groups:
        raise ValueError('落星須依地支宮分組')
    for field in FIELDS:
        value=chart.get(field)
        if field=='星曜宿度' and isinstance(value,dict):
            continue
        if value is not None and (not isinstance(value,str) or not value.strip()):
            raise ValueError(field+'請填原圖文字，缺項用 null')
    for key in ('命宮','身宮'):
        if chart.get(key) and not re.fullmatch(f'[{SIGNS}]宮',chart[key]):
            raise ValueError(key+'請填地支宮名，缺項用 null')
    if chart.get('晝夜')=='昼':
        chart={**chart,'晝夜':'晝'}
    seen=set()
    pairs=[]
    singles=[]
    multiple=[]
    for palace,stars in groups.items():
        if not re.fullmatch(f'[{SIGNS}]宮',palace) or not isinstance(stars,list):
            raise ValueError('每組須含地支宮名與星曜陣列')
        names=[]
        for star in stars:
            if not isinstance(star,str) or star not in STARS:
                raise ValueError('星名未識別，請先核對圖例')
            name=FULL[STARS[star]]
            if name in seen:
                raise ValueError(name+'重複，請核對盤層與宮界')
            names.append(name)
            singles.append([name,palace])
            seen.add(name)
        pairs.extend([a,b,'同宮'] for a,b in combinations(names,2))
        if len(names)>2:
            multiple.append([palace,*names])
    missing=[k for k in FIELDS if not chart.get(k)]
    primary={}
    for field in ('命宮','命度','身宮','身度'):
        if chart.get(field):
            primary[field]=[chart[field],field+'主']
    locations={}
    for key in ('命宮','身宮'):
        palace=chart.get(key)
        if palace in groups:
            locations[key]=[FULL[STARS[star]] for star in groups[palace]] or '未見落星，另查空宮取用'
        else:
            locations[key]='未確認'
    facts=structure(chart,singles)
    lodges=facts['宿度原標']
    if isinstance(chart.get('星曜宿度'),dict) and (len(lodges)<11 or any(x.get('度') is None for x in lodges.values())):
        if '星曜宿度' not in missing:
            missing.append('星曜宿度')
    checklist=[]
    for topic,fields in CHECKS:
        gaps=[key for key in fields.split() if key in missing]
        if topic=='晝夜' and chart.get('晝夜') not in ('晝','夜'):
            gaps=['晝夜']
        checklist.append({'待核':topic,'相關缺項':gaps})
    result = {**facts,'分項檢查':checklist,
            '盤圖另標':{k:chart[k] for k in ('命度主','身度主') if chart.get(k)},
            '主星查詞':primary,'命身落星':locations,'星宮查詢':singles,'同宮分查':pairs,'須另查合論':multiple,
            '未提供':missing,'未定位星曜':[name for name in FULL.values() if name not in seen],
            '晝夜處理':chart['晝夜'] if chart.get('晝夜') in ('晝','夜') else '分列晝夜，不代判',
            '回查':['分辨命主、度主與坐命星，查所落宮及恩仇','核對宮度陰陽、四時及衰旺',
                  '查同段反例、破格與救應，缺合論不相抵','核命例差異，缺項不得補算']}

    result['must_cover_fields'] = twelve_step_coverage_gate.required(chart,result)
    if 'missing_stars' in chart:
        result['missing_stars'] = result['未定位星曜']
    if '性別原標' in chart:
        if chart['性別原標'] not in ('男','女'):
            raise ValueError('性別原標僅照錄男或女，未標留空')
        if (chart.get('config') or {}).get('natal_gender') not in (None,'',timeline_calc.U,chart['性別原標']):
            raise ValueError('明選古籍分支與原標不合')
        result['性別原標']=chart['性別原標']
    if chart.get('boundary_warning'):
        result['boundary_warning'] = chart['boundary_warning']
    result['timeline'] = timeline_calc.chart_timeline(chart)
    evidence_routes.attach(chart,result,STARS)
    return result


def compare_charts(a, b):
    """各盤獨立驗證。空宮、未知和未列星曜不互補。"""
    def snapshot(chart):
        facts=plan(chart)
        positions=dict(facts['星宮查詢'])
        palaces={p:sorted(FULL[STARS[x]] for x in group)
                 for p,group in chart['落星'].items()}
        return {
            '欄位':{k:(chart[k].translate(TRAD) if k=='晝夜' else chart[k])
                  for k in FIELDS if isinstance(chart.get(k),str)},
            '宮內星曜':palaces,
            '落宮':positions,
            '宿度':facts['宿度原標'],
            '命身結構':{k:{side:{'宮位':x['宮位'],'星曜':palaces.get(x['宮位'])}
                         for side,x in facts[k+'結構'].items()}
                      for k in ('命宮','身宮') if k+'結構' in facts},
            '同宮':{tuple(sorted(pair[:2])) for pair in facts['同宮分查']},
            '缺項':facts['未提供'],'未定位星曜':facts['未定位星曜']}
    left,right=map(snapshot,(a,b))
    result={}
    for key in ('欄位','宮內星曜','落宮','宿度','命身結構'):
        x,y=left[key],right[key]
        result[key]={k:{'甲':x.get(k),'乙':y.get(k)} for k in sorted(x.keys() | y.keys())
                     if x.get(k)!=y.get(k)}
    for label,x,y in [('僅甲見同宮',left,right),('僅乙見同宮',right,left)]:
        result[label]=[{'星曜':list(pair),'另盤':'分宮' if all(k in y['落宮'] for k in pair)
                        else '未定位，不能排除'} for pair in sorted(x['同宮']-y['同宮'])]
    for key in ('缺項','未定位星曜'):
        result[key]={'甲':left[key],'乙':right[key]}
    result['提醒']='只比輸入。空陣列為已確認空宮，null 為未提供。兩盤分別查證，勿沿用已改變的條件。'
    return result


def check_delivery(text, audit_result, fields=None):
    """核對正文、逐步紀錄與文末清單，不以命中文句替代語意審查。"""
    errors=[]
    headings=list(re.finditer(r'(?m)^[ #*\t]*實際引用共[ \t]*(\d+)[ \t]*張',text))
    if len(headings)!=1:
        return [[0,'文末須有唯一的實際引用共 N 張及去重卡號清單']]
    heading=headings[0]
    body,footer=text[:heading.start()],text[heading.end():]
    ids=re.compile(r'(?<![a-zA-Z0-9])(?<![0-9]\.)(?:[a-f0-9]{16})(?![a-zA-Z0-9])')
    expected=set(audit_result['完整卡片ID'])
    if int(heading[1])!=len(expected):
        errors.append([0,'引用總數與十二步清單不符',len(expected)])
    for name,section in [('正文',body),('文末',footer)]:
        found=[cid for line in section.splitlines()
               if not twelve_step_coverage_gate.machine_row(line, fields or {})
               for cid in ids.findall(line)]
        if set(found)!=expected:
            errors.append([0,name+'卡號與十二步不符',
                           {'缺少':sorted(expected-set(found)),'多出':sorted(set(found)-expected)}])
        if name=='文末' and len(set(found))!=len(found):
            errors.append([0,'文末卡號重複'])
    for topic in audit_result['未核']:
        if not any(topic in line and '未核' in line for line in body.splitlines()):
            errors.append([0,'正文未交代未核步驟',topic])
    return errors


def preflight(chart, facts):
    """依輸入觸發查證，不推算星位、月相或換限。"""
    jobs={}
    def add(topic,keys,query,reverse,limited=False):
        jobs[topic]=dict(原標={k:chart[k] for k in keys.split() if chart.get(k)},
                         正查=query,反查=reverse,僅供查證=limited)
    if chart.get('命宮'):
        add('命主落點','命宮','宮主 所躔','坐命星與宮主是否混用')
    if chart.get('命度') or chart.get('命度主'):
        add('恩難仇用','命度 命度主','命度 恩難','核宿內度段、跨宮及救應')
    if chart.get('晝夜') or chart.get('時辰'):
        add('晝夜','晝夜 時辰','晝生 夜生','日出沒、夜誕及例外',facts['晝夜處理'] not in ('晝','夜'))
    if chart.get('月份') or chart.get('節氣'):
        month=re.fullmatch(f'[甲乙丙丁戊己庚辛壬癸]?([{SIGNS}])月',chart.get('月份') or '')
        season='冬冬春春春夏夏夏秋秋秋冬'[SIGNS.index(month[1])] if month else ''
        add('四時','月份 節氣',season+'令 調候' if season else '四時 得令',
            '月支只作檢索詞，另核節氣交界與失令',not season and not chart.get('節氣'))
    if chart.get('年干') or chart.get('年支'):
        add('神煞起例','年干 年支','十干化曜' if chart.get('年干') else '年支 起例',
            '分訣核對，缺干不補干，缺支不補支')
    positions=dict(facts['星宮查詢'])
    if '太陽' in positions and positions['太陽']==positions.get('太陰'):
        add('格局','落星','日月 同宮','另查晦朔、月光及度距，不能由同宮判朔',True)
    if facts['餘奴待核']:
        add('救應','命度 身度 命度主 身度主','餘奴 傷主','核正度、時點和救星，同宿不足定犯',True)
    if chart.get('行限'):
        add('行限','行限','大限 小限','先核目標年、換年法、限度，再查是否放大原局或解除救應')
    # 盤面任何欄位變動均須重核，避免在不同盤間重用。
    key=hashlib.sha256(json.dumps([chart,jobs],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return dict(盤面核對碼=key,任務=jobs)


def check_preflight(plan_data, records, entries, cards):
    """核對先查紀錄與可引用原句。規則含義仍須另核。"""
    jobs=plan_data['任務']
    if not isinstance(records,dict) or records.get('盤面核對碼')!=plan_data['盤面核對碼']:
        return [[0,'前置盤面核對碼不符']]
    rows=records.get('紀錄')
    if not isinstance(rows,dict) or set(rows)!=set(jobs):
        return [[0,'前置任務缺漏或多列',list(jobs)]]
    errors=[]
    for topic,job in jobs.items():
        row=rows[topic]
        if not isinstance(row,dict) or not all(isinstance(row.get(k),str) and row[k].strip()
                                                for k in ('查詞','反查結果','處置','理由')):
            errors.append([0,topic,'缺查詞、反查結果、處置或理由'])
            continue
        status=row['處置']
        if status not in ('採用','排除','分列','保留') or (job['僅供查證'] and status=='採用'):
            errors.append([0,topic,'前提不足，不能直接採用'])
        for field in job['原標']:
            if '缺'+field in str(entries[topic]) or '缺'+field in row['理由']:
                errors.append([0,topic,'已有原標，請指出真正缺少的條件',field])
        if status=='保留':
            continue
        cid=row.get('卡號')
        quote=row.get('依據')
        if (not isinstance(entries[topic],list) or cid not in entries[topic]
                or not isinstance(quote,str) or len(compact(quote))<4
                or not any(compact(quote) in compact(''.join(block))
                           for s in cards[cid]['引文'] if open_text(s) and s['定位']
                           for block in passages(s))):
            errors.append([0,topic,'缺本步可核原句'])
    return errors


def local_metadata(chart,coverage):
    from importlib.metadata import version
    result=dict(本地採樣=coverage,星曆口徑=chart['config'],引擎='astronomy-engine '+version('astronomy-engine'))
    if timeline_calc.settings(chart['config'])['node_convention']==timeline_calc.U and any(
            STARS.get(star) in ('羅','計') for stars in chart['落星'].values() for star in stars):
        result['羅計方向提醒']='請核對本命羅計方向，升降交點互換相差 180°，未接入流年羅計'
    return result


def local_target(chart):
    if __package__:
        from .local_ephemeris import integrate
    else:
        from local_ephemeris import integrate
    line=chart.get('timeline') if isinstance(chart,dict) else None
    year=line.get('target_year') if isinstance(line,dict) else None
    if type(year)!=int:
        raise ValueError('單年本地星曆須明示 timeline.target_year')
    plan(dict(chart,timeline={}))
    data,coverage=integrate(chart,year,year)
    data['timeline']['target_year']=year
    if not line.get('tai_sui_branch'):
        data['timeline']['tai_sui_branch']=timeline_calc.BR[(year-4)%12]
        coverage[0]['採樣備註'].append('太歲依公曆年標推列，未校交節')
    return data,coverage


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('terms',nargs='*')
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--scan-years',nargs=2,type=int,metavar=('START','END'),
                      help='從標準輸入讀取正規化盤，逐年列事實，不排名')
    p.add_argument('--contact-windows',action='store_true',help='分段核同支、重訪與明示 ECT 同經窗，不排年')
    p.add_argument('--structure',choices=['career','marriage','wealth','all'],help='分宮結構研究版，與 --plan 或多年分段合用')
    p.add_argument('--rule-check',action='store_true',help='B1 分句前提核對，與單年、多年分段或引文稽核合用')
    p.add_argument('--compare-years',action='store_true',help='逐題域比較同段同支查證順序，需多年分段及 --structure')
    p.add_argument('--route-study',action='store_true',help='R94.4 另列宮位路由與全窗對照，須搭配 --annual-balance')
    p.add_argument('--short-windows',action='store_true',help='R94.3 另列季土與水金短窗，須搭配 --annual-balance')
    p.add_argument('--annual-balance',action='store_true',help='R94 年度制化研究，須同開 --refine-years 與本地星曆')
    p.add_argument('--refine-years',action='store_true',help='研究用，僅在候選年原首層內比較頂度、同經與太歲，保留各組 JSON')
    p.add_argument('--brief',action='store_true',help='搭配 --structure 輸出精簡 Markdown，預設仍為 JSON')
    p.add_argument('--boundary-detail',action='store_true',help='另列 UTC 交節及獨立交限分段')
    p.add_argument('--local-ephemeris',action='store_true',help='單年 --plan 或多年表使用明示口徑的離線星曆')
    mode.add_argument('--compare',nargs=2,metavar=('A','B'),help='分別盤點兩份本命 JSON 並列出差異')
    p.add_argument('--delivery',action='store_true',help='另核整盤正文、文末卡號與未核步驟')
    mode.add_argument('--audit',action='store_true',help='核對十二步引用清單')
    mode.add_argument('--plan',action='store_true',help='從標準輸入讀取單層本命 JSON，列出待查清單')
    mode.add_argument('--natal',action='store_true',help='限明寫星曜落宮的本命候選，仍需核文')
    p.add_argument('--evidence-id',help='只讀本次命中卡號的開放引文')
    p.add_argument('--limit',type=int,default=10,help='最多列出的候選定位數')
    p.add_argument('--preflight',help='前置查證紀錄 JSON，與 --delivery 合用')
    p.add_argument('--review',help='與 --delivery 合用，核對逐項條件回查 JSON')
    p.add_argument('--chart',help='本盤 JSON 路徑，與 --audit --draft 合用')
    p.add_argument('--draft',help='標註引文與本盤事實的草稿路徑')
    argv=sys.argv[1:]
    for i,arg in enumerate(argv):
        if arg=='--scan-years' and i+1<len(argv) and re.fullmatch(r'\d+:\d+',argv[i+1]):
            argv[i+1:i+2]=argv[i+1].split(':')
            break
    args=p.parse_args(argv)
    if args.route_study:
        if not args.annual_balance:
            p.error('--route-study 須搭配 --annual-balance')
        if __package__:
            from . import palace_routes
        else:
            import palace_routes
    if args.short_windows:
        if not args.annual_balance:
            p.error('--short-windows 須搭配 --annual-balance')
        if __package__:
            from . import short_windows
        else:
            import short_windows
    if args.annual_balance:
        if not args.refine_years or not args.local_ephemeris:
            p.error('--annual-balance 需 --refine-years 與 --local-ephemeris')
        if __package__:
            from . import annual_balance
        else:
            import annual_balance
    if args.refine_years:
        if not args.compare_years or args.brief:
            p.error('--refine-years 需搭配 --compare-years，並保留完整 JSON')
        if __package__:
            from . import year_refinement
        else:
            import year_refinement
    if args.compare_years:
        if not (args.structure and args.scan_years and args.boundary_detail):
            p.error('--compare-years 需 --scan-years、--boundary-detail 與 --structure')
        if __package__:
            from . import year_comparison
        else:
            import year_comparison
    if args.brief:
        if not args.structure or args.rule_check:
            p.error('--brief 須選 --structure，逐條 --rule-check 須保留完整 JSON')
        if __package__:
            from . import structure_brief
        else:
            import structure_brief
    if args.contact_windows:
        if not args.boundary_detail or not (args.scan_years or args.plan):
            p.error('--contact-windows 需 --boundary-detail 及 --plan 或 --scan-years')
        if __package__:
            from . import contact_windows
        else:
            import contact_windows
    if args.structure:
        if not (args.plan or (args.scan_years and args.boundary_detail)):
            p.error('--structure 需 --plan 或 --scan-years 加 --boundary-detail')
        if __package__:
            from . import topic_structure
        else:
            import topic_structure
    if args.rule_check:
        if not (args.plan or (args.scan_years and args.boundary_detail) or (args.audit and args.draft)):
            p.error('--rule-check 需 --plan、--scan-years 加 --boundary-detail，或 --audit 加 --draft')
        if __package__:
            from . import rule_conditions
        else:
            import rule_conditions
    if args.boundary_detail and not (args.scan_years or args.plan):
        p.error('--boundary-detail 須與 --scan-years 或 --plan 合用')
    if args.local_ephemeris and not (args.scan_years or args.plan):
        p.error('--local-ephemeris 須與 --scan-years 或 --plan 合用')
    if (args.review or args.preflight) and not args.delivery:
        p.error('--review 或 --preflight 須合用 --delivery')
    if (args.chart or args.draft or args.delivery) and not (args.audit and args.chart and args.draft):
        p.error('請合用 --audit --chart --draft')
    try:
        if args.scan_years:
            if args.terms or args.evidence_id:
                p.error('多年表不與查詢混用')
            chart=json.load(sys.stdin,object_pairs_hook=unique_fields)
            if not isinstance(chart,dict) or not isinstance(chart.get('timeline'),dict):
                p.error('多年表須輸入含 timeline 的正規化盤')
            if args.compare_years and args.local_ephemeris and chart['timeline'].get('natal_ect'):
                args.contact_windows=True
                if __package__:
                    from . import contact_windows
                else:
                    import contact_windows
            # 先驗本命，避免把多年流曜塞入單年查核。
            facts=plan(dict(chart,timeline={}))
            coverage=[]
            result={'逐年引動事實表':timeline_calc.scan_years(
                chart,*args.scan_years,local_ephemeris=args.local_ephemeris,coverage=coverage,boundary_detail=args.boundary_detail,contact_detail=args.contact_windows)}
            if args.contact_windows:
                result['應期事實']=contact_windows.build(chart,facts,result['逐年引動事實表'])
            if args.local_ephemeris:
                result.update(local_metadata(chart,coverage))
            if args.rule_check:
                result['條件核對']=rule_conditions.attach_segments(chart,facts,result['逐年引動事實表'])
            if args.structure:
                result.update(topic_structure.build(chart,facts,result['逐年引動事實表'],args.structure))
            if args.compare_years:
                result['候選年比較']=year_comparison.build(
                    chart,facts,result['逐年引動事實表'],args.structure,result.get('應期事實'))
                if args.refine_years:
                    comparison=result['候選年比較']
                    comparison['首層精修研究']=year_refinement.build(comparison,result.get('應期事實'))
                    if args.annual_balance:
                        result['年度制化研究']=annual_balance.build(
                            chart,facts,result['逐年引動事實表'],comparison,result.get('應期事實') or {})
                    if args.route_study:
                        result['宮位路由研究']=palace_routes.build(
                            chart,facts,result['逐年引動事實表'],comparison,
                            result.get('應期事實') or {},result['年度制化研究'])
                    if args.short_windows:
                        result['短窗研究']=short_windows.build(
                            chart,facts,comparison,result.get('應期事實') or {},result['年度制化研究'])
        elif args.compare:
            if args.terms or args.evidence_id:
                p.error('雙盤比較不與查詢混用')
            charts=[]
            for path in args.compare:
                with open(path,encoding='utf-8') as stream:
                    charts.append(json.load(stream,object_pairs_hook=unique_fields))
            result=compare_charts(*charts)
        elif args.plan or args.audit:
            if args.terms or args.evidence_id:
                p.error('盤點不與查詢混用')
            data=json.load(sys.stdin,object_pairs_hook=unique_fields)
            original=data
            if args.local_ephemeris:
                data,coverage=local_target(data)
            cards={}
            result=audit(data,cards) if args.audit else plan(data)
            if args.local_ephemeris:
                result.update(local_metadata(data,coverage))
            if args.boundary_detail:
                year=original.get('timeline',{}).get('target_year')
                if type(year)!=int:
                    p.error('單年分段須明示 timeline.target_year')
                result.update(timeline_calc.boundary_details(original,year,args.local_ephemeris,
                                                              contact_detail=args.contact_windows))
                if args.contact_windows:
                    result['應期事實']=contact_windows.build(original,result,[result])
            if args.plan and args.rule_check:
                if args.boundary_detail:
                    result['條件核對']=rule_conditions.attach_segments(original,result,[result])
                else:
                    result['條件核對']=rule_conditions.assess(original,result)
            if args.structure:
                result.update(topic_structure.build(original,result,[result] if args.boundary_detail else [],args.structure))
            if args.plan:
                terms = dict.fromkeys(term for scenario in result['timeline'].get('算表',[])
                                      for term in scenario.get('現行',{}).get('查詢',[]))
                result['行限候選'] = {term:engine.multi_search([term[:-2],"行限"],3,None,False)[0] for term in terms}
                result['前置查證']=preflight(data,result)
                result['入宮另查']=palace_pointers(result['星宮查詢'])
            if args.chart:
                with open(args.chart,encoding='utf-8') as stream:
                    chart=json.load(stream,object_pairs_hook=unique_fields)
                    facts=plan(chart)
                with open(args.draft,encoding='utf-8') as stream:
                    draft=stream.read()
                tasks=[] if args.delivery else None
                verified_sources=set() if args.rule_check else None
                result.update(check_draft(draft,facts,cards,review=tasks,verified_sources=verified_sources))
                if args.rule_check:
                    result['條件核對']=rule_conditions.assess(chart,facts,verified=verified_sources)
                if args.delivery:
                    for key,gate in [('覆蓋',twelve_step_coverage_gate),('忠實度',chart_fact_faithfulness_gate)]:
                        result[key] = gate.check(chart,draft,facts)
                        if result[key]['status']=='FAIL':
                            result['差異'].append([0,key,result[key]['缺失']])
                    result['差異'].extend(check_delivery(draft,result,facts['must_cover_fields']))
                    result["差異"].extend(evidence_formatter.check(draft))
                    result['前置紀錄']='未核對'
                    if args.preflight:
                        with open(args.preflight,encoding='utf-8') as stream:
                            pre=check_preflight(preflight(chart,facts),json.load(stream,object_pairs_hook=unique_fields),data,cards)
                        result['差異'].extend(pre)
                        result['前置紀錄']='有差異' if pre else '紀錄核符，語義另核'
                    review_keys(tasks,draft,facts)
                    result['條件回查']=tasks
                    result['回查紀錄']='未核對'
                    if args.review:
                        with open(args.review,encoding='utf-8') as stream:
                            errors=check_review(tasks,json.load(stream,object_pairs_hook=unique_fields))
                        result['差異'].extend(errors)
                        result['回查紀錄']='有差異' if errors else '逐項已填，語義另核'
        else:
            if args.limit<1 or not args.terms:
                p.error('請輸入查詞及正整數筆數')
            if args.evidence_id is not None and not re.fullmatch('[0-9a-f]{16}',args.evidence_id):
                p.error('卡號應為 16 碼')
            if args.natal:
                if len(args.terms)!=2:
                    p.error('本命查詢需要星曜和地支宮名')
                rows=natal(*args.terms,evidence_id=args.evidence_id)
            else:
                rows=lookup(args.terms,evidence_id=args.evidence_id)
            if args.evidence_id:
                result={'引文結果':list(rows),'提醒':'空結果請回正式搜尋縮短查詞核對，不能據此斷定未載。'}
            else:
                result={'僅供定位，無候選不表示未載':list(islice(rows,args.limit))}
        if args.brief:
            print(structure_brief.render(result),end='')
        else:
            print(json.dumps(result,ensure_ascii=False))
        if result.get('差異'):
            raise SystemExit(1)
    except (ValueError,OSError) as error:
        p.error(str(error))


def unique_fields(items):
    result={}
    for key,value in items:
        if key in result:
            raise ValueError('欄位重複：'+key)
        result[key]=value
    return result


if __name__=='__main__':
    main()
