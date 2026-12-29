"""選配的分宮閱讀。共用宮位事實，題域各按有來源的前提查證。"""
from copy import deepcopy

if __package__:
    from . import palace_structure as ps
else:
    import palace_structure as ps


def present(ctx, star, branch):
    pos = ctx['positions'].get(star)
    return pos == branch if pos and branch else None


def material(ctx, domains):
    """舊表只作旁證，保留分句限制，不以命中數決定方向。"""
    output = dict(條件相符=[], 待核=[], 排除=[], 查法=[])
    for rule in ps.rc.catalog():
        if rule['scope']!='natal' or not domains.intersection(rule['event_domain']):
            continue
        row=ps.rc.evaluate(rule,ctx)
        rid=rule['rule_id']
        if row['pool']=='excluded':
            output['排除'].append(rid)
            continue
        key={'specific_matches':'條件相符','method_references':'查法','withheld':'待核'}[row['pool']]
        output[key].append(dict(條號=rid,出處=deepcopy(rule['source']),
            主條件=row['state'],反證=deepcopy(row['counters']),適用分句=row['適用分句'],
            受限分句=row['受限分句'],提醒=row['notice']+row['withheld_clauses'],
            引用限制=deepcopy(row['scope_notes']),複核=deepcopy(row['review_signals'])))
    return output


def structural_reading(house, blockers):
    """分開本宮和宮主落點。只標出哪裡有支持或干擾，不把見星當作救應已成。"""
    if not house:
        return dict(狀態='待核',缺項=['命宮未定'])
    main=house['宮主']
    sites=house['分查']
    gaps=list(blockers)
    if not main['落支']:
        gaps.append('宮主未定位')
    if any(not item or item['見難'] is None or item['見恩用'] is None for item in sites.values()):
        gaps.append('守照資料不足')
    pressure=[k for k,v in sites.items() if v and v['見難']]
    support=[k for k,v in sites.items() if v and v['見恩用']]
    if gaps:
        status='待核'
    elif pressure:
        status='見難兼見援助候選' if support else '所查位置見難'
    else:
        status='見援助候選' if support else '所查位置未見恩用與難'
    return dict(狀態=status,缺項=gaps,見難部位=pressure,見恩用部位=support,
                同支不重計=house['宮與主同支'],援星限制={r['星']:r['限制'] for r in house['援星候選']},
                依據=['體用','制化','恩星無力'])


def marriage(ctx, houses):
    spouse=houses['夫妻']
    branch=spouse['本宮']['支'] if spouse else None
    gender=ctx['gender'] if ctx['gender'] in ('男','女') else None
    bo=present(ctx,'月孛',branch)
    out=dict(七宮主=spouse['宮主']['星'] if spouse else None,原標分支=gender,
             孛在七宮=bo,孛分句=None,分書查項=[],依據=['七宮'],
             口徑='只按明示的古籍分支查句，不推定本人或伴侶的性別與關係。')
    if gender is None:
        out['待核']=['未明選古籍分支，保留七宮主和星位']
        return out
    male=gender=='男'
    if bo:
        out['孛分句']=(dict(依據='孛入妻',主題='原書另查雙方相抵',未核=['對方資料','相抵條件'])
                     if male else dict(依據='孛入夫',主題='原文談夫家財帛，不能推成關係結論'))
    if bo is None:
        out['待核']=['月孛或七宮未定位']
    if male:
        out['分書查項']=[
            dict(依據='金孛',金星=ctx['positions'].get('金星'),月孛=ctx['positions'].get('月孛'),
                 限制='保留原書分取，不套用於現代伴侶人數或身分'),
            dict(依據='太陰',太陰=ctx['positions'].get('太陰'),
                 午未或兄弟宮=ps.rc.any_known([present(ctx,'太陰',b) for b in
                    ('午','未',ps.t.shift(ctx['life'],-2) if ctx['life'] else None)]))]
    else:
        fire=ctx['positions'].get('火星')
        sun=ps.relation(ctx['positions'].get('太陽'),ctx['life'])
        out['分書查項']=[
            dict(依據='女命火',火星=fire,木火位置=ps.relation(ctx['positions'].get('木星'),fire),
                 未核=['長生起例','遇木受生，不能只憑同宮']),
            dict(依據='日守',太陽守命=present(ctx,'太陽',ctx['life']),未核=['夫星陷弱']),
            dict(依據='日拱',太陽對命=sun,未核=['拱照取法','身強'])]
        if sun=='同宮':
            out['異說']='《星學綱目正傳》與《增訂天官五星集腋》對太陽守命取向有別，另核各自限定。'
    return out


def finance_site(house):
    master=house['宮主']
    name=house['宮名']
    motion=master['行度']
    watch=ps.MOTION_REVIEW if name=='財帛' else {'逆','留','留逆','伏逆'}
    return dict(守本宮=house['宮與主同支'],歸垣=master['歸垣'],升殿=master['升殿'],
                行度另核=(motion in watch) if motion else None,
                依據=['財主','財主行度'] if name=='財帛' else ['田主'])


def wealth(ctx, houses):
    money,home=houses['財帛'],houses['田宅']
    out=dict(依據=['田財聯查','財主','財主行度','田主','高強','宮強異說'],
             宮強分讀={'御定五星精義':'七強之一','三辰通載':ps.ALTERNATIVE['財帛']},
             限制=['宮位強弱與主星得地分查。兩主互到只記落點，互垣取法仍須核對。',
                   '財主益田或反克、受制有救須另證，不以同宮、相見或行度代替。'])
    if not money:
        return dict(out,狀態='命宮未定',兩主互到=None)
    fm,hm=money['宮主'],home['宮主']
    fm_at_home=present(ctx,fm['星'],home['本宮']['支'])
    hm_at_money=present(ctx,hm['星'],money['本宮']['支'])
    role=next((k for k,names in hm['相對星表'].items() if fm['星'] in names),None)
    out.update(財主入田=fm_at_home,田主入財=hm_at_money,
               兩主互到=ps.both(fm_at_home,hm_at_money),
               兩主位置=ps.relation(fm['落支'],hm['落支']),財主相對田主角色=role,
               身命宮主臨財={k:present(ctx,ps.palace_lord(ctx[k]),money['本宮']['支'])
                       for k in ('life','body')},
               宮主分查={name:finance_site(h) for name,h in houses.items()})
    return out


def topic(chart,ctx,base,years,kind,names,domains,read):
    refs={k:v for k,v in ps.sources().items() if k not in ('援星','受制','行限')}
    refs.update(ps.read_sources(kind+'_sources'))
    houses={name:ps.house(ctx,name) for name in names}
    blockers=list(base['口徑待核'])
    if chart.get('boundary_warning'):
        blockers.append('交界待核')
    layers={}
    for name,h in houses.items():
        layers[name]=[ps.intersections(ctx,h and h['本宮'],seg,name,h and h['宮主'])[0]
                      for year in years for seg in year.get('segments',[])]
    return dict(版本=1,本命=deepcopy(base),宮位事實=houses,
                結構對照={n:structural_reading(h,blockers) for n,h in houses.items()},
                分書條件=read(ctx,houses),分段引動=layers,條文對照=material(ctx,domains),
                出處=deepcopy(refs),限制=blockers+['古籍原句僅作對照，不推斷婚姻存續、品行、生育或投資得失。',
                    '分書條件與同宮只列查證線索，不判剋戰或解救成立。分段流曜不改寫本命。'])


def build(chart,facts,years,selection):
    if __package__:
        from . import career_structure
    else:
        import career_structure
    result={}
    if selection in ('career','all'):
        result['事業結構']=career_structure.build(chart,facts,years)
    if selection=='career':
        return result
    ctx=ps.rc.context(chart,facts)
    base=ps.foundation(chart,ctx)
    if selection in ('marriage','all'):
        result['夫妻結構']=topic(chart,ctx,base,years,'marriage',['夫妻'],{'婚姻'},marriage)
    if selection in ('wealth','all'):
        result['財田結構']=topic(chart,ctx,base,years,'wealth',['財帛','田宅'],{'財運','田宅'},wealth)
    if not result:
        raise ValueError('未知題域')
    return result
