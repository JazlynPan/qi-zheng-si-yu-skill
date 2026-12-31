"""R94.2 逐段制化研究。原盤與流盤各自查證，不改候選年次序。"""
from datetime import timedelta

if __package__:
    from . import contact_windows as cw, natal_chart as natal, year_comparison as yc
else:
    import contact_windows as cw, natal_chart as natal, year_comparison as yc

ps, sky = yc.ps, cw.sky
CARDS = {k:v['source_card_id'] for k,v in yc.sources().items() if k in
         ('恩難','制化','歸垣','升殿','原流分查','原流相應','流年','四動','大小限')}
SIGNS = {'恩':'吉','難':'兇'}


def role(lord, star):
    return next((r for r,stars in ps.roles().get(lord,{}).items() if star in stars), None)


def foundation(ctx, name):
    house = ps.house(ctx,name)
    if not house:
        return None
    main = house['宮主']
    checks = yc.support(ctx,house,main['相對星表']['仇'])
    # 不把未查到制化當成無制化。只有已核的救應分句能明示成立。
    links = house['本宮']['守照']
    rescues = [x['星'] for x in checks if x['救應分句']['狀態']=='成立']
    return dict(星位缺項=sorted(set(ps.STARS)-set(ctx['positions'])),原盤受制={x['星']:('已見無力條件' if x['明確無力條件'] else '待核') for x in checks},
                制化待查={k:[x['星'] for x in links if x['相對角色']==k] for k in ps.ROLES},
                本宮=house['本宮'],宮主=main,正恩逐星=checks,
                受制證據=[(x['星'],x['明確無力條件']) for x in checks if x['明確無力條件']],
                通關候選=rescues,通關='局部救應成立，通關另核' if rescues else '待核',反證=[(x['星'],x['限制']) for x in checks if x['限制']],
                缺星=yc.missing_roles(ctx,main))


def moving_hits(chart, segments, contacts):
    """以大限段內線性黃經為目標。只在相鄰有效採樣間求根，不跨年界、交限或缺口。"""
    cfg = chart['config']
    opts = cfg.get('local_ephemeris') or {}
    step = opts.get('step_days')
    if (not contacts.get('四餘連續求根',{}).get('啟用') or type(step)!=int or not 1<=step<=30
            or cfg.get('limit_year_boundary')!='calendar_month_utc' or chart['timeline'].get('data_cutoff')
            or opts.get('zero_branch')!='戌' or opts.get('branch_step')!=-1
            or not sky.supported_projection(cfg)):
        return {}, ['未具備 R92 授時歲差與連續求根口徑']
    periods = ps.boundaries.major_rows(chart['timeline'],cfg,chart['命宮'])
    gap = timedelta(days=step)
    out, gaps = {}, []
    for n, seg in segments.items():
        if seg['precision']!='instant' or seg.get('conflict'):
            continue
        start,end = map(cw.instant,(seg['start_utc'],seg['end_utc']))
        rows,status,_ = ps.checked_samples(seg)
        period = next(((a,b,r) for a,b,r in periods if a<=start<end<=b and
                       r['branch']==seg.get('major_limit')),None)
        if not period or status!='已核' or not rows:
            gaps.append([n,'交限或採樣未核'])
            continue
        a,b,r = period
        offset = (ps.t.idx('戌')-ps.t.idx(r['branch']))%12*30
        span = r['span_deg']
        if not span:
            gaps.append([n,'零度'])
            continue

        def target(x):
            return (offset+span*((b-x)/(b-a)))%360

        rows = cw.contact_samples(rows,seg,cfg,gap)
        hits = out[n] = []
        for left,right in zip(rows,rows[1:]):
            lo,hi = map(cw.instant,(left['id'],right['id']))
            if hi-lo>gap:
                gaps.append([n,'採樣間隔過長'])
                continue
            for star in ps.TRANSIT_STARS:
                if not all(ps.usable_sample(row,star) for row in (left,right)):
                    continue
                angles = [row.get('sky',{}).get(star,{}).get('ECT') for row in (left,right)]
                if not all(map(cw.angle,angles)):
                    continue
                d,e = [sky.delta(v,target(x)) for v,x in zip(angles,(lo,hi))]
                if d==0 or e==0:
                    stamp = cw.iso(lo if d==0 else hi)
                    pair = [stamp,stamp]
                elif d*e<0 and abs(d-e)<180:
                    pair = cw.solve(star,target,lo,hi,cfg=cfg)
                else:
                    continue
                if not pair:
                    continue
                edge = list(map(cw.instant,pair))
                if any(sky.project(target(x),opts)[0]!=r['branch'] for x in edge):
                    gaps.append([n,'限度交界'])
                    continue
                lodges = {natal.lodge(target(x),sky.ji_angle(x))['宿'] for x in edge}
                if len(lodges)!=1:
                    gaps.append([n,'限度跨宿'])
                    continue
                lodge = lodges.pop()
                hit = dict(流曜=star,支=r['branch'],時窗UTC=pair,宿=lodge,
                           度主=ps.lookup.FULL[ps.lodge_lords()[lodge]])
                if hit not in hits:
                    hits.append(hit)
    return out,gaps


def pattern(original, flow):
    if original in ('吉','兇') and flow in ('吉','兇'):
        return '原'+original+'流'+flow+('相持' if original!=flow else '')
    return '原待核流'+flow if flow in ('吉','兇') else '待核'


def summarize(signs):
    known = set(signs) & {'吉','兇'}
    return '相持' if len(known)==2 else next(iter(known),'待核')


def triggers(w,p,events,roots,masters):
    """以原星為錨的內會、同星相併與移動限度入度。純流流外會不進入。"""
    branch = p['支']
    moved = p['四動']
    limit = bool({'大限','小限'} & set(p['引動']))
    for e in events:
        if e['支']!=branch or e['原星'] not in p['原守']:
            continue
        same = e['原星']==e['流曜']
        if e['原星'] in masters or (same and limit and moved):
            yield '同星同經' if same else '入主星度',e
    if limit and moved:
        for star in p['原流同星']:
            yield '同星相併候選',dict(流曜=star,原星=star,支=branch)
    if branch==w['大限']:
        for e in roots:
            if e['支']==branch:
                yield '流曜入限度',e


def strength(residents, star, branch):
    # 同軸比較，只能說哪一方歸垣。四餘無七政歸垣表，不能視為失地。
    def home(s):
        return ps.palace_lord(branch)==s if s in ps.roles() else None
    natal_home = {s:home(s) for s in residents}
    flow_home = home(star)
    axis = '待核'
    if natal_home and flow_home is not None and None not in natal_home.values():
        if all(natal_home.values()) and not flow_home:
            axis = '僅原守歸垣'
        elif not any(natal_home.values()) and flow_home:
            axis = '僅流曜歸垣'
        elif all(v==flow_home for v in natal_home.values()):
            axis = '同見歸垣' if flow_home else '均未歸垣'
        else:
            axis = '原守不一'
    return dict(原守歸垣=natal_home,流曜歸垣=flow_home,得地比較=axis,
                相對強弱='待核，歸垣一項不決勝負')


def assess(base, life, p, kind, hit):
    """分列題宮、命主與限度主。年度方向僅指所查恩難分句，非全盤吉凶。"""
    lord = base['宮主']['星']
    star = hit['流曜']
    at_degree = kind=='流曜入限度'
    ruler = hit.get('度主') if at_degree else lord
    relations = dict(命主=role(life,star),題宮主=role(lord,star),限度主=role(hit.get('度主'),star))
    if at_degree:
        relations['限宮主'] = role(ps.palace_lord(hit['支']),star)
    # 對原守的判定只依原盤，流曜僅就角色與到位另列，不生剋原守。
    disabled = {s for s,_ in base['受制證據']}
    original = summarize(SIGNS.get(role(lord,s)) for s in p['原守'] if s not in disabled)
    flow = SIGNS.get(role(ruler,star),'待核')
    issues = []
    if p['流孛旁證'] and star=='月孛':
        issues.append('夫妻單孛旁證')
    if kind=='同星相併候選':
        issues.append('僅同支未證同度')
    if hit.get('原星') in disabled or (star in disabled and star in p['原守']):
        issues.append('原星無力，不據此升格')
    if at_degree and not p['原守'] and p['四動'] not in ('填','吊'):
        issues.append('空限未見太歲填吊')
    if at_degree and not p['原守'] and (base['缺星'] or base.get('星位缺項')):
        issues.append('本命缺星，空限未定')
    if at_degree and relations['題宮主'] not in SIGNS:
        issues.append('未證題宮恩難')
    poles = {SIGNS[x] for x in relations.values() if x in SIGNS}
    if len(poles)>1:
        issues.append('命宮、題宮或限度喜忌相反')
    if original=='相持':
        issues.append('原守恩難並見')
    if flow=='待核':
        issues.append('非直接恩難或度主未核')
    mixed = pattern(original,flow)
    direction = ('待核' if issues else '相持' if mixed.endswith('相持') else flow)
    return dict(空支獨立引動候選=at_degree and not p['原守'] and not issues,
                路徑=kind,交會=hit,四動=p['四動'],角色=relations,原守分句=original,
                流年分句=flow,原流組合=mixed,局部方向=direction,保留=issues,
                強弱=strength(p['原守'],star,p['支']))


def flow_context(hit, seg, cfg, cache):
    """只在內會時窗核對流盤本身。未列入採樣的星不拿來推定無制。"""
    star = hit['流曜']
    if '時窗UTC' not in hit or star not in ps.roles():
        return None
    snapshots = []
    for stamp in hit['時窗UTC']:
        if stamp not in cache:
            cache[stamp] = {r['name']:r for r in sky.sample_at(stamp,cfg)['stars']}
        snapshots.append(cache[stamp])
    allowed = set(seg['sampled_stars'])
    if not any(ps.usable_sample(row,'火星') for row in seg['observations']):
        allowed.discard('火星')
    positions = {s:v['palace'] for s,v in snapshots[0].items() if s in allowed
                 and snapshots[1].get(s,{}).get('palace')==v['palace']}
    if positions.get(star)!=hit['支']:
        return dict(狀態='交界待核')
    place = ps.inspect_place(hit['支'],star,positions)
    return dict(狀態='流盤守照，不改原局',守照=[x for x in place['守照'] if x['相對角色']],
                見=place['見'],行度=snapshots[0][star]['motion'])


def annual(rows, missing):
    if missing:
        return '待核'
    signs = {r['局部方向'] for r in rows}
    return '相持' if '相持' in signs else summarize(signs)


def build(chart,facts,years,comparison,contacts):
    ctx = ps.rc.context(chart,facts)
    life = ps.palace_lord(ctx['life'])
    birth = foundation(ctx,'命宮')
    segments = {(y['年份'],i):seg for y in years for i,seg in enumerate(y.get('segments',[]),1)}
    roots,gaps = moving_hits(chart,segments,contacts)
    indexed = dict(enumerate(segments,1))
    exact = {}
    events = contacts.get('同經彙整',{}).get('時窗',[])
    for event in events:
        lo,hi = map(cw.instant,event['時窗UTC'])
        for ref in event['來源']:
            key = indexed.get(ref['分段序號'])
            if not key:
                continue
            seg = segments[key]
            if (ref['情境']==seg['scenario_id'] and ref.get('年',key[0])==key[0] and
                    cw.instant(seg['start_utc'])<=lo<=hi<cw.instant(seg['end_utc'])):
                exact.setdefault(key,[]).append(event)
    topics, cache = {}, {}
    for name,q in comparison['宮位層'].items():
        base = foundation(ctx,name)
        scenarios = {}
        for mode,layers in q['各年界查證順序'].items():
            output = []
            for item in years:
                year = item['年份']
                evidence, activations = [], []
                missing = [x for x in q['未列入段'] if x['年份']==year]
                windows = [w for w in q['同段證據'] if w['年份']==year and mode in w['年界'].split('+')]
                for w in windows:
                    key = year,w['分段']
                    if w['缺項'] or w['採樣核對']!='已核' or w['剔除星']:
                        missing.append(dict(分段=w['分段'],原因='交接或採樣未核'))
                    masters = {life,ps.palace_lord(ctx['body']),ps.palace_lord(w['大限']),w['小限主']}-{None}
                    for p in w['逐點']:
                        tops = [e for e in contacts.get('大限頂度',[])
                                if e['年']==year and e['原星支']==p['支']==w['大限']
                                and e['原星'] in p['原守'] and not e['交界']
                                and mode in e['情境'].split('+')
                                and cw.instant(w['起'])<=cw.instant(e['UTC'])<cw.instant(w['迄'])]
                        if tops or p['四動']:
                            activations.append(dict(分段=w['分段'],支=p['支'],四動=p['四動'],
                                原守角色={s:role(base['宮主']['星'],s) for s in p['原守']},
                                大限頂度=tops,單項決勝=False))
                        for kind,hit in triggers(w,p,exact.get(key,[]),roots.get(key,[]),masters):
                            row = assess(base,life,p,kind,hit)
                            segment = segments[key]
                            flow = (flow_context(hit,segment,chart['config'],cache)
                                    if contacts.get('四餘連續求根',{}).get('啟用') else None)
                            if flow and flow['狀態']=='交界待核':
                                row['保留'].append('流曜交界待核')
                                row['局部方向']='待核'
                            evidence.append(dict(分段=w['分段'],部位=p['部位'],流盤制化=flow,
                                                 引動=p['引動'],大限=w['大限'],小限=w['小限'],太歲=w['太歲'],**row))
                output.append(dict(年份=year,年度方向=annual(evidence,missing),太歲與頂度=activations,引動=evidence,缺項=missing))
            scenarios[mode] = output
        topics[name] = dict(本命=base,年度=scenarios,不排序原因=q.get('不排序原因',[]))
    return dict(版本='R94.2',命宮=birth,各宮=topics,依據=CARDS,限度缺口=gaps,
                限制=['年度方向限到位恩難，不裁定事件。相持不計票，未採樣與未見不等於不存在。',
                     '原盤與流年分查。空宮不等於無拱照，未核全盤互躔、護救與煞刃，不升格獨斷。',
                     '分段序號按各年由一開始。五日採樣間可能漏掉折返。沿用 R93 首層，不依方向重排。'])
