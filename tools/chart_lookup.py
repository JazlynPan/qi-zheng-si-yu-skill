"""公開盤試查工具。保留正式搜尋，另列可回查的卡號和段落位置。"""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'))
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


def natal(star, palace):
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
            if not pattern.search(body):
                continue
            if c['id'] not in seen:
                seen.add(c['id'])
                yield [c['id'],c['標題'],s['書名'],s['定位'],s['起行']]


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


def lookup(terms):

    seen=set()
    queries=variants(terms)
    for query,probe in ((q,p) for q in queries for p in probes(q)):
        rows=list(engine.load(query=probe))
        cards={c['id']:c for c,_,_,_,_ in rows}
        for r in engine.search(probe,data=rows,limit=3):
            c=cards[r['id']]
            if c['id'] in seen:
                continue
            starts=[s['起行'] for s in c['引文'] if s['起行'] in r['引文起行'] and open_text(s)]
            title=c['標題'].split('（')[0].replace('炁','氣')
            if query.endswith('同宮') and title.startswith(FULL[query[0]]+FULL[query[1]]+'喜相逢'):
                starts=[s['起行'] for s in c['引文'] if s['起行'] in starts and '同宮歌' in s['篇名']]
            elif not matches_title(c['標題'],query):
                # 有些守照歌以詩句命名。篇題須同宮，且同段正文明寫星名。
                star,sep,house=query.partition('守照')
                if not sep or not c['標題'].split('（')[0].endswith('守照'+house):
                    continue
                if any(c['標題'].startswith(name+'守照') for name in FULL.values()):
                    continue
                starts=[s['起行'] for s in c['引文'] if s['起行'] in starts
                        and s['篇名'].endswith('守照'+house)
                        and star in s['文字'].partition('\n')[2].replace('炁','氣')]
            if starts:
                seen.add(c['id'])
                related=related_sources(c,starts)
                yield dict(加查=probe,卡號=r['id'],標題=r['標題'],起行=starts,
                           同頁另查=[s['起行'] for s in related],另查出處=related)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('terms',nargs='+')
    p.add_argument('--natal',action='store_true',help='限明寫星曜落宮的本命候選，仍需核文')
    p.add_argument('--limit',type=int,default=10,help='最多列出的候選定位數')
    args=p.parse_args()
    if args.limit<1:
        p.error('筆數須大於零')
    if args.natal and len(args.terms)!=2:
        p.error('本命查詢需要星曜和地支宮名')
    rows=natal(*args.terms) if args.natal else lookup(args.terms)
    print(json.dumps({'僅供定位，無候選不表示未載':list(rows)[:args.limit]},ensure_ascii=False))
