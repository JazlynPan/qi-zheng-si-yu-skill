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


def negative_fixture(i):
    chart,seg=fixture(i)
    if i in (0,1,2,9,12,13,15):
        chart['命宮']='丑宮'
    elif i==3:
        chart['晝夜']='晝'
    elif i in range(4,8):
        seg['major_limit']='午'
    elif i==8:
        chart['遲留逆伏']='木星順行、金星逆行'
    elif i in range(16,20):
        seg['tai_sui_branch']='午'
    elif i==23:
        chart['星曜宿度']['木星']['宿']='井'
    else:
        palace=next(iter(chart['落星']))
        chart['落星']['丑宮']=[chart['落星'][palace].pop()]
    return chart,seg


# 只比較固定四組合成輸入會移除的欄位，反證與回查線索也算依賴。
def dependencies(rule):
    keys = {'motion_is':'遲留逆伏','day_night':'晝夜',
            'lodge_is':'星曜宿度','major_is':'major_limit'}
    trees = [rule['requires']] + [x['when'] for x in rule['counter_condition']+rule.get('review_signals',[])]
    extra = {'life_is':{'命宮'},'gender_is':{'natal_gender'},'season_at_house':{'season_rule','solar_month_branch','命宮','落星'},
             'season_is_nayin':{'season_rule','solar_month_branch','年干','年支'},'tai_is':{'tai_sui_branch'},
             'transit_at':{'coverage','sampled_stars','observations','transit_sample_ids'},
             'at_house':{'命宮','落星'},'empty_house':{'命宮','落星'},'at_life':{'命宮','落星'},
             'flank_life':{'命宮','落星'},'same_palace':{'落星'},'opposite':{'落星'}}
    extra.update(
        star_at_branch={'落星'}, degree_lord_in={'命度主'}, trine={'落星'}, season_month_in={'solar_month_branch'},
        house_lord_in_offsets={'落星','命宮'}, life_master_is={'命主'},
        sha_is={'natal_sha_stars'}, benefic_at={'命宮','身宮','落星','natal_benefics'},
        longitude_ahead={'落星','natal_ect','natal_physics','birth_instant'},
        same_trine_or_opposite={'落星'}, natal_in_limit={'major_limit','落星'},
        sampled_in_limit=extra['transit_at'] | {'major_limit'})
    if rule.get('transit_review'):
        trees.append({'op':'transit_at','star':rule['transit_review']['star']})
    return set().union(*(extra[a['op']] if a['op'] in extra else {keys[a['op']]}
                         for tree in trees for a in rules.leaves(tree)))


def matrix():
    catalog = [r for r in rules.catalog() if r['rule_id'].startswith('B1-')]
    assert [r['rule_id'] for r in catalog] == [f'B1-{i:02}' for i in range(1,25)]
    records = []
    for i, rule in enumerate(catalog):
        relevant = dependencies(rule)
        for profile, missing in PROFILES.items():
            chart, segment = fixture(i)
            for key in missing:
                chart.pop(key,None)
                segment.pop(key,None)
            facts = lookup.plan(chart)
            outcome = rules.evaluate(rule, rules.context(chart,facts,segment))
            records.append(dict(規則=rule['rule_id'],類別=rule['group'],輸入=profile,
                                獨立配置=not missing or bool(relevant.intersection(missing)),
                                用途=rule['pool'],判定=outcome['state'],結果池=outcome['pool'],
                                保留=outcome['pool']=='withheld',
                                分句限制=bool(outcome['withheld_clauses']),
                                未知=outcome['state']=='Unknown' or outcome['counter_unknown']))
    return records


def stop(rows):
    if not rows:
        return True
    return any(5*sum(r[key] for r in rows)>2*len(rows) for key in ('未知','保留'))


def modeling_depth(catalog):
    # 每條專條只計一次。方法、輸入情境、負例均不得稀釋分母。
    specific = {}
    seen = set()
    for rule in catalog:
        key = rule['rule_id']
        if not key or key in seen or rule['pool'] not in ('specific','method'):
            raise ValueError('規則編號或用途無效')
        seen.add(key)
        if rule['pool']=='specific':
            items = rule['unmodeled_qualifiers']
            if not isinstance(items,list) or any(not isinstance(x,str) or not x.strip() for x in items):
                raise ValueError('未建模限定須明列')
            specific[key] = items
    pending = {key:v for key,v in specific.items() if v}
    return dict(專條數=len(specific),未建模條數=len(pending),明細=pending,
                停擴=not specific or 5*len(pending)>2*len(specific))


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
    distinct = {k:summarize([r for r in rows if r['獨立配置']]) for k,rows in groups.items()}
    negatives = {}
    for i,rule in enumerate(r for r in rules.catalog() if r['rule_id'].startswith('B1-')):
        chart, segment = negative_fixture(i)
        ctx = rules.context(chart,lookup.plan(chart),segment)
        negatives[rule['rule_id']] = rules.evaluate(rule,ctx)['pool']
    depth = modeling_depth([r for r in rules.catalog() if r['rule_id'].startswith('B1-')])
    blocked = any(v['停擴'] for v in summary.values())
    return dict(彙總=summary,依賴去重=distinct,去重超線類別=[k for k,v in distinct.items() if v['停擴']],分池=split,可求值停擴=blocked,建模深度=depth,
                反例另測=negatives,停擴=blocked or depth['停擴'] or any(
                    pool!='excluded' for pool in negatives.values()),明細=records)


if __name__=='__main__':
    print(json.dumps(report(),ensure_ascii=False,indent=2))
