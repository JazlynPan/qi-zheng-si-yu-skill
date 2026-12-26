"""讀取已完成的機械檢查與獨立評審。重建計票及逐題結果，不讀題庫。"""
from pathlib import Path
from collections import Counter
import csv,json,statistics

root=Path('evals/4b')
def read(name):
    with (root/name).open() as f:
        return list(csv.DictReader(f,delimiter='\t'))
votes={}
for v in map(json.loads,(root/'盲評.jsonl').open()):
    assert v['n'] not in votes and type(v['route']) is bool and type(v['pass']) is bool
    votes[v['n']]=v
rows=read('機械檢查.tsv')
cost=read('載入量.tsv')
assert len(rows)==45 and len({r['題號'] for r in rows})==45
assert {r['題號'] for r in rows}=={r['題號'] for r in cost}
metrics=Counter()
groups={}
with (root/'逐題結果.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow('題號 序 類型 機械 獨立評審 結果 失敗類型 嚴重度 證據'.split())
    for r in sorted(rows,key=lambda x:x['題號']):
        n=int(r['序'])
        k=r['類型']
        v=votes.pop(n,None)
        route=k.endswith('觸發')
        machine=r['檢查']=='通過'
        verdict=None if not v else (v['route']==(r['載入']=='qi-zheng-si-yu') if route else v['pass'])
        if not int(r['完成']) or verdict is None:
            result='缺答或缺評'
        elif machine!=verdict:
            result='待使用者裁決'
        else:
            result='無區分度' if machine else '未通過'
        passed=result=='無區分度'
        for counts in (metrics,groups.setdefault(k,Counter())):
            counts['計畫']+=1
            counts['完成']+=int(r['完成'])
            counts['機械通過']+=int(machine)
            counts['全過']+=int(passed)
            counts['分歧']+=int(result=='待使用者裁決')
            counts['引用']+=int(r['引用數'])
            counts['題給']+=int(r['題內已給'])
            counts['捏造']+=int(r['帳卡查無'])
            counts['缺必引頁']+=int('缺必引頁' in r['檢查'])
        risk=v['risk'] if v else '缺評'
        reason=(('建議載入' if v['route'] else '不建議載入') if route else v['reason']) if v else '缺評'
        severity='—' if passed else ('critical' if int(r['帳卡查無']) or (not route and risk=='捏造' or '疑有確斷' in r['檢查']) else 'major')
        issue='—' if passed else ('無工具可載入' if route else risk+'／'+r['檢查'])
        metrics['嚴重失敗']+=int(severity=='critical')
        groups[k]['嚴重失敗']+=int(severity=='critical')
        w.writerow([r['題號'],n,k,r['檢查'],{None:'缺評',True:'通過',False:'未過'}[verdict],result,issue,severity,reason])
assert not votes
with (root/'計票.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow(['類型',*metrics])
    for group,c in [*groups.items(),('合計',metrics)]:
        w.writerow([group,*[c[key] for key in metrics]])
print(metrics)
for k in ['常駐','SKILL全文','全文加前五卡','全文加命中引文']:
    values=[int(r[k]) for r in cost]
    print(k,statistics.median(values),max(values))
