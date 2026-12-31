"""R94.3 雙口徑與水金短窗。僅供平行研究，不寫回本命或候選年序。"""
from datetime import timedelta
from functools import lru_cache
from math import isfinite
from itertools import pairwise

if __package__:
    from . import annual_balance as ab, birth_time
else:
    import annual_balance as ab
    import birth_time

ps, sky, yc = ab.ps, ab.sky, ab.yc
utc, iso = ab.cw.instant, ab.cw.iso
DAY = timedelta(days=1)
FAST = ('水星','金星')
SOURCES = dict(十八日='a06575bbf27c00f7',四立前='b54f7b6090f3b3c1',季月='6ada427bf7543e15',
               季水='ced544da817123ef',水伏見='98c4f4ca34fdbc17',金伏見='9d6a85c04925cc4a',
               伏逆='207aaf9827241bd9',星性=['311806183842dd1b','66a60241671430cf'])
# 下列兩個數值是研究窗，不是古籍相位或吉凶門檻。
WINDOW = 30*DAY
VENUS_BAND = 5


def season(chart):
    month = chart['config'].get('solar_month_branch')
    stamp = chart['timeline'].get('birth_instant')
    if month not in ps.SEASONS or not stamp:
        return dict(season_ruler_consensus='unknown',原因='缺節月或出生瞬間')
    point = utc(stamp)
    terms = sorted(row for k in range(point.year-1,point.year+2) for row in birth_time.terms(k))
    start,_,idx = max(row for row in terms if row[0]<=point)
    if ps.t.BR[idx]!=month:
        return dict(season_ruler_consensus='unknown',原因='出生與節月不符')
    ruler = dict(春='木星',夏='火星',秋='金星',冬='水星')[ps.SEASONS[month]]
    detail = dict(節月=month,月起UTC=iso(start))
    whole = ruler
    if month in ps.QUARTER_END:
        edge,name,_ = next(row for row in terms if row[0]>point)
        if name not in ('立夏','立秋','立冬','立春'):
            raise ValueError('季月未接四立')
        detail.update(次節=name,交節UTC=iso(edge),土旺起UTC=iso(edge-18*DAY),
                      距交節日=(edge-point)/DAY)
        whole='土星'
        if point>=edge-18*DAY:
            ruler=whole
    return dict(detail,十八日說=ruler,整月說=whole,
                season_ruler_consensus='shared' if ruler==whole else 'split')


def states(ruler):
    weak = {'木星':'土星','火星':'金星','金星':'木星','水星':'火星','土星':'水星'}[ruler]
    return {star:('得令' if star==ruler else '衰極' if star==weak else '原段未分強弱')
            for star in sky.PLANETS}


@lru_cache(maxsize=40000)
def lon(star, point):
    a = sky.engine()
    t = a.Time.Make(point.year,point.month,point.day,point.hour,point.minute,
                    point.second+point.microsecond/1e6)
    return sky.longitude(a,t,star)


def speed(star,point):
    return sky.delta(lon(star,point+DAY/2),lon(star,point-DAY/2))


def bisect(fn,lo,hi):
    a,b = fn(lo),fn(hi)
    if not a:
        return lo
    if not b:
        return hi
    if a*b>0:
        raise ValueError('未夾根')
    while hi-lo>timedelta(milliseconds=100):
        mid=lo+(hi-lo)/2
        d=fn(mid)
        if not d:
            return mid
        if (d>0)==(a>0):
            lo=mid
        else:
            hi=mid
    return lo+(hi-lo)/2


def track(star,start,end):
    """UTC 日網格加入視速度換號點，避免單日兩次過經被合併。"""
    points = [start]
    while points[-1]<end:
        points.append(min(points[-1]+DAY,end))
    values = [lon(star,x) for x in points]
    turns=[]
    for i in range(1,len(points)-1):
        if sky.delta(values[i],values[i-1])*sky.delta(values[i+1],values[i])<=0:
            a,b=points[i-1],points[i+1]
            if speed(star,a)*speed(star,b)<=0:
                turns.append(bisect(lambda x:speed(star,x),a,b))
    return [(x,lon(star,x)) for x in sorted(set(points+turns))]


def crossings(star,points,target):
    for (a,u),(b,v) in pairwise(points):
        d,e=sky.delta(u,target),sky.delta(v,target)
        if d==0:
            yield a
        elif d*e<0 and abs(d-e)<180:
            yield bisect(lambda x:sky.delta(lon(star,x),target),a,b)


def visibility(star,diff,velocity,rule):
    # 沿用 R92 顯式分星設定。無設定另列張果伏見近似，不能據此推斷肉眼可見。
    cut=rule.get('combust_lon_deg')
    threshold=rule.get('station_deg_day')
    if cut is not None or threshold is not None:
        source=rule.get('source')
        if (not isinstance(source,str) or source.strip() in ('',ps.t.U)
                or any(type(x) not in (float,int) or not isfinite(x) or x<0
                       for x in (threshold,cut) if x is not None)
                or (cut is not None and cut>180)):
            raise ValueError('水金顯式行度門檻或出處無效')
    if cut is None:
        cut=(16.5 if star=='水星' else 10.5)*360/sky.mansion_table()['circle']
        source=SOURCES['水伏見' if star=='水星' else '金伏見']
    else:
        source=rule['source']
    return dict(日距黃經差=abs(diff),伏界度=cut,伏界依據=source,伏=abs(diff)<=cut,
                日側='君前' if diff<0 else '君後' if diff>0 else '同經',
                日速=velocity,留界=threshold,留界依據=rule.get('source') if threshold is not None else None,行度=sky.motion(velocity,threshold))


def visits(star,points,target,rule,start,end):
    roots = list(crossings(star,points,target))
    bounds = []
    if star=='金星':
        bounds=sorted(x for sign in (-1,1) for x in crossings(star,points,target+sign*VENUS_BAND))
    for x in roots:
        if not start<=x<end:
            continue
        data=visibility(star,sky.delta(lon(star,x),lon('太陽',x)),speed(star,x),rule)
        if star=='水星':
            window=[iso(x),iso(x+WINDOW)]
        else:
            left=max((b for b in bounds if b<x),default=None)
            right=min((b for b in bounds if b>x),default=None)
            window=[iso(left) if left else None,iso(right) if right else None]
        yield dict(data,星=star,UTC=iso(x),星性窗=window)


def anchors(windows,contacts,branch):
    """四動為持續狀態，僅取真正換歲點。人工切段、元旦重列不算新動。"""
    out=[]
    for w in windows:
        if w['缺項'] or w['採樣核對']!='已核':
            continue
        lo,hi=utc(w['起']),utc(w['迄'])
        for hit in contacts.get('大限頂度',[]):
            if (not hit['交界'] and branch==hit['原星支']==w['大限']
                    and lo<=utc(hit['UTC'])<hi and hit['情境']==w['年界']):
                out.append((utc(hit['UTC']),'大限頂度',hit['原星']))
        for hit in contacts.get('同經彙整',{}).get('時窗',[]):
            a,b=map(utc,hit['時窗UTC'])
            if (hit['支']==branch and hit['原星']==w['小限主'] and hit['流曜'] not in FAST
                    and lo<=a<=b<hi and any(ref['情境']==w['年界'] for ref in hit['來源'])):
                out.append((a+(b-a)/2,'小限主同經',hit['流曜']))
    for prev,w in pairwise(windows):
        if (prev['迄']!=w['起'] or prev['太歲']==w['太歲'] or not w['太歲']
                or not prev['太歲'] or prev['缺項'] or w['缺項']):
            continue
        move=ps.t.year_moves(w['太歲']).get(branch)
        if move:
            out.append((utc(w['起']),'換歲'+move,None))
    return out


def flags(hit,events):
    stamp=utc(hit['UTC'])
    a,b=hit['星性窗']
    links=[]
    for x,name,other in events:
        if other==hit['星']:
            continue
        near=abs(x-stamp)<=WINDOW
        span=bool(a and b and utc(a)<=x<=utc(b))
        if near or span:
            links.append(dict(觸發=name,UTC=iso(x),星=other,三十日=near,星性窗=span))
    repeated=hit['行度']=='留' or hit['逆行重訪']
    clear=not hit['伏']
    near=any(x['三十日'] for x in links)
    timing=any(x['星性窗'] for x in links)
    return dict(重訪或留=repeated,非伏=clear,共振=near,星性=timing,
                去伏共振=near and clear,去伏重訪=repeated and clear,
                嚴交集=repeated and clear and near,星性嚴交集=repeated and clear and timing),links


def blockers(row,master,month_pending):
    """前兩欄是互斥分桶與多重原因。未採樣與節月是背景缺口，不能倒推成原因。"""
    if row['年度方向']!='待核':
        return {}
    actual=[e for e in row['引動'] if e['路徑']!='同星相併候選']
    causes={r for e in actual for r in e['保留']}
    if row['缺項']:
        bucket='缺段或採樣'
    elif not actual:
        bucket='未見合格內會'
    elif len(causes)==1:
        bucket=next(iter(causes))
    else:
        bucket='多重保留' if causes else '未分類'
    return dict(分桶=bucket,保留=sorted(causes),僅同支=bool(row['引動']) and not actual,
                未採樣直接恩難=[s for s in FAST if ab.role(master,s) in ab.SIGNS],
                季月另核=month_pending)


def mark_returns(rows):
    """同流曜、同目標、同年界逐年分組後，只有跨順逆換向的後次過經算重訪。"""
    seen=set()
    for i,r in enumerate(rows,1):
        seen.add(r['行度'])
        r.update(序次=i,年內次數=len(rows),逆行重訪={'順','逆'}<=seen)


def observed(chart,contacts,windows,life,master,cache):
    # 只用明示 ECT；分段後再匹配同支同年界的目標及觸發。
    start,end=utc(windows[0]['起']),utc(windows[-1]['迄'])
    opts=chart['config']['local_ephemeris']
    detail=chart['timeline'].get('排盤紀錄',{}).get('行度細節',{})
    tops={(x['原星'],x['年']) for x in contacts.get('大限頂度',[]) if not x['交界']}
    targets={life,master}|{s for s,_ in tops}
    events=[]
    for original,angle in contacts['可核本命黃經'].items():
        if original not in targets:
            continue
        branch=sky.project(angle,opts)[0]
        if not any(p['支']==branch for w in windows for p in w['逐點']):
            continue
        triggers=anchors(windows,contacts,branch)
        for star in FAST:
            key=(start,end,star,angle)
            if key not in cache:
                path=(start,end,star)
                if path not in cache:
                    cache[path]=track(star,start-120*DAY,end+120*DAY)
                rule=detail.get(star,{}).get('門檻',{})
                cache[key]=list(visits(star,cache[path],angle,rule,start,end))
            by_year={}
            for raw in cache[key]:
                x=utc(raw['UTC'])
                w=next((w for w in windows if utc(w['起'])<=x<utc(w['迄'])),None)
                if not w or w['缺項'] or w['採樣核對']!='已核':
                    continue
                year=w['年份']
                if original not in (life,master) and (original,year) not in tops:
                    continue
                p=next((p for p in w['逐點'] if p['支']==branch and original in p['原守']),None)
                if not p:
                    continue
                by_year.setdefault(year,[]).append(dict(raw,年份=year,分段=w['分段'],原星=original,支=branch))
            for hits in by_year.values():
                mark_returns(hits)
                for hit in hits:
                    masks,links=flags(hit,triggers)
                    events.append(dict(hit,條件=masks,共振見證=links))
    return events


def evaluate(row,hits,windows,base,life):
    by_key={(w['分段'],p['支']):p for w in windows for p in w['逐點']}
    existing=[]
    for e in row['引動']:
        p=by_key[e['分段'],e['交會']['支']]
        new=ab.assess(base,life,p,e['路徑'],e['交會'])
        existing.append(e if '流曜交界待核' in e['保留'] else new)
    # 去掉單一門檻的影子對照，逐筆取交集，不跨不同過經拼湊。
    variants={k:[] for k in ('重訪或留','共振','星性','去伏共振','去伏重訪','嚴交集','星性嚴交集')}
    for h in hits:
        point=by_key[h['分段'],h['支']]
        candidate=ab.assess(base,life,point,'水金短窗',dict(流曜=h['星'],原星=h['原星'],UTC=h['UTC']))
        for key,items in variants.items():
            if h['條件'][key]:
                items.append(candidate)
    shadow={key:ab.annual(existing+items,row['缺項']) for key,items in variants.items()}
    return dict(季令單獨=ab.annual(existing,row['缺項']),消融=shadow,
                合併短窗=shadow['嚴交集'],短窗覆核=variants['嚴交集'])


def build(chart,facts,comparison,contacts,annual):
    ctx=ps.rc.context(chart,facts)
    life=ps.palace_lord(ctx['life'])
    when=season(chart)
    result=dict(版本='R94.3',依據=SOURCES,季土=when,各宮={},
                限制=['伏界為伏見黃經差近似，君前後按晨夕側。君前未核廟旺受生與無戰不作豁免。',
                      '重訪、去伏、跨星及星性窗供消融，不改原序。首尾跨出查詢窗的共振未補推。'])
    if (not contacts.get('四餘連續求根',{}).get('啟用') or chart['timeline'].get('data_cutoff')
            or contacts.get('口徑待核') or set(contacts.get('可核本命黃經',{}))!=set(ps.STARS)):
        result['待核']='缺完整 R92 本命 ECT、授時模型或已截止'
        return result
    cache={}
    for name,q in comparison['宮位層'].items():
        if not q['各年界查證順序']:
            continue
        a=annual['各宮'][name]
        master=a['本命']['宮主']['星']
        pending=q['結構']['時令']=='季月另核'
        versions={}
        for label in ('十八日說','整月說'):
            if label not in when:
                continue
            variant=dict(ctx,令星試算=states(when[label]))
            versions[label]=ab.foundation(variant,name)
        topic=dict(季令對照=versions,年界={})
        result['各宮'][name]=topic
        for mode,rows in a['年度'].items():
            windows=[w for w in q['同段證據'] if mode in w['年界'].split('+')]
            if not windows:
                continue
            events=observed(chart,contacts,windows,life,master,cache)
            reports=[]
            for row in rows:
                n=row['年份']
                hits=[h for h in events if h['年份']==n]
                relevant=[w for w in windows if w['年份']==n]
                outputs={label:evaluate(row,hits,relevant,base,life)
                         for label,base in dict(原口徑=a['本命'],**versions).items()}
                reports.append(dict(年份=n,待核拆帳=blockers(row,master,pending),水金=hits,方向對照=outputs))
            topic['年界'][mode]=reports
    return result
