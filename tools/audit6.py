"""輔查訓練組回答中書頁、卡號與可用段落的交集，不取代既定計票。"""
import json,re
from stage6 import d,qs,numbered,table
from check_citations import book,check
from pathlib import Path

answers=numbered(d/'使用工具.jsonl')
index=Path('qi-zheng-si-yu/index/cards.jsonl')
cards={c['id']:c for c in map(json.loads,index.open())}
rows=[]
for n,r in answers.items():
    q=qs[n-1]
    text=r['answer']
    ids=set(re.findall(r'(?<![a-f0-9])[a-f0-9]{16}(?![a-f0-9])',text))
    refs={(book(b),p):b for b,p,_,_ in check(text)}
    known=set()
    for cid in sorted(ids):
        if cid not in cards:
            rows.append([q['id'],cid,'查無卡號',''])
            continue
        for s in cards[cid]['引文']:
            if '只供定位' in s.get('引用限制',''):continue
            known.update((book(b),page) for b,page,_,_ in check(f"《{s['書名']}》第{s['定位']}"))
    if q['類型'].endswith('觸發') and r['loaded']=='none':continue
    unmatched=sorted(refs.keys()-known)
    flags=[]
    if not refs:flags.append('無標準書頁')
    if not ids:flags.append('無卡號')
    if len(ids)>5:flags.append('逾五卡')
    if unmatched:flags.append('書頁未對到列出卡號')
    rows.append([q['id'], '、'.join(sorted(ids)), '、'.join(flags) or '對得上',
                 '、'.join(f'《{refs[b,page]}》第{page}頁' for b,page in unmatched) or '—'])
table('書頁卡號交叉檢查.tsv','題號 卡片ID 定位檢查 未配對',sorted(rows))
print([row[:3] for row in rows if row[2]!='對得上'])
