"""離線 B2 驗收。固定正常盤與故障注入分帳，來源相同不計多票。"""
import json
from collections import defaultdict
import r82_matrix as pilot
from r82_matrix import rules, lookup

# 命子；順序日月金木水火土羅計氣孛。各行為獨立合成配置，非天文反推。
CASES = [
    ('寅巳酉辰戌子申丑未卯亥','晝','女','巳','亥'),
    ('卯酉寅酉未丑午戌辰子亥','夜','男','卯','子'),
    ('辰午亥戌亥巳酉申寅子丑','晝','男','辰','巳'),
    ('未丑辰巳申子亥卯酉寅戌','夜','女','巳','辰'),
    ('申卯子酉辰午戌亥巳丑未','夜','男','未','卯'),
    ('子午卯丑酉申寅巳亥未辰','晝','女','午','戌'),
]
# 每組 12 個，逐條手列局部正例。首星改位、換速或換宿作負例。
PROBES = """
木午 火午 水午 土午 金午火午 金未 金未 月午計午 日子 日子 金申計申 日子月子
金亥土酉 水亥金亥 日戌 木亥 水亥孛亥 月亥土子 月亥金亥 月亥 金辰 羅亥 土亥水午 金亥
火亥日亥 金酉 月酉 木酉 羅酉 金寅 月卯木卯金子 日卯金子 羅卯 計卯 水辰 土辰
火辰 孛辰 月辰 月寅 孛寅 計寅 羅寅 木未 土未 金午月午 土戌 羅戌
計戌 火戌 水戌 月戌 計申 火申羅申 孛申 月申 火申 水申 金寅 日巳羅巳計亥月子
月巳 火巳羅巳 羅巳 計巳 火巳 孛巳 金巳 火巳 日子羅子 土巳 日子 水子孛卯土辰
火子 土子 日午 日亥月丑 土卯木卯 土辰計辰 木午氣午 火午羅子計午孛丑 金午火午 水午火午 月午土午計酉 土午日午水申孛酉
月巳 水丑 火午 金午 月午日子 金卯火戌 限巳歲亥 限卯歲子 限辰歲巳 限巳歲辰 限未歲卯 限巳歲子土巳
""".split()
LODGES={11:'金柳',12:'日鬼月鬼',85:'月畢',86:'水壁',87:'火鬼',88:'金亢',89:'月柳日星',90:'金昴火婁'}


def build(pos,day,gender,major,tai,lodges,speed):
    groups={}
    for k,v in pos.items():
        groups.setdefault(v+'宮',[]).append(lookup.FULL[k])
    chart=dict(盤別='個人本命',命宮='子宮',晝夜=day,落星=groups,config=dict(natal_gender=gender),
               星曜宿度={lookup.FULL[k]:{'宿':v} for k,v in lodges.items()},遲留逆伏=speed)
    seg=dict(major_limit=major,tai_sui_branch=tai,precision='instant')
    return chart,seg


def normal(i):
    branches,day,gender,major,tai=CASES[i]
    stars='日月金木水火土羅計氣孛'
    return build(dict(zip(stars,branches)),day,gender,major,tai,
                 dict(zip(stars,'星畢昴翼壁婁房尾井胃柳')),
                 '水星順行、金星逆行、火星順行、木星順行、土星順行')


def pairs(text):
    return dict(zip(text[::2],text[1::2]))


def probe(n,negative=False):
    spec=PROBES[n-1]
    pos=pairs(spec)
    lodges=pairs(LODGES.get(n,''))
    day='夜' if n in (12,26,36,46,83,90) else '晝'
    gender='男' if n==46 else '女'
    speed={81:'金星逆行、火星順行',82:'水星留、火星順行',86:'水星順行',87:'火星伏逆'}.get(n)
    major,tai=pos.pop('限',None),pos.pop('歲',None)
    if n==75:
        pos=dict(zip('日月金木水火土羅計氣孛','午巳酉辰戌巳申丑未卯亥'))
    if negative:
        if n>=91:
            major='子'
        elif n in (81,82):
            speed='金星順行、水星順行、火星逆行'
        elif lodges:
            lodges[next(iter(lodges))]='井'
        elif n==75:
            pos['日']='子'
        else:
            pos[spec[0]]='寅' if spec[1]!='寅' else '辰'
    chart,seg=build(pos or {'木':'午'},day,gender,major,tai,lodges,speed)
    if n in (21,30):
        chart['命宮']='巳宮'
    if n==15:
        chart['命宮']='亥宮'
    if n in (64,65):
        chart['命度主']='軫水' if n==64 else '亢金'
    if n in (31,32):
        chart['config']['natal_benefics']=['金星']
    if n==82:
        chart['命主']='火星'
        chart['config'].update(natal_ect={'水星':78,'火星':72},natal_sha_stars=['水星'])
    if n==84:
        chart['config']['solar_month_branch']='午'
    return chart,seg


def outcome(rule,case):
    chart,seg=case
    return rules.evaluate(rule,rules.context(chart,lookup.plan(chart),seg))


def contrasts():
    """固定原有正例，保留容易誤用的線索，只變更限定條件。另作缺欄對照。"""
    for n,field,value in [(12,'晝夜','晝'), (64,'命度主','角木'), (65,'命度主','角木'),
                          (77,'命宮','寅宮')]:
        chart,seg=probe(n)
        missing=chart.copy()
        missing.pop(field)
        yield n,field,(chart,seg),(dict(chart,**{field:value}),seg),(missing,seg)
    for n,field,value in [(31,'natal_benefics',['木星']), (32,'natal_benefics',['太陽']),
                          (82,'natal_ect',{'火星':78,'水星':72}), (84,'solar_month_branch','子')]:
        chart,seg=probe(n)
        if n==31:
            chart['身宮']='丑宮'
        cfg=chart['config'].copy()
        cfg.pop(field)
        alt=dict(chart,config=dict(cfg,**{field:value}))
        yield n,field,(chart,seg),(alt,seg),(dict(chart,config=cfg),seg)
    chart,seg=probe(15)
    # 保持財帛宮有日，只換財帛支的陰陽。刪去命宮時無法確認宮職。
    alt=dict(chart,命宮='子宮',落星={'亥宮':['太陽']})
    yield 15,'財帛陽宮',(chart,seg),(alt,seg),(dict(chart,命宮=None),seg)
    chart,seg=probe(81)
    yield 81,'火金同宮',(chart,seg),(dict(chart,落星={'午宮':['金星'],'申宮':['火星']}),seg),(
        dict(chart,落星={'午宮':['金星']}),seg)
    chart,seg=probe(96)
    # 兩盤都只核此時點，原守在他宮。對照流土落他宮及完全缺樣。
    chart['落星']={'申宮':['土星']}
    point=dict(coverage={'各星採樣數':{'土星':1}},sampled_stars=['土星'],
               transit_sample_ids=['t'],observations=[dict(id='t',positions={'土星':'亥'})])
    hit=dict(point,observations=[dict(id='t',positions={'土星':'巳'})])
    yield 96,'同段流土',(chart,dict(seg,**hit)),(chart,dict(seg,**point)),(chart,seg)


def contrast_report(catalog):
    """三組使用同一條號，不以規則自己的條件樹生成期望答案。"""
    rows=[]
    for n,field,positive,negative,missing in contrasts():
        rule=catalog[23+n]
        states=[outcome(rule,case)['pool'] for case in (positive,negative,missing)]
        rows.append(dict(條號=rule['rule_id'],限定=field,成立=states[0],不符=states[1],缺欄=states[2]))
    return rows


def report():
    rows=rules.catalog()[24:]
    assert len(rows)==len(PROBES)==96
    groups=defaultdict(list)
    contexts=[]
    for i in range(len(CASES)):
        chart,seg=normal(i)
        contexts.append(rules.context(chart,lookup.plan(chart),seg))
    errors=[]
    for i,r in enumerate(rows,1):
        assert r['rule_id']==f'B2-{i:02}'
        groups[r['event_domain'][0]].append(r)
        if outcome(r,probe(i))['pool'] not in ('specific_matches','method_references') or outcome(r,probe(i,True))['pool']!='excluded':
            errors.append(r['rule_id'])
    def measure(items):
        outcomes=[rules.evaluate(r,c) for c in contexts for r in items]
        unresolved = sum(v['pool']=='withheld' for v in outcomes)
        return dict(正常組合=len(outcomes),未決=unresolved,可求值停擴=not outcomes or 5*unresolved>2*len(outcomes),
                    未決條號=sorted({v['rule_id'] for v in outcomes if v['pool']=='withheld'}),
                    排除=sum(v['pool']=='excluded' for v in outcomes),
                    局部命中=sum(v['pool']=='specific_matches' for v in outcomes),
                    查法命中=sum(v['pool']=='method_references' for v in outcomes),
                    建模深度=pilot.modeling_depth(items))
    return dict(新增=measure(rows),累計深度=pilot.modeling_depth(rules.catalog()),
                分域={k:measure(v) for k,v in groups.items()},正反例失敗=errors,
                限定條件對照=contrast_report(rules.catalog()))


if __name__=='__main__':
    print(json.dumps(report(),ensure_ascii=False,indent=2))
