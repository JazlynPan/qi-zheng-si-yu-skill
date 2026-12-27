"""個人本命盤查詢。保留正式搜尋，另列可回查的卡號和段落位置。"""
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


def audit(entries):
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
                unknown.discard(json.loads(line)['id'])
                if not unknown:
                    break
    if unknown:
        raise ValueError('找不到卡號：'+'、'.join(sorted(unknown)))
    return {'各步張數':counts,'未核':missing,'實際引用總張數':len(ids),'完整卡片ID':list(ids)}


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
        if value is not None and (not isinstance(value,str) or not value.strip()):
            raise ValueError(field+'請填原圖文字，缺項用 null')
    for key in ('命宮','身宮'):
        if chart.get(key) and not re.fullmatch(f'[{SIGNS}]宮',chart[key]):
            raise ValueError(key+'請填地支宮名，缺項用 null')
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
    checklist=[]
    for topic,fields in CHECKS:
        gaps=[key for key in fields.split() if key in missing]
        if topic=='晝夜' and chart.get('晝夜') not in ('晝','夜'):
            gaps=['晝夜']
        checklist.append({'待核':topic,'相關缺項':gaps})
    return {'分項檢查':checklist,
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
    args=p.parse_args()
    try:
        if args.plan or args.audit:
            if args.terms or args.evidence_id:
                p.error('盤點不與查詢混用')
            data=json.load(sys.stdin,object_pairs_hook=unique_fields)
            result=audit(data) if args.audit else plan(data)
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
    except ValueError as error:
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
