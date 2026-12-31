"""分段比較已核的引動條件。集合包含只用於查證先後，不估算事件機率。"""
from copy import deepcopy

if __package__:
    from . import palace_structure as ps
else:
    import palace_structure as ps

TOPICS={'career':('官祿',),'marriage':('夫妻',),'wealth':('財帛','田宅')}
BIRTH={'金星':'巳','木星':'亥','水星':'申','火星':'寅','土星':'寅'}
ORDER_REFS=['大小限','小限兼主','小限分宮','四動','太歲另查','原流分查','原流相應','流年']
READ_REFS=['宮序','宮主','體用','恩難','制化','恩星無力','恩星司令','長生','歸垣','晝夜',
           '時令','四時','考伏逆','仇難遲行','高強','宮強異說']
LOCAL_REFS={'官祿':['援星','受制','行限'],'夫妻':['七宮','孛入妻','孛入夫'],'財帛':['財主','財主行度','田財聯查'],
            '田宅':['田主','田財聯查']}
POS='得助推進偏向'
NEG='受剋受挫偏向'
OPEN='吉凶相持待核'


def sources():
    records=dict(ps.sources())
    for name in ('contact_sources','wealth_sources','marriage_sources','year_comparison_sources'):
        records.update(ps.read_sources(name))
    return {k:deepcopy(records[k]) for k in dict.fromkeys(
        ORDER_REFS+READ_REFS+['升殿','度主']+sum(LOCAL_REFS.values(),[]))}


def motion_ok(p):
    return p['星'] in ('太陽','太陰') or p['行度']=='順'


def injury_geometry(ctx, helper, enemy):
    """《御定五星精義》10、18 頁。只認局部克制的幾何，不能證明傷之甚。"""
    place=ctx['positions'].get(helper)
    links={s:ps.relation(ctx['positions'].get(s),place) for s in enemy}
    record=dict(宮主仇星對援星=links,同時為援星之難={},制化候選={},缺星=[],
                宮位層受剋=None,狀態='待核',保留=[],依據=['恩難','制化','恩星無力','時令','考伏逆'])
    if helper not in BIRTH or not place:
        record['保留'].append('四餘無獨立七政恩難列' if helper not in BIRTH else '缺援星落支')
        return record

    own=ps.profile(helper,ctx)
    table=own['相對星表']
    positions=ctx['positions']
    def visible(stars):
        points={s:ps.relation(positions.get(s),place) for s in stars}
        return {s:v for s,v in points.items() if v in ps.ASPECT.values()}

    threats=visible(s for s in enemy if s in table['難'])
    record['同時為援星之難']=threats
    record['制化候選']={k:visible(table[k]) for k in ('恩','次恩','用')}
    record['缺星']=[s for s in ps.STARS if not positions.get(s)]
    if not threats:
        if None in links.values():
            record['保留'].append('宮主仇星缺位')
        else:
            record.update(宮位層受剋=False,狀態='未見雙重角色守照')
        return record

    # 不把「有制化候選」當作已解救。克者自身受制、遲逆或不知行度時也不判勝。
    holds=record['保留']
    if record['缺星']:
        holds.append('星位不全')
    if any(record['制化候選'].values()):
        holds.append('援星見恩或用，另核制化')
    if own['歸垣'] or own['時令對照'] in (None,'得令','季月另核'):
        holds.append('援星得地或時令須另核')
    if own['行度']!='順' or own['有光'] is None:
        holds.append('援星行度或晝夜須另核')
    for star in threats:
        if star not in BIRTH:
            holds.append(star+'屬四餘，克力待核')
            continue
        attack=ps.profile(star,ctx)
        if attack['行度']!='順' or attack['時令對照']=='衰極':
            holds.append(star+'行度或失令須另核')
        if attack['落點查核']['見']['難'] is not False:
            holds.append(star+'自身受制待核')
    if not holds:
        record.update(宮位層受剋=True,狀態='仇難同指，所查守照未見制化')
    return record


def support(ctx,house,enemy,*,injuries=()):
    """每顆正恩獨立核對。injuries 僅供研究者傳入另案已核的反證，不能放行。"""
    rows=[]
    links={r['星']:r for r in house['援星候選'] if r['取用角色']=='恩'}
    proofs={s:[] for s in links}
    for proof in injuries:
        # 只收針對本宮、本星的具名證據。盤面原標、相位或缺證都不視為受傷證明。
        if (not isinstance(proof,dict) or not isinstance(proof.get('援星'),str)
                or proof.get('宮名')!=house['宮名']
                or proof.get('援星') not in links or proof.get('仇星') not in enemy
                or not ctx['positions'].get(proof['仇星'])
                or not isinstance(proof.get('核證依據'),str) or not proof['核證依據'].strip()):
            raise ValueError('破恩核證須指向本宮正恩、已知仇星及獨立核證依據')
        proofs[proof['援星']].append({k:proof[k] for k in ('仇星','核證依據')})
    for name,link in links.items():
        place=link['落支']
        geometry=injury_geometry(ctx,name,enemy)
        enemy_links=geometry['宮主仇星對援星']
        contacts=[s for s,v in enemy_links.items() if v in ps.ASPECT.values()]
        # 七強外只說明宮位，援星無力須另有逐星證據。
        notes=[r for r in link['限制'] if r=='落七強以外']
        base=[r for r in link['限制'] if r not in notes]
        review=[]
        unknown=[]
        if link.get('待核'):
            unknown.append(link['待核'])
        if link.get('自身見難') is not False:
            unknown.append('自身見難待查制化' if link.get('自身見難') else '自身見難未核')
        if link.get('行度') in ps.MOTION_REVIEW:
            unknown.append('考伏逆例外缺君前、受生與剋戰核證')
        elif not link.get('行度'):
            unknown.append('行度未核')
        if link.get('七強宮') is None:
            unknown.append('七強宮未核')
        if link.get('時令對照') in (None,'季月另核'):
            unknown.append(link.get('時令對照') or '時令未核')
        if link.get('有光') is None:
            unknown.append('晝夜未核')
        powerless=[]
        if ps.palace_lord(place) in enemy:
            powerless.append('陷仇宮')
        if proofs[name]:
            powerless.append('為仇星所傷')
        if None in enemy_links.values():
            review.append('宮主仇星缺位，未排除破恩')
        if contacts and not proofs[name]:
            review.append('宮位層受剋，傷勢仍待核' if geometry['宮位層受剋']
                          else '宮主仇星守照援星，是否受傷待核')
        if name in BIRTH:
            own=ps.profile(name,ctx)
            if own['落點查核']['見']['仇'] is None:
                review.append('援星自身仇星缺位，不能排除受傷')
            elif own['落點查核']['見']['仇']:
                # 援星自己的仇星可生其難，不等於克援星者。見難時仍受原限制。
                notes.append('援星自身見仇，另核是否生難')
        unknown.extend(review)
        blockers=base+review
        limits=powerless+blockers
        season=link.get('時令對照')
        command=None if season in (None,'季月另核') else season=='得令'
        light=link.get('有光')
        birth=place==BIRTH[name] if name in BIRTH else None
        applicable=house['宮名'] in ('命宮','田宅','財帛','官祿','福德')
        conditions=dict(司令=command,有光=light,長生=birth,
                        照本宮=any(r['部位']=='本宮' for r in link['照見']))
        # 未知不推定無傷。僅評估古籍分句在本層能否採用，不能據此宣稱全盤無害。
        if not applicable:
            status='不適用'
        elif powerless or False in conditions.values():
            status='不成立'
        elif blockers or None in conditions.values():
            status='待核'
        else:
            status='成立'
        rows.append(dict(星=name,落支=place,部位=link['照見'],限制=limits,
                         宮主仇星對援星=enemy_links,明確無力條件=powerless,
                         自動判傷=geometry,減勢與附註=notes,
                         四條無力=dict(陷仇宮='陷仇宮' in powerless,
                                    為仇星所傷=True if proofs[name] else None,
                                    與他星相戰=None,黨於餘星=None),
                         已證受傷=proofs[name] or None,未知=unknown,
                         受傷狀態='已核傷' if proofs[name] else '未知',
                         司令=command,有光=light,長生=birth,
                         救應分句=dict(適用=applicable,條件=conditions,狀態=status),
                         依據=['恩星無力','恩星司令','制化','時令','考伏逆','長生','高強','恩難']))
    return rows


def missing_roles(ctx,main):
    """按《御定五星精義》頁 10 逐宮取用，空宮的完整性另查。"""
    by_star={s:role for role,stars in main['相對星表'].items() for s in stars}
    by_star[main['星']]='宮主'
    return {s:by_star.get(s,'表外') for s in ps.STARS if not ctx['positions'].get(s)}


def judge(ctx,house,blockers,*,injuries=()):
    """只依宮位與行度。結構線索、狹義救應與尚未核實的全盤制化分開。"""
    main=house['宮主']
    name=house['宮名']
    sites=[house['本宮'],main['落點查核']]
    seen={key:{link['星'] for site in sites if site for link in site['守照']
               if link['相對角色']==key} for key in ps.ROLES}
    helpers=support(ctx,house,main['相對星表']['仇'],injuries=injuries)
    verified=[h['星'] for h in helpers if not h['限制']]
    rescue=[h['星'] for h in helpers if h['救應分句']['狀態']=='成立']
    month=ctx['config'].get('solar_month_branch')
    season_status=('缺節月支' if month not in ps.SEASONS else
                   '已知季月，土令起迄未定' if month in ps.QUARTER_END else '已知節月支')
    reasons=list(blockers)
    if not main['落支']:
        reasons.append('宮主落支未核')
    missing=missing_roles(ctx,main)
    # 已核的正恩不因同類缺席失效。反向推斷「未見恩用」須逐項查全。
    for star,role in missing.items():
        if role=='難':
            reasons.append(star+'為難星，守照未明')
        elif role=='仇' and seen['恩']:
            reasons.append(star+'為仇星，未排除破恩')
        elif role in ('恩','次恩','用') and seen['難'] and not rescue:
            reasons.append(star+'為'+role+'，未排除救應')
    if main['有光'] is None:
        reasons.append('晝夜待核')
    if not motion_ok(main):
        reasons.append('宮主行度待核' if not main['行度'] else '宮主遲留伏逆，另核君前及受生')
    if main['時令對照']=='得令':
        for site in sites:
            for ex in ps.seasonal_exception(main['星'],site,ps.SEASONS.get(ctx['config'].get('solar_month_branch'))):
                reasons.append(ex['條件']+'，難星可能轉用')
    if main['時令對照'] in (None,'季月另核'):
        reasons.append('時令未定，'+season_status)
    if main['時令對照']=='衰極' and (not seen['難'] or seen['恩']):
        reasons.append('主星失時，另核身命取用')
    # 共現本身不裁決破恩。若有不受此局部衝突牽連的正恩，仍須另過強弱與救應門檻。
    if seen['仇'] and seen['恩'] and not verified:
        reasons.append('仇恩並見，無通過逐星核對的正恩')
    if any(ps.profile(star,ctx)['行度'] in ps.MOTION_REVIEW
           for star in seen['難'] if star in BIRTH):
        reasons.append('仇難遲行可能減害')
    if name=='夫妻' and ctx['gender'] not in ('男','女'):
        reasons.append('未選古籍分支，僅列七宮守照')
    danger=sorted(seen['難'])
    # 四餘按原表列難，不借五星的順行判準。該表七列均未以日月為難。
    other_dangers=[star for star in danger if star not in BIRTH]
    strength=main['歸垣'] or main['時令對照']=='得令'
    possible=any(seen[k] for k in ('用','次恩','恩'))
    direction=OPEN
    relief='所查守照未見難星' if not danger else '救應待核'
    if reasons:
        relief='救應待核'
    elif danger:
        if rescue:
            direction,relief=POS,'恩星司令、有光、長生照宮的救應分句成立'
        elif not possible:
            relief='所查守照未見恩用，其他救應未排除'
            if (not other_dangers and all(ps.profile(star,ctx)['行度']=='順' for star in danger)
                    and not strength and main['時令對照']=='衰極'
                    and not main['有光']):
                direction=NEG
            else:
                reasons.append('難星效力或宮主自身抗衡仍須查證')
        else:
            reasons.append('援難並見，未證救應成立')
    elif verified and strength and main['時令對照'] not in ('衰極','季月另核') and main['七強宮']:
        direction=POS
    else:
        reasons.append('未核到足以支持單一方向的主星與正恩條件')
    # 下列說明只揭露適用範圍，不重設已核的方向。
    if missing:
        reasons.append('星位未核（相對宮主）'+ '、'.join(s+'〔'+r+'〕' for s,r in missing.items()))
    if other_dangers:
        reasons.append('、'.join(other_dangers)+'依恩難表列難，四餘不套五星順行，未據此判受挫')
    if main['宮強異說']:
        reasons.append(main['宮強異說']+'。本欄七強僅採《御定五星精義》')
    return dict(方向=direction,適用='僅限本宮與宮主，未判全盤勝負或具體事件',宮主=main['星'],落支=main['落支'],歸垣=main['歸垣'],
                晝夜勢=main['勢'],時令=main['時令對照'],行度=main['行度'],
                節月查核=dict(月支=month,狀態=season_status),
                仇恩共現=bool(seen['仇'] and seen['恩']),
                核驗範圍='已核正恩限宮位守照，未核傷不等於無傷。遲留伏逆仍須另核君前、受生與剋戰。',
                缺星角色=missing,守照={k:sorted(v) for k,v in seen.items()},正恩逐星=helpers,已核正恩=verified,
                救應=relief,救應星=rescue if direction==POS and danger else [],
                保留=list(dict.fromkeys(reasons)),依據=READ_REFS+LOCAL_REFS[name])


def targets(house):
    loc={house['本宮']['支']:['本宮']}
    landing=house['宮主']['落支']
    if landing:
        loc.setdefault(landing,[]).append('宮主落點')
    return loc


def valid(branch):
    return branch if branch in tuple(ps.t.BR) else None


def observe(ctx,seg):
    major=valid(seg.get('major_limit'))
    small=valid(seg.get('small_limit'))
    tai=valid(seg.get('tai_sui_branch'))
    ruler=ps.palace_lord(small)
    rows,status,rejected=ps.checked_samples(seg)
    stars=ps.sample_detail(rows,rejected)
    return dict(起=seg['start_utc'],迄=seg['end_utc'],年界=seg['scenario_id'],取法=seg.get('source',{}),
                大限=major,小限=small,小限主=ruler,小限主落支=ctx['positions'].get(ruler),
                太歲=tai,採樣核對=status,剔除星=rejected,缺項=seg.get('missing',[]),
                有效採樣星=[k for k,v in stars.items() if v['核對時點數']]),rows


def evidence(ctx,house,point,labels,window,rows):
    """同一段、同一支取證。本宮及宮主落點不互借證據，小限與其主不重計。"""
    master=house['宮主']['星']
    moves=ps.t.year_moves(window['太歲']) if window['太歲'] else {}
    flow=ps.transit_contacts(rows,point,master)
    residents=[k for k in ps.STARS if ctx['positions'].get(k)==point]
    parts=[]
    if point==window['大限']:
        parts.append('大限')
    small=[]
    if point==window['小限']:
        small.append('小限到宮')
    if point==window['小限主落支']:
        small.append('小限主臨')
    if small:
        parts.append('小限')
    if point in moves:
        parts.append('太歲')
    same=[r['星'] for r in flow or [] if r['星'] in residents]
    # 《三辰通載》入七宮分句不能代替《綱目》原守相應。逐支保留觀測，
    # 僅把未見本命同星的單獨流孛留作旁證，不影響同段其他流曜。
    secondary=(house['宮名']=='夫妻' and bool(flow)
               and all(r['星']=='月孛' for r in flow) and not same)
    if flow and residents and not secondary:
        parts.append('原流同支')
    flow_known=True if '原流同支' in parts else (
        False if not residents and len(ctx['positions'])==11 else None)
    small_hit=True if small else (False if window['小限主落支'] else None)
    shared=ps.both(point in moves if moves else None,flow_known)
    major_join=ps.both(point==window['大限'] if window['大限'] else None,shared)
    small_join=ps.both(small_hit,shared)
    if major_join or small_join:
        label=('大小限' if major_join and small_join else '大限' if major_join else '小限')+'歲流同引'
    elif not parts:
        label='所查未見引動'
    else:
        label='單層引動' if len(parts)==1 else '多層同引'
    gaps=[]
    if window['大限'] is None:
        gaps.append('大限交接')
    if small_hit is None:
        gaps.append('小限或小限主')
    if not moves:
        gaps.append('太歲')
    if secondary:
        gaps.append('流孛單獨過支，未核到本命同星，僅列旁證')
    elif flow_known is None:
        gaps.append('原流同支未證')
    return dict(部位=labels,支=point,引動=parts,層別=label,待核=gaps,小限依據=small,小限主兼宮主=(
            window['小限主']==master if window['小限主'] else None),
            四動=moves.get(point),原守=residents,流曜=flow,原流同星=same,
            流孛旁證=dict(本命孛支=ctx['positions'].get('月孛'),七宮支=house['本宮']['支'],
                        依據=['七宮','孛入妻','孛入夫','原流相應']) if secondary else None,
            大限歲流同引=major_join,小限歲流同引=small_join,
            同引來源=label if major_join or small_join else None,
            限制='同支只列位置，原流相應及緊切待核，空宮流過不作原流同支')


def covers(a,b):
    # 大限為正，小限為副。僅於其餘條件皆可涵蓋時比較主副，不能替代兩限俱見。
    return b<=a or ('大限' in a and '小限' in b and '大限' not in b and b-{'小限'}<=a)


def dominates(stronger,weaker):
    """每個較弱見證都要由某一個較強見證覆蓋。禁止把跨段條件取聯集。"""
    return all(any(covers(a,b) for a in stronger) for b in weaker)


def strata(signatures):
    remaining=set(signatures)
    layers=[]
    while remaining:
        front=[b for b in sorted(remaining) if not any(
            dominates(signatures[a],signatures[b]) and not dominates(signatures[b],signatures[a])
            for a in remaining if a!=b)]
        layers.append(front)
        remaining.difference_update(front)
    return layers


def response(reading,check):
    # 只核同支同星是否呼應本命已見的一面。流星本身吉凶仍須另證。
    direction=reading['方向']
    same=set(check['原流同星'])
    opposed=sorted(same.intersection(reading['守照']['難']))
    support=sorted(same.intersection(reading['已核正恩']))
    out=dict(正恩原流同星=support,難星原流同星=opposed,查證方向=OPEN,同引來源=check['同引來源'],
             依據=['大小限','小限兼主','原流相應','流年','太歲另查'])
    if (check['大限歲流同引'] or check['小限歲流同引']) and bool(opposed)!=bool(support):
        if (direction==POS and support) or (direction==NEG and opposed):
            out['查證方向']=direction
    return out


def witness(n,sets,mode,details):
    best=[s for s in sorted(sets,key=lambda x:sorted(x)) if not any(s<other for other in sets)]
    links=[]
    for window in details:
        if n!=window['年份'] or mode not in window['年界'].split('+'):
            continue
        for row in window['逐點']:
            evidence_set=frozenset(row['引動'])
            if evidence_set in best:
                links.append(dict(分段=window['分段'],支=row['支'],層別=row['層別'],
                                  同引來源=row['同引來源'],查證方向=row['同向複核']['查證方向']))
    return dict(年份=n,同段條件=[sorted(s) for s in best],回查=links)


def boundary_review(order,details):
    """各口徑首層取聯集，回查所有有效段。不可把兩支、兩段或兩案拼接。"""
    ranks={mode:{year:t['層序'] for t in tiers for year in t['年份']}
           for mode,tiers in order.items()}
    leaders=sorted({year for levels in ranks.values() for year,k in levels.items() if k==1})
    result=[]
    for year in leaders:
        modes={}
        for mode,levels in ranks.items():
            points=[]
            for w in details:
                if w['年份']!=year or mode not in w['年界'].split('+'):
                    continue
                for row in w['逐點']:
                    if row['原流同星'] or row['四動']:
                        points.append(dict(分段=w['分段'],支=row['支'],部位=row['部位'],
                                           四動=row['四動'],原流同星=row['原流同星'],
                                           同星兼四動=bool(row['原流同星'] and row['四動'])))
            modes[mode]=dict(層序=levels.get(year),逐點=points)
        result.append(dict(年份=year,各界=modes))
    return result


def compare(ctx,house,years,reading):
    signatures={}
    details=[]
    withheld=[]
    for year in years:
        n=year['年份']
        if not year.get('segments'):
            withheld.append(dict(年份=n,原因=year.get('限制','無有效分段')))
        for i,seg in enumerate(year.get('segments',[]),1):
            if seg['precision']!='instant' or seg.get('conflict'):
                withheld.append(dict(年份=n,分段=i,原因=seg.get('conflict') or seg.get('missing') or '時刻未定'))
                continue
            window,rows=observe(ctx,seg)
            checks=[evidence(ctx,house,p,labels,window,rows) for p,labels in targets(house).items()]
            for point in checks:
                point['同向複核']=response(reading,point)
            details.append(dict(年份=n,分段=i,**window,逐點=checks))
            for mode in seg['scenario_id'].split('+'):
                family=signatures.setdefault(mode,{}).setdefault(n,set())
                family.update(frozenset(item['引動']) for item in checks)
    order={}
    for mode,group in signatures.items():
        order[mode]=[dict(層序=i,年份=layer,各年最完整見證=[
            witness(n,group[n],mode,details) for n in layer])
                     for i,layer in enumerate(strata(group),1)]
    return dict(各年界查證順序=order,同段證據=details,未列入段=withheld,依據=ORDER_REFS)


def build(chart,facts,years,selection,contacts=None):
    ctx=ps.rc.context(chart,facts)
    coarse=dict(ctx,lodges={},degree_lord=None)
    topics=tuple(n for names in TOPICS.values() for n in names) if selection=='all' else TOPICS[selection]
    blockers=[]
    if chart.get('boundary_warning'):
        blockers.append('原盤交界待核')
    base=ps.foundation(dict(chart,命度=None,命度主=None),coarse)
    blockers.extend(base['口徑待核'])
    result={}
    refined={}
    degree_gaps=[]
    degree=ps.degree_lord(chart,degree_gaps)
    for name in topics:
        h=ps.house(coarse,name)
        if not h:
            result[name]=dict(狀態='命宮待核',各年界查證順序={})
            continue
        reading=judge(coarse,h,blockers)
        comparison=compare(coarse,h,years,reading)
        if blockers or not h['宮主']['落支']:
            comparison['各年界查證順序']={}
            comparison['不排序原因']=blockers or ['宮主落支未核']
        comparison['年界首層複核']=boundary_review(comparison['各年界查證順序'],comparison['同段證據'])
        result[name]=dict(結構=reading,**comparison)
        main=h['宮主']['星']
        profile=ps.profile(main,ctx)
        angles=contacts.get('可核本命黃經',{}) if contacts else {}
        hits=None
        if main in angles:
            hits=[i for i,event in enumerate(contacts['同經彙整']['時窗'],1) if event['原星']==main]
        refined[name]=dict(宮主=main,宿=profile['宿'],升殿=profile['升殿'],
                           原盤宮主黃經=angles.get(main),同經時窗序號=hits,依據=['升殿','原流分查'])
    if not degree and not degree_gaps:
        degree_gaps.append('命度主未提供或宿名未確定')
    if contacts and '大限頂度' in contacts:
        for name, item in refined.items():
            main = item['宮主']
            item['大限頂度'] = [hit for hit in contacts['大限頂度'] if hit['原星']==main]
            item['逐年交會'] = []
            for year in years:
                number = year['年份']
                indices = [index for index in item['同經時窗序號'] or []
                           if any(ref['年']==number for ref in contacts['同經彙整']['時窗'][index-1]['來源'])]
                item['逐年交會'].append(dict(年份=number,同經時窗序號=indices,
                    大限頂度=[hit for hit in item['大限頂度'] if hit['年']==number]))
    return dict(宮位層=result,精修層=dict(命度主=degree,度主落支=ctx['positions'].get(degree),
                度主疑點=degree_gaps,各宮=refined,同經彙整=deepcopy(contacts['同經彙整']) if contacts else None,
                同經待核=deepcopy(contacts['口徑待核']) if contacts else {},
                已核黃經星=list(contacts['可核本命黃經']) if contacts else [],
                依據=['度主','升殿','原流分查']),出處=sources(),
                說明=['查證序依同段同支的證據涵蓋關係，其餘條件相同時兩限俱見先於大限，大限先於小限。並列含相同或互不可比的條件。無加權，非事件機率。',
                    '只比較已核引動，缺樣不證明全年未到。年界分列，大小限分查，原守與流曜不跨層生剋。',
                    '夫妻宮單獨流孛未見本命同星僅列旁證。年界首層取聯集，先比同段同支的原流同星與太歲四動，不按口徑數定優先。',
                    '方向限本命宮位結構。夫妻分支和財田互見須回看分書條件，不能斷定具體事件。'])
