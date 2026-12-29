"""以明示口徑做相對時間運算。年標只供定位，非曆法換算。"""
import json
import math
from pathlib import Path

BR = '子丑寅卯辰巳午未申酉戌亥'
ST = '甲乙丙丁戊己庚辛壬癸'
U = 'unspecified'
KEYS = ('xiu_system coord_system ming_gong_method shen_gong_method life_master_rule '
        'huayao_mode tongxian_base tongxian_rounding limit_year_boundary day_night_method '
        'node_convention dingxing_tolerance_deg combust_mode degree_model month_limit_start '
        'xiaoxian_start xiaoxian_handover tri_aspect_weight tongxian_method limit_system use_flying_limit').split()
SPANS = {'uniform_30':30, 'ancient_30_4375':30.4375}


def settings(config):
    if not isinstance(config, dict):
        raise ValueError('config 須為物件')
    return {**config, **{k:U if config.get(k) in (None,'') else config[k] for k in KEYS}}


def table(name):
    return json.loads((Path(__file__).resolve().parents[1]/'data'/(name+'.json')).read_text('utf8'))


def idx(branch, seq=BR):
    if not isinstance(branch,str) or len(branch)!=1 or branch not in seq:
        raise ValueError('未知干支 '+str(branch))
    return seq.index(branch)


def shift(b,n):
    return BR[(idx(b)+n)%12]


def huayao_lookup(year_stem, mode=None, *, config):
    mode = mode or settings(config)['huayao_mode']
    if mode == U:
        return {'mode':U}
    roles = '祿暗福耗蔭貴刑印囚權' if mode=='xingzong_A' else '祿暗福耗蔭權刑貴囚印'
    if mode not in ('xingzong_A','yuding_shishen'):
        raise ValueError('化曜口徑不明')
    i = idx(year_stem,ST)
    rows = table('huayao')['rows']
    return {'天'+role:rows[n]['values'][i].translate(str.maketrans('计罗','計羅'))
            for n,role in enumerate(roles)}


def kuixing_lookup(year_stem, *, config):
    return '月日羅計火金水孛炁木'[idx(year_stem,ST)]


def palace_geometry(ming_branch, shen_branch, placements, config):
    for b in placements.values():
        idx(b)
    luo = placements.get('羅睺',placements.get('羅'))
    ji = placements.get('計都',placements.get('計'))
    if luo and ji and shift(luo,6)!=ji:
        raise ValueError('羅計非對宮')
    return {k:{'本宮':b,'對宮':shift(b,6),'三合':[shift(b,i) for i in (4,8)],
               '夾宮':[shift(b,i) for i in (-1,1)]}
            for k,b in [('命',ming_branch),('身',shen_branch)] if b}


def _small_limit(life_branch,birth_branch,tai_sui_branch,c):
    base = shift(life_branch,idx(birth_branch)-idx(tai_sui_branch))
    starts = {'ming':base,'after_zhongqi':shift(base,1)}
    if c['xiaoxian_start'] == 'mingxue_zhongqi':
        if type(c.get('after_zhongqi')) is not bool:
            raise ValueError('須確認是否已過中氣')
        base = shift(base,int(c['after_zhongqi']))
    elif c['xiaoxian_start'] not in ('ming',U):
        raise ValueError('小限起點不明')
    return base,starts


def small_limit_and_month_limit(life_branch,birth_branch,tai_sui_branch,birth_month,config):
    c = settings(config)
    base,starts = _small_limit(life_branch,birth_branch,tai_sui_branch,c)
    if type(birth_month)!=int or not 1<=birth_month<=12:
        raise ValueError('生月須為 1–12')
    modes = {'birth_month':birth_month,'zhengyue':1}
    mode = c['month_limit_start']
    if mode not in (*modes,U):
        raise ValueError('月限起點不明')
    def months(start):
        return {(start-1+i)%12+1:shift(base,-i) for i in range(12)}
    return {'小限':base,'月限':months(modes[mode]) if mode!=U else U,
            '月限分列':{k:months(v) for k,v in modes.items()},
            '起例':c['xiaoxian_start'],'起例未定時按命宮試算':starts if c['xiaoxian_start']==U else {},
            '交限':c['xiaoxian_handover'],'優先序':['原守星','行年星','宮主']}


def tongxian_calc(life_deg_in_palace,config):
    c = settings(config)
    d,b,r = life_deg_in_palace,c['tongxian_base'],c['tongxian_rounding']
    model = c['degree_model']
    if model not in (*SPANS,U):
        raise ValueError('未知度制')
    # 未選制時，僅接受兩制共同範圍，不將古度當成平分度。
    span = min(SPANS.values()) if model==U else SPANS[model]
    if type(d) not in (float,int) or not 0<=d<=span or b not in (9,10,11,U):
        raise ValueError(f'宮內度須介於 0 至 {span}，古度請明定度制，基數僅 9、10、11')
    if b==U:
        return {'基數':U,'試算':[tongxian_calc(d,{**c,'tongxian_base':n}) for n in (10,9,11)]}
    if r not in ('floor','round','exact',U):
        raise ValueError('童限取整口徑不明')
    raw = 12*b+4*d
    m = {'floor':math.floor(raw),'round':math.floor(raw+.5)}.get(r,raw)
    return {'基數':b,'取整':r,'月數':m,'年':int(m//12),'餘月':m%12,'速率':round(12*d/m,4),
            '飛宮':list('命財疾妻福官遷疾妻奴男田兄財命'),
            '實行':list(('命財疾妻福官遷疾妻奴男田兄財命'+'命'*7)[:math.ceil(m/12)])}


def degree_age(entry,duration,degree,config):
    span = SPANS[settings(config)['degree_model']]
    if not 0<=degree<=span:
        raise ValueError('超出宮幅')
    age = entry+degree*duration/span
    y,rem = divmod(round(age*360),360)
    return {'實齡':age,'年月日':[y,rem//30,rem%30]}


def dongwei_limit_table(life_branch,life_deg_in_palace,birth_year,config):
    c = settings(config)
    if c['degree_model'] not in (*SPANS,U):
        raise ValueError('未知度制')
    child = tongxian_calc(life_deg_in_palace,c)
    if c['limit_system'] not in (U,'dongwei_100_5') or c['tongxian_method'] not in (U,'feigong','degree_split'):
        raise ValueError('限法不符')
    durations = [15,*table('limits')['items'][0]['values']]
    if sum(durations)!=100.5:
        raise ValueError('百六限表不符')
    out = {'名義年數':sum(durations),'生亡分界':67,'童限':child,'算表':[],
           '名義宮表':dict(zip('命相福官遷疾妻奴男田兄財',durations)),
           '交界說明':'實齡區間含起不含迄。年標為出生年加實齡，非公曆交限日期。'}
    for model,span in SPANS.items():
        if c['degree_model'] not in (U,model):
            continue
        choices = child.get('試算',[child])
        for t in choices:
            rows = []
            start = 0
            for i,(name,length) in enumerate(zip('命相福官遷疾妻奴男田兄財',durations)):
                if i==0:
                    length = t['月數']/12
                end = start+length
                row = {'宮':name,'支':shift(life_branch,i),'入齡':start,'出齡':end,
                       '年標':[birth_year+start,birth_year+end],
                       '飛限':['本本對對三三'[j%6] for j in range(math.ceil(length))],
                       '末年長':length-math.ceil(length)+1}
                row['宮幅'] = life_deg_in_palace if i==0 else span
                row['度每年'] = row['宮幅']/length
                if c['use_flying_limit'] is False:
                    row.pop('飛限')
                rows.append(row)
                start = end
            trial = any(c[k]==U for k in ('tongxian_base','degree_model','tongxian_rounding','limit_year_boundary'))
            out['算表'].append({'基數':t['基數'],'度制':model,'試算':trial,'限法':c['tongxian_method'],'宮表':rows,'總年':start})
    if c['tongxian_base']==U or c['degree_model']==U:
        out['敏感度']='以 B10 為比較中心，B9／11 令交宮提前／延後一年。未指定度制並列兩制，非定論。'
    return out


def year_moves(branch):
    return {shift(branch,n):label for n,label in [(0,'填'),(6,'沖'),(4,'吊'),(8,'吊'),(1,'迎')]}


def tai_sui_trigger_analyzer(tai_sui_branch,limit_branch,natal_stars,transit_stars,config):
    moves = year_moves(tai_sui_branch)
    tri = settings(config)['tri_aspect_weight']
    if tri not in (.3,.4,U):
        raise ValueError('三合力分僅接受 0.3、0.4')
    limit_year = config.get('limit_year')
    if limit_year is not None and (type(limit_year)!=int or limit_year<1):
        raise ValueError('限年須為正整數')
    natal_branches = {idx(s['支']) for s in natal_stars}
    result = []
    blades = [set(),set()]
    if __package__:
        from .evidence_routes import mark_returns
    else:
        from evidence_routes import mark_returns
    transit_stars=[dict(row) for row in transit_stars]
    mark_returns(transit_stars)
    for layer,stars in enumerate((natal_stars,transit_stars)):
        for s in stars:
            b = s['支']
            delta = (idx(b)-idx(limit_branch))%12
            if b not in moves:
                continue
            inner = layer==0 or any((idx(b)-n)%12 in (0,4,6,8) for n in natal_branches)
            if inner and s.get('刃') is True:
                blades[layer].add(b)
            force,years = {0:([1.0],[1,2]),6:([.7],[3,4])}.get(delta,([],[]))
            if delta in (4,8):
                force,years = ([.4,.3] if tri==U else [tri]),[5,6]
            if not inner:
                force,years = [],[]
            result.append({**s,'會型':'內會' if inner else '外會(勿論)',
                           '關會身命二限主':s.get('關會身命二限主',U) if inner else False,
                           '層':'原流'[layer],
                           '應期內':U if not limit_year or not years else (limit_year-1)%6+1 in years,
                           '動':moves[b],'應期':years,'力分':force,
                           '伏段力分':[[round(w*.3,3),round(w*.4,3)] for w in force]
                           if s.get('伏段') is True else []})
    return {'四動':moves,'引動':result,'雙刃同支':sorted(blades[0]&blades[1]),
            '雙刃':bool(blades[0] and blades[1]),'殺戰':config.get('殺戰',U),
            '提醒':'須核身命二限主與殺戰，不據此斷必倒限。'}


def body_palace(moon_branch,degree,lunar_day,hour,config):
    model = settings(config)['degree_model']
    if model not in (*SPANS,U):
        raise ValueError('未知度制')
    span = min(SPANS.values()) if model==U else SPANS[model]
    if not 1<=lunar_day<=30 or not 0<=degree<=span:
        raise ValueError('月日或度數無效')
    ref = 9 if lunar_day<=15 else 3
    adj = degree+(idx(hour)-ref+6)%12-6
    return {'果老':shift(moon_branch,0),'琴堂':shift(moon_branch,idx(hour)-9),
            '晨昏度':adj,'跨界待核':not 0<=adj<span,'取法':settings(config)['shen_gong_method']}


def transit_snapshot(inputs, degree_model=U):
    if 'transit_planets' not in inputs:
        return inputs.get('transit_stars',[])
    if 'transit_stars' in inputs:
        raise ValueError('流曜不可同時提供兩份')
    planets = inputs['transit_planets']
    if not isinstance(planets,list):
        raise ValueError('transit_planets 須為單年陣列')
    span = SPANS.get(degree_model,30)
    names = '太陽 太陰 金星 木星 水星 火星 土星 羅睺 計都 紫氣 月孛'.split()
    groups = {}
    for row in planets:
        sample = row.get('採樣') if isinstance(row,dict) else None
        if sample is not None and (not isinstance(sample,str) or not sample.strip()):
            raise ValueError('流曜採樣標記無效')
        seen = groups.setdefault(sample,{})
        if not isinstance(row,dict) or row.get('星') not in names or row['星'] in seen:
            raise ValueError('流曜須用完整星名且不得重複')
        seen[row['星']] = idx(row.get('支'))
        degree = row.get('宮內度')
        if degree is not None and (type(degree) not in (int,float) or not 0<=degree<span):
            raise ValueError(f'流曜宮內度應在 [0, {span})')
        if inputs.get('target_year') is not None or '年份' in row:
            if type(row.get('年份')) is not int or row['年份']!=inputs.get('target_year'):
                raise ValueError('流曜年份須對應目標年')
    if None in groups and len(groups)>1:
        raise ValueError('流曜採樣標記不齊')
    for seen in groups.values():
        if '羅睺' in seen and '計都' in seen and abs(seen['羅睺']-seen['計都'])!=6:
            raise ValueError('流曜羅計不同層或不對宮')
    return planets


def chart_timeline(chart):
    c = settings(chart.get('config',{}))
    inputs = chart.get('timeline',{})
    if not isinstance(inputs,dict):
        raise ValueError('timeline 須為物件')
    life = (chart.get('命宮') or '')[:1]
    born = inputs.get('birth_year')
    degree = inputs.get('life_deg_in_palace')
    tai = inputs.get('tai_sui_branch')
    planets = transit_snapshot(inputs,c['degree_model'])
    result = {'config':c}
    if 'transit_planets' in inputs:
        result['流曜快照'] = planets
        if not tai:
            result['流曜提醒'] = '缺太歲支，未推引動'
    if chart.get('年干'):
        result['化曜'] = huayao_lookup(chart['年干'],config=c)
    if tai and life and chart.get('年支') and inputs.get('birth_month'):
        result['小月限'] = small_limit_and_month_limit(life,chart['年支'],tai,inputs['birth_month'],c)
    if inputs.get('moon_branch') and all(inputs.get(k) is not None for k in ('moon_degree','lunar_day','hour')):
        result['身宮分列'] = body_palace(inputs['moon_branch'],inputs['moon_degree'],
                                      inputs['lunar_day'],inputs['hour'],c)
    if not life or born is None or degree is None:
        result['缺項'] = [k for k,v in [('命宮',life),('birth_year',born),('life_deg_in_palace',degree)]
                        if v in (None,'')]
        return result
    if c['limit_system'] not in (U,'dongwei_100_5') or c['degree_model']=='real_lodge_span':
        result['限制'] = '非洞微或實宿幅口徑，未代算'
        return result
    if type(born)!=int:
        raise ValueError('birth_year 須為整年')
    result.update(dongwei_limit_table(life,degree,born,c))
    age = inputs.get('elapsed_years')
    if age is None and inputs.get('target_year') is not None:
        age = inputs['target_year']-born
        result['年標提醒'] = '僅按年份差估列，未校生日與交節'
    natal = [{'星':s,'支':p[0]} for p,stars in chart['落星'].items() for s in stars]
    if 'natal_stars' in inputs:
        for record in inputs['natal_stars']:
            if not any(record.get('星')==a['星'] and record.get('支')==a['支'] for a in natal):
                raise ValueError('本命附註與本命星位不符')
            for a in natal:
                if record['星']==a['星']:
                    a.update(record)
    for scenario in result['算表']:
        scenario['試算'] |= c['limit_system']==U or c['tongxian_method']==U
        if age is None:
            scenario['限制'] = '缺目標實齡或年份'
            continue
        if not isinstance(age,(float,int)) or not math.isfinite(age) or age<0:
            raise ValueError('實齡無效')
        for row in scenario['宮表']:
            if not row['入齡']<=age<row['出齡']:
                continue
            ratio = (age-row['入齡'])/(row['出齡']-row['入齡'])
            pos = ratio*row['宮幅']
            if row['宮']=='命' and c['tongxian_method']=='feigong':
                step = min(14,int(age))
                offsets = [0,1,7,6,10,9,8,7,6,5,4,3,2,1,0]
                offset = offsets[step]
                b = shift(life,-offset)
                pos = None
            else:
                b = row['支']
            current = {'限宮':b,'宮名':row['宮'] if pos is not None else '命財疾妻福官遷疾妻奴男田兄財命'[step],
                       '限度':round(pos,6) if pos is not None else U,'查詢':[b+'宮行限']}
            current['座標'] = '本段已行度，入宮歸零，非宿度'
            current['剩餘度'] = round(row['宮幅']-pos,6) if pos is not None else U
            if row['宮']=='命' and degree==0:
                current['限度'] = current['剩餘度'] = U
                current['座標'] = '零度邊界，命段無可量宮幅，不計已行或剩餘度'
            if tai:
                trigger = tai_sui_trigger_analyzer(tai,b,natal,
                                                   planets,{**c,'limit_year':int(age-row['入齡'])+1})
                current['太歲'] = trigger
                # 年度掃描以相隔一年的前點判斷是否換宮。飛宮無限度時另比實際支。
                if pos is not None:
                    current['跨宮'] = row['入齡']>0 and age-row['入齡']<1
                else:
                    current['跨宮'] = 1<=age<15 and offsets[step]!=offsets[step-1]
                current['查詢'].extend(s['星']+'行限' for s in trigger['引動'] if s.get('星'))
            scenario['現行'] = current
            break
        else:
            scenario['限制'] = '超出算表'
    return result


def boundary_details(chart, year, local_ephemeris=False, *, contact_detail=False):
    if __package__:
        from .year_boundaries import split_year
    else:
        from year_boundaries import split_year
    return split_year(chart, year, local_ephemeris, contact_detail=contact_detail)


def scan_years(chart, start_year, end_year, *, local_ephemeris=False, coverage=None, boundary_detail=False, contact_detail=False):
    """按公曆年差列事實，年界未校。不同度制與童限基數分列，無排名。"""
    if __package__:
        from . import evidence_routes as routes
    else:
        import evidence_routes as routes
    if type(start_year)!=int or type(end_year)!=int or not 1<=start_year<=end_year<=9999:
        raise ValueError('須提供遞增的整年區間')
    original = chart
    if local_ephemeris:
        if __package__:
            from .local_ephemeris import integrate
        else:
            from local_ephemeris import integrate
        chart, samples = integrate(chart,start_year,end_year)
        if coverage is not None:
            coverage.extend(samples)
    base = dict(chart.get('timeline',{}))
    base.pop('elapsed_years',None)
    target = base.pop('target_year',None)
    snapshots = {}
    for field in ('transit_planets','transit_stars'):
        rows = base.pop(field,[])
        if not isinstance(rows,list):
            raise ValueError('多年流曜須為陣列')
        for row in rows:
            if not isinstance(row,dict) or not row.get('星') or row.get('支') not in tuple(BR):
                raise ValueError('多年流曜缺星名或地支無效')
            year = row.get('年份',target)
            if type(year)!=int or target is not None and year!=target:
                raise ValueError('掃描須明示流曜所屬年且與目標年一致')
            snapshots.setdefault(year,{}).setdefault(field,[]).append(row)
    result = []
    for year in range(start_year,end_year+1):
        if type(base.get('birth_year'))==int and year<base['birth_year']:
            result.append(dict(年份=year,限制='出生前，不試算',情境=[]))
            continue
        tai = BR[(year-4)%12]
        inputs = dict(base,target_year=year,tai_sui_branch=tai,**snapshots.get(year,{}))
        timeline = chart_timeline(dict(chart,timeline=inputs))
        small = U
        if chart.get('命宮') and chart.get('年支'):
            small,_ = _small_limit(chart['命宮'][0],chart['年支'],tai,timeline['config'])
        moves = year_moves(tai)
        samples = inputs.get('transit_planets',inputs.get('transit_stars',[]))
        flows = [dict(e,層='流',動=moves.get(e['支']),會型=U) for e in samples]
        item = dict(年份=year,太歲=tai,小限=small,小限起例=timeline['config']['xiaoxian_start'],
                    太歲四動=moves,已接入流曜=list(routes.merge_transits(flows)),
                    情境=[],年標='公曆年差，未校生日與交節',
                    流曜已接入=year in snapshots)
        reminder = routes.career_reminder(chart,dict(小限=small,起例=item['小限起例']),moves)
        if reminder:
            item['轉譯提醒'] = reminder
        if not timeline.get('算表'):
            item['限制'] = timeline.get('缺項',timeline.get('限制'))
        for scenario in timeline.get('算表',[]):
            row = dict(基數=scenario['基數'],度制=scenario['度制'],試算=scenario['試算'])
            item['情境'].append(row)
            if '現行' not in scenario:
                row['限制'] = scenario.get('限制')
                continue
            current = scenario['現行']
            trigger = current['太歲']
            lord = routes.LORDS[idx(current['限宮'])]
            events = trigger['引動']
            routes.annual_review(chart,current,events,routes.brief())
            natal = [dict(星=e['星'],支=e['支'],動=e['動'],層='原') for e in events if e['層']=='原']
            moving = list(routes.merge_transits(events))
            row.update(大限=current['限宮'],距入界度=current['限度'],距出界度=current['剩餘度'],
                       跨宮=current['跨宮'],限主=lord,太歲四動=trigger['四動'],原守引動=natal,
                       限主四動=[e for e in natal+moving if e['星']==lord],
                       流曜=moving)
            if '優先警示' in current:
                row['交界事實'] = current['優先警示']
        if boundary_detail:
            item.update(boundary_details(original, year, local_ephemeris, contact_detail=contact_detail))
        result.append(item)
    return result
