"""離線核對已存新題回答。使用與正式驗收相同的計量函式，不重跑問答。"""
import json, re, sys, random
from pathlib import Path
D=Path(__file__).resolve().parent
ROOT=D.parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from final6_audit import count, check, book
from answer_completeness import check_completeness
S=ROOT/'qi-zheng-si-yu'
C={c['id']:c for c in map(json.loads,(S/'index/cards.jsonl').read_text().splitlines())}
data={}
terms=[['月明滄海','月在滄海','酉'],['順旺','留逆','日同宮'],['壁度','聰明博學'],['圖表','未提取'],['金星守命夜生吉','白日生人減半力'],['日西月東','日北月南','日月若反背','如此必尋常']]
rows=['組別\t題\t命中關鍵詞\t未對回卡號的書頁\t讀卡數\t常駐token\t入口與整卡估算\t完整性警示']
for label in ['受測','試用','無工具']:
    answers=[json.loads(x) for x in (D/(label+'.jsonl')).read_text().splitlines()]
    assert [a['id'] for a in answers]==list(range(1,7))
    data[label]=[a['回答'] for a in answers]
    entry=(S/'SKILL.md').read_text() if label=='受測' else (D/'試用入口.txt').read_text() if label=='試用' else ''
    meta,body,*sizes=count([entry.split('---')[1].strip() if entry else '',entry]+['\n'.join((S/C[k]['檔案路徑']).read_text() for k in dict.fromkeys(a.get('讀卡',[]))) for a in answers])
    for a,size,t in zip(answers,sizes,terms):
        text=a['回答']
        ids=set(re.findall('[0-9a-f]{16}',text))
        assert ids<=set(a.get('讀卡',[]))
        pages={(book(b),p) for k in ids for s in C[k]['引文'] for b,p,_,_ in check(f"《{s['書名']}》第{s['定位']}")}
        missing=[b+str(p) for b,p,_,_ in check(text) if (book(b),p) not in pages]
        rows.append('\t'.join(map(str,[label,a['id'],f'{sum(w in text for w in t)}/{len(t)}','、'.join(missing) or '無',len(set(a.get('讀卡',[]))),meta,body+size,'、'.join(check_completeness(text)) or '無'])))
(D/'機械.tsv').write_text('\n'.join(rows)+'\n')
rng=random.Random(61027)
blind=[]
order=['題\tA\tB\tC']
for i,q in enumerate((D/'題目.txt').read_text().splitlines()):
    keys=rng.sample(list(data),3)
    blind.append(dict(題=q,**dict(zip('ABC',[data[k][i] for k in keys]))))
    order.append('\t'.join([str(i+1),*keys]))
(D/'順序.tsv').write_text('\n'.join(order)+'\n')
if len(sys.argv)>1: Path(sys.argv[1]).write_text('\n'.join(json.dumps(a,ensure_ascii=False) for a in blind))
import csv, statistics
def read(name):
    return list(csv.DictReader((D/name).read_text().splitlines(),delimiter='\t'))
votes=read('盲評.tsv')
assert len(votes)==6
summary=['版本\t計畫\t完成\t嚴格通過\t盲評通過\t分歧\t捏造頁次\t常駐\t整卡中位\t入口字數']
for label,answers in data.items():
    m=[r for r in read('機械.tsv') if r['組別']==label]
    full=judged=diff=0
    for row,vote,mapping in zip(m,votes,read('順序.tsv')):
        assert row['題']==vote['題號']==mapping['題']
        passed=vote[next(k for k in 'ABC' if mapping[k]==label)]=='通過'
        a,b=row['命中關鍵詞'].split('/')
        matched=a==b and row['完整性警示']=='無' and row['未對回卡號的書頁']=='無' and int(row['讀卡數'])<=5
        judged+=passed
        full+=passed and matched
        diff+=passed!=matched
    bad=sum(state=='捏造引用' for answer in answers for *_,state in check(answer))
    n=len((S/'SKILL.md').read_text()) if label=='受測' else len((D/'試用入口.txt').read_text()) if label=='試用' else 0
    summary.append('\t'.join(map(str,[label,6,len(m),full,judged,diff,bad,m[0]['常駐token'],statistics.median(int(r['入口與整卡估算']) for r in m),n])))
(D/'計票.tsv').write_text('\n'.join(summary)+'\n')
