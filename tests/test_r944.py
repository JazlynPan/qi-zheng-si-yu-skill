"""R94.4 同盤單變因與負對照。幾何注入只測路由，不作天文精度資料。"""
from copy import deepcopy
import subprocess
import sys

import pytest
from test_r91_year_comparison import SCRIPTS, cli, lookup, move, original, window
from tools import r94_matrix as matrix
import palace_routes as pr

ab, ps = pr.ab, pr.ps


def simulated(*, contact_year=None, change_position=False, branch='午', anchor='太陽',
              clock='civil', wrong=None, gap=False):
    chart = original()
    move(chart, anchor, branch)
    facts = lookup.plan(chart)
    years = []
    for year in range(2025, 2030):
        pos = '未' if change_position and year == 2025 else branch
        seg = window(year, small='丑', major='辰', tai='子', point=pos, star='月孛', mode=clock)
        sample = seg['observations'][0]['positions']
        for star in set(ps.TRANSIT_STARS) - {'月孛', '火星'}:
            sample[star] = '卯'
            seg['coverage']['各星採樣數'][star] = 1
        seg['sampled_stars'] = sorted(sample)
        years.append(dict(年份=year, segments=[seg]))
    events = []
    if contact_year:
        stamp = f'{contact_year}-03-02T03:00:00Z'
        ref = dict(分段序號=contact_year-2024, 年=contact_year, 情境=clock, 大限='辰',
                   小限='丑', 太歲='子', 四動=ps.t.year_moves('子').get(branch))
        ref.update(wrong or {})
        events.append(dict(原星=anchor, 流曜='月孛', 支=branch, 時窗UTC=[stamp, stamp], 來源=[ref, ref]))
    h = dict(口徑待核={}, 大限頂度=[], 同經彙整=dict(時窗=events), 四餘連續求根=dict(啟用=True),
             可核本命黃經={} if gap else dict.fromkeys(ps.STARS, 0))
    q = ab.yc.build(chart, facts, years, 'all', h)
    a = ab.build(chart, facts, years, q, h)
    before = deepcopy((chart, years, q, h, a))
    out = pr.build(chart, facts, years, q, h, a)
    assert (chart, years, q, h, a) == before
    return out['各宮']


def details(out, name='官祿', mode='civil'):
    return out[name]['各年界'][mode]


def hits(out, name='官祿', mode='civil'):
    return [h for r in details(out, name, mode)['逐年'] for p in r['逐點'] for h in p['同經']]


def test_one_transit_position_only():
    # 只改第一年流孛由午到未。官祿三合失去原流同支，兩支都在夫妻、田宅路由外。
    first, second = simulated(), simulated(change_position=True)
    a, b = (details(x)['逐年'] for x in (first, second))
    assert a[1:] == b[1:]
    for r, expected in ((a[0], True), (b[0], False)):
        p = next(p for p in r['逐點'] if p['支']=='午')
        assert p['部位'] == ['三合'] and p['四動']=='沖'
        assert ('原流同支' in p['引動']) == expected
    for name in ('夫妻', '田宅'):
        assert first[name] == second[name]


def test_one_event_year_only():
    # 五年原支證據相同。只平移交會年份與其所屬段號，無關宮位整份輸出相等。
    a, b = simulated(contact_year=2025), simulated(contact_year=2028)
    for out, year in ((a, 2025), (b, 2028)):
        study = details(out)
        assert study['分層']['原路早篩'][0] == list(range(2025, 2030))
        assert study['分層']['新路全窗'][0] == [year]
        e, = hits(out)
        assert e['輕重']=='輕' and e['新增'] and not e['關會兼四動']
        assert e['精修項']==['同經']
    for name in ('夫妻', '田宅'):
        assert a[name] == b[name]


@pytest.mark.parametrize('branch,labels', [
    ('卯', ['宮主落點']), ('寅', ['本宮','宮主落點']),
    ('申', ['宮主落點','對照']), ('戌', ['宮主落點','三合'])])
def test_lord_is_anchor_once_even_if_paths_overlap(branch, labels):
    out = simulated(contact_year=2026, branch=branch, anchor='木星')
    e, = hits(out)
    assert e['直接交會'] and e['路徑']=='宮主直接交會'
    assert e['輕重']=='強' and '命主' in e['關會']
    assert out['官祿']['路由']['各支'][branch] == labels
    assert e['關會兼四動'] == (branch == '申')


def test_same_branch_other_anchor_not_direct_and_lone_bo_is_not_promoted():
    out = simulated(contact_year=2026, branch='申', anchor='太陽')
    e, = hits(out, '夫妻')
    assert not e['直接交會'] and e['旁證'] and not e['精修項'] and e['局部方向']=='待核'
    assert '夫妻單孛旁證' in e['保留']
    assert hits(out)[0]['精修項'] == ['同經']


def test_lookup_order_unknown_is_not_empty():
    house = dict(本宮=dict(支='辰', 空宮=False), 宮主=dict(星='金星', 落支='午'))
    for status, order in [(False, ['本宮','對照','三合']), (True, ['對照','三合']), (None, [])]:
        house['本宮']['空宮'] = status
        out = pr.routes(house)
        assert out['守照查序']==order and '辰' in out['各支']
    masters = dict(命主='火星', 身主=None, 大限主='火星', 小限主='土星')
    assert pr.grade(masters,'水星','填')['輕重']=='待核'
    assert pr.grade(masters,'火星','填')['關會']==['命主','大限主']
    assert not pr.grade(masters,'火星',None)['關會兼四動']


@pytest.mark.parametrize('wrong',[{'分段序號':2},{'年':2026},{'情境':'lichun'},
                                 {'四動':'填'},{'太歲':'丑'},{'小限':'卯'},{'大限':'戌'}])
def test_no_borrowed_source(wrong):
    assert not hits(simulated(contact_year=2025, wrong=wrong))


def test_half_open_and_unobserved():
    seg = window(2025)
    ref = dict(年=2025, 分段序號=1, 情境='civil')
    def indexed(stamp):
        h = dict(同經彙整=dict(時窗=[dict(時窗UTC=[stamp, stamp], 來源=[ref])]))
        return pr.index_hits([dict(年份=2025, segments=[seg])], h)[1]
    assert indexed(seg['start_utc']) and not indexed(seg['end_utc'])
    event = dict(原星='太陽', 流曜='火星', 支='午')
    assert not list(pr.at_point(dict(有效採樣星=[]), dict(原守=['太陽'],支='午'), [(event,ref)]))
    out = simulated(contact_year=2025, gap=True)
    assert details(out)['分層'] is None and '本命黃經未齊' in details(out)['待核']


def test_no_stacking_or_cross_year_convention():
    out = simulated(contact_year=2025, clock='civil+lichun')
    assert details(out) == details(out, mode='lichun')
    p = dict(引動=['太歲'], 大限頂度=[{}], 同經=[dict(精修項=['同經'])])
    q = dict(引動=['小限'], 大限頂度=[], 同經=[])
    assert pr.signatures(dict(逐點=[p,q])) == {frozenset(a) for a in [
        ('太歲',), ('太歲','大限頂度'), ('太歲','同經'), ('小限',)]}


def test_cli_independent_and_old_output_unchanged():
    pytest.importorskip('astronomy')
    c = ab.natal.build(next(matrix.m.inputs())[1])
    args = ['--scan-years','1953:1953','--structure','all','--boundary-detail',
            '--compare-years','--local-ephemeris','--refine-years','--annual-balance']
    trial = cli(c,*args,'--route-study')
    out = trial.pop('宮位路由研究')
    assert trial == cli(c,*args)
    assert set(out['各宮'])==set(matrix.m.DOMAINS)
    assert not details(out['各宮'],mode='lichun')['待核']


def test_requires_annual():
    p = subprocess.run([sys.executable,str(SCRIPTS/'chart_lookup.py'),'--route-study'],
                       input='{}',capture_output=True,text=True)
    assert p.returncode==2 and '--annual-balance' in p.stderr


def test_early_scope_drops_valid_nondominated_year():
    # 先篩只剩甲年。乙年有太歲兼同經，但不能把同經當大限補上，兩者保持不可比。
    def point(parts, exact=False):
        return dict(引動=parts, 大限頂度=[], 同經=[dict(精修項=['同經'])] if exact else [])
    one = pr.signatures(dict(逐點=[point(['大限','太歲'])]))
    two = pr.signatures(dict(逐點=[point(['太歲'], True)]))
    assert pr.yc.strata({2025:one, 2026:{frozenset(['太歲'])}})==[[2025],[2026]]
    assert pr.yc.strata({2025:one, 2026:two})==[[2025,2026]]


def test_true_master_requires_correct_move_even_if_old_layer_saw_it():
    out = simulated(contact_year=2025, branch='申', anchor='木星', wrong={'四動':'填'})
    study = details(out)
    assert not hits(out)
    p = next(p for p in study['逐年'][0]['逐點'] if p['支']=='申')
    assert p['四動']=='吊' and p['四動所及']['木星']['關會兼四動']
    assert study['逐年'][0]['年度方向']=='待核'


def test_recheck_does_not_mix_branches_or_multiply_duplicates():
    out = simulated(contact_year=2025, branch='卯', anchor='木星')
    assert len(hits(out))==1 and not hits(out,'田宅')
    study = details(out)
    for key, layers in study['分層'].items():
        years = [n for layer in layers for n in layer]
        expected = study['A2'] if key.endswith('早篩') else list(range(2025,2030))
        assert sorted(years) == sorted(expected)
