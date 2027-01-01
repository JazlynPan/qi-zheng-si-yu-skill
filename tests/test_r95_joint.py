"""合成反例，無實盤檔案。"""
from copy import deepcopy

import pytest

from tools import r95_joint as j


def event(status='待核', role='用', visitor='火星', original='待核', flow='待核'):
    flags = ['非直接恩難或度主未核'] if flow == '待核' else []
    return dict(局部方向=status, 原守分句=original, 流年分句=flow,
                角色={'題宮主':role, '命主':'仇', '限度主':None}, 保留=flags,
                交會=dict(原星='木星', 流曜=visitor), 精修項=['同經'])


def point(key, *hits):
    return dict(引動=[key], 同經=list(hits), 大限頂度=[], 部位=['本宮'], 分段=1)


def rows(*hits):
    return {i:dict(年份=i, 逐點=[point('小限', *hits) if i == 0 else point('大限')], 缺項=[])
            for i in range(5)}


def test_separate_limits_in_both_stages_and_restore_tail():
    base = [[0,1],[3],[2,4]]
    orders = {j.BASE:base, 'A2':[[1],[0,3],[2,4]]}
    # 若精修重新讓大限取代小限，0 會再次被壓回第二層。
    assert j.candidate(orders, rows(event())) == base
    assert j.candidate(orders, rows()) == base
    data = rows(event())
    data[0]['逐點'][0]['大限頂度'] = [True]
    data[0]['逐點'][0]['引動'] = ['大限']
    assert j.candidate(orders, data) == [[0],[1],[3],[2,4]]


@pytest.mark.parametrize('status', ['相持','吉','兇','待核'])
def test_only_local_pending_withdrawn(status):
    data = rows(event(status))
    data[1]['逐點'][0]['引動'] = ['小限']
    base = [[0,1],[2,3,4]]
    expected = base if status == '待核' else [[0],[1],[2,3,4]]
    assert j.candidate({j.BASE:base},data) == expected


def test_missing_witness_not_a_negative():
    data = rows()
    data[0]['逐點'] = []
    with pytest.raises(ValueError, match='缺少'):
        j.candidate({j.BASE:[[0],[1,2,3,4]]}, data)


@pytest.mark.parametrize('lord,role,visitor,tag', [
    ('木星','用','火星','非直接恩難'),
    ('火星','仇','水星','非直接恩難'),
    ('太陽','次恩','金星','非直接恩難'),
    ('木星',None,'紫氣','原表未列關係'),
    ('太陰',None,'太陰','本主無自身角色'),
    ('金星',None,None,'工程缺欄'),
    (None,None,'木星','工程缺欄'),
    ('木星',None,'火星','角色映射待查'),
])
def test_missing_vs_known_role(lord, role, visitor, tag):
    assert j.classify(event(role=role, visitor=visitor), lord) == [tag]


def test_conflict_is_independent_of_incomplete_data():
    hit = event('待核','恩','木星','兇','吉')
    hit['保留'] = ['命宮、題宮或限度喜忌相反']
    assert set(j.classify(hit,'火星')) == {'跨主喜忌衝突','原流相抵'}
    hit['原守分句'] = '吉'
    assert j.classify(hit,'火星') == ['跨主喜忌衝突']


def test_count_conflicts_without_double_counting_cases():
    a = dict(舊首層=True, 方向='待核', 標記=['原流相抵','跨主喜忌衝突'])
    b = dict(舊首層=True, 方向='相持', 標記=['原流相抵'])
    d = j.distribution([[a,a,b],[dict(a,舊首層=False)]], '舊首層')
    assert d['待核合計'] == d['原流相抵'] == dict(組數=1,筆數=2)
    assert d['相持仍參與'] == dict(組數=1,筆數=1)
    assert d['工程缺欄']['筆數'] == 0


def test_remove_one_restore_one_no_mutation():
    base = [[0,1],[2,3,4]]
    orders = {j.BASE:base, 'A2':base}
    data = rows(event())
    data[1]['逐點'][0]['引動'] = ['小限','原流同支']
    original = deepcopy(data)
    assert j.toggle(orders,data,0,0,0,False) == [[1],[0],[2,3,4]]
    assert j.toggle(orders,data,0,0,0,True) == base
    assert data == original
    _, trace = j.inspect_case(orders, list(data.values()), {'宮主':{'星':'木星'}, '星位缺項':[]})
    assert trace[0]['單撤'][0] == [1] and trace[0]['單復'][0] == [0,1]
    assert trace[0]['標記'] == ['非直接恩難']
    data[0]['逐點'][0]['同經'].append(event())
    assert j.toggle(orders,data,0,0,0,False) == base
    for hit in data[0]['逐點'][0]['同經']:
        hit['精修項'] = []
    _, trace = j.inspect_case(orders, list(data.values()), {'宮主':{'星':'木星'}})
    assert not trace


def test_structural_controls_do_not_use_outcomes():
    sample = {('synthetic','田宅'):({k:[[0,1],[2,3,4]] for k in j.METHODS},[])}
    result = j.structural(sample)
    assert '指標' not in result
    rows_by_name = result['結構']
    assert rows_by_name[j.JOINT]['均勻單抽落入'] == .4
    assert rows_by_name[j.JOINT]['固定第三年在內'] == 0
    assert rows_by_name['固定第三年']['首層均寬'] == 1
    assert rows_by_name['均勻隨機']['首層均寬'] == 5
