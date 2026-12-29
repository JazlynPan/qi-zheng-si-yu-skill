from copy import deepcopy
import pytest
from test_r83_career import chart, move, cli, segment, lookup
import topic_structure as ts


def inspect(chart, *segments):
    return ts.build(chart,lookup.plan(chart),[dict(segments=segments)],'wealth')['財田結構']


@pytest.mark.parametrize('fire,water,mutual',[
    ('申','戌',True), ('申','丑',False), ('丑',None,False), ('申',None,None),
    (None,'戌',None), (None,None,None)])
def test_two_placements_are_independent(chart,fire,water,mutual):
    move(chart,'火星',fire)
    move(chart,'水星',water)
    r=inspect(chart)
    m,h=r['宮位事實'].values()
    assert (m['本宮']['支'],h['本宮']['支'])==('戌','申')
    assert r['分書條件']['兩主互到'] is mutual
    assert r['分書條件']['財主相對田主角色']=='仇'
    assert '次弱' in r['分書條件']['宮強分讀']['三辰通載']
    assert '近強' in r['分書條件']['宮強分讀']['三辰通載']
    if not water:
        assert r['結構對照']['田宅']['狀態']=='待核'


def test_role_motion_and_branch_uncertainty(chart):
    chart['遲留逆伏']='水星遲 火星遲'
    r=inspect(chart)
    statuses=r['分書條件']['宮主分查']
    assert statuses['財帛']['行度另核'] is True
    assert statuses['田宅']['行度另核'] is False
    chart['boundary_warning']=['壓界']
    assert all(i['狀態']=='待核' for i in inspect(chart)['結構對照'].values())
    chart.pop('命宮')
    assert inspect(chart)['分書條件']['兩主互到'] is None


def test_time_facts_cannot_replace_natal(chart):
    source=deepcopy(chart)
    r=inspect(chart)
    other=inspect(chart,segment())
    for name in ('財帛','田宅'):
        assert other['分段引動'][name][0]['交會'][0]['部位']==[name+'宮']
    assert r['結構對照']==other['結構對照']
    assert r['宮位事實']==other['宮位事實']
    assert chart==source


def test_cli_combined_preserves_all_domains(chart):
    combined=cli(chart,'--plan','--structure','all')
    for selection,key in [('career','事業結構'),('marriage','夫妻結構'),('wealth','財田結構')]:
        single=cli(chart,'--plan','--structure',selection)
        assert combined.pop(key)==single[key]
    assert combined==cli(chart,'--plan')
