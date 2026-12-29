"""只讀《鄭氏星案》印本工程欄位及合成盤。只輸出彙總，不讀案例解說。"""
from collections import Counter
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'qi-zheng-si-yu/scripts'))
import chart_import as ci
import chart_lookup as lookup
import topic_structure as topics

CONFIG=dict(xiu_system='shoushi',coord_system='equatorial',degree_model='ancient_30_4375',
            tongxian_method='degree_split',limit_system='dongwei_100_5')
CYCLE='子丑寅卯辰巳午未申酉戌亥'
RULERS='土星 土星 木星 火星 金星 水星 太陽 太陰 水星 金星 火星 木星'.split()


def check(condition, name):
    if not condition:
        raise ValueError('跨宮核對失敗，請檢查'+name)


def zheng(inferred=False):
    results=Counter()
    for row in topics.ps.t.table('zheng-charts')['charts']:
        chart=ci.normalize(row,'zheng',config=CONFIG,notes=[],use_inferred_year=inferred)
        report=topics.build(chart,lookup.plan(chart),[],'all')
        career=report['事業結構']
        placement=career['官祿']
        index=CYCLE.index(row['printed']['lifePalace'])
        targets=[
            ('官祿',9,placement['官祿宮'],placement['官祿主']),
            *[(k,off,report[name]['宮位事實'][k]['本宮'],report[name]['宮位事實'][k]['宮主'])
              for k,off,name in [('夫妻',6,'夫妻結構'),('財帛',1,'財田結構'),('田宅',3,'財田結構')]]]
        for k,off,place,master in targets:
            expected=(index-off)%12
            check(place['支']==CYCLE[expected] and master['星']==RULERS[expected],k)
            results[k+'宮主落支已知']+=int(bool(master['落支']))
        results['總例數']+=1
        results['官祿骨架可列']+=int(not career['結構判讀']['骨架缺口'])
        results['官祿精修欄齊']+=int(not career['結構判讀']['缺口'])
        results['未明選古籍分支']+=int(report['夫妻結構']['分書條件']['原標分支'] is None)
        for name in ('夫妻結構','財田結構'):
            for k,item in report[name]['結構對照'].items():
                results[k+'守照待核']+=int(bool(item['缺項']))
    return dict(results)


def sample():
    return json.loads((ROOT/'docs/檢查/R88_跨宮合成盤.json').read_text(encoding='utf-8'))


def contrast():
    """固定原始位置，逐一移除主查欄，測試三題域互不代填。"""
    original=sample()
    standard=topics.build(original,lookup.plan(original),[],'all')
    stats=Counter()
    for star in topics.ps.STARS:
        c=sample()
        for values in c['落星'].values():
            if star in values:
                values.remove(star)
        c['星曜宿度'].pop(star,None)
        c['timeline']['natal_ect'].pop(star,None)
        c['遲留逆伏']=' '.join(w for w in c['遲留逆伏'].split() if not w.startswith(star))
        result=topics.build(c,lookup.plan(c),[],'all')
        for key in ('夫妻結構','財田結構'):
            for k,h in result[key]['宮位事實'].items():
                check(h['本宮']['空宮'] is not True,'缺曜推空宮')
                if h['宮主']['星']==star:
                    check(h['宮主']['落支'] is None and result[key]['結構對照'][k]['狀態']=='待核','缺宮主')
        check(result['事業結構']['結構判讀']['缺口'],'官祿缺曜')
        stats['缺星逐一隔離']+=1
    for role in ('男','女',None):
        c=sample()
        c['config']['natal_gender']=role
        result=topics.build(c,lookup.plan(c),[],'all')
        for name in ('事業結構','財田結構'):
            check(standard[name]==result[name],name+'被其他分支改寫')
        stats['分支隔離']+=1
    return dict(stats)


if __name__=='__main__':
    print(json.dumps(dict(印本=zheng(),推定年含宮界=zheng(True),合成反例=contrast()),
                     ensure_ascii=False,indent=2))
