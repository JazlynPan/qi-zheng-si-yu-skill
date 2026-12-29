from copy import deepcopy
import pytest
from test_r83_career import chart, cli, move, lookup, inspect, segment
import topic_structure as ts


def report(chart, *segments):
    return ts.build(chart,lookup.plan(chart),[dict(segments=segments)],'marriage')['夫妻結構']


@pytest.mark.parametrize('role,case',[(None,None),('未定',None),('男','孛入妻'),('女','孛入夫')])
def test_reader_selects_original_track(chart,role,case):
    chart['config']['natal_gender']=role
    original=deepcopy(chart)
    result=report(chart)
    branch=result['分書條件']
    assert chart==original
    assert branch['七宮主']=='水星' and branch['孛在七宮']
    assert (branch['孛分句'] or {}).get('依據')==case
    if not case:
        assert not branch['分書查項']
    else:
        assert {x['依據'] for x in branch['分書查項']}==(
            {'金孛','太陰'} if role=='男' else {'女命火','日守','日拱'})
    assert '援星' not in result['出處']
    move(chart,'月孛','亥')
    unchanged=report(chart)['分書條件']
    assert unchanged['孛在七宮'] is False and unchanged['孛分句'] is None
    move(chart,'月孛',None)
    assert report(chart)['分書條件']['孛在七宮'] is None


def test_disagreement_is_not_resolved_by_voting(chart):
    chart['config']['natal_gender']='女'
    move(chart,'太陽','亥')
    result=report(chart)
    assert result['分書條件']['異說']
    assert result['出處']['日拱']['book']!=result['出處']['日守']['book']
    move(chart,'太陽','卯')
    note=report(chart)['分書條件']
    assert '異說' not in note and note['分書查項'][2]['太陽對命']=='三合'
    assert note['分書查項'][1]['太陽守命'] is False


def test_missing_and_conflict(chart):
    move(chart,'水星',None)
    assert report(chart)['結構對照']['夫妻']['狀態']=='待核'
    chart.pop('命宮')
    assert report(chart,segment())['分段引動']['夫妻'][0]['狀態']=='待核'
    assert report(chart)['分書條件']['七宮主'] is None


def test_roles_and_segments_isolated(chart):
    one=inspect(chart,segment())
    chart['config']['natal_gender']='女'
    r=ts.build(chart,lookup.plan(chart),[dict(segments=[segment()])],'all')
    assert r['事業結構']==one
    extra=r['夫妻結構']
    assert extra['分段引動']['夫妻'][0]['交會'][0]['部位']==['夫妻宮']
    assert set(extra['出處']).isdisjoint({'援星','受制','行限'})
    assert cli(chart,'--plan','--structure','career')['事業結構']==inspect(chart)
    individual=cli(chart,'--plan','--structure','marriage')
    assert '事業結構' not in individual
    assert individual.pop('夫妻結構')==report(chart)
    assert individual==cli(chart,'--plan')
