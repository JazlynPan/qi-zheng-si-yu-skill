"""固定合成案例。Markdown 僅讀同次產生的結構化資料，不發布候選白話。"""
import json
import sys
from r82_b2 import rules,lookup


def sample():
    chart=dict(盤別='個人本命',命宮='巳宮',晝夜='晝',
               落星={'寅宮':['金星'],'巳宮':['火星']})
    facts=lookup.plan(chart)
    # 只呈現選定的兩個專題及一個切段範例，避免將部分盤誤作完整命盤。
    sections=[]
    for topic,numbers in [('田宅',[26,30]),('命宮',[73]),('限宮',[96])]:
        seg = dict(major_limit='巳',precision='instant') if topic=='限宮' else {}
        ctx=rules.context(chart,facts,seg)
        matches=[]
        for n in numbers:
            rule=next(r for r in rules.catalog() if r['rule_id']==f'B2-{n:02}')
            row=rules.evaluate(rule,ctx)
            assert row['pool']=='specific_matches'
            matches.append(dict(id=row['rule_id'],source=rule['source'],conditions=row['trace'],
                                limits=row['withheld_clauses'],exceptions=row['受限分句'],
                                signals=row['review_signals'],notice=row['notice']))
        sections.append(dict(topic=topic,segment=seg,matches=matches))
    return dict(version=1,chart=chart,sections=sections)


def render(data):
    chart=data['chart']
    fields='、'.join(p+'有'+'、'.join(stars) for p,stars in chart['落星'].items())
    lines=['# R82 合成案例｜哪些古文能用在這張盤？','',
           f"命在{chart['命宮']}，{chart['晝夜']}生，{fields}。其餘星位未填，不能看成空宮。",
           '這是局部查證範例。以下只顯示原文和核對結果，不能據此預測個人遭遇。']
    names=['命宮','財帛','兄弟','田宅','男女','奴僕','夫妻','疾厄','遷移','官祿','福德','相貌']
    for section in data['sections']:
        lines.extend(['','## '+section['topic'],''])
        for row in section['matches']:
            src=row['source']
            facts=[]
            for item in row['conditions']:
                atom=item['condition']
                if atom['op']=='at_house':
                    facts.append(atom['star']+'落'+names[atom['offset']])
                elif atom['op']=='life_is':
                    facts.append('命在'+atom['branch'])
                elif atom['op']=='at_life':
                    facts.append(atom['star']+'守命')
                elif atom['op']=='major_is' and item['result'] is True:
                    facts.append('限宮在'+atom['branch'])
            lines.extend(['**'+'、'.join(facts)+'**','',
                f"《{src['book']}》{src['pages']}「{src['quote']}」",
                f"\n{row['id']} · {src['source_card_id']} · 起行 {src['line']}\n"])
            if row['exceptions']:
                lines.append('- 盤面標為'+chart['晝夜']+'生，只核相符的分句。')
            for e in row['exceptions']:
                lines.append(f"- 依「{e['依據']}」{e['處置']}「{e['分句']}」。")
            for v in row['limits']:
                lines.append('- 尚未確定的條件為「'+v+'」。')
            for v in row['signals']:
                if v['result']=='Unknown':
                    lines.append('- 沒有足夠的同段流曜採樣，不能判定相關星曜是否曾經到訪。')
            lines.extend(['- '+row['notice'][0]+'。',''])
        if len(section['matches'])>1:
            lines.append('兩書查的條件不同。一書按晝夜分，另一書還要看限元強弱。缺了後者，不能據此斷定會失去祖產。')
    return '\n'.join(lines).rstrip()+'\n'


if __name__=='__main__':
    if sys.argv[1:]==['--markdown']:
        print(render(json.load(sys.stdin)),end='')
    else:
        print(json.dumps(sample(),ensure_ascii=False,indent=2))
