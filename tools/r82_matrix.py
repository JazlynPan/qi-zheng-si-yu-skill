"""B1 固定合成輸入。每條使用一組正向配置和三組常見欄位缺口。"""
from collections import defaultdict
from pathlib import Path
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'))
import chart_lookup as lookup
import rule_conditions as rules

# 逐項手列，不從 requires 反推資料。命宮在子，限宮測例另附一顆無關的本命星以符合輸入契約。
# 四正空宮另附完整十一曜，避免局部圖被當成空宮。
FIXTURES = [
    '木子','火子','孛子','月子',
    '限子','限寅','限卯','限辰',
    '木寅 金寅','金子','月申 計申','氣午 計午',
    '日丑 月寅 水辰 金巳 火未 木申 土戌 羅巳 計亥 孛丑 氣未',
    '日丑 月寅 水辰 金巳 火未 木申 土戌 羅巳 計亥 孛丑 氣未',
    '日子 月午','日亥 月丑',
    '限卯 歲子','限卯 歲酉','限卯 歲寅','限卯 歲辰',
    '木子 水子','水子 金子','孛巳 木巳','木寅'
]
PROFILES = {
    '完整合成': (),
    '無行度': ('遲留逆伏',),
    '無晝夜及宿度': ('晝夜','星曜宿度'),
    '無精確交限': ('major_limit',)
}


def fixture(index):
    chart = dict(盤別='個人本命',命宮='子宮',落星={},晝夜='夜')
    segment = dict(major_limit='unresolved',tai_sui_branch='未',precision='instant')
    for token in FIXTURES[index].split():
        symbol, branch = token
        if symbol in '限歲':
            segment['major_limit' if symbol=='限' else 'tai_sui_branch'] = branch
        else:
            chart['落星'].setdefault(branch+'宮',[]).append(lookup.FULL[lookup.STARS[symbol]])
    if not chart['落星']:
        chart['落星']={'子宮':['太陽']}
    if index==8:
        chart['遲留逆伏']='木星順行、金星順行'
    if index==23:
        chart['星曜宿度']={'木星':{'宿':'翼'}}
    return chart, segment


def matrix():
    catalog = rules.catalog()
    assert [r['rule_id'] for r in catalog] == [f'B1-{i:02}' for i in range(1,25)]
    records = []
    for i, rule in enumerate(catalog):
        for profile, missing in PROFILES.items():
            chart, segment = fixture(i)
            for key in missing:
                chart.pop(key,None)
                segment.pop(key,None)
            facts = lookup.plan(chart)
            outcome = rules.evaluate(rule, rules.context(chart,facts,segment))
            records.append(dict(規則=rule['rule_id'],類別=rule['group'],輸入=profile,
                                用途=rule['pool'],判定=outcome['state'],結果池=outcome['pool'],
                                保留=outcome['pool']=='withheld',
                                分句限制=bool(outcome['withheld_clauses']),
                                未知=outcome['state']=='Unknown' or outcome['counter_unknown']))
    return records


def stop(rows):
    if not rows:
        return True
    return any(5*sum(r[key] for r in rows)>2*len(rows) for key in ('未知','保留'))


def report():
    records = matrix()
    groups = defaultdict(list)
    for row in records:
        groups[row['類別']].append(row)
    groups['全部'] = records
    def summarize(rows):
        return dict(分母=len(rows),未知=sum(r['未知'] for r in rows),
                    保留=sum(r['保留'] for r in rows),
                    含分句限制=sum(r['保留'] or r['分句限制'] for r in rows),
                    停擴=stop(rows))

    summary = {k:summarize(v) for k,v in groups.items()}
    split = {kind:summarize([r for r in records if r['用途']==kind])
             for kind in ('specific','method')}
    return dict(彙總=summary,分池=split,停擴=any(v['停擴'] for v in summary.values()),明細=records)


if __name__=='__main__':
    print(json.dumps(report(),ensure_ascii=False,indent=2))
