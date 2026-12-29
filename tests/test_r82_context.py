"""獨立手列原文邊界。測盤不從條件樹或批次測盤生成。"""
import json
import subprocess
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
sys.path.insert(0, str(ROOT/'qi-zheng-si-yu/scripts'))
import chart_lookup
import rule_conditions as rules


def natal(placements, **fields):
    return dict(盤別='個人本命', 命宮='子宮', 落星=placements, **fields)


def evaluate(number, chart, segment=None):
    rule = next(r for r in rules.catalog() if r['rule_id']==f'B2-{number:02}')
    ctx = rules.context(chart, chart_lookup.plan(chart), segment)
    return rules.evaluate(rule, ctx)


def mercury(**overrides):
    fields = dict(命主='火星', 遲留逆伏='火星順行、水星留',
                  config=dict(natal_ect={'水星':78,'火星':72},natal_sha_stars=['水星']))
    fields.update(overrides)
    return natal({'午宮':['火星','水星']}, **fields)


def summer(month):
    return natal({'午宮':['土星','太陽'],'丑宮':['水星'],'酉宮':['月孛']},
                 晝夜='晝',config={'solar_month_branch':month})


def test_lodge_and_night():
    chart = natal({'子宮':['太陽','太陰']},晝夜='夜',星曜宿度={'太陽':{'宿':'鬼'},'太陰':{'宿':'鬼'}})
    assert evaluate(12,chart)['pool']=='specific_matches'
    assert evaluate(12,dict(chart,晝夜='晝'))['pool']=='excluded'
    assert evaluate(12,dict(chart,晝夜=None))['pool']=='withheld'
    chart['星曜宿度']['太陽']['宿']='翼'
    assert evaluate(12,chart)['pool']=='excluded'


def test_office_not_any_conjunction():
    chart = natal({'卯宮':['土星','木星']},晝夜='晝')
    assert evaluate(77,chart)['pool']=='specific_matches'
    assert evaluate(77,dict(chart,命宮='寅宮'))['pool']=='excluded'
    assert evaluate(77,dict(chart,命宮=None))['pool']=='withheld'


def test_venus_condition_and_exception():
    chart = natal({'午宮':['火星','金星']},遲留逆伏='金星逆行、火星順行')
    assert evaluate(81,chart)['pool']=='specific_matches'
    chart['落星']={'午宮':['金星'],'申宮':['火星']}
    assert evaluate(81,chart)['pool']=='excluded'
    for branch in '辰酉':
        chart['落星']={branch+'宮':['火星','金星']}
        result=evaluate(81,chart)
        assert any('入垣' in e['依據'] for e in result['受限分句'])
        assert result['withheld_clauses']


def test_mercury_roles_and_order():
    chart=mercury()
    assert evaluate(82,chart)['pool']=='specific_matches'
    assert evaluate(82,dict(chart,命主='金星'))['pool']=='excluded'
    assert evaluate(82,dict(chart,落星={'午宮':['水星'],'申宮':['火星']}))['pool']=='excluded'
    assert evaluate(82,dict(chart,命主=None))['pool']=='withheld'
    chart['config'].pop('natal_ect')
    assert evaluate(82,chart)['pool']=='withheld'
    chart['config']['natal_ect']={'水星':72,'火星':78}
    assert evaluate(82,chart)['pool']=='excluded'
    chart['config']['natal_ect']={'水星':1,'火星':359}
    assert evaluate(82,chart)['pool']=='specific_matches'
    chart['config']['natal_ect']={'水星':1,'火星':1}
    assert evaluate(82,chart)['pool']=='withheld'


def test_summer_is_required():
    assert evaluate(84,summer('午'))['pool']=='specific_matches'
    assert evaluate(84,summer('子'))['pool']=='excluded'
    assert evaluate(84,summer(None))['pool']=='withheld'
    chart=summer('巳')
    chart['落星']={'午宮':['土星','太陽'],'寅宮':['水星'],'酉宮':['月孛']}
    assert evaluate(84,chart)['受限分句']


def test_case_only():
    seg=dict(major_limit='未',tai_sui_branch='卯',precision='instant')
    assert evaluate(95,natal({'子宮':['金星']}),seg)['pool']=='method_references'


def test_saturn_in_same_segment():
    seg=dict(major_limit='巳',precision='instant')
    chart=natal({'未宮':['土星']})
    assert evaluate(96,chart,seg)['pool']=='withheld'
    assert evaluate(96,natal({'巳宮':['土星']}),seg)['pool']=='specific_matches'
    seg.update(coverage={'各星採樣數':{'土星':1}},sampled_stars=['土星'],
               transit_sample_ids=['t'],observations=[dict(id='t',positions={'土星':'巳'})])
    assert evaluate(96,chart,seg)['pool']=='specific_matches'
    seg['transit_sample_ids']=['other']
    assert evaluate(96,chart,seg)['pool']=='withheld'
    seg['transit_sample_ids']=['t']
    seg['observations'][0]['positions']['土星']='亥'
    assert evaluate(96,chart,seg)['pool']=='excluded'
    seg['conflict']=['版本衝突']
    assert evaluate(96,chart,seg)['pool']=='withheld'


def test_roles_do_not_follow_from_coincidence():
    chart=mercury()
    chart['config'].pop('natal_sha_stars')
    assert evaluate(82,chart)['pool']=='withheld'
    chart['config']['natal_sha_stars']=['金星']
    assert evaluate(82,chart)['pool']=='excluded'
    chart['config']['natal_sha_stars']=['水']
    with pytest.raises(ValueError):
        evaluate(82,chart)


def test_independent_facts_do_not_change_summer_rule():
    chart=summer('未')
    outcome=evaluate(84,chart)
    chart['年干']='甲'
    chart['年支']='辰'
    chart['落星']['丑宮'].append('金星')
    assert evaluate(84,chart)==outcome
    chart['落星'].pop('酉宮')
    assert evaluate(84,chart)['pool']=='withheld'


def test_no_assumed_benefics():
    chart=natal({'卯宮':['太陰','木星','太陽'],'亥宮':['金星']},身宮='亥宮')
    for number in (31,32):
        assert evaluate(number,chart)['pool']=='withheld'
    chart['config']={'natal_benefics':['金星']}
    assert evaluate(31,chart)['pool']=='specific_matches'
    assert evaluate(32,chart)['pool']=='excluded'
    chart.pop('身宮')
    assert evaluate(31,chart)['pool']=='withheld'
    chart['落星']={'卯宮':['太陽'],'子宮':['金星']}
    assert evaluate(32,chart)['pool']=='specific_matches'


def test_role_is_a_hint_not_a_husband_star_definition():
    chart=natal({'子宮':['太陽']},config={'natal_gender':'女'})
    def hint():
        return evaluate(10,chart)['review_signals'][0]['result']
    assert hint() is False
    # 子命的夫妻宮為午，由太陽所主，太陽守命，並不在兩個陷宮。
    chart['命宮']='丑宮'
    chart['落星']={'丑宮':['太陽']}
    assert hint()=='Unknown'
    chart['落星']={'丑宮':['太陽'],'寅宮':['太陰']}
    assert hint() is True
    assert evaluate(10,chart)['withheld_clauses']
    chart['落星']={'丑宮':['太陽'],'卯宮':['太陰']}
    assert hint() is False


def test_audit_distinguishes_a_longer_quote_from_supported_clause(tmp_path):
    chart=natal({'辰宮':['水星']})
    src=rules.catalog()[23+35]['source']
    path=tmp_path/'chart.json'
    path.write_text(json.dumps(chart))
    draft=tmp_path/'report.md'
    cid=src['source_card_id']
    draft.write_text(f"本盤水星在辰宮。\n《{src['book']}》「水在遷移好遠遊，十宮主科甲」{cid}")
    tasks={k:'未核：合成測試' for k,_ in chart_lookup.CHECKS}
    tasks['格局']=[cid]
    result=subprocess.run([sys.executable,chart_lookup.__file__,'--audit','--chart',str(path),
                           '--draft',str(draft),'--rule-check'],text=True,input=json.dumps(tasks),
                          capture_output=True)
    assert result.returncode==0,result.stdout+result.stderr
    check=json.loads(result.stdout)['條件核對']
    assert check['僅部分對應直引數']==1
    review,=check['需核對引用用途']
    assert review['規則']=='B2-35'
    assert review['超出本條範圍']==[dict(前文='',核對分句='水在遷移好遠遊',後文='十宮主科甲')]


def test_sample_does_not_invent_day_or_property_from_match_count():
    import r82_sample as sample
    chart=natal({'辰宮':['金星','火星']},遲留逆伏='金星逆行、火星順行')
    ctx=rules.context(chart,chart_lookup.plan(chart))
    matches=[sample.entry(rules.catalog()[23+n],ctx) for n in (81,82)]
    data=dict(chart=chart,sections=[dict(topic='行度',matches=matches)])
    report=sample.render(data)
    assert '入垣' in report and '限縮「退而無力」' in report
    assert all(text not in report for text in ('晝生','夜生','晝夜','祖產','田宅'))
    data=sample.sample()
    assert '適用「晝空」' in sample.render(data)
    assert '卡號' not in sample.render(data).split('## 出處索引')[0]


def test_yang_palace_must_precede_day_and_night_split():
    chart=natal({'戌宮':['太陽']},晝夜='晝')
    chart['命宮']='亥宮'
    day=evaluate(15,chart)
    assert day['適用分句']==['晝生為福']
    assert day['withheld_clauses']
    assert evaluate(15,dict(chart,晝夜='夜'))['適用分句']==['夜為兇']
    chart.update(命宮='子宮',落星={'亥宮':['太陽']})
    assert evaluate(15,chart)['pool']=='excluded'


@pytest.mark.parametrize('branch,expected',[('卯',True),('未',True),('巳',False),('子',False)])
def test_trine_is_not_opposition(branch,expected):
    chart=natal({'亥宮':['太陰'],branch+'宮':['土星']})
    assert bool(evaluate(18,chart)['受限分句']) is expected
    assert evaluate(18,natal({'亥宮':['太陰']}))['pool']=='withheld'


@pytest.mark.parametrize('n,star,lord',[(64,'計都','軫水蚓'),(65,'火星','亢金龍')])
def test_degree_lord_cannot_be_replaced_by_life_master(n,star,lord):
    chart=natal({'巳宮':[star]},命主=lord[1])
    assert evaluate(n,chart)['pool']=='withheld'
    assert evaluate(n,dict(chart,命度主='角木蛟'))['pool']=='excluded'
    row=evaluate(n,dict(chart,命度主=lord))
    assert row['pool']=='specific_matches'
    assert '不推斷疾病' in ''.join(row['scope_notes']['output_limit'])


def test_second_house_does_not_verify_third_house_text():
    chart=natal({'亥宮':['太陰']})
    source=rules.catalog()[23+20]['source']
    loc=(source['source_card_id'],source['book'],source['pages'],source['line'])
    assert source['quote']=='月居財帛，得陰貴人財'
    other=chart_lookup.compact('在第三宮，主母壽，自身閒，兄弟和柔')
    result=rules.assess(chart,chart_lookup.plan(chart),verified=[(other,loc)])
    assert result['未建模直引數']==1
    assert not result['specific_matches']
