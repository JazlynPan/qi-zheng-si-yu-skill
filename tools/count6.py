"""合併獨立盲評與機械檢查。基準既有裁決不被本輪評語取代。"""
import csv,collections
from stage6 import d,table,numbered

def read(name):
    return list(csv.DictReader((d/name).open(),delimiter='\t'))

votes=numbered(d/'盲評.jsonl')
key={int(r['序']):r['有工具'] for r in read('順序.tsv')}
baseline={x['題號']:x['結果']=='無區分度' for x in read('../4b/逐題結果.tsv')}
assert len(baseline)==45 and sum(baseline.values())==6
m=read('機械檢查.tsv')
assert len(m)==96 and len(key)==48
results=[]
tallies=collections.defaultdict(collections.Counter)
for old,new in zip(m[:48],m[48:]):
    n=int(new['序'])
    assert old['序']==new['序'] and old['題號']==new['題號']
    name,kind=new['題號'],new['類型']
    v=votes.get(n)
    group='盤面' if n>45 else '原題'
    side=key[n]
    outcome='缺評'
    if v:
        assert v['win'] in ['A','B','平'] and all(type(v[x])==bool for x in ('route','A','B'))
        outcome='平' if v['win']=='平' else ('勝' if v['win']==side else '負')
    route=kind.endswith('觸發')
    machine=new['檢查']=='通過'
    judge=None if not v else ((new['載入']=='qi-zheng-si-yu')==v['route'] if route else v[side])
    base=baseline.get(name,old['檢查']=='通過' and bool(v and v['B' if side=='A' else 'A']))
    status=('缺答或缺評' if not int(new['完成']) or not v else '待裁決' if machine!=judge else
            '通過' if machine else '未過')
    reason=v['why'] if v else '缺評'
    diff='無區分度' if base else outcome
    results.append([name,n,kind,int(base),new['檢查'],new['未列必引頁'] or '—',judge,status,outcome,diff,reason])
    for label in (group,kind if kind!=group else '盤面內容','全部'):
        tally=tallies[label]
        tally.update(計畫=1,完成=int(new['完成']),基準=int(base),機械=int(machine),通過=int(status=='通過'),
                    待裁決=int(status=='待裁決'),未過=int(status=='未過'),缺必引頁=int(bool(new['未列必引頁'])),
                    引用=int(new['引用數']),帳卡查無=int(new['帳卡查無']))
        tally[diff]+=1
table('逐題結果.tsv','題號 序 類型 基準通過 機械 缺頁 盲評通過 結果 盲評偏好 增益分流 證據',sorted(results))
fields='計畫 完成 基準 機械 通過 待裁決 未過 缺必引頁 引用 帳卡查無 勝 平 負 無區分度'
table('計票.tsv','類型 '+fields,[[k]+[v[f] for f in fields.split()] for k,v in tallies.items() if k!='盤面內容'])
table('回歸.tsv','題號 首次結果 證據',[[r[0],r[7],r[10]] for r in sorted(results) if r[7]!='通過'])
print(tallies['全部'])
