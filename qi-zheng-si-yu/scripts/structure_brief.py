"""把已核的結構資料呈現成 Markdown。無星曆、查表或裁決邏輯。"""
from datetime import datetime, timedelta
import re

TOPICS=('事業結構','夫妻結構','財田結構')


def at(branch):
    return branch+'宮' if branch else '落宮待核'


def locations(report):
    """只列本次選定的題域，未定位不記空宮。"""
    for key in TOPICS:
        if key not in report:
            continue
        item=report[key]
        if key=='事業結構':
            house=item['官祿']
            yield '官祿',house and house['官祿宮'],house and house['官祿主'],item['結構判讀']['方向']
        else:
            for name,house in item['宮位事實'].items():
                yield name,house and house['本宮'],house and house['宮主'],item['結構對照'][name]['狀態']


def palace_table(report,refs):
    rows=['| 宮位 | 原守星 | 宮主與落點 | 結構判讀 |','|---|---|---|---|']
    sharing={}
    for name,place,master,status in locations(report):
        if not place:
            rows.append(f'| {name} | 命宮未定 | 待核 | {status} |')
            continue
        here='、'.join(place['原守']) or ('空宮' if place['空宮'] is True else '缺星，空宮待核')
        motion=master['行度']
        label=master['星']+'，'+at(master['落支'])
        if motion:
            label+='（'+motion+'）'
        elif master['星'] not in ('太陽','太陰'):
            label+='（行度待核）'
        if master['落支']:
            sharing.setdefault(master['星'],[]).append(name)
        rows.append(f"| {name}在{place['支']} | {here} | {label} | {status} |")
    notes=['宮主是按宮位查出的主星，原守星是盤面實際落在該宮的星。'+refs('宮主')]
    for star,names in sharing.items():
        if len(names)>1:
            notes.append('、'.join(names)+'共用'+star+'，只算一處星位，各宮的守照仍須分查。')
    return ['\n'.join(rows),*notes]


def career(item,refs):
    result=item['結構判讀']
    out=['## 事業']
    overview={
        '見制，仍須核制化':'目前先看牽制。盤上也有支持或例外，但證據還不足以判定能否化解。',
        '受制線索較明確':'目前牽制的線索較明確，還要分辨它來自本宮或宮主所在的位置。',
        '扶助線索較明確':'宮主有得地條件，也能找到經核對的援星，整體較偏向支持。',
        '尚無單一方向':'目前的條件不足以分出支持或牽制何者較明確。'}
    if result['方向'] in overview:
        out.append(overview[result['方向']])
    if result['缺口']:
        reason='關鍵落點或取法還需確認' if result['骨架缺口'] else '目前只做宮位與宮主的初步對照'
        out.append(reason+'。'+'。'.join(result['缺口'])+'。')
    conflicts=[key for key,row in result['精修分項'].items() if row['狀態']=='衝突']
    if conflicts:
        out.append('原始標示或補算結果有衝突，請先核對'+'、'.join(conflicts)+'。')
    if not item['官祿']:
        return out
    main=item['官祿']['官祿主']
    if main['落支']:
        season=item['本命']['四時']
        notes=[k for k in ('歸垣','升殿') if main[k] is True]
        if notes:
            out.append(main['星']+'符合'+'、'.join(notes)+'的條件。'+refs(*notes))
        light=main['勢']
        if light:
            day=item['本命']['晝夜']
            out.append(f"按{day}生查，{main['星']}屬{light}。有光與否只說明晝夜條件，不能單獨判強弱。"+refs('晝夜'))
        if season:
            caution='季月須另核令星。' if main['時令對照']=='季月另核' else ''
            out.append(f"已核節月為{item['本命']['節月']}，屬{season}季。"+caution+refs('時令'))
    site=item['官祿']['官祿宮']
    difficult=[r['位置']+'的'+r['星'] for r in site['守照'] if r['相對角色']=='難']
    if difficult:
        out.append('以'+main['星']+'為主，'+'、'.join(difficult)+'列作牽制線索。'+refs('恩難'))
    if result['已核正恩']:
        out.append('通過逐星核對的正恩有'+'、'.join(result['已核正恩'])+'，仍要核對實際制化條件。'+refs('恩星無力'))
    if result['受制'] and not difficult:
        out.append('牽制線索包括'+'、'.join(result['受制'])+'。'+refs('制化'))
    if result['另核']:
        out.append('**尚待查證**\n\n'+'\n'.join('- '+note+'。' for note in result['另核']))
    evidence=item['條文對照']
    if evidence['同題異向'] or evidence['相反線索']:
        hints=[]
        for row in evidence['官祿直引']:
            limit='（'+row['時段限制']+'）' if row['時段限制'] else ''
            hints.append('《'+row['來源']['book']+'》'+row['條號']+' 談'+row['原句側重']+limit+refs(row['來源']))
        out.append('另有不同側重的分句，'+'、'.join(hints)+'。這些局部條件無法單獨決定職涯結果。')
    return out


def other(item,refs):
    conditions=item['分書條件']
    if '夫妻' in item['結構對照']:
        out=['## 夫妻宮']
        role=conditions['原標分支']
        if role is None:
            out.append('未明選古籍分支。只查第七宮及其宮主，保留男女分句。'+refs('七宮'))
        else:
            out.append(f'按明選的古籍{role}命分支查第七宮。'+refs('七宮'))
            if conditions.get('異說'):
                out.append(conditions['異說']+refs('日守','日拱'))
            line=conditions['孛分句']
            if line:
                out.append('月孛在第七宮，'+line['主題']+'。'+refs(line['依據']))
        if role and conditions.get('待核'):
            out.append('、'.join(conditions['待核'])+'。')
    else:
        out=['## 財帛與田宅']
        mutual=conditions['兩主互到']
        note={True:'兩宮主各落入對方的宮位，仍須核對互垣條件。',
              False:'兩宮主未形成互換落宮。',None:'兩宮主是否互到仍待核。'}[mutual]
        if mutual is False:
            links=[label for key,label in [('財主入田','財帛主未入田宅'),('田主入財','田宅主未入財帛')]
                   if conditions.get(key) is False]
            note='、'.join(links)+'，因此'+note
        out.append(note+
                   '財帛須與田宅合看，兩主的位置不足以推定財富多寡。'+refs('田財聯查'))
        out.append('《御定五星精義》把財帛列入七強。'+conditions['宮強分讀']['三辰通載']+'。'+refs('高強','宮強異說'))
    for name,status in item['結構對照'].items():
        if status['缺項']:
            out.append(name+'的判讀還要核對'+'、'.join(status['缺項'])+'。')
        pending=[star+'（'+'、'.join(reasons)+'）' for star,reasons in status.get('援星限制',{}).items() if reasons]
        if pending:
            out.append(name+'需另查的援星包括'+'、'.join(pending)+'。'+refs('恩星無力'))
    return out


def timing(data,report):
    index=data['同經彙整']
    out=['## 同經時窗（UTC）']
    if not index['時窗']:
        out.append('本次沒有可列的精確同經時窗。缺少本命黃經或流曜採樣時保留未知。')
    else:
        out.append(f"按年界情境原列 {index['原列數']} 筆。同一組星在同一宮的相同時窗只列一次，共 {index['獨立時窗數']} 個。")
        links={}
        for name,place,master,_ in locations(report):
            if place and master['落支']:
                links.setdefault(master['星'],[]).append(name)
        table=['| 流曜與本命星 | 本命星所主宮位 | UTC 時窗，向外取整至秒 | 原始分段序號 |','|---|---|---|---|']
        for row in index['時窗']:
            a,b=(datetime.fromisoformat(v.replace('Z','+00:00')) for v in row['時窗UTC'])
            if b.microsecond:
                b+=timedelta(seconds=1)
            ids='、'.join(str(x['分段序號']) for x in row['來源'])
            label='、'.join(links.get(row['原星'],[])) or '未列'
            table.append(f"| 流年{row['流曜']}與本命{row['原星']} | {label} | {a:%Y-%m-%d %H:%M:%S} 至 {b:%Y-%m-%d %H:%M:%S} | {ids} |")
        out.append('\n'.join(table))
    if '大限頂度' in data:
        out.append('## 大限頂度（UTC）')
        out.append('按曆月交接與宮內等速行限試算，時刻精度取決於所選限法。')
        if not data['大限頂度']:
            out.append('本窗沒有可列的頂度交點。')
        for hit in data['大限頂度']:
            out.append(f"- {hit['UTC']} 行限到本命{hit['原星']}黃經，大限{hit['大限']}、小限{hit['小限']}、太歲{hit['太歲']}。")
    gaps={}
    for n,seg in enumerate(data['分段'],1):
        missing=list(seg['衝突'])+list(seg['缺項'])
        if seg['狀態']!='已核':
            missing.append(seg['狀態'])
        if seg.get('剔除星'):
            missing.append('剔除'+'、'.join(seg['剔除星']))
        if seg.get('未採樣星'):
            missing.append('未採樣'+'、'.join(seg['未採樣星']))
        if missing:
            gaps.setdefault(tuple(missing),[]).append(str(n))
    if data['口徑待核']:
        out.append('本命黃經尚待核對的星有'+'、'.join(data['口徑待核'])+'。')
    if gaps:
        for missing,ids in gaps.items():
            label='各段' if len(ids)==len(data['分段']) else '第 '+'、'.join(ids)+' 段'
            out.append(label+'仍有下列限制。'+'。'.join(missing)+'。')
    out.append('同經表示兩個黃經值相遇。相鄰採樣可能漏掉折返，不能據此認定事件發生。')
    return out


def year_order(data):
    lines=['## 候選年查證順序',
           '同一段、同一支已核的條件較完整時先查。其餘條件相同時，先查兩限俱見，再查大限，最後查小限。不同層不代表事件發生機率，並列也可能是條件無法互相比較。']
    for name,domain in data['宮位層'].items():
        lines.append('### '+name)
        if not domain['各年界查證順序']:
            lines.append('缺有效分段、明確宮位或口徑，暫不排列。')
            continue
        reading=domain['結構']
        lines.append('宮位層為'+reading['方向']+'。'+reading['救應']+'。')
        if reading['保留']:
            lines.append('。'.join(reading['保留'])+'。')
        for mode,layers in domain['各年界查證順序'].items():
            labels=[]
            for tier in layers:
                labels.append('第'+str(tier['層序'])+'層 '+'、'.join(map(str,tier['年份'])))
            lines.append(('元旦' if mode=='civil' else '立春')+'換年，'+'，'.join(labels)+'。')
            for leader in layers[0]['各年最完整見證']:
                why=['、'.join(group) if group else '未見已核引動' for group in leader['同段條件']]
                trace=['第'+str(r['分段'])+'段'+r['支']+'宮'+r['同引來源']+'，'+r['查證方向']
                       for r in leader['回查'] if r['查證方向']!='吉凶相持待核']
                lines.append(f"先查 {leader['年份']} 年。同段所見為"+'。另一組為'.join(why)+'。'+
                             ('同星複核，'+'、'.join(trace)+'。' if trace else ''))
        if any(r.get('流孛旁證') for w in domain['同段證據'] for r in w['逐點']):
            lines.append('流孛單獨過支而未核到本命同星的段落，保留為旁證，未列入原流同支排序。')
        if len(domain['各年界查證順序'])>1:
            lines.append('任一年界居首均保留。先比同段同支的原流同星及太歲四動，不按居首次數取捨。')
            for item in domain.get('年界首層複核',[]):
                labels=[]
                for mode,v in item['各界'].items():
                    pairs=['第'+str(p['分段'])+'段'+p['支']+'宮'+'、'.join(p['原流同星'])+'同星兼'+p['四動']
                           for p in v['逐點'] if p['同星兼四動']]
                    label='元旦' if mode=='civil' else '立春'
                    labels.append(label+('、'.join(pairs) if pairs else
                                       '未核得同星兼四動' if v['層序'] else '未列入'))
                lines.append(str(item['年份'])+' 年，'+'，'.join(labels)+'。')
        if domain['未列入段'] or any(w['缺項'] or w['採樣核對']!='已核'
                                      for w in domain['同段證據']):
            lines.append('部分時段或欄位資料不足，順序僅適用已核資料。')
    lines.append('各層原句、卡號、判讀限制及同段見證請查完整 JSON 的候選年比較。')
    return lines


def render(report):
    sources={}
    for key in TOPICS:
        sources.update(report.get(key,{}).get('出處',{}))
    index={}
    single=sum(key in report for key in TOPICS)==1
    # 單項優先保留有不同方向的專條出處，再列通則。
    evidence=report.get('事業結構',{}).get('條文對照',{})
    priority=set()
    if single and (evidence.get('同題異向') or evidence.get('相反線索')):
        priority={row['來源']['source_card_id'] for row in evidence['官祿直引'][:5]}

    def refs(*labels):
        numbers=[]
        for key in labels:
            row=key if isinstance(key,dict) else sources[key]
            tag=(row['source_card_id'],row['line'])
            if single and len({card for card,_ in index}|priority|{tag[0]})>5:
                continue
            index.setdefault(tag,row)
            numbers.append(str(list(index).index(tag)+1))
        return '〔'+'、'.join(dict.fromkeys(numbers))+'〕' if numbers else ''

    text=['# 跨宮結構核對','依輸入盤核對古籍條件。表中的援助只表示有候選，是否足以化解牽制仍要另查。']
    text.extend(palace_table(report,refs))
    for key in TOPICS:
        if key in report:
            text.extend((career if key=='事業結構' else other)(report[key],refs))
    if '候選年比較' in report:
        text.extend(year_order(report['候選年比較']))
    if '應期事實' in report:
        text.extend(timing(report['應期事實'],report))
    text.append('## 出處索引')
    text.append(f"精簡稿列出 {len(set(card for card,_ in index))} 張不同卡片。各項完整出處可在 JSON 查閱。")
    def pages(row):
        return re.sub(r'^(\d+)—\1頁$',r'\1頁',row['pages'])

    text.append('\n'.join(f"{i}. 《{row['book']}》第{pages(row)}，卡號 `{card}` 第 {line} 行"
                          for i,((card,line),row) in enumerate(index.items(),1)))
    text.append('本文只列結構與核對限制，不推斷婚姻存續、個人品行、任職或資產結果。移除 `--brief` 可查完整條件與逐段證據。')
    return '\n\n'.join(text)+'\n'
