"""只統計《鄭氏星案》印本結構化欄位，不取推定時刻或評語。"""
from collections import Counter, defaultdict
import json
import r88_controls as prior


def inventory():
    counts = defaultdict(Counter)
    total = Counter()
    for row in prior.topics.ps.t.table('zheng-charts')['charts']:
        raw = dict(printed=row['printed'])
        chart = prior.ci.normalize(raw,'zheng',config=prior.CONFIG)
        result = prior.topics.build(chart,prior.lookup.plan(chart),[],'all')
        ruling = result['事業結構']['結構判讀']
        total['印本數'] += 1
        total['可列骨架'] += int(not ruling['骨架缺口'])
        total['精修欄齊'] += int(not ruling['缺口'])
        total['性別原標'] += int(bool(chart.get('性別原標')))
        total['自動選古籍分支'] += int(bool(result['夫妻結構']['分書條件']['原標分支']))
        for key, item in ruling['精修分項'].items():
            counts[key][item['狀態']] += 1
    return dict(全盤=total,分項=counts)


if __name__=='__main__':
    print(json.dumps(inventory(),ensure_ascii=False,indent=2))
