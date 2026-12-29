"""十二宮共用計算只處理可定位的事實，不能把官祿條文當通則。"""
from copy import deepcopy
import pytest
from test_r835 import construct, WITNESSES, cs

ps=cs.ps


@pytest.mark.parametrize('args',WITNESSES)
def test_twelve_independent_houses(args):
    c=construct(*args)
    ctx=ps.rc.context(c,ps.lookup.plan(c))
    snapshot=deepcopy(ctx)
    houses=[ps.house(ctx,name) for name in ps.routes.HOUSES]
    cycle='子丑寅卯辰巳午未申酉戌亥'
    expected=[cycle[(cycle.index(args[0])-i)%12] for i in range(12)]
    assert [h['本宮']['支'] for h in houses]==expected
    for i,h in enumerate(houses):
        assert sorted(h['本宮']['原守'])==sorted(c['落星'].get(expected[i]+'宮',[]))
        assert h['宮主']['星']==ps.palace_lord(expected[i])
        if i!=9:
            assert all("'"+key+"'" not in str(h) for key in ['援星','受制','行限'])
    assert ctx==snapshot
    assert ps.house(dict(ctx,life=None),'財帛') is None
    with pytest.raises(ValueError):
        ps.house(ctx,'未知宮')


def test_no_reference_sharing():
    c=construct(*WITNESSES[0])
    ctx=ps.rc.context(c,ps.lookup.plan(c))
    a=ps.house(ctx,'夫妻')
    b=ps.house(ctx,'夫妻')
    a['宮主']['相對星表'].clear()
    assert b['宮主']['相對星表']==ps.roles()[b['宮主']['星']]
