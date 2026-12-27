"""個人本命盤查詢。保留正式搜尋，另列可回查的卡號和段落位置。"""
import math
import argparse
import json
from itertools import combinations, islice
import re
import sys

if __package__:
    from . import search as engine
else:
    import search as engine

STARS = dict(zip('太陽 太陰 金星 木星 水星 火星 土星 羅睺 計都 紫氣 月孛'.split(), '日月金木水火土羅計氣孛'))
FULL={v:k for k,v in STARS.items()}
STARS.update({v:v for v in list(STARS.values())})
STARS['炁']=STARS['紫炁']='氣'
SIGNS='子丑寅卯辰巳午未申酉戌亥'
LODGES='角亢氐房心尾箕斗牛女虛危室壁奎婁胃昴畢觜參井鬼柳星張翼軫'
TRAD=str.maketrans('虚娄毕参张轸昼','虛婁畢參張軫晝')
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
    if tail in {x+y for x,y in zip(LODGES,'木金土日月火水'*4)}:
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


def check_draft(text, facts, cards):
    """只核對明標本盤的落點及就近標號的直接引文，避免把反例當成本盤。"""
    positions=dict(facts['星宮查詢'])
    lodges=facts['宿度原標']
    errors=[]
    checked=quotes=0
    quote_re=re.compile(r'「([^」]+)」|『([^』]+)』|"([^"]+)"')
    id_re=re.compile(r'(?<![a-zA-Z0-9])[0-9a-f]{16}(?![a-zA-Z0-9])')
    names='(?:'+'|'.join(sorted(STARS,key=len,reverse=True))+')'
    claim=re.compile(rf'({names}(?:\s*[、與及和]\s*{names})*)\s*(?:同|俱|皆)?'
                     rf'(?:落在|落入|位於|在|居|入|落|坐|守|躔)\s*'
                     rf'([{SIGNS}]宮|[{LODGES}][木金土日月火水]?宿)')
    palace=re.compile(rf'([命身]宮)\s*(?:落在|在|位於|立於|為|落|坐|：)?\s*([{SIGNS}]宮)')
    def passages(segment):
        # 同一段落內的整理者附文可能另起一行，也可能緊跟正文。
        for block in re.split(r'\n\s*\n|【(?!(?:濤注|涛注|編者按|编者按|整理者附文))[^】]+】',segment['文字']):
            body=[]
            for raw in block.splitlines():
                row=raw.strip()
                if row.startswith('《'):
                    if body:
                        yield ''.join(body)
                    body=[]
                    continue
                parts=re.split(r'[（(【]?\s*(?:濤注|涛注|編者按|编者按|整理者附文)',row,1)
                body.append(parts[0])
                if len(parts)>1:
                    break
            yield ''.join(body)
    def compact(s):
        return ''.join(ch for ch in s if ch.isalnum())
    for no,line in enumerate(text.splitlines(),1):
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
            elif not any(source_matches(line[:m.start()],segment) and body in compact(block)
                         for segment in allowed for block in passages(segment)):
                errors.append([no,'引文與所標書頁未在該卡同一可直引段命中',cid])
            else:
                quotes+=1
        plain=quote_re.sub(' ',line)
        if not re.match(r'^\s*(?:[-*] )?(?:本盤|本命盤|本盤事實)[：: ]?',plain):
            continue
        plain=plain.translate(TRAD)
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
                if actual!=place[0]+place[-1]:
                    errors.append([no,name,place,'落點不符或未提供'])
                else:
                    checked+=1
    if not checked:
        errors.append([0,'未核到本盤星宮或宿名，請用本盤：木星在戌宮等明示格式'])
    if cards and not quotes:
        errors.append([0,'未核到直接引文'])
    return {'核對星宮宿數':checked,'核對原句數':quotes,'差異':errors}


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
            if host not in (master,master[0]) and not re.fullmatch(f'[{LODGES}]宿?'+master[0],host):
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
    extra=set(chart)-set(FIELDS)-{'盤別','落星'}
    if extra:
        raise ValueError('未識別的欄位：'+'、'.join(sorted(extra)))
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
    return {**facts,'分項檢查':checklist,
            '盤圖另標':{k:chart[k] for k in ('命度主','身度主') if chart.get(k)},
            '主星查詞':primary,'命身落星':locations,'星宮查詢':singles,'同宮分查':pairs,'須另查合論':multiple,
            '未提供':missing,'未定位星曜':[name for name in FULL.values() if name not in seen],
            '晝夜處理':chart['晝夜'] if chart.get('晝夜') in ('晝','夜') else '分列晝夜，不代判',
            '回查':['分辨命主、度主與坐命星，查所落宮及恩仇','核對宮度陰陽、四時及衰旺',
                  '查同段反例、破格與救應，缺合論不相抵','核命例差異，缺項不得補算']}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('terms',nargs='*')
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--audit',action='store_true',help='核對十二步引用清單')
    mode.add_argument('--plan',action='store_true',help='從標準輸入讀取單層本命 JSON，列出待查清單')
    mode.add_argument('--natal',action='store_true',help='限明寫星曜落宮的本命候選，仍需核文')
    p.add_argument('--evidence-id',help='只讀本次命中卡號的開放引文')
    p.add_argument('--limit',type=int,default=10,help='最多列出的候選定位數')
    p.add_argument('--chart',help='本盤 JSON 路徑，與 --audit --draft 合用')
    p.add_argument('--draft',help='標註引文與本盤事實的草稿路徑')
    args=p.parse_args()
    if (args.chart or args.draft) and not (args.audit and args.chart and args.draft):
        p.error('請合用 --audit --chart --draft')
    try:
        if args.plan or args.audit:
            if args.terms or args.evidence_id:
                p.error('盤點不與查詢混用')
            data=json.load(sys.stdin,object_pairs_hook=unique_fields)
            cards={}
            result=audit(data,cards) if args.audit else plan(data)
            if args.chart:
                with open(args.chart,encoding='utf-8') as stream:
                    facts=plan(json.load(stream,object_pairs_hook=unique_fields))
                with open(args.draft,encoding='utf-8') as stream:
                    result.update(check_draft(stream.read(),facts,cards))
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
