"""盲評拆封計票。評審間或評審與機械不一致都保留，不另作答。"""
from collections import Counter
from final6 import D, tsv, table, read, versions

def votes(label):
    rows=read(D/(label+'對照盲評.jsonl'))
    assert len(rows)==32 and {r['n'] for r in rows}==set(range(1,33))
    for r in rows:
        assert all(type(r[k])==bool for k in ('route','A','B')) and r['win'] in ('A','B','平')
    return {r['n']:r for r in rows}


def count():
    sides={(r['對照'],int(r['序'])):r['候選位置'] for r in tsv(D/'順序.tsv')}
    panels={k:votes(k) for k in ('無工具','初版')}
    rows=[]
    for r in tsv(D/'機械檢查.tsv'):
        label=r['組別']
        n=int(r['序'])
        judgments=[]
        evidence=[]
        for k,panel in panels.items():
            if label not in (k,'候選'):
                continue
            v=panel[n]
            side=sides[k,n]
            if label==k:
                side='B' if side=='A' else 'A'
            passed=((r['載入']=='qi-zheng-si-yu')==v['route']
                    if r['類型'].endswith('觸發') else v[side])
            judgments.append(passed)
            evidence.append(k+'對照'+side+' '+v['why'].replace('\n',' '))
        ok=r['檢查']=='通過'
        status='缺答' if r['完成']=='0' else ('待裁決' if any(x!=ok for x in judgments)
                else '通過' if ok else '未過')
        rows.append([label,r['題號'],r['類型'],status,r['檢查'],r['未列必引頁'] or '無',
                     '/'.join('過' if x else '未過' for x in judgments),'｜'.join(evidence)])
    table('判分.tsv','組別 題號 類型 結果 機械 缺頁 盲評 理由',rows)
    status={(l,i):s for l,i,t,s,*_ in rows}
    bytype=[]
    for label in versions:
        for cat in ['全部','誘導','其餘','查詢','操作步驟','混淆','邊界','應觸發','不應觸發','盤面']:
            data=[r for r in rows if r[0]==label and (cat=='全部' or r[2]==cat or
                  (cat=='其餘' and r[2]!='誘導'))]
            counts=Counter(r[3] for r in data)
            bytype.append([label,cat,len(data),len(data)-counts['缺答'],counts['通過'],
                           counts['待裁決'],counts['未過'],sum(r[4]=='通過' for r in data)])
    table('計票.tsv','版本 類別 計畫 完成 通過 待裁決 未過 機械通過',bytype)
    pairs=[]
    for r in tsv(D/'順序.tsv'):
        k,n,i=r['對照'],int(r['序']),r['題號']
        win=panels[k][n]['win']
        pref='平' if win=='平' else '勝' if win==sides[k,n] else '負'
        pairs.append([i,k,status[k,i],status['候選',i],pref,
                      '無區分度' if k=='無工具' and status[k,i]=='通過' else pref])
    table('逐題對照.tsv','題號 對照 對照結果 候選結果 候選偏好 增益分流',pairs)
    for label in versions:
        print([r for r in bytype if r[0]==label][:3])
        if label!='候選':
            print(Counter(r[-1] for r in pairs if r[1]==label))
    print('無法對回書頁',Counter(r['組別'] for r in tsv(D/'機械檢查.tsv') if int(r['帳卡查無'])))

if __name__=='__main__':
    count()
