"""R83 官祿試作。只歸納可核實的結構，不將詩訣或流星回寫為本命。"""
from copy import deepcopy
if __package__:
    from . import palace_structure as ps
else:
    import palace_structure as ps

# 保留先前的查表與單元測試入口。
rc, lookup, t, routes = ps.rc, ps.lookup, ps.t, ps.routes
STARS, ASPECT, SEASONS, MOTION_REVIEW = ps.STARS, ps.ASPECT, ps.SEASONS, ps.MOTION_REVIEW
sources, roles, lodge_lords, palace_lord = ps.sources, ps.roles, ps.lodge_lords, ps.palace_lord
degree_lord, helper_limits, season_hint = ps.degree_lord, ps.helper_limits, ps.season_hint
seasonal_exception, relation, profile = ps.seasonal_exception, ps.relation, ps.profile
motion_note, impaired = ps.motion_note, ps.impaired


def foundation(chart, ctx):
    return ps.foundation(chart, ctx, career=True)


def cross_roles(base, master):
    """官祿主可能同時為另一主的難星。星體重複時仍只是一個落點。"""
    links = {}
    for role, row in base['諸主'].items():
        if not row:
            links[role] = None
            continue
        star = master['星']
        tag = next((name for name,group in row['相對星表'].items() if star in group), None)
        links[role] = dict(官祿主所屬=tag,同星=star==row['星'],
                           兩主位置=relation(master['落支'],row['落支']))
    return links


def career(ctx, base):
    row=ps.house(ctx,'官祿')
    if not row:
        return None
    return dict(官祿宮=row['本宮'],官祿主=row['宮主'],援星候選=row['援星候選'],
                官主對身命=cross_roles(base,row['宮主']),
                宮與主同支=row['宮與主同支'],分查=row['分查'],
                依據=['宮序','宮主','體用','受制','援星','制化'])


def coverage_gaps(chart, base, office, ctx):
    """缺少恩難星落點時，不能假設該星在守照範圍外。"""
    core = list(base['口徑待核'])
    fine = []
    if chart.get('boundary_warning'):
        core.append('盤面有交界提醒，須分情境核對')
    if not base['命宮']:
        core.append('命宮待核')
    for key in ('身宮','四時','晝夜'):
        if not base[key]:
            fine.append('月份有原標，節月支未核' if key=='四時' and base['月份原標'] else key+'待核')
    anchors = base['諸主']
    for key, row in anchors.items():
        if not row and key=='命度主':
            fine.append(key+'未定')
        elif row and not row['落支']:
            fine.append(key+'未定位')

    main = office['官祿主']['星'] if office else None
    essential = set()
    if main:
        table = roles()[main]
        essential.update([main, *table['恩'], *table['難']])
    for star in STARS:
        if star not in ctx['positions']:
            target = core if star in essential else fine
            target.append('官祿主未定位' if star == main else '本命缺星：'+star)
    if office:
        master = office['官祿主']
        if not master['宿']:
            fine.append('缺官祿主宿名，不能核升殿')
        if main not in ('太陽','太陰') and not master['行度']:
            fine.append('官祿主行度待核')
    return core, fine


def precision_items(chart, base, office, ctx):
    """欄位可用性獨立列報，不能替代整盤的缺口及另核條件。"""
    physical = ctx['physical']
    master = office['官祿主'] if office else {}
    star = master.get('星')
    rows = {}

    def record(key, value, source, need, *, conflict=False, skip=False):
        if skip:
            rows[key] = {'狀態':'不適用','原因':need}
        elif conflict:
            rows[key] = {'狀態':'衝突','待補':need}
        elif value is None:
            rows[key] = {'狀態':'待核','待補':need}
        else:
            rows[key] = {'狀態':'可列','值':value,'依據':source}

    record('身宮',base['身宮'] or None,'身宮原標','明列身宮與取法')
    record('四時',base['四時'],'config.solar_month_branch','獨立核定節月支，月份原標不代填')
    record('晝夜',base['晝夜'],'晝夜原標' if chart.get('晝夜') else '本命日出沒補算',
           '核對晝夜原標或出生瞬間、時區、地點與取法',conflict='晝夜' in physical.get('衝突',[]))
    record('官祿主落支',master.get('落支'),'本命落星','確認命宮與官祿主落支')
    record('官祿主宿',master.get('宿'),'星曜宿度','確認官祿主宿名')
    lights = star in ('太陽','太陰')
    states = ctx['motion'].get(star,set())
    computed = star in physical.get('七政',{}) and not physical.get('原行度',{}).get(star)
    record('官祿主行度',master.get('行度'),'本命日速補算' if computed else '行度原標',
           '日月免查五星行度' if lights else '確認官祿主順逆留伏原標或顯式補算',
           conflict=len(states)>1 or star in physical.get('衝突',[]),skip=lights)
    absent = [name for name in STARS if name not in ctx['positions']]
    record('十一曜',None if absent else len(STARS),'本命落星','補落支 ' + '、'.join(absent))
    return rows


def synthesize(chart, base, office, ctx):
    """先確認體用，精修條件不足時只陳述恩難星守照。"""
    core, fine = coverage_gaps(chart, base, office, ctx)
    out = dict(方向='待核',證據層次='骨架不足',骨架缺口=core,未核精修項=fine,
               缺口=core+fine,支持=[],受制=[],另核=[],參看附註=[],
               已核正恩=[],行度分查=[],初判限制=[],
               依據=['仇難遲行','考伏逆','恩星無力','體用','宮度','援星','受制','制化','四時','衰旺','時令','晝夜','高強'])
    if not office:
        return out
    master = office['官祿主']
    main = master['星']
    if master['有光'] is False:
        out['參看附註'].append('官祿主失光，勢受限，力另查')
    if master['時令對照'] in ('衰極', '季月另核'):
        out['另核'].append('官祿主按五行對照為'+master['時令對照']+'，須核時令')
    if master['歸垣']:
        out['支持'].append('官祿主歸垣')
    if master['升殿']:
        out['支持'].append('官祿主升殿')
    if master['行度'] in MOTION_REVIEW:
        out['另核'].append('官祿主'+motion_note(master))
    # 宮和主同支只列一次，其他重疊位置也不計票。
    sites = {'本宮':office['官祿宮']}
    if not office['宮與主同支'] and master['落點查核']:
        sites['主星落點']=master['落點查核']
    has_support = False
    for key,place in sites.items():
        seen=place['見']
        for link in place['守照']:
            star, role = link['星'], link['相對角色']
            if role not in ('仇','難') or star not in routes.LORDS:
                continue
            movement=profile(star,ctx)['行度']
            if movement in MOTION_REVIEW:
                delayed=movement=='遲'
                hint='遲行有減輕之說，未判解救' if delayed else '退留伏逆另核，不能逕套遲行'
                out['行度分查'].append(dict(部位=key,星=star,角色=role,行度=movement,
                                            提醒=hint,依據='仇難遲行' if delayed else '考伏逆'))
                out['另核'].append(key+role+'星'+star+'，'+hint)
        if seen['恩']:
            has_support = True
            out['支持'].append(key+'見恩')
        if seen['難']:
            out['受制'].append(key+'見難')
            if seen['恩'] or seen['用'] or seen['次恩']:
                out['另核'].append(key+'亦見恩、次恩或用，須核援星是否得力')
        if seen['仇'] and seen['恩']:
            out['另核'].append(key+'恩仇並見，須查是否破恩')
        # 四時仍記曆季，季月的令星待定，不能當作春木、秋金已得令。
        if master['時令對照'] != '得令':
            continue
        for ex in seasonal_exception(main,place,base['四時']):
            out['另核'].append(key+ex['條件']+'（'+ex['位置']+'），'+ex['處置'])
    pending=[]
    out['已核正恩']=[r['星'] for r in office['援星候選'] if r['取用角色']=='恩' and not r['限制']]
    for row in office['援星候選']:
        if row.get('有光') is False:
            out['參看附註'].append(row['星']+'失光，勢受限，力另查')
        if row['限制']:
            # 另有合格正恩時，四餘未知不構成反證。實見仇、難仍由上方獨立檢查。
            block = row['取用角色']=='恩' and not out['已核正恩']
            notes = out['另核'] if block else out['參看附註']
            detail=row['星']+'（'+row['取用角色']+'）'+ '、'.join(row['限制'])+'，不能逕作解救'
            notes.append(detail)
            if not impaired(row):
                pending.append(detail)
    if master['宮強異說']:
        out['另核'].append('官祿主所落宮有另說，方向僅按《御定五星精義》查核')
    if master['七強宮'] is False:
        out['另核'].append('官祿主在七強以外，不能只憑升殿判強')
    for key, row in base['諸主'].items():
        if not row or not row['落點查核']:
            continue
        notes = out['另核'] if key in base['主查'] else out['參看附註']
        link = office['官主對身命'][key]
        if link['官祿主所屬']=='難' and link['兩主位置'] in ASPECT.values():
            notes.append('官祿主對'+key+'屬難且在守照範圍，須查是否成克')
        if row['落點查核']['見']['難']:
            notes.append(key+'落處亦見難，須分查身命救應')
        if row['時令對照']=='衰極':
            notes.append(key+'對照時令見衰，須回查宮度取用')
        if row['七強宮'] is False:
            notes.append(key+'落處在七強以外，應核實際旺衰')
    if core:
        return out
    if fine:
        out['證據層次']='體用骨架初判（缺精修項）'
        if out['受制'] and has_support:
            out['方向']='體用見恩難並存'
        elif out['受制']:
            out['方向']='體用見難'
        elif has_support:
            out['方向']='體用見恩'
        else:
            out['方向']='體用未見恩難'
        out['初判限制']=out['受制']+[r for r in out['另核'] if r not in pending]
        if out['初判限制']:
            out['方向']+='（另有限制）'
        return out
    out['證據層次']='宮、主、身命已對照'
    if out['受制'] and (out['支持'] or out['另核']):
        out['方向']='見制，仍須核制化'
    elif out['受制']:
        out['方向']='受制線索較明確'
    elif out['已核正恩'] and not out['另核'] and (master['升殿'] or master['歸垣']):
        out['方向']='扶助線索較明確'
    else:
        out['方向']='尚無單一方向'
    return out


# 只註記原句談的是哪一面，不給權重。為防條文改版後錯套，每項都核原句。
DIRECT = {
    'B2-31':('扶助','月居官祿最高強'),
    'B2-32':('扶助','日居官祿要為主'),
    'B2-33':('受制','羅入官宮'),
    'B2-34':('受制','計入官祿'),
    'B2-77':('扶助','土木同宮福祿星'),
}


def supporting(ctx, ruling):
    """先完成結構核對，後讀篇章。正例、保留、反例皆可追索，不以分句反推星位。"""
    pool = dict(官祿直引=[],相反線索=[],待核=[],排除=[],相關旁證=[],其他主題條數=0)
    for rule in rc.catalog():
        if rule['scope']!='natal':
            continue
        if '事業' not in rule['event_domain']:
            pool['其他主題條數']+=1
            continue
        rid=rule['rule_id']
        row=rc.evaluate(rule,ctx)
        if row['pool']=='excluded':
            pool['排除'].append(rid)
            continue
        if row['pool']=='withheld':
            pool['待核'].append(rid)
            continue
        if rid not in DIRECT or row['pool']=='method_references':
            pool['相關旁證'].append(rid)
            continue
        voice, fragment = DIRECT[rid]
        src = rule['source']
        if fragment not in src['quote']:
            raise ValueError('官祿分句已變更，須複核 '+rid)
        issues = list(row['withheld_clauses'])+row['scope_notes'].get('output_limit',[])
        issues.extend(x['處置']+'「'+x['分句']+'」' for x in row['受限分句'])
        timing = None
        if rid=='B2-77' and ctx['day']!='晝':
            timing = '夜半範圍待核' if ctx['day']=='夜' else '晝夜待核'
        issues.extend(row['notice'])
        pool['官祿直引'].append(dict(條號=rid,原句側重=voice,時段限制=timing,
                                   來源=deepcopy(src),限制=issues))
    opposite = {'扶助線索較明確':'受制', '受制線索較明確':'扶助'}.get(ruling['方向'])
    for row in pool['官祿直引']:
        if row['原句側重']==opposite and not row['時段限制']:
            pool['相反線索'].append(row['條號'])
    pool['同題異向']=len({r['原句側重'] for r in pool['官祿直引']} & {'扶助','受制'})>1
    return pool


def time_layer(ctx, office, seg):
    out,seg=ps.intersections(ctx,office and office['官祿宮'],seg,'官祿',office and office['官祿主'])
    if seg is None:
        return out
    # 保留各書原有的行限條文用途，不把限宮壓逼當作官職變動。
    # 本命已經核過，不在每段重算日出沒或七政行度。
    samples = {r['id']:r['positions'] for r in seg['observations']}
    segment_ctx=dict(ctx,segment=seg,samples=samples)
    for rule in rc.catalog():
        if rule['scope']=='segment':
            row=rc.evaluate(rule,segment_ctx)
            if row['pool']!='excluded':
                out['段落對照'].append(dict(條號=row['rule_id'],分池=row['pool'],
                    限制=row['withheld_clauses']+row['scope_notes'].get('output_limit',[])))
    return out


def compare_months(chart, ctx):
    """只比較來源明列的候選，保留本案的節月缺項。"""
    cfg = ctx['config']
    candidates = cfg.get('solar_month_candidates')
    if candidates is None:
        return None
    if (not isinstance(candidates, list) or len(candidates) < 2
            or any(not isinstance(m, str) or m not in SEASONS for m in candidates)
            or len(set(candidates)) != len(candidates)
            or cfg.get('solar_month_branch') not in (None, '', t.U)):
        raise ValueError('節月並查須提供至少兩個不同的候選月支，不可與已定節月並填')
    options = []
    for month in candidates:
        choice = dict(ctx, config=dict(cfg, solar_month_branch=month))
        base = foundation(chart, choice)
        office = career(choice, base)
        result = synthesize(chart, base, office, choice)
        options.append(dict(節月=month, 四時=base['四時'],
                            官祿主時令=office['官祿主']['時令對照'] if office else None,
                            主查=base['主查'],已核正恩=result['已核正恩'],
                            諸主時令={k:r['時令對照'] if r else None for k,r in base['諸主'].items()},
                            方向=result['方向'], 另核=result['另核'], 缺口=result['缺口']))
    common = {k:options[0][k] for k in ('四時','官祿主時令')
              if options[0][k] and all(item[k]==options[0][k] for item in options)}
    # 方向相同仍要逐項核對月令與取用依據，不能讓同一個缺欄標籤冒充共識。
    first = options[0]
    if first['方向']!='待核' and all(
            all(item[k]==v for k,v in first.items() if k!='節月') for item in options[1:]):
        common['方向']=first['方向']
    return dict(分案=options, 候選一致項=common, 限制='僅供比較，不回填節月或改判原案')


def build(chart, facts, years=()):
    refs=sources()
    ctx=rc.context(chart,facts)
    base=foundation(chart,ctx)
    office=career(ctx,base)
    ruling=synthesize(chart,base,office,ctx)
    ruling['精修分項']=precision_items(chart,base,office,ctx)
    timing=[time_layer(ctx,office,seg) for year in years for seg in year.get('segments',[])]
    citations=supporting(ctx,ruling)
    return dict(版本=3,取法='御定五星精義。宮序依張果星宗，太歲四動依望斗仙經，三辰通載只對讀。',
                本命=base,官祿=office,結構判讀=ruling,節月並查=compare_months(chart,ctx),
                分段引動=timing,條文對照=citations,
                出處=deepcopy(refs),限制=['局部結構，不據此推定職涯事件或預測年份。',
                              '恩、用只列救應候選。未見不等於無救，次恩不併入正恩。',
                              '原守與流曜不跨層生剋。無分段時不推引動，缺採樣不能當作未到。'])
