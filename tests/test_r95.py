"""只用合成例。逐項撤證、控制組與核分隔離。"""
from copy import deepcopy
from itertools import permutations

import pytest

from tools import r95_ablate as r


def event(strength='強', direction='吉', secondary=False):
    flags = ['同經', '關會四主之一'] if strength == '強' else ['同經']
    return dict(輕重=strength, 局部方向=direction, 關會兼四動=strength == '強',
                精修項=[] if secondary else flags)


def year(*hits):
    return dict(缺項=[], 逐點=[dict(引動=['小限', '太歲'], 同經=hits, 四動='吊', 大限頂度=[])])


def test_gates_do_not_assemble_different_points():
    row = year(event())
    other = deepcopy(row['逐點'][0])
    row['逐點'][0]['四動'] = None
    other['同經'] = [event('輕'), event(secondary=True)]
    row['逐點'].append(other)
    assert not r.admit(row, dict(缺項=[], 引動=[]))


def test_independent_gate_and_missing_data():
    old = dict(缺項=[], 引動=[])
    assert r.admit(year(event()), old) == {'關會兼四動'}
    old['缺項'].append('缺樣')
    assert not r.admit(year(event()), old)


@pytest.mark.parametrize('bad', [{}, {'保留':['缺項']}, {'四動':'沖'},
                                {'局部方向':'相持'}, {'空支獨立引動候選':False}])
def test_empty_limit_gate(bad):
    hit = dict(路徑='流曜入限度', 空支獨立引動候選=True, 四動='填', 保留=[], 局部方向='兇')
    hit.update(bad)
    assert bool(r.admit(year(), dict(缺項=[], 引動=[hit]))) == (not bad)


@pytest.mark.parametrize('mode', ['去同經歲動聯合', '去輕同經', '去待核同經', '去同經', '去精修'])
def test_masks_preserve_original(mode):
    row = year(event('輕','待核'))
    before = deepcopy(row)
    results = r.masked(row, mode)
    assert frozenset(['小限','太歲']) in results
    assert not any({'同經','太歲'} <= s for s in results)
    assert any('同經' in s for s in results) == (mode == '去同經歲動聯合')
    assert row == before
    assert r.masked(row, '保留') == r.route.signatures(row)


def test_not_cumulative():
    row = year(event('輕'), event('強','待核'))
    row['逐點'][0]['大限頂度'] = [True]
    assert any('關會四主之一' in s for s in r.masked(row, '去輕同經'))
    assert not any('關會四主之一' in s for s in r.masked(row, '去待核同經'))
    assert not any({'同經', '大限頂度'} <= s for s in r.masked(row, '保留'))
    assert not any('大限頂度' in s for s in r.masked(row, '去頂度'))


def test_widen_and_equal_width_control():
    a2 = [[0, 2], [1, 3], [4]]
    first = r.extend(a2, [2, 4])
    assert first == [[0, 2, 4], [1, 3]]
    orders = {'A2':a2, **{'補'+k:first for k in r.GATES}}
    scores = r.controls(orders, list(range(5)), 4)
    control = scores['等寬關會兼四動']
    assert control['首層寬'] == 3
    assert control['含真'] == pytest.approx(1/3)
    assert control['top1'] == pytest.approx(1/9)
    orders.update({k:a2 for k in r.FROZEN})
    record = dict(匿名編號='X', 真年=4, 題域='財帛', 候選窗=list(range(5)), 真年窗位索引_0起=4,
                  完整並列名次={k:r.lock.ranks(a2,list(range(5))) for k in r.FROZEN})
    result = r.summarize({'X':('財帛', orders)}, [record])
    assert result['指標']['等寬關會兼四動']['回收'] == pytest.approx(1/3)


def test_uniform_third_and_ties():
    years = list(range(5))
    uniform = r.average([r.metrics([years], t) for t in years])
    assert [uniform[k] for k in ('top1','top2','鄰年','MAE')] == pytest.approx([.2,.4,.52,1.6])
    third = r.average([r.metrics([[2], [0,1,3,4]], t) for t in years])
    assert [third[k] for k in ('top1','鄰年','MAE')] == pytest.approx([.2,.6,1.2])
    assert r.metrics([[0],[1,2,3],[4]], 3)['MRR'] == pytest.approx((1/2+1/3+1/4)/3)


@pytest.mark.parametrize('metric', ['top1','MRR','鄰年'])
def test_conditional_dp(metric):
    targets = [0, 0, 3, 4]
    layers = [[[i], sorted(set(range(5))-{i})] for i in (0,1,3,2)]
    panel = [('宮', {'k':l}, t) for l,t in zip(layers,targets)]
    panel.append(('另一宮', {'k':layers[0]}, 1))
    def calc(seq):
        return sum(r.metrics(l, n)[metric] for l,n in zip(layers,seq))
    ref = set(permutations(targets))
    result = r.sensitivity(panel, 'k', metric)
    assert result['指派數'] == len(ref) == 12
    assert result['單尾'] == pytest.approx(sum(round(calc(i), 9) >= round(calc(targets),9)
                                            for i in ref)/len(ref))


def test_fail_closed():
    with pytest.raises(ValueError, match='SHA-256'):
        r.replay(b'{}', b'{}')
    with pytest.raises(ValueError, match='未完整'):
        r.experiments({'未列入段':[1]}, {}, [])
    with pytest.raises(ValueError, match='對齊'):
        r.summarize({}, [{'匿名編號':'other'}])


def test_independent_does_not_erase_major():
    group = {0:{frozenset(['大限'])}, 1:{frozenset(['小限'])}, 2:{frozenset()}}
    assert r.strata(group) == [[0], [1], [2]]
    assert r.independent_limits(group) == [[0,1],[2]]


def test_known_months_and_fixed_placebo():
    panel = [('宮', {'A2':[[2]],'新路早篩':[[0,4]]}, i) for i in range(5)]
    records = [{'真月':m} for m in (1,3,3,None,7)]
    stats = r.month_check(panel, records)
    assert stats['案數'] == 4
    assert stats['真年窗位'] > 0
    assert stats['固定第三年'] == pytest.approx(-stats['真年窗位'])
    assert stats['A2'] == stats['固定第三年'] == stats['新路早篩']


def test_complete_synthetic_replay():
    years = list(range(5))
    orders = {k:[years] for k in (*r.FROZEN, *('補'+k for k in r.GATES))}
    scores = [{'匿名編號':str(n),'真年':n,'題域':'官祿','候選窗':years,'真年窗位索引_0起':n,
               '完整並列名次':{k:r.lock.ranks([years],years) for k in r.FROZEN}} for n in years]
    cases = {str(n):('官祿',orders) for n in years}
    report = r.summarize(cases,scores)
    assert report['月份檢查']['案數'] == 0
    assert report['指標']['A2']['top1'] == .2
    scores[0]['完整並列名次']['原路早篩'] = []
    with pytest.raises(ValueError, match='排名不符'):
        r.summarize(cases,scores)
