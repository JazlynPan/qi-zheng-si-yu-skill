"""R75 查證分流。標記調整的是推論強度，不計人事概率。"""
from graphlib import TopologicalSorter, CycleError
import re

BR = '子丑寅卯辰巳午未申酉戌亥'
LORDS = '土星 土星 木星 火星 金星 水星 太陽 太陰 水星 金星 火星 木星'.split()
HOUSES = '命宮 財帛 兄弟 田宅 男女 奴僕 夫妻 疾厄 遷移 官祿 福德 相貌'.split()
COLUMNS = ('核心共振', '制化降權／轉性', '未解衝突', '次要孤證')
# 每個節點只依賴前置證據，不把結論回寫成星曜屬性。
DEPENDENCIES = {'原標': (), '宮位': (), '引動': ('宮位','原標'),
                '三方對照': ('宮位','原標'), '裁決': ('引動','三方對照')}
SOURCES = {
    '宮位': ['9a654d65aceec026','22f8efd295a52642'],
    '四動': ['a641e32f8bbca10c','ce290717b31e5bf6'],
    '填吉': ['ebe0526ea37b2855','20d5095b38daf2ca','6e15b8901b219e1f'],
    '難忌': ['ce290717b31e5bf6','a78b7deeacad035e'],
    '遷移': ['4ad6102bf7ea53a1','148546159a759cf4'],
    '空宮': ['1f0b81dda515d7d2','ce290717b31e5bf6','8f1e93b9f90e5a94'],
    '恩星': ['6e15b8901b219e1f'],
    '天嗣': ['5750de999b86cd70','879ed4b498ff0246'],
    '產星': ['d30863ad0262ad5b'],
    '祿神': ['c1320bf40887d2a1'],
}


# 只核准指定用途。引擎標字不是已證明所有前提。
WHITELIST = {
    '天祿': ('ebe0526ea37b2855','填實支持，另核化曜法'),
    '天嗣': ('5750de999b86cd70','子息反證，查天狗守破'),
    '產星': ('d30863ad0262ad5b','只查凶煞同臨，不據以推數量'),
    '祿神': ('c1320bf40887d2a1','食祿，核生旺恩難'),
    '天狗': ('5750de999b86cd70','天嗣守破須分查'),
    '科甲': ('9fc9e04760c41f38','核甲乙年木與高強，不以同名定科名'),
    '天刑': ('9a95825c3883fcb2','查刑囚欺本，不直接判凶'),
    '值難': ('8fdca53ab65ce8f4','身宮難忌，另核救應'),
}
RISKS = {'難星','忌星','無救傷命度主'}
MARKS = str.maketrans('产禄难','產祿難')


def order(graph):
    if any(parent not in graph for parents in graph.values() for parent in parents):
        raise ValueError('未知證據依賴')
    try:
        return tuple(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        raise ValueError('證據循環') from exc


def brief(*rules):
    return {**{k: [] for k in COLUMNS}, 'source_card_id': list(dict.fromkeys(
        cid for rule in rules for cid in SOURCES[rule]))}


def polarity(events, migration=None, body=None):
    out = brief('四動','宮位')
    events = list(events)
    for e in [x for x in events if x['層']=='原'] + list(merge_transits(events)):
        star = e.get('星','未標星')
        move = e['動']
        label = (f"流[{e['支']}宮]" if e['層']=='流' else '')+move+star
        if e['會型'] != '內會':
            out[COLUMNS[3]].append(label+'外會勿論')
            continue
        start = len(out[COLUMNS[0]])
        tags = set(e.get('核定角色',[]))
        if e['層']=='原' and migration and (
                e['支']==migration or star==LORDS[BR.index(migration)]):
            tags.add('遷移')
        for tag in sorted(tags & WHITELIST.keys()):
            cid,why = WHITELIST[tag]
            out['source_card_id'].append(cid)
            if tag=='科甲' and '科甲條件已核' in tags and move=='填':
                out[COLUMNS[0]].append(label+'科甲限學業')
            elif tag=='天嗣' and move in ('填','吊'):
                key = 2 if '天狗' in tags else 0
                out[COLUMNS[key]].append(label+'天嗣限子息，查守破')
            elif tag=='祿神' and move in ('填','吊') and '恩星' in tags:
                out[COLUMNS[0]].append(label+'祿神得恩，限食祿')
            elif tag=='值難' and e['支']==body:
                tags.add('難星')
            elif tag!='天祿':
                out[COLUMNS[2]].append(label+tag+'，'+why)
        plus = tags & {'天祿','恩星','當令吉星'}
        minus = tags & RISKS
        if move=='填' and plus:
            out[COLUMNS[0]].append(label+'支持候選（'+'、'.join(sorted(plus))+'）')
            out['source_card_id'].extend(SOURCES['填吉'])
            if e.get('伏段') is True:
                out[COLUMNS[1]].append('DOWNGRADE '+label+'伏段')
        if move=='沖' and tags & {'遷移','遷移星','遷移宮主'}:
            out[COLUMNS[1]].append('TRANSFORM '+label+'中性偏動，查遠行或重組')
            out['source_card_id'].extend(SOURCES['遷移'])
        if minus:
            if len(out[COLUMNS[0]])>start:
                out[COLUMNS[1]].append('DOWNGRADE '+label+'同星支持與難忌相衝')
                out[COLUMNS[2]].extend(out[COLUMNS[0]][start:])
                del out[COLUMNS[0]][start:]
            out[COLUMNS[2]].append(label+'承壓候選（'+'、'.join(sorted(minus))+'）')
            out['source_card_id'].extend(SOURCES['難忌'])
        elif not (move=='填' and plus):
            out[COLUMNS[3]].append(label+'僅引動')
    out['source_card_id'] = list(dict.fromkeys(out['source_card_id']))
    return out


def empty_review(chart, positions, roles):
    life = chart.get('命宮')
    if not life:
        return []
    motions = chart.get('遲留逆伏') or ''
    out = []
    groups = dict(chart['落星'])
    if len(positions)==11:
        for branch in BR:
            groups.setdefault(branch+'宮',[])
    for palace, group in groups.items():
        if group:
            continue
        n = BR.index(palace[0])
        house = HOUSES[(BR.index(life[0])-n)%12]
        lord = LORDS[n]
        if not re.search(r'(?:^|[、，,；;\s])(?:'+lord+'|'+{'太陽':'日','太陰':'月'}.get(lord,lord[0])+
                         r')\s*(?:遲|[伏留]?逆)', motions):
            continue
        row = brief('宮位','空宮','恩星')
        row.update(宮=palace,宮職=house,宮主=lord)
        row['source_card_id'].extend(SOURCES['天嗣'] if house=='男女' else [])
        for offset, key in [(6,'對宮'),(4,'三合一'),(8,'三合二')]:
            b = BR[(n+offset)%12]+'宮'
            peers = [s for s,p in positions.items() if p==b]
            row[key] = peers if b in groups else None
            if row[key] is None:
                row[COLUMNS[2]].append(b+'未列')
            for s in peers:
                flags = roles.get(s,set())
                if flags & RISKS:
                    row[COLUMNS[2]].append(key+s+'難忌承壓')
                elif '恩星' in flags:
                    row[COLUMNS[0]].append(key+s+'恩星')
                elif offset==6:
                    row[COLUMNS[3]].append('對照'+s+'待辨生克')
        if house=='男女' and not any('天嗣' in v for v in roles.values()):
            row[COLUMNS[2]].append('天嗣原標未列，不能推無')
        for star, tags in roles.items():
            near = positions[star][0] in {BR[(n+x)%12] for x in (4,6,8)} or star==lord
            for tag in sorted(tags & WHITELIST.keys()):
                if tag in ('天嗣','天狗','產星') and house!='男女':
                    continue
                if tag not in ('天嗣','天狗','產星') and not near:
                    continue
                cid,why = WHITELIST[tag]
                row['source_card_id'].append(cid)
                if tags & RISKS:
                    row[COLUMNS[2]].append(star+tag+'兼難忌，保留承壓')
                elif tag=='科甲' and house=='官祿' and '科甲條件已核' in tags:
                    row[COLUMNS[0]].append(star+'科甲限學業')
                elif tag=='天祿' or (tag=='祿神' and house in ('財帛','官祿') and '恩星' in tags):
                    row[COLUMNS[0]].append(star+tag+'支持候選')
                elif tag=='天嗣' and '天狗' not in tags:
                    row[COLUMNS[0]].append(star+'天嗣待核守破與歲限')
                else:
                    row[COLUMNS[2]].append(star+tag+'，'+why)
        row['source_card_id'] = list(dict.fromkeys(row['source_card_id']))
        out.append(row)
    return out


def mark_returns(rows):
    """先標出離宮後的歸返，避免中間樣本被火星或四動篩選移除。"""
    last={}
    for row in sorted(rows,key=lambda r:r.get('採樣') or ''):
        if not row.get('採樣') or row['採樣'].startswith('未標'):
            continue
        key=(row.get('年份'),row['星'])
        state=(row['支'],row.get('段首'))
        if key not in last or last[key][0]!=state:
            last[key]=(state,row['採樣'])
        row['段首']=last[key][1]


def merge_transits(events):
    """單年流曜依星、支、動合併，原守星與原始引動表均不改寫。"""
    flows=[dict(e) for e in events if e['層']=='流']
    mark_returns(flows)
    groups = {}
    for event in flows:
        key=(event.get('年份'),event['星'],event['支'],event.get('動'))
        groups.setdefault(key,[]).append(event)
    for rows in groups.values():
        runs={}
        for row in rows:
            if row.get('段首'):
                runs.setdefault(row['段首'],[]).append(row['採樣'])
        spans=[[min(days),max(days)] for _,days in sorted(runs.items())]
        yield dict(星=rows[0]['星'],支=rows[0]['支'],動=rows[0].get('動'),
                   層='流',會型=rows[0]['會型'],採樣次數=len(rows),
                   採樣範圍=spans[0] if len(spans)==1 else [],採樣區段=spans,
                   依據='、'.join(sorted({e.get('年度依據','慢星或四餘') for e in rows})))


def annual_review(chart, current, events, report):
    """先記錄流曜，再分列空限交界的原守與流年證據。"""
    transits = [dict(e,同宮原守=chart['落星'].get(e['支']+'宮'))
                for e in merge_transits(events) if e['會型']=='內會']
    if transits:
        report['流曜複核'] = transits
    b = current['限宮']
    pos = current['限度']
    if chart['落星'].get(b+'宮') != []:
        return
    if not (current.get('跨宮') or isinstance(pos,(float,int)) and 0<=pos<=5):
        return
    opposite = BR[(BR.index(b)+6)%12]
    lord = LORDS[BR.index(b)]
    natal = [e for e in events if e['層']=='原']
    active = natal + transits
    filled = [e for e in active if e['支']==opposite and e['動']=='填'
              and (e['星'] in ('羅睺','計都','月孛','紫氣')
                   or (e['層']=='流' and e['星'] in ('木星','土星')))]
    rulers = [e for e in active if e['星']==lord and e['動'] in ('填','沖','吊','迎')]
    if not filled or not rulers:
        return
    names = list(dict.fromkeys(e['星'] for e in filled))
    alert = dict(事件='空限交界，對宮填實且限主受動',對宮=opposite,填實=names,
                 填實來源=[e['層']+e['星'] for e in filled],
                 吉餘=[n for n in names if n=='紫氣'],
                 凶餘=[n for n in names if n in ('羅睺','計都','月孛')],
                 限主=lord,限主引動=[e['層']+e['動']+e['星']+e['支'] for e in rulers],
                 限主同宮=[e['星'] for e in natal if e['星']!=lord and
                           any(r['支']==e['支'] for r in rulers)],
                 source_card_id=brief('四動','空宮','宮位')['source_card_id'])
    current['優先警示'] = alert
    if alert['凶餘']:
        report[COLUMNS[2]].insert(0,'優先複核空限交界凶餘與限主救應，不以沖定凶')
    if alert['吉餘']:
        report[COLUMNS[1]].append('紫氣填對宮，查吉餘救應，不自動抵銷凶餘')


def career_reminder(chart, small, moves):
    if not chart.get('命宮'):
        return
    migration = BR[(BR.index(chart['命宮'][0])-8)%12]
    if small.get('小限')!=migration:
        return
    career = BR[(BR.index(migration)-1)%12]
    lord = LORDS[BR.index(career)]
    if moves.get(career)=='填' or any(
            names and place[0] in moves and (place[0]==career or lord in names)
            for place,names in chart['落星'].items()):
        return dict(提示='官祿受動且小限到遷移，查職務與環境轉換，勿預設機構內調職',
                    小限起例=small['起例'],source_card_id=SOURCES['遷移']+SOURCES['四動'])


def attach(chart, facts, short):
    """原盤角色與流曜分離。只在選定化曜法時加入天祿。"""
    positions = dict(facts['星宮查詢'])
    timeline = facts['timeline']
    roles = {}
    marks_review = []
    lu = timeline.get('化曜',{}).get('天祿')
    for entry in chart.get('timeline',{}).get('natal_stars',[]):
        star = entry['星']
        if positions.get(star)!=entry['支']+'宮':
            raise ValueError('角色星位與本命不符')
        tags = entry.get('核定角色',[])
        if not isinstance(tags,list) or not all(isinstance(t,str) for t in tags):
            raise ValueError('核定角色須為字串陣列')
        roles.setdefault(star,set()).update(set(tags)-{'科甲條件已核'})
        marks = entry.get('化曜原標',[])
        if not isinstance(marks,list) or not all(isinstance(x,str) for x in marks):
            raise ValueError('化曜原標須為字串陣列')
        for raw in marks:
            tag = raw.translate(MARKS)
            cid,reason = WHITELIST.get(tag,(None,'僅對照'))
            if tag=='天祿' and not lu:
                reason = '未定化曜口徑，僅對照'
            elif tag in WHITELIST:
                roles[star].add(tag)
            marks_review.append(dict(星=star,原標=raw,用途=reason,source_card_id=cid))
        if star=='木星' and chart.get('年干') in ('甲','乙') and '高強' in tags:
            roles[star].add('科甲條件已核')
    facts['化曜分流'] = marks_review
    if lu:
        for star,tags in roles.items():
            if '天祿' in tags and short[star]!=lu:
                tags.remove('天祿')
                for mark in marks_review:
                    if mark['星']==star and mark['原標'].translate(MARKS)=='天祿':
                        mark['用途']='與指定起例不合，僅對照'
    for star in positions:
        if lu and short[star]==lu:
            roles.setdefault(star,set()).add('天祿')
    migration = BR[(BR.index(chart['命宮'][0])-8)%12] if chart.get('命宮') else None
    for node in order(DEPENDENCIES):
        if node=='引動':
            for scenario in timeline.get('算表',[]):
                trigger = scenario.get('現行',{}).get('太歲')
                if trigger:
                    events = [dict(e,核定角色=sorted(roles.get(e['星'],())))
                              if e['層']=='原' else e for e in trigger['引動']]
                    trigger['證據簡報'] = polarity(events,migration,(chart.get('身宮') or '')[:1])
                    reminder = career_reminder(chart,timeline.get('小月限',{}),trigger['四動'])
                    if reminder:
                        trigger['證據簡報']['轉譯提醒'] = reminder
                    annual_review(chart,scenario['現行'],events,trigger['證據簡報'])
        elif node=='三方對照':
            facts['空宮救應'] = empty_review(chart,positions,roles)
        elif node=='裁決':
            for row in facts['空宮救應']:
                if row[COLUMNS[0]]:
                    row[COLUMNS[1]].append('SUPPRESS 空宮加遲逆不足以斷少或阻')
                    row[COLUMNS[1]].append('DOWNGRADE 有反證，降低單向阻滯推論')
