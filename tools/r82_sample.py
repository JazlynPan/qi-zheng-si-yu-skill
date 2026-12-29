"""固定合成案例。只從同次 JSON 排版，不引用待審的白話草稿。"""
import json
import sys
from r82_b2 import rules, lookup


HOUSES = ('命宮','財帛','兄弟','田宅','男女','奴僕','夫妻','疾厄','遷移','官祿','福德','相貌')
GLOSSARY = {
    '田宅': '書中討論住所、家產的宮位。',
    '晝空': '這一條對白天出生者的用語。只憑這兩字，無法判斷有沒有房產。',
    '限元': '本條另要求查行限的強弱，單看金星的位置無法確認。',
    '破祖': '古書所說的祖業難守。前提未核時，不能據此推定會失去祖產。',
    '守命': '星曜落在命宮。古書的性情用語不等於對個人的評價。',
    '流曜': '在指定時間觀測的星位。只能對照有紀錄的時點。',
}


def entry(rule, ctx):
    row=rules.evaluate(rule,ctx)
    return dict(id=row['rule_id'],source=rule['source'],pool=row['pool'],
                conditions=row['trace'],applicable=row['適用分句'],limits=row['withheld_clauses'],
                exceptions=row['受限分句'],signals=row['review_signals'],
                cautions=row['scope_notes'].get('output_limit',[]),notice=row['notice'])


def sample():
    chart=dict(盤別='個人本命',命宮='巳宮',晝夜='晝',
               落星={'寅宮':['金星'],'巳宮':['火星']})
    facts=lookup.plan(chart)
    sections=[]
    catalog={r['rule_id']:r for r in rules.catalog()}
    for topic,numbers,seg in [('田宅',[26,30],{}),('命宮',[73],{}),
                              ('限宮',[96],dict(major_limit='巳',precision='instant'))]:
        ctx=rules.context(chart,facts,seg)
        matches=[entry(catalog[f'B2-{n:02}'],ctx) for n in numbers]
        sections.append(dict(topic=topic,segment=seg,matches=matches))
    return dict(version=2,chart=chart,sections=sections)


def explain(row):
    """判定先看結果池，再讀實際適用的分句。未決的分支不得顯示成命中。"""
    if row['pool']=='excluded':
        return '條件不符，這一條不適用。'
    if row['pool']=='withheld':
        return '資料不足，暫不採用這一條。'
    if row['pool']=='method_references':
        return '僅供查法或命例對讀。'
    if row['applicable']:
        tail='，另有限制待查。' if row['limits'] else '。'
        return '按已核條件，適用「'+'」、「'.join(row['applicable'])+'」'+tail
    if row['limits'] or row['exceptions']:
        return '只符合部分條件，不能套用整句。'
    return '已核對這一條的局部條件。'


def facts(row):
    descriptions=[]
    for check in row['conditions']:
        a=check['condition']
        if check['result'] is not True:
            continue
        if a['op']=='at_house':
            descriptions.append(a['star']+'落'+HOUSES[a['offset']])
        elif a['op']=='life_is':
            descriptions.append('命在'+a['branch'])
        elif a['op']=='at_life':
            descriptions.append(a['star']+'守命')
        elif a['op']=='major_is':
            descriptions.append('限宮在'+a['branch'])
    return '、'.join(descriptions)


def render(data):
    chart=data['chart']
    fields='、'.join(p+'有'+'、'.join(stars) for p,stars in chart['落星'].items())
    day=chart.get('晝夜')
    day_label=day+'生，' if day in ('晝','夜') else ''
    lines=['# R82 合成案例｜哪些古文能用在這張盤？','',
           f"命在{chart['命宮']}，{day_label}{fields}。其餘星位未填，不能看成空宮。",
           '以下只核對原文的局部條件，尚未查完整盤的例外與救應。不能據此預測個人遭遇。']
    sources=[]
    for section in data['sections']:
        lines.extend(['','## '+section['topic']])
        for row in section['matches']:
            src=row['source']
            n=len(sources)+1
            pages=src['pages']
            first,sep,last=pages.partition('—')
            if sep and last==first+'頁':
                pages=last
            sources.append(f"{n}. 《{src['book']}》{pages}，起行 {src['line']}，"
                           f"{row['id']}，卡號 `{src['source_card_id']}`")
            title=facts(row) or section['topic']
            lines.extend(['',f"**{title}**　{explain(row)}",'',f"《{src['book']}》「{src['quote']}」〔{n}〕",''])
            for e in row['exceptions']:
                lines.append(f"- 依「{e['依據']}」{e['處置']}「{e['分句']}」。")
            for condition in row['limits']:
                lines.append('- '+condition.rstrip('。')+'。')
            unknown={c['condition']['op']:c['condition'] for c in row['conditions'] if c['result']==rules.UNKNOWN}
            if row['pool']=='withheld':
                if 'natal_in_limit' in unknown:
                    lines.append('- 缺少本命'+unknown['natal_in_limit']['star']+'的落宮。')
                if 'sampled_in_limit' in unknown:
                    lines.append('- 沒有足夠的同段流曜採樣，無法確認'+unknown['sampled_in_limit']['star']+'當時是否到過限宮。')
            for signal in row['signals']:
                if signal['result'] is True:
                    lines.append('- 需再查「'+signal['label']+'」。')
            for caution in row['cautions']:
                lines.append('- '+caution.rstrip('。')+'。')
            if lines[-1]=='':
                lines.pop()
    body='\n'.join(lines)
    terms=[f'- **{term}**　{definition}' for term,definition in GLOSSARY.items() if term in body]
    if terms:
        lines.extend(['','## 詞語小抄','',*terms])
    lines.extend(['','## 出處索引','',*sources])
    return '\n'.join(lines).rstrip()+'\n'


if __name__=='__main__':
    if sys.argv[1:]==['--markdown']:
        print(render(json.load(sys.stdin)),end='')
    else:
        print(json.dumps(sample(),ensure_ascii=False,indent=2))
